---
name: volatility-correlation
description: Estimate volatility and correlation for risk and sizing - RiskMetrics EWMA (lambda 0.94 daily, 0.97 monthly, about 74 and 151 effective days, zero mean), GARCH(1,1) with its stationarity condition, long-run variance and half-life, realised volatility from intraday data, annualisation (252 vs 365 for crypto), the 25-day RiskMetrics month, correlations that jump in sell-offs (Longin & Solnik 2001; Forbes & Rigobon 2002), and Ledoit-Wolf covariance shrinkage. Use when someone needs a volatility forecast, a covariance matrix for VaR or position sizing, or asks why diversification failed in a crash.
---

# Volatility and correlation

Every risk number starts from a volatility and a correlation estimate, and
both change fastest exactly when they matter. Facts checked 11 December 2026;
sources in `reference.md`.

## EWMA (RiskMetrics)

```text
sigma^2_t = lambda x sigma^2_{t-1} + (1 - lambda) x r^2_{t-1}       lambda = 0.94 (daily), 0.97 (monthly)
```

- RiskMetrics (1996) picked 0.94 for daily and 0.97 for monthly data by
  minimising forecast error across many series; per-series optima ranged
  roughly 0.94-0.995.
- Effective memory at 1% tolerance: K = ln(0.01) / ln(lambda), about 74 days
  for 0.94 and 151 for 0.97.
- RiskMetrics assumes a zero mean and normal returns; its monthly horizon is 25
  trading days, scaled as 25 x daily variance.
- EWMA is GARCH(1,1) with no long-run anchor: its forecast stays flat at
  every horizon instead of reverting to normal volatility.

```python
def ewma_vol(returns, lam=0.94, seed=30):
    var = sum(r * r for r in returns[:seed]) / seed
    for r in returns[seed:]:
        var = lam * var + (1 - lam) * r * r
    return var ** 0.5
```

## GARCH(1,1) (Bollerslev 1986)

```text
sigma^2_t = omega + alpha x eps^2_{t-1} + beta x sigma^2_{t-1}     omega > 0, alpha, beta >= 0
```

- Covariance-stationary only if alpha + beta < 1; long-run variance
  V_L = omega / (1 - alpha - beta).
- h-step forecast: sigma^2_{t+h} = V_L + (alpha + beta)^(h-1) x (sigma^2_{t+1} - V_L),
  so volatility reverts; half-life = ln(0.5) / ln(alpha + beta).
- Fit by maximum likelihood (e.g. the `arch` Python package) on at least a few
  years of daily data; alpha + beta close to 1 is typical for financial
  returns.

## Realised volatility and annualisation

- Realised variance = sum of squared intraday returns; 5-minute sampling is a
  common compromise against microstructure noise.
- Annualise with sqrt(252) for exchange trading days, sqrt(365) for 24/7
  crypto, sqrt(12) monthly, sqrt(52) weekly. Basel counts 250 trading days a
  year for backtesting.

## Correlation in stress

- Correlations between markets rise in large **down** moves much more than a
  normal model implies, and not symmetrically in up moves (Longin & Solnik
  2001, extreme-value analysis of five markets 1959-1996).
- Part of the measured rise is a statistical effect of higher volatility
  (Forbes & Rigobon 2002): use both papers when explaining "correlations go to
  one in a crash".
- Practical rule: stress-test portfolios with stressed correlations (from
  2008, March 2020 or crypto crashes), not just the calm-period matrix
  (`stress-testing`).

## Shrinkage for covariance matrices

With many assets and limited history the sample covariance matrix is noisy
and badly conditioned, and optimisers exploit its errors.

- **Ledoit & Wolf (2004, J. Multivariate Analysis)**: shrink towards a scaled
  identity, Sigma* = (b^2/d^2) m I + (a^2/d^2) S, with the shrinkage intensity
  estimated from the data. `sklearn.covariance.LedoitWolf` implements this
  version.
- **"Honey, I shrunk the sample covariance matrix" (2004, J. Portfolio
  Management)**: shrink towards a constant-correlation matrix,
  Sigma = delta F + (1 - delta) S, delta clipped to [0, 1].
- Combine with EWMA weighting for a covariance that is both stable and
  responsive.

## Pitfalls

- Mixing return frequencies or annualisation conventions in one report.
- Using close-to-close volatility for assets with gaps (weekends, halts):
  intraday or range-based estimators see more.
- Correlations estimated from non-synchronous closes (different time zones)
  are biased toward zero; use weekly data or align times.
