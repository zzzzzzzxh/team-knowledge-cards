"""Codex CLI transport. Use existing sign-in, temporary work and a read-only MCP."""
from datetime import datetime, timezone
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from reader import TOOLS

HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    with path.open("xb") as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True).encode())


def decode(stream, count):
    usage = None
    calls, errors, answer, session = [], [], "", None
    for line in stream.splitlines():
        row = json.loads(line)
        kind = row.get("type")
        if kind == "thread.started":
            session = digest(row["thread_id"].encode())
        if kind in ("error", "turn.failed"):
            errors.append(kind)
        if kind == "turn.completed":
            usage = row.get("usage", {})
        if kind != "item.completed":
            continue
        item = row["item"]
        if item["type"] == "agent_message":
            answer = item["text"]
        elif item["type"] == "tool_call" and item.get("tool") in ("exec", "wait"):
            # CLI orchestration events wrap one or more MCP calls. Do not count
            # them as file reads. Native command_execution remains disallowed.
            continue
        elif item["type"] == "mcp_tool_call":
            if item.get("server") != "workspace" and item["tool"] not in (
                    "list_mcp_resources", "list_mcp_resource_templates"):
                raise ValueError("Unexpected MCP server in evaluation")
            if item["tool"] in TOOLS:
                calls.append(item["tool"])
            elif item["tool"] not in ("list_mcp_resources", "list_mcp_resource_templates"):
                raise ValueError("Unexpected MCP tool in evaluation")
        elif item["type"] not in ("reasoning", "todo_list", "plan_update"):
            raise ValueError("Unexpected tool in evaluation: " + item["type"])
    if usage is None or not answer.strip() or len(calls) != count or "turn.failed" in errors:
        raise ValueError("Incomplete answer or missing trace entries")
    return answer, dict(usage=usage, calls=calls, retry_events=errors, session=session)


def executable():
    direct = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if direct:
        return direct
    if os.name == "nt" and "APPDATA" in os.environ:
        base = Path(os.environ["APPDATA"]) / "npm/node_modules/@openai/codex/node_modules/@openai"
        choices = sorted(base.glob("codex-win32-*/vendor/*/bin/codex.exe"))
        if len(choices) == 1:
            return str(choices[0])
    raise ValueError("Codex CLI executable not found")


@contextmanager
def project_catalog(project, kit):
    """Expose metadata to the real CLI only in the disposable task directory."""
    target = project/".agents"
    if target.exists() or target.is_symlink() or (project/".codex").exists():
        raise ValueError("Unexpected project agent configuration in fixture")
    if not (kit/"skills").is_dir():
        yield
        return
    target.mkdir()
    try:
        shutil.copytree(kit/"skills", target/"skills")
        yield
    finally:
        # This exact directory was created above. Never remove an input or a linked path.
        if target.resolve() != project.resolve()/".agents" or target.is_symlink():
            raise ValueError("Temporary catalog changed location")
        shutil.rmtree(target)


def ask(home, prompt, dest, model, timeout, effort="medium", *, workspace=True):
    """Run a single fresh session. dest is outside home and may contain only approved records."""
    profile, project = home / ".codex", home / "work"
    profile.mkdir(exist_ok=True)
    project.mkdir(exist_ok=True)
    trace = dest / "trace.jsonl"
    trace.touch(exist_ok=False)
    keep = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "PATH", "TEMP", "TMP",
            "HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "NO_PROXY", "SSL_CERT_FILE", "LANG"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(profile),
               PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    cli = executable()
    version = subprocess.check_output([cli, "--version"], cwd=project, env=env, timeout=20,
                                      stderr=subprocess.PIPE).decode().strip()
    argv = [cli, "-a", "never", "exec", "--ephemeral", "--sandbox", "read-only", "--skip-git-repo-check",
            "--ignore-user-config", "--ignore-rules", "--json", "-m", model,
            "-c", "model_reasoning_effort=" + json.dumps(effort), "-c", 'web_search="disabled"']
    for name in ("shell_tool", "unified_exec", "memories", "plugins", "apps", "hooks",
                 "multi_agent", "standalone_web_search", "skill_mcp_dependency_install"):
        argv.extend(["--disable", name])
    start = time.monotonic()
    if workspace:
        args = ["-IB", "-X", "utf8", str(HERE / "reader.py"), str(home), str(trace), str(start)]
        argv.extend(["-c", "mcp_servers.workspace.command=" + json.dumps(sys.executable),
                     "-c", "mcp_servers.workspace.args=" + json.dumps(args),
                     "-c", "mcp_servers.workspace.required=true"])
        for tool in TOOLS:
            argv.extend(["-c", f'mcp_servers.workspace.tools.{tool}.approval_mode="approve"'])
    begin = datetime.now(timezone.utc).isoformat()
    (dest / "prompt.txt").write_bytes(prompt.encode())
    # Keep login in the normal CLI store. Never copy or open its credentials.
    # The temporary project skill directory is independent of that store.
    env["CODEX_HOME"] = str(Path(os.environ.get("CODEX_HOME") or Path.home()/".codex").resolve())
    user_kit = profile/"skills/team-knowledge-cards"
    with project_catalog(project, user_kit), subprocess.Popen(
            argv + ["-"], cwd=project, env=env, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        try:
            stream, err = proc.communicate(prompt.encode(), timeout=timeout)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
            else:
                proc.kill()
            proc.communicate()
            raise ValueError("Codex timed out. Retain this attempt as incomplete.") from None
    elapsed = round(time.monotonic() - start, 3)
    if proc.returncode:
        hint = next((w for w in ("rate limit", "unauthorized", "model is not supported", "429", "authentication",
                                 "MCP", "unrecognized", "unexpected argument", "reconnect")
                     if w.lower().encode() in (err+stream).lower()), "check CLI, model and login")
        raise ValueError(f"Codex failed ({proc.returncode}): {hint}")
    raw = trace.read_bytes()
    # Preserve the visible response for diagnosing incomplete CLI transports.
    # Never retain raw request streams, provider credentials or hidden items.
    visible = []
    tools = []
    for line in stream.splitlines():
        row = json.loads(line)
        if row.get("type") != "item.completed":
            continue
        item = row["item"]
        if item["type"] == "agent_message":
            visible.append(item["text"])
        if item["type"] not in ("agent_message", "reasoning"):
            tools.append({k: v for k, v in item.items() if k in
                          ("type", "name", "tool", "server", "status", "namespace") and isinstance(v, str)})
    write_json(dest/"tools.json", tools)
    try:
        answer, receipt = decode(stream, len(raw.splitlines()))
    except ValueError:
        if visible:
            raw_reply = visible[-1].replace(str(home), "~").replace(str(Path.home()), "~")
            (dest/"incomplete.md").write_bytes(raw_reply.encode())
        raise
    for path in (home, Path.home()):
        answer = answer.replace(str(path), "~").replace(path.as_posix(), "~")
    (dest / "answer.md").write_bytes(answer.encode())
    receipt.update(start=begin, elapsed=elapsed, model=model, effort=effort, cli=version,
                   prompt=digest(prompt.encode()), answer=digest(answer.encode()), trace=digest(raw))
    write_json(dest / "receipt.json", receipt)
    return answer
