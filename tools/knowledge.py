"""Read-only, per-library discovery, search and bilingual checks. Python 3.9+."""
import argparse
import hashlib
from collections import defaultdict
from contextlib import closing
from datetime import date
import json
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
# Legacy decision labels are optional and should not become search terms.
LABEL = re.compile(r"(?m)^\*\*(Trap|Check|If confirmed|Otherwise|Do not apply|易错点|首查|成立时|否则|不适用)\*\*[ \t]+")
STOP_WORDS = set("a i the is of that in on to how what an are can do and or for from with this it me please".split())


def card_slug(value):
    return CARD_SLUG.fullmatch(value) and not WINDOWS_DEVICE.fullmatch(value)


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
    """Read the flat card header. Lists have set semantics, including scope branches."""
    header, separator, body = text.partition("\n---\n")
    if not separator or not header.startswith("---\n"):
        raise ValueError("Missing card front matter")
    meta = {}
    for line in header.splitlines()[1:]:
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        value = value.strip()
        if not sep or key in meta or not value:
            raise ValueError("Invalid or duplicate metadata field")
        if key in ("id", "domain"):
            if not SLUG.fullmatch(value):
                raise ValueError("Invalid " + key)
            meta[key] = value
        elif key in ("projects", "hardware", "tags", "requires", "excludes", "variants"):
            items = json.loads(value)
            if key == "variants":
                if not isinstance(items, list) or not items:
                    raise ValueError("Expected nonempty alternative sets of scope facts")
                meta[key] = sorted({string_set(row) for row in items})
                if not all(meta[key]):
                    raise ValueError("Empty scope branch")
                meta[key] = [list(row) for row in meta[key]]
            else:
                meta[key] = list(string_set(items))
        else:
            raise ValueError("Unexpected metadata field")
    if not {"id", "domain"} <= meta.keys():
        raise ValueError("Missing id or domain")
    excluded = [next(iter(facts([expr]).items())) for expr in meta.get("excludes", [])]
    for branch in meta.get("variants", [[]]):
        required = facts(meta.get("requires", []) + branch)
        if any(required.get(k) == v for k, v in excluded):
            raise ValueError("Conflicting scope conditions")
    return meta, body.strip()


def string_set(items):
    if not isinstance(items, list) or not all(isinstance(v, str) and v.strip() for v in items):
        raise ValueError("Expected a JSON array of nonempty strings")
    return tuple(sorted(set(items)))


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
    """Group by physical identity first so a missing or malformed half can be repaired."""
    groups, failures, homes = {}, [], {}
    base = root / "knowledge"
    for path in local_files(base):
        rel = path.relative_to(root).as_posix()
        if SENSITIVE.search(rel) or PRIVATE_IP.search(rel):
            failures.append("Possible secret, private address or personal path in card location")
            continue
        lang = "zh-CN" if path.name.endswith(".zh-CN.md") else "en"
        key = path.name.removesuffix(".zh-CN.md" if lang == "zh-CN" else ".md")
        if not SLUG.fullmatch(key) or path.parent == base or homes.setdefault(key, path.parent) != path.parent:
            failures.append(f"{rel}: expected a unique card ID under one topic")
            continue
        content = path.read_text(encoding="utf-8-sig")
        if SENSITIVE.search(content) or (visibility == "public" and PRIVATE_IP.search(content)):
            failures.append(f"{rel}: possible secret, private address or personal path")
            continue
        try:
            meta, body = parse(content)
        except ValueError:
            # Never expose a parse failure to readers. Retain the path and decision
            # markers for dependency checks and an in-place preview of its repair.
            meta, body = {}, content
        if meta and meta["id"] != key:
            failures.append(f"{rel}: filename and card ID disagree")
        groups.setdefault(key, {})[lang] = (rel, meta, body.partition("\n")[0][2:], body)
    return groups, failures


