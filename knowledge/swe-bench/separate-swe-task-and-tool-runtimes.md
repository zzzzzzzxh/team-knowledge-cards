---
id: separate-swe-task-and-tool-runtimes
domain: swe-bench
projects: ["uni-agent"]
hardware: []
tags: ["testbed", "conda", "tool-runtime"]
requires: ["task=swe-bench"]
---
# Separate the SWE task environment from its tool runtime

## When this applies
The Mini-SWE-Agent recipe configures both a SWE-bench task and a mounted tool.
**Trap** Assuming the checkout, task Conda environment and tool Python are interchangeable.

## What the evidence shows
The SWE-bench block configures the task Conda environment and tool Python/script separately.
**Source** `2026-12-26` `verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:examples/mini_swe_agent/task_config_mini_swe_agent.yaml#L45-L63`

The reward code runs evaluation from `/testbed`. The launcher can set Conda and command-search variables for the task while explicitly invoking the configured tool Python and script.
**Source** `2026-12-26` `verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:uni_agent/tasks/swe_bench/reward.py#L122-L144`
**Source** `2026-12-26` `verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:uni_agent/agents/mini_swe_agent/agent.py#L40-L64`

## What to do next
**Check** Identify the selected task block, actual workdir, task dependencies and tool interpreter.
**If confirmed** Run repository commands using task dependencies and invoke the tool with its configured interpreter and script.
**Otherwise** Check task selection, effective overrides and mount layout before concluding compatibility.

## Limits and review
**Do not apply** Use the relevant recipe for adapters with a different layout.
These are properties of the cited recipe and code versions. Other recipes and actual mounts need separate verification.
