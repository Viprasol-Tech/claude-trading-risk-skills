#!/usr/bin/env python3
"""Value at Risk and Expected Shortfall from a return or P&L series, and VaR backtests.

Part of claude-trading-risk-skills by Viprasol Tech Private Limited.

Usage:
  python var_es.py estimate returns.csv --level 0.99 --value 1000000
  python var_es.py backtest returns.csv --level 0.99 --window 250 --method historical
  python var_es.py --self-test

Input CSV: a header and one numeric column picked by name - `return`/`returns`/`ret`
(simple returns, 0.01 = 1%), `pnl` (profit and loss in currency), or
`price`/`close`/`equity`/`value`/`nav` (converted to simple returns). Other columns
(dates) are ignored. Losses are reported as positive numbers.

Methods (estimate prints all of them):
  historical    Acerbi-Tasche on m = n(1 - level): VaR = the (floor(m)+1)-th worst loss,
                ES = (sum of the floor(m) worst losses + (m - floor(m)) x the next) / m
  normal        VaR = z sigma - mu, ES = sigma phi(z) / (1 - level) - mu
  cornish-fisher normal quantile adjusted for skewness and excess kurtosis (VaR only)
  ewma          RiskMetrics: sigma_t^2 = lam sigma_{t-1}^2 + (1 - lam) r_{t-1}^2, lam 0.94, mean 0

backtest rolls the chosen method over a window, counts exceptions (loss > VaR
forecast made the day before) and reports Kupiec's proportion-of-failures test,
Christoffersen's independence and conditional-coverage tests, and the Basel
traffic-light zone (green while P(X <= exceptions) < 95%, red from 99.99%; for
250 days at 99% it prints both the 1996 plus factor and the FRTB multiplier), and
for methods with an ES forecast the Acerbi-Szekely Z2 test (about -0.7 amber,
-1.8 red). Exit codes: 0 ok, 1 backtest in the red zone or rejected at 5%,
2 bad input.
"""
from __future__ import annotations

import argparse
import csv
import io
import itertools
import math
import sys
from statistics import NormalDist

N01 = NormalDist()
RET_NAMES = ("return", "returns", "ret")
PNL_NAMES = ("pnl", "p&l", "profit")
PRICE_NAMES = ("price", "close", "equity", "value", "nav")
BASEL_PLUS = {5: 0.40, 6: 0.50, 7: 0.65, 8: 0.75, 9: 0.85}      # BCBS 1996 Table 2, 250 days at 99%; 10+: 1.00
FRTB_MULT = {5: 1.70, 6: 1.76, 7: 1.83, 8: 1.88, 9: 1.92}       # Basel MAR32.9 Table 1; 0-4: 1.50, 10+: 2.00
Z2_AMBER, Z2_RED = -0.7, -1.8                                    # Acerbi & Szekely (2014) approximate thresholds


def load_series(text: str) -> tuple[list[float], str]:
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ValueError("need a header and data rows")
    head = [h.strip().lower() for h in rows[0]]
    for names, kind in ((RET_NAMES, "return"), (PNL_NAMES, "pnl"), (PRICE_NAMES, "price")):
        col = next((head.index(n) for n in names if n in head), None)
        if col is not None:
            break
    else:
        raise ValueError("no column named return(s)/ret, pnl or price/close/equity/value/nav")
    vals = []
    for i, r in enumerate(rows[1:], 2):
        cell = r[col].strip() if col < len(r) else ""
        if not cell:
            continue
        if "," in cell:
            raise ValueError(f"line {i}: use '.' as the decimal separator")
        try:
            v = float(cell.rstrip("%")) / (100 if cell.endswith("%") else 1)
        except ValueError:
            raise ValueError(f"line {i}: {cell!r} is not a number") from None
        if not math.isfinite(v):
            raise ValueError(f"line {i}: value must be finite")
        vals.append(v)
    if kind == "price":
        if any(v <= 0 for v in vals):
            raise ValueError("prices or equity must be positive to compute returns")
        vals = [b / a - 1 for a, b in itertools.pairwise(vals)]
        kind = "return"
    if len(vals) < 20:
        raise ValueError(f"only {len(vals)} observations: need at least 20 (250+ for 99% estimates)")
    return vals, kind


