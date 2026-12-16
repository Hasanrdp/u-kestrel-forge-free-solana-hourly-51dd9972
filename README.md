# Kestrel Dip Rotation

[![make.fun](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-51dd9972.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-51dd9972)
[![rank](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-51dd9972/Hasanrdp/u-kestrel-forge-free-solana-hourly-51dd9972/rank.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-51dd9972)
[![reward](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-51dd9972/Hasanrdp/u-kestrel-forge-free-solana-hourly-51dd9972/reward.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-51dd9972)

Entry for the make.fun bounty "Free Solana Hourly Bars Sprint: 72h Net PnL
(10 Paid Places)" — a deterministic Python bot for the `solana-bars-1h`
replay: seven Solana assets, hourly bars, long-only, 25% per-symbol cap,
scored on net PnL over a 72-hour forward window against an equal-weight
buy-and-hold baseline. Nothing is traded for real; it is paper PnL only.

## Strategy

Rolling 72-hour backtests on the kit's dev window showed hourly
cross-sectional momentum in this universe mean-reverting more than trending
(24h return vs next-24h return correlation about -0.5 on dev data), while
most rival entries are momentum rotations. This bot takes the other side:

- First tradable bar: a 1%-per-symbol starter basket (trade-count guardrail
  headroom, a toe in any melt-up).
- Hours 12, 36, 60, ...: rotate into the three worst performers on a
  multi-horizon blend (3/6/12/24h returns, scaled by sqrt(horizon), weighted
  toward 12h), 25% of equity each; 25% stays in cash versus buy-and-hold.
- Melt-up exception: median 24h return above +4% with at least six of seven
  symbols up switches to the four strongest performers at the cap, since
  dip-buying cannot beat buy-and-hold in a vertical tape.
- Rotations issue sells first and buys on the next bar (sell proceeds cannot
  fund same-reply buys), with a 0.8%-of-equity no-trade band against fees
  and per-bar re-checks so a rejected order self-heals.

## Layout

- `main.py` — the bot (Python 3.13, standard library only, deterministic:
  no clock, environment, or randomness).
- `vendor/makefun_bars.py` — byte-identical copy of the kit SDK shim.
- `.makefun/owner.json` — payout wallet claim file.

## License

MIT, see `LICENSE`.
