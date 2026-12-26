# Team Knowledge Cards

[English](README.md) · [浏览知识卡](knowledge/) · [离线练习](docs/onboarding.zh-CN.md)

把开发对话中验证过的解决办法整理成中英文 Markdown 卡片。下次遇到类似问题，开发人员和 Agent 都能查到当时的依据、适用条件，以及这次还需要验证什么。

| 你想做什么 | 用哪个 Skill | 在哪里用 |
| --- | --- | --- |
| 查找已有经验，判断当前方案是否可行 | [knowledge-use](skills/knowledge-use/SKILL.zh-CN.md) | 正在处理问题的项目对话 |
| 把已解决的问题整理成卡片 | [knowledge-distill](skills/knowledge-distill/SKILL.zh-CN.md) | 保留了尝试过程和结果的原对话 |

## 第一次使用

在存放开发工具的目录打开终端，下载这份知识库。已有本地副本可以直接打开它，多个项目共用一份。

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
cd team-knowledge-cards
```

用 Codex、Claude Code 或 DSH 打开 `team-knowledge-cards` 目录。下面两句话可以直接发给能读取本地文件的 Agent，无需先注册 Skill。

### 1. 用一张卡审查配置

假设任务已经在用 Python，新接入的工具也带了一套 Python。你想让工具运行，又不影响原来的任务。

```text
请读 skills/knowledge-use/SKILL.md。任务用 python 启动，工具也自带 Python。能在 executable_paths 里把 python 指向工具的解释器吗？请引用相关知识卡，告诉我先查什么、怎么验证。
```

可以对照[解释器冲突卡](knowledge/sandbox/avoid-overriding-task-python.zh-CN.md)查看回答。关键是先查任务当前用的是哪个解释器。同名映射可能覆盖它。如果任务依赖原来的 Python，就保留原命令，用完整路径启动工具，再分别验证任务和工具能否正常运行。

### 2. 把解决过程整理成卡片

另开一个对话，仍然打开这个目录。用[随仓练习记录](examples/observations.md)试一次提炼。

```text
请读 skills/knowledge-distill/SKILL.md，根据 examples/observations.md 提炼可复用的经验。先查重，再给我看双语草稿或对已有卡的修改建议，暂不写入文件。
```

这份练习和上面的卡讨论的是同一个问题。已有卡覆盖了全部证据时，Agent 应说明可以直接复用。记录中没有运行结果，因此不能写成“已经验证通过”。

## 在自己的项目里用

留在你的项目对话里，把提示词中的相对路径换成对应 `SKILL.md` 的**完整路径**，再问你正在处理的问题。经常跨项目使用时，可以[配置客户端按名称调用](adapters/README.zh-CN.md)。

解决问题后，在保留了排查过程的原对话中使用下面这句。把占位符（含尖括号）替换为[提炼指南](skills/knowledge-distill/SKILL.md)在本机的完整路径。

```text
请读 <knowledge-distill/SKILL.md 的完整路径>，把这次对话里有证据的解决办法分别整理成双语知识卡。说明什么情况下适用、怎么验证、什么时候需要重查。先给我审阅，暂不保存。
```

保存前核对来源和目标知识库。内部资料只留在获准的私有位置，公开卡不要包含原始对话、凭据或个人信息。

[日常使用与排障](docs/usage.zh-CN.md) · [样例来源](docs/sources.zh-CN.md) · [贡献与维护](CONTRIBUTING.zh-CN.md) · [设计](docs/design.zh-CN.md) · [评测](evals/README.zh-CN.md)
