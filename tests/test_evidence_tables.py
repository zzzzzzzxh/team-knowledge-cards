"""Check the frozen public summaries, which contain aggregate evidence only."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = (".md", ".zh-CN.md")
HEADERS = {
    "validation": (
        ("Arm", "Attempts", "Passed", "Did not pass"),
        ("条件", "尝试", "通过", "未通过"),
    ),
    "guidance": (("Diagnostic outcomes", "Count"), ("诊断结果", "数量")),
}
VALIDATION = (
    ("no_library", "No library", "无知识库", (6, 4, 2)),
    ("previous", "Previous Skill", "旧版 Skill", (6, 3, 3)),
    ("current", "Current Skill", "当前版 Skill", (6, 2, 4)),
    ("bm25", "BM25 references supplied", "注入 BM25 参考", (6, 4, 2)),
    ("total", "Total", "合计", (24, 13, 11)),
)
GUIDANCE = (
    ("attempts", "Recorded attempts", "已记录尝试", (30,)),
    ("scored", "Scored", "有评分", (12,)),
    ("passed", "Passed", "通过", (7,)),
    ("failed", "Did not pass", "未通过", (5,)),
    ("unscored", "Behavior only, unscored", "只观察行为，未评分", (18,)),
)
SCHEMAS = {"validation": VALIDATION, "guidance": GUIDANCE}
LIMITS = {
    "validation": (
        ("Independent natural holdouts: 0", "0 card-body reads in 12 attempts",
         "no recorded guide reads", "HTTP 401", "No successful end-to-end run",
         "zero real model requests", "End-to-end inference remains unverified",
         "before any request and is outside the 24",
         "do not establish a card effect, productivity gains or SOTA",
         "cannot be inferred from the historical matrix",
         "cannot use the public tree to replay the historical runs, rescore individual attempts, "
         "recalculate run-level results or recalculate paired timing",
         "the published passed and did-not-pass counts account for all published attempts"),
        ("独立自然留出为 0", "共 12 次", "卡片正文读取 0 次", "未记录到指引读取",
         "HTTP 401", "未观察到成功的端到端运行", "真实模型请求为 0",
         "端到端推理尚未验证", "发生在模型请求前，未计入 24 次",
         "无法证明卡片效果、提效或 SOTA", "无法从该历史矩阵推导",
         "无法重放历史运行、复核逐例评分、逐轮复算或重算配对耗时",
         "各组公布的通过数与未通过数之和等于该组公布的尝试数"),
    ),
    "guidance": (
        ("outside the 24 main attempts", "No independent natural holdouts were added",
         "outside both historical denominators", "does not establish default selection or a causal effect",
         "cannot support a run-by-run recalculation", "Irrelevant retrieval still occurred"),
        ("另计于主实验的 24 次", "未增加独立自然留出", "均不计入两个历史分母",
         "无法证明默认触发或指导的因果效果", "无法用于逐轮复算", "仍出现了无关检索"),
    ),
}


def read_summary(name, locale):
    return (ROOT / "docs" / (name + SUFFIXES[locale])).read_text(encoding="utf-8")


def visible_markdown(text):
    hidden = (
        r"(?ms)<!--.*?(?:-->|\Z)|^ {0,3}((?P<ticks>`{3,})|~{3,})[^\n]*\n.*?"
        r"(?:^ {0,3}\1(?(ticks)`*|~*)[ \t]*$|\Z)"
    )
    return re.sub(hidden, "", text)


def summary_rows(name, locale, text):
    schema = SCHEMAS[name]
    labels = {item[locale + 1]: item[0] for item in schema}
    header = HEADERS[name][locale]
    rows = []
    lines = [line.strip() for line in visible_markdown(text).splitlines()]
    start = next((index for index, line in enumerate(lines) if line.startswith("|")), len(lines))
    for line in lines[start:]:
        if "|" not in line:
            break
        cells = line.removeprefix("|").removesuffix("|").split("|")
        rows.append(tuple(cell.strip() for cell in cells))
    if (len(rows) < 2 or rows[0] != header or len(rows[1]) != len(header)
            or any(not re.fullmatch(r":?-{3,}:?", cell) for cell in rows[1])):
        raise ValueError("Unexpected summary table header")
    counts = {}
    for label, *values in rows[2:]:
        if label not in labels:
            raise ValueError(f"Unexpected summary label: {label}")
        key = labels[label]
        if key in counts:
            raise ValueError(f"Repeated summary row: {key}")
        if len(values) != len(header) - 1 or any(not re.fullmatch(r"[0-9]+", v) for v in values):
            raise ValueError(f"Invalid summary counts: {key}")
        counts[key] = tuple(map(int, values))
    if counts.keys() != set(labels.values()):
        raise ValueError("Missing summary rows")
    return counts


def check_arithmetic(name, counts):
    if name == "validation":
        if any(attempts != passed + failed for attempts, passed, failed in counts.values()):
            raise ValueError("Validation attempt counts do not balance")
        arms = [row for key, row in counts.items() if key != "total"]
        if tuple(map(sum, zip(*arms))) != counts["total"]:
            raise ValueError("Validation total disagrees with the arms")
    else:
        attempts, = counts["attempts"]
        scored, = counts["scored"]
        passed, = counts["passed"]
        failed, = counts["failed"]
        unscored, = counts["unscored"]
        if scored != passed + failed or attempts != scored + unscored:
            raise ValueError("Guidance attempt counts do not balance")


def check_mirror(name, en, zh):
    english = summary_rows(name, 0, en)
    chinese = summary_rows(name, 1, zh)
    if english != chinese:
        raise ValueError("Bilingual summary mismatch")
    check_arithmetic(name, english)
    if english != {key: frozen for key, _, _, frozen in SCHEMAS[name]}:
        raise ValueError("Frozen public counts changed")


class PublishedEvidence(unittest.TestCase):
    def test_frozen_aggregate_tables_match_and_balance(self):
        for name in SCHEMAS:
            with self.subTest(name=name):
                check_mirror(name, read_summary(name, 0), read_summary(name, 1))

    def test_visible_links(self):
        for locale, suffix in enumerate(SUFFIXES):
            other = SUFFIXES[1 - locale]
            pages = {
                f"README{suffix}": [f"docs/onboarding{suffix}"],
                f"docs/onboarding{suffix}": [f"validation{suffix}"],
                f"docs/validation{suffix}": [
                    f"validation{other}", f"guidance{suffix}",
                    f"../evals/paired{suffix}", f"methods{suffix}",
                ],
                f"docs/guidance{suffix}": [
                    f"guidance{other}", f"validation{suffix}", f"../adapters/README{suffix}",
                ],
            }
            for page, targets in pages.items():
                file = ROOT / page
                opening = visible_markdown(file.read_text(encoding="utf-8")).split("\n## ", 1)[0]
                for target in targets:
                    with self.subTest(page=page, target=target):
                        self.assertRegex(opening, r"\[[^\]\n]+\]\(" + re.escape(target) + r"\)")
                        self.assertTrue((file.parent / target).is_file())

    def test_links_in_comments_and_fences_are_hidden(self):
        link = "[Guidance](docs/guidance.md)"
        for hidden in (f"<!--{link}-->", f"````example\n{link}\n`````",
                       f"~~~\n{link}\n~~~"):
            with self.subTest(hidden=hidden):
                self.assertEqual(visible_markdown(f"{hidden}\n{link}").strip(), link)

    def test_public_limits(self):
        for locale in range(len(SUFFIXES)):
            for name, limits in LIMITS.items():
                doc = visible_markdown(read_summary(name, locale))
                for limit in limits[locale]:
                    with self.subTest(locale=locale, name=name, limit=limit):
                        self.assertIn(limit, doc)

    def test_balanced_change_to_both_languages_still_changes_history(self):
        for name, en_row, zh_row in (
            ("validation", "No library", "无知识库"),
            ("guidance", "Passed", "通过"),
        ):
            with self.subTest(name=name):
                en, zh = read_summary(name, 0), read_summary(name, 1)
                if name == "validation":
                    en = en.replace(f"| {en_row} | 6 | 4 | 2 |", f"| {en_row} | 6 | 5 | 1 |")
                    zh = zh.replace(f"| {zh_row} | 6 | 4 | 2 |", f"| {zh_row} | 6 | 5 | 1 |")
                    en = en.replace("| Total | 24 | 13 | 11 |", "| Total | 24 | 14 | 10 |")
                    zh = zh.replace("| 合计 | 24 | 13 | 11 |", "| 合计 | 24 | 14 | 10 |")
                else:
                    en = en.replace(f"| {en_row} | 7 |", f"| {en_row} | 8 |")
                    zh = zh.replace(f"| {zh_row} | 7 |", f"| {zh_row} | 8 |")
                    en = en.replace("| Did not pass | 5 |", "| Did not pass | 4 |")
                    zh = zh.replace("| 未通过 | 5 |", "| 未通过 | 4 |")
                with self.assertRaisesRegex(ValueError, "Frozen public counts changed"):
                    check_mirror(name, en, zh)

    def test_missing_and_repeated_rows_are_rejected(self):
        for name, row in (("validation", "| Previous Skill | 6 | 3 | 3 |"),
                          ("guidance", "| Behavior only, unscored | 18 |")):
            text = read_summary(name, 0)
            for replacement, reason in (
                ("", "Missing summary rows"),
                (row + "\n" + row, "Repeated summary row"),
                (row + "\n" + row[2:-2], "Repeated summary row"),
            ):
                with self.subTest(name=name, reason=reason):
                    with self.assertRaisesRegex(ValueError, reason):
                        summary_rows(name, 0, text.replace(row, replacement))

    def test_swapped_translation_labels_are_rejected(self):
        for name, first, second in (
            ("validation", "旧版 Skill", "当前版 Skill"),
            ("guidance", "通过", "未通过"),
        ):
            swap = {first: second, second: first}
            labels = "|".join(map(re.escape, swap))
            zh = re.sub(r"(?m)^\| (" + labels + r") \|",
                        lambda match: f"| {swap[match[1]]} |",
                        read_summary(name, 1))
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, "Bilingual summary mismatch"):
                    check_mirror(name, read_summary(name, 0), zh)

    def test_inconsistent_arithmetic_is_rejected(self):
        for name, locale, before, after, reason in (
            ("validation", 0, "| No library | 6 | 4 | 2 |", "| No library | 6 | 5 | 2 |",
             "Validation attempt counts do not balance"),
            ("validation", 0, "| Total | 24 | 13 | 11 |", "| Total | 24 | 14 | 10 |",
             "Validation total disagrees with the arms"),
            ("guidance", 0, "| Passed | 7 |", "| Passed | 8 |",
             "Guidance attempt counts do not balance"),
            ("guidance", 0, "| Behavior only, unscored | 18 |", "| Behavior only, unscored | 17 |",
             "Guidance attempt counts do not balance"),
        ):
            with self.subTest(name=name):
                rows = summary_rows(name, locale, read_summary(name, locale).replace(before, after))
                with self.assertRaisesRegex(ValueError, reason):
                    check_arithmetic(name, rows)
