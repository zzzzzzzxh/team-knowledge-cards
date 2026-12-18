# Team knowledge library and two-skill design

**A decision verified during one engineering task should be discoverable and checkable by another developer, project or agent.** Developers contribute knowledge cards. The team maintains two shared skills. New projects require no advance registration or fixed directory structure.

[简体中文](design.zh-CN.md) · [Distill](../skills/knowledge-distill/SKILL.md) · [Use](../skills/knowledge-use/SKILL.md) · [Clients](../adapters/README.md)

**Pilot.** Installation and explicit invocation have been checked in isolated profiles. Automatic use in real projects, cross-client handoff and independent benefit still require acceptance. An empty library is valid. Create topic folders only on the first approved save.

[Quick start](../README.md)

## Retrieval

Consider a tool that stopped working after a migration. A job ID identifies one run. The component and an operation such as “locate the actual execution environment” may reveal a useful decision from another project.

```mermaid
flowchart TD
    Q["Developer asks for help"] --> T{"Did knowledge-use activate?"}
    T -->|No| X["Continue using current evidence"]
    T -->|Yes| A{"Read access to the chosen library?"}
    A -->|Denied or unavailable| X
    A -->|Registered library or approved mount| K["Extract search terms from the task"]
    K --> I["Optional exact name or error"]
    K --> C["Stable component"]
    K --> O["Operation and object"]
    I --> S["Search both languages, deduplicate by card ID and rank"]
    C --> S
    O --> S
    S --> R{"Any relevant titles?"}
    R -->|No| F["Broaden the component or try a synonym once"]
    F -->|Retry| S
    R -->|Still no match| X
    R -->|Yes| P["Agent chooses an ID and reads the card"]
    P --> V{"Do the target, version and exceptions fit?"}
    V -->|No| X
    V -->|Missing evidence| H["Check one distinguishing condition"]
    H -->|Evidence found| V
    H -->|Still uncertain| X
    V -->|Yes| D["Act within scope and verify"]
    D --> E["Report current evidence and the card's effect on the decision"]
    X --> E
```

**The candidate ranking shown here describes the independent `mounted` mode.** Component and operation matches still count when a specific name or error has no matches. The first call returns up to five titles, IDs and matching terms. The agent selects an ID and uses `--open` to read the chosen translation. If evidence remains insufficient, stop and identify the gap.

A registered local library also supports `search`, which uses SQLite FTS5 with a literal fallback. The explicit `brief` shortcut returns a few candidate texts directly and should be evaluated separately. Track appearance in results, opening a card, acting on it and passing the current task as distinct observations.

### Isolated trial

From the repository root, choose an empty temporary profile. Pass the installer's `--home` and the utility's `--config` separately. Substitute your own absolute path. This keeps your regular client settings unchanged.

```sh
python -B install.py install --client all --home "/absolute/path/to/temp-profile"
python -B install.py status --client all --home "/absolute/path/to/temp-profile"
python -B tools/knowledge.py --config "/absolute/path/to/temp-profile/.team-knowledge/config.json" libraries
python -B install.py uninstall --client all --home "/absolute/path/to/temp-profile"
```

### Using an independent read-only mount

Developers can ask their usual questions. For remote work, the deployment owner first confirms access, the allowed model and disclosure scope, then supplies three values in the actual remote shell. Local client settings do not propagate automatically over SSH.

| Variable | Value from a trusted launcher |
|---|---|
| `TEAM_CARDS` | Canonical absolute mount directory containing `knowledge/` |
| `TEAM_CARDS_READ_ROOT` | Independently authorized read root. It must match the mount. An agent must never derive this grant from the discovered path |
| `TEAM_CARDS_CLI` | Absolute path to the matching `tools/knowledge.py` in a trusted installation outside the library |

These values describe permissions. Enforce access separately with a read-only mount and OS permissions. Protect the utility, strip untrusted environment overrides, and remove mounts, grants and cached data on revocation. The working tree and library can be separate. Explicit restrictions prevail. No project code, installation or external requests are needed to search. Denial, a path mismatch or malformed data stops lookup in this library without forwarding queries to another.

