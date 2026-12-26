"""Find visible transcript records in a local Codex, Claude Code, DSH or role/content JSONL file."""

import argparse
import gzip
import io
import json
import sys
from contextlib import ExitStack
from pathlib import Path

from claude_records import parse_claude
from dsh_records import is_dsh_projection_header, parse_dsh


def open_log(path, stack):
    suffix = path.suffix.lower()
    if suffix == ".gz":
        return stack.enter_context(gzip.open(path, "rt", encoding="utf-8-sig"))
    if suffix in (".zst", ".zstd"):
        try:
            import zstandard
        except ImportError as exc:
            raise ValueError("Reading zstd archives requires the Python zstandard module.") from exc
        source = stack.enter_context(path.open("rb"))
        stream = stack.enter_context(zstandard.ZstdDecompressor().stream_reader(source, read_across_frames=True))
        return stack.enter_context(io.TextIOWrapper(stream, encoding="utf-8-sig"))
    return stack.enter_context(path.open(encoding="utf-8-sig"))


def text_parts(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(part["text"] for part in value if isinstance(part, dict)
                         and part.get("type") in ("input_text", "output_text", "text")
                         and isinstance(part.get("text"), str))
    return ""


def hidden_record(row):
    """Check visibility on supported message envelopes, never on arbitrary tool input."""
    envelopes = [row, row.get("payload"), row.get("message")]
    event = row.get("event") if row.get("type") == "session_event" else row
    if isinstance(event, dict) and isinstance(event.get("data"), dict):
        data = event["data"]
        envelopes.extend((event, data, data.get("message")))
    flags = ("isMeta", "isCompactSummary", "isSidechain", "parent_tool_use_id")
    return any(
        item.get("channel") in ("analysis", "reasoning", "thinking")
        or item.get("type") in ("thinking", "redacted_thinking", "reasoning")
        or any(item.get(key) for key in flags)
        for item in envelopes if isinstance(item, dict)
    )


def parse_codex(row):
    if row.get("type") != "response_item":
        return None
    item = row.get("payload", {})
    if not isinstance(item, dict):
        return []
    kind = item.get("type")
    role = item.get("role")
    if kind == "message" and role in ("user", "assistant"):
        return [(role, text_parts(item.get("content")))]
    if kind in ("function_call", "custom_tool_call"):
        args = item.get("arguments", item.get("input", ""))
        return [("call", f"{item.get('name', '')} {item.get('call_id', '')}\n{text_parts(args)}")]
    if kind in ("function_call_output", "custom_tool_call_output"):
        return [("tool", f"{item.get('call_id', '')}\n{text_parts(item.get('output'))}")]
    return []


def parse_messages(row):
    """Portable interchange: one explicit role and a string content per JSONL row."""
    role = row.get("role")
    content = row.get("content")
    if role not in ("user", "assistant", "call", "tool") or not isinstance(content, str):
        return None
    # A native event can also carry role/content. Never reinterpret hidden,
    # forked or bookkeeping events as portable transcript messages.
    if row.get("type") not in (None, "message", role):
        return []
    if role in ("call", "tool"):
        call_id = row.get("call_id") or row.get("tool_call_id")
        identity = " ".join(str(v) for v in (row.get("name"), call_id) if v)
        if identity:
            content = identity + "\n" + content
    return [(role, content)]


PARSERS = {"codex": parse_codex, "claude": parse_claude, "dsh": parse_dsh,
           "messages": parse_messages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--format", choices=("auto", *PARSERS), default="auto",
                        help="Default: detect the envelope on each line; 'messages' accepts role/content JSONL")
    parser.add_argument("--find", default="", help="Case-insensitive literal text")
    parser.add_argument("--locations-only", action="store_true",
                        help="Print matching line/block numbers and roles without timestamps or excerpts")
    parser.add_argument("--start", type=int, default=1, help="First raw JSONL line, inclusive")
    parser.add_argument("--end", type=int, help="Last raw JSONL line, inclusive")
    parser.add_argument("--start-block", type=int, default=1,
                        help="First visible block on the starting line (for paginating multi-block messages)")
    parser.add_argument("--role", choices=("user", "assistant", "call", "tool"))
    parser.add_argument("--limit", type=int, default=30, help="Maximum matching records to display")
    parser.add_argument("--max-chars", type=int, default=700, help="Excerpt width per record")
    args = parser.parse_args()
    if min(args.start, args.start_block, args.limit, args.max_chars) < 1 or (
        args.end is not None and args.end < args.start
    ):
        parser.error("Limits must be positive and --end must be at least --start.")

    try:
        show_records(args)
    except Exception as error:
        # The CLI must keep tracebacks and input bytes out of location results,
        # including decoder-specific failures such as zlib.error and ZstdError.
        if args.locations_only:
            sys.exit("Cannot read the selected export. Check access, encoding, compression and format version.")
        sys.exit(str(error))


def show_records(args):
    shown = 0
    recognized = False
    checked = False
    projected = args.format == "dsh"
    last_projection_text = None
    readers = PARSERS.values() if args.format == "auto" else (PARSERS[args.format],)
    with ExitStack() as stack:
        for line_no, line in enumerate(open_log(args.path.expanduser(), stack), 1):
            if args.end is not None and line_no > args.end:
                break
            if not line.strip():
                continue
            if line_no < args.start:
                # A slice still needs the DSH format or version from its session header.
                if args.format in ("auto", "dsh") and '"session"' in line and (
                    '"version"' in line or ('"sessionId"' in line and '"cwd"' in line)
                ):
                    try:
                        header = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(header, dict) and header.get("type") == "session":
                        parse_dsh(header)
                        projected = projected or is_dsh_projection_header(header)
                continue
            checked = True
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_no}: {exc.msg}. Give text or Markdown transcripts directly to the agent.") from exc
            if not isinstance(row, dict):
                continue
            if hidden_record(row):
                recognized = True
                continue
            if is_dsh_projection_header(row):
                projected = True
                last_projection_text = None
            for read in readers:
                records = read(row, projected=projected) if read is parse_dsh else read(row)
                if records is not None:
                    recognized = True
                    if read is parse_dsh and projected and row.get("type") in ("text", "final") and records:
                        body = records[0][1]
                        if row["type"] == "final" and body == last_projection_text:
                            records = []
                        last_projection_text = body
                    break
            else:
                continue
            for block_no, (role, body) in enumerate(records, 1):
                if line_no == args.start and block_no < args.start_block:
                    continue
                if args.role and role != args.role:
                    continue
                match = body.lower().find(args.find.lower())
                if not body or match < 0:
                    continue
                if shown == args.limit:
                    print(f"More matches. Resume with --start {line_no} --start-block {block_no}.", file=sys.stderr)
                    return
                shown += 1
                if args.locations_only:
                    print(f"L{line_no}#{block_no} {role}")
                    continue
                begin = max(0, match - max(0, args.max_chars - len(args.find)) // 3)
                end = begin + args.max_chars
                excerpt = ("…" if begin else "") + body[begin:end] + ("…" if end < len(body) else "")
                has_identity = read is not parse_messages or any(
                    row.get(key) for key in ("name", "call_id", "tool_call_id")
                )
                if begin and role in ("call", "tool") and has_identity:
                    identity, split, _ = body.partition("\n")
                    if split and begin > len(identity) and len(identity) < 180:
                        excerpt = identity + "\n" + excerpt
                nested = row.get("event")
                event = nested if row.get("type") == "session_event" and isinstance(nested, dict) else row
                stamp = row.get("timestamp") or row.get("ts") or event.get("time", "")
                print(f"L{line_no}#{block_no} {stamp} {role}\n{excerpt}\n")
    if checked and not recognized:
        raise ValueError("No recognized transcript events in this range. Check --format, widen the range, or supply a speaker-labelled text export.")
    if not shown:
        print("No matching visible records in this range.", file=sys.stderr)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
