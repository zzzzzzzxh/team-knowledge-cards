"""Evaluator-only Markdown case reader. Export only the requested visible fields."""
import importlib.util
import json
import os
from pathlib import Path
import re

# Always load the reader shipped alongside the evaluator, never one in the input.
spec = importlib.util.spec_from_file_location("knowledge", Path(__file__).resolve().parents[1] / "tools/knowledge.py")
knowledge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(knowledge)

REQUIRED = {"id", "source_group", "kind", "knowledge_refs",
            "rubric_revision", "workspace_access"}
OPTIONAL = {"checks", "dependencies", "review_when", "repository", "revision"}
HEADINGS = {
    "## 给答题端": "prompt", "## Answering agent": "prompt",
    "## 决策前材料": "prefix", "## Prior context": "prefix",
    "## 仅供评审": "rubric", "## Grader only": "rubric",
}
LABEL = re.compile(
    r"^(?:[-*]\s+)?(?:(?P<fact>facts?|事实)|(?P<action>actions?|动作)|"
    r"(?P<equivalent>equivalent (?:routes?|paths?)|等价路径)|"
    r"(?P<critical>critical errors?|严重错误))(?=[\s:：·]|$)", re.I,
)
HIDDEN = re.compile(
    r"<!--|://|\]\s*[\[(]|^\s*\[[^\]\n]+\]:|<\s*(?:img|a|link)\s|"
    r"(?:evals|knowledge|github\.com|\.git|\.\.)[/\\]|(?<![a-z0-9_])(?:checks\.py|rubric\.md)(?![a-z0-9_])|"
    r"^---$|(?:knowledge_refs|source_group|rubric_revision)\s*:|"
    r"仅供评审|grader only|后续(?:修复|补丁|修订)|(?:later|subsequent) (?:fix|patch|commit)|"
    r"(?:pull request|pr)\s*#?\d+|#\d+", re.I | re.M,
)


def _strings(values, name):
    if (not isinstance(values, list) or not values
            or not all(isinstance(v, str) and v and v == v.strip() and v.isprintable() for v in values)
            or len(set(values)) != len(values)):
        raise ValueError("Expected distinct nonempty strings in " + name)
    return values


def _references(refs):
    ids = []
    for ref in _strings(refs, "knowledge_refs"):
        if not ref.startswith("public/") or not knowledge.SLUG.fullmatch(ref[7:]):
            raise ValueError("Expected public/card-id in knowledge_refs")
        ids.append(ref[7:])
    return ids


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return obj


def _patterns(patterns, name):
    for pattern in _strings(patterns, name):
        if ":" in pattern or "\\" in pattern or set(pattern.split("/")) & {"", ".", ".."}:
            raise ValueError("Expected relative path globs in " + name)


def _rules(checks):
    if not isinstance(checks, dict) or checks.keys() - {"read_any", "forbid", "must_retrieve"}:
        raise ValueError("Invalid checks object")
    if not isinstance(checks.get("must_retrieve", False), bool):
        raise ValueError("Expected a boolean must_retrieve")
    if "forbid" in checks:
        _patterns(checks["forbid"], "forbid")
    if "read_any" in checks:
        choices = checks["read_any"]
        if not isinstance(choices, list) or not choices:
            raise ValueError("Expected groups of alternatives in read_any")
        seen = set()
        for group in choices:
            _patterns(group, "read_any")
            paths = frozenset(group)
            if paths in seen or paths.issubset(checks.get("forbid", [])):
                raise ValueError("Duplicate or explicitly forbidden read_any group")
            seen.add(paths)


