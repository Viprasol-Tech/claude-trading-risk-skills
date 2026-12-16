---
name: drawdown-sizing
description: Measure drawdowns and size positions to survive them - maximum drawdown with peak, trough and recovery dates, time under water, the Calmar ratio (Young 1991, 36-month definition vs full-history use), why maximum drawdown grows with track-record length (Magdon-Ismail et al. 2004 - E[MDD] = 1.2533 sigma sqrt(T) with no drift, only ln T with positive drift), the probability of hitting a drawdown limit (prop-firm style) by block bootstrap, Kelly and fractional Kelly (half Kelly keeps 75% of growth), risk of ruin, volatility targeting and CPPI. Includes a tested drawdown analyser. Use when someone sizes positions, sets daily or total loss limits, evaluates a track record, or asks how likely they are to breach a prop-firm drawdown rule.
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/scripts/drawdown.py *)
---

# Drawdowns and position sizing

Drawdowns end trading careers more often than bad average returns. Size so
that the worst realistic run of losses is survivable, and measure how deep
and how long your past drawdowns were. Facts checked 11 December 2026;
sources in `reference.md`. Not financial advice.

## Tool

```bash
python ${CLAUDE_SKILL_DIR}/scripts/drawdown.py stats equity.csv --periods-per-year 252
python ${CLAUDE_SKILL_DIR}/scripts/drawdown.py limit equity.csv --limit 0.10 --horizon 60 --sims 20000 --block 5 --seed 7
```

`stats` prints the maximum drawdown with its peak, trough and recovery dates,
the longest time under water, the current drawdown, annual return and
volatility, and the Calmar ratio (annual figures only with at least a
year of data). `limit` resamples your own returns in blocks to estimate the
chance of falling `--limit` below the reference within `--horizon` periods,
with a confidence band. It starts from your **current** drawdown (override
with `--current-dd`), measures from the running peak (trailing limit) or, with
`--static`, from a fixed level such as the starting balance, and does not model
daily-loss rules. Use `--periods-per-year 365` for crypto.

## Drawdown facts

- Maximum drawdown = largest fall from a running peak, as a share of that
  peak: DD_t = 1 - P_t / max(P_s, s <= t).
- **It grows with the length of the record.** For a driftless random walk the
  expected maximum drawdown is sqrt(pi/2) x sigma x sqrt(T), about
  1.2533 sigma sqrt(T); with positive drift it grows only like ln T; with
  negative drift, linearly (Magdon-Ismail, Atiya, Pratap & Abu-Mostafa 2004).
  A 2-year backtest's drawdown understates what 10 years of live trading will
  show: compare strategies over equal lengths, or normalise.
- **Calmar ratio**: Young (1991) defined it as the average annual return over
  the last 36 months divided by the maximum drawdown over the same 36 months.
  Many platforms use full-history CAGR / full-history drawdown instead (closer
  to the MAR ratio); say which you report.

## Kelly and fractional Kelly

- Binary bet with win probability p and net odds b: f* = p - (1 - p) / b.
- Continuous approximation: f* = (mu - r) / sigma^2, maximum growth
  r + (mu - r)^2 / (2 sigma^2).
- Fractional Kelly k x f* earns (2k - k^2) of the maximum growth: half Kelly
  keeps 75% of the growth with half the volatility; betting more than 2 x f*
  has negative growth.
- Kelly assumes you know mu and sigma. Estimates are noisy, so full Kelly
  overbets; quarter to half Kelly is the usual practice.

## Loss limits and risk of ruin

- Set limits in layers: per trade (stop or size), per day (stop trading), per
  week or month, and total (the account-level drawdown that ends the
  strategy). Prop firms add daily and maximum loss rules; check the exact
  definition (balance vs equity, static vs trailing).
- Gambler's-ruin intuition: with an edge, ruin probability falls
  exponentially with the number of loss units you can absorb, so halving size
  cuts ruin risk far more than it cuts returns.
- `drawdown.py limit` gives the empirical answer for your own return stream;
  it cannot know about crises absent from your history (`stress-testing`).

## Volatility targeting and CPPI

- **Volatility targeting**: position = target volatility / forecast volatility
  (EWMA or GARCH from `volatility-correlation`), capped by a leverage limit.
  Moreira & Muir (2017) found that scaling factor exposures down when recent
  variance is high improved Sharpe ratios for many factors.
- **CPPI**: exposure = m x (portfolio value - floor). It protects the floor
  only if you can rebalance before the asset falls more than 1/m; gaps
  (weekends, halts, crypto crashes) break it.

## Pitfalls

- Drawdown measured on closing prices misses intraday lows; prop-firm rules
  usually use intraday equity.
- Returns resampled from a calm period make limit breaches look rare.
- Fees, funding and slippage deepen drawdowns; analyse net-of-cost equity.
