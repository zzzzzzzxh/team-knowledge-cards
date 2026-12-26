# Evidence and design choices

[中文](methods.zh-CN.md) · [Evaluation guide](../evals/README.md) · [Contributing](../CONTRIBUTING.md)

Reviewed on 2026-12-26. These are references for design and measurement. No public benchmark score was reproduced. The following tools and papers do not establish a ranking for this project.

| Reference | What we adopted | Boundary |
|---|---|---|
| [Agent Skills specification](https://agentskills.io/specification), [source snapshot 83021e2](https://github.com/agentskills/agentskills/tree/83021e2be457a9b6679148719c1f6074f0ad975e) | Two lowercase names matching their directories. Short action descriptions with references and scripts loaded on demand. | Only `SKILL.md` is the standard entry. The Chinese mirror and card schema are repository conventions. |
| [Codex skill discovery](https://developers.openai.com/codex/skills/) and [Claude Code skills](https://code.claude.com/docs/en/skills), living docs | Test catalog visibility, implicit selection, actual card reads and explicit invocation separately. Keep one directory per capability. | A successfully registered command cannot guarantee model selection. Plugin and linked names differ. |
| [DeepSeek Harness, e018ed8](https://github.com/deepseek-ai/deepseek-harness/tree/e018ed8b99eca2bef24dcd5299146e4e9ab002c4) | Check the profile, plugin, account source and launcher separately. | A task image with a harness cannot demonstrate the developer client. |
| [BBuf skill collection, dcc3f82](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS/tree/dcc3f82c6c6aa714acaf0cee086f81b757dfa49a) | Shared discoverable directories, targeted references and domain examples. | Keep this repository's two entry points independent of the project taxonomy. |
| [Agent Skills evaluation guide](https://agentskills.io/skill-creation/evaluating-skills) and [Anthropic skill-creator, 719bc4d](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/SKILL.md) | Preserve attempts, run control arms, record timing and judge outputs separately. | Private tasks and ballots stay outside the repository. Public examples are practice only. |
| [BEIR v4, 2021](https://arxiv.org/abs/2104.08663v4) | Compare with query-only BM25. Tag injected context separately. | No claim of parity with BEIR corpus size, relevance labels or retrieval scores. |
| [ALCE v2, 2023](https://arxiv.org/abs/2305.14627v2) | Check support per decision, and verify that each citation points to the correct source. | Our structural check only binds ID, date and locator. The reviewer must verify entailment. |
| [LiveCodeBench v2, 2024](https://arxiv.org/abs/2403.07974v2) and [LongMemEval v2, 2025](https://arxiv.org/abs/2410.10813v2) | Freeze time windows and test abstention, changed knowledge and retrieval independently. | Retrospective tasks and model pretraining cannot establish fully unseen evidence. A date filter cannot undo later edits. |
| [Anthropic evaluation guidance, 2026-01-09](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) | Separate end state, transcript, attempts and cost. Recheck disputes against frozen sources. | Static advice quality does not establish deployment success. |

## Compatibility

The two installed names, `tools/knowledge.py` and `evals/run.py` remain stable. The [usage guide](usage.md) walks through the teaching examples. The [source index](sources.md) lists fixed source lines and their review date. Keep an old run tied to its original file hashes and revision. A replacement with the same ID is a different evidence snapshot. Never silently change an old rubric when updating a reference.
