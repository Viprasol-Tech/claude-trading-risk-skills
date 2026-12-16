---
name: var-backtesting
description: Backtest VaR and Expected Shortfall models properly - counting exceptions, Kupiec's proportion-of-failures test (at 250 days and 99%, 1-6 exceptions pass and 0 also fails), Christoffersen's independence and conditional-coverage tests for clustered exceptions, the Basel traffic light (1996 - green 0-4, yellow 5-9 with plus factors 0.40-0.85, red 10+ on a base multiplier of 3; FRTB - green/amber/red with multipliers 1.50, 1.70-1.92 and 2.00, backtested on 99% one-day VaR bank-wide and 97.5% plus 99% at desk level, desks failing above 12 or 30 exceptions), and Acerbi-Szekely's Z2 test for Expected Shortfall. Includes a tested rolling backtester. Use when someone validates a risk model, asks whether their VaR is too optimistic, or prepares model-validation evidence.
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/../var-es/scripts/var_es.py *)
---

# VaR backtesting

A VaR model that is never checked is a guess. Backtesting compares each
day's VaR forecast (made the day before) with the actual P&L and asks
whether losses beyond VaR happen as often, and as randomly, as they should.
Facts checked 11 December 2026 against BCBS documents and the original
papers; sources in `reference.md`.

## Tool

```bash
python ${CLAUDE_SKILL_DIR}/../var-es/scripts/var_es.py backtest returns.csv --level 0.99 --window 250 --method historical
python ${CLAUDE_SKILL_DIR}/../var-es/scripts/var_es.py backtest returns.csv --level 0.99 --window 250 --method ewma
```

It re-estimates VaR each day from the previous `--window` days, counts
exceptions, and prints Kupiec, Christoffersen, the traffic-light zone (with
the 1996 plus factor and FRTB multiplier when the test covers 250 days at
99%) and, for methods with an ES forecast, the Z2 test. Exit code 1 means red
or rejected at 5%.

## Tests

- **Kupiec (1995), proportion of failures**: does the exception rate match
  1 - level? LR = -2 ln[(1-p)^(T-x) p^x] + 2 ln[(1-x/T)^(T-x) (x/T)^x],
  chi-square with 1 degree of freedom (reject above 3.84). With 250 days at
  99%, only 1-6 exceptions pass; **zero also fails** (the model is too
  conservative). The test has little power at 250 days: it cannot reliably
  tell a 99% model from a 98% one.
- **Christoffersen (1998)**: exceptions should not cluster. The independence
  test compares the chance of an exception after an exception with the chance
  after a normal day (chi-square, 1 df); conditional coverage = Kupiec +
  independence (chi-square, 2 df, reject above 5.99). Clustering means the
  model reacts too slowly to volatility.
- **Acerbi & Szekely (2014) Z2 for ES**: Z2 = sum(P&L on exception days / ES
  forecast) / (T x tail probability) + 1. Zero is right; negative means ES is
  underestimated. Their thresholds (about -0.7 amber, -1.8 red) are calibrated
  for **ES at 97.5% over about 250 days**; at 99% the right cut-offs are much
  lower, so run `--level 0.975` for the zone (the tool shows a zone only
  there). They are also less reliable for very heavy tails.

## Basel traffic light

Count exceptions over the last 250 days at 99%:

| Exceptions | 1996 zone | Plus factor (on 3) | FRTB zone | FRTB multiplier | P(X <= k) if the model is right |
|---|---|---|---|---|---|
| 0-4 | green | 0.00 | green | 1.50 | up to 89.22% |
| 5 | yellow | 0.40 | amber | 1.70 | 95.88% |
| 6 | yellow | 0.50 | amber | 1.76 | 98.63% |
| 7 | yellow | 0.65 | amber | 1.83 | 99.60% |
| 8 | yellow | 0.75 | amber | 1.88 | 99.89% |
| 9 | yellow | 0.85 | amber | 1.92 | 99.97% |
| 10+ | red | 1.00 | red | 2.00 | 99.99% |

- Zones come from the binomial distribution: yellow/amber once the
  cumulative probability reaches 95%, red at 99.99%. The tool applies the same
  rule to other sample sizes.
- In 1996 a red zone raised the multiplier automatically from 3 to 4; yellow
  was a presumption the bank could rebut. Basel lists the usual causes:
  integrity problems (missing positions, wrong data), a model that could be
  more accurate, bad luck (volatility or correlations moved unexpectedly), and
  intraday trading.
- **FRTB**: backtesting is on 1-day **VaR at 99%** bank-wide against both
  actual and hypothetical P&L (the larger count applies). Trading desks are
  tested at both 97.5% and 99%; a desk with more than 12 exceptions at 99%,
  or 30 at 97.5%, in 12 months loses internal-model approval. Missing P&L or
  VaR counts as an exception.

## How to backtest well

1. Use forecasts made **before** the day (no overlap with the realised P&L).
2. Test hypothetical P&L (positions frozen) separately from actual P&L
   (which includes intraday trading and fees).
3. Look at **when** exceptions happen, not only how many: a cluster in one
   week is a model problem even with a passing count.
4. Re-run after every model change and keep the results as evidence.
5. Compare models on the same data (historical vs EWMA vs filtered): the one
   that adapts to volatility usually passes when markets change regime.
