"""Small Alpaca REST client that only ever talks to the PAPER trading endpoint."""
import os
from typing import Dict, List, Optional

import requests

PAPER_URL = "https://paper-api.alpaca.markets"
DATA_URL = "https://data.alpaca.markets"


class LiveTradingRefused(RuntimeError):
    pass


def load_env(path: str = ".env") -> None:
    """Read KEY=VALUE lines from .env into the environment (without overwriting)."""
    if not os.path.exists(path):
        return
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


class PaperClient:
    def __init__(self, session: Optional[requests.Session] = None):
        base = os.environ.get("ALPACA_BASE_URL", PAPER_URL)
        if base.rstrip("/") != PAPER_URL:
            raise LiveTradingRefused(f"Refusing to use {base}. This project trades on paper only.")
        key = os.environ.get("ALPACA_API_KEY_ID")
        secret = os.environ.get("ALPACA_API_SECRET_KEY")
        if not key or not secret:
            raise RuntimeError("Missing Alpaca paper keys. Copy .env.example to .env and fill it in.")
        self.http = session or requests.Session()
        self.http.headers.update({"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})

    def _get(self, url: str, **params):
        r = self.http.get(url, params=params, timeout=15)
        r.raise_for_status()
        return r.json()

    def account(self) -> Dict:
        return self._get(f"{PAPER_URL}/v2/account")

    def clock(self) -> Dict:
        return self._get(f"{PAPER_URL}/v2/clock")

    def positions(self) -> List[Dict]:
        return self._get(f"{PAPER_URL}/v2/positions")

    def orders_since(self, after_iso: str) -> List[Dict]:
        return self._get(f"{PAPER_URL}/v2/orders", status="all", after=after_iso, limit=100)

    def latest_ask(self, symbol: str) -> Optional[float]:
        q = self._get(f"{DATA_URL}/v2/stocks/{symbol}/quotes/latest", feed="iex").get("quote", {})
        return q.get("ap") or None

    def daily_bars(self, symbol: str, start_iso: str) -> List[Dict]:
        return self._get(f"{DATA_URL}/v2/stocks/{symbol}/bars", timeframe="1Day",
                         start=start_iso, feed="iex", limit=300).get("bars", []) or []

    def news(self, symbols: List[str], limit: int = 10) -> List[Dict]:
        return self._get(f"{DATA_URL}/v1beta1/news", symbols=",".join(symbols), limit=limit).get("news", [])

    def submit(self, symbol: str, side: str, qty: int, limit_price: float,
               stop_price: Optional[float] = None, take_profit: Optional[float] = None) -> Dict:
        order = {"symbol": symbol, "side": side, "qty": str(qty), "type": "limit",
                 "limit_price": f"{limit_price:.2f}", "time_in_force": "day"}
        if side == "buy":
            # GTC so the stop-loss and take-profit legs stay active overnight.
            order["time_in_force"] = "gtc"
            order.update({"order_class": "bracket",
                          "stop_loss": {"stop_price": f"{stop_price:.2f}"},
                          "take_profit": {"limit_price": f"{take_profit:.2f}"}})
        r = self.http.post(f"{PAPER_URL}/v2/orders", json=order, timeout=15)
        r.raise_for_status()
        return r.json()
