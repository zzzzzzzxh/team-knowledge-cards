# Check a citation

Use only a source you read. Keep the same library and historical cutoff. The public toolkit can check a proposed reference without reading any personal history.

```sh
python -B tools/knowledge.py cite CARD_ID --library public --date YYYY-MM-DD --locator 'OWNER/REPO@FULL_SHA:path#L1-L2'
```

Substitute the observed pair verbatim. A rejected ID, time or locator withdraws that citation. Do not switch libraries. With a file-only client compare the two literals on a single source line. Verify the located lines support this claim, then check the current input. If two sources disagree in the same scope, explain the difference, pause the affected step and identify one observation that distinguishes them. An explicit decision-key check cannot identify every prose contradiction.
