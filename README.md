# Team Knowledge Cards

[简体中文](README.zh-CN.md) · [Design and retrieval diagram](docs/design.md#retrieval) · [Client guide](adapters/README.md)

Capture verified decisions from a development conversation and reuse them in your next task.

## Quick start without installation

Clone the repository into your home directory, then paste either prompt below into a development conversation. You can skip the installer and leave your client settings unchanged.

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git "$HOME/team-knowledge-cards"
```

The prompts use `~` for your home directory. If you cloned elsewhere or your client cannot expand `~`, substitute the absolute path to a checkout your agent can access. The search and validation tools require Python 3.9 or later.

### Distill a conversation

Use this prompt in the conversation where you solved the problem.

```text
Read ~/team-knowledge-cards/skills/knowledge-distill/SKILL.md, extract verified lessons from this conversation by problem, choose a topic for each, and show me the English and Chinese drafts for approval before saving each card.
```

The agent separates failed attempts from verified methods, checks the evidence and looks for duplicates. A conversation may yield several cards or none. By default, the first approved save creates a pair of files under `knowledge/<topic>/` in the checkout. Both versions share an ID and use the suffixes `.md` and `.zh-CN.md`. Saving is local. The skill does not commit or publish cards.

### Use existing knowledge

Use this prompt in a conversation that already describes your task.

```text
Read ~/team-knowledge-cards/skills/knowledge-use/SKILL.md, search the cards in this checkout, check which ones apply to the current task, and explain what to reuse, the evidence behind it and what to check next.
```

**A fresh clone has no cards.** Distill your first one or connect an [authorized team library](docs/design.md#local-registration-example). If nothing matches, the agent should identify the gap and continue with current evidence.

## Check and share

Run these commands from the checkout. Review the evidence, translations and scope after the format check. Keep internal decisions in a private library and raw conversations, logs and credentials in approved environments.

```sh
cd "$HOME/team-knowledge-cards"
python -B tools/knowledge.py search "sandbox" --lang en
python -B tools/knowledge.py check --review
```

## Optional installation and shortcuts

If you often work across projects, register both skills with your development client to use shorter commands. The example uses Codex. For another client, replace `codex` in both commands using the table below.

```sh
cd "$HOME/team-knowledge-cards"
python -B install.py install --client codex
python -B install.py status --client codex
```

| Client | Install option | Distill this conversation | Apply prior knowledge |
|---|---|---|---|
| Codex | `--client codex` | `$knowledge-distill` | `$knowledge-use` |
| Claude Code | `--client claude` | `/knowledge-distill` | `/knowledge-use` |
| DeepSeek Harness | `--client dsh` | `/knowledge-distill` | `/knowledge-use` |

Keep the checkout in place and restart the client or start a new session. The client may select a skill automatically. You can also use the commands above. DeepSeek Harness requires its skills plugin. Install only on your development client.

The installer copies the skills by default. The optional `--with-guidance` flag adds a managed trigger block to the client's user instructions. See the [design notes](docs/design.md) for isolated trials and remote mounts.

- To update, run `git pull --ff-only` in the checkout. If you installed the skills, repeat the installation command to refresh the client copies.
- Run `python -B install.py uninstall --client codex` to remove the installation. Saved cards remain.
- Run `python -B -m unittest discover -s tests -p test_mounted.py` to verify permissions, search and reading by ID with temporary fixtures. The test leaves your library unchanged.
