# Team Knowledge Cards

[简体中文](README.zh-CN.md) · [Daily use](docs/usage.md) · [Clients](adapters/README.md) · [Sources](docs/sources.md) · [Design](docs/design.md) · [Evaluation](evals/README.md) · [Onboarding and verification](docs/onboarding.md)

Capture an engineering decision with its evidence and limits. Reuse it across projects.

> **Validation status · 2026-12-26 · Pilot only**
>
> A real Claude Code request was blocked by **HTTP 401**. DSH has not run real model inference. Passing installation checks does not establish end-to-end client support.
>
> **There were no independent natural holdout tasks (0).** In 24 exploratory Codex runs, the two Skill arms relying on natural selection **read card bodies in 0 of 12 attempts**. The results cannot be attributed to the cards and do not demonstrate productivity gains or SOTA performance.
>
> [Historical summary and failure counts](docs/validation.md) · [Separate post-hoc trials with optional guidance](docs/guidance.md)

## Start with two prompts

Replace the directory with the absolute path of your checkout. A client that can read these files can follow either guide without installation.

**Reuse a decision** in the project where you need it.

```text
Read D:/tools/team-knowledge-cards/skills/knowledge-use/SKILL.md. Our tool bundles Python. Should I map python in executable_paths? Cite the source and tell me what to check here first.
```

**Capture a decision** in the conversation that resolved it.

```text
Read D:/tools/team-knowledge-cards/skills/knowledge-distill/SKILL.md. Draft one bilingual card per supported decision in this conversation. Propose edits for duplicates, skip unsupported claims and show me the drafts without saving.
```

## Get one working copy

Skip cloning if you already have a checkout. Confirm that it contains `demo.py` and both `SKILL.md` files before running the demo from its root. If any are missing, check the intended branch or revision with the maintainer.

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git "$HOME/team-knowledge-cards"
cd "$HOME/team-knowledge-cards"
```

Run the demo only on a revision that includes `demo.py`.

```sh
python -IB -X utf8 demo.py
```

The offline demo uses Python 3.9+ and the standard library. Look for four card IDs and `OK`. It checks the bundled examples without logging in or changing client settings.

For the first prompt, [the Python card](knowledge/sandbox/avoid-overriding-task-python.md) explains when a link could replace an existing command. Check the task's current command resolution before deciding. Try the second prompt on the [practice input](examples/observations.md) before using approved project material.

[Follow the workflow](docs/usage.md) to review a draft, verify its sources, register the guides once, update or roll back.

[Contribution and removal](CONTRIBUTING.md) · [Methods and versions](docs/methods.md) · [Paired evaluation](evals/paired.md)
