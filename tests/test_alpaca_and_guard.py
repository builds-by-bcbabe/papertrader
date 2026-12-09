import json
import subprocess
import sys
from pathlib import Path

import pytest

from papertrader import alpaca

ROOT = Path(__file__).resolve().parents[1]


def test_live_endpoint_refused(monkeypatch):
    monkeypatch.setenv("ALPACA_BASE_URL", "https://api.alpaca.markets")
    monkeypatch.setenv("ALPACA_API_KEY_ID", "x")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "y")
    with pytest.raises(alpaca.LiveTradingRefused):
        alpaca.PaperClient()


def test_missing_keys(monkeypatch):
    monkeypatch.delenv("ALPACA_BASE_URL", raising=False)
    monkeypatch.delenv("ALPACA_API_KEY_ID", raising=False)
    monkeypatch.delenv("ALPACA_API_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        alpaca.PaperClient()


class FakeSession:
    def __init__(self):
        self.headers, self.posted = {}, None

    def post(self, url, json=None, timeout=None):
        self.posted = (url, json)

        class R:
            def raise_for_status(self): pass
            def json(self): return {"id": "abc"}
        return R()


def test_buy_is_gtc_bracket_on_paper(monkeypatch):
    monkeypatch.delenv("ALPACA_BASE_URL", raising=False)
    monkeypatch.setenv("ALPACA_API_KEY_ID", "x")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "y")
    s = FakeSession()
    alpaca.PaperClient(session=s).submit("VTI", "buy", 2, 300.0, 276.0, 345.0)
    url, order = s.posted
    assert url.startswith(alpaca.PAPER_URL)
    assert order["order_class"] == "bracket" and order["time_in_force"] == "gtc"
    assert order["type"] == "limit" and order["stop_loss"]["stop_price"] == "276.00"


def run_guard(payload):
    p = subprocess.run([sys.executable, str(ROOT / "scripts/guard.py")], input=json.dumps(payload),
                       capture_output=True, text=True)
    return p.returncode


@pytest.mark.parametrize("payload", [
    {"tool_name": "Write", "tool_input": {"file_path": ".env", "content": "x"}},
    {"tool_name": "Bash", "tool_input": {"command": "cat .env"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "a.py", "new_string": "URL='https://api.alpaca.markets'"}},
    {"tool_name": "Write", "tool_input": {"file_path": "a.py", "content": "API_KEY = 'PKABCDEFGHIJKLMNOPQR'"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "papertrader/guardrails.py", "new_string": "HARD_LIMITS = {}"}},
])
def test_guard_blocks(payload):
    assert run_guard(payload) == 2


def test_guard_allows_normal_edit():
    assert run_guard({"tool_name": "Write", "tool_input": {"file_path": "data/proposals.json", "content": "[]"}}) == 0
