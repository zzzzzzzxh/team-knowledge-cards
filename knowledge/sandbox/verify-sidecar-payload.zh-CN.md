---
id: verify-sidecar-payload
domain: sandbox
projects: ["uni-agent"]
hardware: []
tags: ["sidecar","Dockerfile","DSH","glibc","ABI","CPU","native dependencies","预编译","载荷兼容性"]
---
# 验证 Sidecar 实际打包的文件

## 适用条件
挂载工具要求运行目标的 CPU 架构兼容，并要求任务镜像提供兼容的加载器和运行库。
**易错点** 把构建阶段的版本命令当作挂载运行测试。

## 依据与判断
DSH 的 Dockerfile 指定在构建阶段复制 Node 并调用版本命令，再把打包目录复制到最终镜像。
**来源** `2026-12-26` `verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:examples/deepseek_harness/Dockerfile.dsh-tool#L31-L43`

启动指南说明镜像根目录会出现在挂载目标下。挂载过程跳过镜像的环境设置和入口命令。
**来源** `2026-12-26` `verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:docs/source/quickstart/launch-sandbox.md#L518-L526`

## 下一步
**首查** 实际交付的入口及必要辅助程序能否在目标 CPU 架构上，使用任务镜像的加载器和运行库完成代表性操作？
**成立时** 记录产物、目标镜像和操作，将结果限定在该组合。
**否则** 定位第一个失败的入口或辅助程序，再核对它与目标环境的要求。

## 边界与复核
**不适用** 只做构建审查时，可以说明打包布局，运行行为仍需观察。
所引文件说明打包和挂载方式。本次复核没有执行结果。兼容性和工具行为须用目标环境的证据核实。
