# Register one checkout across clients

[简体中文](README.zh-CN.md) · [Use by path](../README.md) · [Daily use and rollback](../docs/usage.md)

Registration is optional. From the checkout root, preview the destinations first. Replace `all` with `codex`, `claude` or `dsh` to manage a single client. Skip any client already scanning this checkout.

```sh
python -B install.py install --client all --link --dry-run
python -B install.py install --client all --link
python -B install.py status --client all
```

Links point at the original checkout. Keep it available. For managed copies of the entry points, omit `--link` at first install and rerun that command after updates. Both modes share the checkout's cards and tools. Keep existing unmanaged files and resolve conflicts before switching modes.

| Client | Default user directory | Names to look for with linked entries |
|---|---|---|
| [Codex](codex/runtime.md) | `$CODEX_HOME/skills` or `~/.codex/skills` | `$team-knowledge-cards:knowledge-use`, `$team-knowledge-cards:knowledge-distill` |
| [Claude Code](claude/runtime.md) | `~/.claude/skills` | `/knowledge-use`, `/knowledge-distill` |
| [DSH](dsh/runtime.md) | `~/.dsh/skills` | `/knowledge-use`, `/knowledge-distill` |

The installer respects `CODEX_HOME`, `CLAUDE_CONFIG_DIR` and `DSH_HOME`. A direct Claude Code plugin can add the `team-knowledge-cards:` prefix. Codex copies can use short names. Enable the DSH skill plugin in the development session only. Avoid duplicate links if its custom directories already include this checkout's `skills/`.

Reopen the client and check the actual list. Installer status checks the local layout and the required checkout helper at `tools/knowledge.py`. A missing, redirected, empty or unreadable helper fails status and installation. Managed uninstall remains available. If Windows denies junction creation, resolve the permission issue or retry with copy mode. Check that the client can read a card and report its source. If the skill is missing from the list, replace the relative path in the [README example](../README.md) with the full path to the corresponding `SKILL.md` on your machine. File access and permission to run Python are separate.

## Remove managed entries

Preview and remove from the original checkout before moving it.

```sh
python -B install.py uninstall --client all --dry-run
python -B install.py uninstall --client all
```

Keep the checkout and saved cards. Remove any manually added search path separately and restart the client. For direct checkouts, move the repository outside scanned directories after unlinking.

## If automatic selection misses a task

Check the active catalog and other review skills. Inspect an ordinary business prompt and verify both guide and card reads. Registration alone does not add global instructions. Preview the optional guidance only in an approved personal environment.

```sh
python -B install.py install --client codex --link --with-guidance --dry-run
```

Removing `--dry-run` changes a managed block for all projects in this client. Opt in only if this is intended, keep the same flags on updates and preview removal. Guidance cannot guarantee activation or expand permissions. If global configuration changes are not allowed, use the absolute path or `tools/knowledge.py brief` manually.
