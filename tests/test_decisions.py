"""Reviewable decisions, lexical distractors and scoped evidence."""
import importlib.util
import tempfile
from pathlib import Path
import io
import contextlib
import unittest

ROOT = Path(__file__).resolve().parents[1]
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
            (dest / ("distinguish-probe-direction" + suffix)).write_text(body, encoding="utf8")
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

    def test_unscoped_never_infers_match(self):
        self.assertEqual(kb.applicability({"id": "demo"}, {"id": "demo"}), "review")


if __name__ == "__main__":
    unittest.main()
