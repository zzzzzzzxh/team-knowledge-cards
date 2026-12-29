"""Offline mounted lookup and explicit card reads in isolated, synthetic libraries."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
QUERY = ("--component", "frostwheel", "--intent", "polish")


def pair(root, key, subject, marker, conditions=""):
    topic = root / "knowledge" / "workshop"
    topic.mkdir(parents=True, exist_ok=True)
    meta = f"---\nid: {key}\ndomain: workshop\n{conditions}---\n"
    en = f"""# {subject}
## When this applies
A new wheel.
## What the evidence shows
Look for `{marker}`.
## What to do next
Inspect the rim.
## Limits and review
Indoor bench only.
"""
    zh = f"""# 车间记录 {key.upper()}
## 适用条件
新轮。
## 依据与判断
查看 `{marker}`。
## 下一步
检查轮缘。
## 边界与复核
仅限室内台架。
"""
    for suffix, body in ((".md", en), (".zh-CN.md", zh)):
        (topic / (key + suffix)).write_text(meta + body, encoding="utf-8")


def directory_link(link, target):
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        if sys.platform != "win32":
            raise
        import _winapi
        _winapi.CreateJunction(str(target), str(link))


class MountedTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cards = self.root / "team cards"
        self.public = self.root / "public"
        self.tool = self.public / "tools" / "knowledge.py"
        self.tool.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tools/knowledge.py", self.tool)
        # A mounted call must not consult the normal library registry.
        config = self.root / ".team-knowledge" / "config.json"
        config.parent.mkdir()
        config.write_text("invalid config", encoding="utf-8")
        pair(self.public, "localonly", "Polish frostwheel", "PUBLIC-ONLY")
        pair(self.cards, "zelda", "Polish frostwheel", "LILAC-731")
        pair(self.cards, "amber", "Balance frostwheel", "MOSS-814")
        pair(self.cards, "basil", "Polish sunwheel", "TULIP-923")

    def cli(self, *args, mount=None, ok=True):
        if mount is None:
            mount = (self.cards, self.cards)
        env = dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root))
        for name, value in zip(("TEAM_CARDS", "TEAM_CARDS_READ_ROOT"), mount):
            env.pop(name, None)
            if value is not None:
                env[name] = str(value)
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", self.tool, "mounted", *args],
                                cwd=self.root, env=env, capture_output=True, encoding="utf-8")
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode == 0, ok, (args, result.stdout, result.stderr))
        self.assertNotIn("PUBLIC-ONLY", result.stdout + result.stderr)
        self.assertNotIn("localonly", result.stdout)
        if not ok:
            self.assertEqual(result.stdout, "")
            self.assertNotIn("LILAC-731", result.stderr)
            return
        kind = "CARD" if "--open" in args else "LOOKUP"
        lines = result.stdout.strip().splitlines()
        self.assertEqual(lines[:1], ["BEGIN_TEAM_" + kind])
        self.assertEqual(lines[-1:], ["END_TEAM_" + kind])
        if kind == "LOOKUP":
            return json.loads("\n".join(lines[1:-1]))
        return json.loads(lines[1]), "\n".join(lines[2:-1])

    def test_lookup_uses_component_and_intent_across_languages(self):
        self.assertEqual(self.cli(*QUERY, "--lang", "zh"), self.cli(*QUERY, "--lang", "zh-CN"))
        for extra in ((), ("--exact", "ABSENT-002")):
            with self.subTest(extra=extra):
                response = self.cli(*QUERY, *extra, "--lang", "zh-CN")
                self.assertEqual(response["status"], "candidates")
                results = response["results"]
                ids = [row["id"] for row in results]
                self.assertEqual(ids[0], "zelda")
                self.assertEqual(len(ids), len(set(ids)))
                self.assertIn("车间记录", results[0]["title"])
                self.assertIn("frostwheel", results[0]["component"])
                self.assertIn("polish", results[0]["intent"])
                self.assertFalse(results[0]["exact"])
                self.assertNotIn("检查轮缘", str(response))
                self.assertNotIn("Indoor bench", str(response))

    def test_exact_disambiguates_similar_cards(self):
        pair(self.cards, "acorn", "Polish frostwheel", "WINTER-387")
        results = self.cli(*QUERY, "--exact", "LILAC-731")["results"]
        self.assertEqual(results[0]["id"], "zelda")
        self.assertTrue(results[0]["exact"])
        self.assertNotIn("Inspect the rim", str(results))

    def test_shorter_literal_is_not_an_exact_match(self):
        pair(self.cards, "acorn", "Polish frostwheel", "LILAC-7310")
        results = self.cli(*QUERY, "--exact", "LILAC-731")["results"]
        self.assertEqual([row["id"] for row in results if row["exact"]], ["zelda"])
        self.assertEqual(results[0]["id"], "zelda")

    def test_exact_card_id_precedes_mentions_in_another_card(self):
        pair(self.cards, "acorn", "Polish frostwheel", "zelda")
        results = self.cli(*QUERY, "--exact", "zelda")["results"]
        self.assertEqual(results[0]["id"], "zelda")

    def test_specific_operation_in_body_beats_same_component_distractors(self):
        topic = self.cards / "knowledge/workshop"
        zh = topic / "zelda.zh-CN.md"
        zh.write_text(zh.read_text("utf8").replace("检查轮缘", "检查轮缘并润滑"), "utf8")
        results = self.cli("--component", "frostwheel", "--intent", "润滑")["results"]
        self.assertEqual(results[0]["id"], "zelda")
        self.assertIn("润滑", results[0]["intent"])

    def test_transferable_operation_beats_component_only(self):
        pair(self.cards, "acorn", "Polish sunwheel", "TULIP-232")
        results = self.cli("--component", "sunwheel", "--intent", "balance")["results"]
        self.assertEqual(results[0]["id"], "amber")
        self.assertEqual(results[0]["component"], [])
        self.assertEqual(results[0]["intent"], ["balance"])

    def test_short_component_names_remain_distinct(self):
        components = {"zed": "C++", "elf": "C#", "owl": "R", "ash": "C"}
        for key, component in components.items():
            pair(self.cards, key, "Compile " + component, "compiler")
        for key, component in components.items():
            with self.subTest(component=component):
                results = self.cli("--component", component, "--intent", "compile",
                                   "--exact", component)["results"]
                self.assertEqual(results[0]["id"], key)
                self.assertEqual(results[0]["component"], [component.casefold()])
                self.assertEqual([r["id"] for r in results if r["exact"]], [key])

    def test_short_card_id_does_not_tag_an_article_as_an_exact_hit(self):
        pair(self.cards, "a", "Balance sunwheel", "MINT")
        results = self.cli(*QUERY, "--exact", "a")["results"]
        self.assertEqual([row["id"] for row in results if row["exact"]], ["a"])

    def test_empty_section_isolates_pair_but_prose_differences_need_review(self):
        card = self.cards / "knowledge/workshop/zelda.zh-CN.md"
        original = card.read_text("utf-8")
        card.write_text(original.replace("检查轮缘。", ""), "utf-8")
        ids = {r["id"] for r in self.cli(*QUERY)["results"]}
        self.assertEqual(ids, {"amber", "basil"})
        self.cli("--open", "zelda", ok=False)
        card.write_text(original.replace("LILAC-731", "LILAC-732"), "utf-8")
        self.assertEqual(self.cli(*QUERY)["results"][0]["id"], "zelda")
        self.assertIn("LILAC-732", self.cli("--open", "zelda", "--lang", "zh")[1])

    def test_no_match_is_distinct_from_an_invalid_request(self):
        out = self.cli("--component", "lantern", "--intent", "repaint")
        self.assertEqual(out["status"], "no-match")
        self.assertEqual(out["results"], [])
        for args in (QUERY[:2], QUERY[2:], (*QUERY, "--open", "zelda")):
            with self.subTest(args=args):
                self.cli(*args, ok=False)

    def test_explicit_facts_rule_out_both_lookup_and_open(self):
        pair(self.cards, "zelda", "Polish frostwheel", "LILAC-731", 'requires: ["site=indoor"]\n')
        args = ("--fact", "site=outdoor")
        results = self.cli(*QUERY, "--exact", "LILAC-731", *args)["results"]
        self.assertNotIn("zelda", [row["id"] for row in results])
        self.cli("--open", "zelda", *args, ok=False)

    def test_updated_scope_overrides_an_exact_id_on_the_next_read(self):
        args = ("--fact", "edition=current")
        self.assertEqual(self.cli(*QUERY, "--exact", "zelda", *args)["results"][0]["id"], "zelda")
        pair(self.cards, "zelda", "Polish frostwheel", "LILAC-731", 'requires: ["edition=legacy"]\n')
        results = self.cli(*QUERY, "--exact", "zelda", *args)["results"]
        self.assertNotIn("zelda", [row["id"] for row in results])
        self.cli("--open", "zelda", *args, ok=False)

    def test_open_reads_only_the_selected_translation_by_id(self):
        header, out = self.cli("--open", "zelda", "--lang", "zh-CN")
        self.assertEqual(header["metadata"]["id"], "zelda")
        self.assertEqual(header["path"], "knowledge/workshop/zelda.zh-CN.md")
        for snippet in ("LILAC-731", "检查轮缘", "仅限室内台架"):
            self.assertIn(snippet, out)
        for snippet in ("MOSS-814", "TULIP-923", "Indoor bench"):
            self.assertNotIn(snippet, out)
        path = self.cards / "knowledge" / "workshop" / "zelda.md"
        for invalid in ("missing", "zelda.md", "../zelda", str(path), path.relative_to(self.cards).as_posix()):
            with self.subTest(invalid=invalid):
                self.cli("--open", invalid, ok=False)

    def test_invalid_translation_pair_prevents_partial_output(self):
        (self.cards / "knowledge" / "workshop" / "zelda.zh-CN.md").unlink()
        self.assertEqual({r["id"] for r in self.cli(*QUERY)["results"]}, {"amber", "basil"})
        self.assertIn("MOSS-814", self.cli("--open", "amber")[1])
        self.cli("--open", "zelda", ok=False)

    def test_both_variables_must_name_the_same_canonical_library(self):
        relative = self.cards.name
        indirect = self.public / ".." / self.cards.name
        empty = self.root / "empty"
        empty.mkdir()
        for mount in ((None, None), (self.cards, None), (None, self.cards),
                      (self.cards, self.public), (self.cards, self.root),
                      (relative, relative), (indirect, indirect), (empty, empty)):
            with self.subTest(mount=mount):
                self.cli(*QUERY, mount=mount, ok=False)
                self.cli("--open", "zelda", mount=mount, ok=False)

    def test_links_cannot_redirect_the_library_or_knowledge_directory(self):
        alias = self.root / "alias"
        directory_link(alias, self.cards)
        redirected = self.root / "redirected"
        redirected.mkdir()
        directory_link(redirected / "knowledge", self.cards / "knowledge")
        for path in (alias, redirected):
            with self.subTest(path=path):
                self.cli(*QUERY, mount=(path, path), ok=False)
                self.cli("--open", "zelda", mount=(path, path), ok=False)


if __name__ == "__main__":
    unittest.main()
