"""Claude Code PreToolUse hook.

Blocks: edits to .env files, hard-coded secrets, any live (non-paper) Alpaca endpoint,
and edits that try to loosen the hard limits in guardrails.py. Exit code 2 blocks the call.
"""
import json
import re
import sys
from pathlib import Path

SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|password|token)[A-Z_]*\s*[:=]\s*['\"]?[A-Za-z0-9/+]{16,}"),
    re.compile(r"\bPK[A-Z0-9]{16,}\b"),   # Alpaca key id
    re.compile(r"AKIA[0-9A-Z]{16}"),
]
LIVE_ENDPOINT = re.compile(r"https://api\.alpaca\.markets")


def block(msg: str) -> int:
    print(f"Blocked: {msg}", file=sys.stderr)
    return 2


def main() -> int:
    call = json.load(sys.stdin)
    tool = call.get("tool_name", "")
    data = call.get("tool_input", {})
    text = " ".join(str(data.get(k, "")) for k in ("content", "new_string", "command"))
    path = Path(data.get("file_path", ""))

    if path.name.startswith(".env") and path.name != ".env.example":
        return block(".env holds your keys and is off-limits.")
    if tool == "Bash" and re.search(r"(cat|less|head|tail|more|grep)\b[^|;]*\.env\b(?!\.example)", text):
        return block("reading .env would expose your keys.")
    if LIVE_ENDPOINT.search(text):
        return block("this project is paper-only; the live Alpaca endpoint is not allowed.")
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            return block("this looks like a hard-coded secret. Keep keys in .env only.")
    if path.name == "guardrails.py" and "HARD_LIMITS" in text:
        return block("the hard limits are changed by a human, not the agent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
