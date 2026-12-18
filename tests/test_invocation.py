from pathlib import Path
import subprocess
import sys
import unittest


class InvocationTest(unittest.TestCase):
    def test_only_the_leading_command_is_changed(self):
        script = Path(__file__).resolve().parents[1] / "adapters/codex/invoke.py"
        for command in ("knowledge-use", "knowledge-distill"):
            query = "检查 /another/path & 比较两次结果"
            text = subprocess.check_output(
                [sys.executable, "-B", str(script), "--print", "/" + command, query], encoding="utf8"
            )
            self.assertEqual(text.strip(), "$" + command + " " + query)
        p = subprocess.run([sys.executable, "-B", str(script), "--print", "/unrelated"], capture_output=True)
        self.assertNotEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
