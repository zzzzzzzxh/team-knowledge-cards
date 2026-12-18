# Knowledge card template

Use this template to draft the English version of a verified decision. Save the [Chinese version](CARD.zh-CN.md) alongside it under the same ID.

Before drafting, complete this sentence from a real observation: “A developer could ___, so check ___ before ___.” Skip a generic checklist, routine status or case summary that changes no action. If a document already answers the question, link the developer to it. Add only the missing decision or exception. Never invent a counterexample, a measured benefit or a threshold.

Pair `knowledge/<topic>/<id>.md` with `knowledge/<topic>/<id>.zh-CN.md`. Either language may initiate a change. Keep metadata, inline literals, units, numbers, scope, branches and limitations aligned. Readers must be able to apply or reject the rule without the old chat. A card is a guide to a test. It cannot establish the result of a new test.

Use a lowercase slug for `id` and `domain`. Lists use JSON string arrays inside flat YAML. Optional `projects`, `hardware` and `tags` aid discovery. Optional `requires` and `excludes` are exact, case-sensitive `key=value` facts, never expressions. Use stable observable conditions only. A missing condition requires verification. A contradictory requirement or matching exclusion rules out application. Leave out selectors if the record cannot support them.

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
**Check** Match an outbound request from the same sandbox to its model endpoint and response.
**If confirmed** Accept only that operation and environment. Stop if that is the requested scope.
**Otherwise** Keep outbound access unverified. Request the missing record before asking to run a probe.

## Limits and review
**Do not apply** If the task only needs client health, stop after the matching health response.
Recheck after a route change. Missing records do not establish a failed connection.
```

Use these four headings and five bold labels on their own lines with the value on the same line. Write a short question and concrete actions. Include the observation date (or “date unknown”), artifact type, sanitized object, operation and decisive literal fields. Give separate rows for different attempts. A shared label, time proximity or similar symptom does not link them. Distinguish the last successful step from the first failure. Explain how to test the hypothesis without assuming that it is true.

Exclude raw logs, credentials, internal addresses and personal paths. For restricted originals, obtain authorized private review of a shareable claim first. Record role, date, reviewed scope, remaining limitations and how to repeat the check. Use relative links only to essential cards in the same library.

Check approved pairs with `python -B tools/knowledge.py check --review` at the toolkit root. Without `--review` the structural check also accepts legacy cards. A passing check cannot prove truth, translation quality or utility. Review these against the source before saving.
