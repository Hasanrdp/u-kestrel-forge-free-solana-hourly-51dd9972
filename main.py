"""Kestrel dip-rotation bot for the solana-bars-1h replay (72h forward window).

Idea, from rolling 72h backtests on the kit's dev window: hourly cross-sectional
momentum over these seven assets mean-reverts more than it trends (the dev
window's 24h-return vs next-24h-return correlation is about -0.5), and the
crowd mostly enters momentum bots. So this bot waits for a signal instead of
buying the open: a 1%-per-symbol starter basket on the first tradable bar
(keeps the trade count safely above the 8-trade guardrail and a toe in any
melt-up), then at hours 12, 36, 60, ... it rotates into the three worst
performers on a multi-horizon blend (3/6/12/24h returns, each scaled by
sqrt(horizon) and weighted toward the 12h leg), 25% of equity each, the
per-symbol cap. The remaining 25% stays in cash, which both cushions a
falling tape versus the equal-weight buy-and-hold baseline and funds the
next rotation's buys (sell proceeds cannot fund buys in the same reply, so
rotations are issued sells-first and buys follow on the next bar).

Deterministic: no clock, no environment, no randomness; ties break by
symbol name. Standard library only, via the vendored makefun_bars shim.
"""

import math
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

HORIZONS = ((3, 1.0), (6, 2.0), (12, 3.0), (24, 2.0))
FIRST_ROTATION = 12
ROTATION_EVERY = 24
PICKS = 3
PICK_WEIGHT = 0.25
STARTER_WEIGHT = 0.01
BAND = 0.008            # ignore target drift under 0.8% of equity (fees)
MAX_SLIPPAGE_BPS = 500
MIN_TRADE = 2_000_000   # micro-USDC; harness minimum notional is 1_000_000

closes = {}   # symbol -> [close, ...] in batch order, warm-up included
target = {}   # symbol -> target weight of equity


def blend(symbol):
    """Multi-horizon return blend; horizons longer than the history are skipped."""
    series = closes[symbol]
    total = 0.0
    weight_sum = 0.0
    for horizon, weight in HORIZONS:
        if len(series) > horizon:
            total += weight * (series[-1] / series[-1 - horizon] - 1.0) / math.sqrt(horizon)
            weight_sum += weight
    if weight_sum == 0.0:
        return 0.0
    return total / weight_sum


def rotate(symbols):
    """Set the target to the PICKS worst blend performers at PICK_WEIGHT each.

    One exception, added after re-checking the failure mode: in a genuine
    melt-up (median 24h return above +4% with at least six of seven symbols
    up) dip-buying relative losers cannot beat equal-weight buy-and-hold, so
    the bot instead holds the four strongest blend performers at the 25% cap.
    The bar is deliberately high; ordinary up days still get the dip basket.
    """
    lookback = min(24, min(len(closes[s]) for s in symbols) - 1)
    if lookback >= 6:
        returns = [closes[s][-1] / closes[s][-1 - lookback] - 1.0 for s in symbols]
        breadth = sum(1 for r in returns if r > 0)
        if statistics.median(returns) > 0.04 and breadth >= 6:
            leaders = sorted(symbols, key=lambda s: (-blend(s), s))
            return {symbol: PICK_WEIGHT for symbol in leaders[:4]}
    ranked = sorted(symbols, key=lambda s: (blend(s), s))
    return {symbol: PICK_WEIGHT for symbol in ranked[:PICKS]}


def orders_toward_target(state):
    """Sells first; buys only on a bar where no sell was needed.

    Sell proceeds never fund a buy in the same reply, so issuing both at once
    would leave the buys cash-starved. Returning sells alone lets the next
    bar's buys spend the proceeds, and re-checking every bar self-heals any
    rejected order (slippage, weight cap) on the following bar.
    """
    equity = state.equity
    if equity <= 0:
        return []
    band = int(equity * BAND)
    sells = []
    for symbol, holding in sorted(state.positions.items()):
        value = state.value(symbol, holding.qty)
        want = int(equity * target.get(symbol, 0.0))
        if value - want > band and value > 0:
            sell_value = value - want
            qty = holding.qty if want == 0 else holding.qty * sell_value // value
            if qty > 0 and sell_value >= MIN_TRADE:
                sells.append({"side": "sell", "symbol": symbol, "qty": qty,
                              "max_slippage_bps": MAX_SLIPPAGE_BPS})
    if sells:
        return sells
    buys = []
    cash = state.cash
    for symbol in sorted(target):
        holding = state.positions.get(symbol)
        value = state.value(symbol, holding.qty) if holding else 0
        want = int(equity * target[symbol])
        room = state.weight_room(symbol)
        spend = min(want - value, int(room * 0.99), int(cash * 0.99))
        if want - value > band and spend >= MIN_TRADE:
            buys.append({"side": "buy", "symbol": symbol,
                         "notional_quote_units": spend,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS})
            cash -= spend
    return buys


def on_batch(state, batch):
    for bar in batch["bars"]:
        closes.setdefault(bar["symbol"], []).append(int(bar["c"]))
    if state.warming_up:
        return []
    symbols = [s for s in sorted(state.symbols) if s in closes]
    age = state.seq - state.warmup_bars
    global target
    if age == 0:
        target = {symbol: STARTER_WEIGHT for symbol in symbols}
    elif age >= FIRST_ROTATION and (age - FIRST_ROTATION) % ROTATION_EVERY == 0:
        target = rotate(symbols)
    if not target:
        return []
    return orders_toward_target(state)


if __name__ == "__main__":
    makefun_bars.run(on_batch)
