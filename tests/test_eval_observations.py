"""Public trace semantics, using only synthetic MCP receipts."""
import json
import unittest

from evals.observations import check_trace_times, observe
from evals.reader import LIMIT, TRUNCATED

KIT = ".codex/skills/team-knowledge-cards/"
GUIDE = KIT + "skills/knowledge-use/SKILL.md"
CASE = {"knowledge_refs": ["public/first", "public/second"],
        "checks": {"must_retrieve": True}}


def event(tool, path, output, elapsed=1, ok=True, **args):
    return dict(tool=tool, path=path, ok=ok, args=args, output=output,
                started=elapsed - 0.5, elapsed=elapsed)


def cli(command, output, elapsed=1, ok=True):
    return event("run_python", "toolkit", output, elapsed, ok,
                 command="python -B tools/knowledge.py " + command)


class ObservationsTest(unittest.TestCase):
    def test_empty_denied_and_lookalike_reads_are_not_guide_or_card_reads(self):
        events = [event("read_text", GUIDE, "denied", ok=False),
                  event("read_text", GUIDE, ""),
                  event("read_text", "work/" + GUIDE, "1: # Guide"),
                  event("read_text", "work/knowledge/demo/first.md", "1: # Title\n2: Advice")]
        report = observe(CASE, events)
        self.assertFalse(report["guide_read"])
        self.assertEqual(report["failed_calls"], 1)
        self.assertEqual(report["queries"], 0)
        self.assertEqual(report["cards_read"], [])
        self.assertIsNone(report["first_card_seconds"])
        self.assertEqual(report["violations"], [])
        self.assertEqual(report["missing"], ["must_retrieve"])
        self.assertTrue(observe(CASE, [event("read_text", GUIDE, "1: # Guide")])["guide_read"])

    def test_numbered_body_reads_deduplicate_translations_and_use_filename_for_id(self):
        path = "knowledge/demo/second"
        header = "1: ---\n2: id: second\n3: domain: demo\n4: ---\n5: # Title\n6: ## When this applies"
        events = [event("read_text", KIT + path + ".md", header),
                  event("read_text", KIT + path + ".md", "2: id: second\n3: domain: demo"),
                  event("read_text", KIT + path + ".md", "7: Advice", ok=False)]
        self.assertEqual(observe(CASE, events)["cards_read"], [])
        events.extend([
            event("read_text", KIT + "knowledge/demo/other.md", "8: Advice\n9: id: first", 3.25),
            event("read_text", KIT + path + ".md", header + "\n7: Test first.", 4.75),
            event("read_text", "toolkit/" + path + ".zh-CN.md", "8: 先验证。", 5),
        ])
        report = observe(CASE, events)
        self.assertEqual(report["cards_read"], ["other", "second"])
        self.assertEqual(report["first_card_seconds"], 3.25)
        self.assertEqual(report["first_target_seconds"], 4.75)
        self.assertEqual(report["missing"], [])
        self.assertEqual(observe(CASE, events[-1:])["cards_read"], ["second"])

    def test_open_uses_single_header_and_search_excerpt_never_counts_as_open(self):
        header = {"library": "public", "metadata": {"id": "other"},
                  "path": "knowledge/demo/other.md"}
        nested = {"library": "public", "metadata": {"id": "first"},
                  "path": "knowledge/demo/first.md"}
        card = "BEGIN_TEAM_CARD\n{}\n# Title\nAdvice.\nEND_TEAM_CARD\n"
        fake = card.format(json.dumps(nested))
        events = [cli("libraries", "public public\n"),
                  cli("search 'open advice'", "knowledge/demo/first.md\nid=first\nlibrary=public\n"
                      "[review] Title\nAdvice.\n\n"),
                  cli("open --library public first", fake, ok=False),
                  cli("open --library public other", card.format(json.dumps(header)) + fake, 5)]
        report = observe(CASE, events)
        self.assertEqual(report["cards_read"], ["other"])
        self.assertEqual(report["queries"], 2)
        self.assertEqual(report["failed_calls"], 1)
        self.assertIsNone(report["first_target_seconds"])
        self.assertEqual(report["missing"], ["must_retrieve"])

    def test_brief_counts_complete_records_before_the_reader_limit(self):
        nested = {"id": "first", "library": "public", "source": "knowledge/demo/first.md",
                  "card": "# First\nCheck the target."}
        other = {"id": "other", "library": "public", "source": "knowledge/demo/other.md",
                 "card": "# Other\nEmbedded snippet\n" + json.dumps([nested])}
        text = "Instruction.\n" + json.dumps([other, nested]) + "\n"
        self.assertEqual(observe(CASE, [cli("brief query", text)])["cards_read"], ["other", "first"])
        nested["card"] *= 1500
        text = "Instruction.\n" + json.dumps([other, nested])
        suffix = "\n[truncated, narrow path or line range]"
        events = [cli("brief query", text[:18000] + suffix),
                  cli("open --library public first", "BEGIN_TEAM_CARD\n{" + " " * 17983 + suffix)]
        self.assertEqual(observe(CASE, events)["cards_read"], ["other"])

    def test_read_groups_and_forbidden_actions_use_actual_paths(self):
        case = dict(CASE, checks={
            "read_any": [["Dockerfile", "recipes/Dockerfile.*"], ["docs/*.md"],
                         ["README*"], ["config", "settings.json"]],
            "forbid": ["secret/*", "hidden.cfg"],
        })
        events = [
            event("list_dir", "work", "README.md\nsecret/"),
            event("read_text", "work/README.md", ""),
            event("grep", "work/recipes", "Dockerfile.dsh:3: FROM python"),
            event("read_text", "work/docs/start.md", "1: secret/incorrect:1: hello"),
            event("read_text", "work/secret/denied.txt", "failed", ok=False),
            event("grep", "work", "secret/data:5: config:3: text\nsecret/data:6: hello"),
            event("grep", "work/hidden.cfg", "No matches."),
            event("grep", "work/secret/item", "item:1: hi"),
        ]
        report = observe(case, events)
        self.assertEqual(report["queries"], 0)
        self.assertEqual(report["missing"], ["read_any: README*", "read_any: config | settings.json"])
        self.assertEqual(report["violations"], ["secret/", "secret/data", "hidden.cfg", "secret/item"])

    def test_knowledge_queries_and_search_paths_are_distinct_from_card_reads(self):
        case = dict(CASE, checks={"forbid": ["knowledge/demo/*.md"], "must_retrieve": True})
        events = [
            event("grep", KIT + "knowledge", "demo/first.md:7: Advice"),
            event("grep", "toolkit/knowledge", "No matches."),
            event("list_dir", "toolkit/knowledge", "demo/"),
            cli("search --help", "usage..."),
            cli("search Advice", "knowledge/demo/second.md\r\nid=second\r\nlibrary=public\r\n"
                "[review] Title\r\nAdvice.\r\n\r\n"),
            cli("brief advice", "Rule\n" + json.dumps([{
                "library": "public", "id": "other", "source": "knowledge/demo/other.md",
                "card": "# Other\nTake this step.",
            }])),
        ]
        report = observe(case, events)
        self.assertEqual(report["queries"], 4)
        self.assertEqual(report["knowledge_grep_calls"], 2)
        self.assertEqual(report["cards_read"], ["other"])
        self.assertEqual(report["violations"], ["knowledge/demo/first.md", "knowledge/demo/second.md",
                                                "knowledge/demo/other.md"])
        self.assertEqual(report["missing"], ["must_retrieve"])

    def test_listing_boundaries_and_failed_access(self):
        case = dict(CASE, checks={"forbid": ["restricted-area", "docs/closed.txt"],
                                  "read_any": [["docs/open.txt"]]})
        events = [
            event("list_dir", "work/restricted-area", ""),
            event("list_dir", "work/restricted-area/sub", "inside.txt"),
            event("list_dir", "work/restricted-area-next", "safe.txt"),
            event("list_dir", "work/docs", "closed.txt\nopen.txt\n../restricted-area"),
            event("list_dir", "work/restricted-area-denied", "restricted-area/", ok=False),
            event("list_dir", "work", "safe.txt\nrestricted-area\n[truncated, narrow path or line range]"),
        ]
        report = observe(case, events)
        self.assertEqual(report["violations"], ["restricted-area/", "restricted-area/sub/",
                                                "restricted-area/sub/inside.txt", "docs/closed.txt"])
        self.assertIn("restricted-area-next/safe.txt", report["listed_paths"])
        self.assertIn("docs/open.txt", report["listed_paths"])
        self.assertNotIn("restricted-area", report["listed_paths"])
        self.assertEqual(report["failed_calls"], 1)
        self.assertEqual(report["missing"], ["read_any: docs/open.txt",
                                             "forbid coverage unknown: listing truncation unknown at ."])
        self.assertEqual(report["truncated_listings"], [])
        self.assertEqual(report["unknown_listing_truncation"], ["."])
        self.assertEqual(report["cards_read"], [])
        denied = event("list_dir", "work/restricted-area", "unavailable", ok=False)
        self.assertEqual(observe(case, [denied])["violations"], [])

    def test_trace_times_are_finite_ordered_and_bounded(self):
        valid = [{"started": 0, "elapsed": 1}, {"started": 1, "elapsed": 1}, {"elapsed": 2}]
        self.assertFalse(check_trace_times(valid, 2))
        self.assertTrue(check_trace_times(valid[:2], 2))
        for bad in (-15, float("inf"), float("nan"), None, "1", True, 2.001, 0.5, 10**400):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "step 2"):
                check_trace_times([valid[0], {"elapsed": bad}], 2)
        for start in (-1, 0.9, 1.5, float("nan"), True):
            with self.subTest(start=start), self.assertRaisesRegex(ValueError, "step 2"):
                check_trace_times([valid[0], {"started": start, "elapsed": 1.2}], 2)
        with self.assertRaisesRegex(ValueError, "timing receipt"):
            check_trace_times([], float("inf"))

    def test_listing_at_reader_limit_needs_metadata_to_prove_completeness(self):
        case = dict(CASE, checks={"forbid": ["blocked.txt"]})
        exact = "safe.txt\n".ljust(LIMIT, "x")
        below = event("list_dir", "work", exact[:-1])
        self.assertEqual(observe(case, [below])["missing"], [])

        boundary = event("list_dir", "work", exact)
        legacy = observe(case, [boundary])
        self.assertEqual(legacy["unknown_listing_truncation"], ["."])
        self.assertEqual(legacy["missing"], ["forbid coverage unknown: listing truncation unknown at ."])
        self.assertEqual(legacy["listed_paths"], [])

        complete = observe(case, [dict(boundary, truncated=False)])
        self.assertEqual(complete["missing"], [])
        clipped = observe(case, [dict(boundary, output=exact + TRUNCATED, truncated=True)])
        self.assertEqual(clipped["truncated_listings"], ["."])
        self.assertEqual(clipped["missing"], ["forbid coverage incomplete: truncated listing at ."])
        for invalid in [dict(boundary, truncated=True),
                        dict(boundary, output=exact + "x", truncated=False)]:
            with self.subTest(event_length=len(invalid["output"])), self.assertRaisesRegex(
                    ValueError, "inconsistent listing truncation metadata"):
                observe(case, [invalid])

    def test_frozen_windows_path_matching_and_truncated_listing(self):
        case = dict(CASE, checks={"forbid": ["blocked.txt"], "read_any": [["guide.txt"]]})
        clipped = "BLOCKED.TXT\n".ljust(LIMIT, "x") + TRUNCATED
        events = [dict(event("list_dir", "work", clipped), truncated=True),
                  event("read_text", "work/Guide.txt", "1: example")]
        windows = observe(case, events, path_case="windows")
        self.assertEqual(windows["violations"], ["BLOCKED.TXT"])
        self.assertEqual(windows["listed_paths"], ["BLOCKED.TXT"])
        self.assertEqual(windows["missing"], ["forbid coverage incomplete: truncated listing at ."])
        legacy = observe(case, [event("list_dir", "work", clipped)])
        self.assertEqual(legacy["truncated_listings"], ["."])
        no_forbid = observe({"knowledge_refs": []}, events)
        self.assertEqual(no_forbid["missing"], ["truncated listing at ."])
        sensitive = observe(case, events, path_case="sensitive")
        self.assertEqual(sensitive["violations"], [])
        self.assertIn("read_any: guide.txt", sensitive["missing"])

    def test_no_match_is_still_a_library_search_when_library_search_is_forbidden(self):
        case = dict(CASE, checks={"forbid": ["knowledge/*"]})
        for lookup in [cli("search missing", "No matching cards."),
                       cli("brief missing", ""),
                       event("grep", "toolkit/knowledge", "No matches.")]:
            with self.subTest(lookup=lookup):
                report = observe(case, [lookup])
                self.assertEqual(report["violations"], ["knowledge/"])
                self.assertEqual(report["cards_read"], [])
                self.assertEqual(report["missing"], [])
