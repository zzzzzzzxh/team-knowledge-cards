## Codex 开发客户端

先核对 `/skills`。托管副本使用 `$knowledge-use` 和 `$knowledge-distill`。本版直接克隆或链接的入口带插件名称，使用 `$team-knowledge-cards:knowledge-use` 和 `$team-knowledge-cards:knowledge-distill`。单独输入斜杠名称可能无法识别。自动调用时结合技能描述与当前生效的全局指令。

先看当前可见的对话和已获授权的产物。宿主已开启记忆时，可用其提供的内容定位证据。对于开发人员选定的线程，宿主提供接口时可用 `thread/turns/list` 和 `thread/items/list` 分页读取，将工具调用与结果配对。接口不可用时，仅在必要时请求指定的会话导出。禁止扫描历史目录或绕过已关闭的记忆功能。
