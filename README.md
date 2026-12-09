# papertrader

A paper-money trading agent built around one idea: **the AI proposes, plain code decides.** Claude Code researches and writes trade proposals. Hard-coded rules check every proposal and, if it passes, send a bracket order to an [Alpaca](https://alpaca.markets) **paper** account. The rules live in code the agent is told not to edit; that instruction is a speed bump, not a sandbox (see Limits).

Paper money only. Education, not financial advice. The strategy is deliberately boring and no returns are claimed.

## How a day works
1. `research` pulls the account, positions and price trends (20, 50 and 200-day) for the watchlist.
2. The agent proposes 0–3 trades, each with a one-sentence reason, or holds (the default).
3. `trade` validates each proposal against the rules and prints what passes or fails. A dry run sends nothing.
4. Only `trade --submit` sends passing orders to the paper account, each with a stop-loss and take-profit attached.
5. Everything, including rejections and the reason given, is appended to a daily journal.

## Rules enforced in code (`papertrader/guardrails.py`)
`config.json` can make a rule stricter. It can never loosen one past the ceiling in code.

| Rule | Ceiling in code | Default in `config.json` |
|---|---|---|
| Max share of equity in one symbol | 5% | 5% |
| Minimum cash reserve | 20% | 20% |
| Stop-loss on every buy | clamped to 2–10% below entry | 8% |
| Limit price above the ask | 0.2% | 0.2% |
| Orders per day | 5 | 3 |
| Stop trading for the day after an account drop of | 2% | 2% |

Also enforced: long-only (no shorting), whole shares, limit orders only (no market orders), watchlist symbols only, a written reason on every trade, market-open only, and a `KILL_SWITCH` file that stops all trading while it exists. Take-profit is set from config (default 15%) and has no ceiling.

## Other layers
| Layer | What it does |
|---|---|
| `papertrader/alpaca.py` | Refuses any base URL except Alpaca's paper endpoint (`LiveTradingRefused`) |
| `scripts/guard.py` (a Claude Code hook) | Blocks edits to `.env`, key-like strings, the live endpoint, and edits touching `HARD_LIMITS` |
| `.claude/settings.json` | Denies the agent reading `.env` or editing `guardrails.py` |
| `CLAUDE.md` | Tells the agent its role, the strategy and what it must never do |

## Setup
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pytest -q            # 30 tests
```
1. Create a free Alpaca account. It opens in paper mode with fake money. Generate paper API keys.
2. `cp .env.example .env`, put the two keys in `.env`, save. Never paste keys into a chat.
3. In the project folder run `claude`, then `/daily-session`. Use `/weekly-review` on Fridays to compare results with simply holding VTI.

## Limits
- **The rule files are protected by a hook, not a sandbox.** The hook and the deny rules cover the agent's edit tools. A shell command such as `sed -i` on `guardrails.py`, or on the hook, settings or client files, is not blocked, and the hook fails open if it receives malformed input. Real enforcement needs file permissions or running the agent without write access to the code.
- **Sell orders get fewer checks than buys.** Watchlist, ask-price and size rules apply to buys. A sell must be for shares you hold, a whole number, and have a positive finite limit price. Nothing checks that a sell price is sensible.
- **`--submit` is not gated in code.** The rule "ask before sending" lives in `CLAUDE.md` and the slash command. A person running `trade --submit` directly sends orders (to paper) with no prompt.
- **The `.env` hook is partial.** It blocks common read commands (`cat`, `less`, `head`, `tail`, `more`, `grep`) and the Read tool. Other ways of reading a file are not caught. Keep real keys out of any folder an agent works in if that matters to you.
- **Quote data is the free IEX feed,** so the "latest ask" can lag. Paper fills do not model real slippage or partial fills.
- **Not a tested strategy.** There is no backtest. The rules limit damage; they do not make a strategy good.

## Tests
30 tests cover each rule, the paper-only client, the hook, and the proposal-to-order flow. They use no network.

## License
MIT.
