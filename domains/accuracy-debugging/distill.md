# Capture an accuracy investigation

**Triggers**  numerical mismatch, precision, tensor, logits, logprobs, loss, reward, NaN, benchmark regression, accuracy drop

Group evidence by the decision it supports. Open just the reference for the comparison in question.

- [Operators and tensors](references/operator-numerics.md) for a numerical difference against a reference computation.
- [Inference](references/inference.md) for mismatched model outputs on a shared input.
- [Training and reinforcement learning](references/training.md) for loss, gradient, reward or update anomalies.
- [End-to-end evaluation](references/evaluation.md) for a change in aggregate task outcomes.

For each decision, capture the baseline and candidate, what stayed fixed, what differed, the earliest measured divergence and the test that ruled out an alternative. Include units, denominator, acceptance criterion and evidence for any claimed recovery. State which fields were unavailable. Keep a suspected cause out of a verified finding.

When several changes landed together, attribute the result to the combination. If a cause remains open, retain a verified diagnostic distinction only. Offer concrete choices such as “Keep the observed mismatch / Show an isolated comparison plan / Verified facts only / Skip”. Present both language versions for approval.
