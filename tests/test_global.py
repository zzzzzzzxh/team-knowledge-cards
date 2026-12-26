"""User-level links must never edit the checkout, a project or a foreign skill."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
CLIENTS = ("codex", "claude", "dsh")
NAMES = ("knowledge-distill", "knowledge-use")


class GlobalSkills(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name).resolve()
        self.home = folder / "profile"
        self.home.mkdir()
        self.repo = self.home / "a checkout with spaces"
        self.project = folder / "business"
        self.project.mkdir()
        for item in ("adapters", "skills", "tools"):
            shutil.copytree(ROOT / item, self.repo / item, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(ROOT / "install.py", self.repo / "install.py")
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        for key in ("CODEX_HOME", "CLAUDE_CONFIG_DIR", "DSH_HOME", "DSH_AGENTS_HOME"):
            self.env.pop(key, None)

    def invoke(self, *args, ok=True, env=None):
        run = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", self.repo / "install.py", *args],
            cwd=self.project,
            env=env or self.env,
            capture_output=True,
            encoding="utf8",
        )
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(run.returncode == 0, ok, run.stderr)
        self.assertFalse(list(self.project.iterdir()))
        return run.stdout if ok else run.stderr

    def test_plan_then_link_once_for_all_projects(self):
        plan = self.invoke("install", "--link", "--dry-run")
        self.assertIn("knowledge-use", plan)
        self.assertIn("knowledge-distill", plan)
        self.assertEqual(list(self.home.iterdir()), [self.repo])
        self.invoke("install", "--link")
        self.assertEqual(self.invoke("status").count("linked"), 3)
        self.assertIn("unchanged", self.invoke("install", "--link"))
        seen = {}
        for client in CLIENTS:
            location = self.home / ("." + client)
            manifest = location / ".team-knowledge-install.json"
            self.assertEqual(json.loads(manifest.read_bytes())["root"], self.repo.as_posix())
            self.assertFalse((location / "AGENTS.md").exists())
            self.assertFalse((location / "CLAUDE.md").exists())
            for name in NAMES:
                target = location / "skills" / name
                self.assertTrue(target.samefile(self.repo / "skills" / name))
                seen[client, name] = target
        changed = self.repo / "skills" / NAMES[0] / "SKILL.md"
        changed.write_bytes(changed.read_bytes() + b"\nSecond revision.\n")
        self.assertTrue(
            all(
                (seen[c, NAMES[0]] / "SKILL.md").read_bytes().endswith(b"Second revision.\n")
                for c in CLIENTS
            )
        )
        self.invoke("uninstall", "--dry-run")
        self.assertTrue(all(x.is_dir() for x in seen.values()))
        self.invoke("uninstall")
        self.assertTrue(all(not os.path.lexists(x) for x in seen.values()))
        self.assertTrue(changed.is_file())
        self.assertEqual(self.invoke("status").count("absent"), 3)

    def test_explicit_opt_in_guidance_preserves_existing_text(self):
        guide = self.home / ".claude" / "CLAUDE.md"
        guide.parent.mkdir()
        original = b"local rules\r\n"
        guide.write_bytes(original)
        self.invoke("install", "--client", "claude", "--link", "--with-guidance")
        self.assertIn(self.repo.as_posix().encode(), guide.read_bytes())
        self.invoke("uninstall", "--client", "claude")
        self.assertEqual(guide.read_bytes(), original)

    def test_preflight_conflict_aborts_without_partial_changes(self):
        path = self.home / ".dsh" / "skills" / NAMES[0] / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"foreign")
        self.invoke("install", "--link", ok=False)
        self.assertFalse((self.home / ".codex").exists())
        self.assertEqual(path.read_bytes(), b"foreign")

    def test_replaced_directory_is_never_unlinked(self):
        self.invoke("install", "--link")
        target = self.home / ".dsh" / "skills" / NAMES[1]
        target.unlink() if target.is_symlink() else target.rmdir()
        target.mkdir()
        (target / "protected").write_text("new owner", encoding="utf8")
        for action in ("status", "uninstall", "install"):
            self.invoke(action, ok=False)
        self.assertEqual((target / "protected").read_text("utf8"), "new owner")
        self.assertTrue((self.home / ".codex" / "skills" / NAMES[0]).exists())

    def test_manifest_cannot_point_to_another_checkout(self):
        self.invoke("install", "--link")
        state = self.home / ".dsh/.team-knowledge-install.json"
        obj = json.loads(state.read_bytes())
        obj["root"] = self.project.as_posix()
        state.write_text(json.dumps(obj), encoding="utf8")
        self.invoke("uninstall", ok=False)
        self.assertTrue((self.home / ".dsh/skills" / NAMES[0]).exists())

    def test_direct_codex_clone_is_not_double_registered_or_removed(self):
        path = self.home / ".codex/skills/team-knowledge-cards"
        shutil.copytree(self.repo, path)
        self.repo = path
        self.assertIn("direct", self.invoke("status", "--client", "codex"))
        for flag in ([], ["--link"]):
            self.invoke("install", "--client", "codex", *flag)
            self.assertEqual(list(path.parent.iterdir()), [path])
        self.invoke("uninstall", "--client", "codex")
        self.assertTrue((path / "skills" / NAMES[0] / "SKILL.md").is_file())

    def test_claude_plugin_checkout_is_not_registered_twice(self):
        path = self.home / ".claude/skills/team-knowledge-cards"
        shutil.copytree(self.repo, path)
        shutil.copytree(ROOT / ".claude-plugin", path / ".claude-plugin")
        self.repo = path
        self.assertIn("direct", self.invoke("status", "--client", "claude"))
        self.invoke("install", "--link")
        self.assertEqual(list(path.parent.iterdir()), [path])
        self.invoke("uninstall")
        self.assertTrue((path / "skills" / NAMES[0] / "SKILL.md").is_file())

    def test_plugin_added_to_existing_checkout_does_not_hide_managed_entries(self):
        dest = self.home / ".claude/skills/team-knowledge-cards"
        shutil.copytree(self.repo, dest)
        self.repo = dest
        self.invoke("install", "--client", "claude")
        shutil.copytree(ROOT / ".claude-plugin", dest / ".claude-plugin")
        for action in ["status", "install"]:
            message = self.invoke(action, "--client", "claude", ok=False)
            self.assertIn("uninstall --client claude", message)
        self.invoke("uninstall", "--client", "claude")
        self.assertIn("direct", self.invoke("status", "--client", "claude"))
        self.assertTrue((dest / "skills" / NAMES[1] / "SKILL.md").is_file())

    def test_existing_copy_not_converted_by_link_option(self):
        self.invoke("install", "--client", "claude")
        self.invoke("install", "--client", "claude", "--link", ok=False)
        self.assertIn("installed", self.invoke("status", "--client", "claude"))
        self.invoke("uninstall", "--client", "claude")

    def test_copies_belong_to_one_checkout_including_legacy_installs(self):
        owner = self.repo
        other = self.home / "another"
        shutil.copytree(owner, other)
        manifest = self.home / ".codex/.team-knowledge-install.json"
        self.invoke("install", "--client", "codex")
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                state = json.loads(manifest.read_bytes())
                if legacy:
                    state.pop("root", None)
                    manifest.write_text(json.dumps(state), encoding="utf8")
                before = manifest.read_bytes()
                self.repo = other
                for action in ("status", "install", "uninstall"):
                    self.invoke(action, "--client", "codex", ok=False)
                    self.assertEqual(manifest.read_bytes(), before)
                self.repo = owner
                self.invoke("install", "--client", "codex")
                self.assertEqual(json.loads(manifest.read_bytes())["root"], owner.as_posix())
        self.invoke("uninstall", "--client", "codex")

    def test_codex_command_tracks_plugin_namespace_in_link_mode_only(self):
        shutil.copytree(ROOT / ".claude-plugin", self.repo / ".claude-plugin")
        script = self.repo / "adapters/codex/invoke.py"
        for flag, prefix in ((["--link"], "$team-knowledge-cards:"), ([], "$")):
            output = self.invoke("install", "--client", "codex", *flag)
            for skill in NAMES:
                self.assertIn(prefix + skill, output)
                for alias in ("/", "/team-knowledge-cards:"):
                    text = subprocess.check_output(
                        [sys.executable, "-B", script, "--print", alias + skill, "demo"],
                        cwd=self.project, env=self.env, encoding="utf8"
                    )
                    self.assertEqual(text.strip(), prefix + skill + " demo")
            self.invoke("uninstall", "--client", "codex")

    def test_codex_adapter_cannot_send_a_task_to_another_checkout(self):
        shutil.copytree(ROOT / ".claude-plugin", self.repo / ".claude-plugin")
        other = self.home / "other"
        shutil.copytree(self.repo, other)
        for flag in ([], ["--link"]):
            self.invoke("install", "--client", "codex", *flag)
            reply = subprocess.run(
                [sys.executable, "-B", other / "adapters/codex/invoke.py", "--print",
                 "/knowledge-use", "sample-input"],
                cwd=self.project, env=self.env, capture_output=True, encoding="utf8",
            )
            self.assertNotEqual(reply.returncode, 0)
            self.assertFalse(reply.stdout)
            self.assertNotIn("sample-input", reply.stderr)
            self.assertNotIn("Traceback", reply.stderr)
            self.invoke("uninstall", "--client", "codex")

    def test_link_error_rolls_back_prior_links(self):
        spec = importlib.util.spec_from_file_location("installer", self.repo / "install.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        real = module.create_link
        calls = []

        def fail_second(path, target):
            calls.append(path)
            if len(calls) == 2:
                raise OSError("failed link")
            return real(path, target)

        with patch.object(module, "create_link", fail_second), patch.object(
            sys, "argv", ["install.py", "install", "--home", str(self.home), "--link"]
        ):
            with self.assertRaises(OSError):
                module.main()
        self.assertEqual(len(calls), 2)
        self.assertFalse(any(os.path.lexists(path) for path in calls))
        self.assertTrue(all((self.repo / "skills" / n / "SKILL.md").is_file() for n in NAMES))
