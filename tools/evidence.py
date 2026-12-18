"""Locate literal observations within ID-scoped records. Read-only, no raw values printed."""

import argparse
import json
import re
import sys
from pathlib import Path

ASSIGN = re.compile(r"([A-Za-z_][\w.-]*)\s*=\s*(.*)")
ID_NAME = re.compile(r"(?i:(?:^|[_.-])id$)|[a-z]Id$|[a-z]ID$")
EMPTY = {"", "-", "?", "null", "none", "n/a", "unknown", "unavailable", "unverified"}


class Pairs(list):
    """Retain duplicate JSON keys so they cannot silently overwrite an identity."""


def records(lines, jsonl=False):
    """One flat JSON object per line, or one key=value per line in delimited blocks."""
    block = []
    for n, line in enumerate(lines, 1):
        line = line.strip()
        encoded = line.startswith("{") or (jsonl and line)
        match = ASSIGN.fullmatch(line) if not encoded else None
        if match:
            block.append((n, match[1], match[2]))
            continue
        if block:
            yield block
            block = []
        if encoded:
            try:
                item = json.loads(line, object_pairs_hook=Pairs)
            except (ValueError, RecursionError):
                raise ValueError(f"Invalid JSON at line {n}") from None
            if not isinstance(item, Pairs) or any(isinstance(v, list) for _, v in item):
                raise ValueError(f"Expected a flat JSON object at line {n}")
            if item:
                yield [(n, k, v if isinstance(v, str) else json.dumps(v)) for k, v in item]
    if block:
        yield block


def identity(block, field):
    """Require a unique explicit field. Never borrow an ID from another record."""
    keys = [k.casefold() for _, k, _ in block]
    if len(set(keys)) != len(keys):
        return None
    identity_count = 0
    selected = None
    for _, k, value in block:
        if value.casefold() in EMPTY:
            continue
        if k == field or ID_NAME.search(k):
            if not re.fullmatch(r"[\w.:@/+-]+", value) or value in {"true", "false"}:
                return None
            identity_count += 1
            if k == field:
                selected = value
    return selected if identity_count == 1 else None


def inspect_records(lines, field, target, claim, anchor=None, jsonl=False):
    if not claim.strip() or target.casefold() in EMPTY:
        raise ValueError("Provide a nonempty literal and an explicit target ID")
    exact = ASSIGN.fullmatch(claim)
    if exact and exact[1] == field:
        raise ValueError("A target ID cannot itself be the observation")
    hits = {"same_record": [], "same_id": [], "other_id": [], "unknown": []}
    targets = []
    for block in records(lines, jsonl):
        owner = identity(block, field)
        matched = set()
        for n, name, value in block:
            if name == field or ID_NAME.search(name):
                continue
            if exact:
                found = name == exact[1] and value == exact[2]
            else:
                found = claim in value
            if found:
                matched.add(n)
        if owner == target:
            targets.append((block[0][0], block[-1][0], sorted(matched)))
        else:
            hits["unknown" if owner is None else "other_id"].extend(sorted(matched))

    spans = [[start, end] for start, end, _ in targets]
    if anchor is None and len(spans) == 1:
        anchor = spans[0][0]
    if anchor is not None and not any(a <= anchor <= b for a, b in spans):
        raise ValueError("Anchor is outside the selected unambiguous target records")
    for start, end, matched in targets:
        same = anchor is not None and start <= anchor <= end
        hits["same_record" if same else "same_id"].extend(matched)
    return {
        "target_records": spans,
        "anchor_line": anchor,
        "matches": hits,
        "missing": not any(hits.values()),
        "target_observed": bool(hits["same_record"]),
        "limits": "Literal match only. Check meaning and stage. No cross-record cause is established.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Selected local flat JSONL or line-based key=value file")
    parser.add_argument("--id-field", required=True, help="Exact identity field, never inferred")
    parser.add_argument("--target", required=True, help="Target value, e.g. a sanitized run alias")
    parser.add_argument("--claim", required=True, help="Exact key=value or case-sensitive text inside a value")
    parser.add_argument("--anchor-line", type=int, help="Line in the target record for repeated IDs")
    args = parser.parse_args()
    try:
        if not args.file.is_file():
            raise ValueError("Expected a regular local file")
        with args.file.open(encoding="utf-8-sig") as stream:
            result = inspect_records(stream, args.id_field, args.target, args.claim,
                                     args.anchor_line, args.file.suffix.lower() == ".jsonl")
    except (OSError, UnicodeError):
        sys.exit("Cannot read the selected file as UTF-8")
    except ValueError as error:
        sys.exit(str(error))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
