"""Prepare frozen local inputs. Do not run checkout code or retrieve remote objects."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
from typing import Optional

from cases import knowledge


def _check_name(name):
    lower = name.casefold()
    if (not name or name.endswith((" ", ".")) or re.search(r'[\x00-\x1f<>:"/\\|?*]', name)
            or re.fullmatch(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", lower)
            or lower in {".git", ".ssh", ".aws", ".gnupg", ".codex", ".claude", ".netrc",
                         ".npmrc", ".pypirc", ".git-credentials", ".gitconfig", ".team-knowledge",
                         ".envrc", ".docker", ".kube", ".azure", ".bash_history", ".zsh_history",
                         "auth.json", "credentials.json", "token.json", "secrets.json",
                         "id_rsa", "id_dsa", "id_ed25519", "id_ecdsa"}
            or lower == ".env" or lower.startswith(".env.")
            or lower.endswith((".key", ".pem", ".pfx", ".p12"))):
        raise ValueError("Unsafe or sensitive fixture path")


def _local(path):
    path = Path(os.path.abspath(path))
    if path.drive.startswith("\\\\") or path.resolve() != path or path.is_symlink():
        raise ValueError("Expected a local path without links")
    return path


def _directory(path):
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("Linked fixture path")
    if stat.S_ISDIR(info.st_mode):
        return True
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected a regular file without hard links")
    return False


def _walk(root):
    for path in sorted(root.iterdir()):
        _check_name(path.name)
        directory = _directory(path)
        yield path, directory
        if directory:
            yield from _walk(path)


@contextmanager
def _stage(dest, *sources):
    dest = _local(dest)
    if any(dest == root or root in dest.parents for root in sources):
        raise ValueError("Destination inside the source")
    if dest.exists() and (not _directory(dest) or any(dest.iterdir())):
        raise ValueError("Expected an empty destination")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        yield Path(tmp)
        dest.mkdir(exist_ok=True)
        for child in Path(tmp).iterdir():
            child.rename(dest / child.name)


def manifest(root: Path) -> dict[str, str]:
    """Hash file bytes under their relative POSIX paths. Empty directories have no entry."""
    root = _local(root)
    result = {}
    for path, directory in _walk(root):
        if not directory:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            result[path.relative_to(root).as_posix()] = digest.hexdigest()
    return result


def grading_text_hashes(text):
    """Fingerprints of a text artifact with common line endings and an optional BOM."""
    normalized = text.replace("\r\n", "\n").strip()
    bodies = (normalized, normalized.replace("\n", "\r\n"))
    return {hashlib.sha256((body + suffix).encode(encoding)).hexdigest()
            for body, ending in zip(bodies, ("\n", "\r\n"))
            for suffix in ("", ending)
            for encoding in ("utf-8", "utf-8-sig")}


def check_solver_manifest(files, grading_hashes=()):
    """Reject recognized grader artifacts and exact copies. Review content separately."""
    hidden = {"case.md", "rubric.md", "rubric.yaml", "rubric.json", "criteria.md",
              "checks.py", "answer.md", "answer.txt", "ballot.json"}
    if not files or any(h in grading_hashes
                        or set(PurePosixPath(n.casefold()).parts) & {"evals", "knowledge", "private", "sealed"}
                        or PurePosixPath(n.casefold()).name in hidden for n, h in files.items()):
        raise ValueError("Expected nonempty answering inputs without grading artifacts")


def _selected_files(source, files):
    seen = set()
    for name in files:
        path = PurePosixPath(name)
        if path.is_absolute() or not path.parts or path.as_posix() != name:
            raise ValueError("Use explicit relative POSIX file paths")
        for part in path.parts:
            _check_name(part)
        key = name.casefold()
        if key in seen:
            raise ValueError("Duplicate answering path")
        seen.add(key)
        check_solver_manifest({name: None})
        current = source
        for index, part in enumerate(path.parts):
            current /= part
            if _directory(current) != (index < len(path.parts) - 1):
                raise ValueError("Expected an explicit fixture file")
        yield current, False


def copy_fixture(source: Path, dest: Path, *, files=None) -> None:
    """Snapshot an approved directory or just its explicitly selected files."""
    source = _local(source)
    for name in source.parts[1:]:
        _check_name(name)
    with _stage(dest, source) as stage:
        entries = _walk(source) if files is None else _selected_files(source, files)
        for path, directory in entries:
            target = stage / path.relative_to(source)
            if directory:
                target.mkdir()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                if os.name == "posix" and path.stat().st_mode & 0o111:
                    target.chmod(0o755)


def export_git(repo: Path, revision: str, dest: Path) -> None:
    """Export a full commit ID from a local checkout. Gitlinks stay empty."""
    revision = revision.lower()
    if not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", revision):
        raise ValueError("Expected a full commit ID")
    repo = _local(repo)
    git_dir = _local(repo / ".git")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")

    def git(*args, data=b"", output=subprocess.PIPE):
        # Explicit git-dir avoids discovery of a parent repository. Do not use
        # checkout or archive: either can transform the committed bytes.
        command = ["git", "--no-lazy-fetch", "--no-replace-objects",
                   "--git-dir=" + str(git_dir), *args]
        result = subprocess.run(command, input=data, env=env, stdout=output, stderr=subprocess.PIPE)
        if result.returncode:
            raise ValueError("Local Git read failed. Check objects and --no-lazy-fetch support")
        return result.stdout

    with _stage(dest, repo) as stage:
        key = revision.encode()
        if git("cat-file", "--batch-check=%(objectname) %(objecttype)",
               data=key + b"\n").strip() != key + b" commit":
            raise ValueError("Exact commit unavailable locally")
        blobs = []
        for record in git("ls-tree", "--full-tree", "-rz", revision).split(b"\0"):
            if not record:
                continue
            meta, raw = record.split(b"\t", 1)
            mode, kind, oid = meta.split()
            parts = raw.decode().split("/")
            for name in parts:
                _check_name(name)
            target = stage.joinpath(*parts)
            if (mode, kind) == (b"160000", b"commit"):
                target.mkdir(parents=True)
            elif kind == b"blob" and mode in (b"100644", b"100755"):
                target.parent.mkdir(parents=True, exist_ok=True)
                blobs.append((oid, target, mode))
            else:
                raise ValueError("Unsupported Git entry (e.g. symlink)")

        # One batch, bounded memory even for large binary attachments.
        with tempfile.TemporaryFile() as stream:
            git("cat-file", "--batch", data=b"".join(oid + b"\n" for oid, _, _ in blobs),
                output=stream)
            stream.seek(0)
            for oid, target, mode in blobs:
                actual, kind, size = stream.readline().split()
                if actual != oid or kind != b"blob":
                    raise ValueError("Unexpected Git object")
                remaining = int(size)
                with target.open("xb") as out:
                    while remaining:
                        chunk = stream.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError("Incomplete Git blob")
                        out.write(chunk)
                        remaining -= len(chunk)
                if stream.read(1) != b"\n":
                    raise ValueError("Invalid Git batch response")
                if mode == b"100755" and os.name == "posix":
                    target.chmod(0o755)


def _markdown(base):
    for path, directory in _walk(_local(base)):
        if (not directory and path.suffix == ".md"
                and not any(p.startswith(".") for p in path.relative_to(base).parts)):
            yield path


def stage_toolkit(toolkit: Path, library: Path, dest: Path, ids: Optional[list[str]]) -> None:
    """Stage the use skill plus no cards ([]), selected pairs or the whole library (None)."""
    toolkit, library = _local(toolkit), _local(library)
    if ids is not None and (not isinstance(ids, list) or not all(
            isinstance(key, str) and knowledge.SLUG.fullmatch(key) for key in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("Expected distinct card IDs")
    with _stage(dest, toolkit, library) as stage:
        def include(root, path):
            if _directory(_local(path)):
                raise ValueError("Expected a file")
            target = stage / path.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)

        for name in ("tools/knowledge.py", "tools/evidence.py", ".claude-plugin/plugin.json"):
            include(toolkit, toolkit / name)
        skill = toolkit / "skills/knowledge-use"
        for path in _markdown(skill):
            if path.name in ("SKILL.md", "SKILL.zh-CN.md") or skill / "references" in path.parents:
                include(toolkit, path)
        if not (stage / "skills/knowledge-use/SKILL.md").is_file():
            raise ValueError("Missing knowledge-use skill")
        for path in _markdown(toolkit / "domains"):
            include(toolkit, path)
        if ids == []:
            return
        for path in _markdown(library / "knowledge"):
            if ids is None or path.stem.removesuffix(".zh-CN") in ids:
                include(library, path)
        # Use the evaluator's own parser. Input libraries never supply code.
        cards = knowledge.lookup_groups(stage, "public")
        if not cards or (ids is not None and set(cards) != set(ids)):
            raise ValueError("Requested cards unavailable")
