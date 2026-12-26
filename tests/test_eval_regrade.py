"""Regrading binds reviews to evidence and never alters original task records."""
import hashlib
import json
import unittest

import test_eval_flow
import sys
sys.path.insert(0, str(test_eval_flow.ROOT/"evals"))
from grading import compare, packet, retrieval_result


class GradeReview(unittest.TestCase):
    setUp = test_eval_flow.EvalFlow.setUp
    plan = test_eval_flow.EvalFlow.plan
    invoke = test_eval_flow.EvalFlow.invoke

    def test_packet_omits_card_lookup_even_if_launched_from_work(self):
        events = [{"tool": tool, "args": {}, "path": "work", "output": text, "ok": True}
                  for tool, text in [("run_python", "secret-card-body"), ("list_dir", "source.py")]]
        case = {"rubric": "rubric", "rubric_revision": 1, "checks": {"must_retrieve": True}}
        data = packet(case, "prompt", "answer", events)
        self.assertNotIn("checks", data)
        self.assertNotIn("secret-card-body", str(data))
        self.assertEqual(data["observations"][0]["step"], 1)

    def test_new_check_version_invalidates_ballots(self):
        src = self.make_run()
        out = self.home/"first"
        self.invoke("regrade", src, "--out", out)
        data = json.loads((out/"ballot.json").read_bytes())
        for row in data.values():
            row.update(facts=True, actions=True, critical=False, reason="checked")
        votes = self.home/"votes.json"
        votes.write_text(json.dumps(data), "utf8")
        self.case.write_text(self.case.read_text("utf8").replace("rubric_revision: 1",
                             'rubric_revision: 2\nchecks: {"must_retrieve":true}'), "utf8")
        reason = self.invoke("regrade", src, "--out", self.home/"second", "--case", self.case,
                             "--ballot", votes, ok=False)
        self.assertIn("Ballot", reason)

    def make_run(self, events_by_arm=None, *, reviewed=True):
        flags = ()
        if reviewed:
            self.plan("rerun", "preview")
            draft = json.loads((self.home/"preview/input-review-template.json").read_bytes())
            draft.update(approved=True, reviewer="Synthetic reviewer", notes="Offline fixture only")
            approval = self.home/"approval.json"
            approval.write_text(json.dumps(draft), "utf8")
            flags = ("--input-review", approval)
        self.plan("rerun", "stored", *flags)
        events_by_arm = events_by_arm or {}
        src = self.home/"stored"
        for arm in ("without", "with"):
            sub = src/arm
            sub.mkdir()
            prompt = json.loads((src/"plan.json").read_bytes())["prompt"]
            (sub/"prompt.txt").write_bytes(prompt.encode())
            (sub/"answer.md").write_bytes(("A different answer " + arm).encode())
            events = events_by_arm.get(arm, [])
            (sub/"trace.jsonl").write_bytes("".join(json.dumps(event) + "\n" for event in events).encode())
            def sha(p):
                return hashlib.sha256(p.read_bytes()).hexdigest()
            receipt = dict(prompt=sha(sub/"prompt.txt"), answer=sha(sub/"answer.md"), trace=sha(sub/"trace.jsonl"),
                           calls=[event["tool"] for event in events], elapsed=2.5, usage={},
                           session=arm, model="offline", retry_events=[])
            (sub/"receipt.json").write_text(json.dumps(receipt), "utf8")
            status = dict(plan=sha(src/"plan.json"), status="complete", receipt=sha(sub/"receipt.json"))
            (sub/"started.json").write_text(json.dumps({"plan":status["plan"]}), "utf8")
            (sub/"status.json").write_text(json.dumps(status), "utf8")
        return src

    def test_incomplete_review_does_not_pass_and_changed_answers_are_rejected(self):
        src = self.make_run()
        out = self.home/"review"
        self.invoke("regrade", src, "--out", out)
        report = json.loads((out/"report.json").read_bytes())
        self.assertEqual(report["arms"]["with"]["quality"], "unknown")
        (src/"with/answer.md").write_bytes(b"edited")
        retry = self.home/"again"
        self.invoke("regrade", src, "--out", retry, ok=False)
        retained = json.loads((retry/"report.json").read_bytes())
        self.assertIn("Changed answer", retained["arms"]["with"]["exclusions"][0])
        self.assertEqual(retained["pair_counts"]["comparable"], 0)

    def test_disagreement_needs_adjudication(self):
        src = self.make_run()
        out = self.home/"review"
        self.invoke("regrade", src, "--out", out)
        data = json.loads((out/"ballot.json").read_bytes())
        paths = []
        for i in range(2):
            for item in data.values():
                item.update(facts=True, actions=bool(i), critical=False, reason="test evidence")
            paths.append(self.home/f"vote{i}.json")
            paths[-1].write_text(json.dumps(data), "utf8")
        new = self.home/"new"
        self.invoke("regrade", src, "--out", new, "--ballot", paths[0], "--ballot", paths[1])
        self.assertEqual(json.loads((new/"report.json").read_bytes())["arms"]["with"]["quality"], "disputed")

    def test_facts_not_collapsed_into_task_pass_or_time_saved(self):
        src = self.make_run()
        raw = self.home/"raw"
        self.invoke("regrade", src, "--out", raw)
        scores = json.loads((raw/"report.json").read_bytes())
        data = json.loads((raw/"ballot.json").read_bytes())
        for name, arm in scores["arms"].items():
            data[arm["alias"]].update(facts=name == "with", actions=True, critical=False, reason="observed")
        votes = self.home/"decision.json"
        votes.write_text(json.dumps(data), "utf8")
        new = self.home/"new"
        self.invoke("regrade", src, "--out", new, "--ballot", votes)
        graded = json.loads((new/"report.json").read_bytes())
        self.assertEqual(graded["arms"]["without"]["facts"], "fail")
        self.assertEqual(graded["arms"]["without"]["actions"], "pass")
        self.assertEqual(graded["pairs"][0]["outcome"], "win")
        self.assertIsNone(graded["pairs"][0]["seconds_saved"])

    def test_semantic_scores_are_independent_of_retrieval_and_read_paths(self):
        self.case.write_text(self.case.read_text("utf8").replace(
            "rubric_revision: 1", 'rubric_revision: 1\nchecks: {"must_retrieve":true,"read_any":[["logs/*"]],"forbid":["forbidden.txt"]}'), "utf8")
        card = ".codex/skills/team-knowledge-cards/knowledge/net/distinguish-probe-direction.md"
        step = dict(tool="read_text", output="1: Confirm the direction.", ok=True, args={}, elapsed=1.0)
        src = self.make_run({"with": [dict(step, path=card), dict(step, path="work/forbidden.txt")],
                             "without": [dict(step, path="work/logs/safe.txt")]})
        raw = self.home/"raw"
        self.invoke("regrade", src, "--out", raw)
        ballots = json.loads((raw/"ballot.json").read_bytes())
        states = json.loads((raw/"report.json").read_bytes())["arms"]
        self.assertEqual(states["with"]["quality"], "unknown")
        self.assertEqual(states["with"]["behavior"]["retrieval"]["status"], "pass")
        self.assertEqual(states["without"]["behavior"]["retrieval"]["status"], "not_applicable")
        self.assertEqual(states["with"]["behavior"]["missing"], ["read_any: logs/*"])

        for vote in ballots.values():
            vote.update(facts=True, actions=True, critical=False, reason="Correct in both arms")
        filename = self.home/"votes.json"
        filename.write_text(json.dumps(ballots), "utf8")
        out = self.home/"scored"
        self.invoke("regrade", src, "--out", out, "--ballot", filename)
        report = json.loads((out/"report.json").read_bytes())
        self.assertEqual([arm["quality"] for arm in report["arms"].values()], ["pass", "pass"])
        pair = report["pairs"][0]
        self.assertEqual(pair["outcome"], "excluded")
        self.assertIsNone(pair["seconds_saved"])
        self.assertIn("with: forbid: forbidden.txt", pair["exclusions"])
        self.assertIn("with: read_any: logs/*", pair["exclusions"])
        self.assertEqual(report["attempts"]["protocol_qualified"], 1)
        self.assertEqual(report["pair_counts"]["comparable"], 0)

        ballots[states["with"]["alias"]].update(facts=False, reason="Read the card but got the facts wrong")
        filename.write_text(json.dumps(ballots), "utf8")
        out = self.home/"negative"
        self.invoke("regrade", src, "--out", out, "--ballot", filename)
        negative = json.loads((out/"report.json").read_bytes())
        self.assertEqual(negative["arms"]["with"]["quality"], "fail")
        self.assertEqual(negative["arms"]["with"]["behavior"]["retrieval"]["status"], "pass")
        self.assertEqual(negative["pairs"][0]["outcome"], "excluded")

    def test_clean_pair_is_comparable_only_with_prior_review(self):
        for reviewed in (True, False):
            with self.subTest(reviewed=reviewed):
                self.setUp()
                self.case.write_text(self.case.read_text("utf8").replace(
                    "rubric_revision: 1", 'rubric_revision: 1\nchecks: {"must_retrieve":true}'), "utf8")
                card = ".codex/skills/team-knowledge-cards/knowledge/net/distinguish-probe-direction.md"
                reading = dict(tool="read_text", path=card, output="1: Synthetic card body.",
                               ok=True, args={}, started=0.1, elapsed=1.0)
                src = self.make_run({"with": [reading]}, reviewed=reviewed)
                raw = self.home/"raw"
                self.invoke("regrade", src, "--out", raw)
                ballots = json.loads((raw/"ballot.json").read_bytes())
                for vote in ballots.values():
                    vote.update(facts=True, actions=True, critical=False, reason="Synthetic agreement")
                sheet = self.home/"votes.json"
                sheet.write_text(json.dumps(ballots), "utf8")
                out = self.home/"scored"
                self.invoke("regrade", src, "--out", out, "--ballot", sheet)
                report = json.loads((out/"report.json").read_bytes())
                self.assertEqual(report["attempts"]["protocol_qualified"], 2)
                self.assertEqual(report["arms"]["without"]["behavior"]["retrieval"]["status"], "not_applicable")
                self.assertEqual(report["pair_counts"]["comparable"], int(reviewed))
                pair = report["pairs"][0]
                self.assertEqual(pair["outcome"], "tie" if reviewed else "excluded")
                self.assertEqual(pair["seconds_saved"], 0.0 if reviewed else None)

    def test_incomplete_and_missing_arms_are_retained_in_the_denominator(self):
        src = self.make_run()
        (src/"without/started.json").unlink()
        (src/"without/status.json").unlink()
        status = src/"with/status.json"
        status.write_text(json.dumps(dict(json.loads(status.read_bytes()), status="incomplete",
                                          reason="synthetic client timeout")), "utf8")
        out = self.home/"review"
        self.invoke("regrade", src, "--out", out)
        report = json.loads((out/"report.json").read_bytes())
        self.assertEqual(report["attempts"], dict(planned=2, started=1, completed=0, reported_complete=0, receipt_verified=0,
                                                 protocol_qualified=0, excluded=2))
        pair = report["pairs"][0]
        self.assertEqual(pair["outcome"], "excluded")
        self.assertIsNone(pair["seconds_saved"])
        self.assertIn("with: synthetic client timeout", pair["exclusions"])

    def test_release_excludes_only_pairs_that_touch_an_invalid_arm(self):
        ok = dict(quality="pass", elapsed=1.0, sufficient_seconds=None, retry_events=[], exclusions=[])
        bad = dict(ok, exclusions=["must_retrieve: no eligible card body read"])
        pairs = list(compare(dict(native=ok, tools=bad, skill=ok), "rerun", "release", []))
        self.assertEqual([pair["outcome"] for pair in pairs], ["excluded", "tie", "excluded"])
        self.assertEqual([pair["seconds_saved"] for pair in pairs], [None, 0.0, None])

    def test_forbidden_directory_listing_is_not_formally_comparable(self):
        from reader import Reader
        import time

        home = self.home/"profile"
        directory = home/"work/restricted-area"
        directory.mkdir(parents=True)
        (directory/"entry.txt").write_text("synthetic", "utf8")
        trace = self.home/"listing.jsonl"
        Reader(home).call("list_dir", {"path": "restricted-area"}, trace, time.monotonic())
        self.case.write_text(self.case.read_text("utf8").replace(
            "rubric_revision: 1", 'rubric_revision: 1\nchecks: {"forbid":["restricted-area"]}'), "utf8")
        listing = json.loads(trace.read_bytes())
        src = self.make_run({"with": [listing], "without": [dict(listing, ok=False)]})
        out = self.home/"draft"
        self.invoke("regrade", src, "--out", out)
        ballot = self.approve(out)
        scored = self.home/"scored"
        self.invoke("regrade", src, "--out", scored, "--ballot", ballot)
        report = json.loads((scored/"report.json").read_bytes())
        self.assertTrue(report["arms"]["without"]["protocol_qualified"])
        self.assertFalse(report["arms"]["with"]["protocol_qualified"])
        self.assertEqual(report["arms"]["with"]["quality"], "pass")
        self.assertIn("restricted-area/", report["arms"]["with"]["behavior"]["violations"])
        self.assertEqual(report["pairs"][0]["outcome"], "excluded")
        self.assertIsNone(report["pairs"][0]["seconds_saved"])

    def test_complete_listing_with_trailer_filename_remains_comparable(self):
        from reader import Reader, TRUNCATED
        import time

        home = self.home/"profile"
        directory = home/"work"
        directory.mkdir(parents=True)
        marker = TRUNCATED[1:]
        for name in ("00-guide.txt", marker):
            (directory/name).write_text("synthetic", "utf8")
        trace = self.home/"listing.jsonl"
        Reader(home).call("list_dir", {"path": "."}, trace, time.monotonic())
        listing = json.loads(trace.read_bytes())
        self.assertEqual(listing["output"], "00-guide.txt" + TRUNCATED)
        self.assertIs(listing["truncated"], False)
        self.case.write_text(self.case.read_text("utf8").replace(
            "rubric_revision: 1", 'rubric_revision: 1\nchecks: {"forbid":["blocked.txt"]}'), "utf8")
        src = self.make_run({"with": [listing]})
        draft = self.home/"draft"
        self.invoke("regrade", src, "--out", draft)
        scored = self.home/"scored"
        self.invoke("regrade", src, "--out", scored, "--ballot", self.approve(draft))
        report = json.loads((scored/"report.json").read_bytes())
        self.assertIn(marker, report["arms"]["with"]["behavior"]["listed_paths"])
        self.assertEqual(report["pair_counts"], dict(planned=1, comparable=1, excluded=0,
                                                    timing_eligible=1, evidence_timing_eligible=0))
        self.assertEqual(report["pairs"][0]["outcome"], "tie")

    def approve(self, folder, missing=None):
        draft = json.loads((folder/"ballot.json").read_bytes())
        if missing:
            del draft[missing]
        for vote in draft.values():
            vote.update(facts=True, actions=True, critical=False, reason="Synthetic approval")
        file = self.home/"synthetic-ballot.json"
        file.write_text(json.dumps(draft), "utf8")
        return file

    def test_stale_or_missing_ballots_keep_the_report_and_attempts(self):
        src = self.make_run()
        out = self.home/"draft"
        self.invoke("regrade", src, "--out", out)
        original = json.loads((out/"report.json").read_bytes())
        missing = original["arms"]["with"]["alias"]
        short = self.approve(out, missing=missing)
        scored = self.home/"missing-ballot"
        self.invoke("regrade", src, "--out", scored, "--ballot", short, ok=False)
        report = json.loads((scored/"report.json").read_bytes())
        self.assertEqual(report["attempts"], original["attempts"])
        self.assertEqual(report["arms"]["without"]["quality"], "pass")
        self.assertEqual(report["arms"]["with"]["quality"], "unknown")
        self.assertIn("missing vote", report["arms"]["with"]["ballot_exclusions"][0])
        self.assertEqual(report["semantic_counts"], {"determinate": 1, "unresolved": 1})
        self.assertEqual(report["pair_counts"]["comparable"], 0)

        old = self.approve(out)
        (src/"with/answer.md").write_text("Edited after blind review", "utf8")
        scored = self.home/"changed"
        self.invoke("regrade", src, "--out", scored, "--ballot", old, ok=False)
        report = json.loads((scored/"report.json").read_bytes())
        self.assertEqual(report["attempts"], dict(planned=2, started=2, completed=2, reported_complete=2, receipt_verified=1,
                                                 protocol_qualified=1, excluded=1))
        self.assertIn(missing, report["ballot_issues"][0])
        self.assertEqual(report["arms"]["without"]["quality"], "pass")
        self.assertIsNone(report["pairs"][0]["seconds_saved"])

        # Even a complete new receipt cannot make a prior vote apply to a changed answer.
        arm = src/"with"
        receipt = json.loads((arm/"receipt.json").read_bytes())
        receipt["answer"] = hashlib.sha256((arm/"answer.md").read_bytes()).hexdigest()
        (arm/"receipt.json").write_text(json.dumps(receipt), "utf8")
        status = json.loads((arm/"status.json").read_bytes())
        status["receipt"] = hashlib.sha256((arm/"receipt.json").read_bytes()).hexdigest()
        (arm/"status.json").write_text(json.dumps(status), "utf8")
        scored = self.home/"rebound-receipt"
        self.invoke("regrade", src, "--out", scored, "--ballot", old, ok=False)
        report = json.loads((scored/"report.json").read_bytes())
        self.assertEqual(report["attempts"]["receipt_verified"], 2)
        self.assertEqual(report["arms"]["with"]["quality"], "unknown")
        self.assertIn("not bound", report["arms"]["with"]["ballot_exclusions"][0])
        self.assertIsNone(report["pairs"][0]["seconds_saved"])

    def test_bad_event_clock_excludes_attempt_without_using_old_ballot(self):
        event = dict(tool="read_text", path="work/guide.txt", ok=True, output="1: Evidence.", args={})
        src = self.make_run({"without": [dict(event, elapsed=1)], "with": [dict(event, elapsed=-15)]})
        out = self.home/"clock"
        self.invoke("regrade", src, "--out", out, ok=False)
        report = json.loads((out/"report.json").read_bytes())
        self.assertEqual(report["attempts"]["completed"], 2)
        self.assertEqual(report["attempts"]["receipt_verified"], 1)
        self.assertIn("Invalid event timing", report["arms"]["with"]["exclusions"][0])
        pair = report["pairs"][0]
        self.assertEqual(pair["outcome"], "excluded")
        self.assertIsNone(pair["seconds_saved"])
        self.assertIsNone(pair["evidence_seconds_saved"])

    def test_invalid_path_keeps_valid_arm_and_report(self):
        for variant in ({"path": None}, {"path": 7}, {}):
            with self.subTest(variant=variant):
                self.setUp()
                bad = dict(variant, tool="read_text", args={}, ok=True, output="1: fixture",
                           started=0, elapsed=0.5)
                src = self.make_run({"with": [bad], "without": [dict(bad, path="work/guide.txt")]})
                out = self.home/"report"
                self.invoke("regrade", src, "--out", out, ok=False)
                report = json.loads((out/"report.json").read_bytes())
                self.assertEqual(report["attempts"]["completed"], 2)
                self.assertEqual(report["attempts"]["receipt_verified"], 1)
                self.assertIn("step 1: path", report["arms"]["with"]["exclusions"][0])
                self.assertTrue(report["arms"]["without"]["protocol_qualified"])
                self.assertEqual(report["pair_counts"]["comparable"], 0)
                self.assertEqual(len(list((out/"blind").glob("*.json"))), 1)

    def test_reported_completion_without_start_is_not_counted(self):
        src = self.make_run()
        (src/"with/started.json").unlink()
        out = self.home/"report"
        self.invoke("regrade", src, "--out", out, ok=False)
        report = json.loads((out/"report.json").read_bytes())
        self.assertEqual(report["attempts"], dict(planned=2, started=1, completed=1,
                         reported_complete=2, receipt_verified=1, protocol_qualified=1, excluded=1))
        self.assertTrue(report["arms"]["with"]["reported_complete"])
        self.assertFalse(report["arms"]["with"]["completed"])

    def test_end_only_event_has_no_timing_eligibility(self):
        event = dict(tool="read_text", path="work/guide.txt", ok=True, args={}, output="1: evidence", elapsed=1)
        src = self.make_run({"with": [event], "without": [dict(event, started=0.25)]})
        raw = self.home/"raw"
        self.invoke("regrade", src, "--out", raw)
        ballots = json.loads((raw/"ballot.json").read_bytes())
        for vote in ballots.values():
            vote.update(facts=True, actions=True, critical=False, reason="Synthetic agreement", sufficient_step=1)
        ballot = self.home/"votes.json"
        ballot.write_text(json.dumps(ballots), "utf8")
        out = self.home/"scored"
        self.invoke("regrade", src, "--out", out, "--ballot", ballot)
        report = json.loads((out/"report.json").read_bytes())
        self.assertFalse(report["arms"]["with"]["event_starts_verified"])
        self.assertEqual(report["pair_counts"]["comparable"], 1)
        pair = report["pairs"][0]
        self.assertIn("with: event start times unavailable", pair["timing_exclusions"])
        self.assertIsNone(pair["seconds_saved"])
        self.assertIsNone(pair["evidence_seconds_saved"])

    def test_required_retrieval_uses_only_targets_staged_in_that_arm(self):
        checks = {"must_retrieve": True}
        kit = {"knowledge/net/target.zh-CN.md": "hash"}
        target = ["target", "held-out"]
        self.assertEqual(retrieval_result(checks, target, kit, {"cards_read": ["held-out"]}),
                         {"status": "fail", "eligible_targets": ["target"]})
        self.assertEqual(retrieval_result(checks, target, {}, {"cards_read": []})["status"], "not_applicable")
        self.assertEqual(retrieval_result({}, target, kit, {"cards_read": []})["status"], "not_applicable")

    def test_different_prompt_is_not_a_new_rubric(self):
        src = self.make_run()
        data = self.case.read_text("utf8").replace("rubric_revision: 1", "rubric_revision: 2")
        self.case.write_text(data.replace("new service", "replacement product"), "utf8")
        self.invoke("regrade", src, "--out", self.home/"new", "--case", self.case, ok=False)
        self.case.write_text(data.replace("Separate the checks.", "Verify the requested hop."), "utf8")
        self.invoke("regrade", src, "--out", self.home/"valid", "--case", self.case)
