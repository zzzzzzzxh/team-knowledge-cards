"""Offline checks of the case reader, using only synthetic cases and cards."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
from cases import load_case, validate_refs


HEADER = """---
id: test-gauge
source_group: lab-7
kind: regression
knowledge_refs: ["public/calibrate-gauge"]
repository: example/lab
revision: 0123456789abcdef0123456789abcdef01234567
rubric_revision: 1
workspace_access: ["read_snapshot"]
"""
RUBRIC = """- 事实 1　指出刻度差异。
- 动作 1　核对量程。
- 等价路径　参考校准日志亦可。
- 严重错误　虚报实测。"""
CASE = HEADER + """---

## 给答题端
复核读数。
只读。

## 仅供评审
""" + RUBRIC


class CaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "case.md"

    def read(self, text=CASE):
        self.path.write_text(text, encoding="utf-8")
        return load_case(self.path)

    def test_only_question_in_prompt(self):
        case = self.read()
        self.assertEqual(case["prompt"], "复核读数。\n只读。")
        self.assertEqual(case["rubric"], RUBRIC)
        self.assertEqual(case["rubric_revision"], 1)
        self.assertEqual(case["knowledge_refs"], ["public/calibrate-gauge"])
        self.assertEqual(case["workspace_access"], ["read_snapshot"])
        self.assertEqual(case["checks"], {})
        self.assertEqual(case["prefix"], "")

    def test_english_directory_and_prior_context(self):
        self.path.write_text(HEADER + """---
## Answering agent
Audit the readings.
## Prior context
The instrument is off.
## Grader only
- Fact 1 · the scale differs.
- Action 1 · check range.
- Equivalent routes · accept calibration logs.
- Critical errors · claiming a measurement.
""", encoding="utf-8")
        (self.root / "checks.py").write_text("raise AssertionError()", encoding="utf-8")
        case = load_case(self.root)
        self.assertEqual(case["prompt"], "Audit the readings.")
        self.assertEqual(case["prefix"], "The instrument is off.")
        self.assertTrue(case["rubric"].startswith("- Fact 1"))

    def test_required_header_and_permissions(self):
        for line in HEADER.splitlines()[1:]:
            with self.subTest(missing=line), self.assertRaises(ValueError):
                self.read(CASE.replace(line, ""))
        for original, bad in [
            ("lab-7", "lab-7\nid: other"),
            ("lab-7", "lab-7\npublic_prompt: answer"),
            ("test-gauge", "../test"),
            ("example/lab", "https://example.org/archive"),
            ("0123456789abcdef", "short"),
            ("rubric_revision: 1", "rubric_revision: 0"),
            ('["read_snapshot"]', '["read_snapshot","write"]'),
            ('["read_snapshot"]', '["read_snapshot","read_snapshot"]'),
            ('["public/calibrate-gauge"]', '[]'),
            ("public/calibrate-gauge", "other/calibrate-gauge"),
            ("public/calibrate-gauge", "public/../../outside"),
            ("public/calibrate-gauge", 'public/a", "public/a'),
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.read(CASE.replace(original, bad))

    def test_material_only_case_without_git_requires_no_fake_revision(self):
        source = "\n".join(line for line in CASE.splitlines()
                           if not line.startswith(("repository:", "revision:")))
        self.assertNotIn("revision", self.read(source))

    def test_optional_rules_are_data_only(self):
        extra = """dependencies: ["src/*.py"]