def moments(x: list[float]) -> tuple[float, float, float, float]:
    n = len(x)
    mu = sum(x) / n
    var = sum((v - mu) ** 2 for v in x) / (n - 1)
    sd = math.sqrt(var)
    if sd == 0:
        return mu, 0.0, 0.0, 0.0
    m2 = sum((v - mu) ** 2 for v in x) / n
    skew = sum((v - mu) ** 3 for v in x) / n / m2 ** 1.5
    kurt = sum((v - mu) ** 4 for v in x) / n / m2 ** 2 - 3
    return mu, sd, skew, kurt


def historical(x: list[float], level: float) -> tuple[float, float]:
    losses = sorted((-v for v in x), reverse=True)            # worst first
    m = round(len(losses) * (1 - level), 9)               # no float noise around whole numbers
    k = math.floor(m)
    if k >= len(losses):
        raise ValueError("level too low for this many observations")
    var = losses[k]
    es = (sum(losses[:k]) + (m - k) * losses[k]) / m if m > 0 else var
    return var, es


def normal(x: list[float], level: float) -> tuple[float, float]:
    mu, sd, _, _ = moments(x)
    z = N01.inv_cdf(level)
    return z * sd - mu, sd * N01.pdf(z) / (1 - level) - mu


CF_MAX_SKEW, CF_MAX_KURT = 1.0, 6.0      # beyond this the expansion is unreliable (it can turn non-monotone)


def cf_quantile(z: float, s: float, k: float) -> float:
    return z + (z * z - 1) * s / 6 + (z ** 3 - 3 * z) * k / 24 - (2 * z ** 3 - 5 * z) * s * s / 36


def cornish_fisher(x: list[float], level: float) -> float | None:
    """Cornish-Fisher VaR, or None when skew/kurtosis are outside the range where the expansion is valid."""
    mu, sd, s, k = moments(x)
    z = N01.inv_cdf(1 - level)                                 # left-tail quantile (negative)
    if abs(s) > CF_MAX_SKEW or k > CF_MAX_KURT:
        return None
    q = cf_quantile(z, s, k)
    # the adjusted quantile must stay below the median and decrease further into the tail
    if q >= 0 or cf_quantile(z - 0.01, s, k) >= q:
        return None
    return -(mu + q * sd)


def ewma_sigma(x: list[float], lam: float = 0.94, seed_n: int = 30) -> float:
    """Volatility forecast for the next period after the last observation."""
    if not 0 < lam < 1:
        raise ValueError("lambda must be in (0, 1)")
    n0 = min(seed_n, len(x))
    var = sum(v * v for v in x[:n0]) / n0
    for r in x[n0:]:
        var = lam * var + (1 - lam) * r * r
    return math.sqrt(var)


def ewma(x: list[float], level: float, lam: float = 0.94) -> tuple[float, float]:
    sd = ewma_sigma(x, lam)
    z = N01.inv_cdf(level)
    return z * sd, sd * N01.pdf(z) / (1 - level)


def forecast(x: list[float], level: float, method: str) -> tuple[float, float | None]:
    """(VaR, ES) forecast for the next period; ES is None for Cornish-Fisher."""
    if method == "historical":
        return historical(x, level)
    if method == "normal":
        return normal(x, level)
    if method == "ewma":
        return ewma(x, level)
    if method == "cornish-fisher":
        v = cornish_fisher(x, level)
        if v is None:
            raise ValueError("Cornish-Fisher is outside its valid range for this window (skew or kurtosis "
                             "too large): use historical or ewma")
        return v, None
    raise ValueError(f"unknown method {method}")


def _xlogy(x: float, y: float) -> float:
    return 0.0 if x == 0 else x * math.log(y)


def kupiec(exc: int, n: int, p: float) -> tuple[float, float]:
    """Proportion-of-failures LR statistic and p-value (chi-square, 1 df)."""
    phat = exc / n
    ll0 = _xlogy(n - exc, 1 - p) + _xlogy(exc, p)
    ll1 = _xlogy(n - exc, 1 - phat) + _xlogy(exc, phat)
    lr = max(0.0, -2 * (ll0 - ll1))
    return lr, math.erfc(math.sqrt(lr / 2))


