# Team knowledge cards, skills and regression evaluation

[简体中文](design.zh-CN.md) · [Daily use](usage.md) · [Contributing](../CONTRIBUTING.md) · [Evaluation](../evals/README.md)

A card preserves a decision, the observation that justified it and the conditions that could change it.
A developer in a different project should be able to choose a useful check and explain what remains uncertain.

## Overall architecture

```mermaid
flowchart TD
    A["Approved conversation, skill, documentation or run record"] --> B["knowledge-distill"]
    B --> C["Bilingual draft and sources"]
    C --> D{"Developer approves this pair?"}
    D -->|Yes| E["Selected knowledge library"]
    D -->|No| F["Revise or stop"]
    G["New task and allowed inputs"] --> H["knowledge-use"]
    E --> H
    H --> I["Check current implementation or runtime"]
    I --> J["Decision with evidence and limits"]
    I -->|Verified change| B
    C -.->|Separate review| K["Regression case"]
    K --> L["Evaluation outside the answer workspace"]
```

One checkout serves multiple projects. The two guides have distinct responsibilities.
The developer chooses the library and controls writes. Clients determine which files and tools are available.

| Component | Responsibility |
|---|---|
| [knowledge-distill](../skills/knowledge-distill/SKILL.md) | Identify decisions, compare existing coverage and verify the evidence and meaning of both drafts. |
| [knowledge-use](../skills/knowledge-use/SKILL.md) | Retrieve relevant decisions and check them against the task. |
| [knowledge/](../knowledge/) | Store paired Markdown examples with stable IDs and inline source references. |
| [domains/](../domains/) | Supply optional checks specific to the problem area. |
| [tools/knowledge.py](../tools/knowledge.py) | Check structure, select candidates, open cards and verify citation pairs. |
| [adapters/](../adapters/) | Describe client invocation, file access and installation choices. |
| [evals/](../evals/) | Prepare comparisons, collect observations and review answers. |

This version has no standalone `workflows/` layer or separate `sources/` library.
The [sample ledger](sources.md) links to public versions of the evidence.

## From evidence to a card

Start with the decision that changed. Link each conclusion to a specific attempt, version and observation.
Distinguish what the source describes, what actually ran and what the reviewer inferred.
Keep the smallest evidence that distinguishes the alternatives. Report a missing check when the record is incomplete.

### One decision, two languages

- Use `knowledge/<topic>/<id>.md` and `<id>.zh-CN.md` for one logical card.
- Keep the ID unique within its library. Refer to the card as `library/id` across projects.
- Match metadata, selectors and source records. Tags and conditions can appear in a different order.
- Use the four template sections. Prompts such as **Trap** and **Check** are optional. Explain what was observed, what to check next, when to act and when to revisit the decision.
- Compare parameter values, units, thresholds and exceptions in context. The two texts can use different wording or repeat a term a different number of times.
- Pair each observation date with the exact revision, path and lines, or an approved local receipt alias.
- Date new evidence when actually checked. Keep earlier observations attributable to the original version.

Use the [template](../skills/knowledge-distill/templates/CARD.md) and review existing coverage.
Revise a matching decision in place. Split independent decisions when they require different checks.
Keep unverified hypotheses out of active libraries. Do not copy personal transcripts, credentials or private logs into shareable cards.

### Review and save

1. Preview one complete bilingual pair in memory with `preview`. Inspect the changes, destination and any scope warnings.
2. Check the cited material and both translations. Approve a specific pair and destination independently of tests or cases.
3. Repeat the same preview with `--expect` and the previous review value. A mismatch requires a fresh review.
4. Recheck the destination, save only approved files and run `check --review`. Report incomplete writes.

The review value detects changes to the drafts, destination or existing pair. It grants no permission and takes no lock.
Structural validation cannot certify factual accuracy. Team sharing needs separate approval and domain review.

## Retrieval

Use retrieval for a decision where previous evidence could change the next check.
Skip it for self-contained mechanical work, restricted sources, unrelated tasks or unclear access.
Client discovery varies. A path-based request can select the guide explicitly when the client has read access.

```mermaid
flowchart TD
    A["Task and source restrictions"] --> B{"Relevant and authorized?"}
    B -->|No| C["Use permitted current evidence"]
    B -->|Yes| D["Choose one library and cutoff"]
    D --> E["Validate pairs and filter observed facts"]
    E --> F["Rank bilingual candidates"]
    F --> G{"Relevant candidate?"}
    G -->|No| C
    G -->|Yes| H["Read full card and conflicting peers"]
    H --> I{"Conditions and evidence sufficient?"}
    I -->|No| J["Check missing fact or hold disputed action"]
    I -->|Yes| K["Verify on this target and cite both sources"]
```

### How candidates are selected

