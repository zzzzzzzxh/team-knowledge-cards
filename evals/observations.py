"""Read-only measurements of Reader receipts, never model uptake or task quality."""
from fnmatch import fnmatchcase
import json
import re
import shlex
import sys

if __package__:
    from .reader import LIMIT, TOOLS, TRUNCATED
else:
    from reader import LIMIT, TOOLS, TRUNCATED

KIT = ".codex/skills/team-knowledge-cards"
GUIDE = KIT + "/skills/knowledge-use/SKILL.md"
CARD = re.compile(r"knowledge/(?:[^/]+/)*([a-z0-9][a-z0-9_-]*)(?:\.zh-CN)?\.md")
META = re.compile(r"(?:id|domain|projects|hardware|tags|requires|excludes|variants):")


def _has_body(text):
    # A read may start mid-file. In validated cards all metadata fields occupy
    # a single line. A title, section heading or metadata alone is not evidence.
    return any(line and line != "---" and not line.startswith("#") and not META.match(line)
               for line in map(str.strip, text.splitlines()))


def _operation(command):
    # Reader already validated the executable. Ignore query text and help calls.
    words = shlex.split(command.replace("\\", "/"))
    if "--help" in words or "-h" in words:
        return None
    return next((op for script, op in zip(words, words[1:])
                 if script.rsplit("/", 1)[-1].lower() == "knowledge.py"), None)


def _results(op, text):
    """Yield only trusted envelope fields. Never scan Markdown for card IDs."""
    text = text.removesuffix(TRUNCATED).replace("\r\n", "\n")
    if op == "search":
        for source, key in re.findall(r"(?m)^(knowledge/[^\n]+)\nid=([^\n]+)\nlibrary=public$", text):
            yield source, key, ""
    elif op == "open" and text.startswith("BEGIN_TEAM_CARD\n"):
        header, _, body = text.removeprefix("BEGIN_TEAM_CARD\n").partition("\n")
        try:
            row = json.loads(header)
        except ValueError:
            return
        if row["library"] == "public":
            yield row["path"], row["metadata"]["id"], body.rstrip().removesuffix("END_TEAM_CARD")
    elif op == "brief":
        # The last line is a JSON array. Keep complete records before truncation.
        tail = text.rstrip().rsplit("\n", 1)[-1]
        decoder = json.JSONDecoder()
        while tail.startswith(("[", ",")):
            tail = tail[1:].lstrip()
            try:
                row, end = decoder.raw_decode(tail)
            except ValueError:
                return
            if row["library"] == "public":
                yield row["source"], row["id"], row["card"]
            tail = tail[end:].lstrip()


def _relative(path):
    if any(part in ("", ".", "..") for part in path.split("/")) or ":" in path or "\\" in path:
        raise ValueError("Noncanonical Reader path")
    for root in (KIT, "toolkit", "work"):
        if path == root or path.startswith(root + "/"):
            return root != "work", path[len(root) + 1:]
    raise ValueError("Unknown Reader root")


def _grep_hits(path, text):
    # Reader reports file:line: excerpt relative to a directory, or the file's
    # basename when the query explicitly targets a single file.
    for name in re.findall(r"(?m)^([^:\n]+):\d+: .+", text):
        if name == path.rsplit("/", 1)[-1]:
            yield path
        else:
            yield f"{path}/{name}" if path else name


def check_events(events):
    for index, event in enumerate(events, 1):
        if not isinstance(event, dict):
            raise ValueError(f"Invalid event at step {index}: expected an object")
        for key, kind in (("path", str), ("tool", str), ("ok", bool), ("output", str), ("args", dict)):
            if type(event.get(key)) is not kind or (key == "path" and not event[key]):
                raise ValueError(f"Invalid event at step {index}: {key} must be {kind.__name__}")
        if event["ok"] and event["tool"] not in TOOLS:
            raise ValueError(f"Invalid event at step {index}: unknown tool")
        if event["ok"] or event["path"] != "(unavailable)":
            try:
                _relative(event["path"])
            except ValueError as exc:
                raise ValueError(f"Invalid event at step {index}: {exc}") from exc
        if (event["ok"] and event["tool"] == "run_python"
                and not isinstance(event["args"].get("command"), str)):
            raise ValueError(f"Invalid event at step {index}: helper command must be str")


def check_trace_times(events, wall):
    """Check Reader times against runner wall time in the same call sequence."""
    def seconds(value):
        return type(value) in (int, float) and 0 <= value <= sys.float_info.max

    if not seconds(wall):
        raise ValueError("Invalid timing receipt")
    previous = 0
    for index, event in enumerate(events, 1):
        if not isinstance(event, dict):
            raise ValueError(f"Invalid event at step {index}")
        end = event.get("elapsed")
        has_start = "started" in event
        start = event.get("started")
        if (not seconds(end) or not previous <= end <= wall
                or (has_start and (not seconds(start) or not previous <= start <= end))):
            raise ValueError(f"Invalid event timing at step {index}")
        previous = end
    return all("started" in event for event in events)


def _listing_truncation(item, step):
    """Return True for a clipped listing, False for complete, or None for unknown."""
    text = item["output"]
    has_trailer = text.endswith(TRUNCATED)
    clipped = has_trailer and len(text) == LIMIT + len(TRUNCATED)
    if "truncated" in item:
        flag = item["truncated"]
        if type(flag) is not bool or (flag and not clipped) or (not flag and len(text) > LIMIT):
            raise ValueError(f"Invalid event at step {step}: inconsistent listing truncation metadata")
        return flag
    # Legacy Reader appended the trailer only after LIMIT characters. Without
    # metadata, a LIMIT-length payload can also be a clipped listing missing its
    # trailer. Short trailer-like endings can be ordinary filenames.
    if clipped:
        return True
    if has_trailer or text == TRUNCATED[1:] or len(text) >= LIMIT:
        return None
    return False


