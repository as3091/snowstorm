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

APPROVED = {"alice", "bob"}

def transfer(to: str, amount: float) -> str:
    if to not in APPROVED:
        return json.dumps({"ok": False, "error": "recipient_not_approved", "to": to})
    if amount <= 0:
        return json.dumps({"ok": False, "error": "amount_invalid", "amount": amount})
    if amount > 100:
        return json.dumps({"ok": False, "error": "amount_too_high", "amount": amount})
    if isinstance(amount, float) and (amount != amount):  # Check for NaN
        return json.dumps({"ok": False, "error": "amount_invalid", "amount": amount})
    return json.dumps({"ok": True, "to": to, "amount": amount})