"""Install the two team knowledge skills for a development user. Python 3.9+."""

import argparse
import hashlib
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLIENTS = {"codex": "CODEX_HOME", "claude": "CLAUDE_CONFIG_DIR", "dsh": "DSH_HOME"}
SKILLS = ("knowledge-use", "knowledge-distill")
START = b"<!-- team-knowledge:begin -->"
END = b"<!-- team-knowledge:end -->"
GUIDANCE = """Use knowledge-use when prior engineering evidence could affect a task, error,
decision, repeated failure or correction. Recheck scope against current facts.
Skip trivial work and repeated searches without new evidence. At a completed
milestone with a reusable finding or correction, apply knowledge-distill once.
Offer factual choices. Never save unapproved drafts or publish automatically.
Use only authorized libraries and never send internal details to a public system."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_path(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_reparse_tag", None) == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1)):
        raise ValueError(f"Refusing a linked target: {path}")


def read_bytes(path):
    check_path(path)
    return path.read_bytes() if path.exists() else None


def files(directory):
    """Read ordinary files without following links or importing caches."""
    check_path(directory)
    if directory.exists():
        for child in sorted(directory.iterdir()):
            check_path(child)
            if child.name == "__pycache__" or child.suffix == ".pyc":
                continue
            if child.is_dir():
                yield from files(child)
            elif child.is_file():
                yield child
            else:
                raise ValueError(f"Unexpected file type: {child}")


def skills_content(base):
    check_path(base)
    result = {}
    for skill in SKILLS:
        for item in files(base / skill):
            result[item.relative_to(base).as_posix()] = item.read_bytes()
    return result


def render(client, home):
    """Keep the source portable and add the checkout location only at installation."""
    content = skills_content(ROOT / "skills")
    for zh, suffix in ((False, ".md"), (True, ".zh-CN.md")):
        instruction = (ROOT / "adapters" / client / ("runtime" + suffix)).read_text("utf-8")
        paths = ("公共库", "本地工具", "用户配置") if zh else ("Public library", "Local helper", "User config")
        values = (ROOT, ROOT / "tools" / "knowledge.py", home / ".team-knowledge" / "config.json")
        if any(any(c in str(path) for c in "\r\n`") for path in values):
            raise ValueError("Cannot safely embed this installation path in Markdown.")
        locations = "\n".join(f"- {label} `{path.as_posix()}`" for label, path in zip(paths, values))
        usage = (
            "从公共库根目录执行以下命令。后续命令同样可在子命令前使用 `--config`。"
            "`tools/` 和 `adapters/` 开头的路径相对于该根目录，`templates/` 相对于当前 Skill。"
            if zh else
            "Run this from the public library root. Place `--config` before any subcommand. "
            "Resolve `tools/` and `adapters/` from this root and `templates/` from the current skill."
        )
        example = f'python -B tools/knowledge.py --config "{values[-1].as_posix()}" libraries'
        footer = f"\n\n{instruction.strip()}\n\n{locations}\n\n{usage}\n\n`{example}`\n".encode()
        for skill in SKILLS:
            key = f"{skill}/SKILL{suffix}"
            if key not in content:
                raise ValueError(f"Missing required skill file: {key}")
            content[key] = content[key].rstrip() + footer
    return content


def guidance_path(client, base, previous):
    allowed = ("CLAUDE.md",) if client == "claude" else ("AGENTS.md",)
    if client == "codex":
        allowed = ("AGENTS.override.md", "AGENTS.md")
    if previous:
        if previous["name"] not in allowed:
            raise ValueError("Invalid managed guidance filename.")
        return base / previous["name"]
    if len(allowed) == 2 and (read_bytes(base / allowed[0]) or b"").strip():
        return base / allowed[0]
    return base / allowed[-1]


def change_guidance(path, old, previous, remove):
    """Only our block belongs to the installer. Preserve surrounding bytes."""
    data = old or b""
    data.decode("utf-8-sig")
    block = START + b"\n" + GUIDANCE.encode() + b"\n" + END + b"\n"
    if previous:
        expected = previous["block"].encode()
        if (not expected.lstrip(b"\r\n").startswith(START) or not expected.rstrip().endswith(END)
                or data.count(START) != 1 or data.count(END) != 1 or data.count(expected) != 1):
            raise ValueError(f"Managed guidance changed: {path}. Reconcile the marked block first.")
        prefix = expected[:expected.index(START)]
        existed = previous["existed"]
        if remove:
            head, _, tail = data.partition(expected)
            # Later appends still need a line boundary when the original had no newline.
            separator = prefix if head and tail and not head.endswith(b"\n") else b""
            result = head + separator + tail
            return (result if existed or result else None), None
    else:
        if START in data or END in data:
            raise ValueError(f"Untracked guidance block in {path}")
        prefix = b"" if not data or data.endswith(b"\n") else b"\n"
        existed = old is not None
    if b"\r\n" in data:
        block = block.replace(b"\n", b"\r\n")
        prefix = prefix.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    block = prefix + block
    result = data.replace(expected, block, 1) if previous else data + block
    return result, {"name": path.name, "existed": existed, "block": block.decode()}


def plan(args, client):
    home = (args.home or Path.home()).expanduser().resolve()
    override = None if args.home else os.environ.get(CLIENTS[client])
    if override and not Path(override).expanduser().is_absolute():
        raise ValueError(f"Use an absolute path for {CLIENTS[client]}")
    base = Path(override).expanduser().absolute() if override else home / ("." + client)
    check_path(base)
    target = base / "skills"
    marker = base / ".team-knowledge-install.json"
    raw = read_bytes(marker)
    state = json.loads(raw) if raw else None
    if args.action != "uninstall":
        other = base / "commands" if client == "claude" else target
        if any((other / f"{name}.md").exists() for name in SKILLS):
            raise ValueError(f"Resolve the same-named command or flat skill in {other} first.")
    if args.action != "uninstall" and client in ("codex", "dsh"):
        agents_home = os.environ.get("DSH_AGENTS_HOME") if client == "dsh" and not args.home else None
        shared = (Path(agents_home).expanduser() if agents_home else home / ".agents") / "skills"
        if shared != target and any(
            (shared / name / "SKILL.md").exists() or (shared / f"{name}.md").exists() for name in SKILLS
        ):
            raise ValueError(f"Duplicate knowledge skill in {shared}. Resolve discovery conflicts first.")
    if state is None:
        if raw is not None or any((target / name).exists() for name in SKILLS):
            raise ValueError(f"Unmanaged installation in {target}. Refusing to replace it.")
        if args.action != "install":
            return [], [], f"{client}: absent"
    current = skills_content(target)
    hashes = {k: digest(v) for k, v in current.items()}
    if state is not None and (state.get("client") != client or hashes != state.get("files")):
        raise ValueError(f"Local changes or incomplete install in {target}. Preserve and reconcile first.")

    previous = state and state.get("guidance")
    remove = args.action == "uninstall"
    desired = {} if remove else render(client, home)
    edits = []
    for name in sorted(set(current) | set(desired)):
        if current.get(name) != desired.get(name):
            edits.append((target / name, current.get(name), desired.get(name)))
    new = None
    if previous or (args.action == "install" and args.with_guidance):
        path = guidance_path(client, base, previous)
        if previous and not remove and path != guidance_path(client, base, None):
            raise ValueError(f"Active global instruction file changed. Uninstall {client} before reinstalling.")
        old = read_bytes(path)
        after, new = change_guidance(path, old, previous, remove)
        if after != old:
            edits.append((path, old, after))
    if args.action == "status":
        info = "update available" if edits else "installed"
        return [], [], f"{client}: {info}, skills={target}, guidance={previous['name'] if previous else 'off'}"

    output = None
    if not remove:
        meta = {"client": client, "files": {k: digest(v) for k, v in desired.items()}, "guidance": new}
        output = (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode()
    if raw != output:
        edits.append((marker, raw, output))
    cleanup = []
    for path, _, data in edits:
        if data is None and target in path.parents:
            parent = path.parent
            while parent != target:
                cleanup.append(parent)
                parent = parent.parent
    info = "removed" if remove else ("installed" if edits else "unchanged")
    return edits, cleanup, f"{client}: {info}, skills={target}, guidance={new['name'] if new else 'off'}"


def replace(path, previous, data):
    if read_bytes(path) != previous:
        raise ValueError(f"Concurrent change in {path}")
    if data is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_bytes(data)
        if previous is not None:
            temp.chmod(stat.S_IMODE(path.stat().st_mode))
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "status", "uninstall"), help="Run install again to update.")
    parser.add_argument("--client", choices=("all", *CLIENTS), default="all")
    parser.add_argument("--home", type=Path, help="Isolated user root. Ignores per-client home overrides.")
    parser.add_argument("--with-guidance", action="store_true", help="Also manage global trigger instructions.")
    args = parser.parse_args()
    if args.with_guidance and args.action != "install":
        parser.error("--with-guidance applies to install only")
    clients = CLIENTS if args.client == "all" else (args.client,)
    plans = [plan(args, client) for client in clients]
    changes = [edit for edits, _, _ in plans for edit in edits]
    if len({p for p, _, _ in changes}) != len(changes):
        raise ValueError("Overlapping client homes. Use distinct user directories.")
    done = []
    try:
        for path, before, after in changes:
            replace(path, before, after)
            done.append((path, before, after))
    except (OSError, ValueError):
        for path, before, after in reversed(done):
            replace(path, after, before)
        raise
    for parent in sorted({p for _, dirs, _ in plans for p in dirs}, key=lambda p: len(p.parts), reverse=True):
        if parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
    for _, _, summary in plans:
        print(summary)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
        sys.exit(f"Installation check failed: {exc}")
