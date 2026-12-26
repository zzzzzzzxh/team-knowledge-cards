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

    def test_reused_session_across_runs_and_attempts(self):
        data = ('{"session_id":"s","run_id":"old","attempt_id":2,"status":"ok"}\n'
                '{"session_id":"s","run_id":"new","attempt_id":1,"status":"ok"}\n'
                '{"session_id":"t","run_id":"new","attempt_id":2,"status":"ok"}\n'
                '{"session_id":"s","run_id":"new","attempt_id":2,"stage":"start"}\n')
        args = (data.splitlines(), "session_id", "s", "status=ok")
        self.assertEqual(inspect_records(*args, jsonl=True)["matches"]["unknown"], [1, 2, 3])
        result = inspect_records(*args, jsonl=True, where=["run_id=new", "attempt_id=2"])
        self.assertEqual(result["matches"], {
            "same_record": [], "same_id": [], "other_id": [3], "other_scope": [1, 2], "unknown": [],
        })
        self.assertEqual(result["target_records"], [[4, 4]])
        self.assertFalse(result["target_observed"])
        self.assertFalse(result["missing"])

    def test_qualifiers_must_be_unique_and_complete_in_one_record(self):
        data = ('{"sample_id":"a","run_id":"r","run_id":"r","status":"fault"}\n'
                '{"sample_id":"a","run_id":"r","extraId":"x","status":"fault"}\n'
                '{"sample_id":"b","status":"fault"}\n'
                'sample_id=a\nstatus=fault\n\nrun_id=r\nstatus=fault\n')
        result = check(data, where=["run_id=r"])
        self.assertEqual(result["matches"]["unknown"], [1, 2, 3, 5, 8])
        self.assertFalse(result["target_records"])
        for suffix in ("", "null", "unknown", "true", "r other_id=b",
                       "r\nRUN_ID=r", "r\nextra_id=null"):
            with self.subTest(suffix=suffix):
                result = check(f"sample_id=a\nrun_id={suffix}\nstatus=fault", where=["run_id=r"])
                self.assertTrue(result["matches"]["unknown"])

    def test_repeated_qualified_target_requires_anchor(self):
        data = ("sample_id=a\nbatch=r\nstatus=fault\n\n"
                "sample_id=a\nbatch=r\nstatus=ok\n\n"
                "sample_id=a\nbatch=rr\nstatus=fault")
        where = ["batch=r"]
        self.assertEqual(check(data, where=where)["matches"]["same_id"], [3])
        self.assertFalse(check(data, where=where)["target_observed"])
        self.assertTrue(check(data, where=where, anchor=2)["target_observed"])
        self.assertFalse(check(data, where=where, anchor=6)["target_observed"])
        with self.assertRaises(ValueError):
            check(data, where=where, anchor=10)

    def test_qualifiers_cannot_prove_themselves(self):
        data = "sample_id=a\nbatch=fault\nstatus=ok"
        self.assertTrue(check(data, where=["batch=fault"])["missing"])
        with self.assertRaises(ValueError):
            check(data, "batch=fault", where=["batch=fault"])
        for where in (["sample_id=a"], ["batch=r", "BATCH=r"], ["batch"], ["batch="],
                      ["batch=unknown"], ["batch=r other_id=b"]):
            with self.subTest(where=where), self.assertRaises(ValueError):
                check(data, where=where)

    def test_cli_where_does_not_disclose_qualifiers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private.jsonl"
            path.write_text('{"sample_id":"a","hidden_id":"hidden-run","trial":3,"status":"ok"}',
                            encoding="utf8")
            args = [sys.executable, "-B", str(SCRIPT), str(path), "--id-field", "sample_id",
                    "--target", "a", "--claim", "status=ok", "--where", "hidden_id=hidden-run",
                    "--where", "trial=3"]
            for extra in ([], ["--where", "hidden_id=hidden-run"], ["--where", "hidden-invalid"],
                          ["--anchor-line", "hidden-invalid"]):
                p = subprocess.run(args + extra, text=True, capture_output=True)
                self.assertNotIn("hidden", p.stdout + p.stderr)
                self.assertNotIn(str(path), p.stdout + p.stderr)
                self.assertEqual(p.returncode == 0, not extra)
                if not extra:
                    self.assertTrue(json.loads(p.stdout)["target_observed"])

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