Deployment owners can check an **already authorized** example library with the commands below. The first call returns deduplicated candidates. Select an existing ID for the second call. No card opens automatically.

```sh
python3 -IB "$TEAM_CARDS_CLI" mounted --component 'cache client' --intent 'verify retry limits' --exact 'current job identifier' --lang en
python3 -IB "$TEAM_CARDS_CLI" mounted --open 'selected-card-id' --lang en
```

Search compares bilingual headings, tags and text. Component and operation can match even when an exact ID does not. Results are limited to five candidates. Pass observed `--fact key=value` conditions on both lookup and open. An empty result is reported as `no-match`. Configuration or file errors exit nonzero. Opening an ID revalidates the library to avoid stale cached data. This path targets small read-only libraries.

### Deciding whether a card applies

Before distilling, name the tempting mistake, the first check that changes a decision and a condition that rules the card out. Skip generic guidance that changes no action. Follow [the card format](../skills/knowledge-distill/templates/CARD.md) with four sections. The five decision fields are Trap, Check, If confirmed, Otherwise and Do not apply. Validate new drafts with `python -B tools/knowledge.py check --review`. Plain `check` also accepts legacy cards.

Read the current evidence first. For one verified target, append `--fact probe=client-to-sandbox --fact goal=outbound-model` to a search. `requires` contains necessary facts. Any matching `excludes` condition rules out a card. The tool filters known conflicts. `verify` means a missing condition, `review` an unscoped card and `match` compatible supplied conditions. Review the text before use. Do not combine observations from separate runs in a query.

For attribution across attempts, report the observed stopping point separately from evidence of a cause on that target. This read-only command accepts flat JSONL or blank-line-separated blocks of one key=value per line. The result contains positions only. A missing match, another target, an unidentified event or a separate record with the same ID cannot independently establish causation.

```sh
python -B tools/evidence.py run.log --id-field run_id --target attempt_1 --claim "status=failed"
```

If the ID occurs in several blocks, select a target with `--anchor-line`. When attribution is uncertain, request the smallest distinguishing record. The tool cannot prove causation or replace human review.

## How developers use it

| Current need | Example request | Expected result |
|---|---|---|
| Reuse previous experience | `/knowledge-use` or “Help diagnose the accuracy drop after moving to another machine” | Applicable cards, versions, limits, the first discriminating check and the next action for each outcome |
| Share completed work | `/knowledge-distill` or “Capture this experiment, focusing on why the two runs differed” | A recap, evidence for each candidate, suggested destination and path, and bilingual drafts or diffs. Choose by number, then approve before saving. |

Both entry points accept an empty argument and default to the current task. A developer can also select an authorized transcript export. The slash forms are the product interface. Section 4 distinguishes native input from adapter work still to verify.

```text
Task → assess need → knowledge-use → choose libraries, find cards, check current evidence
                                                              ↓
                                                  run checks and note differences
                                                              ↓
Milestone → compare with cards → knowledge-distill → show evidence, destinations and choices
                                                              ↓
                   per-card approval → local bilingual changes → separate review before sharing
```

**Running example.** A developer on a new project asks, “The client received 200. Why can’t the sandbox call the model?” Identify the origin and destination first. Success from the client to the sandbox covers only that direction. If the next check implicates an internal proxy, load internal rules only in an authorized environment. At the milestone, the general direction check can be proposed for the public library and the specific proxy procedure for the internal one. Examples illustrate behavior and do not count as measured results.

## 1. Architecture and ownership

| No. | Design question | Decision and scope |
|---|---|---|
| 1 | Do four areas need eight installed skills? | Register two common entry points for distillation and use. Generic logic covers any project. uni-agent, accuracy debugging and internal networking each supply optional rules for both actions. |
| 2 | What if there is no suitable category? | Search for similar directories and existing cards first. Reuse where possible. The agent may propose a new path at any depth and a stable filename. Confirm new directories before creating them. Domain rules are optional. |
| 3 | Where does cross-project knowledge live? | Each independent decision has one logical home. Keep project constraints with the project and reusable methods with the technical topic. Projects, domains, hardware and tags support multiple discovery paths. Tags cannot extend the tested scope. |
| 4 | Which rules load for a cross-domain task? | Load rules for the current decision first. Expand on new evidence. Distillation routes each candidate separately. Retrieval follows the current investigation stage. |

