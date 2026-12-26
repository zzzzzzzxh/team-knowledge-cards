# Optional guidance diagnostics

[简体中文](guidance.zh-CN.md) · [Main experiment](validation.md) · [Setup](../adapters/README.md)

These post-hoc trials followed observed failures and are outside the 24 main attempts. No independent natural holdouts were added. Instructions and other variables changed between phases. Prior tasks and card snapshots were reused. No global guidance was installed. This does not establish default selection or a causal effect.

| Diagnostic outcomes | Count |
|---|---:|
| Recorded attempts | 30 |
| Scored | 12 |
| Passed | 7 |
| Did not pass | 5 |
| Behavior only, unscored | 18 |

The diagnostics showed inconsistent card-body retrieval. Failures included missing independent evidence about the evaluation environment, inadequate checks in the consuming process and inaccurate source locators.

Six separate synthetic controls without optional guidance are outside both historical denominators. They exercised lookup restrictions, disputed decisions, time cutoffs and source attribution. Irrelevant retrieval still occurred.

The public summary omits task-level and run-level records, timing and usage. The public exercise can reproduce the procedure. The summary cannot support a run-by-run recalculation, historical replay or paired timing comparison.
