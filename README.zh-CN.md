# Team Knowledge Cards

[English](README.md) · [设计与检索流程图](docs/design.zh-CN.md#检索机制) · [客户端适配](adapters/README.zh-CN.md)

从解决问题的对话里提炼经过验证的经验，在下一次开发任务中查找并复用。

## 免安装快速开始

把仓库克隆到用户主目录，然后在开发对话里发送下面任意一句提示词。无需运行安装脚本或修改客户端配置。

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git "$HOME/team-knowledge-cards"
```

提示词中的 `~` 代表用户主目录。如果克隆到了别处，或客户端无法展开 `~`，请换成 Agent 有权访问的实际绝对路径。运行仓库里的检索和校验工具需要 Python 3.9 或更高版本。

### 蒸馏经验

在刚解决问题的原对话里发送这句话。

```text
请读取 ~/team-knowledge-cards/skills/knowledge-distill/SKILL.md，从本次对话中按问题提炼已验证的经验，自动归类并展示中英文知识卡草稿，等我逐条确认后再保存。
```

Agent 会区分失败尝试和有效方法，核对证据并查重。一次对话可以生成多张卡，也可能没有值得保存的内容。首次确认后，默认在克隆目录的 `knowledge/<主题>/` 下保存同一条经验的 `.md` 和 `.zh-CN.md` 两份文件。保存只写本地，不会自动提交或发布。

### 使用已有知识

在有具体任务的对话里发送这句话。

```text
请读取 ~/team-knowledge-cards/skills/knowledge-use/SKILL.md，检索这份克隆里的知识卡，结合当前任务核对适用条件，说明可复用的做法、依据和下一步检查。
```

**新克隆的知识库为空。** 可以先蒸馏自己的经验，也可以接入[已授权的团队库](docs/design.zh-CN.md#本地注册示例)。没有合适的卡时，Agent 应说明缺口，继续依据当前材料分析。

## 检查与共享

以下命令在克隆目录运行。检查格式后，仍需人工核对证据、翻译和适用条件。内部经验放在私库，原始对话、日志和凭据留在获准的环境中。

```sh
cd "$HOME/team-knowledge-cards"
python -B tools/knowledge.py search "沙箱" --lang zh-CN
python -B tools/knowledge.py check --review
```

## 可选安装与快捷命令

经常跨项目使用、希望省去文件路径时，可以把两个 Skill 注册到常用的开发客户端。下面以 Codex 为例，其他客户端按表替换 `codex`。

```sh
cd "$HOME/team-knowledge-cards"
python -B install.py install --client codex
python -B install.py status --client codex
```

| 开发客户端 | 安装参数 | 蒸馏当前对话 | 使用知识 |
|---|---|---|---|
| Codex | `--client codex` | `$knowledge-distill` | `$knowledge-use` |
| Claude Code | `--client claude` | `/knowledge-distill` | `/knowledge-use` |
| DeepSeek Harness | `--client dsh` | `/knowledge-distill` | `/knowledge-use` |

安装后保留克隆目录，重启客户端或新开会话。客户端可根据任务描述自动选择 Skill，也可以直接输入表中的命令。DSH 需要启用技能插件，只在开发客户端安装。

默认仅安装 Skill。可选的 `--with-guidance` 会在客户端的用户级指令中加入触发规则。隔离试用与远端挂载见[设计说明](docs/design.zh-CN.md)。

- 更新时在克隆目录执行 `git pull --ff-only`。安装过 Skill 的用户再运行一次安装命令，同步客户端副本。
- 用 `python -B install.py uninstall --client codex` 移除安装，已保存的卡片会保留。
- 用 `python -B -m unittest discover -s tests -p test_mounted.py` 在临时样例库验证授权、检索和按 ID 读取。不会向实际知识库写入示例。
