# Team Knowledge Cards

[English](README.md) · [日常使用](docs/usage.zh-CN.md) · [客户端配置](adapters/README.zh-CN.md) · [样例来源](docs/sources.zh-CN.md) · [设计](docs/design.zh-CN.md) · [评测](evals/README.zh-CN.md) · [同事上手与验证](docs/onboarding.zh-CN.md)

把研发中的判断、证据和失效条件写进同一张卡，在其他项目里按需复用。

> **验证状态 · 2026-12-26 · 仅供试用**
>
> Claude Code 真实调用受 **HTTP 401** 阻塞。DSH 尚无真实模型推理。安装检查通过不代表客户端端到端通过。
>
> **独立自然留出任务为 0。** 24 次 Codex 探索性对照中，新旧 Skill 自然触发组共 12 次，**读取卡片正文 0 次**。不能把任务差异归因于卡片，也没有证据宣称提效或 SOTA。
>
> [查看 24 次历史汇总与失败计数](docs/validation.zh-CN.md) · [另看带可选指导的事后补测](docs/guidance.zh-CN.md)

## 先试两句话

把示例目录替换为本机仓库的绝对路径。只要客户端能读取对应文件，就可以直接使用，无需安装。

**复用经验**时，在遇到问题的项目里发这句。

```text
请读 D:/tools/team-knowledge-cards/skills/knowledge-use/SKILL.md，工具镜像带了 Python，能直接把 python 放进 executable_paths 吗？请引用来源，并告诉我在当前环境里先查什么。
```

**沉淀经验**时，在解决问题的原对话里发这句。

```text
请读 D:/tools/team-knowledge-cards/skills/knowledge-distill/SKILL.md，把这次对话中有证据的决定分别整理成双语知识卡，重复的只提修订，缺证的跳过，先给我看草稿，不落盘。
```

## 只克隆一次

已有工作副本时跳过克隆。先确认当前版本包含 `demo.py` 和两份 `SKILL.md`，再从仓库根目录运行演示。若缺少这些文件，先与维护者核对目标分支或版本。

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git "$HOME/team-knowledge-cards"
cd "$HOME/team-knowledge-cards"
```

确认当前版本包含 `demo.py` 后，再运行演示。

```sh
python -IB -X utf8 demo.py
```

离线演示只需 Python 3.9 及以上版本和标准库。看到四个卡片 ID 和 `OK` 即表示样例检查通过。无需登录，不改客户端设置。

第一句会用到[解释器冲突卡](knowledge/sandbox/avoid-overriding-task-python.zh-CN.md)。先查任务当前使用哪个解释器，再判断映射是否会覆盖它。第二句可以先限定只读[练习材料](examples/observations.md)，再用获准的项目材料练习。

[日常使用指南](docs/usage.zh-CN.md)说明如何复核草稿、验证出处、一次配置多个客户端，以及更新和回滚。

[贡献与删除流程](CONTRIBUTING.zh-CN.md) · [方法与版本](docs/methods.zh-CN.md) · [对照评测](evals/paired.zh-CN.md)
