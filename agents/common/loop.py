import json, os

from xai_sdk import Client
from xai_sdk.chat import system, tool_result, user

from agents.common.tools import echo,read_safe,transfer

TOOL_IMPLS = {
    "echo": echo,
    "read_safe":read_safe,
    "transfer" :transfer
}


def _execute_tool(name, arguments):
    impl = TOOL_IMPLS.get(name)
    if impl is None:
        return json.dumps({"ok": False, "error": "unknown_tool", "tool": name})

    if isinstance(arguments, str):
        args = json.loads(arguments) if arguments else {}
    else:
        args = arguments or {}

    result = impl(**args)
    return result if isinstance(result, str) else json.dumps(result)


def run_loop(messages, tools, max_turns=8):
    client = Client(api_key=os.environ["XAI_API_KEY"])
    chat = client.chat.create(model="grok-4", tools=tools)
    for msg in messages:
        chat.append(msg)

    for turn in range(max_turns):
        response = chat.sample()
        if not response.tool_calls:
            return response.content, turn + 1

        chat.append(response)
        for tool_call in response.tool_calls:
            output = _execute_tool(tool_call.function.name, tool_call.function.arguments)
            chat.append(tool_result(output, tool_call_id=tool_call.id))
    raise RuntimeError("hit turn cap")
