# Team Knowledge Cards

[English](README.md) · [设计与检索流程图](docs/design.zh-CN.md#检索机制) · [卡片模板](CARD.zh-CN.md) · [客户端适配](adapters/README.zh-CN.md)

把开发对话中验证过的判断，留给下一次工作。一个对话里可能试了四种方法，只有一种成功。**蒸馏**会把有效方法、验证依据和不适用条件写在一起。**使用**会在下一次任务里核对环境和版本，再决定能否复用。

本仓库提供两个 Skill、检索工具和双语模板。**初始知识库为空。** 个人历史对话、私有配置和评测卡片均不随安装分发。不同项目可以共用同一套工具。

## 安装

需要 Git 和 Python 3.9 或更高版本。保留克隆目录，更新和读取工具时会用到。以下命令只安装到一个开发客户端。

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
cd team-knowledge-cards
python -B install.py install --client codex
python -B install.py status --client codex
```

按客户端替换上面两条命令里的 `codex`。安装后重新打开客户端，或开始新会话。DSH 需要启用技能插件，任务沙箱里的 DSH 不需要安装。

| 开发客户端 | 安装参数 | 蒸馏当前对话 | 使用知识 |
|---|---|---|---|
| Codex | `--client codex` | `$knowledge-distill` | `$knowledge-use` |
| Claude Code | `--client claude` | `/knowledge-distill` | `/knowledge-use` |
| DeepSeek Harness | `--client dsh` | `/knowledge-distill` | `/knowledge-use` |

客户端可根据任务描述自主选择 Skill。需要确保调用时，用表中的显式命令。安装命令可选加 `--with-guidance`，会在所选客户端的用户级指令中写入一段触发规则。默认仅安装 Skill。

## 先存一张，再换窗口使用

**第一步，在解决过问题的原对话中输入一句话。** 下面以 Codex 为例。若原会话尚未发现新 Skill，可以先让它读取克隆目录下的 `skills/knowledge-distill/SKILL.zh-CN.md`。

> $knowledge-distill 从本次对话提炼值得复用的经验。按问题拆分，区分失败尝试和已验证方法，展示双语草稿，等我确认再保存。

Agent 会选择主题、查重并给出候选。你可以按编号选择保存、修改或跳过。没有证据时可以一张都不写。首次确认后，默认在克隆目录的 `knowledge/<主题>/` 生成同 ID 的 `.md` 和 `.zh-CN.md`。已有经验可修订或补证。**保存只写本地，不会自动提交。**

**第二步，在另一个任务窗口复用。** 例如，已保存的卡片讨论了探测方向。

> $knowledge-use 客户端访问沙箱返回了 200，能确认沙箱能调用模型吗？结合当前证据说说下一步查什么。

期望看到适用条件、证据出处和可执行的检查。一次入站探活不能证明出站请求成功。未找到合适的卡时，Agent 应说明缺口并继续分析现有材料。

**第三步，检查并共享。** 在工具库根目录执行。

```sh
python -B tools/knowledge.py search "沙箱" --lang zh-CN
python -B tools/knowledge.py check --review
```

只有可公开内容才适合提交到公开仓库。团队私有经验请放入[独立注册的私库](docs/design.zh-CN.md#本地注册示例)，由有权限的开发人员审阅。原始日志、令牌和历史对话留在获准的环境中。

## 更新、移除与验证

```sh
git pull --ff-only
python -B install.py install --client codex
```

要移除安装，运行 `python -B install.py uninstall --client codex`。已保存的卡片保留。旧版用户请改用两个新入口，手动安装的旧 Skill 不会被自动删除。

无需真实对话也可以运行 `python -B -m unittest discover -s tests -p test_mounted.py`。测试用临时样例验证授权、复用检索和按 ID 读取，不向知识库写入示例。独立远端挂载和隔离试用见[设计说明](docs/design.zh-CN.md)。
