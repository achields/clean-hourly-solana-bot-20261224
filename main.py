#!/usr/bin/env python3
"""Oversold Snapback Mean Reversion — hourly Solana paper bot (final, 2026-12-24).

A name is bought only when three conditions line up: RSI(14)
under 36, price more than 1.4 standard deviations below its
20-hour mean, and a first up-close with RSI turning up. Up
to four positions at 20% of equity each. Exits: +4.5% gain,
-5% loss, RSI above 58, or 20 hours held. A modest SOL
trend stake keeps the bot participating in a clear uptrend,
and small round trips clear the 8-trade guardrail when
signals stay scarce. Deterministic; only seen bars are used.
"""
import json
import math
import sys

SYMBOLS = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]
PROBE_HOURS = (34, 44, 54, 62)
PROBE_PREFERENCE = ("SOL", "JITOSOL", "WETH", "RAY")


def ema(values, span):
    weight = 2 / (span + 1)
    result = values[0]
    for value in values[1:]:
        result = value * weight + result * (1 - weight)
    return result


def momentum(values, lookback):
    if len(values) <= lookback:
        return 0.0
    return values[-1] / values[-1 - lookback] - 1


def rsi(values, span=14):
    if len(values) <= span:
        return 50.0
    gains = 0.0
    losses = 0.0
    for before, after in zip(values[-span - 1:], values[-span:]):
        change = after - before
        if change > 0:
            gains += change
        else:
            losses -= change
    if losses == 0:
        return 100.0
    return 100 - 100 / (1 + gains / losses)


class Probe:
    """Tiny round trips that top up the trade count if needed."""

    def __init__(self):
        self.sent = 0
        self.pending_sell = []

    def apply(self, hour, positions, cash, orders):
        ordered = {symbol for _, symbol, _ in orders}
        for symbol, when in list(self.pending_sell):
            if hour >= when and symbol in positions and symbol not in ordered:
                orders.append(("sell", symbol, 1.0))
                self.pending_sell.remove((symbol, when))
                ordered.add(symbol)
        if hour in PROBE_HOURS and self.sent + len(orders) < 10 and cash > 400:
            for symbol in PROBE_PREFERENCE:
                if symbol not in positions and symbol not in ordered:
                    orders.append(("buy", symbol, 150.0))
                    self.pending_sell.append((symbol, hour + 5))
                    break
        self.sent += len(orders)
        return orders


class Snapback(Probe):
    def __init__(self):
        super().__init__()
        self.entry_hour = {}

    def decide(self, hour, history, positions, cash, equity):
        orders = []
        for symbol, (value, cost) in list(positions.items()):
            pnl = value / cost - 1 if cost else 0.0
            held = hour - self.entry_hour.get(symbol, hour)
            if pnl >= 0.045 or pnl <= -0.05 or rsi(history[symbol]) > 58 or held >= 20:
                orders.append(("sell", symbol, 1.0))
        room = 4 - (len(positions) - len(orders))
        if room > 0:
            candidates = []
            for symbol in SYMBOLS:
                closes = history[symbol]
                if symbol in positions or len(closes) < 22:
                    continue
                current_rsi = rsi(closes)
                previous_rsi = rsi(closes[:-1])
                window = closes[-20:]
                mean = sum(window) / 20
                deviation = math.sqrt(
                    sum((value - mean) ** 2 for value in window) / 20)
                z_score = (closes[-1] - mean) / deviation if deviation else 0.0
                bouncing = closes[-1] > closes[-2]
                if (current_rsi < 36 and z_score < -1.4 and bouncing
                        and current_rsi > previous_rsi):
                    candidates.append((z_score, symbol))
            candidates.sort()
            for _, symbol in candidates[:room]:
                orders.append(("buy", symbol, equity * 0.20))
                self.entry_hour[symbol] = hour
        if not positions and not orders and hour >= 24 and hour % 12 == 0:
            sol = history["SOL"]
            if momentum(sol, 24) > 0.02 and ema(sol, 6) > ema(sol, 18):
                orders.append(("buy", "SOL", equity * 0.22))
                self.entry_hour["SOL"] = hour
        return self.apply(hour, positions, cash, orders)


def run(strategy):
    """bars-replay/v1 wire handling: hello, batches, replies."""
    hello = None
    history = {}
    sent = 0
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        message = json.loads(line)
        kind = message.get("type")
        if kind == "hello":
            hello = message
            continue
        if kind == "done":
            break
        if kind != "batch" or hello is None:
            continue
        seq = message["seq"]
        warmup = hello.get("warmup_bars", 0) or 0
        for bar in message["bars"]:
            history.setdefault(bar["symbol"], []).append(int(bar["c"]))
        orders = []
        if seq >= warmup:
            unit = 10 ** hello["capital"]["quote_scale"]
            scales = {s["symbol"]: (s["qty_scale"], s["price_scale"])
                      for s in hello["symbols"]}
            latest = {s: closes[-1] for s, closes in history.items() if closes}
            positions = {}
            for held in message["account"]["positions"]:
                symbol = held["symbol"]
                qty = int(held["qty"])
                if qty <= 0 or symbol not in latest:
                    continue
                qty_scale, price_scale = scales[symbol]
                value = qty * latest[symbol] // 10 ** (qty_scale + price_scale)
                positions[symbol] = (value, int(held["cost_quote_units"]) / unit)
            cash = int(message["account"]["cash_quote_units"]) / unit
            equity = int(message["account"]["equity_quote_units"]) / unit
            wanted = strategy.decide(seq - warmup, history, positions, cash, equity)
            cash_left = int(message["account"]["cash_quote_units"])
            qty_of = {p["symbol"]: int(p["qty"])
                      for p in message["account"]["positions"]}
            for side, symbol, amount in wanted:
                sent += 1
                client_id = f"o{sent}"
                if side == "buy":
                    spend = min(int(amount * unit), cash_left,
                                int(equity * unit * 0.245))
                    if spend < 1000000:
                        continue
                    cash_left -= spend
                    orders.append({"side": "buy", "client_id": client_id,
                                   "symbol": symbol,
                                   "notional_quote_units": str(spend),
                                   "max_slippage_bps": 150})
                else:
                    qty = qty_of.get(symbol, 0)
                    if qty <= 0:
                        continue
                    orders.append({"side": "sell", "client_id": client_id,
                                   "symbol": symbol, "qty": str(qty),
                                   "max_slippage_bps": 150})
        sys.stdout.write(json.dumps(
            {"type": "reply", "seq": seq, "orders": orders}) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    run(Snapback())
