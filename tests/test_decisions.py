"""Reviewable decisions, lexical distractors and scoped evidence."""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import io
import contextlib
import unittest

ROOT = Path(__file__).resolve().parents[1]
from test_preview import with_source

TEMPLATES = ROOT / "skills" / "knowledge-distill" / "templates"
spec = importlib.util.spec_from_file_location("kb", ROOT / "tools" / "knowledge.py")
kb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kb)


class Decisions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        dest = self.root / "knowledge" / "any" / "topic"
        dest.mkdir(parents=True)
        self.en = dest / "distinguish-probe-direction.md"
        for suffix in (".md", ".zh-CN.md"):
            body = (TEMPLATES / ("CARD" + suffix)).read_text("utf8").split("```markdown\n")[1].split("```")[0]
            (dest / ("distinguish-probe-direction" + suffix)).write_text(
                with_source(body, suffix), encoding="utf8")
        self.groups, self.errors = kb.read_pairs(self.root)
        self.assertEqual([], self.errors)

    def hits(self, *terms):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            kb.search(self.groups, "health", "zh-CN", 5, kb.facts(terms))
        return out.getvalue()

    def test_rule_example_and_cross_language_dedupe(self):
        kb.check(self.root, self.groups, self.errors, review=True)
        self.assertEqual(self.hits().count("knowledge/"), 1)
        self.assertIn("[verify]", self.hits())
        self.assertIn("[verify]", self.hits("probe=client-to-sandbox"))
        self.assertIn("[match]", self.hits("probe=client-to-sandbox", "goal=outbound-model"))

    def test_wrong_direction_or_excluded_goal(self):
        self.assertEqual("", self.hits("probe=sandbox-to-model"))
        self.assertEqual("", self.hits("goal=client-health-only"))
        self.assertRaises(ValueError, self.hits, "runtime=a", "runtime=b")

    def test_reject_contradictory_rule(self):
        doc = self.en.read_text("utf8").replace("goal=client-health-only", "probe=client-to-sandbox")
        self.assertRaises(ValueError, kb.parse, doc)

    def test_legacy_readable_but_needs_decision_before_review(self):
        self.en.write_text(self.en.read_text("utf8").replace("**Trap**", "Observation"), "utf8")
        groups, errors = kb.read_pairs(self.root)
        kb.check(self.root, groups, errors)
        with self.assertRaisesRegex(ValueError, "Trap"):
            kb.check(self.root, groups, errors, review=True)

    def test_selected_review_still_validates_the_whole_library(self):
        config = self.root / "test.json"
        config.write_text(json.dumps({"knowledge_bases": [
            {"id": "test", "root": str(self.root), "visibility": "private"}]}), "utf8")
        for card in self.en.parent.glob("distinguish-probe-direction*.md"):
            legacy = card.with_name(card.name.replace(self.en.stem, "legacy"))
            text = card.read_text("utf8").replace(self.en.stem, "legacy").replace("**Trap**", "Note")
            legacy.write_text(text, "utf8")

        def review(*args):
            return subprocess.run([sys.executable, "-B", ROOT / "tools/knowledge.py", "--config",
                                   config, "check", "--library", "test", *args],
                                  capture_output=True, encoding="utf8")

        good = ("--review", "--id", self.en.stem)
        result = review(*good)
        self.assertEqual(result.returncode, 0, result.stderr)
        for args in (("--review",), ("--review", "--id", "legacy"),
                     ("--review", "--id", "missing"), ("--id", self.en.stem)):
            with self.subTest(args=args):
                self.assertNotEqual(review(*args).returncode, 0)
        (self.en.parent / "legacy.zh-CN.md").unlink()
        self.assertNotEqual(review(*good).returncode, 0)

    def test_unscoped_never_infers_match(self):
        self.assertEqual(kb.applicability({"id": "demo"}, {"id": "demo"}), "review")


if __name__ == "__main__":
    unittest.main()
