"""Draft extraction stays outside the live library."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"evals"))
from drafts import extract


class DraftTest(unittest.TestCase):
    def test_jsonl_is_projected_before_the_agent_can_read_it(self):
        from drafts import source_text
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)/"session.jsonl"
            t.write_bytes(b'{"role":"user","content":"question"}\n'
                          b'{"role":"assistant","channel":"analysis","content":"invisible"}\n'
                          b'{"role":"tool","call_id":"v-8","content":"visible receipt"}\n')
            actual = source_text(t)
            self.assertIn("visible receipt", actual)
            self.assertIn("v-8", actual)
            self.assertNotIn("invisible", actual)
            t.write_bytes(b'{"role":"user","content":"password=sample-value-0000"}\n')
            with self.assertRaisesRegex(ValueError, "sensitive"):
                source_text(t)
    def test_reject_model_paths_and_duplicate_files_before_any_write(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "review"
            for path in ("../gone.md", "knowledge/../../bad.md", "C:/tmp/a.md", "tools/test.py"):
                with self.assertRaises(ValueError):
                    extract(f"`{path}`\n```markdown\n---\nid: a\n---\n# Document\n```", out)
                self.assertFalse(out.exists())
            text = "`knowledge/test/a.md`\n```markdown\n---\nid: a\n---\n# A\n```"
            with self.assertRaises(ValueError):
                extract(text + "\n" + text, out)
            self.assertFalse(out.exists())

    def test_detached_case_and_incomplete_translation_cannot_pass_review(self):
        from drafts import verify_drafts
        with tempfile.TemporaryDirectory() as td:
            lib = Path(td)
            src = lib/"knowledge/test"
            src.mkdir(parents=True)
            (src/"entry.md").write_text("---\nid: entry\ndomain: test\n---\n# draft", "utf8")
            with self.assertRaises(ValueError):
                verify_drafts(lib)

    def test_distill_accepts_an_ordinary_pair_with_no_regression(self):
        from drafts import verify_drafts
        templates = Path(__file__).resolve().parents[1] / "skills/knowledge-distill/templates"
        with tempfile.TemporaryDirectory() as td:
            lib = Path(td)
            folder = lib/"knowledge/examples"
            folder.mkdir(parents=True)
            for lang in (".md", ".zh-CN.md"):
                sample = (templates/("CARD"+lang)).read_text("utf8").split("```markdown\n")[1].split("```")[0]
                (folder/("distinguish-probe-direction"+lang)).write_text(sample, "utf8")
            self.assertEqual(verify_drafts(lib), {"cards": ["distinguish-probe-direction"], "cases": []})
