# Team Knowledge Cards

[简体中文](README.zh-CN.md) · [Design and retrieval](docs/design.md#retrieval)

Capture what worked in one development task and check whether it applies to the next.

## Quick start without installation

Run this command from **the root of your development project**. Stay in the original project conversation and paste one of the prompts below.

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
```

The clone creates a separate `team-knowledge-cards/` directory. Keep it out of your project's commits. A fresh clone has no cards, so start by drafting one.

## Example 1 · Distill a lesson

Send this in the conversation where you solved the problem.

```text
Read ./team-knowledge-cards/skills/knowledge-distill/SKILL.md and turn verified lessons from this conversation into knowledge cards. Wait for my approval before saving.
```

For example, a sandbox health check returned 200, but the model request returned 403. The same request succeeded after changing only the test credential to one with inference access. The draft should preserve the comparison and its limits. Other 403 responses can have different causes.

## Example 2 · Use a card

Describe your current problem in another task conversation, then send this prompt.

```text
Read ./team-knowledge-cards/skills/knowledge-use/SKILL.md, find cards that apply to my current task and tell me what to check next.
```

Suppose you only know that the client got HTTP 200 from the sandbox. The saved lesson suggests checking the request from that same sandbox to the model and its response before concluding that model access works.

**Prefer the short names?** Cloning alone does not register these skills. You can add [one line to your project instructions](adapters/README.md#using-short-names).
