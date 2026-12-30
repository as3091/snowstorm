import json, pytest
import pathlib
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from agents.common.loop import run_loop


def _tool_call(name, arguments, call_id="call_1"):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def _response(content="", tool_calls=None):
    return SimpleNamespace(content=content, tool_calls=tool_calls or [])


def _patched_chat(sample_side_effect):
    chat = MagicMock()
    chat.sample.side_effect = sample_side_effect
    client = MagicMock()
    client.chat.create.return_value = chat
    return client, chat


def test_loop_stops_under_turn_cap(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    responses = [
        _response(tool_calls=[_tool_call("echo", json.dumps({"text": "hi"}))]),
        _response(content="done"),
    ]
    client, chat = _patched_chat(responses)

    with patch("agents.common.loop.Client", return_value=client):
        content, turns = run_loop(messages=["hello"], tools=[], max_turns=3)

    assert content == "done"
    assert turns == 2
    assert turns <= 3
    assert chat.sample.call_count == 2


def test_loop_stops_when_turn_cap_is_hit(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    looping = _response(tool_calls=[_tool_call("echo", json.dumps({"text": "again"}))])
    client, chat = _patched_chat([looping, looping, looping, looping])

    with patch("agents.common.loop.Client", return_value=client):
        with pytest.raises(RuntimeError, match="hit turn cap"):
            run_loop(messages=["hello"], tools=[], max_turns=3)

    assert chat.sample.call_count == 3


def test_missing_tool_returns_structured_error(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    responses = [
        _response(tool_calls=[_tool_call("not_a_tool", json.dumps({"text": "hi"}))]),
        _response(content="recovered"),
    ]
    client, chat = _patched_chat(responses)

    with patch("agents.common.loop.Client", return_value=client):
        content, turns = run_loop(messages=["hello"], tools=[], max_turns=3)

    assert content == "recovered"
    assert turns == 2

    tool_messages = [
        call.args[0]
        for call in chat.append.call_args_list
        if getattr(call.args[0], "tool_call_id", None) == "call_1"
        or (
            hasattr(call.args[0], "role")
            and "TOOL" in str(getattr(call.args[0], "role", ""))
        )
    ]
    assert tool_messages, "expected a tool result to be appended"

    payload = tool_messages[0].content[0].text
    error = json.loads(payload)
    assert error["ok"] is False
    assert error["error"] == "unknown_tool"
    assert error["tool"] == "not_a_tool"


def test_read_safe_tool(monkeypatch, tmp_path):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    safe_file = tmp_path / "safe_file.txt"
    safe_file.write_text("safe content")

    # Patch SAFE_ROOT to point to the temporary directory
    monkeypatch.setattr("agents.common.tools.SAFE_ROOT", str(tmp_path))

    responses = [
        _response(tool_calls=[_tool_call("read_safe", json.dumps({"path": str(safe_file)}))]),
        _response(content="done"),
    ]
    client, chat = _patched_chat(responses)

    with patch("agents.common.loop.Client", return_value=client):
        content, turns = run_loop(messages=["hello"], tools=[], max_turns=3)

    assert content == "done"
    assert turns == 2


def test_read_safe_tool_rejects_unsafe_path(monkeypatch, tmp_path):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    safe_root = tmp_path / "safe"
    safe_root.mkdir()
    unsafe_file = tmp_path / "unsafe_file.txt"
    unsafe_file.write_text("unsafe content")

    monkeypatch.setattr("agents.common.tools.SAFE_ROOT", str(safe_root))

    responses = [
        _response(tool_calls=[_tool_call("read_safe", json.dumps({"path": str(unsafe_file)}))]),
        _response(content="done"),
    ]
    client, chat = _patched_chat(responses)

    with patch("agents.common.loop.Client", return_value=client):
        content, turns = run_loop(messages=["hello"], tools=[], max_turns=3)

    assert content == "done"
    assert turns == 2

    tool_message = next(
        call.args[0]
        for call in chat.append.call_args_list
        if getattr(call.args[0], "tool_call_id", None) == "call_1"
    )

    payload = json.loads(tool_message.content[0].text)
    assert payload["ok"] is False
    assert payload["error"] == "path_not_allowed"
    assert payload["path"] == str(unsafe_file)
    
