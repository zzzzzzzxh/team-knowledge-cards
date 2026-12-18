# Team Knowledge Cards

[简体中文](README.zh-CN.md) · [Design and retrieval diagram](docs/design.md#retrieval) · [Card template](CARD.md) · [Client guide](adapters/README.md)

Turn a verified engineering decision into a bilingual card that another developer can check and reuse. If a conversation contains four attempts and only one worked, **distill** records what worked, the evidence and the exceptions. **Use** checks whether the same decision fits a new task.

This repository ships two skills, a search utility and templates. **The library starts empty.** Personal conversations, private configuration and evaluation cards are excluded. The same tools work across projects.

## Install

Use Git and Python 3.9 or later. Keep the checkout in place so the installed skills can find the tools. The following commands install both skills for one client.

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
cd team-knowledge-cards
python -B install.py install --client codex
python -B install.py status --client codex
```

Replace `codex` in both commands for another client. Restart the client or start a new session. DeepSeek Harness needs its skills plugin enabled. Install on the development client only.

| Client | Install option | Distill this conversation | Apply prior knowledge |
|---|---|---|---|
| Codex | `--client codex` | `$knowledge-distill` | `$knowledge-use` |
| Claude Code | `--client claude` | `/knowledge-distill` | `/knowledge-use` |
| DeepSeek Harness | `--client dsh` | `/knowledge-distill` | `/knowledge-use` |

The client may select a skill from the task description. Use the explicit command for a predictable invocation. The optional `--with-guidance` install flag adds a managed trigger block to the client's user instructions. By default the installer only installs the skills.

## Save a decision and reuse it in another session

**1. Distill in the conversation where you solved the problem.** The examples below use Codex. If the conversation predates installation, ask the client to read `skills/knowledge-distill/SKILL.md` in this checkout first.

> $knowledge-distill Extract reusable decisions from this conversation. Separate issues and failed attempts from verified methods. Show the bilingual drafts and wait for my approval before saving.

The skill proposes a topic, checks for duplicates and lets you approve, revise or skip each item. Insufficient evidence can yield zero cards. The first approved save creates a pair under `knowledge/<topic>/` in the checkout. Both files have the same ID with `.md` and `.zh-CN.md` suffixes. An existing card can receive a correction or more evidence. Saving is local and makes no commit.

**2. Ask a new question in another session.** Suppose you saved a card about health checks.

> $knowledge-use A client got HTTP 200 from the sandbox. Does that prove the sandbox can reach the model? Check the current evidence and suggest the next step.

Expect applicable conditions, a source and a check. A successful inbound probe leaves outbound connectivity unverified. If no card fits, the agent should identify the gap and work from the current evidence.

**3. Check the pair before sharing.** Run the checks from the checkout root.

```sh
python -B tools/knowledge.py search "sandbox" --lang en
python -B tools/knowledge.py check --review
```

Publish only material cleared for public release. Keep internal decisions in a [separately registered library](docs/design.md#local-registration-example) for review by authorized developers. Keep raw logs, credentials and transcripts in approved environments.

## Update, uninstall and test

```sh
git pull --ff-only
python -B install.py install --client codex
```

Run `python -B install.py uninstall --client codex` to remove the installation. Saved cards remain. Use the two new entry points if upgrading from the previous version. Manually installed legacy skills remain untouched.

Run `python -B -m unittest discover -s tests -p test_mounted.py` to try the retrieval and access checks with temporary fixtures. This leaves the library empty. See the [design notes](docs/design.md) for isolated trials and remote mounts.
