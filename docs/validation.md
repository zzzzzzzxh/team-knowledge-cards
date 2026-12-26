# Historical validation summary

[简体中文](validation.zh-CN.md) · [Optional guidance diagnostics](guidance.md) · [Paired protocol](../evals/paired.md) · [Methods](methods.md)

**Independent natural holdouts: 0.** The 24 exploratory Codex attempts covered two known regressions and one retrospective reconstruction. Each case ran twice in four arms. The two natural Skill arms recorded **0 card-body reads in 12 attempts**, with no recorded guide reads.

| Arm | Attempts | Passed | Did not pass |
|---|---:|---:|---:|
| No library | 6 | 4 | 2 |
| Previous Skill | 6 | 3 | 3 |
| Current Skill | 6 | 2 | 4 |
| BM25 references supplied | 6 | 4 | 2 |
| Total | 24 | 13 | 11 |

In each arm, the published passed and did-not-pass counts account for all published attempts.

The old rubric required facts, a next action, current evidence and no severe error. The two model graders were blind to arms and timing and agreed item by item. Human calibration was absent. The six BM25 attempts received eight injected references. Injection is counted separately from voluntary reads. There were 62 tool-call failures in 869 calls. Outcomes varied by task. Failures included missing evidence, incomplete checks and mismatches between task, evaluation or backend configuration. Earlier material for the reconstructed case included later information. Some material was excluded. The original material denominator was unreported.

Guide changes, execution order, concurrency, caching and account metadata constrain interpretation. The Reader blocked attempts to open another guide. An initial setup failure occurred before any request and is outside the 24. Distillation, diagnostics and grading are also outside the 24, and billing data were unavailable. The old results do not establish a card effect, productivity gains or SOTA. The current protocol's planned, started, valid-receipt, qualified and excluded-attempt counts, and its comparable-answer and timing-pair denominators, cannot be inferred from the historical matrix.

## Client evidence

- Local registration checks covered three clients at the file level.
- Codex made real exploratory requests. A curated distillation exercise produced bilingual drafts and checked dated source locators. This limited exercise cannot establish general distillation quality.
- Claude Code encountered HTTP 401. No successful end-to-end run was observed.
- DSH had launcher evidence and zero real model requests. End-to-end inference remains unverified.

The public exercises can reproduce the procedure. Task-level and run-level records, precise timings and usage, frozen prompts, fingerprints, raw events, answers and grading material remain outside this tree. Readers cannot use the public tree to replay the historical runs, rescore individual attempts, recalculate run-level results or recalculate paired timing. Original records remain separate for authorized review. The [optional guidance diagnostics](guidance.md) are counted separately.