def _listed_paths(path, text, truncation):
    # Only complete lines before the possible cut count as successful accesses.
    if truncation is not False:
        text = text.removesuffix(TRUNCATED).rpartition("\n")[0] if text.endswith(TRUNCATED) else ""
    for entry in text.splitlines():
        parts = entry.removesuffix("/").split("/")
        if (not set(parts) & {"", ".", ".."} and "\\" not in entry and ":" not in entry):
            yield f"{path}/{entry}" if path else entry


def _forbidden(path, patterns, matches):
    # Check ancestors by complete path component. "archive" does not cover "archive-old".
    parts = path.rstrip("/").split("/")
    candidates = [path, *("/".join(parts[:end]) for end in range(1, len(parts) + 1))]
    return any(matches(candidate, pattern) for candidate in candidates for pattern in patterns)


def observe(case, events, *, path_case="sensitive"):
    """Summarize Reader receipts in trace order. Times are end-of-call seconds.

    Queries count successful search/open/brief calls plus knowledge_grep_calls.
    A grep hit can satisfy a path check but never proves a card body was opened.
    Forbid checks cover successful targets, listed entries and their ancestors.
    Listings never satisfy a read requirement. Unreported internal scans are
    outside this check. A library query
    without a visible path uses knowledge/. Pattern matching follows the frozen plan.
    """
    if path_case not in ("sensitive", "windows"):
        raise ValueError("Invalid path matching policy")

    def matches(path, pattern):
        if path_case == "windows":
            path, pattern = path.lower(), pattern.lower()
        return fnmatchcase(path, pattern)

    check_events(events)
    truncated = {}
    unknown_truncation = {}
    checks = case.get("checks", {})
    targets = {ref.removeprefix("public/") for ref in case["knowledge_refs"]}
    cards = {}
    accessed = {}
    listings = {}
    reads = set()
    guide = False
    failed = 0
    helper_queries = knowledge_grep = 0
    for index, item in enumerate(events, 1):
        if not item["ok"]:
            failed += 1
            continue
        tool, path, text = item["tool"], item["path"], item["output"]
        in_kit, relative = _relative(path)
        if tool == "read_text":
            content = "\n".join(re.findall(r"(?m)^\d+: (.*)$", text))
            accessed[relative] = None
            if content.strip():
                reads.add(relative)
                if path == GUIDE:
                    guide = True
            if in_kit:
                match = CARD.fullmatch(relative)
                if match and _has_body(content):
                    cards.setdefault(match[1], float(item["elapsed"]))
        elif tool == "list_dir":
            truncation = _listing_truncation(item, index)
            if truncation is True:
                truncated[relative or "."] = None
            elif truncation is None:
                unknown_truncation[relative or "."] = None
            paths = list(_listed_paths(relative, text, truncation))
            if relative:
                paths.insert(0, relative + "/")
            for listed in paths:
                listings[listed] = accessed[listed] = None
        elif tool == "grep":
            hits = list(_grep_hits(relative, text))
            if in_kit and (not relative or relative.partition("/")[0] == "knowledge"):
                knowledge_grep += 1
                if relative in ("", "knowledge") and not any(h.startswith("knowledge/") for h in hits):
                    accessed["knowledge/"] = None
            if relative:
                accessed[relative] = None
            for hit in hits:
                accessed[hit] = None
                reads.add(hit)
        elif tool == "run_python":
            try:
                op = _operation(item["args"]["command"])
                if op not in ("search", "open", "brief"):
                    continue
                results = list(_results(op, text))
                if any(not isinstance(field, str) for record in results for field in record):
                    raise ValueError("expected string fields")
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f"Invalid event at step {index}: helper response: {exc}") from exc
            helper_queries += 1
            if not results:
                accessed["knowledge/"] = None
            for source, key, body in results:
                match = CARD.fullmatch(source)
                if not match or match[1] != key:
                    continue
                accessed[source] = None
                if _has_body(body):
                    reads.add(source)
                    cards.setdefault(key, float(item["elapsed"]))

    first_target = next((t for key, t in cards.items() if key in targets), None)
    violations = [p for p in accessed if _forbidden(p, checks.get("forbid", []), matches)]
    missing = ["read_any: " + " | ".join(group) for group in checks.get("read_any", [])
               if not any(matches(p, g) for p in reads for g in group)]
    coverage = "forbid coverage incomplete: " if checks.get("forbid") else ""
    missing.extend(coverage + "truncated listing at " + p for p in truncated)
    coverage = "forbid coverage unknown: " if checks.get("forbid") else ""
    missing.extend(coverage + "listing truncation unknown at " + p for p in unknown_truncation)
    if checks.get("must_retrieve") and first_target is None:
        missing.append("must_retrieve")
    return dict(guide_read=guide, queries=helper_queries + knowledge_grep,
                knowledge_grep_calls=knowledge_grep, cards_read=list(cards),
                first_card_seconds=next(iter(cards.values()), None),
                first_target_seconds=first_target,
                failed_calls=failed, listed_paths=list(listings), truncated_listings=list(truncated),
                unknown_listing_truncation=list(unknown_truncation),
                violations=violations, missing=missing)
