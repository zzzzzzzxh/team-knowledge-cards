---
id: separate-swe-task-and-tool-runtimes
domain: swe-bench
projects: ["uni-agent"]
hardware: []
tags: ["testbed", "conda", "tool-runtime"]
requires: ["task=swe-bench"]
---
# 分开检查 SWE 任务环境和工具运行时

## 适用条件
Mini-SWE-Agent 配方同时配置 SWE-bench 任务和挂载工具。
**易错点** 将仓库目录、任务 Conda 环境与工具 Python 混用。

## 依据与判断
SWE-bench 配置块分别指定任务 Conda 环境和工具的 Python 及入口脚本。
**来源** `2026-12-26` `verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:examples/mini_swe_agent/task_config_mini_swe_agent.yaml#L45-L63`

评分代码从 `/testbed` 运行评估。启动器可为任务设置 Conda 和命令搜索变量，同时显式调用配置的工具 Python 与脚本。
**来源** `2026-12-26` `verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:uni_agent/tasks/swe_bench/reward.py#L122-L144`
**来源** `2026-12-26` `verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:uni_agent/agents/mini_swe_agent/agent.py#L40-L64`

## 下一步
**首查** 分别核对选中的任务块、实际工作目录、任务依赖和工具解释器。
**成立时** 用任务依赖运行仓库命令，再用配置的解释器与脚本调用工具。
**否则** 核实任务选择、生效的覆盖配置和挂载布局，再判断兼容性。

## 边界与复核
**不适用** 采用其他布局的适配器应参考对应配方。
这些行为来自所引配方和版本。其他配方和实际挂载需要另验。
