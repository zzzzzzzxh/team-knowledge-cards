"""Read-only, per-library discovery, search and bilingual checks. Python 3.9+."""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")
SENSITIVE = re.compile(
    r"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[a-z0-9]{20,}|"
    r"(?:api[_-]?key|access[_-]?token|password)[\"']?\s*[:=]\s*[\"']?\w{8,}|"
    r"(?:/home/|[A-Z]:[\\/]Users[\\/]))"
)
PRIVATE_IP = re.compile(
    r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?![\d.])"
)
HEADINGS = {
    "en": ["When this applies", "What the evidence shows", "What to do next", "Limits and review"],
    "zh-CN": ["适用条件", "依据与判断", "下一步", "边界与复核"],
}


def libraries(config):
    """Never discover neighbors or redirect the built-in public library."""
    result = {"public": (ROOT, "public")}
    if not config.exists():
        if config.is_symlink():
            raise ValueError("Broken config link")
        return result
    doc = json.loads(config.read_text(encoding="utf-8-sig"))
    if not isinstance(doc, dict) or not isinstance(doc.get("knowledge_bases"), list):
        raise ValueError("Expected knowledge_bases array")
    for entry in doc["knowledge_bases"]:
        if not isinstance(entry, dict):
            raise ValueError("Invalid library entry")
        name, root, scope = (entry.get(k) for k in ("id", "root", "visibility"))
        if not isinstance(name, str) or not SLUG.fullmatch(name) or name in result:
            raise ValueError("Library id must be distinct, lowercase and cannot be public")
        if not isinstance(root, str) or not Path(root).expanduser().is_absolute():
            raise ValueError("Choose an absolute library root")
        if scope not in ("public", "private"):
            raise ValueError("Specify visibility: public or private")
        path = Path(root).expanduser().resolve()
        for other, _ in result.values():
            if other == path or path in other.parents or other in path.parents:
                raise ValueError("Library roots must not overlap")
        result[name] = (path, scope)
    return result


def local_files(base):
    if base.is_symlink() or base.resolve() != base:
        raise ValueError("Linked directory outside the library is not supported")
    if not base.exists():
        return
    if not base.is_dir():
        raise ValueError("Expected directory")
    for path in sorted(base.iterdir()):
        if path.name.startswith(".") or path.is_symlink() or path.resolve() != path:
            continue
        if path.is_dir():
            yield from local_files(path)
        elif path.suffix == ".md" and path.is_file():
            yield path


def parse(text):
    # Flat YAML subset: plain id/domain and JSON arrays. Never execute YAML tags.
    parts = text.split("\n---\n", 1)
    if len(parts) != 2 or not text.startswith("---\n"):
        raise ValueError("Missing card front matter")
    meta = {}
    for line in parts[0].splitlines()[1:]:
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        value = value.strip()
        if key not in ("id", "domain", "projects", "hardware", "tags", "requires", "excludes"):
            raise ValueError("Unexpected metadata field")
        if not sep or key in meta or not value:
            raise ValueError("Invalid or duplicate metadata field")
        if value.startswith("["):
            try:
                value = json.loads(value)
            except ValueError as error:
                raise ValueError("Use a JSON string array for list fields") from error
            if not all(isinstance(v, str) and v.strip() for v in value):
                raise ValueError("Invalid metadata list")
        meta[key] = value
    for key in ("id", "domain"):
        if not isinstance(meta.get(key), str) or not SLUG.fullmatch(meta[key]):
            raise ValueError("Missing or invalid " + key)
    for key in ("projects", "hardware", "tags", "requires", "excludes"):
        if key in meta and not isinstance(meta[key], list):
            raise ValueError(key + " must be an array")
    required = facts(meta.get("requires", []))
    for expr in meta.get("excludes", []):
        k, v = next(iter(facts([expr]).items()))
        if required.get(k) == v:
            raise ValueError("Conflicting scope conditions")
    return meta, parts[1].strip()


def facts(items):
    """Only explicit, single-valued observations of one target. No query inference."""
    result = {}
    for item in items:
        key, _, value = item.partition("=")
        if not re.fullmatch(r"[a-z][a-z0-9_.-]*", key) or not value or value.strip() != value:
            raise ValueError("Expected a scope fact such as provider=example")
        if key in result and result[key] != value:
            raise ValueError("Conflicting values: separate the two targets first")
        result[key] = value
    return result


def applicability(meta, observed):
    required = facts(meta.get("requires", []))
    excluded = [tuple(v.split("=", 1)) for v in meta.get("excludes", [])]
    if not (required or excluded):
        return "review"
    if any(observed.get(k) == v for k, v in excluded):
        return "exclude"
    if any(k in observed and observed[k] != v for k, v in required.items()):
        return "exclude"
    keys = set(required).union(k for k, _ in excluded)
    return "match" if keys <= observed.keys() else "verify"


