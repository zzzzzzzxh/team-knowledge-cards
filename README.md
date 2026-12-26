# Team Knowledge Cards

[简体中文](README.zh-CN.md) · [Browse cards](knowledge/) · [Offline walkthrough](docs/onboarding.md)

Turn a verified lesson from one engineering conversation into a reference for the next investigation. Each card comes in English and Simplified Chinese and explains when the advice applies, what supports it and how to verify it.

- **[knowledge-distill](skills/knowledge-distill/SKILL.md)** drafts cards from the conversation where you solved a problem.
- **[knowledge-use](skills/knowledge-use/SKILL.md)** finds relevant cards and checks them against your current project to guide the next step.

## Quick start

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
```

One copy serves multiple projects. An agent with local file access can use the skills directly. The paths below are relative to this repository. In a conversation in another project, replace the skill path with the full path to that `SKILL.md` on your machine. You can also [configure your client to call the skills by name](adapters/README.md).

## Example 1 · Distill a conversation into a card

While investigating a SWE task in uni-agent, you and your agent traced image selection in the source code. You found that different mapping rules can put training and evaluation in different task images even when they mount the same sidecar.

Send this in the **original conversation**.

```text
Read skills/knowledge-distill/SKILL.md. Draft a separate card in English and Simplified Chinese for each verified lesson in this conversation. Include when it applies, the evidence and how to verify it. Show me the drafts first.
```

**Example card** · [Resolve the task image before testing a mounted tool](knowledge/sandbox/resolve-sidecar-task-image.md)

> **When it applies**  A SWE task runs in a non-local sandbox with image mounts. The task and tool images are configured separately.
>
> **Evidence**  [`image_map` applies to the task image](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/docs/source/concepts/sandbox.md#L52-L69). The [first matching rule](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/uni_agent/sandbox/base.py#L204-L214) wins.
>
> **How to verify**  Check which task image actually started for each run, then perform the same tool operation in both environments.

Review the drafts and destination before approving a save. Keep internal material in an authorized private library.

## Example 2 · Use the card on a new task

A few days later, another developer encounters a startup failure. They have neither the original conversation nor the card name. They ask in their **current project conversation**.

```text
Read skills/knowledge-use/SKILL.md and check the team knowledge cards. In uni-agent, training and evaluation mount the same sidecar. Training works but evaluation fails at startup. What should I check first? Cite your source and tell me what evidence is missing.
```

**Example answer**

> Compare the task images that actually started. The [task image mapping card](knowledge/sandbox/resolve-sidecar-task-image.md) explains why the same sidecar can run in different environments.
>
> Share one sandbox startup record from each run and the first error from evaluation. If the images differ, reproduce the failing tool command in the evaluation image. If the images match, compare mount paths and startup commands. The available evidence leaves the root cause open.

[Usage and troubleshooting](docs/usage.md) · [Sample sources](docs/sources.md) · [Contributing](CONTRIBUTING.md) · [Design](docs/design.md) · [Evaluation](evals/README.md)
