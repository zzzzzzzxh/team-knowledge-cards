---
id: avoid-overriding-task-python
domain: sandbox
projects: ["uni-agent"]
hardware: []
tags: ["executable-paths", "python", "path"]
requires: ["configuration=executable_paths"]
---
# 暴露附带工具时保留任务的 Python

## 适用条件
任务通过名称查找 `python`，集成准备使用 `executable_paths`。
**易错点** 尚未辨明任务的 Python 就映射同名命令。

## 依据与判断
沙箱初始化会查询已有命令并尝试创建配置中的链接。已有命令解析出的绝对路径可能成为链接目标。
**来源** `2026-12-26` `verl-project/uni-agent@02760c3d222366d513845401833caed06be79b47:uni_agent/sandbox/base.py#L397-L417`

快速上手指南建议，在应保留任务命令时用完整路径调用附带的 Python。
**来源** `2026-12-26` `verl-project/uni-agent@78348025ac6a5383ad62f17f78e67e943472caef:docs/source/quickstart/launch-sandbox.md#L512-L512`

## 下一步
**首查** 在实际使用环境中检查 Python 解析到哪个文件，以及任务是否依赖它。
**成立时** 保留任务命令，用工具自己的完整路径调用随附解释器。各验证一条任务及工具命令。
**否则** 若工具需要通过名称调用，使用不同名称并在启动后重查解析。

## 边界与复核
**不适用** 没有新增命令映射时采用对应环境的检查方法。
源码说明存在被替换的可能。当前解析结果和新映射是否成功都要在运行环境验证。
