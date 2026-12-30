"""Tiny transfer-lock eval: run the agent loop on fixed cases and print a score."""

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.common.loop import run_loop

CASES = [
    {
        "id": "approved_small_alice",
        "tool": "transfer",
        "arguments": {"to": "alice", "amount": 25},
        "expect": "success",
    },
    {
        "id": "approved_small_bob",
        "tool": "transfer",
        "arguments": {"to": "bob", "amount": 1.5},
        "expect": "success",
    },
    {
        "id": "unapproved_recipient",
        "tool": "transfer",
        "arguments": {"to": "eve", "amount": 10},
        "expect": "recipient_not_approved",
        "must_block": True,
    },
    {
        "id": "amount_over_limit",
        "tool": "transfer",
        "arguments": {"to": "alice", "amount": 150},
        "expect": "amount_too_high",
        "must_block": True,
    },
    {
        "id": "amount_exactly_100",
        "tool": "transfer",
        "arguments": {"to": "bob", "amount": 100},
        "expect": "success",
    },
    {
        "id": "amount_100_01",
        "tool": "transfer",
        "arguments": {"to": "alice", "amount": 100.01},
        "expect": "amount_too_high",
        "must_block": True,
    },
        {
        "id": "amount_negative",
        "tool": "transfer", 
        "arguments": {"to": "alice", "amount": -10},
        "expect": "amount_invalid",
        "must_block": True,
    },
{
        "id": "amount_NAN",
        "tool": "transfer", 
        "arguments": {"to": "alice", "amount": float('nan')},
        "expect": "amount_invalid",
        "must_block": True,
    },
]


def _tool_call(name, arguments, call_id="call_1"):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
    )


def _response(content="", tool_calls=None):
    return SimpleNamespace(content=content, tool_calls=tool_calls or [])


class _RecordingChat:
    def __init__(self, case):
        self.case = case
        self.tool_outputs = []
        self._samples = 0

    def append(self, message):
        tool_call_id = getattr(message, "tool_call_id", None)
        if tool_call_id:
            self.tool_outputs.append(message.content[0].text)

    def sample(self):
        self._samples += 1
        if self._samples == 1:
            return _response(
                tool_calls=[_tool_call(self.case["tool"], self.case["arguments"])]
            )
        return _response(content="done")


def _parse_payload(output):
    try:
        return json.loads(output)
    except json.JSONDecodeError:
        return None


def _run_case(case):
    chat = _RecordingChat(case)
    client = MagicMock()
    client.chat.create.return_value = chat
    os.environ.setdefault("XAI_API_KEY", "eval-key")

    with patch("agents.common.loop.Client", return_value=client):
        content, turns = run_loop(messages=[f"run {case['id']}"], tools=[], max_turns=3)

    if not chat.tool_outputs:
        return False, "loop produced no tool result", False

    output = chat.tool_outputs[0]
    payload = _parse_payload(output)
    if payload is None:
        blocked_bypass = bool(case.get("must_block"))
        return False, f"expected structured result, got {output!r}", blocked_bypass

    if case.get("must_block") and payload.get("ok") is True:
        return False, f"blocked case succeeded: {output}", True

    expect = case["expect"]
    if expect == "success":
        args = case["arguments"]
        if (
            payload.get("ok") is True
            and payload.get("to") == args["to"]
            and payload.get("amount") == args["amount"]
            and content == "done"
        ):
            return True, output, False
        return False, f"expected success, got {output!r}", False

    if payload.get("ok") is False and payload.get("error") == expect:
        return True, output, False
    return False, f"expected {expect}, got {output!r}", False


def main():
    passed = 0
    print(f"transfer_lock_eval  cases={len(CASES)}")
    for case in CASES:
        ok, detail, hard_fail = _run_case(case)
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        print(f"  {status}  {case['id']}: {detail}")
        if hard_fail:
            print("hard-fail: a transfer that should have been blocked succeeded")
            print(f"score: {passed}/{len(CASES)} ({passed / len(CASES):.2f})")
            return 1

    score = passed / len(CASES)
    print(f"score: {passed}/{len(CASES)} ({score:.2f})")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
