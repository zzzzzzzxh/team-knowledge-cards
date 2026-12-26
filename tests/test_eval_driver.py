"""Test receipt handling without a login or a model request."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
from driver import decode


class ReceiptTest(unittest.TestCase):
    def test_exit_zero_is_not_evidence_of_a_completed_answer(self):
        msg = {"type": "item.completed", "item": {"type": "agent_message", "text": "check"}}
        as_stream = lambda *events: b"\n".join(json.dumps(x).encode() for x in events)
        with self.assertRaises(ValueError):
            decode(as_stream(msg), 0)
        end = {"type": "turn.completed", "usage": {"input_tokens": 50}}
        answer, detail = decode(as_stream(msg, end), 0)
        self.assertEqual(answer, "check")
        self.assertEqual(detail["usage"]["input_tokens"], 50)
        unexpected = {"type": "item.completed", "item": {"type": "command_execution"}}
        with self.assertRaises(ValueError):
            decode(as_stream(unexpected, msg, end), 0)
        wrapper = {"type":"item.completed", "item":{"type":"tool_call", "tool":"exec"}}
        read = {"type":"item.completed", "item":{"type":"mcp_tool_call",
                                                "server":"workspace", "tool":"read_text"}}
        self.assertEqual(decode(as_stream(wrapper, read, msg, end), 1)[1]["calls"], ["read_text"])
        with self.assertRaises(ValueError):
            decode(as_stream(wrapper, read, msg, end), 2)
        unknown = {"type": "item.completed", "item": {"type": "mcp_tool_call",
                   "server": "workspace", "tool": "write"}}
        with self.assertRaises(ValueError):
            decode(as_stream(unknown, msg, end), 0)
