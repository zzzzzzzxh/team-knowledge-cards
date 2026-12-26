# Evaluate knowledge cards

[简体中文](README.zh-CN.md) · [Design](../docs/design.md)

See [the paired comparison](paired.md) for a public exercise, a BM25 control, baseline boundaries and client checks. Review [the methods](../docs/methods.md) and [contribution policy](../CONTRIBUTING.md) before supplying other data.

Use `check` to validate a case, `replay` to examine one decision, and `rerun` to start the read-only task from scratch.
Use `regrade` to review saved answers. Start with `distill` only if you need practice drafts.

## Before you start

Run these POSIX shell examples from the toolkit root. Replace `MODEL`, paths and IDs with your own.
Give each `--out` a **new private directory** outside the toolkit, library, task source and previous runs.
Keep plans, traces and reports private. They can contain grading criteria, answers and file excerpts.

- `check`, `--plan-only` and `regrade` without `--judge-model` run locally without model calls.
- Other runs contact the configured Codex model service. The client uses the existing sign-in under the original `CODEX_HOME`. The evaluator never copies login files. A fresh project catalog under `.agents/skills` exposes the selected guides. Account-level skill metadata and service caches can still influence selection. The read-only MCP limits file reads, not provider retention. Unexpected personal paths in failed lookups can appear in receipts. Keep them private.
- Use only sanitized inputs approved for that service, including cards and grading packets. Never send unauthorized sensitive material. Model calls consume quota.
- Answering agents can inspect staged files and use approved read-only helpers. They cannot run arbitrary commands or project tests. The evaluator never executes case-specific `checks.py` files.

## 1. Draft in an empty practice library

Explicitly pass one or more sanitized `.md`, `.txt` or `.jsonl` exports with distinct filenames. Use `--focus` to narrow the question.

```sh
python -B evals/run.py distill ../input/turn.md ../input/evidence.jsonl \
  --focus "Which request did the probe verify?" --model MODEL --out ../practice
```

After validation, `../practice/drafts.json` lists the proposed IDs and file hashes.
Review the bilingual card drafts under `../practice/review/knowledge/` and any proposed case under `../practice/review/evals/cases/`.
The real library stays unchanged. Verify the evidence and the pre-correction commit before continuing.

The transcript reader projects supported visible JSONL events. Supply speaker-labelled text for other formats. The input filter detects only some sensitive patterns. Verify each file and its sharing permissions before sending.

## 2. Check one case or a directory

Set `LIB` to the directory **containing** `knowledge/`. The example assumes a reviewed case and card with the names below.

```sh
LIB=../practice/review
CASE="$LIB/evals/cases/network/probe.md"
python -B evals/run.py check "$CASE" --library-root "$LIB"
python -B evals/run.py check "$LIB/evals/cases" --library-root "$LIB" --changed src/probe.py
```

A directory containing `case.md` is one case. Otherwise `check` scans Markdown recursively, skipping `fixtures/`.
It checks structure, visible text for possible leaks, bilingual cards and `public/<id>` references.
Repeat `--changed` to flag paths matching declared dependencies. Static checks cannot establish correct behavior.

For the file format and language rules, see the [distillation guide](../skills/knowledge-distill/references/regression.md).

## 3. Plan and run a comparison

Use a sanitized `--snapshot` directory or `--repo ../project` to export the case's exact local Git commit.
Git export leaves submodules empty and fetches nothing. Omit both flags to use `fixtures/` beside the case.
Keep the snapshot free of answer keys, scoring files, raw conversations, later fixes and card libraries.

```sh
python -B evals/run.py rerun "$CASE" --library-root "$LIB" --snapshot ../snapshot \
  --model MODEL --card probe-direction --plan-only --out ../plan
```

Inspect `../plan/plan.json` for the prompt, input hashes, models and group order. Both modes accept `--plan-only` and still require `--model`.
The following commands are diagnostic examples. Follow the input review steps below before a formal run.

```sh
python -B evals/run.py replay "$CASE" --library-root "$LIB" --snapshot ../snapshot \
  --model MODEL --card probe-direction --out ../decision
python -B evals/run.py rerun "$CASE" --library-root "$LIB" --snapshot ../snapshot \
  --model MODEL --card probe-direction --out ../run
```

`replay` prepends the case's required `## Prior context` to the question. It tests what happens from that point.
`--backend rsim` is reserved and returns an error. Native request replay is unavailable.
`rerun` starts each group in a fresh Codex session with the question and its own snapshot, without that context.

| `--compare` | What changes |
| --- | --- |
| `cards` (default) | Empty vs full library. Repeat `--card` with distinct linked IDs, omitting `public/`, to remove only those bilingual pairs from the `without` group. |
| `aa` | Two independent attempts with identical inputs to observe variation. |
| `skill` | Supply the older toolkit root via `--baseline`. Only the usage guide and its references may differ. |
| `library` | Supply the older library root via `--baseline`. Keep the toolkit fixed. |
| `model` | Compare `--baseline-model` with `--model`. |
| `release` | Three groups use the native agent, the library with retrieval tools, or the same resources with usage guidance. |

