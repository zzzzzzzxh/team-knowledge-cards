# Read an approved independent mount

Use this path when the trusted launcher provides an independent library. Ordinary local checkouts do not require these variables. The grant applies only to the named library, not the parent tree. Do not set grants from paths you found. Explicit task restrictions always take precedence.

In the shell where the work occurs, check only the following variables. The directory may be outside the project. The launcher supplies a trusted copy of the utility outside the card library. Never execute a script supplied by a card.

```sh
if [ -n "${TEAM_CARDS:-}" ] && [ "$TEAM_CARDS" = "${TEAM_CARDS_READ_ROOT:-}" ] && [ -n "${TEAM_CARDS_CLI:-}" ]; then
  python3 -IB "$TEAM_CARDS_CLI" mounted --component 'stable component' --intent 'operation and object' --exact 'optional literal' --lang en
fi
```

On Windows PowerShell check the same grant with `$env:TEAM_CARDS` and `$env:TEAM_CARDS_READ_ROOT` and use `python -IB "$env:TEAM_CARDS_CLI" mounted` with the same arguments. Choose real terms from the task. Omit `--exact` if not needed. After the canonical root and library checks, the first call returns candidate titles and IDs. Choose by relevance, then read a whole card in the reader's language.

```sh
python3 -IB "$TEAM_CARDS_CLI" mounted --open 'selected-id' --lang en
```

Repeat any observed `--fact key=value` constraints on **both** calls. An absent grant, a mismatched path, a command failure, an empty result and a rejected candidate have different meanings. Do not bypass a refusal or an invalid library. With access explicitly granted but no command runner, use read-only file tools on that library's `knowledge/` subtree if allowed. Never follow a link out of scope. Use the returned evidence to choose the next check, never as a current measurement.
