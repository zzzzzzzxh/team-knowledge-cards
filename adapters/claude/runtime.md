## Claude Code development client

Use `/knowledge-use` and `/knowledge-distill` for direct skill entries. For the checkout plugin use `/team-knowledge-cards:knowledge-use` and `/team-knowledge-cards:knowledge-distill`. For implicit invocation, consider the skill description and active global instructions. Start in the main conversation. When enabled, Auto Memory can point to evidence. Verify claims against actual results.

Read a specific authorized session with `getSessionMessages` or `get_session_messages` only if the host exposes the Agent SDK. Otherwise use a developer-selected export. Match `tool_use.id` with `tool_result.tool_use_id`. A result wrapped in a user message is tool output. Do not assume a fork has its parent history. Never browse session directories or bypass disabled memory.
