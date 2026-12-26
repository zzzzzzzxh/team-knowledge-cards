"""Exercise the publication check without changing any Git index or identity."""
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_public as guard
sys.path.pop(0)


class PublicCheckTests(unittest.TestCase):
    def test_public_sources_and_documented_paths(self):
        for name in ["docs/说明.md", "tools/evidence.py", ".claude-plugin/plugin.json",
                     ".github/workflows/check.yml", "LICENSE"]:
            with self.subTest(name=name):
                self.assertFalse(guard.problem(name, b"https://github.com/example/project"))

    def test_private_or_unreviewable_files(self):
        for name in ["docs/raw/a.md", "docs/PRIVATE.md", "data/sealed-case.md",
                     ".team-knowledge/config.md", "sessions/notes.md", "trajectories/x.md",
                     "examples/rollout-123.md", "evals/secret.md", "private_library/x.md",
                     "records/history.jsonl", ".env.dev", "token.json", "logs/events.md",
                     "run.log", "answers.json", "backup.zip", "evals/results/summary.md",
                     "foo/.ssh/config.md", "auth.json", "keys/service.pem"]:
            with self.subTest(name=name):
                self.assertTrue(guard.problem(name, b"ok"))
        for data in (b"binary\x00text", b"\xff"):
            self.assertTrue(guard.problem("docs/a.md", data))

    def test_sensitive_values_and_transcript_formats(self):
        snippets = [
            "ghp_" + "x" * 30, "github_pat_" + "y" * 60, "sk-" + "z" * 36,
            "-----BEGIN " + "OPENSSH PRIVATE KEY-----",
            "Authorization: " + "Bearer " + "fake-sample",
            "api_key" + "=test.not-a-secret", "token" + ": abcdefghijk",
            "SERVICE_API_KEY" + "=dummy-value", "PROJECT_TOKEN" + "=dummy-value",
            '{"password"' + ':"unpublished"}', "someone" + "@example.test",
            "ssh://alice" + "@build-host", "https://a:b" + "@example.test",
            "10." + "54.1.2", "172." + "31.2.3", "192." + "168.1.3",
            "https://host" + ".internal", "remote" + "123",
            "C:" + "\\Users\\sample\\workspace", "D:/" + "workspace/project",
            "/home" + "/sample/notes", "/mnt" + "/private",
            '{"role"' + ':"user","content":"hidden"}', '{"type"' + ':"session_meta"}',
            '{"type"' + ':"response_item"}', '{"type"' + ':"function_call_output"}',
            '{"method"' + ':"tools/call"}', '{"type"' + ':"item.completed"}',
            "User" + ": private question\nAssistant" + ": private response",
            "Tool " + "output: private response", "Process exited " + "with code 1",
            "Wall " + "time: 0.44 seconds", "L33#2 " + "assistant\nexample",
        ]
        for number, snippet in enumerate(snippets):
            with self.subTest(number=number):
                self.assertTrue(guard.problem("docs/a.md", snippet.encode()))
                self.assertTrue(guard.problem("tests/test_other.py", snippet.encode()))

    def test_only_reviewed_synthetic_fixtures_are_exempt(self):
        name = "tests/test_knowledge.py"
        data = (ROOT / name).read_bytes()
        self.assertFalse(guard.problem(name, data))
        self.assertTrue(guard.problem("tests/test_copy.py", data))
        for old, new in [(b"syntheticExample", b"notReviewedHere"), (b"test-plain", b"private-record")]:
            changed = data.replace(old, new)
            self.assertNotEqual(data, changed)
            self.assertTrue(guard.problem(name, changed))

    def test_staged_blob_wins_over_a_clean_working_copy_and_diagnostics_are_redacted(self):
        digest = b"a" * 40
        data = b"password" + b"=never-show-me"
        entries = b"100644 " + digest + b" 0\tREADME.md\0"
        batch = digest + b" blob " + str(len(data)).encode() + b"\n" + data + b"\n"
        output = io.StringIO()
        with patch.object(guard, "git", side_effect=[entries, batch]) as git, \
                contextlib.redirect_stderr(output), contextlib.redirect_stdout(output):
            self.assertNotEqual(guard.main([]), 0)
        self.assertIn("--stage", git.call_args_list[0].args)
        self.assertEqual(git.call_args_list[1].kwargs["data"], digest + b"\n")
        self.assertIn("credential", output.getvalue())
        self.assertNotIn("never-show-me", output.getvalue())

    def test_restricted_paths_are_rejected_without_reading_them(self):
        entry = b"100644 " + b"a" * 40 + b" 0\traw/never-show.md\0"
        for args, paths in [([], entry), (["--worktree"], entry.split(b"\t")[1])]:
            output = io.StringIO()
            with patch.object(guard, "git", return_value=paths) as git, \
                    patch.object(Path, "read_bytes", side_effect=AssertionError), \
                    contextlib.redirect_stderr(output):
                self.assertEqual(guard.main(args), 1)
            git.assert_called_once()
            self.assertIn("restricted", output.getvalue())
            self.assertNotIn("never-show", output.getvalue())

    def test_index_failures_and_unsafe_paths_never_echo_private_details(self):
        for record in [b"", b"unreadable", b"120000", b"160000", b"100644"]:
            entry = record + b" " + b"b" * 40 + b" 0\tdocs/never-show.md\0"
            output = io.StringIO()
            with patch.object(guard, "git", return_value=entry if record else b""), \
                    contextlib.redirect_stderr(output), contextlib.redirect_stdout(output):
                self.assertNotEqual(guard.main([]), 0)
            self.assertNotIn("never-show", output.getvalue())
        with patch.object(guard, "git", side_effect=subprocess.CalledProcessError(1, "never-show")), \
                contextlib.redirect_stderr(output):
            self.assertNotEqual(guard.main([]), 0)
        self.assertNotIn("never-show", output.getvalue())
