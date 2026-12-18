# Apply uni-agent experience

**Triggers**  uni-agent, sidecar startup, sandbox reachability, concurrency, image acceptance, Gateway, missing trajectory, zero reward, stalled training

Match the current revision, provider and execution mode before applying a card. Choose the row that separates the most plausible explanations. Start with existing records.

Before attributing a failure, separate the **observed stopping point** from its **cause**. For each run, pair its identifier, stage, last successful event, first failure and evidence still missing. A failure in a later diagnostic run is a lead. Attribute it to the original only when a common trace or a controlled comparison establishes the link. Otherwise report the earliest supported failure and the check that would distinguish the remaining explanations.

| Symptom | First check and branch |
|---|---|
| A tool starts in the builder but fails in a task | Read the first actual error. Resolve the task image after configuration mapping and identify the mounted entry point. For missing files check the mount and interpreter. For loader or architecture errors trace whether the binary was compiled, copied or downloaded before changing the builder. |
| A service probe succeeded but a model call failed | Map caller, endpoint, operation and sandbox. A client reaching a forwarded health endpoint covers that path only. Find a request and response originating from the same sandbox to test the other direction. |
| More requests did not increase throughput | Compare queue wait, create intervals and failure counts within the same batch. Use interval overlap to assess simultaneous work. With submission totals alone, leave capacity open. |
| A delivered tag has a passing score | Compare the receiving image ID with the ID used by the scored test. Accept only the matching scope. On mismatch, check the test-to-image record before proposing a rerun. |
| A session ended but the trace or reward is missing | Match the attempt and session across worker logs, Gateway finalization and persistence. Check whether grading ran and returned a result. For a training claim, verify the applicable transfer, replay or consumption record and a completed update. Mark missing stages unknown. |

When a card conflicts with current evidence, explain the difference and record which check changed. Only hand supported changes to distillation at a milestone. A lookup alone leaves files untouched.
