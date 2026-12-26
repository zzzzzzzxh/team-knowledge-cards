## Claude Code 开发客户端

单独的入口使用 `/knowledge-use` 和 `/knowledge-distill`，整仓插件使用 `/team-knowledge-cards:knowledge-use` 和 `/team-knowledge-cards:knowledge-distill`。自动调用时结合技能描述与当前生效的全局指令。优先查看主会话，已启用的 Auto Memory 可用于寻找线索，结论仍需核对实际结果。

仅在宿主已提供 Agent SDK 时通过 `getSessionMessages` 或 `get_session_messages` 读取获准的指定会话，否则使用开发人员选定的导出。按 `tool_use.id` 与 `tool_result.tool_use_id` 配对。封装在用户消息里的工具结果仍属于工具输出。不要假定分支会话拥有父会话的历史。禁止扫描会话目录或绕过已关闭的记忆功能。
