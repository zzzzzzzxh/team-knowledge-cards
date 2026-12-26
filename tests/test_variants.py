"""A version-specific rule must not leak to an unknown tool or layout."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("kb", Path(__file__).resolve().parents[1] / "tools/knowledge.py")
kb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kb)


def card(variants):
    return kb.parse(
        "---\nid: archive-count\ndomain: storage\n"
        'requires: ["format=blocks"]\nexcludes: ["mode=sample"]\n'
        f"variants: {json.dumps(variants)}\n---\n# Record count\n"
    )


class AlternativeScopes(unittest.TestCase):
    branches = [["edition=classic"], ["edition=modern", "layout=explicit"]]

    def test_any_complete_branch_with_all_common_constraints(self):
        meta, _ = card(self.branches)
        observed = {"format": "blocks", "mode": "import"}
        for extra, result in [
            ({}, "verify"),
            ({"edition": "classic"}, "match"),
            ({"edition": "modern"}, "verify"),
            ({"edition": "modern", "layout": "explicit"}, "match"),
            ({"edition": "modern", "layout": "implicit"}, "exclude"),
            ({"edition": "future"}, "exclude"),
            ({"edition": "classic", "mode": "sample"}, "exclude"),
            ({"edition": "classic", "format": "lines"}, "exclude"),
        ]:
            with self.subTest(extra=extra):
                self.assertEqual(kb.applicability(meta, {**observed, **extra}), result)
        self.assertEqual(kb.applicability(meta, {"edition": "classic"}), "verify")

    def test_no_guessing_or_contradictory_branches(self):
        for invalid in (
            [], [[]], ["edition=one"], [False], [[1]], [["x="]], [["=value"]],
            [["format=other"]], [["mode=sample"]], [["x=0", "x=1"]],
        ):
            with self.subTest(variants=invalid), self.assertRaises(ValueError):
                card(invalid)

    def test_search_brief_mounted_and_direct_open_follow_the_same_scope(self):
        meta, body = card(self.branches)
        group = {"archive-count": {lang: (f"knowledge/demo/x{lang}.md", meta, "Record count", body)
                                   for lang in ("zh-CN", "en")}}
        obs = {"format": "blocks", "mode": "import", "edition": "modern"}
        unknown = kb.brief(group, "archive-count", "en", 1, obs)
        self.assertEqual(unknown[0]["scope"], "verify")
        self.assertEqual(unknown[0]["conditions"]["variants"], self.branches)
        unsupported = dict(obs, layout="implicit")
        self.assertEqual(kb.candidates(group, "archive", "count", "archive-count", "en", unsupported), [])
        self.assertFalse(kb.brief(group, "archive-count", "en", 1, unsupported))
        with self.assertRaises(ValueError):
            kb.open_card(group, "archive-count", "en", unsupported, "public")
        buf = io.StringIO()
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(buf):
            kb.search(group, "archive-count", "en", 3, unsupported)
        self.assertEqual(buf.getvalue(), "")
