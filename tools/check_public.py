"""Check the entire Git index before publishing. Review flagged files locally.

Use --worktree instead for an unstaged preview, including non-ignored new files.
This heuristic catches common leaks. It cannot determine sharing permission.
"""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = re.compile(r"(?:[^\\:\x00-\x1f]+[.](?:py|md)|[.]gitignore|[.]gitattributes|LICENSE|"
                    r"[.]claude-plugin/plugin[.]json|[.]github/workflows/[\w-]+[.]ya?ml)")
RESERVED = re.compile(
    r"(?i)(?:^|/)(?:[.](?:codex|claude|dsh)(?:/|$)|[.]?(?:raw|private|sealed|secrets?|"
    r"credentials?|ssh|env|team-knowledge|sessions?|transcripts?|trajector(?:y|ies)|rollouts?|logs?|"
    r"tool[-_]?(?:logs?|outputs?)|traces?|results?|reports?|blind|answers?|archives?)"
    r"(?:$|[./_-]))"
)
RULES = {
    "credential": (
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:github_pat_|gh[pousr]_|sk-|xox[baprs]-)[\w-]{16,}|"
        r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|(?:bearer|authorization:\s*basic)\s+[\w.+/=-]{8,}|"
        r"(?<![a-z0-9])(?:api[_-]?key|password|passwd|client[_-]?secret|(?:access[_-]?|auth[_-]?|"
        r"""refresh[_-]?)?token|secret)\b['"]?\s*[:=]\s*(?:['"][^'"\r\n]+['"]|[\w.+/=-]{4,}(?![\w.(]))"""
    ),
    "account or host": (
        r"(?<![\w.+-])[\w.+-]+@[\w.-]+[.][a-z]{2,}\b|(?:ssh|https?|git)://[^\s/]+@|"
        r"\b(?:remote|ubuntu|gpu)[-_]?\d{2,}\b|(?<![\w-])[\w-]+[.](?:internal|intranet|corp|lan|local)\b|"
        r"(?<![\d.])(?:10[.]\d{1,3}|192[.]168|172[.](?:1[6-9]|2\d|3[01])|169[.]254)"
        r"(?:[.]\d{1,3}){2}(?![\d.])|(?<![\da-f])(?:f[cd][\da-f]{2}|fe[89ab][\da-f]):[\da-f:]+"
    ),
    "local path": (
        r"(?:^|[^\w-])(?:/(?:home|users|root|mnt|data\d*|workspace|srv|tmp)/[\w.-]+|"
        r"[a-z]:[\\/]+(?!tools[\\/]team-knowledge-cards(?:[\\/]|\b))[\w.-]+|"
        r"\\\\[\w.-]+\\[\w.-]+)"
    ),
    "transcript or tool log": (
        r"""['"](?:role|tool_calls?|tool_call_id|tool_use_id|toolCallId)['"]\s*:\s*['"\[]|"""
        r"""['"](?:type|method)['"]\s*:\s*['"](?:session_meta|session_event|response_item|event_msg|"""
        r"function_call(?:_output)?|tool[_/](?:use|call|result)|tools/call|mcp_tool_call|"
        r"""command_execution|agent_message|(?:thread|turn|item)[.]\w+)['"]|"""
        r"^[ \t]*(?:user|assistant|system|developer|tool(?: output| result)?|用户|助手|工具输出)\s*[:：]\s*\S|"
        r"<\|(?:im_start|assistant|user|tool)\|>|^Chunk ID:\s*[a-z0-9]+|"
        r"^(?:Process exited with code -?\d|Wall time:\s*\d|L\d+#\d+ .*?(?:user|assistant|tool|call)$)"
    ),
}
CHECKS = [(label, re.compile(pattern, re.I | re.M)) for label, pattern in RULES.items()]