def christoffersen(hits: list[int]) -> tuple[float, float]:
    """Independence LR statistic and p-value (chi-square, 1 df) from a 0/1 exception sequence."""
    n = {(0, 0): 0, (0, 1): 0, (1, 0): 0, (1, 1): 0}
    for a, b in itertools.pairwise(hits):
        n[(a, b)] += 1
    n00, n01, n10, n11 = n[(0, 0)], n[(0, 1)], n[(1, 0)], n[(1, 1)]
    p0 = n01 / (n00 + n01) if n00 + n01 else 0.0
    p1 = n11 / (n10 + n11) if n10 + n11 else 0.0
    p = (n01 + n11) / max(1, n00 + n01 + n10 + n11)
    ll0 = _xlogy(n00 + n10, 1 - p) + _xlogy(n01 + n11, p)
    ll1 = _xlogy(n00, 1 - p0) + _xlogy(n01, p0) + _xlogy(n10, 1 - p1) + _xlogy(n11, p1)
    lr = max(0.0, -2 * (ll0 - ll1))
    return lr, math.erfc(math.sqrt(lr / 2))


def binom_cdf(k: int, n: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p), summed in log space (no overflow for long samples)."""
    if k >= n:
        return 1.0
    lp, lq = math.log(p), math.log1p(-p)
    lg_n = math.lgamma(n + 1)
    total = 0.0
    for i in range(k + 1):
        total += math.exp(lg_n - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
    return min(1.0, total)


def traffic_light(exc: int, n: int, level: float) -> tuple[str, float]:
    cum = binom_cdf(exc, n, 1 - level)
    zone = "green" if cum < 0.95 else "yellow" if cum < 0.9999 else "red"
    return zone, cum


def backtest(x: list[float], level: float, window: int, method: str) -> dict:
    if window < 20 or window >= len(x):
        raise ValueError(f"window must be at least 20 and less than the {len(x)} observations")
    hits, z2_sum = [], 0.0
    alpha = 1 - level
    for t in range(window, len(x)):
        var_t, es_t = forecast(x[t - window:t], level, method)
        hit = 1 if -x[t] > var_t else 0
        hits.append(hit)
        if hit and es_t is not None and es_t > 0:
            z2_sum += x[t] / es_t                              # P&L (negative) over ES (positive)
    exc, n = sum(hits), len(hits)
    z2 = z2_sum / (n * alpha) + 1 if method != "cornish-fisher" else None
    lr_pof, p_pof = kupiec(exc, n, 1 - level)
    lr_ind, p_ind = christoffersen(hits)
    lr_cc = lr_pof + lr_ind
    p_cc = math.exp(-lr_cc / 2)                                # chi-square, 2 df
    zone, cum = traffic_light(exc, n, level)
    return {"days": n, "exceptions": exc, "expected": n * (1 - level), "kupiec": (lr_pof, p_pof),
            "independence": (lr_ind, p_ind), "conditional_coverage": (lr_cc, p_cc), "zone": zone,
            "cumulative_probability": cum, "z2": z2}


def self_test() -> None:
    # normal VaR / ES at 99% for N(0,1): 2.3263 and 2.6652
    z = N01.inv_cdf(0.99)
    assert abs(z - 2.326348) < 1e-6 and abs(N01.pdf(z) / 0.01 - 2.665214) < 1e-6
    data = [N01.inv_cdf((i + 0.5) / 1000) for i in range(1000)]          # an exactly normal sample
    v, e = normal(data, 0.99)
    assert abs(v - 2.326) < 0.02 and abs(e - 2.665) < 0.02, (v, e)
    assert abs(cornish_fisher(data, 0.99) - v) < 0.02                    # no skew/kurtosis: same as normal
    posskew = data[:-20] + [8.0] * 20                                     # huge positive skew
    assert cornish_fisher(posskew, 0.99) is None                          # flagged instead of a negative VaR
    try:
        forecast(posskew, 0.99, "cornish-fisher")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid Cornish-Fisher used in a backtest")
    # long samples: binomial CDF stays finite and matches the exact sum where that is computable
    assert abs(binom_cdf(4, 250, 0.01) - sum(math.comb(250, i) * 0.01 ** i * 0.99 ** (250 - i) for i in range(5))) < 1e-12
    assert 0.0 <= binom_cdf(500, 6000, 0.1) <= 1.0 and binom_cdf(700, 6000, 0.1) > 0.99
    # historical: losses 1..100, 97.5% -> m = 2.5: VaR = 3rd worst = 98, ES = (100 + 99 + 0.5 x 98) / 2.5
    x = [-float(i) for i in range(1, 101)]
    hv, he = historical(x, 0.975)
    assert hv == 98 and abs(he - (100 + 99 + 49) / 2.5) < 1e-12
    hv, he = historical(x, 0.99)                                          # m = 1: VaR = 2nd worst, ES = worst
    assert hv == 99 and he == 100
    # fat left tail raises Cornish-Fisher VaR above normal
    skewed = data[:-4] + [-4.0] * 4                                       # moderate fat left tail
    cf = cornish_fisher(skewed, 0.99)
    assert cf is not None and cf > normal(skewed, 0.99)[0], (cf, moments(skewed))
    # EWMA: constant returns converge to that size
    assert abs(ewma_sigma([0.01] * 500) - 0.01) < 1e-12
    # Kupiec: zero statistic when exceptions equal the expectation
    assert kupiec(5, 500, 0.01)[0] < 1e-12 and kupiec(0, 250, 0.01)[0] > 0
    lr, pv = kupiec(10, 250, 0.01)
    assert lr > 3.84 and pv < 0.05
    # T = 250 at 99%: 0 exceptions is rejected too (LR 5.03, too conservative); 1-6 accepted
    assert abs(kupiec(0, 250, 0.01)[0] - 5.025) < 0.01
    assert [k for k in range(15) if kupiec(k, 250, 0.01)[1] >= 0.05] == list(range(1, 7))
    # Basel traffic light for 250 days at 99%: green 0-4, yellow 5-9, red 10+ (BCBS 1996 table)
    zones = [traffic_light(k, 250, 0.99)[0] for k in range(12)]
    assert zones == ["green"] * 5 + ["yellow"] * 5 + ["red"] * 2, zones
    assert abs(binom_cdf(4, 250, 0.01) - 0.8922) < 0.0001 and abs(binom_cdf(5, 250, 0.01) - 0.9588) < 0.0001
    # Christoffersen: clustered exceptions are detected, spread ones are not
    clustered = [0] * 240 + [1] * 10
    spread = ([0] * 24 + [1]) * 10
    assert christoffersen(clustered)[1] < 0.01 and christoffersen(spread)[1] > 0.05
    # backtest end to end on a normal series with a vol jump: EWMA adapts better than a long window
    import random
    rng = random.Random(1)
    series = [rng.gauss(0, 0.01) for _ in range(600)] + [rng.gauss(0, 0.03) for _ in range(250)]
    bt_h = backtest(series, 0.99, 250, "historical")
    bt_e = backtest(series, 0.99, 250, "ewma")
    assert bt_h["exceptions"] > bt_e["exceptions"], (bt_h["exceptions"], bt_e["exceptions"])
    assert bt_h["z2"] < bt_e["z2"]                                  # ES test also penalises the slow model
    calm = [rng.gauss(0, 0.01) for _ in range(1500)]
    assert abs(backtest(calm, 0.975, 500, "normal")["z2"]) < 0.5    # correct model: Z2 near 0
    s, kind = load_series("date,close\n1,100\n2,101\n" + "".join(f"{i},{100 + i % 3}\n" for i in range(3, 40)))
    assert kind == "return" and len(s) == 38
    for bad in ("x\n1\n", "returns\n" + "a\n" * 30, "close\n" + "-1\n" * 30, "returns\n1,5\n"):
        try:
            load_series(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {bad[:20]!r}")
    print("var_es self-test passed")


def main() -> int:
    ap = argparse.ArgumentParser(description="VaR and Expected Shortfall, and VaR backtests")
    ap.add_argument("--self-test", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    e = sub.add_parser("estimate")
    e.add_argument("file")
    e.add_argument("--level", type=float, default=0.99)
    e.add_argument("--value", type=float, help="portfolio value, to show return VaR in currency")
    e.add_argument("--horizon", type=int, default=1, help="days; scaled by sqrt(horizon) (see the caveat)")
    e.add_argument("--lam", type=float, default=0.94)
    b = sub.add_parser("backtest")
    b.add_argument("file")
    b.add_argument("--level", type=float, default=0.99)
    b.add_argument("--window", type=int, default=250)
    b.add_argument("--method", choices=("historical", "normal", "ewma", "cornish-fisher"), default="historical")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    try:
        if a.cmd not in ("estimate", "backtest"):
            ap.print_help()
            return 2
        if not 0.5 < a.level < 1:
            raise ValueError("level must be between 0.5 and 1, e.g. 0.99")
        with open(a.file, encoding="utf-8-sig") as fh:
            x, kind = load_series(fh.read())
        unit = "of value" if kind == "return" else "(currency)"
        if a.cmd == "estimate":
            if a.horizon < 1:
                raise ValueError("horizon must be at least 1 day")
            h = a.horizon
            mu, sd, s, k = moments(x)
            rows = [("historical", *historical(x, a.level), mu), ("normal", *normal(x, a.level), mu),
                    ("cornish-fisher", cornish_fisher(x, a.level), None, mu), ("ewma", *ewma(x, a.level, a.lam), 0.0)]

            def scaled(v, m):
                # one-day figure = spread term - mean; scale the spread by sqrt(h) and the mean by h
                return (v + m) * math.sqrt(h) - m * h

            print(f"{len(x)} observations, level {a.level:.3g}, horizon {h} day(s); losses are positive")
            for name, var, es, m in rows:
                if var is None:
                    print(f"  {name:<15} not valid here (skew {s:.2f}, excess kurtosis {k:.2f} outside the "
                          "expansion's range)")
                    continue
                fmt = (lambda v: f"{v:.4%}") if kind == "return" else (lambda v: f"{v:,.2f}")
                line = f"  {name:<15} VaR {fmt(scaled(var, m)):>12}"
                line += f"   ES {fmt(scaled(es, m)):>12}" if es is not None else ""
                if a.value and kind == "return":
                    line += f"   = {scaled(var, m) * a.value:,.0f} at risk"
                print(line + f"  {unit}")
            print(f"mean {mu:.5g}, sd {sd:.5g}, skew {s:.2f}, excess kurtosis {k:.2f}")
            if k > 1 or abs(s) > 0.5:
                print("note: fat tails or skew: the normal figures understate risk; prefer historical "
                      "(and Cornish-Fisher only when it is shown as valid)")
            if a.horizon > 1:
                print("note: sqrt-of-time scaling assumes independent, identically distributed returns")
            if len(x) < 250 and a.level >= 0.99:
                print("note: fewer than 250 observations: a 99% historical estimate rests on 2-3 data points")
            return 0
        r = backtest(x, a.level, a.window, a.method)
        print(f"{a.method} VaR at {a.level:.3g}, {a.window}-day window: {r['exceptions']} exceptions in "
              f"{r['days']} days (expected {r['expected']:.1f})")
        for name in ("kupiec", "independence", "conditional_coverage"):
            lr, p = r[name]
            verdict = "rejected" if p < 0.05 else "not rejected"
            print(f"  {name:<22} LR {lr:7.3f}   p {p:.4f}   {verdict} at 5%")
        zone = r["zone"]
        exc = r["exceptions"]
        basel_case = r["days"] == 250 and abs(a.level - 0.99) < 1e-12
        label = {"green": "GREEN", "yellow": "YELLOW (FRTB: AMBER)" if basel_case else "YELLOW", "red": "RED"}[zone]
        print(f"  traffic light: {label} (P(X <= {exc}) = {r['cumulative_probability']:.4%})")
        if r["days"] == 250 and abs(a.level - 0.99) < 1e-12:
            plus = BASEL_PLUS.get(exc, 1.0 if exc >= 10 else 0.0)
            mult = FRTB_MULT.get(exc, 2.0 if exc >= 10 else 1.5)
            print(f"  capital: 1996 plus factor {plus:.2f} (on a base of 3); FRTB multiplier {mult:.2f}")
        elif r["days"] != 250:
            print("  (Basel scores 250-day windows; zones here use the same binomial rule for this sample size)")
        if r["z2"] is not None:
            z2 = r["z2"]
            if abs(a.level - 0.975) < 1e-12:
                z2zone = "red" if z2 <= Z2_RED else "amber" if z2 <= Z2_AMBER else "green"
                print(f"  ES test (Acerbi-Szekely Z2): {z2:+.3f}  {z2zone} (0 = right; thresholds -0.7 / -1.8 "
                      "are calibrated for 97.5% and about 250 days)")
            else:
                print(f"  ES test (Acerbi-Szekely Z2): {z2:+.3f} (0 = right, negative = underestimates; zone "
                      "thresholds apply at --level 0.975 only)")
        bad = zone == "red" or r["kupiec"][1] < 0.05 or r["conditional_coverage"][1] < 0.05
        return 1 if bad else 0
    except (OSError, ValueError, UnicodeDecodeError, ZeroDivisionError, OverflowError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
