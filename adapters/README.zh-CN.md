# 客户端使用说明

每个开发客户端在用户级发现两个 Skill，英文和中文文件同目录，只有 `SKILL.md` 作为发现入口。安装器将 [Codex](codex/runtime.zh-CN.md)、[Claude Code](claude/runtime.zh-CN.md) 或 [DSH](dsh/runtime.zh-CN.md) 各自的读取规则和工具库位置附到安装副本末尾。`tools/` 和 `adapters/` 相对工具库根目录。蒸馏 Skill 自带 `templates/` 目录。安装后保留该目录。两个 Skill 都可在权限范围内读取当前项目之外的知识库。

| 客户端 | 默认用户级位置 | 显式调用 | 获准读取历史的途径 |
|---|---|---|---|
| Codex | `~/.codex/skills` 和生效的 `AGENTS.override.md` 或 `AGENTS.md` | `$knowledge-use`、`$knowledge-distill`，或从 `/skills` 选择 | 当前对话、已开启的宿主记忆、宿主接口指定的线程或明确选择的 rollout 导出 |
| Claude Code | `~/.claude/skills` 和 `~/.claude/CLAUDE.md` | `/knowledge-use`、`/knowledge-distill` | 主会话、已开启的 Auto Memory、宿主 SDK 读取指定消息或显式导出 |
| DeepSeek Harness | `~/.dsh/skills` 和 `~/.dsh/AGENTS.md` | 启用技能插件后使用 `/knowledge-use` 和 `/knowledge-distill` | 当前会话、已启用的记忆服务、指定会话查询或显式导出的事件 |

客户端可覆盖默认主目录，测试时用 `--home` 隔离。安装前检查同名冲突。本次试验中，Codex CLI 0.152.0 非交互入口输入斜杠命令未注入正文，请使用原生美元符号提及。Claude Code 和 DSH 要开放用户调用权限。模型自动选用和显式调用是两项能力。在目录里看见 Skill 不代表已经完成推理。

从当前会话开始，只有已启用的原生记忆才作为线索，不代替用户开启。依据以获准访问的材料为准。仅在影响判断时再读取指定历史。没有对应接口时可请用户指定导出文件或标明角色的片段。禁止将私有记录传给未获准的模型服务。新开 CLI 会话不会自动携带此前的聊天内容。
