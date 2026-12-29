"""One-call knowledge handoff. No external dependencies, no model."""
from pathlib import Path
import sys
import unittest
import tempfile
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "skills" / "knowledge-distill" / "templates"


class Brief(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve()
        self.library = self.path / "cards"
        self.topic = self.library / "knowledge" / "probe"
        self.topic.mkdir(parents=True)
        self.config = self.path / "config.json"
        self.config.write_text(json.dumps(dict(knowledge_bases=[
            dict(id="trial", root=str(self.library), visibility="public")])), encoding="utf8")
        for lang in (".md", ".zh-CN.md"):
            text = (TEMPLATES / ("CARD" + lang)).read_text("utf8").split("```markdown\n")[1].split("```")[0]
            (self.topic / ("distinguish-probe-direction" + lang)).write_text(text, encoding="utf8")

    def run_cli(self, action, *args, ok=True):
        p = subprocess.run([sys.executable, "-B", str(ROOT / "tools/knowledge.py"), "--config",
                            str(self.config), action, "--library", "trial", *args],
                           capture_output=True, encoding="utf8")
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return p

    def invoke(self, *args, ok=True):
        return self.run_cli("brief", *args, ok=ok).stdout

    def test_metadata_only_and_single_body_hits_stay_discoverable(self):
        for f in self.topic.glob("*.md"):
            doc = f.read_text("utf8").replace('projects: ["demo"]', 'projects: ["uni-agent"]')
            doc = doc.replace("hardware: []", 'hardware: ["ascend-910"]') + "\nNode\n"
            f.write_text(doc, "utf8")
        for query, field in (("uni-agent 网关超时", "context"), ("ascend-910", "context"), ("Node", "body")):
            with self.subTest(query=query):
                self.assertEqual(self.invoke(query), "")
                out = self.run_cli("search", query).stdout
                self.assertIn("id=distinguish-probe-direction\nlibrary=trial\n", out)
                self.assertIn(field, json.loads(out.strip().splitlines()[-1])["matched_on"])
        self.assertIn("HTTP 200", self.invoke("uni-agent health"))

    def test_search_discloses_truncation_and_prefers_a_specific_hit(self):
        for f in list(self.topic.glob("*.md")):
            text = f.read_text("utf8").replace("distinguish-probe-direction", "probe-other")
            f.with_name("probe-other" + "".join(f.suffixes)).write_text(text, "utf8")
        result = self.run_cli("search", "probe-other", "--limit", "1")
        self.assertIn("id=probe-other\n", result.stdout)
        self.assertNotIn("id=distinguish-probe-direction", result.stdout)
        self.assertIn("1 of 2", result.stderr)
        self.assertIn("--limit", result.stderr)

    def test_unsegmented_query(self):
        out = self.invoke("能不能确认沙箱访问模型的路径已经通了", "--lang", "zh-CN")
        self.assertEqual(self.invoke("能不能确认沙箱访问模型的路径已经通了", "--lang", "zh"), out)
        self.assertIn("HTTP 200", out)
        self.assertIn("不适用", out)
        self.assertEqual(out.count("knowledge/probe/"), 1)
        self.assertIn("client-to-sandbox", out)

    def test_no_match_and_conflict(self):
        for args in (["fibonacci graph traversal"], ["非常感谢你们"],
                     ["evidence shows"], ["边界与复核"], ["if confirmed otherwise"], ["after"],
                     ["health check", "--fact", "goal=client-health-only"]):
            self.assertNotIn("HTTP 200", self.invoke(*args))

    def test_english_and_invalid(self):
        self.assertIn("HTTP 200", self.invoke("service health check"))
        self.assertEqual("", self.invoke("?", ok=False))
        self.invoke("probe", "--limit", "20", ok=False)
        next(self.topic.glob("*.zh-CN.md")).unlink()
        self.invoke("health", ok=False)

    def test_unavailable_library(self):
        self.invoke("health", "--library", "unknown", ok=False)


if __name__ == "__main__":
    unittest.main()
