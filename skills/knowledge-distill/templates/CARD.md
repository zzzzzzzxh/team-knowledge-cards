# Knowledge card template

Draft the English and [Chinese](CARD.zh-CN.md) versions together. Replace every example value with facts from the selected work. Save only the approved pair.

Before drafting, complete this sentence from a real observation: “A developer could ___, so check ___ before ___.” Skip a generic checklist, routine status or case summary that changes no action. If a document already answers the question, link the developer to it. Add only the missing decision or exception. Never invent a counterexample, a measured benefit or a threshold.

Pair `knowledge/<topic>/<id>.md` with `knowledge/<topic>/<id>.zh-CN.md`. Either language may initiate a change. Keep metadata, inline literals, units, numbers, scope, branches and limitations aligned. Readers must be able to apply or reject the rule without the old chat. A card is a guide to a test. It cannot establish the result of a new test.

Use ASCII lowercase letters and digits with single hyphens between words for each new topic segment, `id` and `domain`. Keep legacy IDs and domains stable. To migrate an older topic, move both versions and update links to them. Lists use JSON string arrays inside flat YAML. Optional `projects`, `hardware` and `tags` aid discovery. Optional `requires` and `excludes` are exact, case-sensitive `key=value` facts, never expressions. Use stable observable conditions only. A missing condition requires verification. A contradictory requirement or matching exclusion rules out application. Leave out selectors if the record cannot support them.

For multiple verified branches, use `variants: [["version=1"], ["version=2","layout=explicit"]]`. Any complete group qualifies, and every fact inside that group is required. Keep common facts in `requires`. Version 2 without a layout needs verification, while version 3 is out of scope. Require separate evidence in the text for each branch. Do not infer future behavior.

### Traceable trial cards

Place a source line inside “What the evidence shows” for each observation. After the bold Source label provide two inline literals, a date `YYYY-MM-DD` and `owner/repo@40-hex-commit:relative-path#Lstart-Lend`. For an approved local receipt use `record:batch-alias/record-name#Lstart-Lend`. Use the label **来源** in Chinese and preserve values and order. Replace the example below with actual evidence. Never guess an observation date from a review or commit date. Leave unsupported claims out. The fenced card below is a draft illustration. Add verified dated source records to both languages before requesting approval or saving.

```text
**Source** `2026-01-08` `record:example/run-1#L3-L5`
**Decision** `probe-verdict=hold`
```

The optional decision key (**判断键** in Chinese) occurs at most once. Share the key only for alternative conclusions about the same decision. Use `requires` or `variants` for distinct branches. Prose differences alone do not show conflict. Run `check --review --grounded` to validate structure, then check actual claim support.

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

Keep the four headings in order. Start each decision field on a new line with the exact bold label, a space and its value. Under “What the evidence shows” give the observation date (YYYY-MM-DD for each cited observation), source type, sanitized object, operation and a decisive literal in backticks. Use separate lines for distinct attempts. Distinguish the last successful step from the first failure. Specify what would disprove the rule and what remains unknown.

Exclude raw logs, credentials, internal addresses and personal paths. For restricted originals, obtain authorized private review of a shareable claim first. Record role, date, reviewed scope, remaining limitations and how to repeat the check. Keep historic sample values separate from rules that apply to later inputs. Use inline relative links only to essential cards in the same library. For a section link, use `other-card.md#exact-point` or `#exact-point` for the current card. Each target language must declare the same ID exactly once as a standalone `<a id="exact-point"></a>` with blank lines around it. The checker accepts lowercase ASCII alphanumeric IDs with single hyphens, outside fenced code. Write card links in inline Markdown. The checker rejects reference definitions, including folded destinations. For fragment targets, use only the supported standalone anchors as raw HTML and keep HTML comments out of the card. Generated heading slugs, percent escapes and line-number fragments are unsupported for card links. Source locator line ranges use their separate syntax.

Run `python -B tools/knowledge.py check --review --library NAME --id CARD_ID` from the toolkit. All pairs receive structural checks. The selected pair also receives decision, dated source and topic checks. A human must verify the referenced material and both translations before approval. Omit `--id` to apply strict checks to every pair. Verify meanings, units, branches and limits against the source. Matching numbers alone can hide reversed outcomes.
