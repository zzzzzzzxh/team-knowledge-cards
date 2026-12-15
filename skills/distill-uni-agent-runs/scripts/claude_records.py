"""Visible records from main-thread Claude Code transcripts and complete SDK messages."""

import json


def _result_text(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(
        part["text"]
        for part in content
        if isinstance(part, dict)
        and part.get("type") == "text"
        and isinstance(part.get("text"), str)
    )


def _visible_input(value):
    # A tool can itself receive SDK content blocks (e.g. an image attachment).
    if isinstance(value, list):
        return [_visible_input(item) for item in value]
    if isinstance(value, dict):
        kind = value.get("type")
        if kind in ("thinking", "redacted_thinking", "image", "document", "base64"):
            return "[non-text block omitted]"
        return {key: _visible_input(item) for key, item in value.items()}
    return value


def parse_claude(row):
    """Return (role, body) pairs in block order; None means another format may apply."""
    if not isinstance(row, dict):
        return None
    role = row.get("type")
    if role not in ("user", "assistant"):
        if "sessionId" in row and "uuid" in row and role in ("system", "attachment", "progress"):
            return []
        if "session_id" in row and role in ("stream_event", "result", "system"):
            return []
        return None
    message = row.get("message")
    if not isinstance(message, dict) or "content" not in message:
        return None
    if message.get("role") != role and not (
        "role" not in message and ("sessionId" in row or "session_id" in row)
    ):
        return None
    if any(row.get(key) for key in ("isMeta", "isCompactSummary", "isSidechain", "parent_tool_use_id")):
        return []
    content = message["content"]
    if isinstance(content, str):
        return [(role, content)] if content.strip() else []
    if not isinstance(content, list):
        return []

    records = []
    for block in content:
        if not isinstance(block, dict):
            continue
        kind = block.get("type")
        if kind == "text":
            text = block.get("text")
            if isinstance(text, str) and text.strip():
                records.append((role, text))
        elif role == "assistant" and kind == "tool_use":
            name = block.get("name") or "[unnamed tool]"
            call_id = block.get("id") or "[missing tool ID]"
            body = f"{name} {call_id}"
            if "input" in block:
                body += "\n" + json.dumps(_visible_input(block["input"]), ensure_ascii=False)
            records.append(("call", body))
        elif role == "user" and kind == "tool_result":
            call_id = block.get("tool_use_id") or "[missing tool ID]"
            status = " is_error=true" if block.get("is_error") is True else ""
            text = _result_text(block.get("content"))
            records.append(("tool", f"{call_id}{status}\n{text}".rstrip()))
    return records