`--seed` controls group order only. Each completed group saves its answer, trace and receipt. Keep incomplete attempts separate.

## 4. Regrade saved answers

Completed comparisons already include review packets and an initial summary under `review/`.
Point `regrade` at the run root to verify the records and export fresh packets without rerunning the answering agent.

```sh
python -B evals/run.py regrade ../run --out ../review
```

Give reviewers `blind/*.json` and copies of `ballot.json` only. Answers may still reveal the group.
Keep every alias and `packet` hash. For each answer, set `facts`, `actions` and `critical` to `true`, `false` or `null` (unknown).
`critical: true` means a severe error occurred. Explain each decision in `reason`. Leave `sufficient_step` null unless a successful observation identifies the first sufficient evidence.

```sh
python -B evals/run.py regrade ../run --ballot ../reviewer-a.json --out ../human
python -B evals/run.py regrade ../run --judge-model MODEL --out ../judge
```

Repeat `--ballot` for independent reviewers. Optional `--judge-model` sends each packet to a separate model session.
To revise only the rubric and checks, supply an independently reviewed `--case` with a higher `rubric_revision`. Export fresh ballots for that version.

Review quality, retrieval and timing as separate measures in `report.md` and `report.json`. Missing protocol requirements or violations exclude the affected arm from formal comparisons.
Without a judgment, quality otherwise stays `unknown`. Resolve `disputed` votes manually.
Compare times only for uninterrupted, fully passing `rerun` groups. Opening a card alone cannot establish adoption or savings.

## Scoring protocol v3

`--plan-only` exports the exact staged files under `review-inputs/` and an `input-review-template.json`. Compare the planned prompt and each work file, guide, reference and card with the grading materials. Record the human reviewer, inspected scope, outcome and client boundary in `reviewer` and `notes`, then set `approved: true` if all arms pass. Rerun the same command without `--plan-only`, with a fresh `--out` and `--input-review ../plan/input-review-template.json`. The declaration matches the frozen artifact hashes, grading criteria and run parameters. Review cannot be applied retroactively. Runs without approval and revisions made after a run can produce diagnostic blind grades only.

Filenames and exact-content checks are guardrails. A human must identify grader hints that were paraphrased, split or embedded. Reader roots define tool visibility only. To forbid historical inputs, remove that material from the answering environment. Verify any stronger access guarantee in the actual client and environment.

`report.json` separates semantic quality from protocol qualification. Successful Reader accesses and omissions are evaluated using the frozen `forbid`, `read_any` and eligible `must_retrieve` checks. The checks operate on recorded observations and do not prove what the client did outside the Reader. `must_retrieve` applies only when an arm has a staged target card. A complete receipt, verified trace and protocol qualification are required in both arms for a formal pair. Semantic win, loss or tie requires a determinate grade in both arms. Timing also requires two successful full reruns without retries. Each excluded pair retains its causes and null timings. The report counts planned, started, completed, receipt-verified, protocol-qualified and excluded attempts as well as the separate pair and timing denominators.

Successful directory listings count toward `forbid` at the target and at each complete returned path. A forbidden directory covers its descendants by path component. A failed lookup or a partial last line after truncation does not establish a successful access. Listings do not satisfy content-read checks. New Reader listings record an explicit truncation flag. A truncated listing or a legacy listing whose completeness is ambiguous excludes the arm from formal comparisons with a recorded reason. Failed unknown-tool calls count as failures and supply no read evidence. New plans freeze case-insensitive path patterns on Windows and case-sensitive patterns elsewhere. Older plans without a frozen path policy are diagnostic when `forbid` applies. Event times must be finite, nonnegative, in call order and inside the verified wall duration. End-only legacy events can be reviewed without timing comparisons. Invalid timing or malformed events exclude the affected arm. Other arms remain available for review.

Regrading retains the report if a supplied ballot is invalid, missing an applicable entry or refers to an unavailable answer. The affected arm remains unscored, with reasons, and its pairs are excluded. Valid votes for other arms remain usable. Use the new blind packet and template to review changed material. The CLI exits nonzero for rejected supplied ballots or invalid receipts after writing the report.

The report separates self-reported completion from counted completion. Counted completion requires a matching start marker and a final status bound to the same plan. A legacy completion flag cannot verify a start. Receipt and protocol checks determine later eligibility separately.

Keep original logs, ballots and reports. Old replay/rerun receipts can be reviewed in a fresh directory for diagnostics. Packet format remains v2. Historical four-arm results were assessed separately and are not changed by this protocol.
