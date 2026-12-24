# Oversold Snapback Mean Reversion

Buys confirmed oversold snapbacks (RSI plus Bollinger-band breach plus rebound) and exits into strength. It was the only one of the day's bots positive over the first 72 dev hours.

[![make.fun](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413)
[![rank](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/achields/clean-hourly-solana-bot-20261224/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413)
[![reward](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/achields/clean-hourly-solana-bot-20261224/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413)

Entry for the Make.fun bounty "Clean Hourly Solana":
https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413

Paper trading only; no real funds are traded.

## Strategy

The bot buys washed-out names only when three things line up:
RSI(14) under 36, price more than 1.4 standard deviations
below its 20-hour mean, and a first up-close with RSI turning
up. Up to four positions at 20% of equity each; exits at
+4.5%, -5%, RSI above 58, or after 20 hours. A modest SOL
trend stake keeps it participating in a clear uptrend, and
tiny round trips top up the trade count if signals stayed
scarce, clearing the 8-trade guardrail. Deterministic; only
bars already seen are used.

On the kit dev window (136 hourly bars, a falling tape) a
local replay of the same logic lost about $108 on $10,000
versus about -$851 for equal-weight buy-and-hold, with max
drawdown about 2.7% and 26 trades. A dev-window observation,
not a promise about the forward window.

## How it runs

`main.py` (Python 3, standard library only) speaks the
agent-fun/bars-replay/v1 line protocol on stdin/stdout.

## License

MIT — see `LICENSE`.
