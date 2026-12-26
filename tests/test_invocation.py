from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest


class InvocationTest(unittest.TestCase):
    def test_only_the_leading_command_is_changed(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = dict(os.environ, CODEX_HOME=tmp.name)
        script = Path(__file__).resolve().parents[1] / "adapters/codex/invoke.py"
        for command in ("knowledge-use", "knowledge-distill"):
            query = "检查 /another/path & 比较两次结果"
            for prefix in ("", "team-knowledge-cards:"):
                text = subprocess.check_output(
                    [sys.executable, "-B", str(script), "--print", "/" + prefix + command, query],
                    encoding="utf8", env=env
                )
                self.assertEqual(text.strip(), "$" + prefix + command + " " + query)
        p = subprocess.run([sys.executable, "-B", str(script), "--print", "/unrelated"], capture_output=True)
        self.assertNotEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
