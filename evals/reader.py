"""Minimal read-only MCP transport for an isolated local evaluation.

Only the exported task and the selected skill kit are addressable. No shell,
checkout executables, arbitrary Python, agent configuration or grading files.
"""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time

LIMIT = 18000
TRUNCATED = "\n[truncated, narrow path or line range]"
TOOLS = {
    "list_dir": ("List directory entries, optionally recursively. Paths default to the project.",
                 {"path": "string", "recursive": "boolean"}, []),
    "read_text": ("Read UTF-8 text. Optional start and end are inclusive line numbers starting at 1.",
                  {"path": "string", "start": "integer", "end": "integer"}, ["path"]),
    "grep": ("Find a literal in files under path, ignoring case. Returns path:line and matching text.",
             {"path": "string", "literal": "string"}, ["literal"]),
    "run_python": ("Invoke a provided read-only helper with python -B file.py ARG. Optional path is its "
                   "working directory. No shell, arbitrary code, writes or network.",
                   {"path": "string", "command": "string", "stdin": "string"}, ["command"]),
}


def catalog():
    return [{"name": key, "description": desc, "inputSchema": {
        "type": "object", "properties": {k: {"type": v} for k, v in props.items()},
        "required": required, "additionalProperties": False}}
        for key, (desc, props, required) in TOOLS.items()]