SOURCE = re.compile(r"\*\*(?:Source|来源)\*\*\s+`(\d{4}-\d{2}-\d{2})`\s+`([^`\s]+)`")
LOCATOR = re.compile(r"(?:record:|[\w.-]+/[\w.-]+@[0-9a-f]{40}:)([\w./+-]+)#L([1-9]\d*)(?:-L([1-9]\d*))?")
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


def markup_lines(text, *, mask_inline=False, mark_code=False):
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
        masked = re.sub(r"[^\n]", " ", text[start:end])
        # An inline command or fenced snippet can itself be a valid next step.
        if mark_code and not token["comment"]:
            masked = "◊" + masked[1:]
        pieces.append(masked)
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
            section = line[3:].strip() in (HEADINGS["en"][1], HEADINGS["zh-CN"][1])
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
    return sorted(evidence, key=lambda item: (item["date"], item["locator"])), claim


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


def card_links(root, path, lang, visible, targets, errors):
    """Only visible, library-local links may connect a card to another pair."""
    links = set()
    if REFERENCE_DEFINITION.search(visible):
        errors.append(f"{path}: reference definitions are unsupported; use inline Markdown card links")
    if HTML_FRAGMENT_LINK.search(visible):
        errors.append(f"{path}: use inline Markdown for card fragment links")
    for ref in re.findall(r"\[[^\]]*\]\(([^)]*)\)", visible):
        relative, _, fragment = ref.partition("#")
        if not ref or ":" in ref or "\\" in ref or Path(relative).is_absolute():
            raise ValueError("Invalid library link boundary")
        origin = root / path
        local = origin.parent / relative if relative else origin
        target = local.resolve()
        if root / "knowledge" not in target.parents or local.is_symlink():
            raise ValueError("Invalid library link boundary")
        if target not in targets or targets[target][1] != lang:
            errors.append(f"{path}: invalid local card link")
            continue
        key, _, body = targets[target]
        if fragment and not explicit_anchor(body, fragment):
            errors.append(f"{path}: missing or unsupported local card fragment")
        links.add((key, fragment))
    return links


def validate_pairs(root, groups, failures, review=False, card_id=None, grounded=False, *,
                   isolate_cards=False, as_of=None):
    """Strict checks report every pair. Reads isolate local faults and their dependants."""
    if card_id is not None and (not review or card_id not in groups):
        raise ValueError("--id requires --review and an existing card ID")
    if failures:
        raise ValueError("\n".join(failures))
    targets = {root / row[0]: (key, lang, row[3]) for key, pair in groups.items()
               for lang, row in pair.items()}
    issues, inbound, peers = {}, defaultdict(set), defaultdict(set)
    eligible = set()
    for key, pair in groups.items():
        errors = []
        signatures = []
        dates = []
        if pair.keys() != HEADINGS.keys():
            errors.append(f"{key}: missing translation")
        for lang, (path, meta, _, body) in pair.items():
            if not meta:
                errors.append(f"{path}: invalid card header or scope")
            if not re.match(r"^# [ \t]*\S", body):
                errors.append(f"{path}: missing card title")
            visible = "\n".join(markup_lines(body, mask_inline=True, mark_code=True))
            parts = re.split(r"^##[ \t]+(.+?)[ \t]*$", visible, flags=re.M)
            if parts[1::2] != HEADINGS[lang] or not all(s.strip() for s in parts[2::2]):
                errors.append(f"{path}: missing, empty or out-of-order section")
            elif not any(line.strip(" ◊\t") and not line.startswith(("**Source**", "**来源**", "**Decision**", "**判断键**"))
                         for line in parts[4].splitlines()):
                errors.append(f"{path}: include an observation alongside its source")
            try:
                sources, claim = provenance(body)
            except ValueError as exc:
                errors.append(f"{path}: {exc}")
                sources, claim = [], None
            if grounded and card_id in (None, key) and not sources:
                errors.append(f"{path}: missing dated source locator")
            dates.extend(s["date"] for s in sources)
            if claim:
                peers[claim[0]].add(key)
            elif errors:
                # A different invalid field must not hide a parseable conflict.
                for line in markup_lines(body):
                    marker = DECISION.fullmatch(line)
                    if marker:
                        peers[marker[1]].add(key)
            links = card_links(root, path, lang, visible, targets, errors)
            for target, _ in links:
                inbound[target].add(key)
            signatures.append((meta, sources, claim, links))
        if signatures[0] != signatures[-1]:
            errors.append(f"{key}: different metadata, sources, decision keys or linked cards")
        if errors:
            issues[key] = errors
        if as_of is None or (dates and max(dates) <= as_of):
            eligible.add(key)
    if issues and not isolate_cards:
        raise ValueError("\n".join(msg for errors in issues.values() for msg in errors))

    # A broken peer could conceal a conflicting decision. Only propagate within the cutoff.
    for siblings in peers.values():
        for key in siblings:
            inbound[key].update(siblings)
    withheld = set(issues) & eligible
    pending = list(withheld)
    while pending:
        affected = (inbound[pending.pop()] & eligible) - withheld
        withheld.update(affected)
        pending.extend(affected)
    return issues, withheld


