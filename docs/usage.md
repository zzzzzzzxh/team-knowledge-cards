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

```sh
python -IB -X utf8 tools/knowledge.py brief "executable_paths Python" --library public --fact configuration=executable_paths
python -IB -X utf8 tools/knowledge.py open avoid-overriding-task-python --library public --fact configuration=executable_paths
```

Read the full card. Compare the [link logic](https://github.com/verl-project/uni-agent/blob/02760c3d222366d513845401833caed06be79b47/uni_agent/sandbox/base.py#L397-L417) with your version. In the task environment, check `command -v python` and the file that path points to before adding a mapping. If the task relies on it, invoke the bundled interpreter by its own full path. Without a runtime observation, the collision remains a possibility.

- `verify` means a required fact is missing. `review` needs manual judgment. `match` covers the supplied facts only. `traceable` means the card contains a locator.
- For `conflict`, compare the versions, conditions and sources of both cards. Hold the disputed step until a check distinguishes them. If no card applies, work from current authorized evidence.
- Use the same `--as-of YYYY-MM-DD` for `brief`, `search` and `open`. A card with any newer observation is excluded in full. All four teaching pairs use 2026-12-26 as the fixed source review date. Preserve an actual checkout for historical comparisons.

## Capture, review and reuse

1. In the resolved conversation, use the [capture prompt](../README.md). Practice with [these notes](../examples/observations.md). Keep private material in an approved library.
2. Compare each draft with existing cards. Check the decision, date, exact source lines, exceptions and both translations. Run `preview` with both versions in the selected library. Hold drafts with missing or unverified sources. Approve the specific edits and destination before saving. Sharing needs a separate review.
3. Check saved pairs with `python -IB -X utf8 tools/knowledge.py check --review --grounded --library public`. Substitute the intended library. Strict review requires dated source locators in both versions. A reviewer must open the cited material and verify the claims and translation.
4. In a new project, ask the original question. Check which card was opened, what evidence was cited and which target condition was verified.

## Repair an older card link

If lookup prints `fragment-quarantine` on stderr, it withheld both translations of each pair with an invalid or mismatched inline fragment. It also withheld cards that link to those pairs and cards that share their decision keys, including indirect dependencies. Unrelated validated cards remain available. Missing files, path escapes, targets in the wrong language and other structural errors still block lookup.

Work in an authorized copy of the selected library. Run `python -IB -X utf8 tools/knowledge.py check --library public` to list each failing path. Use the actual registered library name in place of `public`. For each pair, keep both IDs and dates, and replace both links with either a necessary whole-card link or matching explicit anchors. For a section link, declare the same unique `<a id="stable-point"></a>` in each target translation on a standalone line with blank lines around it, then link to `#stable-point`. Verify the destination sections and source lines manually.

Use `preview --library public --topic TOPIC` with both complete draft files. Review the bilingual diff, then repeat with `--expect REVIEW_VALUE` immediately before saving approved edits. When a change spans several pairs, prepare and review their combined diff in the copy, run the full check there and apply the approved files together. Run `check --review --id CARD_ID --library public` for each changed pair and `check --library public` for the full library, then `open CARD_ID --library public` in both languages. Keep the diff and check output with the review. The check verifies the repository link syntax. Confirm rendering separately in the intended client.

## Update or roll back

For a clean checkout on the intended tracking branch, record `git rev-parse HEAD` and `git branch --show-current`. Protect local work first. After publication, use `git pull --ff-only` and rerun the demo. Managed links follow the checkout. For copies repeat the original install command and restart the client.

For a clean checkout, `git switch --detach SAVED_SHA` restores the recorded tracked files. Rerun the demo, refresh copies if needed and reopen the client. Return with `git switch SAVED_BRANCH`. Git cannot restore untracked cards or unpublished edits from a commit ID. Keep those separately. See [registration and removal](../adapters/README.md).

## Optional evaluation

The [evaluation guide](../evals/README.md) covers model-backed runs. They use the existing Codex login without copying credentials. The temporary work directory holds `.agents/skills`. The client still manages the real `CODEX_HOME`. Temporary files and read-only MCP access do not guarantee service-side isolation. Use approved inputs only.