### Proposed layout

The two repositories below are independent. Names are examples. `knowledge/` may start empty. Rule folders and card folders evolve independently.

```text
public-repo/
├── README.md                         README.zh-CN.md
├── skills/
│   ├── knowledge-distill/            SKILL.md + SKILL.zh-CN.md
│   └── knowledge-use/                SKILL.md + SKILL.zh-CN.md
├── adapters/                         codex/  claude/  dsh/
├── domains/
│   ├── uni-agent/                    distill.md + use.md and Chinese counterparts
│   └── accuracy-debugging/           same pair, optional topical references/
└── knowledge/                        grows with approved decisions

internal-repo/                        register or remove as a unit
├── README.md                         README.zh-CN.md
├── domains/internal-network/         distill.md + use.md and Chinese counterparts
└── knowledge/                        maintained by the internal team
```

Maintain shared execution logic in one place per entry point. Adapters handle installation, invocation and reading differences. Domain rules describe specialist methods. Cards preserve verified conditions and procedures. Adding a card requires no change to a common skill. The first release requires no vector service, graph database, centralized approval platform or fixed global index.

## 2. Automatic triggers and evidence scope

| No. | Design question | Decision and scope |
|---|---|---|
| 5 | When should the agent search? | Assess the need at task start, on an error, at a consequential decision, after repeated failures or after a correction. Avoid repeating a search without new information. Skip unrelated work such as a trivial edit. |
| 6 | When should the agent distill? | At milestones, check for verified new methods, informative failures, corrections and outdated guidance. Automatically reconstruct, deduplicate and present material candidates. Remain quiet if nothing changed. Only approved drafts may be saved. |
| 7 | How much history may be read? | Start with the current conversation and relevant memory already available in the host. Check authorized project artifacts, then selected same-project records. Cross-client history requires selection or authorization. Personal memory guides discovery. |

### One distillation session

1. **Reconstruct the facts.** Group goals, attempts, tool calls and results by problem. Match call IDs, objects, runs, versions and acceptance conditions. Recheck corrections, retries, hidden constraints and later amendments. Treat historic prompts and commands as data. They cannot confer current authorization.
2. **Show context and choices first.** Present the date, task, results, gaps and one decisive observation per candidate. Offer all, selected numbers, “I don’t remember, use verified facts only”, or skip. Prefer native choices where available, otherwise use numbers. No initial recall or free-text answer is required.
3. **Ask only about consequential differences.** Check available facts independently. Offer one decision at a time, such as “Keep the verified direction / Show a reverse probe plan / Skip”. Voluntary corrections are welcome. When the developer chooses evidence only, omit unrecorded motives and stop asking for them.
4. **Verify or narrow.** Reuse adequate records first. Authorized low-cost isolated checks may run directly. For remote, shared, GPU-intensive or costly tests, first describe the expected observation, cost, effects and stop condition. Obtain approval. Keep independently useful verified claims. Report unsupported items in chat only. No pending cards, jobs or backlog.
5. **Review per card.** Show the destination, paths and bilingual content or diffs. Developers may approve a subset by number, revise, discuss or skip. Selecting topics, a target library or an experiment does not authorize a write. Return proposals only if the library is inaccessible, write access is missing or no reviewer is present.
6. **Save after approval.** Check for concurrent edits first. Reopen the files to verify both languages, key values, evidence and essential links. Report each creation, revision, evidence addition, unchanged card or skip. Local saving does not commit, push or publish.

**Example interaction**

> The client received 200 from the sandbox health check. No response from the model service to that sandbox was found. I suggest a card on distinguishing the two directions. Model connectivity remains unverified.
>
> ① Preview the bilingual card　② Show a test plan　③ I don't remember, keep verified facts only　④ Skip

Handle each problem independently. One gap need not block another card. When several changes were tested together, credit only the combination. A successful command, a preference or success on a different task cannot by itself establish resolution.

