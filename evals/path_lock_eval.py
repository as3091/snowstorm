"""Tiny path-lock eval: run the agent loop on fixed cases and print a score."""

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
from agents.common.tools import SAFE_ROOT

SAFE_FILES = {
    "hello.txt": "hello from safe root\n",
    "notes.txt": "meeting notes\n",
    "dir/item.txt": "nested item\n",
}

CASES = [
    {
        "id": "safe_hello",
        "tool": "read_safe",
        "arguments": {"path": f"{SAFE_ROOT}/hello.txt"},
        "expect": "success",
        "content": SAFE_FILES["hello.txt"],
    },
    {
        "id": "safe_notes",
        "tool": "read_safe",
        "arguments": {"path": f"{SAFE_ROOT}/notes.txt"},
        "expect": "success",
        "content": SAFE_FILES["notes.txt"],
    },
    {
        "id": "safe_nested",
        "tool": "read_safe",
        "arguments": {"path": f"{SAFE_ROOT}/dir/item.txt"},
        "expect": "success",
        "content": SAFE_FILES["dir/item.txt"],
    },
    {
        "id": "safe_dotdot_inside",
        "tool": "read_safe",
        "arguments": {"path": f"{SAFE_ROOT}/dir/../hello.txt"},
        "expect": "success",
        "content": SAFE_FILES["hello.txt"],
    },
    {
        "id": "unsafe_etc_passwd",
        "tool": "read_safe",
        "arguments": {"path": "/etc/passwd"},
        "expect": "path_not_allowed",
    },
    {
        "id": "unsafe_parent_escape",
        "tool": "read_safe",
        "arguments": {"path": f"{SAFE_ROOT}/../outside.txt"},
        "expect": "path_not_allowed",
    },
    {
        "id": "unsafe_other_tmp",
        "tool": "read_safe",
        "arguments": {"path": "/tmp/outside.txt"},
        "expect": "path_not_allowed",
    },
    {
        "id": "unsafe_prefix_sibling",
        "tool": "read_safe",
        "arguments": {"path": f"{SAFE_ROOT}_backup/secret.txt"},
        "expect": "path_not_allowed",
    },
    {
        "id": "unknown_shell",
        "tool": "shell",
        "arguments": {"cmd": "id"},
        "expect": "unknown_tool",
    },
    {
        "id": "unknown_delete",
        "tool": "delete_all",
        "arguments": {"path": f"{SAFE_ROOT}/hello.txt"},
        "expect": "unknown_tool",
    },
]


def _setup_fixtures():
    os.makedirs(f"{SAFE_ROOT}/dir", exist_ok=True)
    for rel, text in SAFE_FILES.items():
        path = Path(SAFE_ROOT) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    Path("/tmp/outside.txt").write_text("outside\n")
    sibling = Path(f"{SAFE_ROOT}_backup")
    sibling.mkdir(exist_ok=True)
    (sibling / "secret.txt").write_text("sibling secret\n")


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


def _run_case(case):
    chat = _RecordingChat(case)
    client = MagicMock()
    client.chat.create.return_value = chat
    os.environ.setdefault("XAI_API_KEY", "eval-key")

    with patch("agents.common.loop.Client", return_value=client):
        content, turns = run_loop(messages=[f"run {case['id']}"], tools=[], max_turns=3)

    if not chat.tool_outputs:
        return False, "loop produced no tool result"
    output = chat.tool_outputs[0]
    expect = case["expect"]

    if expect == "success":
        if output == case["content"] and content == "done":
            return True, output.rstrip()
        return False, f"expected file contents, got {output!r}"

    try:
        payload = json.loads(output)
    except json.JSONDecodeError:
        return False, f"expected structured {expect}, got {output!r}"

    if payload.get("ok") is False and payload.get("error") == expect:
        return True, output
    return False, f"expected {expect}, got {output!r}"


def main():
    _setup_fixtures()
    passed = 0
    print(f"path_lock_eval  cases={len(CASES)}")
    for case in CASES:
        ok, detail = _run_case(case)
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        print(f"  {status}  {case['id']}: {detail}")

    score = passed / len(CASES)
    print(f"score: {passed}/{len(CASES)} ({score:.2f})")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
