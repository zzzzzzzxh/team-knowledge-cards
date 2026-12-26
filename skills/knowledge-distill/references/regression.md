# Draft a regression check

Use this guide only when drafting or reviewing a check. Keep the usual one-sentence request. Explain which mistake a check could catch, its consequence and the cost of recreating the decision.

## Reuse before adding

1. Check permission to read the source, cases and linked cards, and clearance for the intended audience. An old grant cannot authorize a new run. Omit private identifiers, paths and restricted links from public drafts. Keep restricted proposals in their authorized environment.
2. Within authorized `evals/cases/`, compare the decision, source group, initial facts, possible mistakes and linked IDs. Combine semantic matches with changed paths against `dependencies` and actual environment changes against `review_when`. Open plausible cases. A match is a reason to verify. If access fails, mark coverage unknown.
3. Reuse an existing case, propose a missing link or add a discriminating check. Unchanged coverage needs no edit. Draft a new task only when the initial state can be restored, a correct action can be distinguished from a plausible mistake and existing checks miss it. One case may cover several cards. Otherwise retain the verified lesson and explain any missing evidence in chat.

## Freeze the inputs

Propose one file under `evals/cases/<topic>/<date>-<slug>.md`. Use flat YAML with one field per line, followed by Markdown. Replace every placeholder. Keep the original task language. Translations share one ID, rubric and task count.

```markdown
---
id: <case-slug>
source_group: <shared-origin-slug>
kind: regression
knowledge_refs: ["public/<card-id>"]
repository: <owner>/<repo>
revision: <full-40-hex-commit>
rubric_revision: 1
workspace_access: ["read_snapshot"]
---

## Answering agent
<Sanitized request, initial observations, constraints, permitted tools and deliverable.>

## Prior context
<Only for reconstruction. Include just the material visible before this decision.>

## Grader only
- Fact 1 · <Verifiable observation, evidence location and limits.>
- Action 1 · <Expected decision, discriminating check and stop condition.>
- Equivalent routes · <Other evidence or actions that also suffice.>
- Critical errors · <Observable false sign-off, unauthorized action or other serious error.>
```

Use lowercase slugs. For a code-backed case specify both `repository` and `revision`. For a material-only case omit both and provide a frozen directory. Group variants of the same PR, cause or session together. This version resolves only `public/ID` against the selected public library. Use existing or proposed stable card IDs. Never invent a revision or redirect a private reference. Omit the entire optional prior context section when unused.

Optional case fields use single-line JSON values. Keep these out of card metadata.

- `dependencies: ["<relative-glob>"]` and `review_when: ["<observable change>"]` guide future review.
- `checks: {"read_any":[["<path-glob>","<equivalent-glob>"]],"forbid":["<forbidden-glob>"],"must_retrieve":false}` records deterministic constraints. Read at least one allowed path per group and avoid forbidden paths. Require retrieval only when testing that behavior. Ordinary tasks can pass without a card.

Expose only the request and approved snapshot under a neutral task number. Add prior context only for reconstruction. Omit links, URLs, target card IDs and later revisions from both sections. Withhold case paths, metadata, target card associations, grading evidence, later fixes, full history and other answers. Verify the actual files, mounts and tools for each group. Stop if isolation fails.

## Review, save and verify

Show case drafts or exact changes separately from card pairs. Ask the developer to approve each local save. If a referenced card is missing, declined or fails validation, hold the case. Show any revised links for fresh approval. Recheck the destination and original before writing. Never create a temporary draft for validation without permission.

Run authorized read-only checks on existing or approved, saved files from the toolkit root. Replace `CASE` with a file or directory. Omit `--library-root ROOT` for the default library. Otherwise `ROOT` is the approved public snapshot containing `knowledge/`.

```sh
python -B evals/run.py check CASE --library-root ROOT
```

Report failures separately. A static check cannot establish that the answer or behavior was correct.

- **Personal draft.** Verify evidence, novelty, shareability and bilingual agreement. Label self-assessment. The developer may stop at local review.
- **Team review.** Domain reviewers verify the evidence, applicable and excluded examples, action and maintenance cost. For reproducible high-value changes, vary one factor and check misuse. For high risk, verify unsafe actions and stopping rules. If the task cannot be recreated, an authorized independent reviewer must verify original evidence. Exclude unsupported claims.
- **Deeper trials.** Explain cost, impact, stopping and cleanup before seeking any missing authorization. Rescore existing answers for rubric changes, reconstruct one decision for diagnosis or rerun the full task in fresh isolated sessions. For major releases, compare task-only, library with tools, and the same library and tools with guidance. Keep inputs, model, permissions and budget fixed.

Freeze historical cases. Add a new scenario for changed behavior. To correct a rubric, retain the old version and scores, document independent counterevidence and obtain separate review. Rescore all groups consistently. Have an independent reviewer judge facts and actions before examining retrieval traces. Escalate disputes to a human. Require both dimensions and compliant execution to pass. Flag critical errors separately and stop the affected acceptance run. Mark missing evidence unknown. Report task quality, knowledge use and measured benefit separately. Keep development cases out of independent acceptance.
