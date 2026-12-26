"""Read-only, per-library discovery, search and bilingual checks. Python 3.9+."""
import argparse
import hashlib
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
import json
from math import log
import os
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")
CARD_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
WINDOWS_DEVICE = re.compile(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])", re.I)


SENSITIVE = re.compile(
    r"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[a-z0-9]{20,}|"
    r"(?:api[_-]?key|access[_-]?token|password)[\"']?\s*[:=]\s*[\"']?[\w.+/=-]{8,}|"
    r"authorization[\"']?\s*[:=]\s*[\"']?bearer\s+[\w.+/=-]{8,}|"
    r"(?:/home/|(?-i:/Users/)|[A-Z]:[\\/]Users[\\/]))"
)
PRIVATE_IP = re.compile(
    r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?![\d.])"
)
HEADINGS = {
    "en": ["When this applies", "What the evidence shows", "What to do next", "Limits and review"],
    "zh-CN": ["适用条件", "依据与判断", "下一步", "边界与复核"],
}
DECISIONS = {
    "en": ("Trap", "Check", "If confirmed", "Otherwise", "Do not apply"),
    "zh-CN": ("易错点", "首查", "成立时", "否则", "不适用"),
}
LABEL = re.compile(r"(?m)^\*\*(" + "|".join(DECISIONS["en"] + DECISIONS["zh-CN"]) + r")\*\*[ \t]+")
STOP_WORDS = {
    "a", "i", "the", "is", "of", "that", "in", "on", "to", "how", "what", "an", "are",
    "can", "do", "and", "or", "for", "from", "with", "this", "it", "me", "please",
}


def card_slug(value):
    return CARD_SLUG.fullmatch(value) and not WINDOWS_DEVICE.fullmatch(value)


def valid_topic(topic):
    return all(card_slug(part) for part in topic.split("/"))


def language(value):
    """Keep one file per translation even when a client requests 'zh'."""
    return {"zh": "zh-CN", "zh-cn": "zh-CN", "en": "en"}.get(value.replace("_", "-").casefold(), value)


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
        if key not in ("id", "domain", "projects", "hardware", "tags", "requires", "excludes", "variants"):
            raise ValueError("Unexpected metadata field")
        if not sep or key in meta or not value:
            raise ValueError("Invalid or duplicate metadata field")
        if value.startswith("["):
            try:
                value = json.loads(value)
            except ValueError as error:
                raise ValueError("Use a JSON string array for list fields") from error
            if key != "variants" and not all(isinstance(v, str) and v.strip() for v in value):
                raise ValueError("Invalid metadata list")
        meta[key] = value
    for key in ("id", "domain"):
        if not isinstance(meta.get(key), str) or not SLUG.fullmatch(meta[key]):
            raise ValueError("Missing or invalid " + key)
    for key in ("projects", "hardware", "tags", "requires", "excludes"):
        if key in meta and not isinstance(meta[key], list):
            raise ValueError(key + " must be an array")
    if "variants" in meta:
        variants = meta["variants"]
        if not isinstance(variants, list) or not variants or not all(
            isinstance(row, list) and row and all(isinstance(v, str) for v in row)
            for row in variants
        ):
            raise ValueError("Expected nonempty alternative sets of scope facts")
    excluded = [next(iter(facts([expr]).items())) for expr in meta.get("excludes", [])]
    for branch in meta.get("variants", [[]]):
        required = facts(meta.get("requires", []) + branch)
        if any(required.get(k) == v for k, v in excluded):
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
    """Require common facts and at least one stated alternative; exclusions always win."""
    required = meta.get("requires", [])
    excluded = [tuple(v.split("=", 1)) for v in meta.get("excludes", [])]
    if not (required or excluded or meta.get("variants")):
        return "review"
    if any(observed.get(k) == v for k, v in excluded):
        return "exclude"
    result = "exclude"
    for branch in meta.get("variants", [[]]):
        needed = facts(required + branch)
        if any(k in observed and observed[k] != v for k, v in needed.items()):
            continue
        if set(needed).union(k for k, _ in excluded) <= observed.keys():
            return "match"
        result = "verify"
    return result


def read_pairs(root, visibility="public"):
    groups = {}
    homes = {}
    failures = []
    base = root / "knowledge"
    for path in local_files(base):
        rel = path.relative_to(root).as_posix()
        if SENSITIVE.search(rel) or PRIVATE_IP.search(rel):
            failures.append("Possible secret, private address or personal path in card location")
            continue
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