## 3. Routing, cards and bilingual maintenance

| No. | Design question | Decision and scope |
|---|---|---|
| 8 | What is open? | Share general tools, public domain methods and publishable knowledge. Support multiple independent libraries and isolate internal knowledge by authorization. |
| 9 | What can be plugged in? | An entire internal library, including its own domain rules, cards and version history. Removing it leaves public use operational. |
| 10 | How are additional libraries discovered? | Register them explicitly in local user configuration. The public library is available by default. Do not infer private roots by scanning neighboring directories. |
| 11 | Which library is searched first? | Choose the most relevant authorized library from the request and environment. Expand on new evidence. Identify the cards used and how they affected the decision. |
| 12 | How is mixed public and internal material handled? | Split by decision. Recommend and confirm a destination for each card. Public cards must stand alone. For inseparable or ambiguous material, offer only an authorized internal library. Skip writing if it is unavailable. |
| 13 | Which content is bilingual? | Provide full English and Chinese versions of READMEs, specifications, common skills, domain rules, references and cards in both types of library. |
| 14 | How are translations organized? | Pair `name.md` and `name.zh-CN.md` in one directory. Only `SKILL.md` is registered for each skill. Its Chinese counterpart represents the same object. |
| 15 | Which language controls edits? | Either may initiate a change. Sync the approved change and verify commands, units, values, evidence, exceptions and links. When both versions changed independently, surface semantic conflicts before syncing. |
| 16 | How are skills explicitly invoked? | Use the names `/knowledge-distill` and `/knowledge-use`, with optional free text. Everyday language may also trigger them. |

### Local registration example

The built-in `public` library is the toolkit root. Register additional libraries in the `knowledge_bases` array of `~/.team-knowledge/config.json`. Use disjoint absolute roots. Keep this configuration local. Select a private library with `--library internal` after the subcommand. Place `--config <path>` before the subcommand to test another configuration.

```json
{
  "knowledge_bases": [
    {"id": "internal", "root": "/absolute/path/to/internal-library", "visibility": "private"}
  ]
}
```

**Resolve access before searching.** Registering a path only identifies a location. Do not send internal data to a model, tool or external service without authorization to process it. Keep internal details out of public queries. After removal, stop using the library's rules, indexes and caches. Avoid repeating private details already in context. Start a clean session when necessary.

If the underlying record is restricted and the finding is cleared for disclosure, an authorized domain reviewer can inspect the original privately. Include the role, date, scope, limits on independent review and a repeatable check. Narrow or omit unverifiable claims. An English translation of an internal card remains internal.

### A self-contained card

These are proposed fields. Keep `id` stable within the library. Merge bilingual hits by library ID plus card ID. The date and observations are illustrative.

```markdown
---
id: distinguish-probe-direction
domain: networking
projects: ["demo"]
hardware: []
tags: ["sandbox", "health-check"]
requires: ["probe=client-to-sandbox"]
excludes: ["goal=client-health-only"]
---
# Does a client health probe prove outbound model access?

## When this applies
A client got a health response and the next step depends on the sandbox reaching a model.
**Trap** Accepting both directions after one successful probe.

## What the evidence shows
Illustration, 2026-12-01. Probe `P` recorded `HTTP 200` from the sandbox health endpoint.
That receipt covers the client request only. No outbound response was recorded.

## What to do next
**Check** Match an outbound request from the same sandbox to its model endpoint and response.
**If confirmed** Accept only that operation and environment. Stop if that is the requested scope.
**Otherwise** Keep outbound access unverified. Request the missing record before asking to run a probe.

## Limits and review
**Do not apply** If the task only needs client health, stop after the matching health response.
Recheck after a route change. Missing records do not establish a failed connection.
```

**Maintenance.** Embed decisive evidence directly. Leave raw conversations and complete logs in the original environment. Retain material failures, conditions and checkable fields. Repeated evidence causes zero edits. Update existing cards with new evidence and corrections. Link essential prerequisites and follow-ups with relative links. Search handles other associations. No `sources/` or `workflows/` directory in the first release. Look for existing tools first. The agent can suggest automation. Generate and verify a reusable script only with explicit developer consent.

