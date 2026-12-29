# From a question to a reusable card

[简体中文](usage.zh-CN.md) · [Quick start](../README.md) · [Client setup](../adapters/README.md) · [Source ledger](sources.md)

Run these commands from the library root with Python 3.9 or later. You can skip them when reading cards directly in a conversation.

## Optional local retrieval check

If your agent cannot find a card, check whether the local tools can read the bundled examples.

```sh
python -IB -X utf8 demo.py
```

Four card IDs and `OK` confirm that the sample searches and filters worked. This check makes no model calls. If it passes but your agent still misses cards, check [client setup](../adapters/README.md) and file permissions.

## Verify before applying

Use `search` to compare candidates, then `open` a selected ID. Increase `--limit` to see more results. For a focused question, `brief` returns up to two full cards by default. If it returns nothing, try `search` to inspect weaker matches. Pass only facts you have verified.

```sh
python -IB -X utf8 tools/knowledge.py search "executable_paths Python" --library public --fact configuration=executable_paths
python -IB -X utf8 tools/knowledge.py open avoid-overriding-task-python --library public --fact configuration=executable_paths
```

Read the full card. Compare the [link logic](https://github.com/verl-project/uni-agent/blob/02760c3d222366d513845401833caed06be79b47/uni_agent/sandbox/base.py#L397-L417) with your version. In the task environment, check `command -v python` and the file that path points to before adding a mapping. If the task relies on it, invoke the bundled interpreter by its own full path. Without a runtime observation, the collision remains a possibility.

- `verify` means a required fact is missing. `review` needs manual judgment. `match` covers the supplied facts only. `traceable` means the card contains a locator.
- For `conflict`, compare the versions, conditions and sources of both cards. Hold the disputed step until a check distinguishes them. If no card applies, work from current authorized evidence.
- Use the same `--as-of YYYY-MM-DD` for `brief`, `search` and `open`. A card with any newer observation is excluded in full. All four teaching pairs use 2026-12-26 as the fixed source review date. Preserve an actual checkout for historical comparisons.

## Capture, review and reuse

1. Use the [conversation or existing skill prompt](../README.md), or practice with [these notes](../examples/observations.md). Keep private material in an approved library.
2. Have the agent compare each candidate with existing decisions. Select what to keep, then review the bilingual drafts against the actual observations, dates, source lines and exceptions. Hold drafts that lack evidence.
3. Run `preview` with both versions on standard input. Review the destination and content. After approval, repeat with `--expect REVIEW_VALUE` before saving. The [walkthrough](onboarding.md) shows the complete commands.
4. Run `python -IB -X utf8 tools/knowledge.py check --review --library public` for the selected library. Strict review includes the dated source check. A domain reviewer verifies the claims and translations before sharing.
5. In a new task, check which card was opened, what evidence it supplied and which condition was verified against the current target.

## Repair a card

A `card-quarantine` message means lookup withheld damaged cards and affected dependencies. These can include incoming links and shared decision keys, even indirectly. Unrelated validated cards remain available. Lookup fails when the library contains only damaged entries or safe access cannot be established.

1. Run `python -IB -X utf8 tools/knowledge.py check --library public` in the authorized library, replacing `public` as needed. Inspect the affected files.
2. For a missing translation or broken link, preview a complete corrected pair under the same ID and topic. Keep observation dates tied to their original evidence. Prefer links to whole cards. For existing section links, check the same explicit anchor in both translations against the [template](../skills/knowledge-distill/templates/CARD.md).
3. Review, recheck and save as above. When several pairs must change together, review their combined diff in a copy, run the full check there and apply only the approved changes. Run `check --review` on the entire library and use `open` to read the repaired card in both languages.

## Update or roll back

For a clean checkout on the intended tracking branch, record `git rev-parse HEAD` and `git branch --show-current`. Protect local work first. After publication, use `git pull --ff-only` and rerun the demo. Managed links follow the checkout. For copies repeat the original install command and restart the client.

For a clean checkout, `git switch --detach SAVED_SHA` restores the recorded tracked files. Rerun the demo, refresh copies if needed and reopen the client. Return with `git switch SAVED_BRANCH`. Git cannot restore untracked cards or unpublished edits from a commit ID. Keep those separately. See [registration and removal](../adapters/README.md).

## Optional evaluation

The [evaluation guide](../evals/README.md) covers model-backed runs. They use the existing Codex login without copying credentials. The temporary work directory holds `.agents/skills`. The client still manages the real `CODEX_HOME`. Temporary files and read-only MCP access do not guarantee service-side isolation. Use approved inputs only.
