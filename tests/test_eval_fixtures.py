"""Build disposable inputs locally. No client, network, credentials or named commits."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
import fixtures


class FixtureTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "input"
        self.source.mkdir()
        self.dest = self.root / "copy"

    def test_directory_snapshot_and_content_manifest(self):
        self.dest.mkdir()
        (self.source / "empty").mkdir()
        capture = self.source / "工单" / "probe.bin"
        capture.parent.mkdir()
        capture.write_bytes(b"\x00\x14\xfe")
        fixtures.copy_fixture(self.source, self.dest)
        self.assertTrue((self.dest / "empty").is_dir())
        self.assertEqual(fixtures.manifest(self.dest), {
            "工单/probe.bin": "29235f6ba7eec2ff3841c068e89906d10a94b54e49c37b13088d86ba1f9e5f27"
        })
        capture.write_bytes(b"changed")
        self.assertNotEqual(fixtures.manifest(self.dest), fixtures.manifest(self.source))

    def test_do_not_merge_or_leak_local_state(self):
        (self.source / "first.txt").write_text("first")
        self.dest.mkdir()
        existing = self.dest / "first.txt"
        existing.write_text("keep")
        with self.assertRaises(ValueError):
            fixtures.copy_fixture(self.source, self.dest)
        self.assertEqual(existing.read_text(), "keep")
        existing.unlink()
        for name in (".git", ".ENV.local", ".ssh", "auth.json", "server.key"):
            with self.subTest(name=name):
                private = self.source / name
                private.write_text("private")
                with self.assertRaises(ValueError):
                    fixtures.copy_fixture(self.source, self.dest)
                self.assertEqual(list(self.dest.iterdir()), [])
                private.unlink()

    def test_deny_links_even_in_subdirectories(self):
        secret = self.root / "outside"
        secret.write_text("private")
        os.link(secret, self.source / "indirect")
        with self.assertRaises(ValueError):
            fixtures.copy_fixture(self.source, self.dest)
        (self.source / "indirect").unlink()
        if os.name == "nt":
            # Directory junctions do not require Windows developer mode.
            import _winapi
            _winapi.CreateJunction(str(self.root), str(self.source / "linked"))
        else:
            (self.source / "linked").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            fixtures.manifest(self.source)
        with self.assertRaises(ValueError):
            fixtures.copy_fixture(self.source / "linked", self.dest)
        with self.assertRaises(ValueError):
            fixtures.copy_fixture(self.source, self.source / "linked" / "new")
        self.assertFalse((self.root / "new").exists())

    def git(self, *args, data=b""):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.check_output(["git", "-C", str(self.source), *args],
                                       input=data, env=env).strip().decode("ascii")

    def history(self, entries):
        # Anonymous unreachable objects only. Never create a branch or use Git identity.
        lines = []
        for name, mode, content in entries:
            if mode == "160000":
                value = "commit " + "1" * 40
            else:
                value = "blob " + self.git("hash-object", "-w", "--stdin", data=content)
            lines.append(f"{mode} {value}\t{name}\n")
        tree = self.git("mktree", "--missing", data="".join(lines).encode())
        return self.git("hash-object", "--literally", "-t", "commit", "-w", "--stdin",
                        data=f"tree {tree}\n\nfixture\n".encode())

    def test_export_only_original_blobs(self):
        self.git("init", "-q", "--template=", "--object-format=sha1")
        content = b"$Format:%H$\r\n"
        old = self.history([
            (".gitattributes", "100644", b"a export-subst\nb export-ignore\n"),
            ("a", "100755", content), ("b", "100644", b"\x00\xff"),
            ("dep", "160000", None),
        ])
        newer = self.history([("answer", "100644", b"later")])
        replace = self.source / ".git/refs/replace"
        replace.mkdir()
        (replace / old).write_text(newer + "\n")
        (self.source / "a").write_text("dirty")
        with patch.dict(os.environ, GIT_DIR="missing", GIT_OBJECT_DIRECTORY="missing"):
            fixtures.export_git(self.source, old.upper(), self.dest)
        self.assertEqual(set(fixtures.manifest(self.dest)), {".gitattributes", "a", "b"})
        self.assertEqual((self.dest / "a").read_bytes(), content)
        self.assertEqual((self.dest / "b").read_bytes(), b"\x00\xff")
        self.assertEqual(list((self.dest / "dep").iterdir()), [])
        if os.name == "posix":
            self.assertTrue(os.access(self.dest / "a", os.X_OK))

    def cards(self):
        folder = self.source / "knowledge/lab"
        folder.mkdir(parents=True)
        templates = ROOT / "skills/knowledge-distill/templates"
        for suffix in (".md", ".zh-CN.md"):
            full = (templates / ("CARD" + suffix)).read_text("utf8")
            example = full.split("```markdown\n")[1].split("```")[0]
            for key in ("probe", "spare"):
                (folder / (key + suffix)).write_text(
                    example.replace("distinguish-probe-direction", key), encoding="utf8")
        return folder

    def test_toolkit_is_allowlisted_and_library_is_independent(self):
        self.cards()
        (self.source / "knowledge/raw.log").write_text("not a card")
        (self.source / "tools").mkdir()
        (self.source / "tools/knowledge.py").write_text("raise AssertionError()")
        for ids, keys in (([], []), (["probe"], ["probe"]), (None, ["probe", "spare"])):
            with self.subTest(ids=ids):
                dest = self.dest / str(len(keys))
                fixtures.stage_toolkit(ROOT, self.source, dest, ids)
                paths = set(fixtures.manifest(dest))
                self.assertEqual({p for p in paths if p.startswith("knowledge/")},
                                 {"knowledge/lab/" + key + ext for key in keys
                                  for ext in (".md", ".zh-CN.md")})
                code = "tools/knowledge.py"
                self.assertEqual((dest / code).read_bytes(), (ROOT / code).read_bytes())
                self.assertIn("skills/knowledge-use/references/mounted.md", paths)
                self.assertIn("domains/uni-agent/use.md", paths)
                self.assertEqual({p for p in paths if not p.startswith((
                    "skills/knowledge-use/", "domains/", "knowledge/"))},
                    {code, "tools/evidence.py", ".claude-plugin/plugin.json"})

    def test_empty_library_requires_explicit_no_cards_and_missing_pairs_fail(self):
        fixtures.stage_toolkit(ROOT, self.source, self.dest, [])
        self.assertFalse((self.dest / "knowledge").exists())
        (self.source / "knowledge").mkdir()
        trial = self.root / "trial"
        for ids in (None, ["absent"], ["../probe"], "probe"):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                fixtures.stage_toolkit(ROOT, self.source, trial, ids)
            self.assertFalse(trial.exists())
        (self.cards() / "probe.md").unlink()
        with self.assertRaises(ValueError):
            fixtures.stage_toolkit(ROOT, self.source, trial, ["probe"])
        self.assertFalse(trial.exists())

    def test_unsafe_git_entries_and_missing_revisions_never_use_the_worktree(self):
        self.git("init", "-q", "--template=", "--object-format=sha1")
        (self.source / "dirty").write_text("working tree only")
        link = self.history([("outside", "120000", b"../private")])
        sensitive = self.history([(".env", "100644", b"private")])
        wrong_path = self.history([("..\\outside", "100644", b"private")])
        for rev in ("HEAD", link[:10], "a" * 40, link, sensitive, wrong_path):
            with self.subTest(rev=rev), self.assertRaises(ValueError):
                fixtures.export_git(self.source, rev, self.dest)
            self.assertFalse(self.dest.exists())
            self.assertFalse((self.root / "outside").exists())

    def test_explicit_input_cannot_be_git_history_or_credentials(self):
        for name in (".git/objects", ".ssh", ".team-knowledge"):
            with self.subTest(name=name):
                private = self.source / name
                private.mkdir(parents=True)
                (private / "record").write_text("private")
                with self.assertRaises(ValueError):
                    fixtures.copy_fixture(private, self.dest)
                self.assertFalse(self.dest.exists())
