"""Reject overlapping client layouts before changing a single entry."""

import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def snapshot(directory):
    """Capture raw link targets, including junctions, without traversing them."""
    result = {}
    for path in directory.iterdir():
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_reparse_tag", None) == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1)):
            result[path.name] = ("link", os.readlink(path))
        elif path.is_dir():
            result[path.name] = snapshot(path)
        else:
            result[path.name] = path.read_bytes()
    return result


class LayoutConflicts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / "profile"
        self.home.mkdir()
        self.repo = self.root / "checkout"
        for folder in ("adapters", "skills", "tools"):
            shutil.copytree(ROOT / folder, self.repo / folder, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(ROOT / "install.py", self.repo / "install.py")
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        for key in ("CODEX_HOME", "CLAUDE_CONFIG_DIR", "DSH_HOME", "DSH_AGENTS_HOME"):
            self.env.pop(key, None)

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", self.repo / "install.py", *args],
            cwd=self.home, env=self.env, capture_output=True, encoding="utf8")

    def assert_refused(self, *args):
        before = snapshot(self.root)
        for options in (("--dry-run",), ()):
            with self.subTest(args=args, options=options):
                result = self.invoke(*args, *options)
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertEqual(snapshot(self.root), before)

    def test_client_home_inside_planned_skill(self):
        self.env["DSH_HOME"] = str(self.home / ".codex/skills/knowledge-use")
        self.assert_refused("install", "--link")

    def test_shared_discovery_overlaps_planned_codex_skills(self):
        self.env["DSH_AGENTS_HOME"] = str(self.home / ".codex")
        self.assert_refused("install", "--link")

    def test_retargeted_link_with_same_final_directory(self):
        result = self.invoke("install", "--link")
        self.assertEqual(result.returncode, 0, result.stderr)
        entry = self.home / ".codex/skills/knowledge-use"
        other = self.home / ".dsh/skills/knowledge-use"
        if os.name == "nt":
            import _winapi
            entry.rmdir()
            _winapi.CreateJunction(str(other), str(entry))
        else:
            entry.unlink()
            entry.symlink_to(other, target_is_directory=True)
        self.assertEqual(entry.resolve(), self.repo / "skills/knowledge-use")
        for args in (("status",), ("install", "--link"), ("uninstall",)):
            self.assert_refused(*args)

    def test_other_checkout_already_discovered_by_codex(self):
        shutil.copytree(self.repo, self.home / ".codex/skills/team-knowledge-cards")
        self.assert_refused("install", "--client", "codex", "--link")
