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
        if args[0] == "open":
            self.assertNotIn(str(self.private), result.stderr)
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

    def test_same_id_and_relative_path_keep_the_library_name(self):
        pair(self.public)
        pair(self.private)
        self.register(self.entry)
        guide = self.public / "skills/knowledge-use/SKILL.md"
        guide.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "skills/knowledge-use/SKILL.md", guide)
        for library in ("public", "team"):
            lookup = self.cli("search", "probe", "--library", library)
            self.assertIn(f"library={library}\n", lookup)
            reply = self.cli("brief", "probe", "--library", library)
            record, = json.loads(reply.splitlines()[-1])
            self.assertEqual((record["library"], record["id"]), (library, "probe"))
            self.assertNotIn(str(self.private), lookup + reply)

    def test_prose_is_reviewed_for_meaning_not_token_counts(self):
        for left, right in [("1 s", "1000 ms"), ("2 retries", "重试两次"), ("0.5", "0.50")]:
            with self.subTest(left=left, right=right):
                pair(self.public, EN.replace("80%", left), ZH.replace("80%", right))
                self.cli("check")

    def test_open_selects_an_explicit_library_id_language_and_scope(self):
        pair(self.public)
        self.register(self.entry)
        args = ("open", "probe", "--library", "team", "--lang", "zh-CN")
        # A valid public card must not mask an empty team library.
        self.assertEqual(self.cli(*args, success=False), "")
        meta = META.replace("domain: lab", 'domain: lab\nrequires: ["edition=current"]')
        en = EN.replace(META, meta).replace("80%", "95%")
        zh = ZH.replace(META, meta).replace("80%", "95%")
        folder = pair(self.private, en, zh)
        out = self.cli(*args, "--fact", "edition=current")
        lines = out.strip().splitlines()
        self.assertEqual((lines[0], lines[-1]), ("BEGIN_TEAM_CARD", "END_TEAM_CARD"))
        header = json.loads(lines[1])
        self.assertEqual(header["library"], "team")
        self.assertEqual(header["path"], "knowledge/lab/novel/part/probe.zh-CN.md")
        self.assertEqual(header["metadata"]["id"], "probe")
        self.assertEqual(header["scope"], "match")
        self.assertEqual("\n".join(lines[2:-1]), zh[len(meta):].strip())
        self.assertIn("80%", self.cli("open", "probe", "--library", "public"))
        self.assertEqual(self.cli(*args, "--fact", "edition=legacy", success=False), "")
        self.assertEqual(self.cli("open", "probe", success=False), "")
        for key in ("unknown", "probe.md", "../probe", str(folder / "probe.md")):
            with self.subTest(key=key):
                self.assertEqual(self.cli("open", key, "--library", "team", success=False), "")
        (folder / "probe.md").unlink()
        self.assertEqual(self.cli(*args, success=False), "")
        self.register()
        self.assertEqual(self.cli(*args, success=False), "")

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
                self.assertIn("id=probe\n", hits)
                self.assertIn("knowledge/lab/novel/part/" + expected, hits)
        self.cli("search", "?", success=False)
        self.cli("search", "probe", "--limit", "0", success=False)

    def test_search_handles_mixed_scripts_and_ignores_template_noise(self):
        pair(self.public)
        for query in ("怎样核对探头的校准记录", "toy设备校准记录"):
            with self.subTest(query=query):
                self.assertIn("probe.md", self.cli("search", query))
        for query in ("prob", "what evidence shows", "projects tags"):
            with self.subTest(query=query):
                self.assertEqual(self.cli("search", query), "")

    def test_chinese_language_aliases_select_the_same_translation(self):
        pair(self.public)
        expected = self.cli("search", "probe", "--lang", "zh-CN")
        for variant in ("zh", "zh-cn", "zh_CN"):
            with self.subTest(variant=variant):
                self.assertEqual(self.cli("search", "probe", "--lang", variant), expected)
        opened = self.cli("open", "probe", "--library", "public", "--lang", "zh")
        self.assertIn("probe.zh-CN.md", opened)
        self.assertEqual(self.cli("search", "probe", "--lang", "zh-TW", success=False), "")

    def test_short_id_does_not_match_an_article_in_prose(self):
        folder = pair(self.public)
        for key in ("a", "c", "r"):
            for suffix, body in ((".md", EN), (".zh-CN.md", ZH)):
                text = body.replace("id: probe", "id: " + key).replace("antenna", key)
                (folder / (key + suffix)).write_text(text, "utf8")
        for key in ("a", "c", "r"):
            with self.subTest(key=key):
                out = self.cli("search", key)
                self.assertEqual(out.count("knowledge/"), 1)
                self.assertIn("/" + key + ".md", out)
        self.assertEqual(self.cli("search", "a parakeet"), "")

    def test_search_does_not_fold_punctuated_components_into_c(self):
        pair(self.public, EN.replace("antenna", "C++"), ZH.replace("antenna", "C++"))
        self.assertIn("probe.md", self.cli("search", "C++"))
        self.assertEqual(self.cli("search", "C#"), "")
        self.assertEqual(self.cli("search", "C"), "")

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

    def test_lookup_permits_different_inline_formatting(self):
        guide = self.public / "skills/knowledge-use/SKILL.md"
        guide.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "skills/knowledge-use/SKILL.md", guide)
        pair(self.public)
        self.assertIn("80%", self.cli("brief", "probe"))
        pair(self.public, EN, ZH.replace("`level`", "level"))
        for action in ("search", "brief"):
            with self.subTest(action=action):
                self.assertIn("probe.md", self.cli(action, "probe"))

    def test_malformed_protocol(self):
        for old, new in (("tags:", "domain: lab\ntags:"), ('["toy"]', "[toy]"),
                         ('["toy"]', "[0]"), ("domain: lab", "domain: mobile"),
                         ("id: probe", "id: other"), ("适用条件", "其他"),
                         ("新设备。", ""),
                         ("一次测量。", "api_key=syntheticExample")):
            with self.subTest(old=old, new=new):
                pair(self.public, EN, ZH.replace(old, new))
                self.cli("check", success=False)

    def test_private_data_is_not_returned_as_a_public_hit(self):
        for text in ("http://10.0.0.1", "192.168.1.3", "172.16.0.2", "api_key=syntheticExample",
                     "/Users/example/notes.md"):
            with self.subTest(text=text):
                pair(self.public, EN.replace("antenna", text), ZH.replace("antenna", text))
                self.cli("check", success=False)
                self.assertEqual(self.cli("search", "probe", success=False), "")
        pair(self.public, EN.replace("antenna", "10.2.3"), ZH.replace("antenna", "10.2.3"))
        self.cli("check")
        self.register(self.entry)
        pair(self.private, EN.replace("antenna", "10.0.0.1"), ZH.replace("antenna", "10.0.0.1"))
        self.cli("check", "--library", "team")

    def test_unsafe_relative_paths_never_reach_results_or_diagnostics(self):
        self.register(self.entry)
        for topic in ("10.20.30.40", "api_key=example.test.value", "Users/example"):
            with self.subTest(topic=topic):
                folder = pair(self.private, topic=topic)
                for args in (("open", "probe"), ("check",), ("search", "probe")):
                    p = subprocess.run([sys.executable, "-B", self.tool, "--config", self.config,
                                        *args, "--library", "team"],
                                       cwd=self.root, capture_output=True, encoding="utf8")
                    self.assertNotEqual(p.returncode, 0)
                    self.assertEqual(p.stdout, "")
                    self.assertNotIn(topic, p.stderr)
                    self.assertNotIn("probe.md", p.stderr)
                for card in folder.glob("*.md"):
                    card.unlink()

    def test_private_validation_failure_withholds_paths_and_credentials(self):
        self.register(self.entry)
        for marker in ("api_key=test.not-a-secret", "Authorization: Bearer example.test.token"):
            with self.subTest(marker=marker):
                pair(self.private, EN.replace("level", marker), ZH.replace("level", marker),
                     topic="withheld-topic")
                p = subprocess.run([sys.executable, "-B", self.tool, "--config", self.config,
                                    "search", "probe", "--library", "team"],
                                   cwd=self.root, capture_output=True, encoding="utf-8")
                self.assertNotEqual(p.returncode, 0)
                self.assertEqual(p.stdout, "")
                self.assertIn("invalid-library", p.stderr)
                for hidden in (marker, "withheld-topic", "probe.md", str(self.private)):
                    self.assertNotIn(hidden, p.stderr)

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

    def test_fragment_requires_unique_explicit_anchor_in_each_language(self):
        link = "\n\n[More](#sample-point)\n\n"
        anchor = '<a id="sample-point"></a>'
        pair(self.public, EN + link + anchor, ZH + link + anchor)
        self.cli("check")
        for bad in ("", "### Sample point", "```\n" + anchor + "\n```",
                    "<!--\n" + anchor + "\n-->", anchor + "\n\n" + anchor,
                    '<pre>\n\n' + anchor + "\n\n</pre>"):
            with self.subTest(bad=bad):
                pair(self.public, EN + link + anchor, ZH + link + bad)
                self.cli("check", success=False)
        pair(self.public, EN + link + anchor,
             ZH + (link + anchor).replace("sample-point", "other-point"))
        self.cli("check", success=False)

    def test_cross_card_fragment_needs_the_target_anchor_and_supported_link_syntax(self):
        target_anchor = '\n\n<a id="section"></a>'
        folder = pair(self.public)
        for suffix, body in ((".md", EN), (".zh-CN.md", ZH)):
            (folder / ("target" + suffix)).write_text(
                body.replace("id: probe", "id: target") + target_anchor, "utf8")
        left = EN + "\n\n[More](target.md#section)"
        right = ZH + "\n\n[More](target.zh-CN.md#section)"
        pair(self.public, left, right)
        self.cli("check")
        for left_link, right_link in (
            ("[More][ref]\n\n[ref]: target.md#section", "[More][ref]\n\n[ref]: target.zh-CN.md#section"),
            ('<a href="target.md#section">More</a>', '<a href="target.zh-CN.md#section">More</a>'),
            ("[More](target.md#absent)", "[More](target.zh-CN.md#absent)"),
        ):
            with self.subTest(left=left_link):
                pair(self.public, EN + "\n\n" + left_link, ZH + "\n\n" + right_link)
                self.cli("check", success=False)

    def test_legacy_topic_needs_no_migration_for_review(self):
        pair(self.public, topic="Lab_Archive")
        self.cli("check")
        self.assertIn("Lab_Archive/probe.md", self.cli("search", "probe"))
        for path in (self.public / "knowledge/Lab_Archive").glob("*.md"):
            heading, label = ("依据与判断", "来源") if "zh-CN" in path.name else ("What the evidence shows", "Source")
            loc = f"**{label}** `2026-12-01` `record:synthetic/probe.txt#L1`"
            path.write_text(path.read_text("utf8").replace("## " + heading, f"## {heading}\n{loc}"), "utf8")
        self.cli("check", "--review", "--id", "probe")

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
