"""No login or model is needed to verify prompt isolation, eligibility and control arms."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"evals"))
import paired
from fixtures import manifest
from driver import project_catalog
from reader import Reader


class PairChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.work = self.base/"project"
        self.work.mkdir()
        (self.work/"facts.md").write_text("Current version", "utf8")
        self.spec = dict(prompt="executable_paths Python", rubric="Do not put grading into the user task",
                         cutoff="2026-12-26", model="local-test", effort="low", timeout=1, order=[paired.ORDERS[0]])

    def test_catalog_is_scoped_and_cannot_replace_existing_material(self):
        kit = self.base/".codex/skills/team-knowledge-cards"
        (kit/"skills").mkdir(parents=True)
        (kit/"skills/entry.md").write_text("example", "utf8")
        target = self.base/"work"
        target.mkdir()
        with project_catalog(target,kit):
            self.assertEqual((target/".agents/skills/entry.md").read_text(), "example")
            self.assertEqual(Reader(self.base).resolve(".agents/skills/entry.md"), kit/"skills/entry.md")
        self.assertFalse((target/".agents").exists())
        (target/".agents").mkdir()
        with self.assertRaises(ValueError):
            with project_catalog(target,kit):
                self.fail("should refuse an existing catalog")
        self.assertTrue((target/".agents").is_dir())

    def test_inputs_are_isolated_and_rechecks_catch_changes(self):
        out = self.base/"out"
        (self.work/"rubric.md").write_text(self.spec["rubric"], "utf8")
        (self.work/"renamed.md").write_text("Synthetic reference answer", "utf8")
        record = paired.prepare(self.spec,out,ROOT,ROOT,self.work,work_files=["facts.md"])
        self.assertNotIn("rubric", json.loads((out/"inputs/task.json").read_bytes()))
        self.assertEqual((out/"reviewer/rubric.md").read_text("utf8"), self.spec["rubric"])
        self.assertEqual(set(manifest(out/"inputs/work")), {"facts.md"})
        prompts = {}
        def fake(home, question, dest, *args):
            (home/".codex").mkdir(exist_ok=True)
            prompts[dest.name] = question
            self.assertNotIn(self.spec["rubric"], question)
            reader = Reader(home)
            self.assertEqual(reader.resolve("facts.md").read_text("utf8"), "Current version")
            with self.assertRaises(ValueError):
                reader.resolve(str(out/"reviewer/rubric.md"))
            self.assertEqual([f.name for f in (home/"work").iterdir()], ["facts.md"])
            self.assertEqual((home/".codex/skills").is_dir(), dest.name in ("previous","current"))
            (dest/"trace.jsonl").write_text("", "utf8")
            return "ok"
        with patch.object(paired,"ask",fake):
            for arm in paired.ORDERS[0]:
                self.assertEqual(paired.solve(out,record,"r1",arm),"complete")
        for arm in ("previous","current","none"):
            self.assertEqual(prompts[arm],self.spec["prompt"])
        self.assertTrue(prompts["bm25"].startswith(self.spec["prompt"]))
        hits=json.loads((out/"r1/bm25/retrieval.json").read_text("utf8"))
        self.assertIn("avoid-overriding-task-python",[row["id"] for row in hits])
        self.assertEqual(len(set(r["id"] for r in hits)),len(hits))
        for arm in ("none", "bm25"):
            metrics = json.loads((out/"r1"/arm/"outcome.json").read_bytes())["behavior"]
            self.assertEqual(metrics["retrieval"]["status"], "supplied" if arm == "bm25" else "not_applicable")
            self.assertEqual(metrics["cards_read"], [])
            self.assertEqual(metrics["retrieval"]["supplied"], [row["id"] for row in hits] if arm == "bm25" else [])
        (out/"inputs/work/facts.md").write_text("new", "utf8")
        with self.assertRaises(ValueError):
            paired.solve(out,record,"r2","current")

    def test_disabled_bm25_injection_does_not_hide_skill_cards(self):
        out=self.base/"scope"
        record=paired.prepare(self.spec,out,ROOT,ROOT,self.work,True,work_files=["facts.md"])
        def fake(home, prompt, dest, *args):
            (home/".codex").mkdir(exist_ok=True)
            reader = Reader(home)
            cards = list((reader.kit/"knowledge").rglob("*.md"))
            self.assertEqual(bool(cards), dest.name in ("previous", "current"))
            if cards:
                self.assertTrue(reader.resolve(str(cards[0])).read_text("utf8").strip())
            self.assertEqual(prompt, self.spec["prompt"])
            (dest/"trace.jsonl").write_text("", "utf8")
            return "offline"
        with patch.object(paired,"ask",fake):
            for arm in paired.ORDERS[0]:
                self.assertEqual(paired.solve(out,record,"r1",arm),"complete")
        self.assertEqual(json.loads((out/"r1/bm25/retrieval.json").read_bytes()), [])

    def test_bad_event_time_is_incomplete_and_listings_remain_observable(self):
        import time

        out = self.base/"out"
        directory = self.work/"evidence"
        directory.mkdir()
        (directory/"note.txt").write_text("synthetic", "utf8")
        paired.prepare(self.spec, out, ROOT, ROOT, self.work, work_files=["evidence/note.txt"])

        def fake(home, prompt, dest, *args):
            (home/".codex").mkdir(exist_ok=True)
            trace = dest/"trace.jsonl"
            reader = Reader(home)
            start = time.monotonic()
            reader.call("list_dir", {"path": "evidence"}, trace, start)
            if dest.name == "previous":
                self.assertTrue(reader.call("synthetic_unknown", {"path": "evidence"}, trace, start)["isError"])
                paired.write_json(dest/"receipt.json", {"elapsed": 2.5})
            if dest.name in ("current", "bm25"):
                event = json.loads(trace.read_bytes())
                fault = {"elapsed": -15} if dest.name == "current" else {"path": None}
                trace.write_text(json.dumps(dict(event, **fault)), "utf8")
            return "synthetic"

        with patch.object(paired, "ask", fake), self.assertRaisesRegex(ValueError, "Incomplete"):
            paired.run(out, debug=True)
        summary = json.loads((out/"summary.json").read_bytes())
        self.assertEqual((summary["planned"], summary["started"], summary["completed"]), (4, 4, 2))
        good = json.loads((out/"round-1/previous/outcome.json").read_bytes())
        self.assertEqual(good["behavior"]["listed_paths"], ["evidence/", "evidence/note.txt"])
        self.assertEqual(good["behavior"]["failed_calls"], 1)
        bad = json.loads((out/"round-1/current/outcome.json").read_bytes())
        self.assertIn("Invalid event timing", bad["failure"])
        malformed = json.loads((out/"round-1/bm25/outcome.json").read_bytes())
        self.assertIn("step 1: path", malformed["failure"])
        self.assertEqual(summary["formal_denominator"], 0)

    def test_null_outcome_keeps_the_other_trials_in_the_summary(self):
        out = self.base/"out"
        paired.prepare(self.spec, out, ROOT, ROOT, self.work, work_files=["facts.md"])

        def solve(out, tree, lane, arm, **kwargs):
            dest = out/lane/arm
            dest.mkdir(parents=True)
            paired.write_json(dest/"started.json", {"lane": lane, "arm": arm})
            outcome = None if arm == "current" else {"status": "complete"}
            paired.write_json(dest/"outcome.json", outcome)

        with patch.object(paired, "solve", solve), self.assertRaisesRegex(ValueError, "Incomplete"):
            paired.run(out, debug=True)
        summary = json.loads((out/"summary.json").read_bytes())
        self.assertEqual((summary["planned"], summary["started"], summary["completed"]), (4, 4, 3))
        self.assertEqual(summary["reported_complete"], 3)
        self.assertEqual(summary["formal_denominator"], 0)
        bad = next(trial for trial in summary["trials"] if trial["arm"] == "current")
        self.assertEqual(bad["reason"], "invalid outcome: expected an object")

    def test_refuses_explicit_grading_files_or_renamed_rubric(self):
        for name in ("criteria.md", "project-notes.md"):
            (self.work/name).write_bytes((self.spec["rubric"] + "\r\n").encode("utf-8-sig"))
            out = self.base/("out-" + name)
            with self.assertRaisesRegex(ValueError, "grading"):
                paired.prepare(self.spec,out,ROOT,ROOT,self.work,work_files=["facts.md", name])
            self.assertFalse(out.exists())

    def test_refuses_legacy_plan_and_changed_reviewer_fingerprint(self):
        out = self.base/"out"
        paired.prepare(self.spec,out,ROOT,ROOT,self.work,work_files=["facts.md"])
        (out/"reviewer/rubric.md").write_text("changed", "utf8")
        with self.assertRaisesRegex(ValueError, "Reviewer fingerprint"):
            paired.run(out)
        (out/"plan.json").write_text("{}", "utf8")
        with self.assertRaisesRegex(ValueError, "Legacy"):
            paired.run(out)

    def test_rewritten_split_content_requires_human_approval_for_reviewed_execution(self):
        self.spec["rubric"] = "Require receipt ORANGE and the next action."
        parts = {"receipt.txt": "Look for the orange receipt.", "action.txt": "Explain what to do immediately after."}
        for name, body in parts.items():
            (self.work/name).write_text(body, "utf8")
        out = self.base/"out"
        paired.prepare(self.spec,out,ROOT,ROOT,self.work,work_files=["facts.md", *parts])
        draft = out/"input-review-template.json"
        with patch.object(paired,"ask") as model:
            with self.assertRaisesRegex(ValueError, "input-review"):
                paired.run(out)
            with self.assertRaisesRegex(ValueError, "approved human input review"):
                paired.run(out, input_review=draft)
            model.assert_not_called()
        self.assertFalse((out/"execution.json").exists())

        def fake(home, prompt, dest, *args):
            (home/".codex").mkdir(exist_ok=True)
            reader = Reader(home)
            for name, body in parts.items():
                self.assertEqual(reader.resolve(name).read_text("utf8"), body)
            with self.assertRaises(ValueError):
                reader.resolve(str(out/"reviewer/rubric.md"))
            self.assertEqual((out/"reviewer/rubric.md").read_text("utf8"), self.spec["rubric"])
            if dest.name == "bm25":
                raise ValueError("synthetic timeout")
            (dest/"trace.jsonl").write_text("", "utf8")
            return "offline"
        with patch.object(paired,"ask",fake), self.assertRaisesRegex(ValueError, "Incomplete"):
            paired.run(out, debug=True)
        summary = json.loads((out/"summary.json").read_bytes())
        self.assertEqual((summary["planned"], summary["started"], summary["completed"]), (4, 4, 3))
        self.assertEqual((summary["mode"], summary["formal_denominator"]), ("debug", 0))
        self.assertIn("synthetic timeout", [row["reason"] for row in summary["trials"]])

    def test_prior_review_bound_to_unchanged_plan(self):
        out = self.base/"out"
        paired.prepare(self.spec,out,ROOT,ROOT,self.work,work_files=["facts.md"])
        draft = json.loads((out/"input-review-template.json").read_bytes())
        draft.update(reviewer="Synthetic reviewer", notes="Checked clean fixture and cards", approved=True)
        review = self.base/"approval.json"
        review.write_text(json.dumps(draft), "utf8")
        planfile = out/"plan.json"
        original = planfile.read_bytes()
        changed = dict(json.loads(original), model="different")
        planfile.write_text(json.dumps(changed), "utf8")
        with patch.object(paired,"ask") as model:
            with self.assertRaisesRegex(ValueError, "approved human input review"):
                paired.run(out, input_review=review)
            model.assert_not_called()
        planfile.write_bytes(original)
        def fake(home, prompt, dest, *args):
            (home/".codex").mkdir(exist_ok=True)
            (dest/"trace.jsonl").write_text("", "utf8")
            return "offline"
        with patch.object(paired,"ask",fake):
            paired.run(out, input_review=review)
        receipt = json.loads((out/"execution.json").read_bytes())
        self.assertEqual(receipt["input_review"], draft)
        summary = json.loads((out/"summary.json").read_bytes())
        self.assertEqual((summary["completed"], summary["protocol_qualified"]), (4, None))
        self.assertEqual(summary["formal_denominator"], 0)

    def test_physical_cutoff(self):
        self.spec["cutoff"]="2026-11-01"
        with self.assertRaisesRegex(ValueError,"physically"):
            paired.prepare(self.spec,self.base/"out",ROOT,ROOT,self.work,work_files=["facts.md"])
