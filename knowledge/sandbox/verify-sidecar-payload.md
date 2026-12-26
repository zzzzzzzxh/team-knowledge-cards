---
id: verify-sidecar-payload
domain: sandbox
projects: ["uni-agent"]
hardware: []
tags: ["sidecar","Dockerfile","DSH","glibc","ABI","CPU","native dependencies","预编译","载荷兼容性"]
---
# Verify the files shipped in a sidecar

## When this applies
A mounted tool needs a compatible CPU architecture on the execution target and a compatible loader and runtime libraries in the task image.
**Trap** Treating a build-stage version command as a mounted runtime test.

## What the evidence shows
The DSH Dockerfile instructs the builder to copy Node and invoke a version command, then copies the packaged directory into the final image.
**Source** `2026-12-26` `verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:examples/deepseek_harness/Dockerfile.dsh-tool#L31-L43`

The launch guide describes a mount layout in which the image root is exposed under the mount target. Image environment settings and entrypoints are skipped on mount.
**Source** `2026-12-26` `verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:docs/source/quickstart/launch-sandbox.md#L518-L526`

## What to do next
**Check** Can the delivered entry point and required helpers perform a representative operation on the target CPU architecture with the task image's loader and runtime libraries?
**If confirmed** Record the artifact, target image and representative operation. Keep the result scoped to that combination.
**Otherwise** Locate the first failing entry point or helper and compare its requirements with the target.

## Limits and review
**Do not apply** A build-only review can describe packaging without establishing runtime behavior.
The cited files describe packaging and mounting. This review records no execution result. Compatibility and tool behavior require evidence from the target environment.
