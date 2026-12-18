# Client guide

Each development client discovers two user-level skills. A release ships English and Chinese mirrors. Each skill has a single discoverable `SKILL.md`. The installer appends the relevant [Codex](codex/runtime.md), [Claude Code](claude/runtime.md) or [DSH](dsh/runtime.md) notes and toolkit paths to each deployed file. Resolve `tools/` and `adapters/` from that checkout. The distillation skill includes its own `templates/` directory. Keep it available after installation. Both installed skills may read authorized library content from outside the current project.

| Client | User location by default | Explicit action | Authorized history |
|---|---|---|---|
| Codex | `~/.codex/skills`, effective `AGENTS.override.md` or `AGENTS.md` | `$knowledge-use`, `$knowledge-distill` or select from `/skills` | Visible conversation, enabled host memory, selected thread through host APIs or an explicit rollout export |
| Claude Code | `~/.claude/skills` and `~/.claude/CLAUDE.md` | `/knowledge-use`, `/knowledge-distill` | Main session, enabled Auto Memory and selected messages via the host SDK or an explicit export |
| DeepSeek Harness | `~/.dsh/skills` and `~/.dsh/AGENTS.md` | `/knowledge-use`, `/knowledge-distill` with the skill plugin | Current session, enabled memory provider, selected session query or an explicit event export |

Each client may override its home. Use `--home` to isolate tests. Check for name collisions before installing. Codex CLI 0.152.0 did not inject a skill from a literal slash command in the tested noninteractive path. Use its native dollar mention. Claude Code and DSH require user invocation to be enabled. Model-selected invocation is separate from explicit invocation. A successful catalog lookup does not establish inference success.

Start from the current conversation. Use optional native memory for leads when available. Never enable it implicitly. Resolve evidence in authorized inputs. Only use a selected past session if it helps close a known gap. If a history interface is absent, request a selected file or attributed excerpt. Never send private records to a provider without permission. CLI invocation from a new session does not transfer an earlier conversation automatically.
