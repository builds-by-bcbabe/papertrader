"""Morning research snapshot: account, positions and price trends for the watchlist.

Usage: python -m papertrader.research
Writes data/snapshots/<date>.json and prints a short summary for Claude to read.
"""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from typing import Dict, List

from papertrader.alpaca import PaperClient, load_env


def summarize_bars(bars: List[Dict]) -> Dict:
    closes = [b["c"] for b in bars]
    if not closes:
        return {"last_close": None}
    out = {"last_close": closes[-1]}
    if len(closes) >= 21:
        out["change_20d_pct"] = round((closes[-1] / closes[-21] - 1) * 100, 2)
    if len(closes) >= 50:
        out["ma50"] = round(mean(closes[-50:]), 2)
    if len(closes) >= 200:
        out["ma200"] = round(mean(closes[-200:]), 2)
    return out


def main() -> int:
    load_env()
    config = json.loads(Path("config.json").read_text())
    client = PaperClient()
    start = (datetime.now(timezone.utc) - timedelta(days=300)).strftime("%Y-%m-%d")

    account = client.account()
    snapshot = {
        "date": date.today().isoformat(),
        "market_open": client.clock().get("is_open"),
        "equity": float(account["equity"]),
        "cash": float(account["cash"]),
        "last_equity": float(account["last_equity"]),
        "positions": {p["symbol"]: {"qty": int(float(p["qty"])), "market_value": float(p["market_value"]),
                                    "unrealized_plpc": float(p["unrealized_plpc"])}
                      for p in client.positions()},
        "watchlist": {},
        "news": [{"headline": n["headline"], "symbols": n.get("symbols", []), "created_at": n["created_at"]}
                 for n in client.news(config["watchlist"])],
    }
    for sym in config["watchlist"]:
        snapshot["watchlist"][sym] = summarize_bars(client.daily_bars(sym, start))
        snapshot["watchlist"][sym]["ask"] = client.latest_ask(sym)

    out = Path("data/snapshots") / f"{snapshot['date']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, indent=2))

    print(f"Equity ${snapshot['equity']:,.2f} | cash ${snapshot['cash']:,.2f} | market open: {snapshot['market_open']}")
    for sym, s in snapshot["watchlist"].items():
        print(f"  {sym:<5} last {s.get('last_close')}  20d {s.get('change_20d_pct')}%  "
              f"MA50 {s.get('ma50')}  MA200 {s.get('ma200')}  ask {s.get('ask')}")
    print(f"Saved {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
