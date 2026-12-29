# Knowledge card template

Use one ID for one decision. Pair `knowledge/<topic>/<id>.md` with [its Chinese version](CARD.zh-CN.md) in `knowledge/<topic>/<id>.zh-CN.md`. A candidate can start in either language in chat. Replace every example value with verified facts before review.

### What to write

Keep the four headings in order, with a short answer in each section. Bold labels in the example are optional. Explain the decision, the observed facts that support it, the first useful check and what would change the recommendation. Keep past sample values distinct from the next task's criteria. Include a real observation in the evidence section even when the locator is precise.

### Metadata

- Use lowercase ASCII words or digits joined by single hyphens for new topic segments, `id` and `domain`. Avoid Windows device names. Keep existing IDs and domains stable.
- Use flat YAML with JSON arrays. Optional `projects`, `hardware` and `tags` help discovery. Match both versions by content. Tag order and repetition in prose need not match.
- Optional `requires` and `excludes` contain exact, case-sensitive `key=value` facts for one target. Missing facts need verification. Contradictory requirements or a matching exclusion rule out the card. Omit unverified constraints.
- Use `variants: [["version=1"], ["version=2","layout=explicit"]]` for alternative verified branches. Require all common facts and every fact in one branch together. Keep grouping and meaning in both languages. Give each branch an action and evidence.

### Evidence

Put a separate **Source** line under the related observation. The two literals are the observation date and `owner/repo@40-hex-commit:relative-path#Lstart-Lend` or an approved `record:batch-alias/name#Lstart-Lend`. Use **来源** in Chinese. Keep each date and locator together and identical across the pair. Never guess an observation date from a review or commit date.

Use at most one optional **Decision** line (**判断键** in Chinese) to identify alternative conclusions about the same decision. Keep the key and value identical in both versions of the card.

```text
**Source** `2026-01-08` `record:example/run-1#L3-L5`
**Decision** `probe-verdict=hold`
```

### Example for drafting

This illustration omits source records. Add actual dated sources to both versions before preview or approval.

```markdown
---
id: distinguish-probe-direction
domain: networking
projects: ["demo"]
hardware: []
tags: ["sandbox", "health-check"]
requires: ["probe=client-to-sandbox"]
excludes: ["goal=client-health-only"]
---
# Does a client health probe prove outbound model access?

## When this applies
A client got a health response and the next step depends on the sandbox reaching a model.
**Trap** Accepting both directions after one successful probe.

## What the evidence shows
Illustration, 2026-12-01. Probe `P` recorded `HTTP 200` from the sandbox health endpoint.
That receipt covers the client request only. No outbound response was recorded.

## What to do next
**Check** Match the same sandbox's outbound model request to its response for this attempt. Did it return the requested model output?
**If confirmed** Accept only that operation and environment. Stop if that is the requested scope.
**Otherwise** For a matched rejection, inspect the returned error. If the response is missing, leave the result unknown and look for the matching record before proposing a probe.

## Limits and review
**Do not apply** If the task only needs client health, stop after the matching health response.
Recheck after a route change. Missing records do not establish a failed connection.
```

Prefer whole-card inline relative links within the selected library. Point to the matching language. Leave source locations in the source fields. Preserve existing explicit section anchors when editing linked cards. Check the [technical meaning of both versions](../references/verification.md) against the original observations.
