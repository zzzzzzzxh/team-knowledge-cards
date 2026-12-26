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
GUIDANCE = """Skip all lookup when history is forbidden, sources are restricted,
authorization is missing or the work is unrelated or mechanical.
For integration reviews and runtime or configuration decisions, use knowledge-use
before broad project inspection, even if another review skill applies. Read an
applicable card body or establish that none match. A guide alone is insufficient.
If adopted, cite the ID, observation date and versioned locator. Verify current code.
For each requested command identify its resolved executable AND an operation that
tests its actual dependency in the consumer. Check where setup and validation run
and whether their settings reach that consumer. Give the missing checks if read-only.
At a completed
milestone with a reusable finding or correction, apply knowledge-distill once.
Offer factual choices. Never save unapproved drafts or publish automatically.
Use only authorized libraries and never send internal details to a public system."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def linked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_reparse_tag", None) == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1))


def check_path(path):
    if linked(path):
        raise ValueError(f"Refusing a linked target: {path}")


def create_link(path, source):
    """Link a directory, including on Windows without developer mode."""
    if not source.is_dir() or source.resolve() != source:
        raise ValueError(f"Invalid source directory: {source}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        import _winapi
        # CreateJunction may create a directory before raising. Stage under a
        # directory owned by this attempt and publish with Windows no-replace rename.
        stage = Path(tempfile.mkdtemp(prefix=".team-knowledge-link-", dir=path.parent))
        candidate = stage / "junction"
        created = False
        try:
            _winapi.CreateJunction(str(source), str(candidate))
            created = True
            candidate.rename(path)
        finally:
            if created and linked(candidate):
                check_link(candidate, source)
                candidate.rmdir()
            elif os.path.lexists(candidate):
                # rmdir checks emptiness at removal. Leave reparse points and
                # unexpected files or contents untouched.
                info = candidate.lstat()
                if (stat.S_ISDIR(info.st_mode)
                        and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                    try:
                        candidate.rmdir()
                    except OSError:
                        pass
            try:
                stage.rmdir()
            except OSError:
                pass
    else:
        path.symlink_to(source, target_is_directory=True)


def check_link(path, source):
    if not linked(path):
        raise ValueError(f"Missing or changed link: {path}. Preserve and reconcile it first.")
    raw = os.readlink(path)
    if os.name == "nt" and raw.startswith("\\\\?\\"):
        raw = "\\\\" + raw[8:] if raw.startswith("\\\\?\\UNC\\") else raw[4:]
    if Path(raw) != source or path.resolve() != source:
        raise ValueError(f"Missing or changed link: {path}. Preserve and reconcile it first.")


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


def change_guidance(path, old, previous, remove, link=False):
    """Only our block belongs to the installer. Preserve surrounding bytes."""
    data = old or b""
    data.decode("utf-8-sig")
    note = GUIDANCE
    if link:
        note += f"\nThe team knowledge toolkit root is `{ROOT.as_posix()}`."
    block = START + b"\n" + note.encode() + b"\n" + END + b"\n"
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


def locations(args, client):
    home = (args.home or Path.home()).expanduser().resolve()
    override = None if args.home else os.environ.get(CLIENTS[client])
    if override and not Path(override).expanduser().is_absolute():
        raise ValueError(f"Use an absolute path for {CLIENTS[client]}")
    base = Path(override).expanduser().absolute() if override else home / ("." + client)
    check_path(base)
    target = base / "skills"
    check_path(target)
    shared = None
    if client in ("codex", "dsh"):
        agents = os.environ.get("DSH_AGENTS_HOME") if client == "dsh" and not args.home else None
        shared = (Path(agents).expanduser() if agents else home / ".agents") / "skills"
        if not shared.is_absolute():
            raise ValueError("Use an absolute path for DSH_AGENTS_HOME")
    return home, base, target, shared


def is_plugin(root):
    manifest = root / ".claude-plugin" / "plugin.json"
    if not manifest.is_file() or manifest.resolve() != manifest:
        return False
    try:
        return json.loads(manifest.read_bytes()).get("name") == "team-knowledge-cards"
    except (ValueError, AttributeError):
        return False


def commands(client, *, direct=False, link=False):
    prefix = "$" if client == "codex" else "/"
    if (direct or (link and client == "codex")) and is_plugin(ROOT):
        prefix += "team-knowledge-cards:"
    return " ".join(prefix + name for name in SKILLS)


def direct_checkout(client, root):
    """Recognize only the layouts validated for this toolkit."""
    if client != "codex" and not (client == "claude" and is_plugin(root)):
        return False
    return all((root / "skills" / name / "SKILL.md").is_file() for name in SKILLS)


def preflight(args, clients):
    """Check all destinations before the first edit can change their meaning."""
    layout = {client: locations(args, client) for client in clients}
    for client, (_, base, target, shared) in layout.items():
        real = base.resolve()
        if ROOT == real or ROOT in real.parents:
            raise ValueError(f"Client home inside toolkit: {base}")
        for other, (_, peer, skills, _) in layout.items():
            if other == client:
                continue
            if real == peer.resolve() or skills.resolve() in real.parents or real == skills.resolve():
                raise ValueError(f"Overlapping client homes: {client}, {other}")
            if shared and args.action == "install" and shared.resolve() == skills.resolve():
                raise ValueError(f"Duplicate client and shared discovery paths: {shared}")
        if client in ("codex", "claude") and target.is_dir() and args.action != "uninstall":
            for child in target.iterdir():
                if child.name.startswith(".") or linked(child) or not child.is_dir() or child.resolve() == ROOT:
                    continue
                if direct_checkout(client, child):
                    raise ValueError(f"Another nested checkout is already discoverable in {child}")
    return layout


def require_helper():
    helper = ROOT / "tools" / "knowledge.py"
    if helper.resolve() != helper or not helper.is_file():
        raise ValueError(f"Missing or redirected required helper: {helper}")
    with helper.open("rb") as stream:
        if not stream.read(1):
            raise ValueError(f"Empty required helper: {helper}")


def plan(args, client, location):
    home, base, target, shared = location
    marker = base / ".team-knowledge-install.json"
    raw = read_bytes(marker)
    state = json.loads(raw) if raw else None
    if state is not None and (not isinstance(state, dict) or state.get("client") != client):
        raise ValueError(f"Unexpected install record in {base}")
    if args.action != "uninstall":
        other = base / "commands" if client == "claude" else target
        if any((other / f"{name}.md").exists() for name in SKILLS):
            raise ValueError(f"Resolve the same-named command or flat skill in {other} first.")
    if args.action != "uninstall" and shared:
        if shared != target and any(
            (shared / name / "SKILL.md").exists() or (shared / f"{name}.md").exists() for name in SKILLS
        ):
            raise ValueError(f"Duplicate knowledge skill in {shared}. Resolve discovery conflicts first.")
    direct = ROOT.parent == target.resolve() and direct_checkout(client, ROOT)
    if direct and state is not None and args.action != "uninstall":
        raise ValueError(
            f"Direct checkout and managed entries both present. Review "
            f"uninstall --client {client} --dry-run before removing the managed entries."
        )
    if state is None:
        if raw is not None or any(os.path.lexists(target / name) for name in SKILLS):
            raise ValueError(f"Unmanaged installation in {target}. Refusing to replace it.")
        if direct:
            if args.action != "uninstall":
                require_helper()
            if args.with_guidance:
                raise ValueError("Direct checkout detected. Keep client guidance separate.")
            return [], [], f"{client}: direct checkout at {ROOT}. No copies or links to manage. {commands(client, direct=True)}"
        if args.action != "install":
            return [], [], f"{client}: absent"
    previous = state and state.get("guidance")
    remove = args.action == "uninstall"
    if not remove:
        require_helper()
    edits = []
    link = state.get("mode") == "link" if state else args.link
    if args.link and not link:
        raise ValueError(f"{client} already has managed copies. Uninstall those copies before linking.")
    if link:
        if state and state.get("root") != ROOT.as_posix():
            raise ValueError(f"{client} links belong to a different checkout.")
        for name in SKILLS:
            source = ROOT / "skills" / name
            path = target / name
            if not remove:
                check_path(source / "SKILL.md")
                if source.resolve() != source or not (source / "SKILL.md").is_file():
                    raise ValueError(f"Missing or redirected skill: {source}")
            if state:
                check_link(path, source)
            if remove or not state:
                edits.append((path, source if remove else None, None if remove else source))
    else:
        current = skills_content(target)
        hashes = {k: digest(v) for k, v in current.items()}
        if state and hashes != state.get("files"):
            raise ValueError(f"Local changes or incomplete install in {target}. Preserve and reconcile first.")
        if state:
            # Legacy records lack a root. Verify both previously hashed English footers.
            owner = f"- Public library `{ROOT.as_posix()}`".encode()
            if state.get("root", ROOT.as_posix()) != ROOT.as_posix() or not all(
                owner in current.get(f"{name}/SKILL.md", b"").splitlines() for name in SKILLS
            ):
                raise ValueError(f"{client} copies belong to a different checkout. Use the original checkout.")
        desired = {} if remove else render(client, home)
        for name in sorted(set(current) | set(desired)):
            if current.get(name) != desired.get(name):
                edits.append((target / name, current.get(name), desired.get(name)))
    new = None
    if previous or (args.action == "install" and args.with_guidance):
        path = guidance_path(client, base, previous)
        if previous and not remove and path != guidance_path(client, base, None):
            raise ValueError(f"Active global instruction file changed. Uninstall {client} before reinstalling.")
        old = read_bytes(path)
        after, new = change_guidance(path, old, previous, remove, link)
        if after != old:
            edits.append((path, old, after))
    if args.action == "status":
        info = "update available" if edits else ("linked" if link else "installed")
        return [], [], f"{client}: {info}, skills={target}, guidance={previous['name'] if previous else 'off'} | {commands(client, link=link)}"

    output = None
    if not remove:
        meta = {"client": client, "guidance": new, "root": ROOT.as_posix()}
        if link:
            meta["mode"] = "link"
        else:
            meta["files"] = {k: digest(v) for k, v in desired.items()}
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
    info = "removed" if remove else (("linked" if link else "installed") if edits else "unchanged")
    suffix = "" if remove else " | " + commands(client, link=link)
    return edits, cleanup, f"{client}: {info}, skills={target}, guidance={new['name'] if new else 'off'}{suffix}"


def replace(path, previous, data):
    if isinstance(previous, Path):
        check_link(path, previous)
        # Never traverse the directory. Remove the symlink or the junction itself.
        if path.is_symlink():
            path.unlink()
        else:
            path.rmdir()
        return
    if isinstance(data, Path):
        if os.path.lexists(path):
            raise ValueError(f"Concurrent change in {path}")
        create_link(path, data)
        return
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
    parser.add_argument("--link", action="store_true", help="Link each skill to this checkout instead of copying it.")
    parser.add_argument("--dry-run", action="store_true", help="Preflight and list changes without writing.")
    args = parser.parse_args()
    if args.link and args.action != "install":
        parser.error("--link applies to install only. Status and uninstall detect managed links.")
    if any(c in str(ROOT) for c in "\r\n`"):
        parser.error("Cannot safely embed this checkout path in Markdown.")
    if args.with_guidance and args.action != "install":
        parser.error("--with-guidance applies to install only")
    clients = CLIENTS if args.client == "all" else (args.client,)
    layout = preflight(args, clients)
    plans = [plan(args, client, layout[client]) for client in clients]
    changes = [edit for edits, _, _ in plans for edit in edits]
    if len({p for p, _, _ in changes}) != len(changes):
        raise ValueError("Overlapping client homes. Use distinct user directories.")
    if args.dry_run:
        for path, _, value in changes:
            operation = "remove" if value is None else "write"
            if isinstance(value, Path):
                operation = f"link to {value}"
            print(f"{path}: {operation}")
        if not changes:
            for _, _, summary in plans:
                print(summary)
        return
    done = []
    try:
        for path, before, after in changes:
            replace(path, before, after)
            done.append((path, before, after))
    except (OSError, ValueError) as error:
        failed = []
        for path, before, after in reversed(done):
            try:
                replace(path, after, before)
            except (OSError, ValueError) as rollback_error:
                failed.append(str(rollback_error))
        if failed:
            raise ValueError(f"{error}. Incomplete rollback: {', '.join(failed)}") from error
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
