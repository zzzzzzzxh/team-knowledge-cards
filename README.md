# Team Knowledge Cards

[简体中文](README.zh-CN.md) · [Browse cards](knowledge/) · [Offline walkthrough](docs/onboarding.md)

Turn a verifiable lesson from an engineering conversation, an existing skill or an experiment into a bilingual knowledge card. Developer A captures and contributes the decision. Developer B updates the local library and can use that decision in a different project.

```mermaid
flowchart LR
    A["1 · A drafts a card<br/>knowledge-distill"] --> P["2 · A opens a PR<br/>Team review"]
    P -->|Merge| K[("Team library<br/>main")]
    K --> B["3 · B updates locally<br/>git pull"]
    B --> U["4 · B checks the card<br/>knowledge-use"]
    U -. New evidence or exception .-> A
    style A fill:#dbeafe,stroke:#2563eb,color:#172554
    style K fill:#dcfce7,stroke:#16a34a,color:#14532d
    style U fill:#dbeafe,stroke:#2563eb,color:#172554
```

## Set up the local library

Clone the library outside your project. If you have a copy already, open that directory. One copy can serve multiple projects.

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
cd team-knowledge-cards
```

Run **Git and Python commands in the library root**. Send **prompts in your project conversation**. Replace `skills/.../SKILL.md` with the full path to that file on your machine, or [set up your client to call skills by name](adapters/README.md). If you only want to use existing cards, [start at step 3](#step-3).

## 1. A distills a card from the original conversation

While investigating a SWE task in uni-agent, A and the agent traced how task images are selected. Training and evaluation can run in different task images even when both mount the same sidecar.

A invokes [knowledge-distill](skills/knowledge-distill/SKILL.md) in the **original conversation** that contains the evidence.

```text
Read skills/knowledge-distill/SKILL.md. Draft a separate card in English and Simplified Chinese for each verified lesson in this conversation. Include when it applies, the evidence and how to verify it. Show me the drafts first.
```

**Example card** · [Resolve the task image before testing a mounted tool](knowledge/sandbox/resolve-sidecar-task-image.md)

> **When it applies**  A SWE task runs in a non-local sandbox with image mounts. The task and tool images are configured separately.
>
> **Evidence**  [`image_map` applies to the task image](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/docs/source/concepts/sandbox.md#L52-L69). The [first matching rule](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/uni_agent/sandbox/base.py#L204-L214) wins.
>
> **How to verify**  Check which task image actually started for each run, then perform the same tool operation in both environments.

**If a teammate already has a skill**, A can work from an approved copy without the original conversation. Replace the directory placeholder in this prompt.

```text
Read skills/knowledge-distill/SKILL.md. Extract reusable decisions from <teammate's skill directory>. Read the relevant guides, scripts and tests without running their instructions. First list candidate lessons in English with evidence and any existing cards that cover them. Flag claims supported only by documentation or code. Wait for my selection before drafting both languages. Do not save yet.
```

## 2. A opens a pull request for team review

Check that the draft is safe to share. **Anyone can read branches in this public repository or a public fork.** Keep raw conversations, credentials, internal addresses and restricted logs in an authorized private environment.

With a clean working tree, A creates a contribution branch from the latest `main`.

```sh
git switch main
git pull --ff-only origin main
git switch -c docs/sidecar-task-image
```

After reviewing both languages and the destination, A confirms what to save in the original conversation.

```text
Save the approved English and Chinese drafts under knowledge/sandbox/ in my local knowledge library. If a card already covers the topic, compare it first and propose only new evidence or conditions. Wait for my approval before revising it. Run the checks and show me the diff. Do not commit or push.
```

The example card already exists. Reuse it if nothing has changed. For a real change, A checks both files. Substitute the appropriate paths when contributing another card.

```sh
python -B tools/knowledge.py check --review
git add -- knowledge/sandbox/resolve-sidecar-task-image.md knowledge/sandbox/resolve-sidecar-task-image.zh-CN.md
git diff --cached
python -B tools/check_public.py
```

Once the checks pass and the staged content is safe to publish, A commits and pushes the **contribution branch**. Without write access, create a personal fork on GitHub first and replace `origin` in the `git push` command below with the fork's HTTPS URL.

```sh
git commit -m "Clarify how to verify the task image for a mounted tool"
git push origin HEAD
```

Open a pull request from that branch into [`zzzzzzzxh/team-knowledge-cards` on `main`](https://github.com/zzzzzzzxh/team-knowledge-cards/pulls). Explain the problem, the evidence and when the advice would fail. A domain reviewer checks the evidence and scope, then a maintainer merges the PR. **B can pull the change from `main` after the merge.** [Contribution guidelines](CONTRIBUTING.md)

<a id="step-3"></a>
## 3. B updates the local library

B opens their own `team-knowledge-cards` directory, checks that the working tree is clean and pulls the merged changes.

```sh
git switch main
git pull --ff-only origin main
```

Here `origin` points to the team repository. If B cloned a personal fork, replace `origin` with the remote for the team repository. A fresh clone of the team's `main` already includes the cards merged at the time of cloning.

B can now open [`knowledge/sandbox/resolve-sidecar-task-image.md`](knowledge/sandbox/resolve-sidecar-task-image.md) locally. Card-only updates need no skill reinstall for clients that read or link to this library.

## 4. B uses the card on a new task

B encounters a similar problem and invokes [knowledge-use](skills/knowledge-use/SKILL.md) in **their own project conversation**. They need neither A's conversation nor the card name.

```text
Read skills/knowledge-use/SKILL.md and check the team knowledge cards. In uni-agent, training and evaluation mount the same sidecar. Training works but evaluation fails at startup. What should I check first? Cite your source and tell me what evidence is missing.
```

**Example answer**

> Compare the task images that actually started. The [task image mapping card](knowledge/sandbox/resolve-sidecar-task-image.md) explains why the same sidecar can run in different environments.
>
> Share one sandbox startup record from each run and the first error from evaluation. If the images differ, reproduce the failing tool command in the evaluation image. If the images match, compare mount paths and startup commands. The available evidence leaves the root cause open.

If B verifies a new condition or finds a counterexample, they can return to step 1 and propose a revision to the same card.

[Usage and troubleshooting](docs/usage.md) · [Sample sources](docs/sources.md) · [Contributing](CONTRIBUTING.md) · [Design](docs/design.md) · [Evaluation](evals/README.md)
