"""Hard trading rules. Code enforces these no matter what the AI proposes.

config.json can make a rule stricter, never looser than HARD_LIMITS.
"""
import math
from dataclasses import dataclass
from typing import Dict, List, Optional

# Ceilings that config.json cannot exceed.
HARD_LIMITS = {
    "max_position_pct": 0.05,       # at most 5% of equity in one symbol
    "min_cash_reserve_pct": 0.20,   # keep at least 20% cash
    "stop_loss_pct": (0.02, 0.10),  # every buy carries a stop 2-10% below entry
    "max_limit_slippage_pct": 0.002,  # limit price within 0.2% of the ask
    "max_orders_per_day": 5,
    "max_daily_loss_pct": 0.02,     # stop trading for the day after a 2% drop
}


@dataclass
class Proposal:
    symbol: str
    side: str            # "buy" or "sell"
    qty: int
    limit_price: float
    reason: str = ""


@dataclass
class Context:
    equity: float
    cash: float
    last_equity: float               # equity at yesterday's close
    positions: Dict[str, Dict]       # symbol -> {"qty": int, "market_value": float}
    ask: Optional[float]             # latest ask for the proposal's symbol
    market_open: bool
    orders_today: int
    kill_switch: bool = False


def effective_limits(config: Dict) -> Dict:
    """Merge config into the hard limits, keeping whichever is stricter."""
    lo, hi = HARD_LIMITS["stop_loss_pct"]
    stop = float(config.get("stop_loss_pct", 0.08))
    return {
        "max_position_pct": min(config.get("max_position_pct", 1), HARD_LIMITS["max_position_pct"]),
        "min_cash_reserve_pct": max(config.get("min_cash_reserve_pct", 0), HARD_LIMITS["min_cash_reserve_pct"]),
        "stop_loss_pct": min(max(stop, lo), hi),
        "take_profit_pct": float(config.get("take_profit_pct", 0.15)),
        "max_limit_slippage_pct": min(config.get("max_limit_slippage_pct", 1), HARD_LIMITS["max_limit_slippage_pct"]),
        "max_orders_per_day": min(int(config.get("max_orders_per_day", 99)), HARD_LIMITS["max_orders_per_day"]),
        "max_daily_loss_pct": min(config.get("max_daily_loss_pct", 1), HARD_LIMITS["max_daily_loss_pct"]),
        "watchlist": [s.upper() for s in config.get("watchlist", [])],
    }


def validate(p: Proposal, ctx: Context, limits: Dict) -> List[str]:
    """Return every rule the proposal breaks. An empty list means it may be sent."""
    errors = []
    sym = p.symbol.upper()

    if ctx.kill_switch:
        errors.append("Kill switch is on (KILL_SWITCH file exists). No trading.")
    if not ctx.market_open:
        errors.append("Market is closed.")
    if ctx.orders_today >= limits["max_orders_per_day"]:
        errors.append(f"Daily order limit reached ({limits['max_orders_per_day']}).")
    if ctx.last_equity > 0:
        day_change = (ctx.equity - ctx.last_equity) / ctx.last_equity
        if day_change <= -limits["max_daily_loss_pct"]:
            errors.append(f"Daily loss limit hit ({day_change:.2%}). Done for today.")
    if p.side not in ("buy", "sell"):
        errors.append(f"Unknown side '{p.side}'. Long-only: buy or sell an existing position.")
    if not isinstance(p.qty, int) or isinstance(p.qty, bool) or p.qty < 1:
        errors.append("Quantity must be a whole number of shares, at least 1.")
    if not math.isfinite(p.limit_price) or p.limit_price <= 0:
        errors.append("Limit price must be a positive number. Market orders are not allowed.")
    if not p.reason.strip():
        errors.append("Every trade needs a written reason for the journal.")

    if p.side == "sell":
        held = int(ctx.positions.get(sym, {}).get("qty", 0))
        if p.qty > held:
            errors.append(f"Can only sell shares you hold ({held} {sym}). No short selling.")
        return errors

    # Buy-side rules
    if sym not in limits["watchlist"]:
        errors.append(f"{sym} is not on the watchlist.")
    if ctx.ask is None or ctx.ask <= 0:
        errors.append(f"No live ask price for {sym}; can't check the limit price.")
    elif p.limit_price > ctx.ask * (1 + limits["max_limit_slippage_pct"]):
        errors.append(f"Limit {p.limit_price:.2f} is more than "
                      f"{limits['max_limit_slippage_pct']:.1%} above the ask {ctx.ask:.2f}.")

    cost = p.qty * p.limit_price
    existing = float(ctx.positions.get(sym, {}).get("market_value", 0))
    if ctx.equity > 0 and (existing + cost) / ctx.equity > limits["max_position_pct"]:
        errors.append(f"{sym} would be {(existing + cost) / ctx.equity:.1%} of equity; "
                      f"cap is {limits['max_position_pct']:.0%}.")
    if ctx.equity > 0 and (ctx.cash - cost) / ctx.equity < limits["min_cash_reserve_pct"]:
        errors.append(f"Cash would fall below the {limits['min_cash_reserve_pct']:.0%} reserve.")
    return errors


def bracket_prices(limit_price: float, limits: Dict):
    """Stop-loss and take-profit prices attached to every buy."""
    stop = round(limit_price * (1 - limits["stop_loss_pct"]), 2)
    target = round(limit_price * (1 + limits["take_profit_pct"]), 2)
    return stop, target
