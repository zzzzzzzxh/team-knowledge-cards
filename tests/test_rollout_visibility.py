"""Local, synthetic exports for the distillation reader."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


READER = Path(__file__).resolve().parents[1] / "skills/knowledge-distill/scripts/read_rollout.py"


class RolloutVisibility(unittest.TestCase):
    def test_cross_project_export_has_an_explicit_user_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            work = root / "other-project"
            work.mkdir()
            (root / "selected.jsonl").write_text(
                '{"role":"user","content":"approved example"}\n', encoding="utf8"
            )
            result = subprocess.run(
                [sys.executable, "-B", READER, "~/selected.jsonl", "--locations-only"],
                env=dict(os.environ, HOME=str(root), USERPROFILE=str(root)), cwd=work,
                capture_output=True, encoding="utf8",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "L1#1 user")

    def read_export(self, rows, *args, ok=True):
        payload = "".join(json.dumps(row) + "\n" for row in rows)
        return self.read_bytes(gzip.compress(payload.encode()), ".gz", *args, ok=ok)

    def read_bytes(self, payload, suffix, *args, ok=True):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / ("private-source.jsonl" + suffix)
            path.write_bytes(payload)
            result = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(READER), str(path), *args],
                capture_output=True, encoding="utf-8", cwd=temp,
            )
            self.assertEqual(result.returncode == 0, ok, result.stderr)
            if "--locations-only" in args:
                for marker in ("Traceback", str(READER.parent), temp, "private-source"):
                    self.assertNotIn(marker, result.stdout + result.stderr)
            return result.stdout, result.stderr

    def test_locations_only_corrupt_archives_never_expose_paths_or_decoder_data(self):
        raw = b'{"role":"user","content":"private-body"}\n'
        valid = gzip.compress(raw)
        # Reserved DEFLATE block type after a valid gzip header raises zlib.error.
        corrupt = valid[:10] + b"\x07" + valid[11:]
        cases = [(".gz", corrupt), (".gz", valid[:-3]), (".zstd", b"private-header"),
                 ("", b"[" * 2000 + b"private-body")]
        for suffix, data in cases:
            with self.subTest(suffix=suffix, size=len(data)):
                out, err = self.read_bytes(data, suffix, "--locations-only", ok=False)
                self.assertNotIn("private", out + err)
                self.assertIn("Cannot read the selected export", err)

    def test_zstd_locations_and_checksum_error(self):
        try:
            import zstandard
        except ImportError:
            self.skipTest("Optional zstandard decoder not installed")
        data = zstandard.ZstdCompressor(write_checksum=True).compress(
            b'{"role":"tool","content":"private-body","name":"private-tool"}\n'
        )
        out, err = self.read_bytes(data, ".zst", "--locations-only")
        self.assertEqual((out.splitlines(), err), (["L1#1 tool"], ""))
        broken = data[:-1] + bytes([data[-1] ^ 0xff])
        out, err = self.read_bytes(broken, ".zst", "--locations-only", ok=False)
        self.assertNotIn("private", out + err)

    def test_locations_only_preserves_roles_and_pagination_without_metadata(self):
        rows = [
            {"type": "response_item", "timestamp": "omit-stamp", "payload": {
                "type": "message", "role": "user", "content": "find omit-user"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "thinking", "thinking": "find omit-hidden"},
                {"type": "text", "text": "find omit-assistant"},
                {"type": "tool_use", "name": "find", "id": "omit-id", "input": {"x": "omit-arg"}},
            ]}},
            {"type": "tool/result", "data": {"message": {
                "role": "tool", "source": {"kind": "tool"}, "toolCallId": "omit-id",
                "content": [{"type": "text", "text": "find omit-result"}]}}},
            {"role": "assistant", "content": "unrelated"},
        ]
        args = ["--find", "find", "--locations-only", "--limit", "2"]
        out, err = self.read_export(rows, *args)
        self.assertEqual(out.splitlines(), ["L1#1 user", "L2#1 assistant"])
        self.assertIn("--start 2 --start-block 2", err)
        out, err = self.read_export(rows, *args, "--start", "2", "--start-block", "2")
        self.assertEqual(out.splitlines(), ["L2#2 call", "L3#1 tool"])
        self.assertEqual(err, "")

    def test_hidden_rows_cannot_fall_back_to_visible_role_content(self):
        hidden = {"role": "assistant", "content": "private"}
        rows = [
            dict(hidden, type="thinking"),
            dict(hidden, channel="analysis"),
            dict(hidden, isSidechain=True),
            dict(hidden, channel="reasoning"),
            dict(hidden, isMeta=True),
            dict(hidden, isCompactSummary=True),
            dict(hidden, parent_tool_use_id="fork"),
            {"type": "response_item", "payload": dict(hidden, type="message", channel="analysis")},
            {"type": "assistant", "message": dict(hidden, channel="analysis")},
            {"type": "session_event", "sessionId": "test", "event": {
                "type": "assistant/message", "data": {"message": {
                    "role": "assistant", "source": {"kind": "model"}, "channel": "analysis",
                    "content": [{"type": "text", "text": "private"}]}}}},
            {"role": "assistant", "content": "shown"},
        ]
        for mode in ("auto", "messages"):
            with self.subTest(mode=mode):
                out, _ = self.read_export(rows, "--format", mode)
                self.assertNotIn("private", out)
                self.assertIn("shown", out)
                out, _ = self.read_export(rows, "--format", mode, "--locations-only", "--find", "private")
                self.assertEqual(out, "")

    def test_portable_roles_preserve_visible_content_but_never_echo_it_in_location_mode(self):
        rows = [
            {"role": "user", "content": "private request"},
            {"type": "message", "role": "assistant", "channel": "final", "content": "private reply"},
            {"role": "call", "call_id": "private-id", "content": "private input"},
            {"role": "tool", "tool_call_id": "private-id", "content": "private receipt"},
        ]
        for mode in ("auto", "messages"):
            with self.subTest(mode=mode):
                out, err = self.read_export(rows, "--format", mode, "--locations-only")
                self.assertEqual(out.splitlines(), ["L1#1 user", "L2#1 assistant", "L3#1 call", "L4#1 tool"])
                self.assertEqual(err, "")

    def test_distant_match_keeps_real_call_id_never_first_line_of_anonymous_result(self):
        body = "private-first-line\n" + "a" * 100 + "match"
        rows = [{"role": "tool", "content": body}, {"role": "tool", "call_id": "k2", "content": body}]
        out, _ = self.read_export(rows, "--find", "match", "--max-chars", "12")
        self.assertEqual(out.count("match"), 2)
        self.assertIn("k2", out)
        self.assertNotIn("private-first-line", out)

    def test_locations_only_rejects_unknown_version_without_echoing_source(self):
        rows = [{"type": "session", "version": "private-value", "id": "demo"}]
        out, err = self.read_export(rows, "--locations-only", ok=False)
        self.assertNotIn("private-value", out + err)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