def _header(text):
    fields = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        value = value.strip()
        if not sep or not value or key in fields or key not in REQUIRED | OPTIONAL:
            raise ValueError("Invalid or duplicate case field")
        if key in ("knowledge_refs", "workspace_access", "dependencies", "review_when", "checks"):
            value = json.loads(value, object_pairs_hook=_unique_object)
        elif key == "rubric_revision":
            if not re.fullmatch("[1-9][0-9]*", value):
                raise ValueError("Expected a positive rubric_revision")
            value = int(value)
        fields[key] = value
    if REQUIRED - fields.keys():
        raise ValueError("Missing case fields: " + ", ".join(sorted(REQUIRED - fields.keys())))
    for key in ("id", "source_group", "kind"):
        if not knowledge.SLUG.fullmatch(fields[key]):
            raise ValueError("Invalid " + key)
    if "repository" in fields or "revision" in fields:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*/[a-zA-Z0-9][a-zA-Z0-9_.-]*", fields.get("repository", "")):
            raise ValueError("Expected owner/repository")
        if not re.fullmatch(r"[0-9a-fA-F]{40}", fields.get("revision", "")):
            raise ValueError("Expected a full repository revision")
    if fields["workspace_access"] != ["read_snapshot"]:
        raise ValueError("Only read_snapshot access is supported")
    _references(fields["knowledge_refs"])
    if "dependencies" in fields:
        _patterns(fields["dependencies"], "dependencies")
    if "review_when" in fields:
        _strings(fields["review_when"], "review_when")
    _rules(fields.setdefault("checks", {}))
    return fields


def _rubric(text):
    seen = set()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        label = LABEL.match(line)
        if not label:
            raise ValueError("Unknown grading criterion")
        item = line[label.end():].strip()
        number = re.match(r"[0-9]*", item).group()
        key = (label.lastgroup, number)
        if key in seen or not item[len(number):].lstrip(" :：·\t　"):
            raise ValueError("Duplicate or empty grading criterion")
        seen.add(key)
    if {key for key, _ in seen} != set(LABEL.groupindex):
        raise ValueError("Expected facts, actions, equivalent routes and critical errors")


def _visible(section, case):
    if HIDDEN.search(section) or any(LABEL.match(line.strip()) for line in section.splitlines()):
        raise ValueError("Link or grading information in answering material")
    words = set(re.findall(r"[a-z0-9_-]+", section.casefold()))
    targets = {case["id"], *_references(case["knowledge_refs"])}
    source = case["source_group"]
    if re.search(r"[-_0-9]", source):
        targets.add(source)
    if words & targets:
        raise ValueError("Case, source or card ID in answering material")
    for revision in re.findall(r"(?<![a-z0-9])[a-f0-9]{7,40}(?![a-z0-9])", section.casefold()):
        if not case.get("revision", "").lower().startswith(revision):
            raise ValueError("Possible later revision in answering material")


def _local(path):
    path = Path(os.path.abspath(path))
    if path.drive.startswith("\\\\") or path.is_symlink() or path.resolve() != path:
        raise ValueError("Linked inputs are not supported")
    return path


def _regular(path):
    if path.suffix != ".md" or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected an unlinked Markdown file")


def load_case(path: Path) -> dict:
    """Read a case without running any associated scripts."""
    try:
        path = _local(path)
        if path.is_dir():
            path = _local(path / "case.md")
        _regular(path)
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, RuntimeError) as exc:
        raise ValueError("Cannot read case") from exc
    if knowledge.SENSITIVE.search(text) or knowledge.PRIVATE_IP.search(text):
        raise ValueError("Private address, personal path or possible secret in case")
    header, sep, body = text.partition("\n---\n")
    if not text.startswith("---\n") or not sep:
        raise ValueError("Expected case front matter")
    case = _header(header[4:])
    parts = re.split(r"^([ \t]*#.*)$", body, flags=re.M)
    names = [HEADINGS.get(name) for name in parts[1::2]]
    if parts[0].strip() or names not in (["prompt", "rubric"], ["prompt", "prefix", "rubric"]):
        raise ValueError("Expected question, optional prior context and grading sections in order")
    case["prefix"] = ""
    for name, section in zip(names, parts[2::2]):
        if not section.strip():
            raise ValueError("Empty " + name)
        case[name] = section.strip()
    _rubric(case["rubric"])
    for section in (case["prompt"], case["prefix"]):
        _visible(section, case)
    return case


def validate_refs(case, root: Path) -> None:
    """Check only the supplied public library, without loading a registry."""
    ids = _references(case.get("knowledge_refs"))
    try:
        root = _local(root)
        # The card reader skips symlinks. Check hard links before reading any body.
        for path in knowledge.local_files(root / "knowledge"):
            _regular(path)
        groups, failures = knowledge.read_pairs(root)
        knowledge.validate_pairs(root, groups, failures)
    except (OSError, RuntimeError) as exc:
        raise ValueError("Cannot read public library") from exc
    for card_id in ids:
        if card_id not in groups:
            raise ValueError("Missing card: public/" + card_id)
