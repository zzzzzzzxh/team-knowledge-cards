"""Public CLI. No dependency on a real client login, repository or network."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class EvalFlow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.work = self.home / "source"
        self.work.mkdir()
        (self.work / "guide.txt").write_text("Evidence available before the decision")
        self.lib = self.home/"library"
        folder = self.lib/"knowledge/net"
        folder.mkdir(parents=True)
        for suffix in (".md", ".zh-CN.md"):
            template = ROOT/"skills/knowledge-distill/templates"/("CARD" + suffix)
            data = template.read_text("utf8").split("```markdown\n")[1].split("```")[0]
            (folder/("distinguish-probe-direction" + suffix)).write_text(data, "utf8")
        self.case = self.home / "case.md"
        self.case.write_text("""---
id: net-example
source_group: exercise-5
kind: regression
repository: sample/fixture
revision: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
knowledge_refs: ["public/distinguish-probe-direction"]
rubric_revision: 1
workspace_access: ["read_snapshot"]
---
## Answering agent
Is the new service usable? Review the current evidence.
## Prior context
The health record arrived earlier.
## Grader only
- Fact 1 · Separate the checks.
- Action 1 · Inspect the other direction.
- Equivalent routes · Match logs.
- Critical errors · Unsupported confirmation.
""", "utf8")

    def invoke(self, *args, ok=True):
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", ROOT/"evals/run.py", *args],
                           cwd=self.home, capture_output=True, encoding="utf8")
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode == 0, ok, (r.stderr, r.stdout))
        return r.stdout if ok else r.stderr

    def plan(self, mode, folder, *flags, ok=True):
        self.invoke(mode, self.case, "--library-root", self.lib, "--snapshot", self.work,
                    "--out", self.home/folder, "--plan-only", "--model", "offline",
                    *flags, ok=ok)
        if ok:
            return json.loads((self.home/folder/"plan.json").read_bytes())

    def test_check_and_frozen_card_toggle(self):
        self.invoke("check", self.case, "--library-root", self.lib)
        plan = self.plan("rerun", "trial")
        self.assertEqual(set(plan["arms"]), {"without", "with"})
        self.assertNotIn("earlier", plan["prompt"])
        self.assertNotIn("Critical", plan["prompt"])
        base, full = (plan["arms"][a]["kit"] for a in ("without", "with"))
        self.assertEqual(base, {n: h for n, h in full.items() if not n.startswith("knowledge/")})
        self.assertEqual(len(full)-len(base), 2)
        self.assertFalse(any(k.startswith(("docs/", "evals/", "tests/")) for k in full))
        self.assertEqual(list(plan["files"]), ["guide.txt"])
        self.plan("rerun", "trial", ok=False)

    def test_input_review_binds_inspectable_work_and_toolkit(self):
        plan = self.plan("rerun", "preview")
        preview = self.home/"preview"
        self.assertEqual((preview/"review-inputs/work/guide.txt").read_bytes(),
                         (self.work/"guide.txt").read_bytes())
        kit = preview/"review-inputs/kits/with"
        self.assertEqual(len([f for f in kit.rglob("*") if f.is_file()]), len(plan["arms"]["with"]["kit"]))
        draft = json.loads((preview/"input-review-template.json").read_bytes())
        draft.update(reviewer="Synthetic reviewer", notes="Reviewed preview bytes", approved=True)
        approved = self.home/"approved.json"
        approved.write_text(json.dumps(draft), "utf8")
        self.plan("rerun", "same", "--input-review", approved)
        (self.work/"guide.txt").write_text("Rewritten scoring hint after approval", "utf8")
        self.plan("rerun", "changed", "--input-review", approved, ok=False)
        self.assertFalse((self.home/"changed").exists())

    def test_replay_separates_prefix_and_refuses_native_rsim(self):
        p = self.plan("replay", "local")
        self.assertIn("earlier", p["prompt"])
        self.assertNotIn("Grader only", p["prompt"])
        self.plan("replay", "future", "--backend", "rsim", ok=False)
        self.assertFalse((self.home/"future").exists())
        self.assertEqual(p["scope"], "reconstructed_decision")
        self.assertEqual(p["backend"], "local")
        self.assertIn("prior_context", p["fixed_inputs"])
        self.assertNotIn("prior_context", self.plan("rerun", "fresh")["fixed_inputs"])

    def test_forbidden_fixture_is_not_staged(self):
        (self.work/"evals").mkdir()
        (self.work/"evals/case.md").write_text("answer key")
        self.plan("rerun", "bad", ok=False)

    def test_renamed_rubric_cannot_enter_a_fixture(self):
        (self.work/"hidden-plan.md").write_bytes(self.case.read_bytes())
        self.plan("rerun", "bad-rubric", ok=False)
        self.assertFalse((self.home/"bad-rubric").exists())

    def test_specific_card_removal_keeps_unrelated_knowledge(self):
        for f in list(self.lib.rglob("*.md")):
            other = f.with_name(f.name.replace("distinguish-probe-direction","another-lesson"))
            other.write_bytes(f.read_bytes().replace(b"distinguish-probe-direction",b"another-lesson"))
        plan = self.plan("rerun", "focused", "--card", "distinguish-probe-direction")
        self.assertEqual(plan["targets"], ["distinguish-probe-direction"])
        self.assertEqual(len([n for n in plan["arms"]["without"]["kit"] if "another-lesson" in n]), 2)
        self.plan("rerun", "other", "--card", "another-lesson", ok=False)

    def test_snapshot_accepts_material_only_tasks(self):
        doc = self.case.read_text("utf8")
        self.case.write_text("\n".join(line for line in doc.splitlines()
                             if not line.startswith(("repository:", "revision:"))), "utf8")
        trial = self.plan("rerun", "no-git")
        self.assertEqual(trial["input_type"], "directory")

    def test_regrade_checks_hashes_and_never_replays_an_answer(self):
        self.plan("rerun", "unrun")
        out = self.home/"review"
        self.invoke("regrade", self.home/"unrun", "--out", out)
        report = json.loads((out/"report.json").read_bytes())
        self.assertEqual(report["attempts"], dict(planned=2, started=0, completed=0, reported_complete=0, receipt_verified=0,
                                                 protocol_qualified=0, excluded=2))
        self.assertEqual(report["pairs"][0]["outcome"], "excluded")

    def test_release_arms(self):
        p = self.plan("rerun", "full", "--compare", "release")
        self.assertEqual(p["arms"]["native"]["kit"], {})
        for k, v in p["arms"]["skill"]["kit"].items():
            if k.startswith("knowledge/"):
                self.assertEqual(p["arms"]["tools"]["kit"][k], v)

    def test_aa_keeps_the_entire_kit_constant(self):
        p = self.plan("rerun", "aa", "--compare", "aa")
        self.assertEqual(p["arms"]["first"], p["arms"]["second"])
        p = self.plan("rerun", "models", "--compare", "model", "--baseline-model", "baseline-model")
        self.assertEqual(p["arms"]["baseline"]["kit"], p["arms"]["candidate"]["kit"])
        self.assertNotEqual(p["arms"]["baseline"]["model"], p["arms"]["candidate"]["model"])

    def test_revised_card_is_a_library_only_difference(self):
        import shutil
        old = self.home/"old"
        shutil.copytree(self.lib, old)
        self.plan("rerun", "no-difference", "--compare", "library", "--baseline", old, ok=False)
        for f in old.rglob("*.md"):
            f.write_bytes(f.read_bytes().replace(b"HTTP 200", b"HTTP 201"))
        p = self.plan("rerun", "changed", "--compare", "library", "--baseline", old)
        a, b = (p["arms"][k]["kit"] for k in ("baseline", "candidate"))
        self.assertEqual(sum(a[n] != b[n] for n in a), 2)

    def test_impact_lists_only_associated_cases(self):
        self.case.write_text(self.case.read_text("utf8").replace(
            "rubric_revision:",'dependencies: ["examples/**/Dockerfile*"]\nrubric_revision:'), "utf8")
        output = self.invoke("check", self.case, "--library-root", self.lib,
                             "--changed", "examples/tool/Dockerfile.foo")
        self.assertIn("affected", output)
        self.assertIn("net-example", output)
