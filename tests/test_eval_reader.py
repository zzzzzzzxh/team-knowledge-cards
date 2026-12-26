"""The answering client must not see its rubric or personal files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


class ReadOnlyClient(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.work = self.home / "work"
        self.work.mkdir()
        (self.work / "Dockerfile").write_bytes(b"FROM a\nCOPY b\n")
        (self.home / "rubric.md").write_bytes(b"hidden")
        self.trace = self.home / "events"
        self.root = Path(__file__).resolve().parents[1]

    def send(self, name, **kwargs):
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": name, "arguments": kwargs}}
        p = subprocess.run([sys.executable, "-IB", self.root / "evals/reader.py", self.home,
                            self.trace, str(time.monotonic())], input=json.dumps(request).encode() + b"\n",
                           cwd=self.work, capture_output=True, check=True)
        return json.loads(p.stdout)["result"]

    def test_visibility(self):
        self.assertIn("Dockerfile", str(self.send("list_dir", path=".")))
        self.assertIn("COPY b", str(self.send("read_text", path="Dockerfile", start=2)))
        self.assertIn("Dockerfile:2", str(self.send("grep", literal="COPY")))
        for tool, args in [("read_text", dict(path="../rubric.md")), ("list_dir", dict(path="~")),
                           ("grep", dict(literal="hidden", path="../")),
                           ("run_python", dict(command="python -c print(1)"))]:
            self.assertTrue(self.send(tool, **args)["isError"])
        events = [json.loads(s) for s in self.trace.read_text("utf8").splitlines()]
        self.assertEqual([e["ok"] for e in events], [True] * 3 + [False] * 4)
        self.assertTrue(all("hidden" not in e["output"] for e in events))
