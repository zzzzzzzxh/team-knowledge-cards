# 三端共用一份仓库

[English](README.md) · [按路径直接使用](../README.zh-CN.md) · [日常使用与回滚](../docs/usage.zh-CN.md)

注册是可选步骤。从仓库根目录先预览目标位置。只管理一个客户端时，把 `all` 换为 `codex`、`claude` 或 `dsh`。已直接扫描本仓库的客户端无需重复安装。

```sh
python -B install.py install --client all --link --dry-run
python -B install.py install --client all --link
python -B install.py status --client all
```

链接指向原仓库，请保留原目录。若要复制受管入口，首次安装时省略 `--link`，每次更新后重跑同一安装命令。两种模式共用仓库内的卡片和工具。状态会检查本地安装和必要的 `tools/knowledge.py`，工具缺失、被重定向、为空或不可读时，状态检查和安装均失败，仍可卸载。Windows 拒绝创建目录联接时，处理权限问题或重试复制模式。切换模式前，保留已有的非托管文件并处理冲突。

| 客户端 | 默认用户目录 | 链接模式下可查找的入口 |
|---|---|---|
| [Codex](codex/runtime.zh-CN.md) | `$CODEX_HOME/skills` 或 `~/.codex/skills` | `$team-knowledge-cards:knowledge-use`、`$team-knowledge-cards:knowledge-distill` |
| [Claude Code](claude/runtime.zh-CN.md) | `~/.claude/skills` | `/knowledge-use`、`/knowledge-distill` |
| [DSH](dsh/runtime.zh-CN.md) | `~/.dsh/skills` | `/knowledge-use`、`/knowledge-distill` |

安装器读取 `CODEX_HOME`、`CLAUDE_CONFIG_DIR` 和 `DSH_HOME`。Claude Code 直接加载整仓插件时可能带 `team-knowledge-cards:` 前缀。Codex 复制模式可能使用短名。DSH 只需在开发会话启用技能插件。若自定义目录已包含本仓库的 `skills/`，不要重复链接。

重开客户端，以实际清单为准。安装器状态只反映本地文件。再让客户端读取一张卡并返回出处。如果清单里没有相应的 Skill，请复制本机仓库中对应的 `SKILL.md` 完整路径，替换[首页示例](../README.zh-CN.md)中的相对路径。读取文件和执行 Python 需要分别具备相应权限。

## 移除受管入口

移动仓库前，在原仓库中先预览，再移除。

```sh
python -B install.py uninstall --client all --dry-run
python -B install.py uninstall --client all
```

保留仓库与已保存的卡片。手工添加的扫描路径需单独移除，然后重启客户端。若直接把仓库放在技能扫描目录下，请先解除链接，再把仓库移出扫描目录。

## 自动选择不稳定时

先确认当前会话的技能清单，检查是否有相近的通用审查技能。用普通业务题观察工具回执，读了指南也要单独确认是否读了卡片。默认只注册入口。若个人环境明确允许增加全局使用说明，可以额外预览下面的可选项。

```sh
python -B install.py install --client codex --link --with-guidance --dry-run
```

去掉 `--dry-run` 会写入受管提示块，并影响该客户端其他项目。只有同意这项影响时才启用。更新时保留同一组参数，卸载前确认预览只涉及受管项。它是模型选用知识的指引，不能保证触发，也不扩大文件权限。不能更改个人配置时，直接读绝对路径，或手工运行 `tools/knowledge.py brief`。
