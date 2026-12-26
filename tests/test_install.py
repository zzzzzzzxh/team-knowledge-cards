"""CLI tests. Every install targets a disposable user profile."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CLIENTS = {"codex": "AGENTS.md", "claude": "CLAUDE.md", "dsh": "AGENTS.md"}
SKILLS = ("knowledge-use", "knowledge-distill")


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class InstallationTest(unittest.TestCase):
    def setUp(self):
        location = tempfile.TemporaryDirectory()
        self.addCleanup(location.cleanup)
        tmp = Path(location.name).resolve()
        self.repo = tmp / "repo"
        self.home = tmp / "home with spaces"
        self.repo.mkdir()
        self.home.mkdir()
        shutil.copy2(ROOT / "install.py", self.repo)
        self.helper = self.repo / "tools/knowledge.py"
        self.helper.parent.mkdir()
        self.helper.write_text("# synthetic helper\n", encoding="utf8")
        for client in CLIENTS:
            shutil.copytree(ROOT / "adapters" / client, self.repo / "adapters" / client)
        for name in SKILLS:
            folder = self.repo / "skills" / name
            folder.mkdir(parents=True)
            for tag in ("", ".zh-CN"):
                (folder / f"SKILL{tag}.md").write_bytes(
                    f"---\nname: {name}\ndescription: Test.\n---\n\nTest {name}{tag}\n".encode()
                )
        self.config = self.home / ".team-knowledge" / "config.json"
        self.config.parent.mkdir()
        self.config.write_bytes(b'{"private": "do-not-copy"}\n')

    def command(self, action, client="all", *, guidance=False, success=True):
        args = [sys.executable, "-B", "-X", "utf8", self.repo / "install.py", action,
                "--client", client, "--home", self.home]
        if guidance:
            args.append("--with-guidance")
        trap = self.repo / "untouched"
        env = dict(os.environ, CODEX_HOME=str(trap), CLAUDE_CONFIG_DIR=str(trap), DSH_HOME=str(trap))
        result = subprocess.run(args, capture_output=True, encoding="utf8", env=env)
        self.assertFalse(trap.exists())
        self.assertEqual(result.returncode == 0, success, (args, result.stdout, result.stderr))
        return result

    def test_all_clients_idempotent_update_and_uninstall(self):
        original = b"\xef\xbb\xbfCustom preferences\r\nKeep this."
        path = self.home / ".codex" / "AGENTS.override.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(original)
        (path.parent / "AGENTS.md").write_bytes(b"Inactive")
        other = path.parent / "skills" / "other"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_bytes(b"Unrelated")
        before = snapshot(self.home)
        self.command("status")
        self.assertEqual(snapshot(self.home), before)
        self.command("install", guidance=True)
        state = snapshot(self.home)
        for client, guide in CLIENTS.items():
            base = self.home / ("." + client)
            guidefile = path if client == "codex" else base / guide
            self.assertEqual(guidefile.read_bytes().count(b"team-knowledge:begin"), 1)
            for skill in SKILLS:
                dest = base / "skills" / skill
                for name in ("SKILL.md", "SKILL.zh-CN.md"):
                    body = (dest / name).read_text("utf8")
                    self.assertIn(self.config.as_posix(), body)
                    self.assertIn((self.repo / "tools" / "knowledge.py").as_posix(), body)
                    self.assertNotIn("do-not-copy", body)
            self.assertFalse((self.home / ".agents").exists())
        self.assertTrue(path.read_bytes().startswith(original))
        self.command("install", guidance=True)
        self.assertEqual(snapshot(self.home), state)
        source = self.repo / "skills" / SKILLS[0] / "SKILL.md"
        source.write_bytes(source.read_bytes() + b"Updated rule.\n")
        self.assertIn("update available", self.command("status").stdout)
        self.command("install")
        for client in CLIENTS:
            target = self.home / ("." + client) / "skills" / SKILLS[0] / "SKILL.md"
            self.assertIn(b"Updated rule.", target.read_bytes())
        self.command("uninstall")
        self.assertEqual(snapshot(self.home), before)
        self.command("uninstall")
        self.assertEqual(snapshot(self.home), before)

    def test_missing_helper_blocks_status_and_reinstall_but_allows_uninstall(self):
        for client in ("claude", "dsh"):
            with self.subTest(client=client):
                self.command("install", client)
                content = self.helper.read_bytes()
                self.helper.unlink()
                before = snapshot(self.home)
                for action in ("status", "install"):
                    result = self.command(action, client, success=False)
                    self.assertIn("required helper", result.stderr)
                    self.assertNotIn("installed", result.stdout)
                    self.assertEqual(snapshot(self.home), before)
                self.command("uninstall", client)
                self.helper.write_bytes(content)

    @unittest.skipUnless(os.name == "nt", "Windows junction fault injection")
    def test_failed_junction_attempt_is_retryable_and_preserves_foreign_content(self):
        import _winapi

        spec = importlib.util.spec_from_file_location("isolated_install", self.repo / "install.py")
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        skills = self.home / ".claude/skills"
        skills.mkdir(parents=True)
        keep = skills / "unrelated"
        keep.mkdir()
        existing_empty = skills / "empty"
        existing_empty.mkdir()
        (keep / "keep.txt").write_bytes(b"user content")
        argv = [self.repo / "install.py", "install", "--client", "claude",
                "--home", str(self.home), "--link"]

        def partial_create(_source, path):
            Path(path).mkdir()
            raise PermissionError("injected junction failure")

        before = set(skills.iterdir())
        with patch.object(sys, "argv", argv), patch.object(_winapi, "CreateJunction", partial_create):
            for _ in range(2):
                with self.assertRaisesRegex(PermissionError, "injected junction failure"):
                    installer.main()
                self.assertEqual(set(skills.iterdir()), before)
        self.assertEqual((keep / "keep.txt").read_bytes(), b"user content")
        self.assertTrue(existing_empty.is_dir())
        self.assertFalse((skills.parent / ".team-knowledge-install.json").exists())

        def occupied_create(_source, path):
            candidate = Path(path)
            candidate.mkdir()
            (candidate / "keep.txt").write_bytes(b"do not remove")
            raise PermissionError("injected occupied failure")

        with patch.object(sys, "argv", argv), patch.object(_winapi, "CreateJunction", occupied_create):
            with self.assertRaisesRegex(PermissionError, "injected occupied failure"):
                installer.main()
        stage, = set(skills.iterdir()) - before
        self.assertEqual((stage / "junction/keep.txt").read_bytes(), b"do not remove")
        self.assertFalse((skills / "knowledge-use").exists())
        self.command("install", "claude")
        self.assertIn("installed", self.command("status", "claude").stdout)
        self.command("uninstall", "claude")
        self.assertEqual((stage / "junction/keep.txt").read_bytes(), b"do not remove")
        self.assertTrue(existing_empty.is_dir())

    def test_global_rules_opt_in_and_unrelated_edits(self):
        path = self.home / ".claude" / "CLAUDE.md"
        path.parent.mkdir()
        path.write_bytes(b"Existing instructions\n")
        self.command("install", "claude")
        self.assertEqual(path.read_bytes(), b"Existing instructions\n")
        self.assertFalse((self.home / ".codex").exists())
        self.command("install", "claude", guidance=True)
        with path.open("ab") as f:
            f.write(b"Later user instructions\n")
        self.command("uninstall", "claude")
        self.assertEqual(path.read_bytes(), b"Existing instructions\nLater user instructions\n")

    def test_modified_skill_and_changed_guidance_never_overwritten(self):
        for target in ("skills/knowledge-use/SKILL.md", "AGENTS.md"):
            self.command("install", guidance=True)
            path = self.home / ".dsh" / target
            orig = path.read_bytes()
            path.write_bytes(orig.replace(b"knowledge-use", b"my-edited-skill"))
            state = snapshot(self.home)
            for action in ("install", "uninstall", "status"):
                result = self.command(action, success=False)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(snapshot(self.home), state)
            path.write_bytes(orig)
            self.command("uninstall")

    def test_foreign_skill_stops_all_clients_before_writes(self):
        other = self.home / ".dsh" / "skills" / "knowledge-use"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_bytes(b"Non-managed skill")
        before = snapshot(self.home)
        self.command("install", guidance=True, success=False)
        self.assertEqual(snapshot(self.home), before)

    def test_manifest_cannot_redirect_deletion(self):
        self.command("install", "codex", guidance=True)
        marker = self.home / ".codex" / ".team-knowledge-install.json"
        data = json.loads(marker.read_bytes())
        data["guidance"]["name"] = "../.team-knowledge/config.json"
        marker.write_text(json.dumps(data), "utf8")
        state = snapshot(self.home)
        self.command("uninstall", "codex", success=False)
        self.assertEqual(snapshot(self.home), state)

    def test_flat_skill_or_existing_command(self):
        for folder in [".dsh/skills", ".claude/commands"]:
            with self.subTest(folder=folder):
                path = self.home / folder / "knowledge-use.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"belongs to user")
                before = snapshot(self.home)
                self.command("install", success=False)
                self.assertEqual(snapshot(self.home), before)
                path.unlink()

    def test_templates_travel_with_distill_and_are_removed_on_uninstall(self):
        source = self.repo / "skills" / "knowledge-distill" / "templates"
        source.mkdir()
        for name in ("CARD.md", "CARD.zh-CN.md"):
            (source / name).write_text(name, encoding="utf8")
        self.command("install")
        for client in CLIENTS:
            target = self.home / ("." + client) / "skills" / "knowledge-distill" / "templates"
            self.assertEqual(snapshot(source), snapshot(target))
        self.command("uninstall")
        for client in CLIENTS:
            self.assertFalse((self.home / ("." + client) / "skills" / "knowledge-distill").exists())

    def test_relative_environment_override(self):
        env = dict(os.environ, CODEX_HOME="project-relative",
                   HOME=str(self.home), USERPROFILE=str(self.home))
        proc = subprocess.run([sys.executable, "-B", str(self.repo / "install.py"), "install",
                               "--client", "codex"], env=env, cwd=self.repo, capture_output=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(b"absolute path", proc.stderr)
        self.assertFalse((self.repo / "project-relative").exists())

    def test_redirected_client_home_is_rejected(self):
        other = self.repo / "outside"
        other.mkdir()
        link = self.home / ".codex"
        try:
            link.symlink_to(other, target_is_directory=True)
        except OSError:
            if sys.platform != "win32":
                raise
            import _winapi
            _winapi.CreateJunction(str(other), str(link))
        self.command("install", client="codex", success=False)
        self.assertEqual(list(other.iterdir()), [])

    def test_shared_agent_skill_collision(self):
        other = self.home / ".agents" / "skills" / "knowledge-distill"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_bytes(b"Shared")
        before = snapshot(self.home)
        result = self.command("install", guidance=True, success=False)
        self.assertIn("Duplicate", result.stderr)
        self.assertEqual(snapshot(self.home), before)


if __name__ == "__main__":
    unittest.main()
