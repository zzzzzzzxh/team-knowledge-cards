# Inference output alignment

**Triggers**  inference backend, token mismatch, tokenizer, logits, logprobs, decoding

## Use

1. Compare model and tokenizer revisions, rendered input IDs, positions, masks and decoding settings. If input tokens differ, isolate preprocessing or template differences first.
2. Find the earliest differing next-token decision. On the same prefix, compare the same token IDs at the same prediction position. Match the quantity and stage, including whether processors, temperature or normalization have already been applied.
3. If distributions agree within the declared tolerance, inspect sampling, ties and stopping behavior. If they differ, inspect the latest comparable activations. After the prefix diverges, use a shared fixed prefix before comparing subsequent logits.

## Distill

Record the common prefix length, divergence position and indexing convention, comparable values, dtype, backend and sampling controls. Record any top-k truncation. A missing token in a truncated list has an unknown probability.