SOURCE = re.compile(r"\*\*(?:Source|来源)\*\*\s+`(\d{4}-\d{2}-\d{2})`\s+`([^`\s]+)`")
LOCATOR = re.compile(r"(?:record:|[\w.-]+/[\w.-]+@[0-9a-f]{40}:)([\w./-]+)#L([1-9]\d*)(?:-L([1-9]\d*))?")
DECISION = re.compile(r"\*\*(?:Decision|判断键)\*\*\s+`([a-z0-9][\w.-]*)=([\w.-]+)`")


MARKUP_TOKEN = re.compile(
    r"(?m)^ {0,3}(?P<fence>\x60{3,}|~{3,})(?=(?P<info>[^\n]*))|(?P<comment><!--)|(?P<ticks>\x60+)"
)
INLINE_BOUNDARY = re.compile(
    r"[ \t]*$| {0,3}(?:#{1,6}(?=[ \t]|$)|\x60{3,}|~{3,}|<|>|(?:[-+*]|\d+[.)])[ \t])"
)
BACKTICKS = re.compile(r"\x60+")


def code_span_ends(text):
    """Pair equal backtick runs within the supported inline paragraph."""
    next_run = {}
    ends = {}
    offset = len(text)
    for line in reversed(text.splitlines(keepends=True)):
        offset -= len(line)
        boundary = INLINE_BOUNDARY.match(line) is not None
        if boundary:
            next_run.clear()
        for token in reversed(list(BACKTICKS.finditer(line))):
            width = len(token[0])
            if width in next_run:
                ends[offset + token.start()] = next_run[width]
            next_run[width] = offset + token.end()
        if boundary:
            next_run.clear()
    return ends


def markup_lines(text, *, mask_inline=False):
    """Mask comments and code blocks without making their contents into source lines."""
    ends = code_span_ends(text)
    pieces = []
    cursor = skip_until = 0
    for token in MARKUP_TOKEN.finditer(text):
        start = token.start()
        if start < skip_until:
            continue
        fence = token["fence"]
        if fence and (fence[0] != "\x60" or "\x60" not in token["info"]):
            closer = re.compile(rf"(?m)^ {{0,3}}{fence[0]}{{{len(fence)},}}[ \t]*$")
            next_line = text.find("\n", token.end())
            match = closer.search(text, next_line + 1) if next_line >= 0 else None
            end = match.end() if match else len(text)
        elif token["comment"]:
            close = text.find("-->", token.end())
            end = close + 3 if close >= 0 else len(text)
        elif start in ends:
            before = start
            while before > 0 and text[before - 1] == "\\":
                before -= 1
            if (start - before) % 2:
                continue
            end = skip_until = ends[start]
            newline = text.find("\n", token.end(), end)
            if not mask_inline:
                if newline < 0:
                    # Preserve single-line backticks in actual source record fields.
                    continue
                start = newline + 1
        else:
            continue
        pieces.append(text[cursor:start])
        pieces.append(re.sub(r"[^\n]", " ", text[start:end]))
        cursor = skip_until = end
    pieces.append(text[cursor:])
    return "".join(pieces).splitlines()


ANCHOR_LINE = re.compile(r'<a id="([a-z0-9]+(?:-[a-z0-9]+)*)"></a>')
RAW_HTML_TAG = re.compile(r"(?i)<(?:/?[a-z][a-z0-9:-]*(?=[\s/>]|$)|[!?])")
REFERENCE_DEFINITION = re.compile(r"(?m)^(?: {0,3}>[ \t]?)* {0,3}\[(?:\\[^\n]|[^\\\[\]])+\]:")
HTML_FRAGMENT_LINK = re.compile(r"(?i)<a\b[^>]*\bhref\s*=\s*[^>]*#")


def explicit_anchor(text, fragment):
    """Accept only unambiguous, standalone declarations in a fragment target."""
    if not CARD_SLUG.fullmatch(fragment) or "<!--" in text:
        return False
    original = ["", *text.splitlines(), ""]
    visible = markup_lines(text, mask_inline=True)
    if len(original) != len(visible) + 2:
        return False
    anchors = set()
    for i, line in enumerate(visible, 1):
        anchor = ANCHOR_LINE.fullmatch(line)
        if anchor:
            name = anchor[1]
            if (name in anchors or line != original[i]
                    or original[i - 1].strip() or original[i + 1].strip()):
                return False
            anchors.add(name)
        elif RAW_HTML_TAG.search(line):
            return False
    return fragment in anchors


