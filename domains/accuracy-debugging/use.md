# Diagnose an accuracy change

**Triggers**  numerical mismatch, precision, tensor, logits, logprobs, loss, reward, NaN, benchmark regression, accuracy drop

Start where the discrepancy was observed. Read one reference first. Load another only when evidence moves the investigation across a boundary.

| Observation | Initial check |
|---|---|
| One output tensor differs | [Operator numerics](references/operator-numerics.md) — verify input identity and comparison semantics. |
| Tokens or probabilities differ | [Inference](references/inference.md) — compare identical token prefixes before sampling. |
| Loss or reward diverges | [Training and reinforcement learning](references/training.md) — match the sample, step and stage. |
| A benchmark score drops | [End-to-end evaluation](references/evaluation.md) — reconcile eligible samples and scoring status. |

Prefer a card whose reference, measurement and execution conditions match. Identify the last matching observation and the first observed mismatch. If the records cannot support a comparison, state the specific gap. Offer the least costly check that resolves it and state how either result changes the next step. Never infer a root cause solely from proximity to the first observed mismatch.
