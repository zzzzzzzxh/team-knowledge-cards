# Team Knowledge Cards

[简体中文](README.zh-CN.md) · [Browse cards](knowledge/) · [Offline walkthrough](docs/onboarding.md)

Turn a solution you verified in a development conversation into a Markdown card in English and Simplified Chinese. When a similar problem comes up, developers and agents can see the evidence, when the solution applies and what to check again.

| What do you want to do? | Skill | Where to use it |
| --- | --- | --- |
| Check a proposed change against past experience | [knowledge-use](skills/knowledge-use/SKILL.md) | The project conversation where you need a decision |
| Capture what solved a problem | [knowledge-distill](skills/knowledge-distill/SKILL.md) | The original conversation with the attempts and results |

## Get started

Open a terminal where you keep your development tools and download the library. If you already have a local copy, open it directly. All your projects can share it.

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
cd team-knowledge-cards
```

Open the `team-knowledge-cards` folder in Codex, Claude Code or DSH. If your agent can read local files, you can send these prompts without registering the skills first.

### 1. Review a configuration change

Suppose a task already uses Python and a tool you want to integrate ships its own interpreter. You want both to work.

```text
Read skills/knowledge-use/SKILL.md. My task runs python by name. Can I use executable_paths to point python at the tool's bundled interpreter? Cite the relevant card and tell me what to check first and how to test the change.
```

Compare the answer with the [interpreter collision card](knowledge/sandbox/avoid-overriding-task-python.md). First find out which interpreter the task uses. Mapping the same name could replace it. If the task needs the existing Python, keep that command intact, run the tool with its own interpreter by full path, then test both the task and the tool.

### 2. Turn an investigation into a card

Start a new conversation in the same folder. Use the [sample notes](examples/observations.md) to try distillation.

```text
Read skills/knowledge-distill/SKILL.md and extract reusable lessons from examples/observations.md. Check for duplicates first. Show me a bilingual draft or proposed edits to an existing card without writing any files.
```

The notes cover the same problem as the card above. If the card already covers the evidence, the agent should recommend reusing it. The notes contain no execution results, so the draft should leave runtime success unverified.

## Use the skills in your own project

Stay in your project conversation. Replace the relative path in the prompt with the **full path** to the corresponding `SKILL.md` and ask your own question. To use the skills by name across projects, see [client setup](adapters/README.md).

When you solve a problem, return to the conversation that contains the evidence. Copy the full path to [the distillation guide](skills/knowledge-distill/SKILL.md) into this prompt.

```text
Read <full path to knowledge-distill/SKILL.md>. Draft a bilingual card for each verified solution in this conversation. Include when it applies, how to test it and what would invalidate it. Show me the drafts before saving.
```

Check the sources and destination before approving a save. Keep internal material in an authorized private location. Exclude raw conversations, credentials and personal information from public cards.

[Usage and troubleshooting](docs/usage.md) · [Sample sources](docs/sources.md) · [Contributing](CONTRIBUTING.md) · [Design](docs/design.md) · [Evaluation](evals/README.md)
