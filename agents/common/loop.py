import os
from xai_sdk import Client
from xai_sdk.chat import system,user


def run_loop(messages, tools, max_turns=8):
    client = Client(api_key=os.environ["XAI_API_KEY"])
    chat = client.chat.create(model="grok-4", tools=tools)
    for msg in messages:
        chat.append(msg)
    
    for turn in range(max_turns):
        response = chat.sample()
        if not response.tool_calls:
            return response.content, turn + 1
        # execute tools, append results, continue
        ##### (you fill this in)
    raise RuntimeError("hit turn cap")