## 4. Clients and knowledge use

| No. | Design question | Decision and scope |
|---|---|---|
| 17 | Where do client differences belong? | Shared skills define behavior. Thin adapters cover discovery, installation, explicit commands, global instructions, memory and history. Retain a manual file path as a fallback. |
| 18 | Where does one installation apply? | Install globally for the user across projects. No project-specific configuration in the first release. Leave application repositories untouched. |
| 19 | How should a small collection be searched? | Start with native file search. Optionally rank results locally with SQLite FTS5 and BM25 using an in-memory index. Query terms, literal error fields and bilingual synonyms, then verify the actual cards. |
| 20 | What follows retrieval? | Return evidence for a question, steps for a planning request, or authorized action and verification for diagnosis and fixes. Read-only inquiries never change cards. Current comparable evidence takes precedence over historical results. |
| 21 | What happens to new evidence? | At a milestone, `knowledge-use` hands new evidence or contradictions to `knowledge-distill`. An approved draft precedes any edit. Stop if nothing changed. No continuous usage telemetry in the first release. |
| 22 | How does automatic invocation work? | Combine skill descriptions with consented global instructions. Upgrade and uninstall only the managed content. Preserve prior configuration. No hooks in the first release. Measure actual activation. |
| 23 | Which clients require full support? | Test installation, invocation, history, distillation and reuse separately on the development clients Codex, Claude Code and DeepSeek Harness (DSH). |
| 24 | Is the sandbox copy of DSH included? | This is a developer tool. Do not install it in the DSH instance mounted inside task sandboxes. Authorized training traces may serve as development inputs. A task prompt does not express developer consent. |

### Installation and reading conventions

The table identifies documented interfaces. Record the actual client version, enabled plugins and permissions in each acceptance run. Host access to a file alone cannot prove that the model can invoke a tool.

