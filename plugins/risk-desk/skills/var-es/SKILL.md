---
name: var-es
description: Compute and explain Value at Risk and Expected Shortfall correctly - loss sign conventions, historical simulation (Acerbi-Tasche tail averaging), parametric normal (z 1.6449 / 1.9600 / 2.3263), Cornish-Fisher for skew and fat tails, RiskMetrics EWMA (lambda 0.94 daily), filtered historical simulation and Monte Carlo, square-root-of-time scaling and why it breaks, coherence (VaR is not subadditive, ES is), and the Basel FRTB move to 97.5% ES over liquidity horizons of 10-120 days with its December 2026 status (EU 1 Jan 2027, UK internal models 1 Jan 2028, US re-proposed March 2026, India 1 Apr 2027 on a simplified approach). Includes a tested calculator that prints every method side by side. Use when someone asks how much a strategy or portfolio could lose, builds a risk report, or compares VaR methods.
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/scripts/var_es.py *)
---

# VaR and Expected Shortfall

**VaR at 99%**: the loss that should be exceeded on only 1% of days.
**Expected Shortfall (ES) at 97.5%**: the average loss on the worst 2.5% of
days, i.e. how bad it is when it is bad. Both are reported as positive
losses. Facts checked 11 December 2026; sources in `reference.md`.

## Tool

```bash
python ${CLAUDE_SKILL_DIR}/scripts/var_es.py estimate returns.csv --level 0.99 --value 1000000
python ${CLAUDE_SKILL_DIR}/scripts/var_es.py estimate pnl.csv --level 0.975
```

The CSV needs a `returns` (or `ret`), `pnl`, or `close`/`equity`/`nav` column.
It prints historical, normal, Cornish-Fisher and EWMA VaR (and ES where
defined) side by side, plus mean, volatility, skew and excess kurtosis,
and warns when the tails are fat or the sample is too short.

## Methods

| Method | How | Strength | Weakness |
|---|---|---|---|
| Historical | empirical quantile of past P&L | no distribution assumption | slow to react; only knows the window |
| Normal | z sigma - mu | simple, smooth | understates fat tails |
| Cornish-Fisher | normal quantile adjusted for skew and kurtosis | cheap fat-tail fix | invalid for large skew or kurtosis (the tool refuses beyond abs(skew) 1 or excess kurtosis 6) |
| EWMA (RiskMetrics) | sigma^2 = 0.94 sigma^2 + 0.06 r^2, mean 0 | reacts to volatility changes | still normal tails |
| Filtered historical | historical returns rescaled by today's EWMA/GARCH vol | fat tails and fast reaction | more moving parts |
| Monte Carlo | simulate risk factors, revalue positions | options and non-linear books | model risk; slow |

Normal quantiles: z = 1.6449 (95%), 1.9600 (97.5%), 2.3263 (99%).
RiskMetrics' 95% VaR is the familiar 1.65 sigma. Under normality ES at 97.5%
(2.338 sigma) is almost the same as VaR at 99% (2.326 sigma); with fat tails
ES is larger, which is the point of using it.

Historical estimates here use the Acerbi-Tasche rule: with m = n x (1 - level)
tail observations, VaR is the (floor(m)+1)-th worst loss and ES averages the
worst m losses (fractional weight on the last one). With 250 days at 99%, VaR
rests on the 3rd worst day: keep at least 250 observations and prefer
500-1,000.

## Pitfalls

- **Sign**: losses are positive. A "VaR of -2%" in someone's report usually
  means a 2% loss; say which convention you use.
- **Square-root of time**: scale the volatility part by sqrt(h) and the mean
  by h (the tool does this with `--horizon`). It assumes
  independent, identically distributed returns. It fails with volatility
  clustering, autocorrelation and jumps. FRTB forbids scaling 1-day ES to 10
  days; it requires 10-day shocks (overlapping windows allowed).
- **Annualisation**: sqrt(252) for exchange-traded markets, sqrt(365) for
  24/7 crypto; mixing them misstates crypto volatility by about 20%.
- **VaR is not subadditive** (Artzner et al. 1999): the VaR of two books can
  exceed the sum of their VaRs, so VaR can punish diversification. ES is
  coherent.
- **VaR says nothing beyond the threshold**: two strategies with equal VaR
  can have very different ES; report both.
- **Leverage and P&L series**: compute on P&L or returns of the actual
  levered position, not the underlying asset.

## Basel FRTB (for context)

- Internal models measure risk with **ES at 97.5%**, computed daily, over a
  10-day base horizon cascaded to liquidity horizons of 10, 20, 40, 60 and 120
  days by risk factor (large-cap equity 10, small-cap 20, credit high yield
  60...), calibrated to the most stressful 12 months back to 2007, with data
  updated at least quarterly.
- **Backtesting still uses 1-day VaR at 99%** bank-wide (`var-backtesting`).
- Status (December 2026): EU applies FRTB from 1 January 2027 with relief to
  end-2029; UK internal models from 1 January 2028; the US re-proposed its
  rules in March 2026 and has no final rule; RBI's market-risk Directions take
  effect 1 April 2027 on a simplified standardised approach.