def read_pairs(root, visibility="public"):
    groups = {}
    homes = {}
    failures = []
    base = root / "knowledge"
    for path in local_files(base):
        rel = path.relative_to(root).as_posix()
        lang = "zh-CN" if rel.endswith(".zh-CN.md") else "en"
        try:
            content = path.read_text(encoding="utf-8-sig")
            if SENSITIVE.search(content) or (visibility == "public" and PRIVATE_IP.search(content)):
                raise ValueError("Possible secret, private address or personal path")
            meta, body = parse(content)
            key = meta["id"]
            expected = key + (".zh-CN.md" if lang == "zh-CN" else ".md")
            if path.name != expected or path.parent == base:
                raise ValueError("Place a card under a topic and use its id as the filename")
            if homes.setdefault(key, path.parent) != path.parent:
                raise ValueError("More than one home for this id")
            title = body.splitlines()[0] if body else ""
            if not title.startswith("# ") or not title[2:].strip():
                raise ValueError("Missing card title")
            groups.setdefault(key, {})[lang] = (rel, meta, title[2:], body)
        except (ValueError, OSError) as exc:
            failures.append(f"{rel}: {exc}")
    for key, versions in groups.items():
        if len(versions) != 2:
            failures.append(f"{key}: missing translation")
        elif versions["en"][1] != versions["zh-CN"][1]:
            failures.append(f"{key}: different metadata")
    return groups, failures


def validate_pairs(root, groups, failures, review=False):
    for key, versions in groups.items():
        signatures = set()
        for lang, (path, _, _, text) in versions.items():
            pieces = re.split(r"^## (.+)$", text, flags=re.M)
            if pieces[1::2] != HEADINGS[lang] or not all(x.strip() for x in pieces[2::2]):
                failures.append(f"{path}: missing, empty or out-of-order section")
            elif review:
                fields = ("Trap", "Check", "If confirmed", "Otherwise", "Do not apply") if lang == "en" else (
                    "易错点", "首查", "成立时", "否则", "不适用")
                for label, section in zip(fields, (2, 6, 6, 6, 8)):
                    if not re.search(r"^\*\*" + label + r"\*\*[ \t]+\S", pieces[section], re.M):
                        failures.append(f"{path}: missing decision field {label}")
                if not re.search(r"`[^`\n]+`", pieces[4]):
                    failures.append(f"{path}: include a literal observable in the evidence")
                if not re.search(r"\d{4}-\d\d-\d\d|date unknown|日期未知", pieces[4], re.I):
                    failures.append(f"{path}: supply an observation date or mark it unknown")
            tokens = re.findall(r"`([^`\n]+)`", text)
            numbers = re.findall(r"(?<![a-zA-Z])\d+(?:\.\d+)?%?", re.sub(r"(?m)^\d+\. ", "", text))
            links = re.findall(r"\[[^\]]*\]\(([^)]+)\)", text)
            for ref in links:
                target = (root / path).parent / ref.partition("#")[0]
                if (":" in ref or Path(ref).is_absolute() or target.suffix != ".md"
                        or (root / "knowledge") not in target.resolve().parents
                        or not target.is_file() or target.is_symlink()
                        or target.name.endswith(".zh-CN.md") != (lang == "zh-CN")):
                    failures.append(f"{path}: invalid local card link")
            signatures.add((tuple(sorted(tokens)), tuple(sorted(numbers)),
                            tuple(sorted(x.replace(".zh-CN.md", ".md").split("#")[0] for x in links))))
        if len(signatures) > 1:
            failures.append(f"{key}: different code, numeric evidence or linked cards")
    if failures:
        raise ValueError("\n".join(failures))


def check(root, groups, failures, review=False):
    validate_pairs(root, groups, failures, review)
    print(f"{len(groups)} bilingual cards checked. Review factual and translation accuracy manually.")


