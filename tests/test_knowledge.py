"""Offline library and transcript CLI checks, with synthetic data only."""

import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
READER = ROOT / "skills/knowledge-distill/scripts/read_rollout.py"
META = '---\nid: probe\ndomain: lab\nprojects: ["toy"]\ntags: ["antenna"]\n---\n'
EN = META + """# Check the probe
## When this applies
A new instrument.
## What the evidence shows
Measured `level` at 80%.
## What to do next
Check the calibration.
## Limits and review
One trial.
"""
ZH = META + """# 核对探头
## 适用条件
新设备。
## 依据与判断
`level` 为 80%。
## 下一步
检查校准记录。
## 边界与复核
一次测量。
"""


def pair(root, en=EN, zh=ZH, topic="lab/novel/part"):
    folder = root / "knowledge" / topic
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in (("probe.md", en), ("probe.zh-CN.md", zh)):
        (folder / name).write_text(text, encoding="utf-8")
    return folder


class KnowledgeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.public = self.root / "public"
        self.private = self.root / "private"
        self.private.mkdir()
        self.config = self.root / "config.json"
        self.tool = self.public / "tools/knowledge.py"
        self.tool.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tools/knowledge.py", self.tool)
        self.entry = {"id": "team", "root": str(self.private), "visibility": "private"}

    def register(self, *entries):
        self.config.write_text(json.dumps({"knowledge_bases": entries}), encoding="utf-8")

    def cli(self, *args, success=True, reader=False):
        command = [READER] if reader else [self.tool, "--config", self.config]
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", *command, *args],
                                cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode == 0, success, (args, result.stdout, result.stderr))
        return result.stdout

    def test_registration_and_removal_are_scoped(self):
        pair(self.public)
        pair(self.private, EN.replace("instrument", "heliotrope"))
        self.assertEqual(self.cli("libraries").splitlines(), ["public public"])
        self.register(self.entry)
        self.assertIn("team private", self.cli("libraries"))
        self.assertEqual(self.cli("search", "heliotrope"), "")
        self.assertIn("probe.md", self.cli("search", "heliotrope", "--library", "team"))
        self.register()
        self.assertEqual(self.cli("search", "probe", "--library", "team", success=False), "")
        self.assertIn("probe.md", self.cli("search", "probe"))

    def test_invalid_registration(self):
        for bad in ({"id": "public"}, {"root": "relative"}, {"visibility": "unknown"},
                    {"root": str(self.public / "nested")}, {"root": str(self.root)}):
            with self.subTest(bad=bad):
                self.register({**self.entry, **bad})
                self.cli("libraries", success=False)
        self.register(self.entry, self.entry)
        self.cli("libraries", success=False)

    def test_no_fallback_if_unavailable(self):
        pair(self.public)
        self.register({**self.entry, "root": str(self.root / "missing")})
        self.assertEqual(self.cli("search", "probe", "--library", "team", success=False), "")

    def test_rules_are_selected_by_action_language_and_library(self):
        self.register(self.entry)
        rules = self.private / "domains" / "demo"
        rules.mkdir(parents=True)
        for name in ("use.md", "use.zh-CN.md", "distill.md"):
            (rules / name).write_text("# " + name + "\n", encoding="utf8")
        self.assertEqual(self.cli("rules", "use"), "")
        output = self.cli("rules", "use", "--library", "team", "--lang", "zh-CN")
        self.assertIn("use.zh-CN.md", output)
        self.assertNotIn("use.md", output)
        self.assertNotIn("distill", output)

    def test_fresh_checkout_and_bilingual_search(self):
        self.assertEqual(self.cli("search", "unknown"), "")
        self.assertFalse((self.public / "knowledge").exists())
        pair(self.public)
        self.cli("check")
        for term, lang, expected in (("校准", "en", "probe.md"),
                                     ("calibration", "zh-CN", "probe.zh-CN.md"),
                                     ("probe 探头", "zh-CN", "probe.zh-CN.md"),
                                     ("antenna", "en", "probe.md")):
            with self.subTest(term=term):
                hits = self.cli("search", term, "--lang", lang)
                self.assertEqual(hits.count("knowledge/"), 1)
                self.assertIn("knowledge/lab/novel/part/" + expected, hits)
        self.cli("search", "?", success=False)
        self.cli("search", "probe", "--limit", "0", success=False)

    def test_search_sees_edits_and_deletions(self):
        folder = pair(self.public)
        self.assertIn("probe.md", self.cli("search", "calibration"))
        pair(self.public, EN.replace("calibration", "geometry"))
        self.assertEqual(self.cli("search", "calibration"), "")
        self.assertIn("probe.md", self.cli("search", "geometry"))
        for f in folder.glob("*.md"):
            f.unlink()
        self.assertEqual(self.cli("search", "geometry"), "")
        self.assertFalse(list(self.root.rglob("*.db")))

    def test_broken_pairs_and_duplicate_homes(self):
        folder = pair(self.public)
        (folder / "probe.zh-CN.md").unlink()
        self.cli("check", success=False)
        self.cli("search", "probe", success=False)
        pair(self.public)
        pair(self.public, topic="another")
        self.cli("check", success=False)

    def test_malformed_protocol(self):
        for old, new in (("tags:", "domain: lab\ntags:"), ('["toy"]', "[toy]"),
                         ('["toy"]', "[0]"), ("domain: lab", "domain: mobile"),
                         ("id: probe", "id: other"), ("适用条件", "其他"),
                         ("新设备。", ""), ("80%", "81%"), ("`level`", "`reading`"),
                         ("一次测量。", "api_key=syntheticExample")):
            with self.subTest(old=old, new=new):
                pair(self.public, EN, ZH.replace(old, new))
                self.cli("check", success=False)

    def test_private_data_is_not_returned_as_a_public_hit(self):
        for text in ("http://10.0.0.1", "192.168.1.3", "172.16.0.2", "api_key=syntheticExample"):
            with self.subTest(text=text):
                pair(self.public, EN.replace("antenna", text), ZH.replace("antenna", text))
                self.cli("check", success=False)
                self.assertEqual(self.cli("search", "probe", success=False), "")
        pair(self.public, EN.replace("antenna", "10.2.3"), ZH.replace("antenna", "10.2.3"))
        self.cli("check")
        self.register(self.entry)
        pair(self.private, EN.replace("antenna", "10.0.0.1"), ZH.replace("antenna", "10.0.0.1"))
        self.cli("check", "--library", "team")

    def test_links_and_path_escape(self):
        pair(self.public, EN + "[more](probe.md)", ZH + "[更多](probe.zh-CN.md)")
        self.cli("check")
        for name in ("outside.md", "outside.zh-CN.md"):
            (self.public / name).write_text("example", encoding="utf8")
        for path in ("../../../../outside", "missing", "https://example.invalid/x"):
            with self.subTest(path=path):
                pair(self.public, EN + f"[more]({path}.md)", ZH + f"[更多]({path}.zh-CN.md)")
                self.cli("check", success=False)
        pair(self.public, EN + "[x](probe.md)", ZH + "[x](probe.md)")
        self.cli("check", success=False)

    def test_symlink_boundary(self):
        pair(self.private)
        target, link = self.private / "knowledge", self.public / "knowledge"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            if sys.platform != "win32":
                raise
            # Standard Windows accounts often support junctions but not symlinks.
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        self.assertEqual(link.resolve(), target)
        self.assertEqual(self.cli("search", "probe", success=False), "")

    def test_transcript_roles_and_call_ids(self):
        rows = [
            {"type": "response_item", "payload": {"type": "function_call_output", "call_id": "test-cx", "output": "cx"}},
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "test-cc", "content": "cc"}]}},
            {"type": "tool/result", "data": {"message": {"role": "tool", "source": {"kind": "tool"},
             "toolCallId": "test-dsh", "content": [{"type": "text", "text": "dsh"}]}}},
            {"role": "tool", "tool_call_id": "test-plain", "content": "plain"},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "thinking", "thinking": "SKIPPED"}]}},
        ]
        path = self.root / "export.jsonl.gz"
        path.write_bytes(gzip.compress("".join(json.dumps(r) + "\n" for r in rows).encode()))
        output = self.cli(path, reader=True)
        for label in ("cx", "cc", "dsh", "plain"):
            self.assertIn(f"test-{label}\n{label}", output)
        self.assertNotIn("SKIPPED", output)
        self.assertEqual(self.cli(path, "--role", "user", reader=True), "")


if __name__ == "__main__":
    unittest.main()
