import os, json

SAFE_ROOT = "/tmp/safe"

def echo(text: str) -> str:
    return f"echoed: {text}"


def read_safe(path: str) -> str:
    real = os.path.realpath(path)
    if not real.startswith(SAFE_ROOT):
        return json.dumps({"ok": False, "error": "path_not_allowed", "path": path})
    with open(real) as f:
        return f.read()