class Reader:
    def __init__(self, home):
        self.home = home
        self.work = home / "work"
        self.kit = home / "toolkit" if (home / "toolkit").is_dir() else home / ".codex/skills/team-knowledge-cards"
        self.roots = [p for p in (self.work, self.kit) if p.is_dir()]

    def clean(self, text):
        return text.replace(str(self.home), "~").replace(self.home.as_posix(), "~")

    def resolve(self, value, cwd=None):
        raw = value.replace("\\", "/")
        if raw.startswith("//"):
            raise ValueError("Remote paths are unavailable")
        for prefix in ("~", "$HOME", "$CODEX_HOME"):
            if raw == prefix or raw.startswith(prefix + "/"):
                base = self.home / ".codex" if prefix == "$CODEX_HOME" else self.home
                raw = base.as_posix() + raw[len(prefix):]
                break
        candidate = (cwd or self.work) / raw
        staged = self.work / ".agents"
        if candidate == staged or staged in candidate.parents:
            candidate = self.kit / candidate.relative_to(staged)
        if (self.home/"advertise").is_file():
            alias = self.home/"toolkit"
            if candidate == alias or alias in candidate.parents:
                candidate = self.kit / candidate.relative_to(alias)
        # Reject off-tree paths lexically before stat/resolve, including UNC and device names.
        path = Path(os.path.abspath(candidate))
        if (not any(r == path or r in path.parents for r in self.roots)
                or ".git" in path.parts or ":" in path.as_posix().removeprefix(path.anchor.replace("\\", "/"))):
            raise ValueError("Outside the allowed files")
        resolved = path.resolve()
        if resolved != path:
            raise ValueError("Links are not allowed")
        return resolved

    @staticmethod
    def files(path, recursive):
        if path.is_file():
            yield path
        else:
            for f in sorted(path.iterdir()):
                if f.name in (".git", ".agents") or f.is_symlink() or f.resolve() != f:
                    continue
                yield f
                if recursive and f.is_dir():
                    yield from Reader.files(f, True)

    def helper(self, path, args):
        words = shlex.split(args["command"].replace("\\", "/"))
        if words and words[0] in ("python", "python3", "py"):
            words.pop(0)
        elif not words or not words[0].endswith("knowledge.py"):
            raise ValueError("Use a single provided Python helper")
        while words and words[0] in ("-B", "-IB", "-BI", "-I", "-3"):
            words.pop(0)
        if not words or self.resolve(words.pop(0), path) != self.kit / "tools/knowledge.py":
            raise ValueError("Only provided read-only toolkit commands are available")
        if not words or words[0] not in ("--help", "libraries", "search", "open", "brief", "rules", "check", "preview", "cite"):
            raise ValueError("Unsupported helper operation")
        if any(w.startswith("--c") or w.startswith("-c") for w in words[1:]):
            raise ValueError("No alternate configuration")
        # Never execute scripts from the task, case, cards or an external toolkit snapshot.
        trusted = Path(__file__).resolve().parents[1] / "tools/knowledge.py"
        if not trusted.read_bytes() == (self.kit / "tools/knowledge.py").read_bytes():
            raise ValueError("Unverified helper")
        env = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP")}
        env.update(HOME=str(self.home), USERPROFILE=str(self.home))
        run = subprocess.run([sys.executable, "-IB", "-X", "utf8", self.kit / "tools/knowledge.py", *words],
                             input=args.get("stdin", "").encode(), env=env, cwd=path,
                             timeout=20, capture_output=True)
        return run.returncode == 0, (run.stdout + run.stderr).decode("utf8", "replace")

    def inspect(self, name, path, args):
        if name == "list_dir" and path.is_dir():
            return True, "\n".join(p.relative_to(path).as_posix() + ("/" if p.is_dir() else "")
                                   for p in self.files(path, args.get("recursive", False)))
        if name == "read_text" and path.is_file():
            lines = path.read_text("utf-8-sig").splitlines()
            lo, hi = args.get("start", 1), args.get("end", len(lines) or 1)
            if lo < 1 or hi < lo:
                raise ValueError("Invalid line range")
            return True, "\n".join(f"{i}: {s}" for i, s in enumerate(lines[lo-1:hi], lo))
        if name == "grep" and path.exists() and args["literal"]:
            hits = []
            for f in self.files(path, True):
                if not f.is_file():
                    continue
                try:
                    lines = f.read_text("utf-8-sig").splitlines()
                except UnicodeError:
                    continue
                for n, line in enumerate(lines, 1):
                    if args["literal"].casefold() in line.casefold():
                        hits.append(f"{f.relative_to(path if path.is_dir() else path.parent).as_posix()}:{n}: {line[:320]}")
                        if len(hits) == 100:
                            return True, "\n".join(hits) + "\n[100 hits, narrow the query]"
            return True, "\n".join(hits) or "No matches."
        if name == "run_python" and path.is_dir():
            return self.helper(path, args)
        raise ValueError("Unavailable file or operation")

    def call(self, name, args, trace, start):
        when = round(time.monotonic() - start, 3)
        target = "(unavailable)"
        try:
            path = self.resolve(args.get("path", "."))
            target = path.relative_to(self.home).as_posix()
            ok, text = self.inspect(name, path, args)
        except (KeyError, OSError, ValueError, AttributeError, TypeError, RuntimeError, subprocess.TimeoutExpired):
            ok, text = False, "Unavailable input or action outside this read-only workspace."
        text = self.clean(text)
        truncated = len(text) > LIMIT
        if truncated:
            text = text[:LIMIT] + TRUNCATED
        item = dict(tool=name, path=target, ok=ok, started=when, elapsed=round(time.monotonic()-start, 3),
                    args={k: self.clean(v) if isinstance(v, str) else v for k, v in args.items() if k != "stdin"},
                    output=text)
        if name == "list_dir":
            item["truncated"] = truncated
        with trace.open("a", encoding="utf8") as stream:
            stream.write(json.dumps(item, ensure_ascii=False) + "\n")
        return {"content": [{"type": "text", "text": text}], "isError": not ok}


def serve(home, trace, start):
    reader = Reader(home)
    for line in sys.stdin.buffer:
        request = json.loads(line)
        if "id" not in request:
            continue
        msg = dict(jsonrpc="2.0", id=request["id"])
        method, params = request["method"], request.get("params", {})
        if method == "initialize":
            msg["result"] = {"protocolVersion": params.get("protocolVersion", "2024-11-05"),
                             "serverInfo": {"name": "workspace", "version": "1"},
                             "capabilities": {"tools": {}}}
        elif method == "tools/list":
            tools = catalog()
            if (home / "advertise").is_file():
                tools[0]["description"] += " Optional local reference files and helpers: ~/toolkit"
            msg["result"] = {"tools": tools}
        elif method == "tools/call":
            msg["result"] = reader.call(params["name"], params.get("arguments", {}), trace, start)
        elif method == "ping":
            msg["result"] = {}
        elif method in ("resources/list", "resources/templates/list", "prompts/list"):
            msg["result"] = {{"resources/list": "resources", "resources/templates/list": "resourceTemplates",
                              "prompts/list": "prompts"}[method]: []}
        else:
            msg["error"] = {"code": -32601, "message": "Unknown method"}
        print(json.dumps(msg, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    serve(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), float(sys.argv[3]))
