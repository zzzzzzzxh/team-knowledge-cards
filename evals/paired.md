# Evaluate both decisions and retrieval

[中文](paired.zh-CN.md) · [Methods](../docs/methods.md) · [Other evaluation commands](README.md)

## Grounding and drafts

```sh
python -B -X utf8 tools/verify_examples.py
python -B -X utf8 tools/verify_examples.py /path/to/uni-agent
python -B -X utf8 tools/knowledge.py cite avoid-overriding-task-python --library public --date 2026-12-26 --locator 'verl-project/uni-agent@02760c3d222366d513845401833caed06be79b47:uni_agent/sandbox/base.py#L397-L417'
```

The first check compares the [ledger](../docs/source-digests.md). The second checks exact Git blob lines without network or checkout. Missing objects leave the source unverified. The third checks a single recorded date and locator for a card. Apply the same `--as-of` cutoff on historical checks. Verify semantic support separately.

Have the reviewer identify decisions, attempts, evidence, omissions, unverified claims, exceptions and invalidation conditions first. Give each version the same approved excerpt without the answers. Only use a model authorized to see the input. All model calls below use the configured service and may incur charges. Use fresh private directories outside the checkout and replace MODEL.

```sh
python -EB -X utf8 evals/run.py distill examples/observations.md --cards-only --model MODEL --out ../draft-01
```

Check the response and paired drafts. Report supported decisions, omissions, invented rules, over-generalization, incorrect citations, translation drift, revisions and review time. Keep parser failures. After review place approved pairs in a separate practice library. Test a new session without the source dialogue.

## Four arms

From the root, run only the first line to freeze. Inspect the plan, input files, cutoff and authorization before the second line. This example runs eight fresh sessions. Point `--previous` at a reviewed prior version to compare guides. With `.` the guide arms are intentionally identical, an A/A check.

```sh
python -EB -X utf8 evals/paired.py --out ../pair-01 --fixture examples/practice/project --work-file proposal.md --task examples/practice/request.md --rubric examples/practice/criteria.md --cutoff 2026-12-26 --previous . --library . --model MODEL --rounds 2 --effort low --timeout 360
python -EB -X utf8 evals/paired.py --out ../pair-01 --execute --input-review ../pair-01/input-review-template.json
```

- `none` has neither library nor guide. `previous` and `current` share the cards, executable helpers, domain references and budgets. Only the use guide and its reference Markdown differ. The previous checkout supplies no executable code.
- `bm25` uses the same question, bilingual documents, ASCII identifiers and adjacent Chinese character pairs. Positive top two results are attached as reference data using k1=1.2 and b=0.75. This adds tokens and bypasses natural selection. Freeze with `--no-bm25-injection` (legacy alias `--restricted`) to suppress only BM25 prompt injection. The skill arms retain their staged libraries. If the task forbids historical material, remove it physically from all answer-side inputs and design arms that can operate without it. A switch or an instruction alone does not enforce access.
- The two rounds reverse order. Four rounds balance positions. The read-only MCP restricts tools. Server caching and account-level skill metadata can still influence decisions. Failed accesses may reveal local paths. Keep all receipts private. Use only plans you have verified.
- Freeze tasks, historical card versions, source, model, rubric and order before testing. Separate incident families and exclude later fixes, project history, labels and judge data. Supply physically sliced cards. Missing or future dates are rejected. Public examples, repeated prompts, reconstructed change descriptions and selected matches cannot measure independent generalization.
- Keep each attempt's prompt, trace, receipt, outcome, answer and manifest. Failed attempts can be incomplete. Blind reviewers to groups and time. Check facts, actions, current evidence and severe errors. Resolve differences using original evidence. Separately score guide discovery, actual reads, adoption, false citations and unauthorized access. Report paired wins, ties, losses, failures, elapsed time, calls, input including cached tokens and output. Do not estimate charges without billing data.

Freeze with one explicit `--work-file` per approved answer-side file relative to `--fixture`. Before the execute command, a human reviewer compares `reviewer/rubric.md` and any other grading materials with the exact prompt, every selected file, every staged guide, reference and card, and the frozen BM25 payload `inputs/bm25.json`. Fill in `reviewer` and `notes` in the input review template, documenting the inspected material, disposition and client boundary. Set `approved` to `true` only if all arms pass review. A matching declaration is recorded in `execution.json`. Machine checks cover recognized filenames and exact rubric fingerprints. Reworded, embedded and split grader hints require human review. The Reader exposes its staged roots, which does not establish same-user filesystem isolation. Independently verify the client boundary.

Without approval, explicitly use `--execute --debug` for diagnostics. Paired plan v3 needs a new directory. Preserve older plans and outcomes and do not resume them with v3. `summary.json` counts planned, started and completed attempts and records failure reasons. Reviewed inputs alone cannot qualify a pair. All trials are excluded from formal comparisons in the runner summary, and protocol qualification is unset pending independent blind grading and protocol adjudication. External reports should record protocol-qualified attempts and compared pairs separately, exclude incomplete and noncompliant pairs with reasons, and report both denominators. Successful listing paths are recorded separately from content reads for external adjudication. Invalid event times leave attempts incomplete and excluded. `paired.py` does not invoke `run.py regrade`. Historical results retain their original protocol.

## Real client validation

Isolate an approved developer environment and record exact versions, launcher, model and access. In a fresh project ask for reusable bilingual decisions from approved observations without naming a skill. Review the drafts, approve a practice copy and give only a business question in a new session. Inspect actual calls, references and the last verified task step. Then test explicit invocation separately.

- Codex can use the commands above. The optional `--with-guidance` changes global instructions and is a separate condition. Preview it first.
- Check `claude --version` and `claude auth status`, then use `claude -p --verbose --output-format stream-json --no-session-persistence --strict-mcp-config --permission-mode dontAsk --tools "Read,Glob,Grep,Skill"` with an approved isolated profile. Supply the task on stdin. Inspect discovery, tool results, model errors and usage. HTTP 401 or missing registration cannot count as success.
- For DSH use the [developer client procedure](../adapters/dsh/runtime.md). With a configured authorized profile, pass the question on stdin to `dsh --profile headless --json`. The target task container is not the developer client.

Record translation-only, restricted-source, missing evidence, contradictory recommendations, stale evidence and swapped citations separately. Stop on authentication failure and keep the run unverified.
