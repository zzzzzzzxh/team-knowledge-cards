"""Regression tests using synthetic, local records only."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "evidence.py"
sys.path.insert(0, str(SCRIPT.parent))
from evidence import inspect_records  # noqa: E402

sys.path.pop(0)


def check(data, claim="fault", **kw):
    return inspect_records(data.splitlines(), "sample_id", "a", claim, **kw)


class EvidenceTests(unittest.TestCase):
    def test_separate_stages_and_unknown(self):
        data = ("sample_id=a\nresult=fault\n\nsample_id=a\nstage=fault\n"
                "[unnamed]\nissue=fault\n~~~\nsample_id=b\nstatus=fault\n")
        result = check(data, anchor=2)
        self.assertEqual(result["target_records"], [[1, 2], [4, 5]])
        self.assertEqual(result["matches"], {
            "same_record": [2], "same_id": [5], "other_id": [10], "unknown": [7],
        })
        self.assertTrue(result["target_observed"])
        self.assertFalse(check(data)["target_observed"])
        self.assertEqual(check(data)["matches"]["same_id"], [2, 5])
        with self.assertRaises(ValueError):
            check(data, anchor=9)

    def test_unbound_and_ambiguous(self):
        for prefix in ("sample_id=", "sample_id=null", "sample_id=unknown",
                       "sample_id=a\nsample_id=a", "sample_id=a\nother_id=b",
                       "sample_id=a\nOTHER_ID=b", "sample_id=a\nother_id=a",
                       "sample_id=a\nfoo=1\nfoo=2",
                       "sample_id=a other_id=b", "sample_id=a\n\n[section]"):
            with self.subTest(prefix=prefix):
                result = check(prefix + "\nstatus=fault")
                self.assertFalse(result["target_observed"])
                self.assertTrue(result["matches"]["unknown"])

    def test_field_scoping(self):
        data = "sample_id=null\nactive_sample_id=a\nstatus=fault"
        self.assertTrue(inspect_records(data.splitlines(), "active_sample_id", "a",
                                        "status=fault")["target_observed"])
        self.assertFalse(check(data)["target_observed"])
        with self.assertRaises(ValueError):
            check(data, "sample_id=null")
        with self.assertRaises(ValueError):
            inspect_records(data.splitlines(), "sample_id", "null", "fault")

    def test_markdown_fences_and_headings_bound_records(self):
        data = "~~~text\nsample_id=a\n~~~\nstatus=fault\n# Next\nstate=fault"
        result = check(data)
        self.assertFalse(result["target_observed"])
        self.assertEqual(result["matches"]["unknown"], [4, 6])

    def test_literal_ignores_keys_and_exact_values_do_not_match_prefixes(self):
        data = "sample_id=a\nfault=absent\ncount=10\nnote=example [no.*regex] here"
        self.assertTrue(check(data)["missing"])
        self.assertTrue(check(data, "count=1")["missing"])
        self.assertTrue(check(data, "count=10")["target_observed"])
        self.assertTrue(check(data, "[no.*regex]")["target_observed"])
        self.assertTrue(check(data, "[no.+regex]")["missing"])

    def test_flat_json(self):
        data = ('{"sample_id":null,"message":"fault"}\n'
                '{"sample_id":"a","sample_id":"b","message":"fault"}\n'
                '{"sample_id":"a","message":"fault","noise":35}\n'
                '{"sample_id":"b","message":"fault"}\n')
        result = check(data, jsonl=True)
        self.assertEqual(result["matches"]["same_record"], [3])
        self.assertEqual(result["matches"]["unknown"], [1, 2])
        self.assertEqual(result["matches"]["other_id"], [4])
        for broken in ('{"x":{}}', '{"x":[1]}', 'broken'):
            with self.assertRaises(ValueError):
                check(broken, jsonl=True)

    def test_cli_does_not_echo_values_or_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private.jsonl"
            args = [sys.executable, "-B", str(SCRIPT), str(path), "--id-field", "sample_id",
                    "--target", "hidden-label", "--claim", "hidden-error"]
            for bad in (False, True):
                value = '{"sample_id":"hidden-label","message":"hidden-error"}'
                path.write_text(value[:-1] if bad else value, encoding="utf8")
                p = subprocess.run(args, text=True, capture_output=True)
                self.assertNotIn("hidden", p.stdout + p.stderr)
                self.assertNotIn(str(path), p.stdout + p.stderr)
                self.assertEqual(p.returncode == 0, not bad)
                if not bad:
                    self.assertEqual(json.loads(p.stdout)["matches"]["same_record"], [1])


if __name__ == "__main__":
    unittest.main()
