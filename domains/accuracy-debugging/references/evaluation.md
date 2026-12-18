# End-to-end evaluation

**Triggers**  benchmark regression, task success rate, pass rate, grader, timeout, missing score

## Use

1. Compare dataset revisions, eligible task IDs, attempts per task, retry policy and scoring rules. Preserve the full eligible denominator. If cohorts differ, also report the matched subset and its coverage.
2. Within a matched cohort, count retained successes, improvements, regressions and shared failures. Identify missing grades, timeouts and environment failures separately, even if the official metric scores them as zero.
3. Open a changed task and compare its prompt, tool availability, execution trace, submission and grader. If the same answer received different grades, check the grader and environment first. If the inputs match but generated outputs diverge, follow [inference checks](inference.md).

## Distill

Keep both denominators, outcome counts, grader version, uncertainty and at least one supporting observation for any proposed mechanism. An aggregate score alone cannot locate the failing stage.