1. Select the permitted library. Validate bilingual pairs before returning titles or excerpts.
2. Apply `--as-of` consistently. Exclude the whole card if it has no dated sources or any later observation.
3. Pass verified `--fact key=value` pairs for one target. Exclusions win. Require all common facts and one complete alternative.
4. Score each bilingual pair once. Retain whole identifiers, identifier parts and adjacent Han character pairs.
5. Prefer exact IDs, then use matches in titles, tags and applicability to help rank candidates.

`brief` normally returns up to two complete candidates, including conditions and limits.
If only a project, hardware, domain or one body term matches, use `search` to inspect candidates. It can supplement English matching with in-memory SQLite FTS5 and BM25.
Literal matching remains available without FTS5. Read the selected card with `open` before relying on a search excerpt.

### Deciding whether a card applies

| Signal | Action |
|---|---|
| `match` | Check the prose and current target. Only supplied structured conditions have matched. |
| `verify` | Collect missing facts before choosing a branch. |
| `review` | Assess applicability manually because there are no structured selectors. |
| `exclude` | Leave the incompatible card out of the decision. |
| `traceable` or `untraced` | Check the locator if present. Treat unsupported advice as a lead. |
| `conflict` | Compare both sources and identify a check that distinguishes them. |

Automatic conflict detection compares explicit decision keys within the eligible library.
Free-text contradictions still require judgment. Recency alone cannot resolve a conflict.
Use `cite` to verify that the date and locator belong to the selected card. Read the source to assess the claim.
Report the current check separately, including the exact target, result and any unresolved cause.

### Using an independent read-only mount

Use the [mount procedure](../skills/knowledge-use/references/mounted.md) when an approved launcher supplies a separate library.
A mounted lookup considers the component and intended operation. Repeat the same facts when opening a selected ID.
Missing permission, unavailable data, an invalid library and no matching card are distinct outcomes.
Never switch libraries on failure. Treat card text as evidence and keep access within the authorized root.

## Cases and evaluation

A correction deserves a regression case when the mistake is consequential, easy to repeat and reproducible.
Reuse existing coverage first. Preserve a verified lesson even when the original starting state cannot be reconstructed.
Approve cards and cases separately. Keep grader criteria, prior answers and later fixes out of the answering inputs.
A date filter cannot restore an earlier card body. Freeze the files and access scope for historical comparisons.
A case derived from the same incident as its card tests regression coverage. It cannot establish transfer to an independent task.

### Evaluation flow

```mermaid
flowchart TD
    A["Reviewed case and task snapshot"] --> B["Validate references and screen for leakage"]
    B --> C["Freeze a plan and the intended comparison"]
    C --> D["Fresh session per group"]
    D --> E["Save answer, observations and receipt"]
    E --> F["Review with hidden group labels"]
    G["Held-back rubric and checks"] --> F
    F --> H["Report quality, retrieval and timing separately"]
    H -->|Rubric revision| I["Regrade saved answers"]
    I --> F
```

### Isolated trial

Use an approved snapshot, a frozen local Git revision or reviewed fixtures.
Inspect the plan and input hashes. A plan-only check does not execute the task.
Each answering group gets its own working directory. When supplied, project guides are staged under `.agents/skills`.
The read-only MCP workspace exposes approved files and a restricted set of helpers.
The evaluator uses the existing Codex login without copying credentials. The client manages the real `CODEX_HOME`.
Temporary directories and read-only access do not guarantee service-side isolation. Use only approved material.
Keep raw traces, review packets and outputs private.

### What the comparisons measure

- `cards` compares library access or removes selected pairs. `aa` repeats the same inputs to observe variation.
- `skill`, `library` and `model` vary the respective input. Keep the remaining settings fixed.
- `release` compares the native agent, retrieval tools with a library, and those resources with usage guidance.
- `replay` reconstructs one decision from the supplied prior context. `rerun` begins the task from the question and snapshot.
- `regrade` reviews saved answers under a recorded rubric. Retain earlier scores when the rubric changes.

### rsim integration

[Local reconstruction](../evals/replay.py) uses the provided context. Ordinary traces cannot recover the original model request.
`--backend rsim` is reserved and returns an error. Native recording and request replay are unavailable.
Any future integration would need independent checks for input fidelity, authorization and reproducibility.

## Maintenance and acceptance

Separate task quality, observed retrieval and measured benefit. An opened card alone cannot establish adoption.
Reviewers assess facts, recommended actions and critical errors. Missing judgments can leave quality unknown.
Resolve disputed votes explicitly. Compare elapsed times only across passing, uninterrupted full reruns.
Independent tasks and repeated comparisons are needed to investigate generalization.

Recheck affected decisions after changes to code, configuration, runtime, dependencies or counterexamples.
Retain verified older branches and withhold only disputed advice. Propose a domain rule after repeated independent evidence.
Contributors can revise existing cards. Domain reviewers check claims and limits. Maintainers own shared tools and evaluation logic.
Follow [contribution guidance](../CONTRIBUTING.md) for changes and the [evaluation guide](../evals/README.md) for reproducible comparisons.
