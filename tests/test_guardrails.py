from papertrader.guardrails import Context, HARD_LIMITS, Proposal, bracket_prices, effective_limits, validate

CONFIG = {"watchlist": ["VTI", "MSFT"], "max_position_pct": 0.05, "min_cash_reserve_pct": 0.20,
          "stop_loss_pct": 0.08, "take_profit_pct": 0.15, "max_limit_slippage_pct": 0.002,
          "max_orders_per_day": 3, "max_daily_loss_pct": 0.02}
LIMITS = effective_limits(CONFIG)


def ctx(**kw):
    base = dict(equity=100_000, cash=60_000, last_equity=100_000, positions={}, ask=300.0,
                market_open=True, orders_today=0, kill_switch=False)
    base.update(kw)
    return Context(**base)


def buy(qty=10, price=300.0, sym="VTI", reason="Above 200-day average; core holding."):
    return Proposal(sym, "buy", qty, price, reason)


def test_good_buy_passes():
    assert validate(buy(), ctx(), LIMITS) == []


def test_position_cap():
    errs = validate(buy(qty=20), ctx(), LIMITS)  # $6,000 = 6% of equity
    assert any("cap is 5%" in e for e in errs)


def test_existing_position_counts_toward_cap():
    errs = validate(buy(qty=5), ctx(positions={"VTI": {"qty": 12, "market_value": 3_600}}), LIMITS)
    assert any("cap" in e for e in errs)


def test_cash_reserve():
    errs = validate(buy(qty=10), ctx(cash=22_000), LIMITS)
    assert any("reserve" in e for e in errs)


def test_limit_too_far_above_ask():
    errs = validate(buy(price=301.0), ctx(ask=300.0), LIMITS)
    assert any("above the ask" in e for e in errs)


def test_missing_ask_blocks_buy():
    assert any("No live ask" in e for e in validate(buy(), ctx(ask=None), LIMITS))


def test_off_watchlist():
    assert any("watchlist" in e for e in validate(buy(sym="GME"), ctx(), LIMITS))


def test_no_short_selling():
    errs = validate(Proposal("VTI", "sell", 5, 300.0, "trim"), ctx(positions={"VTI": {"qty": 2}}), LIMITS)
    assert any("No short selling" in e for e in errs)


def test_selling_held_shares_passes():
    p = Proposal("VTI", "sell", 2, 300.0, "Trend broke below 200-day.")
    assert validate(p, ctx(positions={"VTI": {"qty": 2, "market_value": 600}}), LIMITS) == []


def test_daily_loss_limit():
    assert any("Daily loss" in e for e in validate(buy(), ctx(equity=97_500), LIMITS))


def test_order_count_limit():
    assert any("order limit" in e for e in validate(buy(), ctx(orders_today=3), LIMITS))


def test_kill_switch_and_closed_market():
    errs = validate(buy(), ctx(kill_switch=True, market_open=False), LIMITS)
    assert any("Kill switch" in e for e in errs) and any("closed" in e for e in errs)


def test_reason_required():
    assert any("reason" in e for e in validate(buy(reason=" "), ctx(), LIMITS))


def test_fractional_or_zero_qty():
    assert any("whole number" in e for e in validate(buy(qty=0), ctx(), LIMITS))


def test_config_cannot_loosen_hard_limits():
    loose = effective_limits(dict(CONFIG, max_position_pct=0.5, min_cash_reserve_pct=0.0,
                                  stop_loss_pct=0.5, max_orders_per_day=50, max_daily_loss_pct=0.2))
    assert loose["max_position_pct"] == HARD_LIMITS["max_position_pct"]
    assert loose["min_cash_reserve_pct"] == HARD_LIMITS["min_cash_reserve_pct"]
    assert loose["stop_loss_pct"] == HARD_LIMITS["stop_loss_pct"][1]
    assert loose["max_orders_per_day"] == HARD_LIMITS["max_orders_per_day"]
    assert loose["max_daily_loss_pct"] == HARD_LIMITS["max_daily_loss_pct"]


def test_bracket_prices():
    assert bracket_prices(100.0, LIMITS) == (92.0, 115.0)


def test_nan_or_infinite_limit_price_is_rejected():
    for bad in (float("nan"), float("inf")):
        assert any("positive number" in e for e in validate(buy(price=bad), ctx(), LIMITS))


def test_boolean_quantity_is_rejected():
    assert any("whole number" in e for e in validate(buy(qty=True), ctx(), LIMITS))
