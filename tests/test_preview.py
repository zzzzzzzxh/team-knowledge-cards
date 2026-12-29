"""Draft validation must not create any knowledge files before approval."""

from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "skills/knowledge-distill/templates"


def document(suffix):
    return (TEMPLATES / ("CARD" + suffix)).read_text("utf8").split("```markdown\n")[1].split("```")[0]


def with_source(card, suffix):
    heading = "## 依据与判断" if suffix == ".zh-CN.md" else "## What the evidence shows"
    label = "来源" if suffix == ".zh-CN.md" else "Source"
    source = f"**{label}** `2026-12-01` `record:synthetic/probe.txt#L1`"
    return card.replace(heading, heading + "\n" + source)


class PreviewTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.lib = Path(temp.name).resolve()
        (self.lib / "tools").mkdir()
        self.tool = self.lib / "tools/knowledge.py"
        shutil.copyfile(ROOT / "tools/knowledge.py", self.tool)
        self.en, self.zh = [with_source(document(suffix), suffix)
                            for suffix in (".md", ".zh-CN.md")]

    def preview(self, *cards, topic="networking", ok=False, label="markdown", expect=None, library="public"):
        home = str(self.lib)
        env = dict(os.environ, HOME=home, USERPROFILE=home)
        fence = "```"
        body = "\n\n".join(f"{fence}{label}\n{card.strip()}\n{fence}" for card in cards)
        args = [
            sys.executable,
            "-IB",
            "-X",
            "utf8",
            self.tool,
            "preview",
            "--library",
            library,
            "--topic",
            topic,
        ]
        if expect is not None:
            args.extend(["--expect", expect])
        before = {p: p.read_bytes() for p in self.lib.rglob("*.md") if p.is_file()}
        res = subprocess.run(args, input=body.encode(), capture_output=True, cwd=self.lib, env=env)
        self.assertNotIn(b"Traceback", res.stderr)
        self.assertEqual(res.returncode == 0, ok, res.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in self.lib.rglob("*.md") if p.is_file()})
        return res

    def test_preview_checks_both_languages_without_writing(self):
        r = self.preview(self.zh, self.en, topic="network/team-probes", ok=True)
        self.assertIn(b"1 bilingual", r.stdout)
        self.assertNotIn(b"HTTP 200", r.stdout)
        self.assertFalse((self.lib / "knowledge").exists())

    def write_original(self):
        folder = self.lib / "knowledge/networking"
        folder.mkdir(parents=True)
        for suffix, card in [(".md", self.en), (".zh-CN.md", self.zh)]:
            (folder / ("distinguish-probe-direction" + suffix)).write_text(card, encoding="utf8")
        return folder

    def test_recheck_rejects_changed_destination_draft_and_existing_files(self):
        old = self.preview(self.en, self.zh, ok=True).stdout.split(b"review=")[1].split()[0].decode()
        self.preview(self.zh, self.en, expect=old, ok=True)
        self.preview(self.en, self.zh, topic="another", expect=old)
        self.preview(self.en + "\nAnother sentence.", self.zh, expect=old)
        folder = self.write_original()
        self.preview(self.en, self.zh, expect=old)
        current = self.preview(self.en, self.zh, ok=True).stdout
        self.assertIn(b"unchanged", current)
        token = current.split(b"review=")[1].split()[0].decode()
        path = folder / "distinguish-probe-direction.md"
        path.write_text(self.en + "\nA separate edit.", encoding="utf8")
        self.preview(self.en, self.zh, expect=token)
        self.assertIn(b"revise", self.preview(self.en, self.zh, ok=True).stdout)

    def test_semantic_deduplication_is_left_to_the_reviewer(self):
        self.write_original()
        rewritten = [c.replace("id: distinguish-probe-direction", "id: other") for c in (self.en, self.zh)]
        reply = self.preview(*rewritten, topic="new", ok=True)
        self.assertIn(b"action=create", reply.stdout)
        self.assertNotIn(b"HTTP 200", reply.stdout)
        self.assertFalse((self.lib / "knowledge/new").exists())

    def test_preview_rejects_missing_source_and_noncanonical_new_names(self):
        for variants in ((document(".md"), document(".zh-CN.md")),
                         (self.en, document(".zh-CN.md"))):
            answer = self.preview(*variants)
            self.assertIn(b"missing dated source locator", answer.stderr)
        for topic in ("Mixed_Case", "lab/aux", "lab/part--name"):
            self.assertIn(b"lowercase hyphenated", self.preview(self.en, self.zh, topic=topic).stderr)
        for old, new in (("id: distinguish-probe-direction", "id: legacy_probe"),
                         ("domain: networking", "domain: legacy_domain")):
            answer = self.preview(*(card.replace(old, new) for card in (self.en, self.zh)))
            self.assertIn(b"lowercase hyphenated", answer.stderr)

    def test_preview_accepts_fragment_in_draft_and_preserves_legacy_id(self):
        folder = self.write_original()
        legacy = "legacy_probe"
        for suffix in (".md", ".zh-CN.md"):
            path = folder / ("distinguish-probe-direction" + suffix)
            dest = folder / (legacy + suffix)
            path.rename(dest)
            dest.write_text(dest.read_text("utf8").replace("distinguish-probe-direction", legacy), "utf8")
        drafts = [c.replace("distinguish-probe-direction", legacy)
                  + '\n\n[Details](#receiver)\n\n<a id="receiver"></a>'
                  for c in (self.en, self.zh)]
        self.assertIn(b"action=revise", self.preview(*drafts, ok=True).stdout)
        result = self.preview(*(draft.replace('id="receiver"', 'id="absent"') for draft in drafts))
        self.assertIn(b"missing or unsupported local card fragment", result.stderr)

    def recovery_pair(self, key, additions=("", ""), *, save=True):
        folder = self.lib / "knowledge/networking"
        cards = tuple(card.replace("id: distinguish-probe-direction", f"id: {key}") + addition
                      for card, addition in zip((self.en, self.zh), additions))
        if save:
            folder.mkdir(parents=True, exist_ok=True)
            for suffix, card in zip((".md", ".zh-CN.md"), cards):
                (folder / (key + suffix)).write_text(card, encoding="utf8")
        return cards

    def library_cli(self, *args):
        return subprocess.run([sys.executable, "-IB", "-X", "utf8", self.tool,
                               "--config", self.lib / "unused.json", *args],
                              cwd=self.lib, capture_output=True)

    def test_fragment_recovery_releases_both_languages_after_reviewed_edit(self):
        missing = '\n\n[Details](#missing-heading)\n'
        fixed = '\n\n[Details](#recovery)\n\n<a id="recovery"></a>\n'
        self.recovery_pair("good-card")
        self.recovery_pair("legacy-card", (missing, missing))
        for lang in ("en", "zh-CN"):
            result = self.library_cli("open", "good-card", "--library", "public", "--lang", lang)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"BEGIN_TEAM_CARD", result.stdout)
            self.assertIn(b"card-quarantine: 1", result.stderr)
            bad = self.library_cli("open", "legacy-card", "--library", "public", "--lang", lang)
            self.assertEqual(bad.returncode, 1)
            self.assertEqual(bad.stdout, b"")
        search = self.library_cli("search", "legacy-card")
        self.assertNotIn(b"legacy-card.md", search.stdout)
        self.assertIn(b"card-quarantine: 1", search.stderr)
        cite = self.library_cli("cite", "legacy-card", "--library", "public", "--date", "2026-12-01",
                                "--locator", "record:synthetic/probe.txt#L1")
        self.assertEqual((cite.returncode, cite.stdout), (1, b""))
        diagnostics = self.library_cli("check", "--review", "--id", "good-card")
        self.assertEqual(diagnostics.returncode, 1)
        for suffix in (b".md", b".zh-CN.md"):
            self.assertIn(b"legacy-card" + suffix + b": missing or unsupported", diagnostics.stderr)
        proposal = self.recovery_pair("new-card", save=False)
        self.assertIn(b"action=create", self.preview(*proposal, ok=True).stdout)

        bad_draft = self.recovery_pair("legacy-card", (missing, missing), save=False)
        refusal = self.preview(*bad_draft)
        self.assertIn(b"missing or unsupported", refusal.stderr)
        self.assertNotIn(b"review=", refusal.stdout)
        proposal = self.recovery_pair("legacy-card", (fixed, fixed), save=False)
        repair = self.preview(*proposal, ok=True)
        self.assertIn(b"action=revise", repair.stdout)
        token = repair.stdout.split(b"review=")[1].split()[0].decode()
        self.preview(*proposal, expect=token, ok=True)
        self.recovery_pair("legacy-card", (fixed, fixed))
        self.assertEqual(self.library_cli("check", "--review").returncode, 0)
        recovered = self.library_cli("open", "legacy-card", "--library", "public")
        self.assertEqual((recovered.returncode, recovered.stderr), (0, b""))

    def test_inbound_links_and_decision_peers_are_withheld_transitively(self):
        broken = '\n\n[Details](#missing-heading)\n'
        decision = ("\n**Decision** `probe-outcome=hold`", "\n**\u5224\u65ad\u952e** `probe-outcome=hold`")
        headings = ("## What the evidence shows", "## \u4f9d\u636e\u4e0e\u5224\u65ad")
        def add_decision(key, addition):
            folders = self.lib / "knowledge/networking"
            self.recovery_pair(key, (addition, addition))
            for suffix, heading, marker in zip((".md", ".zh-CN.md"), headings, decision):
                path = folders / (key + suffix)
                path.write_text(path.read_text("utf8").replace(heading, heading + marker), "utf8")
        add_decision("legacy-card", broken)
        add_decision("same-decision", "")
        for source, target in (("inbound-card", "legacy-card"), ("transitive-card", "inbound-card")):
            self.recovery_pair(source, tuple(f"\n\n[Details]({target}{suffix})\n"
                                             for suffix in (".md", ".zh-CN.md")))
        self.recovery_pair("unrelated-card")
        for key in ("legacy-card", "same-decision", "inbound-card", "transitive-card", "unrelated-card"):
            result = self.library_cli("open", key, "--library", "public")
            self.assertEqual(result.returncode, 0 if key == "unrelated-card" else 1)
            self.assertIn(b"card-quarantine: 4", result.stderr)
            self.assertNotIn(b"legacy-card", result.stderr)
            if key != "unrelated-card":
                self.assertEqual(result.stdout, b"")
        linked = self.recovery_pair("new-card", ("\n\n[Details](legacy-card.md)\n",
                                                 "\n\n[Details](legacy-card.zh-CN.md)\n"), save=False)
        self.assertIn(b"withheld", self.preview(*linked).stderr)

    def test_local_link_errors_are_repairable_but_unsafe_paths_stop_lookup(self):
        self.recovery_pair("good-card")
        self.recovery_pair("target-card")
        for en, zh in (("target-card.zh-CN.md", "target-card.zh-CN.md"),
                       ("missing-card.md", "missing-card.zh-CN.md")):
            self.recovery_pair("legacy-card", tuple(f"\n\n[Details]({s})" for s in (en, zh)))
            good = self.library_cli("open", "good-card", "--library", "public")
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertIn(b"card-quarantine: 1", good.stderr)
            self.assertNotEqual(self.library_cli("check").returncode, 0)
            self.preview(*self.recovery_pair("legacy-card", save=False), ok=True)
        link = "\n\n[bad](../../outside.md)"
        self.recovery_pair("legacy-card", (link, link))
        result = self.library_cli("open", "good-card", "--library", "public")
        self.assertEqual((result.returncode, result.stdout), (1, b""))
        self.assertIn(b"invalid-library", self.preview(self.en, self.zh).stderr)

    def test_reference_definitions_require_inline_link_migration(self):
        anchor = '\n\n<a id="receiver"></a>\n'
        self.recovery_pair("target-card", (anchor, anchor))
        self.recovery_pair("unrelated-card")
        self.recovery_pair("inbound-card", ("\n\n[Details](legacy-card.md)\n",
                                            "\n\n[详情](legacy-card.zh-CN.md)\n"))
        forms = (
            ("", " ", "receiver"),
            ("", "\n  ", "receiver"),
            ("", "\n  ", "absent"),
            ("> ", "\n>   ", "absent"),
            ("> > ", "\n> >   ", "absent"),
        )
        for prefix, separator, fragment in forms:
            with self.subTest(prefix=prefix, separator=separator, fragment=fragment):
                additions = tuple(
                    f"\n\n{prefix}[{label}][ref]\n\n"
                    f"{prefix}[ref]:{separator}target-card{suffix}#{fragment}\n"
                    for label, suffix in (("Details", ".md"), ("详情", ".zh-CN.md")))
                drafts = self.recovery_pair("legacy-card", additions)
                for lang in ("en", "zh-CN"):
                    good = self.library_cli("open", "unrelated-card", "--library", "public", "--lang", lang)
                    self.assertEqual(good.returncode, 0, good.stderr)
                    self.assertIn(b"BEGIN_TEAM_CARD", good.stdout)
                    self.assertIn(b"card-quarantine: 2", good.stderr)
                    for key in ("legacy-card", "inbound-card"):
                        bad = self.library_cli("open", key, "--library", "public", "--lang", lang)
                        self.assertEqual((bad.returncode, bad.stdout), (1, b""))
                        self.assertIn(b"card-quarantine: 2", bad.stderr)
                checked = self.library_cli("check", "--review")
                self.assertEqual((checked.returncode, checked.stdout), (1, b""))
                for name in (b"legacy-card.md", b"legacy-card.zh-CN.md"):
                    self.assertIn(name + b": reference definitions are unsupported", checked.stderr)
                rejected = self.preview(*drafts)
                self.assertIn(b"reference definitions are unsupported", rejected.stderr)
                self.assertNotIn(b"review=", rejected.stdout)

        search = self.library_cli("search", "legacy-card")
        self.assertEqual(search.returncode, 0, search.stderr)
        self.assertNotIn(b"legacy-card.md", search.stdout)
        inline = ("\n\n[Details](target-card.md#receiver)\n",
                  "\n\n[详情](target-card.zh-CN.md#receiver)\n")
        repair = self.recovery_pair("legacy-card", inline, save=False)
        result = self.preview(*repair, ok=True)
        self.assertIn(b"action=revise", result.stdout)
        token = result.stdout.split(b"review=")[1].split()[0].decode()
        self.preview(*repair, expect=token, ok=True)
        stale = self.preview(repair[0] + "\nClarification.", repair[1], expect=token)
        self.assertIn(b"Review changed", stale.stderr)
        self.recovery_pair("legacy-card", inline)
        checked = self.library_cli("check", "--review")
        self.assertEqual((checked.returncode, checked.stderr), (0, b""))
        for key in ("legacy-card", "inbound-card"):
            opened = self.library_cli("open", key, "--library", "public")
            self.assertEqual((opened.returncode, opened.stderr), (0, b""))
            self.assertIn(b"BEGIN_TEAM_CARD", opened.stdout)

    def test_historical_quarantine_propagates_only_within_the_cutoff(self):
        markers = ("**Decision**", "**判断键**")
        headings = ("## What the evidence shows", "## 依据与判断")
        first_day, next_day = "2026-12-01", "2026-12-02"

        def decision_pair(key, day, addition=""):
            cards = self.recovery_pair(key, (addition, addition), save=False)
            folder = self.lib / "knowledge/networking"
            folder.mkdir(parents=True, exist_ok=True)
            for card, heading, marker, suffix in zip(cards, headings, markers, (".md", ".zh-CN.md")):
                card = card.replace(first_day, day).replace(heading, heading + f"\n{marker} `probe-outcome=hold`")
                (folder / (key + suffix)).write_text(card, "utf8")

        decision_pair("early-card", first_day)
        before = self.library_cli("open", "early-card", "--library", "public", "--as-of", first_day)
        self.assertEqual((before.returncode, before.stderr), (0, b""))
        decision_pair("future-card", next_day, "\n\n[Details](#missing-heading)\n")
        for lang in ("en", "zh-CN"):
            args = ("open", "early-card", "--library", "public", "--lang", lang)
            early = self.library_cli(*args, "--as-of", first_day)
            self.assertEqual((early.returncode, early.stderr), (0, b""))
            self.assertIn(b"BEGIN_TEAM_CARD", early.stdout)
            if lang == "en":
                self.assertEqual(early.stdout, before.stdout)
            for cutoff in ((), ("--as-of", next_day)):
                later = self.library_cli(*args, *cutoff)
                self.assertEqual((later.returncode, later.stdout), (1, b""))
                self.assertIn(b"card-quarantine: 2", later.stderr)
        too_early = self.library_cli("open", "early-card", "--library", "public", "--as-of", "2026-11-30")
        self.assertEqual((too_early.returncode, too_early.stdout), (1, b""))
        self.assertNotIn(b"card-quarantine", too_early.stderr)
        checked = self.library_cli("check", "--review")
        self.assertEqual(checked.returncode, 1)
        self.assertIn(b"future-card.md: missing or unsupported local card fragment", checked.stderr)

    def test_fenced_reference_and_comment_literals_do_not_hide_a_real_source(self):
        literal = "\n~~~text\n<!--\n[ref]:\n  missing.md#absent\n~~~"
        headings = ("## What the evidence shows", "## 依据与判断")
        drafts = tuple(card.replace(heading, heading + literal)
                       for card, heading in zip((self.en, self.zh), headings))
        self.assertIn(b"action=create", self.preview(*drafts, ok=True).stdout)
        markers = ("**Source**", "**来源**")
        hidden = []
        for card, marker in zip(drafts, markers):
            source = next(line for line in card.splitlines() if line.startswith(marker))
            hidden.append(card.replace(source, f"<!--\n{source}\n-->"))
        denied = self.preview(*hidden)
        self.assertIn(b"missing dated source locator", denied.stderr)
        self.assertNotIn(b"review=", denied.stdout)

    def test_fragment_target_rejects_inline_and_multiline_html_anchors(self):
        anchor = '\n\n<a id="receiver"></a>\n'
        links = ("\n\n[Details](target-card.md#receiver)\n",
                 "\n\n[Details](target-card.zh-CN.md#receiver)\n")
        for declaration in (
            'Text <a id="receiver"></a>\n', "Text <A id=receiver></A>\n",
            "Text <a\n id='receiver' />\n", "Text <span id='receiver'></span>\n",
        ):
            with self.subTest(declaration=declaration):
                extra = anchor + "\n" + declaration
                self.recovery_pair("target-card", (extra, extra))
                result = self.preview(*self.recovery_pair("source-card", links, save=False))
                self.assertIn(b"missing or unsupported local card fragment", result.stderr)
                self.recovery_pair("source-card", links)
                checked = self.library_cli("check", "--review")
                self.assertEqual(checked.returncode, 1)
                self.assertIn(b"missing or unsupported local card fragment", checked.stderr)
                for file in (self.lib / "knowledge/networking").glob("source-card*.md"):
                    file.unlink()
        literal = anchor + '\nText `<a id="receiver"></a>`.\n'
        self.recovery_pair("target-card", (literal, literal))
        repaired = self.recovery_pair("source-card", links, save=False)
        self.preview(*repaired, ok=True)
        self.recovery_pair("source-card", links)
        self.assertEqual(self.library_cli("check", "--review").returncode, 0)

    def test_preview_rejects_removal_of_anchor_needed_by_saved_pair(self):
        anchor = '\n\n<a id="receiver"></a>\n'
        self.recovery_pair("target-card", (anchor, anchor))
        self.recovery_pair("source-card", ("\n\n[Details](target-card.md#receiver)\n",
                                          "\n\n[Details](target-card.zh-CN.md#receiver)\n"))
        draft = self.recovery_pair("target-card", save=False)
        refused = self.preview(*draft)
        self.assertIn(b"newly affected pair withheld", refused.stderr)
        self.assertNotIn(b"review=", refused.stdout)

    def test_directory_or_file_blocking_draft_path(self):
        folder = self.lib / "knowledge/local"
        (folder / "distinguish-probe-direction.md").mkdir(parents=True)
        self.preview(self.en, self.zh, topic="local")
        (folder / "flat").write_bytes(b"preserve")
        self.preview(self.en, self.zh, topic="local/flat/child")
        self.assertEqual((folder / "flat").read_bytes(), b"preserve")

    def test_hardlinked_file_must_not_be_confirmed_for_replacement(self):
        folder = self.write_original()
        original = folder / "distinguish-probe-direction.md"
        try:
            os.link(original, self.lib / "also-used-elsewhere")
        except OSError:
            self.skipTest("This filesystem does not support hard links")
        self.preview(self.en, self.zh)

    def test_same_cards_in_another_library_require_new_review(self):
        import json
        private = self.lib.parent / (self.lib.name + "-separate")
        private.mkdir()
        self.addCleanup(private.rmdir)
        config = self.lib / ".team-knowledge/config.json"
        config.parent.mkdir()
        config.write_text(json.dumps({"knowledge_bases": [
            {"id": "team", "root": str(private), "visibility": "private"}
        ]}), encoding="utf8")
        current = self.preview(self.en, self.zh, ok=True).stdout
        token = current.split(b"review=")[1].split()[0].decode()
        reply = self.preview(self.en, self.zh, library="team", expect=token)
        self.assertIn(b"Review changed", reply.stderr)
        self.assertEqual(list(private.iterdir()), [])

    def test_unlabelled_markdown_fences_still_require_two_valid_cards(self):
        self.preview(self.en, self.zh, label="", ok=True)
        self.preview(self.en, self.en, label="")
        self.preview(self.en, self.zh, self.zh, label="")
        self.preview(self.en, self.zh, label="python")

    def test_changed_scope_prompts_review_without_updating_a_card(self):
        dest = self.lib / "knowledge/networking"
        dest.mkdir(parents=True)
        for suffix, card in [(".md", self.en), (".zh-CN.md", self.zh)]:
            (dest / ("distinguish-probe-direction" + suffix)).write_text(card, encoding="utf8")
        changed = [c.replace("requires:", 'variants: [["version=old"], ["version=new","mode=full"]]\nrequires:')
                   for c in [self.en, self.zh]]
        self.assertIn(b"Scope changed", self.preview(*changed, ok=True).stdout)
        self.assertNotIn(b"Scope changed", self.preview(self.en, self.zh, ok=True).stdout)
        self.preview(*changed, topic="other", ok=False)

    def test_history_excludes_future_cards_before_deciding_whether_any_are_usable(self):
        folder = self.write_original()
        (folder / "distinguish-probe-direction.md").unlink()
        args = ("search", "probe", "--as-of", "2026-12-01")
        before = self.library_cli(*args)
        self.assertNotEqual(before.returncode, 0)
        self.recovery_pair("future")
        for path in folder.glob("future*.md"):
            path.write_text(path.read_text("utf8").replace("2026-12-01", "2026-12-02"), "utf8")
        after = self.library_cli(*args)
        self.assertEqual((before.returncode, before.stderr), (after.returncode, after.stderr))

    def test_code_only_steps_and_wrapped_link_labels(self):
        steps = ("## What to do next", "## 下一步")
        limits = ("## Limits and review", "## 边界与复核")
        pair = [card.partition(step)[0] + step + "\n`command -v python`\n" + limit + card.partition(limit)[2]
                for card, step, limit in zip((self.en, self.zh), steps, limits)]
        self.preview(*pair, ok=True)
        with_bad_link = [card + "\n[see\nmore](missing.md)" for card in pair]
        self.assertIn(b"invalid local card link", self.preview(*with_bad_link).stderr)

    def test_empty_duplicate_partial_invalid_pair(self):
        for cards in [
            [],
            [self.en],
            [self.zh, self.zh],
            [self.en, self.zh, self.en],
            [self.en, self.zh.replace("#L1`", "#L2`")],
            [self.en, self.zh.replace("## 下一步", "## What to do next")],
            [self.en, self.zh.replace("sandbox", "different")],
        ]:
            with self.subTest(length=len(cards)):
                self.preview(*cards)

    def test_translation_is_semantic_but_branch_membership_and_source_pairs_are_exact(self):
        en = self.en.replace("**Trap**", "Note").replace("**Check**", "First")
        zh = self.zh.replace("## 适用条件", "## 适用条件  ").replace(
            '["sandbox", "health-check"]', '["health-check", "sandbox"]')
        en += "\nCheck `item` twice. Read `item` within 1 s."
        zh += "\n在 1000 ms 内检查两次 `item`。"
        en = en.replace("hardware: []", 'variants: [["a=1","b=2"],["a=2"]]')
        zh = zh.replace("hardware: []", 'variants: [["a=2"],["b=2","a=1"]]')
        result = self.preview(en, zh, ok=True)
        self.assertIn(b"Review numeric differences", result.stdout)
        self.preview(en, zh.replace('["a=2"],["b=2","a=1"]', '["a=2","b=2"],["a=1"]'))
        self.preview(en, zh.replace("record:synthetic", "record:other"))

    def test_example_markup_is_inert_and_a_source_alone_is_not_an_observation(self):
        example = "\n~~~markdown\n## Heading\n[x](absent.md)\n~~~\n`[x](absent.md)`"
        self.preview(self.en + example, self.zh, ok=True)
        source = next(line for line in self.en.splitlines() if line.startswith("**Source**"))
        empty = (self.en.partition(source)[0] + source + "\n<!-- no observation -->\n"
                 + "## What to do next" + self.en.partition("## What to do next")[2])
        self.assertIn(b"observation", self.preview(empty, self.zh).stderr)
        self.preview(*(s.replace("probe.txt", "C++-probe.txt") for s in (self.en, self.zh)), ok=True)

    def test_incomplete_pair_can_be_repaired_but_concurrent_changes_invalidate_review(self):
        folder = self.write_original()
        path = folder / "distinguish-probe-direction.zh-CN.md"
        path.unlink()
        repair = self.preview(self.en, self.zh, ok=True)
        self.assertIn(b"action=revise", repair.stdout)
        approved = repair.stdout.split(b"review=")[1].split()[0].decode()
        path.write_text(self.zh, "utf8")
        self.assertIn(b"Review changed", self.preview(self.en, self.zh, expect=approved).stderr)
        path.write_text(self.zh.replace("tags:", "invalid-field:"), "utf8")
        self.preview(self.en, self.zh, ok=True)

    def test_missing_translation_does_not_hide_unrelated_cards_or_break_historical_reads(self):
        folder = self.write_original()
        self.recovery_pair("unrelated")
        (folder / "distinguish-probe-direction.md").unlink()
        self.recovery_pair("dependent", ("\n[See](distinguish-probe-direction.md)",
                                         "\n[详见](distinguish-probe-direction.zh-CN.md)"))
        for cutoff in ((), ("--as-of", "2026-12-01")):
            ok = self.library_cli("open", "unrelated", "--library", "public", *cutoff)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn(b"card-quarantine: 2", ok.stderr)
            bad = self.library_cli("open", "dependent", "--library", "public", *cutoff)
            self.assertEqual((bad.returncode, bad.stdout), (1, b""))
        self.assertNotEqual(self.library_cli("check").returncode, 0)
        self.preview(self.en, self.zh, ok=True)

    def test_existing_legacy_topic_can_be_revised_in_place_only(self):
        folder = self.write_original()
        folder.rename(folder.with_name("Old_Topic"))
        self.preview(self.en, self.zh, topic="Old_Topic", ok=True)
        self.preview(self.en, self.zh, topic="other")
        self.preview(*self.recovery_pair("extra", save=False), topic="Old_Topic")

    def test_sources_may_move_but_dates_cannot_be_rebound(self):
        cards = []
        for draft in (self.en, self.zh):
            first = next(line for line in draft.splitlines() if "record:synthetic" in line)
            second = first.replace("12-01", "12-02").replace("#L1", "#L2")
            ordered = [first, second] if not cards else [second, first]
            cards.append(draft.replace(first, "\n".join(ordered)))
        self.preview(*cards, ok=True)
        self.preview(cards[0], cards[1].replace("#L2", "#L3").replace("#L1", "#L2").replace("#L3", "#L1"))

    def test_secret_and_parent_not_echoed(self):
        for topic in ["../hidden", "C:/other", "a/../x", "/absolute", ""]:
            self.preview(self.en, self.zh, topic=topic)
        x = self.preview(self.en.replace("HTTP 200", "password=SampleToken180000"), self.zh)
        self.assertNotIn(b"SampleToken180000", x.stderr + x.stdout)

    def test_mounted_does_not_require_home_directory(self):
        root = self.lib / "cards"
        dest = root / "knowledge/demo"
        dest.mkdir(parents=True)
        for suffix, card in [(".md", self.en), (".zh-CN.md", self.zh)]:
            (dest / ("distinguish-probe-direction" + suffix)).write_text(card, encoding="utf8")
        env = dict(os.environ, TEAM_CARDS=str(root), TEAM_CARDS_READ_ROOT=str(root))
        for key in ("HOME", "USERPROFILE", "HOMEPATH", "HOMEDRIVE"):
            env.pop(key, None)
        p = subprocess.run(
            [
                sys.executable,
                "-IB",
                "-X",
                "utf8",
                self.tool,
                "mounted",
                "--open",
                "distinguish-probe-direction",
            ],
            env=env,
            capture_output=True,
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(b"BEGIN_TEAM_CARD", p.stdout)