# Fingerprints cover the complete test methods containing deliberate red flags.
# Review changed examples in full before updating. Never exempt a tests directory.
FIXTURES = {
    "tests/test_eval_cases.py": {"7c43b0b9f7f2f91f11b7820bb99b6d034fb34b8e0b3a4267762315d965dbbdbd"},
    "tests/test_eval_drafts.py": {"3059718bac4dfc5c08513c9e608df7049717b3758cb6d23e589fa9338ed96692"},
    "tests/test_eval_driver.py": {"0b0d48a34d0609d1b5255962eda4aff87ac5b954bf43fcbdd114d297a5db7dfc"},
    "tests/test_eval_fixtures.py": {"1df83058dcf47904a99b43a02d5981fcfba8ba227655457c558731e45fd1e796"},
    "tests/test_eval_reader.py": {"698b2f05b9e1d2da6278212d254b71bee6140fec8ca94024ca5d124b13bf6606"},
    "tests/test_knowledge.py": {
        "6b01e3dbcdda24d3c6dc195ca8206a489ecb023c246d61e0245c27eea0c54882",
        "5f8af8dbf5d100fc680e6074e8b708244b0c57b7df857fa4dc6ed0b901cc1c76",
    },
    "tests/test_preview.py": {"0c5b4b7d3057f56b4c52eb4c8d7f577ae573afaf5850856d87852a0f38caadd2"},
    "tests/test_rollout_visibility.py": {"d3df31ddf9aa4ec8721bb32cc08e0d575272ca3ac395dbacd8880d544bfb8b47"},
}


def fingerprint(text):
    methods = re.split(r"(?m)(?=^    def test_)", text)
    flagged = "".join(m for m in methods if any(rule.search(m) for _, rule in CHECKS))
    return sha256(flagged.encode()).hexdigest()


def restricted(name):
    return (not PUBLIC.fullmatch(name) or RESERVED.search(name) or name.startswith("/")
            or ".." in name.split("/") or any(rule.search(name) for _, rule in CHECKS))


def problem(name, data):
    if restricted(name):
        return "restricted file name or type"
    try:
        text = data.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeError:
        return "invalid UTF-8"
    if "\0" in text:
        return "binary file"
    if name in FIXTURES and fingerprint(text) in FIXTURES[name]:
        return None
    for label, rule in CHECKS:
        hit = rule.search(text)
        if hit:
            return f"{label} at line {text.count(chr(10), 0, hit.start()) + 1}"
    return None


def git(*args, data=b""):
    return subprocess.run(
        ["git", "--no-replace-objects", "--no-optional-locks", *args], cwd=ROOT,
        check=True, input=data, capture_output=True,
    ).stdout


def index():
    # Use object IDs from the index. A later edit can hide a staged secret on disk.
    entries = []
    for entry in git("ls-files", "--stage", "-z").split(b"\0"):
        if entry:
            meta, name = entry.split(b"\t", 1)
            mode, oid, stage = meta.split()
            if stage != b"0" or mode not in (b"100644", b"100755"):
                raise ValueError("unmerged path, symbolic link or submodule")
            name = name.decode()
            entries.append((name, None if restricted(name) else oid))
    request = b"".join(oid + b"\n" for _, oid in entries if oid)
    stream = BytesIO(git("cat-file", "--batch", data=request) if request else b"")
    for name, oid in entries:
        if oid is None:
            yield name, b""
            continue
        actual, kind, size = stream.readline().split()
        if actual != oid or kind != b"blob":
            raise ValueError("missing blob")
        data = stream.read(int(size))
        if stream.read(1) != b"\n":
            raise ValueError("incomplete blob")
        yield name, data


def worktree():
    paths = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    for raw in paths.split(b"\0"):
        if raw:
            name = raw.decode()
            if restricted(name):
                yield name, b""
                continue
            path = ROOT / name
            if path.resolve(strict=True) != path or not path.is_file():
                raise ValueError("unsafe path")
            yield name, path.read_bytes()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", action="store_true")
    args = parser.parse_args(argv)
    label = "worktree" if args.worktree else "index"
    count = rejected = 0
    try:
        for count, (name, data) in enumerate(worktree() if args.worktree else index(), 1):
            finding = problem(name, data)
            if finding:
                # Even the path can be sensitive. Report its position in git ls-files.
                print(f"{label} file #{count}: {finding}", file=sys.stderr)
                rejected += 1
        if not count:
            raise ValueError("empty snapshot")
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Could not verify all regular files. Check Git, file types and merge state.", file=sys.stderr)
        return 2
    if rejected:
        print(f"Review {rejected} file(s) before publishing.", file=sys.stderr)
        listing = "--cached --others --exclude-standard" if args.worktree else "--stage"
        print(f"Find each file by position in git ls-files {listing}.", file=sys.stderr)
        return 1
    print(f"OK | checked {count} {label} files for common publication risks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
