---
name: stress-testing
description: Stress-test trading books and bots - historical scenarios with dated moves (19 Oct 1987 DJIA -22.6%; 29 Sep 2008 S&P 500 -8.81%; 12 and 16 Mar 2020 S&P 500 -9.51% and -11.98%; 5 Aug 2024 Nikkei -12.40%; 15 Jan 2015 Swiss franc floor removal; Terra/LUNA May 2022; FTX Nov 2022), hypothetical and reverse stress tests (start from failure and work back), the BCBS stress-testing principles (Oct 2018, nine principles), stressed correlations and liquidity horizons, CME SPAN and SPAN 2 margin, and crypto-specific scenarios (exchange failure, stablecoin de-peg, 24/7 gaps). Use when someone asks what happens to their portfolio in a crash, sets limits that must survive a crisis, or designs scenarios for a risk report.
---

# Stress testing

VaR describes normal bad days; stress tests describe the days that end
firms. Run named historical scenarios, a few hypothetical ones, and at least
one reverse stress test. Facts checked 11 December 2026; sources in
`reference.md`. Index moves are single-day closes unless stated.

## Historical scenarios

| Date | Event | Move |
|---|---|---|
| 19 Oct 1987 | Black Monday | DJIA -22.6% (-508 points); S&P 500 about -20.5%; Nikkei -14.9% on 20 Oct |
| 29 Sep 2008 | US House rejects TARP | S&P 500 -8.81%; DJIA -6.98% (-777.68 points) |
| 12 Mar 2020 | Covid sell-off | S&P 500 -9.51%; DJIA -9.99% |
| 16 Mar 2020 | Covid sell-off | S&P 500 -11.98%, the worst day since 1987 |
| 15 Jan 2015 | SNB drops the EUR/CHF 1.20 floor | EUR/CHF about -14% at the close, far more intraday on some venues; stops filled far through; several FX brokers failed |
| May 2022 | Terra/LUNA | UST lost its peg from about 9 May; UST and LUNA fell close to zero |
| 6-11 Nov 2022 | FTX | withdrawal run, then Chapter 11 on 11 Nov: assets frozen, not just repriced |
| 5 Aug 2024 | Yen carry unwind | Nikkei 225 -12.40%, its largest point fall; rebounded over 10% the next day |

Apply the moves to today's positions, together with **stressed correlations
and volatilities** from the same episode (correlations between risk assets
rise sharply in sell-offs; `volatility-correlation`).

## Hypothetical and reverse stress tests

- **Hypothetical**: shocks that have not happened but could (exchange outage
  during a gap, a 30% crypto move in an hour, a broker failure, a 5x jump in
  margin requirements).
- **Reverse stress test**: start from the outcome you cannot survive (account
  wiped out, margin call you cannot meet, prop-firm limit breached) and work
  backwards to the scenarios that cause it, then judge how plausible they are.
  BCBS and the UK rules (SYSC 20: test the business plan to failure) use this;
  the failure point is often reached before capital runs out, when
  counterparties stop dealing with you.

## Liquidity and margin

- Ask how long it takes to exit: days = position / (participation rate x ADV),
  with 10-20% of ADV a common cap. FRTB uses liquidity horizons of 10-120 days
  by risk factor as a template.
- Futures margin can rise during stress exactly when you need cash. CME uses
  SPAN (scenario risk arrays) and is migrating to SPAN 2 (a VaR-based
  framework): energy moved first (CME CORE defaulted to SPAN 2 from 8 Sep 2023)
  and equity products from 15 Nov 2024; check CME's daily MARGIN002 report for
  which contracts are live.
- Crypto: model exchange failure (funds inaccessible), stablecoin de-pegs,
  liquidation cascades and 24/7 gaps; price-only VaR captures none of them.

## BCBS principles (October 2018)

Stress tests should have clear objectives, governance, use in real
decisions, coverage of material risks with severe enough stresses, adequate
resources, good data and IT, fit-for-purpose models, regular challenge, and
clear communication. Small firms can scale these down but not skip them.

## Doing it

1. Pick 5-8 scenarios: 3-4 historical, 2-3 hypothetical, 1 reverse.
2. Revalue every position (including options, not just delta) and include
   margin and funding effects.
3. Report the loss in currency and as a share of capital next to your limits.
4. Decide in advance what you will do if a scenario breaches a limit (cut
   size, hedge, add capital), and write it down.
5. Re-run monthly and whenever the book changes materially.