def search(groups, query, lang, limit, observed=None):
    terms = list(dict.fromkeys(re.findall(r"[^\W_]+", query.casefold())))
    if not terms or limit < 1:
        raise ValueError("Provide a meaningful query and a positive limit")
    query_fts = " OR ".join(f'"{t}"' for t in terms)
    rows = []
    status = {}
    for key, versions in groups.items():
        if len(versions) != 2 or versions["en"][1] != versions["zh-CN"][1]:
            continue
        path, meta, title, body = versions[lang]
        scope = applicability(meta, observed or {})
        if scope == "exclude":
            continue
        status[path] = scope
        other = versions["en" if lang == "zh-CN" else "zh-CN"]
        rows.append((path, title, body, json.dumps(meta, ensure_ascii=False), other[3]))
    hits = {}
    try:
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE VIRTUAL TABLE cards USING fts5(path UNINDEXED, title, body, tags, other,"
                       " tokenize='porter unicode61')")
            db.executemany("INSERT INTO cards VALUES(?,?,?,?,?)", rows)
            hits = dict(db.execute("SELECT path, bm25(cards,0,4,1,2,1) FROM cards WHERE cards MATCH ?", (query_fts,)))
    except sqlite3.OperationalError:
        print("FTS5 unavailable. Using local literal matching.", file=sys.stderr)
    # Literal fallback also finds terms inside unsegmented Chinese text.
    ranked = []
    for path, title, body, tags, other in rows:
        fields = " ".join((title,body,tags,other)).casefold()
        matched = sum(t in fields for t in terms)
        if matched or path in hits:
            excerpt = next((s for s in body.splitlines() if not s.startswith("#")
                            and any(t in s.casefold() for t in terms)), "")
            ranked.append((status[path] != "match", -matched, hits.get(path, 0), path, title, excerpt[:220]))
    for _, _, _, path, title, excerpt in sorted(ranked)[:limit]:
        print(f"{path}\n[{status[path]}] {title}\n{excerpt}\n")
    if not ranked:
        print("No matching cards. Try a synonym or a shorter query.", file=sys.stderr)


def terms_for_brief(text):
    """Keep identifiers and adjacent Han character pairs, without a language model."""
    result = set()
    for token in re.findall(r"[a-z][a-z0-9_]*|[\u3400-\u9fff]+", text.casefold()):
        if token.isascii():
            result.update(t for t in token.split("_") + [token] if len(t) > 1 and t not in {
                "the", "is", "of", "that", "in", "on", "to", "how", "what", "an", "are",
                "can", "do", "and", "or", "for", "from", "with", "this", "it", "me", "please"})
        else:
            result.update(token[i:i + 2] for i in range(len(token) - 1)
                          if token[i:i + 2] not in {"一下", "之前", "什么", "如何", "可以", "这个",
                                                      "我的", "我们", "给我", "需要", "怎么", "是否"})
    return result


def brief(groups, query, lang, limit, observed=None):
    """Return whole candidate decisions. Never drop limits to make a card fit."""
    from collections import Counter
    from math import log
    if not 1 <= limit <= 3:
        raise ValueError("Choose 1 to 3 cards")
    query_terms = terms_for_brief(query)
    candidates, df = [], Counter()
    for versions in groups.values():
        path, meta, title, body = versions[lang]
        status = applicability(meta, observed or {})
        if status == "exclude":
            continue
        headline = " ".join(t[2] for t in versions.values())
        labels = " ".join(meta.get("tags", []) + meta.get("projects", []) + [meta["id"]])
        primary = terms_for_brief(headline + " " + labels)
        text = terms_for_brief(" ".join(t[3] for t in versions.values()))
        found = query_terms.intersection(primary | text)
        df.update(found)
        if found:
            candidates.append((path, body, found, primary, status, meta))
    ranked = []
    for path, body, found, primary, status, meta in candidates:
        if len(found) == 1 and not (found & primary):
            continue
        score = sum((1 + log((1 + len(groups)) / (1 + df[t]))) *
                    (2 if t in primary else 1) for t in sorted(found))
        conditions = {k: meta[k] for k in ("requires", "excludes") if meta.get(k)}
        ranked.append((-score, path, {"source": path, "scope": status,
                                       "conditions": conditions, "card": body}))
    return [row[2] for row in sorted(ranked)[:limit]]


def brief_prompt(records, lang):
    if not records:
        return ""
    # The brief is an alternate entry to the same read-only Skill.
    name = "SKILL.zh-CN.md" if lang == "zh-CN" else "SKILL.md"
    guide = (ROOT / "skills" / "knowledge-use" / name).read_text(encoding="utf8")
    rule = guide.split("<!-- brief -->", 1)[1].split("<!-- /brief -->", 1)[0].strip()
    return rule + "\n" + json.dumps(records, ensure_ascii=False)


def mounted_root():
    """Match a location to a separate read grant supplied by a trusted launcher."""
    raw = os.environ.get("TEAM_CARDS")
    allowed = os.environ.get("TEAM_CARDS_READ_ROOT")
    if not raw or not allowed:
        raise ValueError("unapproved: a mount and an explicit read root are both required")
    root = Path(raw)
    if (not root.is_absolute() or root != Path(allowed) or ".." in root.parts
            or root == root.parent or root.resolve() != root or root.is_symlink()):
        raise ValueError("unapproved: use the canonical authorized directory only")
    base = root / "knowledge"
    if not base.is_dir() or base.is_symlink() or base.resolve() != base:
        raise ValueError("unavailable: missing or linked knowledge directory")
    return root


