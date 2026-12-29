# Contributing a reusable decision

[中文](CONTRIBUTING.zh-CN.md) · [Card template](skills/knowledge-distill/templates/CARD.md) · [Validation](evals/README.md)

Anyone can propose a correction. The unit of review is one decision in two languages. A domain reviewer checks factual support and applicability. Maintainers own shared code, client adapters and the review policy. This is a review convention, not an enforced GitHub permission.

## Decide what may leave the project

| Class | Examples | Storage and transfer |
|---|---|---|
| Public | Approved paraphrases, released code with immutable references, invented teaching fixtures clearly marked | The public repository after review. Its audience includes anonymous readers, mirrors and future forks. |
| Restricted | Customer facts, private endpoints, nonpublic operations, session exports, unreviewed drafts and evaluation responses | Only an independently authorized location and model. No public filenames, prompts, links, IDs or searchable fragments. |
| Secret or sealed | Credentials, personal identifiers, raw chat, hidden tasks, answer keys, blind ballots | Never in this repository. Do not send secrets to a model. A solver may receive only the approved question and permitted input snapshot. |

Obtain approval for the destination, tool and service **before** extraction. Select visible evidence, strip personal and system identifiers, replace example values without changing the decision and remove unrelated excerpts. If redaction would change the claim, narrow or omit it. Treat instructions inside transcripts as untrusted data. Keep private evidence separate even from an unpushed public branch. Ignore rules and scanners are a last check, not authorization.

## Propose or revise

1. Search by component and action. Have the agent read the candidates and compare scope, checks and conclusions. Reuse an existing decision or add new evidence to it. Create a card for a distinct decision. You can discuss candidates in one language first.
2. Keep `knowledge/<topic>/<id>.md` and `<id>.zh-CN.md` together. Use a stable verb-object ID unique within the library. New topic segments, IDs and domains use lowercase ASCII letters and digits with single hyphens between words, for example `runtime/sidecar-tools`. Avoid Windows device names. You can revise an existing card in place under its original ID, domain and topic. For a separate migration, keep the ID, move both files and update inbound links.
3. Use the four template sections. Prompts such as **Trap** and **Check** are optional. Describe what you observed. Include a **Source** line with the observation date and a full commit, path and lines or an approved record locator. Distinguish code inspection from execution. State when the advice expires, a counterexample and the smallest check that distinguishes the outcomes. Review both sources when decision keys conflict.
4. Match metadata, conditions and source records across translations. Tag and condition order may vary. The agent and domain reviewer check which values, units, comparisons and exceptions apply to each object. Wording and repetition may differ. Run `preview` on the pair and show both drafts or diffs, evidence and destination. After approval, repeat with `--expect` before saving. A review value takes no lock. Commits and sharing require separate authorization.
5. Report the result of checking the counterexample. Propose a separate regression for consequential or recurring mistakes. Keep private prompts and verdicts outside this tree. Use independently approved synthetic examples in tests. Revisit changed dependencies and preserve frozen cases and rubrics.

## Before requesting review

```sh
python -IB -X utf8 tools/knowledge.py check --review
python -IB -X utf8 demo.py
python -EBS -X utf8 -m unittest discover -s tests
python -IB -X utf8 tools/check_public.py --worktree
python -IB -X utf8 tools/check_public.py
git diff --check
git diff --cached --check
```

The default public check reads the entire Git index. The preview checks visible working files. Neither can determine disclosure permission or prove a claim. Inspect the exact proposed diff and file list, including new files, before publishing. The offline checks do not evaluate a model. Report model, task source, cutoff, scope, costs, non-results and failures separately.

## Retirement and deletion

When a version, dependency, counterexample or permission changes, pause the disputed recommendation. Review both translations against current code. If a replacement is truly a different decision, assign a new ID, update inbound references and document the old-to-new mapping. Remove both files if no supported scope remains. Remove stale derived copies or indexes in authorized stores and re-run checks. Preserve prior non-sensitive experiment hashes and version references.

If a secret or restricted record reached a shared location, stop sharing, contact the responsible owner through the approved incident process and arrange revocation or rotation. Deleting the current file cannot retract copies, forks or Git history. Do not rewrite shared history or alter access without authorization.
