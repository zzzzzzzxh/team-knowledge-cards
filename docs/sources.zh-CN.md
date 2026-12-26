# 样例公开源码索引

[English](sources.md)

四组教学样例仅使用下列固定源码版本中的事实。日期是对固定行段的复核日期。运行检查是建议步骤，具体结果须在目标环境观察。

本地复核校验了固定 Git 对象的原始行摘要。当前公开分支可达性及引用许可留待发布前确认。

[行摘要](source-digests.md)

## [暴露附带工具时保留任务的 Python](../knowledge/sandbox/avoid-overriding-task-python.zh-CN.md)

- [uni_agent/sandbox/base.py#L397-L417](https://github.com/verl-project/uni-agent/blob/02760c3d222366d513845401833caed06be79b47/uni_agent/sandbox/base.py#L397-L417)
- [docs/source/quickstart/launch-sandbox.md#L512-L512](https://github.com/verl-project/uni-agent/blob/78348025ac6a5383ad62f17f78e67e943472caef/docs/source/quickstart/launch-sandbox.md#L512-L512)

## [先解析任务镜像，再验证挂载工具](../knowledge/sandbox/resolve-sidecar-task-image.zh-CN.md)

- [uni_agent/sandbox/base.py#L204-L214](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/uni_agent/sandbox/base.py#L204-L214)
- [docs/source/concepts/sandbox.md#L52-L69](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/docs/source/concepts/sandbox.md#L52-L69)

## [验证 Sidecar 实际打包的文件](../knowledge/sandbox/verify-sidecar-payload.zh-CN.md)

- [examples/deepseek_harness/Dockerfile.dsh-tool#L31-L43](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/examples/deepseek_harness/Dockerfile.dsh-tool#L31-L43)
- [docs/source/quickstart/launch-sandbox.md#L518-L526](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/docs/source/quickstart/launch-sandbox.md#L518-L526)

## [分开检查 SWE 任务环境和工具运行时](../knowledge/swe-bench/separate-swe-task-and-tool-runtimes.zh-CN.md)

- [examples/mini_swe_agent/task_config_mini_swe_agent.yaml#L45-L63](https://github.com/verl-project/uni-agent/blob/6d895be5bbddb0dd7c9b191b4b5aeeeddee25735/examples/mini_swe_agent/task_config_mini_swe_agent.yaml#L45-L63)
- [uni_agent/tasks/swe_bench/reward.py#L122-L144](https://github.com/verl-project/uni-agent/blob/6d895be5bbddb0dd7c9b191b4b5aeeeddee25735/uni_agent/tasks/swe_bench/reward.py#L122-L144)
- [uni_agent/agents/mini_swe_agent/agent.py#L40-L64](https://github.com/verl-project/uni-agent/blob/6d895be5bbddb0dd7c9b191b4b5aeeeddee25735/uni_agent/agents/mini_swe_agent/agent.py#L40-L64)
