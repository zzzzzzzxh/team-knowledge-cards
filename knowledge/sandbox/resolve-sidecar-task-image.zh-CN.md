---
id: resolve-sidecar-task-image
domain: sandbox
projects: ["uni-agent"]
hardware: []
tags: ["sidecar","SWE-bench","SWE-reBench","image_map","Dockerfile","runtime image","训练","评估","任务镜像"]
---
# 先解析任务镜像，再验证挂载工具

## 适用条件
SWE 任务使用支持 `image_mounts` 的非本地 provider。配置提供待映射的任务镜像，并单独挂载工具镜像。
**易错点** 把构建镜像、挂载镜像或映射前的引用当作实际运行镜像。

## 依据与判断
沙箱配置采用第一条匹配的镜像规则。未匹配的引用在这一步保持原值。配置映射时必须提供镜像。
**来源** `2026-12-26` `verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:uni_agent/sandbox/base.py#L204-L214`

沙箱文档将 `image_map` 限定于任务镜像。文档列出所引版本支持镜像挂载的 provider，并要求挂载镜像引用完整且可拉取。
**来源** `2026-12-26` `verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:docs/source/concepts/sandbox.md#L52-L69`

## 下一步
**首查** 所选 provider 在当前版本支持镜像挂载吗？生效的映射得到哪个任务镜像，实际启动的又是哪个？
**成立时** 在每种确认过的任务镜像中验证同一套挂载工具。
**否则** 检查实际生效的任务配置和覆盖规则，记录未验证的目标。

## 边界与复核
**不适用** 本地执行或 provider 不支持镜像挂载时，跳过这项挂载检查。工具已内置于任务镜像时，检查最终运行阶段。
静态映射无法确认服务方实际启动的镜像或挂载二进制的兼容性。