def provenance(body):
    """Optional machine-readable lines inside the existing evidence section."""
    evidence, claim = [], None
    section = False
    for line in markup_lines(body):
        if line.startswith("## "):
            section = line[3:] in (HEADINGS["en"][1], HEADINGS["zh-CN"][1])
        if line.startswith(("**Source**", "**来源**")):
            match = SOURCE.fullmatch(line)
            if not section or not match:
                raise ValueError("Invalid source record in evidence section")
            stamp, ref = match.groups()
            pos = LOCATOR.fullmatch(ref)
            if (not pos or set(pos[1].split("/")) & {"", ".", ".."}
                    or int(pos[3] or pos[2]) < int(pos[2])):
                raise ValueError("Invalid source locator or line range")
            evidence.append(dict(date=date.fromisoformat(stamp).isoformat(), locator=ref))
        elif line.startswith(("**Decision**", "**判断键**")):
            pair = DECISION.fullmatch(line)
            if not section or not pair or claim:
                raise ValueError("Expected one decision key in evidence")
            claim = pair.groups()
    return evidence, claim


def historical_view(groups, cutoff):
    """A later edit can change the whole body. Never splice excerpts across time."""
    if cutoff is None:
        return groups
    boundary = date.fromisoformat(cutoff).isoformat()
    eligible = {}
    for key, pair in groups.items():
        sources, _ = provenance(pair["en"][3])
        if sources and all(s["date"] <= boundary for s in sources):
            eligible[key] = pair
    return eligible


def context(groups, key, library, observed):
    sources, claim = provenance(groups[key]["en"][3])
    conflicts = []
    if claim:
        for other, pair in groups.items():
            if other == key or applicability(pair["en"][1], observed or {}) == "exclude":
                continue
            _, peer = provenance(pair["en"][3])
            if peer and claim[0] == peer[0] and claim[1] != peer[1]:
                conflicts.append(other)
    return dict(citation=f"{library}/{key}", evidence=sources, conflicts=sorted(conflicts),
                state="conflict" if conflicts else ("traceable" if sources else "untraced"))


