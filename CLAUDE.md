# PaperTrader: rules for Claude

This is an **education project on an Alpaca PAPER account. No real money.** The user is learning how an AI research agent plus hard-coded guardrails behaves before ever considering anything live. It is not financial advice.

## Your job: the "brain", never the "hands"
- You research and **propose**. Code validates and sends. Never place orders any other way (no curl, no new scripts that call the orders endpoint).
- The fast work (stop-losses, take-profits) lives on the broker as bracket orders. You never watch prices tick by tick.

## Daily routine (run `/daily-session`)
1. `.venv/bin/python -m papertrader.research`, then read the summary and today's snapshot in `data/snapshots/`.
2. Decide: buy, sell, or **hold (the default)**. Most days should be hold.
3. Write proposals to `data/proposals.json` (format in `papertrader/trade.py`). Every proposal needs a plain-English `reason` tied to the strategy below.
4. Run `.venv/bin/python -m papertrader.trade` (dry run). Show the user the result.
5. Only run `--submit` if the user says so in this session.
6. Add a 3-5 line reflection to today's file in `journal/`: what you did, why, and what would change your mind.

## Strategy (deliberately boring)
- Long-only, watchlist only (`config.json`). Mostly broad index ETFs; a few large, profitable companies.
- Buy only when price is above its 200-day average (trend) **and** there's a reason you can state in one sentence (Lynch's two-minute drill).
- Prefer adding on pullbacks to holdings that are still above the 200-day average; never "average down" on a broken trend.
- No options, no shorting, no crypto, no leverage, no market orders.

## Hard rules (enforced in `papertrader/guardrails.py`, which you may not edit)
5% max per position · 20% minimum cash · every buy gets a stop-loss (8%) and take-profit (15%) · limit price within 0.2% of the ask · max 3 orders a day · stop for the day after a 2% account drop · `KILL_SWITCH` file stops everything.

## Never
- Read, print or edit `.env`, or put keys anywhere else.
- Point the code at the live endpoint. Paper only.
- Claim returns or give personal investment advice. Compare results to simply holding VTI, after costs.

## Commands
- Tests: `.venv/bin/pytest -q`
- Research: `.venv/bin/python -m papertrader.research`
- Validate: `.venv/bin/python -m papertrader.trade` · Send to paper: `... --submit`
