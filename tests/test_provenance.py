"""Public CLI behavior, no network and no real library."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for d in ("tools", "skills/knowledge-use"):
            shutil.copytree(ROOT / d, self.root / d)
        self.lib = self.root / "knowledge/example"
        self.lib.mkdir(parents=True)

    def pair(self, key, date="2026-10-11", decision="wait", extra=""):
        for label, ext, heading in (("Source", ".md", "What the evidence shows"),
                                    ("来源", ".zh-CN.md", "依据与判断")):
            tpl = ROOT / "skills/knowledge-distill/templates" / ("CARD" + ext)
            card = tpl.read_text("utf8").split("```markdown\n")[1].split("```")[0]
            card = card.replace("distinguish-probe-direction", key)
            lines = [f"**{label}** `{date}` `record:lab/run-8#L2-L5`"] if date else []
            lines += [f"**{'Decision' if label == 'Source' else '判断键'}** `probe-result={decision}`"]
            card = card.replace("## "+heading, "## "+heading + "\n" + "\n".join(lines))
            card = card.replace("2026-12-01", date or "2026-10-11")
            if extra:
                card = card.replace("domain: networking", "domain: networking\n" + extra)
            (self.lib / (key + ext)).write_text(card, "utf8")

    def run_cli(self, *args, ok=True):
        r = subprocess.run([sys.executable, "-IB", "tools/knowledge.py", "--config",
                            self.root/"empty", *args], cwd=self.root, capture_output=True, encoding="utf8")
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode == 0, ok, (args, r.stdout, r.stderr))
        return r.stdout

    def test_as_of_filters_before_ranking_and_open(self):
        self.pair("old")
        self.pair("tomorrow", "2026-12-04")
        self.pair("unknown", None)
        cut = ("--as-of", "2026-12-02")
        hits = self.run_cli("search", "probe", *cut)
        self.assertIn("id=old", hits)
        self.assertNotIn("tomorrow", hits)
        self.assertNotIn("unknown", hits)
        self.run_cli("open", "tomorrow", "--library", "public", *cut, ok=False)
        self.run_cli("check", "--review", "--grounded", ok=False)
        self.assertIn("untraced", self.run_cli("open", "unknown", "--library", "public"))

    def test_retrieval_ignores_locator_words_and_prioritizes_conditions(self):
        self.pair("archive")
        self.pair("decision")
        for f in self.lib.glob("*.md"):
            text = f.read_text("utf8").replace("record:lab/", "record:ledgeronly/")
            marker = "**Source**" if "**Source**" in text else "**来源**"
            if f.name.startswith("archive"):
                text = text.replace(marker, "sharedterm\n" + marker)
            else:
                text = text.replace("## What the evidence shows", "sharedterm\n## What the evidence shows")
                text = text.replace("## 依据与判断", "sharedterm\n## 依据与判断")
            f.write_text(text, "utf8")
        self.assertEqual(self.run_cli("search", "ledgeronly"), "")
        top = self.run_cli("brief", "probe sharedterm", "--limit", "1").splitlines()[-1]
        self.assertEqual(json.loads(top)[0]["id"], "decision")

    def test_cite_binds_date_and_locator_to_one_observation(self):
        self.pair("bound")
        for f in self.lib.glob("*.md"):
            txt = f.read_text("utf8")
            src = next(x for x in txt.splitlines() if "record:lab" in x)
            f.write_text(txt.replace(src, src + "\n" + src.replace("10-11", "10-12").replace(
                "run-8", "run-9")), "utf8")
        base = ("cite", "bound", "--library", "public", "--locator", "record:lab/run-8#L2-L5")
        self.run_cli(*base, "--date", "2026-10-12", ok=False)
        self.run_cli(*base, "--date", "2026-10-11", "--as-of", "2026-10-11", ok=False)
        item = json.loads(self.run_cli(*base, "--date", "2026-10-11"))
        self.assertEqual(item["citation"], "public/bound")
        self.assertEqual(item["scope"], "verify")

    def test_cite_filters_conflicts_and_unknowns(self):
        self.pair("left")
        self.pair("right", decision="allow", extra='variants: [["arch=arm"]]')
        facts = ("--library", "public", "--locator", "record:lab/run-8#L2-L5", "--date", "2026-10-11")
        self.run_cli("cite", "bad-id", *facts, ok=False)
        self.run_cli("cite", "right", *facts, "--fact", "arch=x86", ok=False)
        self.assertEqual(json.loads(self.run_cli("cite", "left", *facts))["conflicts"], ["right"])
        self.assertEqual(json.loads(self.run_cli("cite", "left", *facts, "--fact", "arch=x86"))["conflicts"], [])

    def test_conflicting_claim_survives_limit_and_excludes_impossible_peer(self):
        self.pair("gate")
        self.pair("sibling", decision="allow", extra='variants: [["v=2"]]')
        result = self.run_cli("brief", "gate", "--limit", "1")
        item, = json.loads(result.splitlines()[-1])
        self.assertEqual(item["conflicts"], ["sibling"])
        self.assertEqual(item["citation"], "public/gate")
        self.assertEqual(item["evidence"][0]["locator"], "record:lab/run-8#L2-L5")
        self.assertEqual(item["state"], "conflict")
        out = self.run_cli("open", "gate", "--library", "public", "--fact", "v=1")
        self.assertEqual(json.loads(out.splitlines()[1])["conflicts"], [])

    def test_bad_evidence_rejected_and_missing_information_preserved(self):
        self.pair("candidate", "2026-02-30")
        self.run_cli("check", "--grounded", ok=False)
        self.pair("candidate")
        self.run_cli("check", "--grounded", "--review")
        for f in self.lib.glob("*.md"):
            f.write_text(f.read_text("utf8").replace("#L2-L5", "#L6-L5"), "utf8")
        self.run_cli("check", "--grounded", ok=False)

    def test_strict_review_ignores_free_text_dates_and_fenced_source_examples(self):
        self.pair("candidate", date=None)
        self.run_cli("check")
        self.run_cli("check", "--review", "--id", "candidate", ok=False)
        self.pair("candidate")
        self.run_cli("check", "--review", "--id", "candidate")
        for f in self.lib.glob("*.md"):
            card = f.read_text("utf8")
            src = next(line for line in card.splitlines() if "record:lab" in line)
            f.write_text(card.replace(src, "\n```text\n" + src + "\n```\n"), "utf8")
        self.run_cli("check", "--review", "--id", "candidate", ok=False)

    def test_markup_examples_cannot_hide_or_supply_dated_sources(self):
        for valid, form in (
            (True, "```html\n<!--\n```\n\n{source}"),
            (True, "Literal `<!--`.\n\n{source}"),
            (True, "``literal\ncontinued <!--\nend``\n\n{source}"),
            (False, "<!--\n{source}\n-->"),
            (False, "<!--\n{source}"),
            (False, "``literal\n{source}\nend``"),
            (False, "Escaped \\` <!--\n{source}\n-->"),
            (False, "Unmatched `````` <!--\n{source}\n-->"),
        ):
            with self.subTest(form=form):
                self.pair("candidate")
                documents = []
                for suffix in (".md", ".zh-CN.md"):
                    path = self.lib / ("candidate" + suffix)
                    card = path.read_text("utf8")
                    source = next(line for line in card.splitlines() if "record:lab" in line)
                    changed = card.replace(source, form.format(source=source))
                    path.write_text(changed, "utf8")
                    documents.append(f"~~~~markdown\n{changed.strip()}\n~~~~")
                self.run_cli("check", "--review", "--id", "candidate", ok=valid)
                p = subprocess.run(
                    [sys.executable, "-IB", "tools/knowledge.py", "--config", self.root / "empty",
                     "preview", "--library", "public", "--topic", "example"],
                    cwd=self.root, input="\n\n".join(documents), capture_output=True, encoding="utf8",
                )
                self.assertEqual(p.returncode, 0 if valid else 1, (p.stdout, p.stderr))
                if not valid:
                    self.assertIn("missing dated source locator", p.stderr)
                    self.assertNotIn("review=", p.stdout)

    def test_allowlist_for_new_drafts_and_no_extra_case(self):
        sys.path.insert(0, str(ROOT/"evals"))
        self.addCleanup(sys.path.pop, 0)
        from drafts import verify_drafts
        self.pair("alpha")
        ok = {("2026-10-11", "record:lab/run-8#L2-L5")}
        self.assertEqual(verify_drafts(self.root, ok)["cards"], ["alpha"])
        with self.assertRaisesRegex(ValueError, "not present"):
            verify_drafts(self.root, {("2026-10-12", "record:lab/run-8#L2-L5")})
        (self.root/"evals").mkdir()
        with self.assertRaisesRegex(ValueError, "non-card"):
            verify_drafts(self.root, ok)

    def test_later_peer_cannot_leak_via_conflict_metadata(self):
        self.pair("one")
        self.pair("later", "2026-12-18", decision="allow")
        cut = ("--as-of", "2026-11-01")
        result = self.run_cli("brief", "one", *cut)
        self.assertNotIn("later", result)
        self.assertEqual(json.loads(result.splitlines()[-1])[0]["state"], "traceable")
        self.assertEqual(self.run_cli("brief", "one", "--as-of", "2026-09-01"), "")
        self.assertEqual(self.run_cli("brief", "unfindableqqq"), "")
        self.run_cli("open", "one", "--library", "unregistered", ok=False)

    def test_both_sources_must_predate_cutoff(self):
        self.pair("mixed")
        for f in self.lib.glob("*.md"):
            content = f.read_text("utf8")
            original = next(line for line in content.splitlines() if "record:lab" in line)
            f.write_text(content.replace(original, original + "\n" + original.replace(
                "2026-10-11", "2026-12-11")), "utf8")
        self.assertEqual(self.run_cli("brief", "mixed", "--as-of", "2026-11-30"), "")
        self.assertIn("mixed", self.run_cli("brief", "mixed", "--as-of", "2026-12-11"))

    def test_missing_evidence_does_not_invoke_model(self):
        sys.path.insert(0, str(ROOT/"evals"))
        self.addCleanup(sys.path.pop, 0)
        import drafts
        from unittest.mock import patch
        user = self.root/"ticket.txt"
        user.write_text("I think it passed. No recorded result.", "utf8")
        with patch.object(drafts, "ask") as model:
            with self.assertRaisesRegex(ValueError, "No dated source"):
                drafts.generate([user], self.root/"out", "dummy", 5, "low", cards_only=True)
        model.assert_not_called()
        self.assertFalse((self.root/"out/review").exists())
