## DeepSeek Harness 开发客户端

启用技能插件并允许用户调用时使用 `/knowledge-use` 和 `/knowledge-distill`。检查同名宿主命令冲突。自动选择还需允许模型调用。宿主已注入正文时直接使用，避免重复加载。适配仅用于开发侧，不改动训练沙箱。

先看当前会话和获准且已启用的记忆服务。宿主提供会话查询接口时，`ctx.sessionQuery.readSurface(id)` 可读有效上下文，`ctx.sessionQuery.readSession(id)` 可核对指定会话的原始事件。否则使用指定导出。区分训练题面和开发人员指令，对压缩重发或流式重复的事件去重。禁止扫描会话目录或绕过已关闭的记忆功能。
