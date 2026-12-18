# Client guide

## Using short names

For a checkout at `team-knowledge-cards/` under the project root, append this line to the project's instructions. Use `AGENTS.md` for Codex or DSH with project instructions enabled, and `CLAUDE.md` for Claude Code. Preserve existing instructions and open a fresh project session.

```text
When a developer names knowledge-distill or knowledge-use, read ./team-knowledge-cards/skills/<matching-name>/SKILL.md and follow it. This toolkit is read-only. Do not write cards or commit changes.
```

This rule is for a read-only trial. Try “Use knowledge-distill to summarize what we learned” or “Use knowledge-use to suggest the next check.” To save cards, first have the project owner allow writes to the selected knowledge directory and then approve each card. Project guidance does not register native commands or guarantee activation.

**Verify what happened.** Check the tool trace for a read of the corresponding `SKILL.md`. For distillation, check reads of both templates. For reuse, check that the agent opened a card and described its scope and evidence. A plausible draft alone does not establish that the skill was loaded.

**If access fails**, try the [relative-path prompts](../README.md). For an external checkout, substitute its actual path and grant the client read access to that directory. Keep sandbox protections enabled. If command execution is unavailable, use authorized file search and direct Markdown reads. Distinguish insufficient access from an empty library.

## Optional client registration

Each development client discovers two user-level skills. A release ships English and Chinese mirrors. Each skill has a single discoverable `SKILL.md`. The installer appends the relevant [Codex](codex/runtime.md), [Claude Code](claude/runtime.md) or [DSH](dsh/runtime.md) notes and toolkit paths to each deployed file. Resolve `tools/` and `adapters/` from that checkout. The distillation skill includes its own `templates/` directory. Keep it available after installation. Both installed skills may read authorized library content from outside the current project.

| Client | User location by default | Explicit action | Authorized history |
|---|---|---|---|
| Codex | `~/.codex/skills`, effective `AGENTS.override.md` or `AGENTS.md` | `$knowledge-use`, `$knowledge-distill` or select from `/skills` | Visible conversation, enabled host memory, selected thread through host APIs or an explicit rollout export |
| Claude Code | `~/.claude/skills` and `~/.claude/CLAUDE.md` | `/knowledge-use`, `/knowledge-distill` | Main session, enabled Auto Memory and selected messages via the host SDK or an explicit export |
| DeepSeek Harness | `~/.dsh/skills` and `~/.dsh/AGENTS.md` | `/knowledge-use`, `/knowledge-distill` with the skill plugin | Current session, enabled memory provider, selected session query or an explicit event export |

Each client may override its home. Use `--home` to isolate tests. Check for name collisions before installing. Codex CLI 0.152.0 did not inject a skill from a literal slash command in the tested noninteractive path. Use its native dollar mention. Claude Code and DSH require user invocation to be enabled. Model-selected invocation is separate from explicit invocation. A successful catalog lookup does not establish inference success.

Start from the current conversation. Use optional native memory for leads when available. Never enable it implicitly. Resolve evidence in authorized inputs. Only use a selected past session if it helps close a known gap. If a history interface is absent, request a selected file or attributed excerpt. Never send private records to a provider without permission. CLI invocation from a new session does not transfer an earlier conversation automatically.