def check(root, groups, failures, review=False, card_id=None, grounded=False):
    validate_pairs(root, groups, failures, review, card_id, grounded or review)
    print(f"{len(groups)} bilingual cards checked. Review factual and translation accuracy manually.")


def preview(root, visibility, topic, text, *, library="public", expect=None):
    """Validate an in-memory replacement, including repairs to incomplete pairs."""
    parts = topic.split("/")
    if not all(re.fullmatch(r"[\w-]+", p) and not WINDOWS_DEVICE.fullmatch(p) for p in parts):
        raise ValueError("Choose a lowercase hyphenated relative topic under knowledge/")
    dest = root / "knowledge"
    for part in parts:
        dest = dest / part
        if dest.resolve() != dest or dest.is_symlink() or (dest.exists() and not dest.is_dir()):
            raise ValueError("Expected a local topic without links")
    if SENSITIVE.search(text) or (visibility == "public" and PRIVATE_IP.search(text)):
        raise ValueError("Redact private details before review")
    fence = r"(?ms)^[ \t]*(`{3,}|~{3,})(?:markdown|md)?[ \t]*\n(.*?)^[ \t]*\1[ \t]*$"
    blocks = re.findall(fence, text.replace("\r\n", "\n"))
    if len(blocks) != 2:
        raise ValueError("Use two separate Markdown fences, one per language")
    group, drafts = {}, {}
    for _, content in blocks:
        meta, body = parse(content.strip())
        key = meta["id"]
        headers = [line[3:].strip() for line in markup_lines(body) if line.startswith("## ")]
        lang = "zh-CN" if HEADINGS["zh-CN"][0] in headers else "en"
        name = key + (".zh-CN.md" if lang == "zh-CN" else ".md")
        drafts[lang] = content.strip()
        group[lang] = (f"knowledge/{topic}/{name}", meta, body.partition("\n")[0][2:], body)
    if group.keys() != HEADINGS.keys() or group["en"][1] != group["zh-CN"][1]:
        raise ValueError("Provide a bilingual pair with matching metadata")

    existing, withheld = validated_library(root, visibility, isolate_cards=True)
    previous = existing.get(key, {})
    if any(group[lang][0] != row[0] for lang, row in previous.items()):
        raise ValueError("This card ID already belongs to another topic")
    if not previous and not all(map(card_slug, parts)):
        raise ValueError("Choose a lowercase hyphenated relative topic under knowledge/")
    for name in ("id", "domain"):
        if not card_slug(meta[name]) and not any(r[1].get(name) == meta[name] for r in previous.values()):
            raise ValueError(f"Use a lowercase hyphenated {name} without reserved device names")
    issues, pending = validate_pairs(root, {**existing, key: group}, [], review=True,
                                     card_id=key, grounded=True, isolate_cards=True)
    if key in issues:
        raise ValueError("\n".join(issues[key]))
    if key in pending or pending - withheld:
        raise ValueError("Draft leaves this pair or a newly affected pair withheld. Review its dependencies.")

    # Missing and present translations are distinct review states. No write or lock.
    state = [library, visibility, root.as_posix(), topic, key]
    for lang in HEADINGS:
        target = root / group[lang][0]
        if (target.resolve() != target or target.is_symlink() or target.exists() != (lang in previous)
                or (target.exists() and (not target.is_file() or target.stat().st_nlink > 1))):
            raise ValueError("Unexpected destination. Check ownership and library contents.")
        digest = hashlib.sha256(target.read_bytes()).hexdigest() if lang in previous else None
        state.extend([digest, drafts[lang]])
    review = hashlib.sha256(json.dumps(state, ensure_ascii=False).encode()).hexdigest()
    if expect is not None and expect != review:
        raise ValueError("Review changed. Recheck the existing pair and drafts before approval.")
    if any(row[1].get(k) != meta.get(k) for row in previous.values() for k in ("requires", "excludes", "variants")):
        print("Scope changed. Review conditions and counterexamples.")
    # No prose value is an admission gate. Report discrepancies without echoing draft data.
    values = [set(re.findall(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?%?", row[3], re.I))
              for row in group.values()]
    if values[0] != values[1]:
        print("Review numeric differences in context, including signs, units and parameter bindings.")
    action = "unchanged" if previous == group else "revise" if previous else "create"
    report_withheld(pending)
    print(f"action={action} review={review}")
    print("Checked 1 bilingual draft. No files written. Verify meaning, values, units and evidence before saving.")


def validated_library(root, visibility, *, isolate_cards, as_of=None):
    try:
        groups, issues = read_pairs(root, visibility)
        problems, withheld = validate_pairs(root, groups, issues, isolate_cards=isolate_cards, as_of=as_of)
        if as_of:
            # Never feed incomplete future pairs to historical_view or reveal them in diagnostics.
            groups = {k: v for k, v in groups.items() if k not in problems or k in withheld}
    except (ValueError, OSError, RuntimeError):
        raise ValueError("invalid-library: check bilingual pairs before lookup") from None
    return groups, withheld


def report_withheld(withheld):
    if withheld:
        print(f"card-quarantine: {len(withheld)} bilingual pair(s) withheld. "
              "Run check on the selected library for diagnostics.", file=sys.stderr)


def lookup_groups(root, visibility, *, isolate_cards=False, as_of=None):
    """Validate both translations before emitting even a title or excerpt."""
    if as_of is not None:
        as_of = date.fromisoformat(as_of).isoformat()
    groups, withheld = validated_library(root, visibility, isolate_cards=isolate_cards, as_of=as_of)
    report_withheld(withheld)
    usable = historical_view({k: v for k, v in groups.items() if k not in withheld}, as_of)
    if withheld and not usable:
        raise ValueError("invalid-library: no usable cards. Run check for diagnostics.")
    return usable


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


def prose(body):
    """Cited filenames and decision keys do not describe the task."""
    return (LABEL.sub("", line) for line in body.splitlines()
            if not line.startswith("#") and not SOURCE.fullmatch(line) and not DECISION.fullmatch(line))


def fields(versions):
    meta = versions["en"][1]
    return {
        "labels": "\n".join([meta["id"], *meta.get("tags", []), *(v[2] for v in versions.values())]),
        "context": "\n".join([meta["domain"], *meta.get("projects", []), *meta.get("hardware", [])]),
        "body": "\n".join(line for v in versions.values() for line in prose(v[3])),
    }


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
    eligible = {}
    for key, versions in groups.items():
        scope = applicability(versions["en"][1], observed or {})
        if scope != "exclude":
            eligible[key] = scope, fields(versions)
    rows = ((k, t["labels"], t["context"] + "\n" + t["body"]) for k, (_, t) in eligible.items())
    fts = full_text(rows, query) if broad else {}
    ranked = []
    for key, (scope, text) in eligible.items():
        matched = {name: query & terms(value) for name, value in text.items()}
        found = set.union(*matched.values())
        literal = key == exact or bool(exact and exact not in STOP_WORDS
                                      and pattern.search("\n".join(text.values()).casefold()))
        if not (found or literal or key in fts):
            continue
        # A project can split into several words, even when it is the only hit.
        specific = found - matched["context"]
        if not broad and len(axes) == 1 and key != exact and not (
                specific & matched["labels"] or len(specific) > 1):
            continue
        important = matched["labels"].copy()
        for _, _, _, body in groups[key].values():
            sections = re.split(r"^## .+$", body, maxsplit=2, flags=re.M)
            if len(sections) > 1:
                important.update(terms(LABEL.sub("", sections[1])))
        hits = [axis & found for axis in axes]
        # Prefer an exact ID, both axes, then the requested operation.
        order = (key != exact, not all(hits), not hits[-1], not specific, not literal,
                 -len(specific), -len(important & specific), scope != "match", fts.get(key, 0), key)
        ranked.append((order, key, scope, literal, hits, matched))
    return sorted(ranked)


def search(groups, query, lang, limit, observed=None, *, library="public"):
    if limit < 1:
        raise ValueError("Provide a positive limit")
    axis = terms(query)
    ranked = rank(groups, [axis], observed, query, broad=True)
    for _, key, scope, literal, _, matched in ranked[:limit]:
        path, _, title, body = groups[key][lang]
        excerpt = next((s for s in prose(body) if axis & terms(s)), "")
        info = context(groups, key, library, observed)
        info["matched_on"] = {k: sorted(v) for k, v in matched.items() if v} or (
            {"id": [key]} if literal else {"stem": True})
        print(f"{path}\nid={key}\nlibrary={library}\n[{scope}] {title}\n{excerpt[:220]}")
        print(json.dumps(info, ensure_ascii=False), "\n")
    if not ranked:
        print("No matching cards. Try a synonym or a shorter query.", file=sys.stderr)
    elif len(ranked) > limit:
        print(f"Showing {limit} of {len(ranked)} candidates. Increase --limit for more.", file=sys.stderr)


def brief(groups, query, lang, limit, observed=None, *, library="public"):
    """Return whole candidate decisions. Never drop limits to make a card fit."""
    if not 1 <= limit <= 3:
        raise ValueError("Choose 1 to 3 cards")
    records = []
    for _, key, scope, *_ in rank(groups, [terms(query)], observed, query)[:limit]:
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
    for _, key, scope, literal, hits, _ in rank(groups, axes, observed, exact)[:5]:
        results.append(dict(id=key, title=groups[key][lang][2], scope=scope, exact=literal,
                            component=sorted(hits[0])[:6], intent=sorted(hits[1])[:6]))
    return results


def checked_citation(groups, key, library, observed, day, locator):
    """Check identity, eligibility and one exact source pair, never semantic entailment."""
    scope = selected_scope(groups, key, observed)
    info = context(groups, key, library, observed)
    source = {"date": day, "locator": locator}
    if source not in info.pop("evidence"):
        raise ValueError("Date and locator must match one recorded observation")
    return dict(**info, scope=scope, **source, claim_review="required")


def selected_scope(groups, key, observed):
    if key not in groups:
        raise ValueError("Card unavailable in selected library or time window")
    scope = applicability(groups[key]["en"][1], observed)
    if scope == "exclude":
        raise ValueError("excluded: current facts rule out this card")
    return scope


def open_card(groups, key, lang, observed, library=None):
    scope = selected_scope(groups, key, observed)
    path, meta, _, body = groups[key][lang]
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
    groups = lookup_groups(root, "private", isolate_cards=True, as_of=args.as_of)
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


def arguments():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--config", type=Path)
    actions = cli.add_subparsers(dest="action", required=True)
    actions.add_parser("libraries", help="List registered libraries")
    commands = {
        "search": "Find candidate cards", "open": "Read a card by ID",
        "preview": "Check two fenced Markdown drafts from stdin, without saving",
        "check": "Validate the library", "brief": "Read full high-confidence matches",
        "cite": "Verify a citation", "mounted": "Read a launcher-approved library",
        "rules": "Legacy domain guide listing",
    }
    for action, description in commands.items():
        p = actions.add_parser(action, help=description, description=description)
        if action != "mounted":
            p.add_argument("--library", default="public", required=action in ("open", "cite", "preview"))
        if action not in ("preview", "check"):
            p.add_argument("--lang", type=language, choices=HEADINGS, default="en", help="zh also selects zh-CN")
        if action in ("search", "brief", "open", "cite", "mounted"):
            p.add_argument("--fact", action="append", default=[], help="Repeat for proven key=value facts.")
            p.add_argument("--as-of", help="Exclude undated or later evidence (YYYY-MM-DD)")
        if action in ("search", "brief"):
            p.add_argument("query", nargs="+")
            p.add_argument("--limit", type=int, default=2 if action == "brief" else 5)
        elif action in ("open", "cite"):
            p.add_argument("card_id")
            if action == "cite":
                p.add_argument("--date", required=True, help="Observation date")
                p.add_argument("--locator", required=True, help="Exact locator paired with this date")
        elif action == "preview":
            p.add_argument("--topic", required=True, help="Topic path relative to knowledge/")
            p.add_argument("--expect", help="Review value from a previous preview of this pair")
        elif action == "check":
            p.add_argument("--grounded", action="store_true", help="Require dated sources (structure only)")
            p.add_argument("--review", action="store_true", help="Review structure and require dated sources")
            p.add_argument("--id", help="Limit --review to one ID. Structural checks always cover all pairs.")
        elif action == "mounted":
            for option in ("--component", "--intent", "--exact"):
                p.add_argument(option, default="")
            p.add_argument("--open")
        elif action == "rules":
            p.add_argument("mode", choices=["use", "distill"])
    return cli.parse_args()


def main():
    args = arguments()
    action = args.action
    if action == "mounted":
        return mounted(args)
    libs = libraries(args.config.expanduser() if args.config else Path.home()/".team-knowledge"/"config.json")
    if action == "libraries":
        for key, (_, scope) in libs.items():
            print(key, scope)
        return
    if args.library not in libs:
        raise ValueError("Unregistered library. No fallback performed.")
    root, scope = libs[args.library]
    if not root.is_dir():
        raise ValueError("Selected library is unavailable")
    if action == "preview":
        return preview(root, scope, args.topic, sys.stdin.buffer.read().decode("utf-8-sig"),
                       library=args.library, expect=args.expect)
    if action == "check":
        return check(root, *read_pairs(root, scope), args.review, args.id, args.grounded)
    if action == "rules":
        print("Deprecated: consult authorized domain guides directly.", file=sys.stderr)
        for file in local_files(root / "domains"):
            if file.name == args.mode + (".md" if args.lang == "en" else ".zh-CN.md"):
                print(file.relative_to(root).as_posix(), " ".join(file.read_text("utf-8-sig").splitlines()[:3]))
        return
    groups = lookup_groups(root, scope, isolate_cards=True, as_of=args.as_of)
    observed = facts(args.fact)
    if action == "cite":
        record = checked_citation(groups, args.card_id, args.library, observed, args.date, args.locator)
        return print(json.dumps(record, ensure_ascii=False))
    if action == "open":
        return open_card(groups, args.card_id, args.lang, observed, args.library)
    query = " ".join(args.query)
    if action == "search":
        return search(groups, query, args.lang, args.limit, observed, library=args.library)
    records = brief(groups, query, args.lang, args.limit, observed, library=args.library)
    if records:
        print(brief_prompt(records, args.lang))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        sys.exit(str(exc))