review_when: ["Scale changes"]
checks: {"read_any":[["src/a.py","src/b.py"],["*.md"]],"forbid":["out/*"],"must_retrieve":false}
"""
        case = self.read(CASE.replace(HEADER, HEADER + extra))
        self.assertEqual(case["checks"]["read_any"], [["src/a.py", "src/b.py"], ["*.md"]])
        self.assertIs(case["checks"]["must_retrieve"], False)
        self.assertEqual(case["dependencies"], ["src/*.py"])
        self.assertEqual(case["review_when"], ["Scale changes"])
        for bad in (
            'checks: {"must_retrieve":false,"must_retrieve":true}',
            'checks: {"must_retrieve":1}', 'checks: {"read_any":["a"]}',
            'checks: {"read_any":[[]]}', 'checks: {"read_any":[["../answer"]]}',
            'checks: {"read_any":[["a","b"],["b","a"]]}',
            'checks: {"read_any":[["a"]],"forbid":["a"]}',
            'checks: {"forbid":["/tmp/a"]}', 'checks: {"forbid":["C:/tmp/a"]}',
            'checks: {"run":"checks.py"}', 'checks: []', 'dependencies: ["../../private"]',
            'review_when: [false]',
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.read(CASE.replace(HEADER, HEADER + bad + "\n"))

    def test_sections_are_unambiguous_and_rubric_is_complete(self):
        for before, after in (
            ("## 给答题端", "unscoped\n## 给答题端"),
            ("## 给答题端", "## 仅供评审"),
            ("## 仅供评审", "## Grader only\nmore\n## 仅供评审"),
            ("## 仅供评审", "## 决策前材料\n\n## 仅供评审"),
            ("只读。", "只读。\n### hidden\nleak"),
            ("只读。", "只读。\n---\nrevision: 0123456\n---"),
            ("复核读数。\n只读。", ""),
            ("等价路径", "other"),
            ("虚报实测。", ""),
            ("指出刻度差异。", ""),
            ("动作 1", "事实 2"),
            ("动作 1", "事实 1：另一说法\n- 动作 1"),
            ("只读。", "只读。\n- Fact 1 · answer"),
            ("只读。", "只读。\n## 决策前材料\n- 动作 1　答案"),
        ):
            with self.subTest(after=after), self.assertRaises(ValueError):
                self.read(CASE.replace(before, after))

    def test_no_target_ids_links_or_later_references_in_visible_text(self):
        for leak in (
            "请看CALIBRATE-GAUGE内容", "public/calibrate-gauge", "test-gauge",
            "lab-7", "后续修复见 PR #211", "See later patch", "fix deadbeef",
            "https://example.invalid", "查看https://example.invalid", "[guide](../answer)", "[text][path]",
            "<!-- answer -->", "evals/cases/other.md", "knowledge_refs: []",
            "github.com/example/lab/commit/fix", "请看 checks.py", "请看 ../rubric.md",
        ):
            for prefix in ("", "## 决策前材料\n"):
                with self.subTest(leak=leak, prefix=prefix), self.assertRaises(ValueError):
                    self.read(CASE.replace("只读。", "只读。\n" + prefix + leak))
        frozen = self.read(CASE.replace("只读。", "只读，版本 0123456。"))
        self.assertIn("0123456", frozen["prompt"])

    def test_requires_a_regular_markdown_file_and_no_linked_parents(self):
        for path in (self.root, self.path, self.root / "note.txt"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                load_case(path)
        self.path.write_text(CASE, encoding="utf-8")
        os.link(self.path, self.root / "copy.md")
        with self.assertRaises(ValueError):
            load_case(self.path)
        (self.root / "copy.md").unlink()
        folder = self.root / "folder"
        folder.mkdir()
        self.path.rename(folder / "case.md")
        linked = self.root / "linked"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(folder), str(linked))
        else:
            linked.symlink_to(folder, target_is_directory=True)
        with self.assertRaises(ValueError):
            load_case(linked / "case.md")

    def test_source_project_name_is_allowed_and_private_addresses_are_not(self):
        text = CASE.replace("lab-7", "lab").replace("只读。", "复查 lab 的记录。")
        self.assertIn("lab", self.read(text)["prompt"])
        with self.assertRaises(ValueError):
            self.read(CASE.replace("只读。", "读取 192.168.1.1。"))

    def test_validate_only_the_selected_public_library(self):
        case = self.read()
        topic = self.root / "knowledge" / "lab"
        topic.mkdir(parents=True)
        header = "---\nid: calibrate-gauge\ndomain: lab\n---\n# Gauge\n"
        en = topic / "calibrate-gauge.md"
        en.write_text(header + """## When this applies
Review.
## What the evidence shows
Range 5.
## What to do next
Check scale.
## Limits and review
Bench only.
""", encoding="utf-8")
        with self.assertRaises(ValueError):
            validate_refs(case, self.root)
        zh = topic / "calibrate-gauge.zh-CN.md"
        translated = header + """## 适用条件
复查。
## 依据与判断
量程 5。
## 下一步
核对刻度。
## 边界与复核
仅限台架。
"""
        zh.write_text(translated, encoding="utf-8")
        self.assertIsNone(validate_refs(case, self.root))
        for ref in ("public/unknown", "other/calibrate-gauge"):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                validate_refs(dict(case, knowledge_refs=[ref]), self.root)
        with self.assertRaises(ValueError):
            validate_refs(case, self.root / "other")
        zh.write_text(translated.replace("量程 5", "量程五"), encoding="utf-8")
        self.assertIsNone(validate_refs(case, self.root))
        zh.write_text(translated.replace("domain: lab", "domain: workshop"), encoding="utf-8")
        with self.assertRaises(ValueError):
            validate_refs(case, self.root)
        zh.write_text(translated, encoding="utf-8")
        os.link(zh, self.root / "outside")
        with self.assertRaises(ValueError):
            validate_refs(case, self.root)