def candidates(groups, component, intent, exact, lang, observed):
    """Combine bilingual component and operation matches, even when a literal misses."""
    axes = [terms_for_brief(q) for q in (component, intent)]
    if not all(axes):
        raise ValueError("Supply both a component and an operation")
    exact = exact.strip().casefold()
    ranked = []
    for key, versions in groups.items():
        _, meta, title, _ = versions[lang]
        scope = applicability(meta, observed)
        if scope == "exclude":
            continue
        labels = " ".join([key, *meta.get("tags", []), *meta.get("projects", []),
                           *(v[2] for v in versions.values())])
        text = " ".join(v[3] for v in versions.values())
        primary = terms_for_brief(labels)
        all_terms = primary | terms_for_brief(text)
        literal = bool(exact and exact in (labels + " " + text).casefold())
        score = 0
        evidence = []
        for query in axes:
            head, hits = query & primary, query & all_terms
            if head or len(hits) > 1:
                score += 1 + (3 * len(head) + len(hits)) / len(query)
                evidence.append(sorted(hits)[:6])
            else:
                evidence.append([])
        if not score and not literal:
            continue
        score += int(literal) + 2 * int(all(evidence))
        info = dict(id=key, title=title, scope=scope, exact=literal,
                    component=evidence[0], intent=evidence[1])
        ranked.append((-score, key, info))
    return [item for _, _, item in sorted(ranked)[:5]]


def mounted(args):
    root = mounted_root()
    groups, issues = read_pairs(root, "private")
    try:
        validate_pairs(root, groups, issues)
    except ValueError:
        raise ValueError("invalid-library: check bilingual pairs before lookup") from None
    observed = facts(args.fact)
    if args.open is not None:
        if args.component or args.intent or args.exact or args.open not in groups:
            raise ValueError("Select an existing card ID alone")
        path, meta, _, body = groups[args.open][args.lang]
        scope = applicability(meta, observed)
        if scope == "exclude":
            raise ValueError("excluded: current facts rule out this card")
        print("BEGIN_TEAM_CARD")
        print(json.dumps({"path": path, "scope": scope, "metadata": meta}, ensure_ascii=False))
        print(body)
        print("END_TEAM_CARD")
        return
    matches = candidates(groups, args.component, args.intent, args.exact, args.lang, observed)
    print("BEGIN_TEAM_LOOKUP")
    print(json.dumps({"status": "candidates" if matches else "no-match",
                      "results": matches}, ensure_ascii=False))
    print("END_TEAM_LOOKUP")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--config", type=Path, default=Path.home()/".team-knowledge"/"config.json")
    actions = cli.add_subparsers(dest="action", required=True)
    actions.add_parser("libraries")
    lookup = actions.add_parser("mounted", help="Search a launcher-approved read-only library or open one ID")
    lookup.add_argument("--component", default="")
    lookup.add_argument("--intent", default="")
    lookup.add_argument("--exact", default="")
    lookup.add_argument("--lang", choices=HEADINGS, default="en")
    lookup.add_argument("--fact", action="append", default=[])
    lookup.add_argument("--open")
    for action in ("check", "search", "rules", "brief"):
        p = actions.add_parser(action)
        p.add_argument("--library", default="public")
        if action != "check":
            p.add_argument("--lang", choices=HEADINGS, default="en")
        if action in ("search", "brief"):
            p.add_argument("query", nargs="+")
            p.add_argument("--limit", type=int, default=2 if action == "brief" else 5)
            p.add_argument("--fact", action="append", default=[], help="Repeat for proven key=value facts of one target.")
        if action == "check":
            p.add_argument("--review", action="store_true", help="Require decision fields on candidate pairs.")
        if action == "rules":
            p.add_argument("mode", choices=["use", "distill"])
    args = cli.parse_args()
    if args.action == "mounted":
        return mounted(args)
    libs = libraries(args.config)
    if args.action == "libraries":
        for key, (_, scope) in libs.items():
            print(key, scope)
        return
    if args.library not in libs:
        raise ValueError("Unregistered library. No fallback performed.")
    root, scope = libs[args.library]
    if not root.is_dir():
        raise ValueError("Selected library is unavailable")
    if args.action == "rules":
        for file in local_files(root/"domains"):
            if file.name == args.mode + (".md" if args.lang == "en" else ".zh-CN.md"):
                print(file.relative_to(root).as_posix(), " ".join(file.read_text("utf-8-sig").splitlines()[:3]))
        return
    groups, failures = read_pairs(root, scope)
    if args.action == "check":
        check(root, groups, failures, args.review)
    else:
        if failures:
            raise ValueError("Repair card pairs or use native search with manual review:\n" + "\n".join(failures))
        query = " ".join(args.query)
        if args.action == "brief":
            prompt = brief_prompt(brief(groups, query, args.lang, args.limit, facts(args.fact)), args.lang)
            if prompt:
                print(prompt)
            return
        search(groups, query, args.lang, args.limit, facts(args.fact))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        sys.exit(str(exc))
