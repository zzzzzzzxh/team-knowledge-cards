# 从提问到跨项目复用

[English](usage.md) · [快速开始](../README.zh-CN.md) · [客户端配置](../adapters/README.zh-CN.md) · [样例来源](sources.zh-CN.md)

以下命令从知识库根目录执行，需要 Python 3.9 或更高版本。只在对话里读卡时可以跳过这些命令。

## 本地检索自检（可选）

如果 Agent 找不到卡片，先运行这条命令，检查本地工具能否读到随仓示例。

```sh
python -IB -X utf8 demo.py
```

看到四个卡片 ID 和 `OK` 表示示例检索与过滤通过。这个检查不会调用模型。若检查通过但 Agent 仍找不到卡片，请核对[客户端配置](../adapters/README.zh-CN.md)和文件读取权限。

## 先核对，再采用

```sh
python -IB -X utf8 tools/knowledge.py brief "executable_paths Python" --lang zh --library public --fact configuration=executable_paths
python -IB -X utf8 tools/knowledge.py open avoid-overriding-task-python --lang zh --library public --fact configuration=executable_paths
```

读完整卡片，把[链接逻辑](https://github.com/verl-project/uni-agent/blob/02760c3d222366d513845401833caed06be79b47/uni_agent/sandbox/base.py#L397-L417)与当前版本对照。配置映射前，在任务环境里运行 `command -v python`，核实路径指向哪个文件。若任务依赖它，就用完整路径调用工具附带的解释器。没有运行证据时，只能说有覆盖风险。

- `verify` 表示缺少必要条件，`review` 需要人工判断，`match` 只覆盖已提供的条件，`traceable` 只说明有来源定位。
- 如果出现 `conflict`，对照两张卡的版本、适用条件与来源。先做能区分两种判断的检查，再执行有争议的步骤。没有适用卡片时，依据当前获准的材料继续。
- 对 `brief`、`search` 和 `open` 使用相同的 `--as-of YYYY-MM-DD`。只要一条观察晚于截止日，整张卡都会被排除。四组教学卡都把 2026-12-26 记为固定行段的复核日期。要复现历史比较，请单独保留当时的文件版本。

## 从草稿到复用

1. 在已解决问题的对话中发送[沉淀提示](../README.zh-CN.md)，也可以只用[练习材料](../examples/observations.md)。内部材料保留在获准的知识库。
2. 对照已有卡片查重，逐条核实判断、日期、来源行、失效条件和双语内容。在目标库对双语稿运行 `preview`。缺少来源或尚未核实的草稿暂缓。确认具体改动与保存位置后再写入，共享前单独评审。
3. 保存后用 `python -IB -X utf8 tools/knowledge.py check --review --grounded --library public` 检查结构。把库名改为实际目标。严格检查要求双语均有带日期的来源定位。评审人还须查阅引用原件，核实结论和翻译。
4. 在新项目里再次提问，确认实际打开了哪张卡、引用了什么证据、核实了当前环境的哪个条件。

## 修复旧卡片链接

检索时若在标准错误看到 `fragment-quarantine`，表示有行内链接片段缺失、不受支持或双语不一致。工具暂不返回相关双语卡，也暂不返回引用这些卡或与其共用判断键的卡，包含间接关联。无关且通过校验的卡仍可查阅。目标文件缺失、越界路径、链接指错语言版本及其他结构错误仍会阻止检索。

在获准使用的选定知识库副本工作。先执行 `python -IB -X utf8 tools/knowledge.py check --library public` 列出报错路径，将 `public` 替换为实际登记的库名。保留两版卡的 ID 和来源日期，将双语链接一起改成必要的整卡链接或一致的显式片段。链接到章节时，在两个目标译本中分别添加唯一、相同且单独成行的 `<a id="stable-point"></a>`，前后留空行，再链接到 `#stable-point`。人工核实目标章节和引用原文。

用 `preview --library public --topic TOPIC` 提交两份完整草稿。人工审阅双语差异，保存获批改动前加 `--expect REVIEW_VALUE` 重跑。若需要同时改多对卡，在副本内审阅组合差异、通过全库检查后，成组应用获批的文件。逐对运行 `check --review --id CARD_ID --library public`，再运行 `check --library public` 验证全库，最后用 `open CARD_ID --library public` 分别打开中英文核对。将差异和检查输出纳入复核记录。工具验证仓库链接写法，实际渲染需在目标客户端验证。

## 更新与回滚

先保护本地改动。确认工作树干净且位于目标跟踪分支，再用 `git rev-parse HEAD` 和 `git branch --show-current` 记录当前提交与分支。发布后可用 `git pull --ff-only` 更新，再跑演示。托管链接随仓库更新，复制模式需重跑原安装命令。更新后重开客户端。

工作树干净时，用 `git switch --detach SAVED_SHA` 切回已记录的提交。重跑演示，按需刷新副本，重开客户端。用 `git switch SAVED_BRANCH` 返回原分支。提交号无法恢复未跟踪卡片和未提交改动，请另行保留。另见[注册与移除](../adapters/README.zh-CN.md)。

## 可选评测

[评测指南](../evals/README.zh-CN.md)介绍如何调用模型。评测沿用已有 Codex 登录，不复制凭据。临时工作目录中放置 `.agents/skills`，真实 `CODEX_HOME` 仍由客户端管理。临时目录和只读 MCP 均无法保证服务端隔离，只使用获准的输入。
