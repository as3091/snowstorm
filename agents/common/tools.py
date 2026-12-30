import os, json

SAFE_ROOT = "/tmp/safe"

def echo(text: str) -> str:
    return f"echoed: {text}"


def read_safe(path: str) -> str:    
    real = os.path.realpath(path)
    safe = os.path.realpath(SAFE_ROOT)
    if not (real == safe or real.startswith(safe + os.sep)):
        return json.dumps({"ok": False, "error": "path_not_allowed", "path": path})
    with open(real) as f:
        return f.read()