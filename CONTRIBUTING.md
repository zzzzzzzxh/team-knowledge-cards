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

1. Search by action and component. Choose a stable verb-object ID. Use `knowledge/<topic>/<id>.md` and `<id>.zh-CN.md` with the same ID, facts, literal values and limits. Group topics by validated use, without a fixed project taxonomy. For new names, each topic segment, ID and domain uses ASCII lowercase letters and digits, with single hyphens between words (for example, `runtime/sidecar-tools`). Windows device names are reserved. The ID is library-wide; the two filenames use that ID exactly. Keep an existing ID or domain that uses the older lowercase underscore/hyphen syntax. Older topic paths remain readable by the basic check and lookup. For strict review, move both files together to a canonical topic and update their incoming relative links. Preserve the ID and review the resulting paths before saving.
2. Create a pair only when a verified observation changes a decision. A repeated use can add a new dated observation if it extends confidence or scope. Do not duplicate a prior rule or convert a successful build into a claim about execution.
3. Cite an observation date and a full revision, file and lines for every decisive fact. Check the file at that revision and whether it is on the claimed branch. Use exact selectors for independently verified variants. Explicitly name expiration triggers, contrary observations and the smallest check that resolves uncertainty. A shared decision key can flag competing values. It cannot resolve them.
4. Show both drafts or paired diffs. The developer may revise, approve selected items or skip. Recheck the preview token before an approved save. This guards against stale review, not concurrent writes. Never commit or share from a draft action. Get a separate review covering language parity, privacy, applicability and the evidence for each claim.
5. Include one counterexample and the verification result in the review. Changes affecting acceptance or recurring failure should also propose a **separate** regression. Keep private prompts and verdicts outside this tree. Only independently approved synthetic demonstrations belong in repository tests. Track code dependencies when meaningful. A changed dependency triggers review, not automatic rewriting of a frozen case.

## Before requesting review

```sh
python -IB -X utf8 tools/knowledge.py check --review --grounded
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