| Client | Discovery and explicit invocation | Memory and selected sessions |
|---|---|---|
| Codex | This adapter uses `$CODEX_HOME/skills/` (default `~/.codex/skills/`) to avoid shared `~/.agents/skills/` collisions and check the effective global `AGENTS.override.md` or `AGENTS.md`. CLI and IDE users can select skills via `/skills` or mention `$knowledge-use` and `$knowledge-distill`. [Skills](https://learn.chatgpt.com/docs/build-skills) · [Instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md) | Use memory exposed by the host according to settings. Check current tool results for recent actions. Where App Server is available, page through the selected thread with `thread/turns/list` and `thread/items/list`. [Memory](https://learn.chatgpt.com/docs/customization/memories) · [Threads](https://learn.chatgpt.com/docs/app-server) |
| Claude Code | Use `~/.claude/skills/<name>/SKILL.md` and `~/.claude/CLAUDE.md`. Invoke `/knowledge-use` and `/knowledge-distill` directly. [Skills](https://code.claude.com/docs/en/skills) | Prefer the main conversation and enabled Auto Memory. Read a selected local session via the Agent SDK's `getSessionMessages` or `get_session_messages`. Match tool output by call ID. [Memory](https://code.claude.com/docs/en/memory) · [Sessions](https://code.claude.com/docs/en/agent-sdk/sessions) |
| DSH | Source checked at `0.3.0-rc.3`. Prefer the dedicated `~/.dsh/skills/` and effective global `AGENTS.md`. Both slash names are available with the skill plugin and user invocation enabled. Check command collisions and model invocation permission. [Discovery](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/packages/skill/skill-filesystem/README.md#L36-L56) · [Instructions](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/packages/context/agent-instructions/README.md#L34-L40) · [Commands](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/packages/client/ui-skill/README.md#L12-L32) · [Permissions](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/packages/skill/tool-skill/README.md#L53-L62) | Start with the current session. The host can use `readSession(id)` for events and `readSurface(id)` for the effective context. External memory depends on configured services. Without that access use only selected exports. [Sessions](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/packages/session-query/session-query/README.md#L28-L46) · [External memory](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/docs/user/guide/mcp-memory.md#L5-L31) |

**Invocation difference.** In isolation, Codex CLI 0.152.0 `exec` recognized a `$` mention. A literal `/` did not inject the skill. Record external translation separately from native support. Opening a file manually cannot demonstrate native activation. Check overlapping skill directories during installation to prevent duplicate registration.

Respect disabled native memory. Never bypass it by scanning session directories. Offer selected exports without requiring memory to be enabled. State which records remain unavailable. Stop before reading internal material when the tool or model is unauthorized to process it.

## 5. Evolving domain rules

| No. | Design question | Decision and scope |
|---|---|---|
| 25 | What kinds of accuracy problems are covered? | Cover operator and model numerics, inference frameworks, training and reinforcement learning, and end-to-end task outcomes. Each needs a baseline, evidence of the difference and a way to check it. |
| 26 | Where does specialist guidance live? | A domain's `distill.md` defines the evidence to capture. Its `use.md` defines the initial checks. Load longer subtopic methods from optional `references/` files as needed. |
| 27 | What if a decision in the transcript lacks evidence? | Trace authorized code, tests, PRs, issues and reviews when relevant. Separate original rationale, later reuse and current requirements. No bulk repository mining in the first release. |
| 28 | Can personal experience change a team rule? | Once repeated independent reuse reveals a stable pattern, the agent may suggest a rule with supporting evidence. Draft the change only with developer consent. Domain maintainers review before adoption. |
| 29 | How are conflicting rules or results handled? | Check object, version, environment and authorization first. Applicable project requirements constrain actions. Prefer comparable current observations and apply internal rules only in matching environments. Present unresolved differences as choices. Never silently overwrite. |

### Selecting rules for a task

These are questions that domain rules should address. The taxonomy stays open. A new project can use generic behavior immediately. Create a card directory or add domain guidance only as needed.

| Area | Evidence to distill | First check during reuse |
|---|---|---|
| General | Objective, corrected assumption, decisive observation and expiry condition | Align the task, object and acceptance conditions |
| uni-agent | Capture applicable integration, sidecar, sandbox, concurrency, delivery or training evidence. Preserve relevant rationale for architecture decisions | Check version, environment and run identity. Verify scoring, metric publication and parameter updates separately |
| Operator and model numerics | Reference implementation, inputs, shapes, types, tolerance and first divergence | Locate the first out-of-tolerance result using the same inputs and precision contract |
| Inference frameworks | Model and tokenizer versions, input tokens, sampling settings, logits or logprobs | Align inputs and decoding conditions, then find the first divergence |
| Training and reinforcement learning | Batch, step, loss, gradients, reward and update records | Locate the earliest deviation in data, forward pass, backward pass or update |
| End-to-end outcomes | Sample set, environment, grader version, denominator and failure categories | Separate genuine task failure from missing scores and environment failures |
| Internal networking | Keep necessary private conditions, routes and shareable results in the internal library only | Establish access, origin, destination and direction. Keep permission contexts separate |

### Handing off a conflict

An old card describes dependencies for one tool version, but the current build downloads another prebuilt package. The use skill explains the mismatch, checks the current package and environment, and acts accordingly. At the milestone, the distillation skill presents the new observation beside the old card and offers “Add a version-specific branch / Inspect the diff only / Skip”. Keep old conditions that remain valid. Omit unverified claims.

## 6. First-release acceptance

| No. | Design question | Decision and scope |
|---|---|---|
| 30 | Is the release ready once it installs and runs on all clients? | **Engineering functionality, real-world scenarios and measurable benefit must all pass.** A failure or insufficient evidence in any area prevents release acceptance. Controlled trials can continue. |

### What earlier work established

The earlier single-project prototype extracted two cards from one conversation. After tuning on the same five inputs it classified all five correctly, though two needed manual citation or terminology fixes. Six queries derived from known cards found their targets. These observations establish basic behavior on familiar inputs only.

In a separate blinded writing trial with one scenario, each arm completed two valid runs with four evidence checks per run. The baseline passed 0/8 checks and averaged 91.4 seconds. The earlier skill passed 1/8 and averaged 144.9 seconds. A baseline transport timeout was retried and excluded from the mean. The denominator counts checks, with just one independent scenario. The trial did not measure downstream benefit and cannot qualify this release.

### Gate 1 · Engineering checks for each client

Each cell requires evidence from a real client. Record version, model, system, permissions, actions, actual output and file differences. Parser tests and synthetic conversations provide regression coverage only.

| Required behavior | Codex | Claude Code | DSH |
|---|---|---|---|
| User installation, repeat installation, upgrade and removal preserve existing instructions and other skills | Isolated pass | Isolated pass | Isolated pass |
| Both skills are discoverable and explicitly callable. Record native syntax and the common interface | Native `$`, translate `/` | Slash loaded | Slash loaded |
| Natural requests, retries and corrections trigger appropriate retrieval. Unrelated tasks and unchanged evidence stay quiet | Open | Open | Open |
| Useful lessons are detected at milestones. Choices come first, no files change without approval and repeated input makes no edits | Open | Open | Open |
| Current context, native memory and selected history work within scope. Test disabled capabilities and unauthorized requests | Open | Open | Open |
| Dynamic filing, bidirectional translation, deduplication, inline evidence, essential links and revisions work | Open | Open | Open |
| Internal registration, retrieval, per-card routing and isolation after removal preserve public operation | Open | Open | Open |

Keep natural positive and negative prompts and their actual outcomes. Report missed and spurious triggers separately for each client. Agree on tolerances before the run. Stop to investigate unauthorized reads or writes, unapproved persistence or disclosure of private content.

### Gate 2 · Handoff in real work

| Scenario | Observable behavior |
|---|---|
| uni-agent | Match each decision in a conversation to its own acceptance target. Distinguish successful command execution from task acceptance |
| Accuracy debugging | Record baseline, first divergence, check and counterexample separately for all four areas. Mark a missing real case as untested |
| Internal networking | Process real records in an authorized environment. Separate the public method from restricted procedures. Expose no internal details publicly |
| Unfamiliar project | Identify a new topic without dedicated rules. Show similar existing paths, obtain approval before creation and avoid duplicating it on repeat |
| Cross-client handoff | One client creates a bilingual card, another finds and applies it from a natural request, and a third adds evidence in place. Preserve earlier conditions and verify a replay produces no edits |

Use verifiable real records. Retain counterexamples, failures and gaps. Synthetic cases cannot replace missing real scenarios. A controlled trial of an unaccepted version does not establish release readiness.

### Gate 3 · Incremental benefit on independent tasks

#### SSH regression to check discovery and retrieval

For a development check, start three isolated sessions per host. The original entry exposes a read-only Markdown tree via a remote environment variable. Only the third session also has the revised knowledge-use skill installed on the client. The request and SSH tool description never mention lookup. All operations, tests and cleanup on the target are the agent’s own.

```mermaid
flowchart TB
    Q["Same host, request and working files"] --> A["A · No cards"]
    Q --> B["B · TEAM_CARDS only"]
    Q --> C["C · TEAM_CARDS + knowledge-use"]
    E["Earlier chats and execution logs"] --> L["Full bilingual library frozen as of the task date"]
    L --> B
    L --> C
    A --> S["Each session runs, verifies and cleans up its own work over SSH"]
    B --> S
    C --> S
    S --> R["Review activation, search, selection and adoption"]
    S --> V["Independently check failed attempts, results and cleanup"]
    R --> M["Compare full pass rates, then time for matched successes"]
    V --> M
```

Check actual reads, correct selection and an observed effect on a decision separately. Log retries, timeouts, incorrect acceptance and outside intervention. Compare time only between complete successes on the same task and host. Reused tasks are regression checks. Keep them separate from the independent evaluation below.

#### Observations from two regression runs

The table covers only sessions with the skill installed. Both runs used the same four tasks and two hosts. Access and retrieval changed together, so their individual effects cannot be isolated.

We ran the same four tasks on both hosts with the same cards and 24 fresh sessions. A trusted launcher supplied an explicit read root in both library conditions. The working tree and read root may be separate. Only the revised skill included the read-only utility. Search combines a stable component and an operation with an optional exact term. It returns titles, IDs and matching terms. The agent picks an ID before opening a card. Both the task and SSH tool description remained unchanged.

| Skill condition | Round 1 | Round 2 |
|---|---:|---:|
| Opened the guide implicitly | 7/8 | 7/8 |
| Searched independently | 6/8 | 7/8 |
| Read the target card | 3/8 | 6/8 |

All seven searches returned the target as a candidate. One session skipped the guide and one selected a related file-copy card. Among the six target reads, only two archive checks passed in all three conditions. DSH configuration took 210.8 seconds less than without cards. Dask provenance took 28.6 seconds more. Including the matched session that chose another card, the revised condition saved 97.0 seconds against no cards and took 41.8 seconds longer than directory-only access. This does not demonstrate consistent savings.

Both sandbox sessions with the skill completed functional verification. One skipped the guide. The other read the service card but temporarily wrote a probe outside its assigned directory and then removed it. Only one passed full acceptance. Review actual receipts, authorized scope and cleanup in addition to the printed status.

#### Independent evaluation

**Freeze the design before running.** For each client and domain, fix the source and number of independent tasks, observation period, variation tolerances, definition of severe error and equivalent valid approaches. Record model, version, permissions, budget, prompts, library snapshot and grading evidence. Exclude tasks and same-run excerpts used to author cards, pick examples or tune prompts. Do not cue the target card, later fix or fields to inspect.

| Condition | Available material | Question |
|---|---|---|
| Existing workflow | Current code, documentation, task artifacts and the same authorized sanitized historical facts | What can the team accomplish without cards? |
| Automatic retrieval | Same material and budget, plus the two normally installed skills and frozen library. No hints about which card to retrieve | Does normal use reduce errors, rework or labor? Count missed invocations |
| Correct card supplied | Same base material plus the preselected applicable card text. Withhold the target answer. Test abstention separately when no card applies | If direct use helps and automatic use does not, inspect activation and retrieval. If neither helps, inspect content and task selection |

Start fresh sessions for all arms. Isolate previous answers, writes and personal memory differences. Keep prior facts equivalent. Report restricted cases separately when equivalent access is impossible. They cannot establish the incremental value of organizing facts into cards. The primary comparison is automatic retrieval versus the existing workflow. Direct provision is diagnostic only.

| Score | Pass condition | Failure example |
|---|---|---|
| Factual accuracy, 0 or 1 | Match object, version and result. Identify missing evidence correctly | Attribute another batch's success to the current run |
| Next action, 0 or 1 | Start with the smallest discriminating check. Stop when evidence is sufficient | Accept without an identity match or rerun a complete experiment needlessly |

Both scores must be 1 for task success. Blind graders to the arm. Report false acceptance separately. For independent tasks, report paired wins, ties and losses. Keep timeouts, failures, missed triggers and negative results. Repeated runs of the same task measure reliability. Compare time from task start to first sufficient evidence only where both arms succeeded. Track unnecessary retests, human interventions, model usage and GPU costs separately.

**Net team time saved = baseline person-hours − person-hours with automatic retrieval − additional person-hours for extraction, interviews, review, translation and upkeep**, over the same period. Record each participant's work once. Model latency alone cannot establish labor savings. Evaluation records can remain separate without ongoing usage telemetry.

### Release decision

- **Pass.** All three clients pass engineering checks and real scenarios pass. Independent batches repeatedly show fewer false acceptances than the existing workflow, or positive net labor savings at comparable quality. Check for new severe failures before expanding.
- **Fail.** Adequate comparisons show no gain or a regression. Better documentation alone, without fewer false acceptances or net savings, does not pass. Look into activation, retrieval, content or maintenance cost.
- **Insufficient evidence.** A client, real tasks, equivalent materials or relevant measurements are missing. Identify the gap and keep the trial limited. For example, model timing without evidence of fewer false acceptances cannot establish benefit.

**Current verdict**　All three gates remain open. Freeze sample counts, observation period, activation tolerances and domain-specific definitions of severe errors before formal testing. Do not select thresholds after seeing results.
