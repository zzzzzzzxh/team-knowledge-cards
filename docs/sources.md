# Public source index for the samples

[简体中文](sources.zh-CN.md)

The four teaching pairs use facts from the pinned source lines below. The date records review of those lines. Runtime checks are proposed steps and need evidence from the target environment.

Local review matched the original line digests in the pinned Git objects. Reachability on the current public branch and permission to redistribute remain release review items.

[Line digests](source-digests.md)

## [Keep the task's Python when exposing bundled tools](../knowledge/sandbox/avoid-overriding-task-python.md)

- [uni_agent/sandbox/base.py#L397-L417](https://github.com/verl-project/uni-agent/blob/02760c3d222366d513845401833caed06be79b47/uni_agent/sandbox/base.py#L397-L417)
- [docs/source/quickstart/launch-sandbox.md#L512-L512](https://github.com/verl-project/uni-agent/blob/78348025ac6a5383ad62f17f78e67e943472caef/docs/source/quickstart/launch-sandbox.md#L512-L512)

## [Resolve the task image before testing a mounted tool](../knowledge/sandbox/resolve-sidecar-task-image.md)

- [uni_agent/sandbox/base.py#L204-L214](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/uni_agent/sandbox/base.py#L204-L214)
- [docs/source/concepts/sandbox.md#L52-L69](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/docs/source/concepts/sandbox.md#L52-L69)

## [Verify the files shipped in a sidecar](../knowledge/sandbox/verify-sidecar-payload.md)

- [examples/deepseek_harness/Dockerfile.dsh-tool#L31-L43](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/examples/deepseek_harness/Dockerfile.dsh-tool#L31-L43)
- [docs/source/quickstart/launch-sandbox.md#L518-L526](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/docs/source/quickstart/launch-sandbox.md#L518-L526)

## [Separate the SWE task environment from its tool runtime](../knowledge/swe-bench/separate-swe-task-and-tool-runtimes.md)

- [examples/mini_swe_agent/task_config_mini_swe_agent.yaml#L45-L63](https://github.com/verl-project/uni-agent/blob/6d895be5bbddb0dd7c9b191b4b5aeeeddee25735/examples/mini_swe_agent/task_config_mini_swe_agent.yaml#L45-L63)
- [uni_agent/tasks/swe_bench/reward.py#L122-L144](https://github.com/verl-project/uni-agent/blob/6d895be5bbddb0dd7c9b191b4b5aeeeddee25735/uni_agent/tasks/swe_bench/reward.py#L122-L144)
- [uni_agent/agents/mini_swe_agent/agent.py#L40-L64](https://github.com/verl-project/uni-agent/blob/6d895be5bbddb0dd7c9b191b4b5aeeeddee25735/uni_agent/agents/mini_swe_agent/agent.py#L40-L64)
