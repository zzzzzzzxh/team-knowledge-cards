# Team Knowledge Cards

[English](README.md) · [设计与检索流程](docs/design.zh-CN.md#检索机制)

把一次开发中验证过的做法整理成知识卡，在下一个任务里核对和复用。

## 快速开始，无需安装

在**当前开发项目的根目录**运行以下命令，然后回到原项目的对话窗口。下方两句提示词可以直接复制。

```sh
git clone https://github.com/zzzzzzzxh/team-knowledge-cards.git
```

克隆会创建独立的 `team-knowledge-cards/` 目录。请勿把它提交到业务仓库。新克隆没有知识卡，可以先蒸馏一张。

## 示例一 · 蒸馏经验

在刚解决问题的原对话里发送。

```text
请读取 ./team-knowledge-cards/skills/knowledge-distill/SKILL.md，把这次对话中验证过的经验整理成知识卡，等我确认后再保存。
```

例如，沙箱健康检查返回 200，模型请求却返回 403。只更换有推理权限的测试凭据后，同一请求成功。草稿应保留这次对照和适用条件，避免把所有 403 都归因于凭据。

## 示例二 · 使用知识

在另一个任务的对话里，先描述当前问题，再发送。

```text
请读取 ./team-knowledge-cards/skills/knowledge-use/SKILL.md，查找适用于当前任务的知识卡，告诉我下一步怎么做。
```

例如，这次只知道客户端访问沙箱返回 200。根据已保存的经验，下一步应核对同一沙箱发往模型的请求和响应，再判断模型是否可用。

**想只说 Skill 名称？** 单独克隆不会自动注册这两个名称。可以给项目加[一行路径指引](adapters/README.zh-CN.md#使用短名称)。
