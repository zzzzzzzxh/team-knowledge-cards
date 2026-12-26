# Team Knowledge Cards

[English](README.md) · [浏览知识卡](knowledge/) · [离线练习](docs/onboarding.zh-CN.md)

把一次开发对话中验证过的经验留给下一次排查。每张知识卡都有中英文两个版本，记录适用条件、判断依据和验证方法。

- **[knowledge-distill](skills/knowledge-distill/SKILL.zh-CN.md)** 在解决问题的原对话里，把有证据的经验整理成知识卡。
- **[knowledge-use](skills/knowledge-use/SKILL.zh-CN.md)** 在新的任务里查找相关卡片，结合当前项目判断下一步怎么做。

## 快速开始

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
```

多个项目可以共用这一份知识库。只要 Agent 能读取本地文件，就可以直接使用。下文的路径相对于仓库根目录。在其他项目的对话里，把 `skills/.../SKILL.md` 换成本机对应文件的完整路径即可。也可以[配置客户端按名称调用](adapters/README.zh-CN.md)。

## 示例一 · 从对话蒸馏知识卡

你和 Agent 在排查 uni-agent 的 SWE 任务时，从源码里确认了一条容易忽略的规则。训练和评估即使挂载了同一个 Sidecar，也可能因为镜像映射不同，最终在不同的任务镜像里运行。

继续在**原对话**里发送这句话。

```text
请读 skills/knowledge-distill/SKILL.md，把这次对话中验证过的经验分别整理成中英文知识卡，写清适用条件、证据和验证方法，先给我看草稿。
```

**生成的卡片示例** · [先解析任务镜像，再验证挂载工具](knowledge/sandbox/resolve-sidecar-task-image.zh-CN.md)

> **适用条件**　SWE 任务在支持镜像挂载的非本地沙箱中运行，任务镜像和工具镜像分开配置。
>
> **判断依据**　[`image_map` 作用于任务镜像](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/docs/source/concepts/sandbox.md#L52-L69)，按顺序采用[第一条匹配的规则](https://github.com/verl-project/uni-agent/blob/be7acb0039dc4302ceb19c1c04cf3c085641d76a/uni_agent/sandbox/base.py#L204-L214)。
>
> **验证方法**　分别核对训练和评估实际启动的任务镜像，在各自环境中运行同一个工具操作。

核对草稿和保存位置后，确认要保存的卡片。内部资料只放在获准的私有知识库里。

## 示例二 · 在新任务里使用知识卡

几天后，另一位开发人员遇到类似问题。即使没看过原对话、也不知道卡片名称，仍然可以在**当前项目的对话**里直接提问。

```text
请读 skills/knowledge-use/SKILL.md，查一下团队知识卡。uni-agent 训练和评估挂载了同一个 Sidecar，训练能跑，评估却启动失败。先查哪里？请引用依据，告诉我还缺什么证据。
```

**回答示例**

> 先对比两边实际启动的任务镜像。根据[任务镜像映射卡](knowledge/sandbox/resolve-sidecar-task-image.zh-CN.md)，同一个 Sidecar 可以挂到不同的运行环境里。
>
> 请提供训练和评估各一条沙箱启动记录，以及评估侧第一条报错。如果镜像不同，先在评估镜像中复现失败的工具命令。如果镜像相同，再对比挂载路径和启动命令。仅凭目前的信息还不能确定根因。

[日常使用与排障](docs/usage.zh-CN.md) · [样例来源](docs/sources.zh-CN.md) · [贡献与维护](CONTRIBUTING.zh-CN.md) · [设计](docs/design.zh-CN.md) · [评测](evals/README.zh-CN.md)