def validate_pairs(root, groups, failures, review=False, card_id=None, grounded=False, *,
                   isolate_fragments=False, as_of=None):
    if card_id is not None and not review:
        raise ValueError("--id requires --review")
    if card_id is not None and card_id not in groups:
        failures.append("Unknown card ID for review")
    bodies = {root / path: body for pair in groups.values()
              for path, _, _, body in pair.values()}
    ids_by_path = {pair["en"][0]: key for key, pair in groups.items() if "en" in pair}
    fragment_issues = defaultdict(list)
    links_to = defaultdict(set)
    decisions = {}
    decision_peers = defaultdict(set)
    for key, versions in groups.items():
        signatures = set()
        linked_fragments = set()
        annotations = []
        fragment_errors = fragment_issues[key] if isolate_fragments else failures
        for lang, (path, _, _, text) in versions.items():
            annotations.append(provenance(text))
            if grounded and (card_id is None or key == card_id) and not annotations[-1][0]:
                failures.append(f"{path}: missing dated source locator")
            pieces = re.split(r"^## (.+)$", text, flags=re.M)
            if pieces[1::2] != HEADINGS[lang] or not all(x.strip() for x in pieces[2::2]):
                failures.append(f"{path}: missing, empty or out-of-order section")
            elif review and (card_id is None or key == card_id):
                for label, section in zip(DECISIONS[lang], (2, 6, 6, 6, 8)):
                    if not re.search(r"^\*\*" + label + r"\*\*[ \t]+\S", pieces[section], re.M):
                        failures.append(f"{path}: missing decision field {label}")
                if not re.search(r"`[^`\n]+`", pieces[4]):
                    failures.append(f"{path}: include a literal observable in the evidence")
                if not re.search(r"\d{4}-\d\d-\d\d|date unknown|日期未知", pieces[4], re.I):
                    failures.append(f"{path}: supply an observation date or mark it unknown")
            tokens = re.findall(r"`([^`\n]+)`", text)
            # Preserve signs, exponents and digits in names such as W4. Ignore list numbering.
            prose = re.sub(r"(?m)^\d+\. ", "", text).replace("−", "-").casefold()
            numbers = re.findall(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?%?", prose)
            links = []
            origin = root / path
            if REFERENCE_DEFINITION.search("\n".join(markup_lines(text, mask_inline=True))):
                fragment_errors.append(f"{path}: reference definitions are unsupported; use inline Markdown card links")
            if HTML_FRAGMENT_LINK.search(text):
                failures.append(f"{path}: use inline Markdown for card fragment links")
            for ref in re.findall(r"\[[^\]]*\]\(([^)]*)\)", text):
                relative, separator, fragment = ref.partition("#")
                if not ref or ":" in ref or "\\" in ref or relative.startswith("/") or Path(relative).is_absolute():
                    failures.append(f"{path}: invalid local card link")
                    continue
                local = origin.parent / relative if relative else origin
                target = local.resolve()
                if (local.suffix != ".md" or (root / "knowledge") not in target.parents
                        or (target not in bodies and not target.is_file()) or local.is_symlink()
                        or target.name.endswith(".zh-CN.md") != (lang == "zh-CN")):
                    failures.append(f"{path}: invalid local card link")
                    continue
                if separator:
                    body = bodies[target] if target in bodies else target.read_text(encoding="utf-8-sig")
                    if not explicit_anchor(body, fragment):
                        fragment_errors.append(f"{path}: missing or unsupported local card fragment")
                canonical = target.relative_to(root).as_posix()
                if lang == "zh-CN":
                    canonical = canonical.removesuffix(".zh-CN.md") + ".md"
                links.append((canonical, fragment))
                if canonical in ids_by_path:
                    links_to[ids_by_path[canonical]].add(key)
            signatures.add((tuple(sorted(tokens)), tuple(sorted(numbers)),
                            tuple(sorted(target for target, _ in links))))
            linked_fragments.add(tuple(sorted(links)))
        if len(signatures) > 1:
            failures.append(f"{key}: different code, numeric evidence or linked cards")
        elif len(linked_fragments) > 1:
            fragment_errors.append(f"{key}: different linked card fragments")
        if annotations and annotations[0] != annotations[-1]:
            failures.append(f"{key}: different sources or decision keys")
        if annotations and annotations[0][1]:
            decision = annotations[0][1][0]
            decisions[key] = decision
            decision_peers[decision].add(key)
    if failures:
        raise ValueError("\n".join(failures))

    fragment_issues = {key: errors for key, errors in fragment_issues.items() if errors}
    # Limit propagation to pairs visible at the cutoff. Structural validation
    # above still covers the whole library, including later cards.
    eligible = historical_view(groups, as_of).keys()
    withheld = set(fragment_issues) & eligible
    pending = list(withheld)
    while pending:
        key = pending.pop()
        # Do not present an unresolved inbound link or suppress a potential conflict.
        peers = decision_peers.pop(decisions.get(key), set())
        affected = ((links_to[key] | peers) & eligible) - withheld
        withheld.update(affected)
        pending.extend(affected)
    return fragment_issues, withheld


def check(root, groups, failures, review=False, card_id=None, grounded=False):
    if review:
        for key, pair in groups.items():
            if card_id is None or key == card_id:
                path = next(iter(pair.values()))[0]
                if not valid_topic(path.split("/", 1)[1].rsplit("/", 1)[0]):
                    failures.append(f"{path}: migrate the pair to a lowercase hyphenated topic")
    validate_pairs(root, groups, failures, review, card_id, grounded or review)
    print(f"{len(groups)} bilingual cards checked. Review factual and translation accuracy manually.")
    if card_id is not None:
        print("Decision fields and dated source locators checked for the selected card only.")


def preview(root, visibility, topic, text, *, library="public", expect=None):
    """Validate a proposed bilingual pair in memory, before any approved save."""
    if not valid_topic(topic):
        raise ValueError("Choose a lowercase hyphenated relative topic under knowledge/")
    dest = root / "knowledge"
    for part in ["", *topic.split("/")]:
        dest = dest / part
        if dest.resolve() != dest or dest.is_symlink() or (dest.exists() and not dest.is_dir()):
            raise ValueError("Expected a local topic without links")
    if SENSITIVE.search(text) or (visibility == "public" and PRIVATE_IP.search(text)):
        raise ValueError("Redact private details before review")
    fence = re.compile(r"(?ms)^[ \t]*(`{3,}|~{3,})(?:markdown|md)?[ \t]*\n(.*?)^[ \t]*\1[ \t]*$")
    blocks = fence.findall(text.replace("\r\n", "\n"))
    if len(blocks) != 2:
        raise ValueError("Use two separate Markdown fences, one English and one Chinese, for a single ID.")
    group, drafts = {}, {}
    for _, content in blocks:
        meta, body = parse(content.strip())
        title = body.split("\n", 1)[0]
        if not title.startswith("# ") or not title[2:].strip():
            raise ValueError("Each draft needs a title")
        lang = "zh-CN" if "\n## 适用条件\n" in body else "en"
        key = meta["id"]
        if lang in group:
            raise ValueError("Provide one draft per language. Check the section headings.")
        name = key + (".zh-CN.md" if lang == "zh-CN" else ".md")
        path = dest / name
        if (path.is_symlink() or path.resolve() != path
                or (path.exists() and (not path.is_file() or path.stat().st_nlink > 1))):
            raise ValueError("Refusing a linked or non-file draft destination")
        drafts[lang] = content.strip()
        group[lang] = (f"knowledge/{topic}/{name}", meta, title[2:], body)
    if group["en"][1] != group["zh-CN"][1]:
        raise ValueError("The two front matter blocks must match, including tags")
    existing, withheld = validated_library(root, visibility, isolate_fragments=True)
    if key in existing and existing[key]["en"][0] != group["en"][0]:
        raise ValueError("This card ID already belongs to another topic")
    previous_meta = existing[key]["en"][1] if key in existing else {}
    for name in ("id", "domain"):
        if not card_slug(meta[name]) and previous_meta.get(name) != meta[name]:
            raise ValueError(f"Use a lowercase hyphenated {name} without reserved device names")
    issues, pending = validate_pairs(root, {**existing, key: group}, [], review=True,
                                     card_id=key, grounded=True, isolate_fragments=True)
    if key in issues:
        raise ValueError("\n".join(issues[key]))
    if key in pending or pending - withheld:
        raise ValueError("Draft leaves this pair or a newly affected pair withheld. "
                         "Repair linked fragments and decision peers together in a reviewed copy.")
    report_withheld(withheld)
    # A second read-only preview can detect changes while the developer was reviewing.
    # This comparison grants no write authority and does not lock files.
    state = [library, visibility, root.as_posix(), topic, key]
    for lang in HEADINGS:
        target = root / group[lang][0]
        if target.exists() != (key in existing):
            raise ValueError("Unexpected destination. Check file ownership and library contents.")
        digest = hashlib.sha256(target.read_bytes()).hexdigest() if key in existing else None
        state.extend([digest, drafts[lang]])
    review = hashlib.sha256(json.dumps(state, ensure_ascii=False).encode()).hexdigest()
    if expect is not None and expect != review:
        raise ValueError("Review changed. Recheck the library, existing pair and drafts before requesting approval.")
    action = "create"
    if key in existing:
        action = "unchanged" if existing[key] == group else "revise"
        previous = existing[key]["en"][1]
        if any(previous.get(k) != meta.get(k) for k in ("requires", "excludes", "variants")):
            print("Scope changed. Review preserved and new branches, missing conditions and counterexamples.")
    for other, pair in existing.items():
        if other != key and other not in withheld and all(
            pair[lang][3] == group[lang][3] for lang in HEADINGS
        ):
            print(f"Possible duplicate: {other}. Check scope and source before creating another card.")
    print(f"action={action} review={review}")
    print("Checked 1 bilingual draft. No files written. Review the evidence before saving.")


def validated_library(root, visibility, *, isolate_fragments, as_of=None):
    try:
        groups, issues = read_pairs(root, visibility)
        _, withheld = validate_pairs(root, groups, issues, isolate_fragments=isolate_fragments, as_of=as_of)
    except (ValueError, OSError, RuntimeError):
        raise ValueError("invalid-library: check bilingual pairs before lookup") from None
    return groups, withheld


def report_withheld(withheld):
    if withheld:
        print(f"fragment-quarantine: {len(withheld)} bilingual pair(s) withheld. "
              "Run check on the selected library for diagnostics.", file=sys.stderr)


def lookup_groups(root, visibility, *, isolate_fragments=False, as_of=None):
    """Validate both translations before emitting even a title or excerpt."""
    if as_of is not None:
        as_of = date.fromisoformat(as_of).isoformat()
    groups, withheld = validated_library(root, visibility, isolate_fragments=isolate_fragments, as_of=as_of)
    report_withheld(withheld)
    return {key: pair for key, pair in historical_view(groups, as_of).items() if key not in withheld}


def terms(text):
    """Keep whole identifiers, their parts and adjacent Han character pairs."""
    result = set()
    for token in re.findall(r"[a-z0-9]+(?:[_.-][a-z0-9]+)*(?:\+\+|#)?|[\u3400-\u9fff]+", text.casefold()):
        if token.isascii():
            result.update(t for t in re.split(r"[_.-]", token) + [token]
                          if (len(t) > 1 or t.isalpha()) and t not in STOP_WORDS)
        else:
            result.update(token[i:i + 2] for i in range(len(token) - 1)
                          if token[i:i + 2] not in {"一下", "之前", "什么", "如何", "可以", "这个",
                                                     "我的", "我们", "给我", "需要", "怎么", "是否"})
    return result


def fields(versions):
    """Only discovery metadata and card-specific text. Conditions are filters."""
    meta = versions["en"][1]
    labels = [meta["id"], meta["domain"], *(v[2] for v in versions.values())]
    for name in ("tags", "projects", "hardware"):
        labels.extend(meta.get(name, []))
    # An observation may cite a neighboring component. File names in a citation
    # do not describe the decision.
    text = "\n".join(line for v in versions.values() for line in v[3].splitlines()
                     if not line.startswith("#") and not SOURCE.fullmatch(line)
                     and not DECISION.fullmatch(line))
    return "\n".join(labels), LABEL.sub("", text)


def full_text(rows, query):
    """Supplement literal search with SQLite's English word stemming."""
    # FTS5 splits punctuation and would conflate C, C++ and C#.
    words = [t for t in query if len(t) > 1 and t.isascii() and t.isalpha()]
    if not words:
        return {}
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE VIRTUAL TABLE cards USING fts5(id UNINDEXED, labels, body,"
                       " tokenize='porter unicode61')")
            db.executemany("INSERT INTO cards VALUES(?,?,?)", rows)
            expr = " OR ".join(f'"{term}"' for term in sorted(words))
            return dict(db.execute("SELECT id, bm25(cards,0,2,1) FROM cards WHERE cards MATCH ?", (expr,)))
    except sqlite3.OperationalError:
        print("FTS5 unavailable. Using local literal matching.", file=sys.stderr)
        return {}


def rank(groups, axes, observed, exact="", *, broad=False):
    """Score a bilingual pair once. A separate intent may transfer across projects."""
    exact = exact.strip().casefold()
    if not all(axes) and not (len(axes) == 1 and exact in groups):
        raise ValueError("Supply both a component and an operation" if len(axes) > 1
                         else "Provide a meaningful query")
    pattern = re.compile(r"(?<![a-z0-9_+#-])" + re.escape(exact) + r"(?![a-z0-9_+#-])")
    query = set.union(*axes)
    rows, matches, df = [], [], Counter()
    for key, versions in groups.items():
        scope = applicability(versions["en"][1], observed or {})
        if scope == "exclude":
            continue
        labels, body = fields(versions)
        if broad:
            rows.append((key, labels, body))
        primary = query & terms(labels)
        found = primary | (query & terms(body))
        literal = key == exact or bool(exact and exact not in STOP_WORDS
                                      and pattern.search((labels + "\n" + body).casefold()))
        df.update(found)
        matches.append((key, scope, primary, found, literal))

    fts = full_text(rows, query) if broad else {}
    ranked = []
    for key, scope, primary, found, literal in matches:
        # A single body term is too weak for an automatic full-card handoff.
        if not (key == exact or primary or len(found) > 1 or (len(axes) > 1 and literal)
                or (broad and (found or key in fts))):
            continue
        hits = [axis & found for axis in axes]
        # Scope can break a tie, but a lone word in prose cannot admit a card.
        important = set(primary)
        for _, _, _, body in groups[key].values():
            sections = re.split(r"^## .+$", body, flags=re.M)
            if len(sections) > 1:
                important.update(terms(LABEL.sub("", sections[1])))
        # Count distinct hits; downweight terms shared by many eligible cards.
        score = sum((1 + log((1 + len(matches)) / (1 + df[t]))) *
                    (2 if t in important else 1) for t in sorted(found))
        # An explicit card ID wins. Otherwise prefer both axes, then the operation alone.
        order = (key != exact, not all(hits), not hits[-1], not literal,
                 -score, scope != "match", fts.get(key, 0), key)
        ranked.append((order, key, scope, literal, hits))
    return sorted(ranked)


def search(groups, query, lang, limit, observed=None, *, library="public"):
    if limit < 1:
        raise ValueError("Provide a positive limit")
    axis = terms(query)
    ranked = rank(groups, [axis], observed, query, broad=True)
    for _, key, scope, _, _ in ranked[:limit]:
        path, _, title, body = groups[key][lang]
        excerpt = next((s for s in body.splitlines() if not s.startswith("#")
                        and not SOURCE.fullmatch(s) and not DECISION.fullmatch(s)
                        and axis & terms(LABEL.sub("", s))), "")
        info = context(groups, key, library, observed)
        print(f"{path}\nid={key}\nlibrary={library}\n[{scope}] {title}\n{excerpt[:220]}")
        print(json.dumps(info, ensure_ascii=False), "\n")
    if not ranked:
        print("No matching cards. Try a synonym or a shorter query.", file=sys.stderr)


def brief(groups, query, lang, limit, observed=None, *, library="public"):
    """Return whole candidate decisions. Never drop limits to make a card fit."""
    if not 1 <= limit <= 3:
        raise ValueError("Choose 1 to 3 cards")
    records = []
    for _, key, scope, _, _ in rank(groups, [terms(query)], observed, query)[:limit]:
        path, meta, _, body = groups[key][lang]
        conditions = {k: meta[k] for k in ("requires", "excludes", "variants") if meta.get(k)}
        records.append({"library": library, "id": key, "source": path, **context(groups, key, library, observed),
                        "scope": scope, "conditions": conditions, "card": body})
    return records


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
    axes = [terms(component), terms(intent)]
    results = []
    for _, key, scope, literal, hits in rank(groups, axes, observed, exact)[:5]:
        results.append(dict(id=key, title=groups[key][lang][2], scope=scope, exact=literal,
                            component=sorted(hits[0])[:6], intent=sorted(hits[1])[:6]))
    return results


def checked_citation(groups, key, library, observed, day, locator):
    """Check identity, eligibility and one exact source pair, never semantic entailment."""
    if key not in groups:
        raise ValueError("Citation unavailable in selected library or time window")
    scope = applicability(groups[key]["en"][1], observed)
    if scope == "exclude":
        raise ValueError("Citation excluded by current facts")
    info = context(groups, key, library, observed)
    source = {"date": day, "locator": locator}
    if source not in info.pop("evidence"):
        raise ValueError("Date and locator must match one recorded observation")
    return dict(**info, scope=scope, **source, claim_review="required")


def open_card(groups, key, lang, observed, library=None):
    """Open only an already validated card from the selected library."""
    if key not in groups:
        raise ValueError("Use the id from search without a directory or filename suffix")
    path, meta, _, body = groups[key][lang]
    scope = applicability(meta, observed)
    if scope == "exclude":
        raise ValueError("excluded: current facts rule out this card")
    header = {"path": path, "scope": scope, "metadata": meta,
              **context(groups, key, library or "mounted", observed)}
    if library is not None:
        header["library"] = library
    print("BEGIN_TEAM_CARD")
    print(json.dumps(header, ensure_ascii=False))
    print(body)
    print("END_TEAM_CARD")


def mounted(args):
    root = mounted_root()
    groups = lookup_groups(root, "private", isolate_fragments=True, as_of=args.as_of)
    observed = facts(args.fact)
    if args.open is not None:
        if args.component or args.intent or args.exact:
            raise ValueError("Select an existing card ID alone")
        return open_card(groups, args.open, args.lang, observed)
    matches = candidates(groups, args.component, args.intent, args.exact, args.lang, observed)
    print("BEGIN_TEAM_LOOKUP")
    print(json.dumps({"status": "candidates" if matches else "no-match",
                      "results": matches}, ensure_ascii=False))
    print("END_TEAM_LOOKUP")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--config", type=Path)
    actions = cli.add_subparsers(dest="action", required=True)
    actions.add_parser("libraries")
    proposal = actions.add_parser(
        "preview", help="Check a pair from UTF-8 Markdown on stdin without saving",
        description="Send one bilingual pair on stdin. Wrap each complete document, including its --- "
                    "metadata, in a separate ```markdown fence. Repeat this command for each additional ID.",
    )
    proposal.add_argument("--library", required=True)
    proposal.add_argument("--topic", required=True, help="Topic path relative to knowledge/")
    proposal.add_argument("--expect", help="Require the review value from a previous preview of the same pair")
    lookup = actions.add_parser("mounted", help="Search a launcher-approved read-only library or open one ID")
    lookup.add_argument("--component", default="")
    lookup.add_argument("--intent", default="")
    lookup.add_argument("--exact", default="")
    lookup.add_argument("--lang", type=language, choices=HEADINGS, default="en", help="zh also selects zh-CN")
    lookup.add_argument("--fact", action="append", default=[])
    lookup.add_argument("--open")
    lookup.add_argument("--as-of", help="Exclude undated or later evidence (YYYY-MM-DD)")
    for action in ("check", "search", "rules", "brief", "open", "cite"):
        p = actions.add_parser(action)
        p.add_argument("--library", default="public", required=action in ("open", "cite"))
        if action != "check":
            p.add_argument("--lang", type=language, choices=HEADINGS, default="en", help="zh also selects zh-CN")
        if action in ("search", "brief"):
            p.add_argument("query", nargs="+")
            p.add_argument("--limit", type=int, default=2 if action == "brief" else 5)
        if action in ("open", "cite"):
            p.add_argument("card_id")
        if action == "cite":
            p.add_argument("--date", required=True, help="Observation date, not the retrieval date")
            p.add_argument("--locator", required=True, help="Exact locator paired with this date")
        if action in ("search", "brief", "open", "cite"):
            p.add_argument("--fact", action="append", default=[], help="Repeat for proven key=value facts of one target.")
            p.add_argument("--as-of", help="Exclude undated or later evidence (YYYY-MM-DD)")
        if action == "check":
            p.add_argument("--grounded", action="store_true", help="Require dated source locators (structure only)")
            p.add_argument("--review", action="store_true", help="Require decision fields, dated source locators and canonical topics.")
            p.add_argument("--id", help="Limit --review to one card. All pairs still receive structural checks.")
        if action == "rules":
            p.add_argument("mode", choices=["use", "distill"])
    args = cli.parse_args()
    if args.action == "mounted":
        return mounted(args)
    libs = libraries(args.config.expanduser() if args.config else Path.home()/".team-knowledge"/"config.json")
    if args.action == "libraries":
        for key, (_, scope) in libs.items():
            print(key, scope)
        return
    if args.library not in libs:
        raise ValueError("Unregistered library. No fallback performed.")
    root, scope = libs[args.library]
    if not root.is_dir():
        raise ValueError("Selected library is unavailable")
    if args.action == "preview":
        return preview(root, scope, args.topic, sys.stdin.buffer.read().decode("utf-8-sig"),
                       library=args.library, expect=args.expect)
    if args.action == "rules":
        for file in local_files(root/"domains"):
            if file.name == args.mode + (".md" if args.lang == "en" else ".zh-CN.md"):
                print(file.relative_to(root).as_posix(), " ".join(file.read_text("utf-8-sig").splitlines()[:3]))
        return
    if args.action == "check":
        groups, failures = read_pairs(root, scope)
        check(root, groups, failures, args.review, args.id, args.grounded)
    else:
        groups = lookup_groups(root, scope, isolate_fragments=True, as_of=args.as_of)
        observed = facts(args.fact)
        if args.action == "cite":
            print(json.dumps(checked_citation(groups, args.card_id, args.library, observed,
                                              args.date, args.locator), ensure_ascii=False))
            return
        if args.action == "open":
            return open_card(groups, args.card_id, args.lang, observed, args.library)
        query = " ".join(args.query)
        if args.action == "brief":
            records = brief(groups, query, args.lang, args.limit, observed, library=args.library)
            prompt = brief_prompt(records, args.lang)
            if prompt:
                print(prompt)
            return
        search(groups, query, args.lang, args.limit, observed, library=args.library)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        sys.exit(str(exc))
