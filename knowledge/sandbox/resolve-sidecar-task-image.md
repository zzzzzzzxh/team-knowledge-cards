---
id: resolve-sidecar-task-image
domain: sandbox
projects: ["uni-agent"]
hardware: []
tags: ["sidecar","SWE-bench","SWE-reBench","image_map","Dockerfile","runtime image","训练","评估","任务镜像"]
---
# Resolve the task image before testing a mounted tool

## When this applies
A SWE task uses a non-local provider that supports `image_mounts`. Its configuration supplies a task image for mapping and mounts a separate tool image.
**Trap** Using the builder, mounted tool image or unmapped task reference as the running image.

## What the evidence shows
The sandbox configuration applies the first matching image rule. Unmatched references keep their value at this step. A configured map requires an image.
**Source** `2026-12-26` `verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:uni_agent/sandbox/base.py#L204-L214`

The sandbox guide scopes `image_map` to the task image. It lists the providers that support image mounts in the cited version and requires complete, pullable mounted image references.
**Source** `2026-12-26` `verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:docs/source/concepts/sandbox.md#L52-L69`

## What to do next
**Check** Does the selected provider support image mounts in this version? Which task image does the effective mapping resolve to, and which image was actually started?
**If confirmed** Test the same mounted tool in each distinct confirmed task image.
**Otherwise** Inspect the task's effective overrides and record unverified targets.

## Limits and review
**Do not apply** Skip this mount check for local execution or a provider without image-mount support. If the tool is built into the task image, inspect the final runtime stage.
Static mapping does not establish the image started by the provider or compatibility of a mounted binary.
