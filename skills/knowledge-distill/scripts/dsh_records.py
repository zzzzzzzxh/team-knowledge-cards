"""Read visible messages from DeepSeek Harness sessions and headless JSON output."""

import json


def is_dsh_projection_header(row):
    """The headless --json session header identifies otherwise ambiguous text events."""
    return (isinstance(row, dict) and row.get("type") == "session"
            and isinstance(row.get("sessionId"), str) and isinstance(row.get("cwd"), str))


def _blocks(content):
    if isinstance(content, list):
        return [block for block in content if isinstance(block, dict)]
    return []


def _text(content):
    return "\n".join(block["text"] for block in _blocks(content)
                     if block.get("type") == "text" and isinstance(block.get("text"), str))


def _message_text(role, content):
    body = _text(content)
    return [(role, body)] if body.strip() else []


def _result(call_id, text, is_error):
    if not isinstance(call_id, str) or not call_id:
        return []
    status = " is_error=true" if is_error is True else ""
    return [("tool", f"{call_id}{status}\n{text}".rstrip())]


def _call(name, call_id, arguments):
    if not all(isinstance(value, str) and value for value in (name, call_id)):
        return []
    if not isinstance(arguments, str):
        return []
    return [("call", f"{name} {call_id}\n{arguments}".rstrip())]


def _projection(row):
    # See dsh-headless's projectJsonRun. The CLI suppresses an identical final echo.
    kind = row.get("type")
    if kind in ("text", "final") and isinstance(row.get("text"), str) and row["text"].strip():
        records = [("assistant", row["text"])]
    elif kind == "tool_call":
        arguments = row.get("input", "")
        if not isinstance(arguments, str):
            arguments = json.dumps(arguments, ensure_ascii=False)
        records = _call(row.get("tool"), row.get("callId"), arguments)
    elif kind == "tool_result" and isinstance(row.get("result", ""), str):
        records = _result(row.get("callId"), row.get("result", ""), row.get("status") == "error")
    else:
        return []
    if row.get("truncated") is True:
        return [(role, body + "\n[truncated by DSH]") for role, body in records]
    return records


def parse_dsh(row, *, projected=False):
    """Return visible (role, body) records, [] for bookkeeping, or None for other input.

    Set projected for records after a headless --json header. Native sessions
    use the assembled message and dispatch records, including in v0/v1 logs
    where the writer can also pack the duplicate streaming chunks.
    """
    if not isinstance(row, dict):
        return None
    if is_dsh_projection_header(row):
        return []
    kind = row.get("type")
    if projected and kind in ("status", "thinking", "text", "tool_call", "tool_result", "final", "error"):
        return _projection(row)
    if kind == "session_event" and isinstance(row.get("sessionId"), str):
        # The upstream snapshot driver wraps raw session events this way.
        event = row.get("event")
        if not isinstance(event, dict):
            return []
        row, kind = event, event.get("type")
    if kind == "session" and "version" in row and "id" in row:
        version = row["version"]
        if type(version) is not int or not 0 <= version <= 4:
            raise ValueError(f"Unsupported DSH session version {version!r}; "
                             "supply a speaker-labelled export from the matching DSH release.")
        return []
    if kind in ("text-chunks", "tool-call-chunks", "reasoning-chunks") and "seq0" in row:
        return []
    data = row.get("data")
    if not isinstance(kind, str) or "/" not in kind or not isinstance(data, dict):
        return None
    if isinstance(row.get("surfaceOp"), dict):
        # Compaction can republish a result or context as a surface replacement.
        return []
    if kind == "tool/call":
        return _call(data.get("name"), data.get("callId"), data.get("arguments", ""))
    # Older v0 writers predate message identities. DSH's v0-to-v1 migration
    # also accepts direct content here and both forms of steering/message.
    if kind == "tool/result" and "message" not in data and isinstance(data.get("isError"), bool):
        return _result(data.get("callId"), _text(data.get("content")), data["isError"])
    if kind == "assistant/message" and "message" not in data and isinstance(data.get("provenance"), dict):
        return _message_text("assistant", data.get("content"))
    if kind == "steering/message":
        kind, data = "user/message", data.get("message", data)
        if not isinstance(data, dict):
            return []
    message = data if kind == "user/message" else data.get("message")
    if not isinstance(message, dict) or not isinstance(message.get("source"), dict):
        return []
    source = message["source"].get("kind")
    role = message.get("role", "user" if kind == "user/message" else None)
    content = message.get("content")
    if (kind, role, source) in (("user/message", "user", "user"),
                                 ("assistant/message", "assistant", "model")):
        # The explicit tool/call record is authoritative; avoid duplicating the
        # copy of its arguments in the assembled assistant message and stream.
        return _message_text(role, content)
    if kind != "tool/result" or source != "tool":
        return []
    if role == "tool":
        return _result(message.get("toolCallId"), _text(content), message.get("isError"))
    if role == "user":
        results = []
        for block in _blocks(content):
            if block.get("type") == "tool-result":
                results.extend(_result(block.get("toolCallId"), _text(block.get("content")),
                                       block.get("isError")))
        return results
    return []
