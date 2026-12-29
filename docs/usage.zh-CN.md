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

用 `search` 比较候选，选好 ID 后用 `open` 读整卡。需要更多结果时调大 `--limit`。目标明确时可用快捷命令 `brief`，默认最多返回两张整卡。没有输出时可改用 `search` 查看较弱的匹配。只传入已核实的事实。

```sh
python -IB -X utf8 tools/knowledge.py search "executable_paths Python" --lang zh --library public --fact configuration=executable_paths
python -IB -X utf8 tools/knowledge.py open avoid-overriding-task-python --lang zh --library public --fact configuration=executable_paths
```

读完整卡片，把[链接逻辑](https://github.com/verl-project/uni-agent/blob/02760c3d222366d513845401833caed06be79b47/uni_agent/sandbox/base.py#L397-L417)与当前版本对照。配置映射前，在任务环境里运行 `command -v python`，核实路径指向哪个文件。若任务依赖它，就用完整路径调用工具附带的解释器。没有运行证据时，只能说有覆盖风险。

- `verify` 表示缺少必要条件，`review` 需要人工判断，`match` 只覆盖已提供的条件，`traceable` 只说明有来源定位。
- 如果出现 `conflict`，对照两张卡的版本、适用条件与来源。先做能区分两种判断的检查，再执行有争议的步骤。没有适用卡片时，依据当前获准的材料继续。
- 对 `brief`、`search` 和 `open` 使用相同的 `--as-of YYYY-MM-DD`。只要一条观察晚于截止日，整张卡都会被排除。四组教学卡都把 2026-12-26 记为固定行段的复核日期。要复现历史比较，请单独保留当时的文件版本。

## 从草稿到复用

1. 用[对话或已有 Skill 的提炼提示](../README.zh-CN.md)，也可以只用[练习材料](../examples/observations.md)。内部材料保留在获准的知识库。
2. 让 Agent 对照已有判断查重。选定值得保留的内容后，对照实际观察、日期、来源行和例外条件复核双语草稿。缺证项暂缓。
3. 通过标准输入把两份完整草稿交给 `preview` 预检。确认具体内容和目标位置后，带上 `--expect REVIEW_VALUE` 重跑再保存。[离线练习](onboarding.zh-CN.md)中有完整命令。
4. 保存后执行 `python -IB -X utf8 tools/knowledge.py check --review --library public`，把库名改为实际目标。严格检查已包含带日期的来源检查。共享前，领域评审者还要核实结论和翻译。
5. 在新任务中确认实际打开了哪张卡、引用了什么证据、核实了当前环境的哪个条件。

## 修复知识卡

看到 `card-quarantine` 时，工具已暂停返回损坏的卡及受影响的关联卡，包括直接或间接引用这些卡、与其共用判断键的卡。无关且通过校验的卡仍可查阅。库中只有损坏项或无法确认访问边界时，检索会报错。

1. 在获准的库中运行 `python -IB -X utf8 tools/knowledge.py check --library public`，替换为实际库名，查看受影响的文件。
2. 补齐缺失的译文或修复断链，沿用原 ID 和主题目录预检完整双语稿。原有观测日期仍对应原证据。优先使用整卡链接。旧卡引用章节时，对照[模板](../skills/knowledge-distill/templates/CARD.zh-CN.md)核实两个译本中相同的显式锚点。
3. 按前述流程复核并保存。若需同时改多对卡，在副本内审阅组合差异、通过全库检查后，再成组应用获批改动。对全库执行 `check --review`，并用 `open` 分别读取修复卡的中英文版本。

## 更新与回滚

先保护本地改动。确认工作树干净且位于目标跟踪分支，再用 `git rev-parse HEAD` 和 `git branch --show-current` 记录当前提交与分支。发布后可用 `git pull --ff-only` 更新，再跑演示。托管链接随仓库更新，复制模式需重跑原安装命令。更新后重开客户端。

工作树干净时，用 `git switch --detach SAVED_SHA` 切回已记录的提交。重跑演示，按需刷新副本，重开客户端。用 `git switch SAVED_BRANCH` 返回原分支。提交号无法恢复未跟踪卡片和未提交改动，请另行保留。另见[注册与移除](../adapters/README.zh-CN.md)。

## 可选评测

[评测指南](../evals/README.zh-CN.md)介绍如何调用模型。评测沿用已有 Codex 登录，不复制凭据。临时工作目录中放置 `.agents/skills`，真实 `CODEX_HOME` 仍由客户端管理。临时目录和只读 MCP 均无法保证服务端隔离，只使用获准的输入。
