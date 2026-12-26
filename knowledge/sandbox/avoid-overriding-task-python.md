---
id: avoid-overriding-task-python
domain: sandbox
projects: ["uni-agent"]
hardware: []
tags: ["executable-paths", "python", "path"]
requires: ["configuration=executable_paths"]
---
# Keep the task's Python when exposing bundled tools

## When this applies
The task resolves `python` by name and the integration is considering `executable_paths`.
**Trap** Mapping the bundled interpreter before checking what the task resolves as Python.

## What the evidence shows
Sandbox setup checks the existing command and tries to install configured links. An existing absolute command path can be among the link targets.
**Source** `2026-12-26` `verl-project/uni-agent@02760c3d222366d513845401833caed06be79b47:uni_agent/sandbox/base.py#L397-L417`

The quickstart recommends calling a bundled Python by its full path where replacing the task command would be undesirable.
**Source** `2026-12-26` `verl-project/uni-agent@78348025ac6a5383ad62f17f78e67e943472caef:docs/source/quickstart/launch-sandbox.md#L512-L512`

## What to do next
**Check** In the consumer environment, what does the Python command resolve to and does the task depend on it?
**If confirmed** Keep the resolved task name and invoke the bundled tool by its own path. Verify one task command and one tool command.
**Otherwise** If a name is needed, use a distinct tool name and recheck resolution after startup.

## Limits and review
**Do not apply** Use a different check if no name mapping is being considered.
The code shows a possible replacement. The current resolution and the success of the new mapping require a runtime check.
