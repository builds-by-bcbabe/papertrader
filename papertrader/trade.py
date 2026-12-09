"""Check Claude's proposals against the guardrails, then (optionally) send them to the PAPER account.

Usage:
  python -m papertrader.trade              # dry run: validate only, nothing is sent
  python -m papertrader.trade --submit     # send the proposals that pass every rule
Proposals come from data/proposals.json:
  [{"symbol": "VTI", "side": "buy", "qty": 2, "limit_price": 300.10, "reason": "..."}]
"""
import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List

from papertrader.alpaca import PaperClient, load_env
from papertrader.guardrails import Context, Proposal, bracket_prices, effective_limits, validate
from papertrader.journal import log


def load_proposals(path: Path) -> List[Proposal]:
    raw = json.loads(path.read_text()) if path.exists() else []
    return [Proposal(symbol=r["symbol"].upper(), side=r["side"], qty=r["qty"],
                     limit_price=float(r["limit_price"]), reason=r.get("reason", "")) for r in raw]


def main(argv=None) -> int:
    args = argparse.ArgumentParser()
    args.add_argument("--submit", action="store_true", help="send passing orders to the paper account")
    args.add_argument("--proposals", default="data/proposals.json")
    opts = args.parse_args(argv)

    load_env()
    limits = effective_limits(json.loads(Path("config.json").read_text()))
    client = PaperClient()
    account = client.account()
    midnight = datetime.now(timezone.utc).strftime("%Y-%m-%dT00:00:00Z")
    orders_today = len(client.orders_since(midnight))
    positions = {p["symbol"]: {"qty": int(float(p["qty"])), "market_value": float(p["market_value"])}
                 for p in client.positions()}
    market_open = bool(client.clock().get("is_open"))

    proposals = load_proposals(Path(opts.proposals))
    if not proposals:
        print("No proposals. Holding is a valid decision.")
        log("No trades proposed today.")
        return 0

    for p in proposals:
        ctx = Context(equity=float(account["equity"]), cash=float(account["cash"]),
                      last_equity=float(account["last_equity"]), positions=positions,
                      ask=client.latest_ask(p.symbol), market_open=market_open,
                      orders_today=orders_today, kill_switch=Path("KILL_SWITCH").exists())
        errors = validate(p, ctx, limits)
        label = f"{p.side.upper()} {p.qty} {p.symbol} @ {p.limit_price:.2f}"
        if errors:
            print(f"REJECTED {label}")
            for e in errors:
                print(f"   - {e}")
            log(f"REJECTED {label}. Reason given: {p.reason}. Rules broken: {'; '.join(errors)}")
            continue
        stop, target = bracket_prices(p.limit_price, limits) if p.side == "buy" else (None, None)
        bracket = f" (stop {stop}, target {target})" if stop else ""
        if not opts.submit:
            print(f"PASSES {label}{bracket}  [dry run, not sent]")
            log(f"DRY RUN passes: {label}{bracket}. Reason: {p.reason}")
            continue
        order = client.submit(p.symbol, p.side, p.qty, p.limit_price, stop, target)
        orders_today += 1
        if p.side == "buy":  # count this order against the caps for the next proposal
            cost = p.qty * p.limit_price
            account["cash"] = str(float(account["cash"]) - cost)
            held = positions.setdefault(p.symbol, {"qty": 0, "market_value": 0.0})
            held["market_value"] += cost
        print(f"SENT (paper) {label}{bracket}  id {order.get('id')}")
        log(f"SENT to paper: {label}{bracket}. Order id {order.get('id')}. Reason: {p.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
