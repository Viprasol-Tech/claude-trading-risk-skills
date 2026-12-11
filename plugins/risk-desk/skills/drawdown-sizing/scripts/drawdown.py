#!/usr/bin/env python3
"""Drawdown statistics for an equity curve, and the chance of hitting a drawdown limit.

Part of claude-trading-risk-skills by Viprasol Tech Private Limited.

Usage:
  python drawdown.py stats equity.csv --periods-per-year 252
  python drawdown.py limit equity.csv --limit 0.10 --horizon 60 --sims 20000 --block 5 --seed 7
  python drawdown.py --self-test

Input CSV: a header with an `equity`/`value`/`nav`/`close`/`price` column (or
`return`/`returns`/`ret` with simple returns, compounded from 1.0) and an optional
`date`/`time` column used for labels.

stats   maximum drawdown (peak-to-trough fall as a share of the peak) with its peak,
        trough and recovery dates, the longest time under water, the current drawdown,
        annualised return and volatility, and the Calmar ratio (annual return / max DD).
limit   resamples historical returns (blocks of --block periods keep some
        autocorrelation) to estimate the probability that the equity falls --limit
        below its running peak within --horizon periods, starting at a new peak.
        This is a rough guide: history may not contain the next crisis.
Exit codes: 0 ok, 2 bad input.
"""
from __future__ import annotations

import argparse
import csv
import io
import itertools
import math
import random
import sys

EQUITY_NAMES = ("equity", "value", "nav", "close", "price", "balance")
RET_NAMES = ("return", "returns", "ret")
DATE_NAMES = ("date", "time", "timestamp", "day")


def load(text: str) -> tuple[list[float], list[str]]:
    rows = [r for r in csv.reader(io.StringIO(text.lstrip("﻿"))) if any(c.strip() for c in r)]
    if len(rows) < 3:
        raise ValueError("need a header and at least 2 data rows")
    head = [h.strip().lower() for h in rows[0]]
    dcol = next((head.index(n) for n in DATE_NAMES if n in head), None)
    ecol = next((head.index(n) for n in EQUITY_NAMES if n in head), None)
    rcol = next((head.index(n) for n in RET_NAMES if n in head), None)
    if ecol is None and rcol is None:
        raise ValueError("no equity/value/nav/close/price/balance or return(s) column")
    col = ecol if ecol is not None else rcol
    vals, labels = [], []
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
        labels.append(r[dcol].strip() if dcol is not None and dcol < len(r) else str(i - 1))
    if ecol is None:
        if any(v < -1 for v in vals):
            raise ValueError("a return below -100% is impossible for an unlevered account")
        eq, e = [1.0], 1.0
        for v in vals:
            e *= 1 + v
            eq.append(e)
        return eq, ["start", *labels]
    if vals[0] <= 0:
        raise ValueError("the first equity value must be positive (the starting capital)")
    if any(v < 0 for v in vals):
        raise ValueError("equity cannot be negative (use returns, or add the starting capital)")
    return vals, labels


def drawdowns(eq: list[float]) -> dict:
    peak_i, peak = 0, eq[0]
    best = {"max_dd": 0.0, "peak": 0, "trough": 0, "recovery": None}
    longest, under_start = 0, None
    cur_trough = (0.0, 0)
    for i, v in enumerate(eq):
        if v >= peak:
            if under_start is not None:
                longest = max(longest, i - under_start)
                if best["peak"] == peak_i and best["recovery"] is None and best["max_dd"] > 0:
                    best["recovery"] = i
            peak, peak_i, under_start = v, i, None
            cur_trough = (0.0, i)
            continue
        if under_start is None:
            under_start = peak_i
        dd = 1 - v / peak
        if dd > cur_trough[0]:
            cur_trough = (dd, i)
        if dd > best["max_dd"]:
            best = {"max_dd": dd, "peak": peak_i, "trough": i, "recovery": None}
    if under_start is not None:
        longest = max(longest, len(eq) - 1 - under_start)
    best["current_dd"] = 1 - eq[-1] / peak
    best["longest_underwater"] = longest
    return best


def annualised(eq: list[float], periods_per_year: float) -> tuple[float | None, float]:
    """(CAGR, annual volatility); CAGR is None for less than a year of data or if it overflows."""
    n = len(eq) - 1
    rets = [b / a - 1 if a > 0 else -1.0 for a, b in itertools.pairwise(eq)]
    try:
        cagr = (eq[-1] / eq[0]) ** (periods_per_year / n) - 1 if n >= periods_per_year else None
    except OverflowError:
        cagr = None
    mu = sum(rets) / n
    sd = math.sqrt(sum((r - mu) ** 2 for r in rets) / (n - 1)) if n > 1 else 0.0
    return cagr, sd * math.sqrt(periods_per_year)


def hit_probability(rets: list[float], limit: float, horizon: int, sims: int, block: int, seed: int | None,
                    start_dd: float = 0.0, static: bool = False) -> float:
    """Chance of equity falling `limit` below the reference within `horizon` periods.

    The reference is the running peak (trailing limit) or a fixed level (static limit, e.g. a prop firm's
    maximum loss from the starting balance). The path starts `start_dd` below the reference, so an account
    already in drawdown is closer to the limit."""
    if not 0 <= start_dd < 1:
        raise ValueError("current drawdown must be a fraction in [0, 1)")
    if start_dd >= limit:
        return 1.0
    if not 0 < limit < 1:
        raise ValueError("limit must be a fraction between 0 and 1, e.g. 0.1 for 10%")
    if horizon < 1 or sims < 100 or block < 1:
        raise ValueError("horizon >= 1, sims >= 100 and block >= 1 are required")
    if block > len(rets):
        raise ValueError("block is longer than the return history")
    rng = random.Random(seed)
    hits = 0
    starts = len(rets) - block + 1
    for _ in range(sims):
        peak = 1.0
        eq = 1.0 - start_dd
        t = 0
        hit = False
        while t < horizon and not hit:
            s = rng.randrange(starts)
            for r in rets[s:s + block]:
                eq *= 1 + r
                if not static:
                    peak = max(peak, eq)
                t += 1
                if eq <= peak * (1 - limit):
                    hit = True
                    break
                if t >= horizon:
                    break
        hits += hit
    return hits / sims


def self_test() -> None:
    eq = [100, 110, 99, 88, 95, 112, 100, 105]
    d = drawdowns(eq)
    assert abs(d["max_dd"] - 0.2) < 1e-12 and (d["peak"], d["trough"], d["recovery"]) == (1, 3, 5), d
    assert abs(d["current_dd"] - (1 - 105 / 112)) < 1e-12 and d["longest_underwater"] == 4
    up = drawdowns([1, 2, 3, 4])
    assert up["max_dd"] == 0 and up["recovery"] is None and up["longest_underwater"] == 0
    never = drawdowns([100, 90, 80, 85])
    assert never["recovery"] is None and never["longest_underwater"] == 3
    cagr, vol = annualised([100, 110, 121], 1)
    assert abs(cagr - 0.10) < 1e-12 and vol == 0
    eq_r, lab = load("date,returns\nd1,0.1\nd2,-0.5\nd3,1\n")
    assert lab[0] == "start" and abs(eq_r[-1] - 1.1) < 1e-12 and abs(drawdowns(eq_r)["max_dd"] - 0.5) < 1e-12
    # bootstrap: a strategy that always loses 1% hits a 10% limit within 11 periods, never within 9
    assert hit_probability([-0.01] * 50, 0.1, 11, 200, 1, 1) == 1.0
    assert hit_probability([-0.01] * 50, 0.1, 9, 200, 1, 1) == 0.0
    p = hit_probability([0.02, -0.02] * 100, 0.05, 10, 2000, 1, 3)
    assert 0 < p < 1
    assert hit_probability([0.02, -0.02] * 100, 0.05, 10, 2000, 1, 3) == p      # reproducible with a seed
    # starting in drawdown raises the odds; static limits differ from trailing ones
    rets = [0.02, -0.02] * 100
    fresh = hit_probability(rets, 0.1, 30, 4000, 1, 5)
    under = hit_probability(rets, 0.1, 30, 4000, 1, 5, start_dd=0.06)
    assert under > fresh and hit_probability(rets, 0.1, 30, 100, 1, 5, start_dd=0.12) == 1.0
    up = [0.05] + [-0.03] * 10
    assert hit_probability(up, 0.1, 6, 500, 1, 2) >= hit_probability(up, 0.1, 6, 500, 1, 2, static=True)
    # short samples: no annualised return; blown accounts and percent strings load
    assert annualised([100, 101], 252)[0] is None
    eqz, _ = load("equity\n100\n50\n0\n")
    assert drawdowns(eqz)["max_dd"] == 1.0
    assert abs(load("returns\n10%\n-5%\n")[0][-1] - 1.045) < 1e-12
    for bad in ("equity\n1\n", "date,foo\n1,2\n2,3\n", "equity\n100\n-5\n", "returns\n0.1\n-1.2\n",
                "equity\n0\n5\n"):
        try:
            load(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {bad!r}")
    print("drawdown self-test passed")


def main() -> int:
    ap = argparse.ArgumentParser(description="Drawdown statistics and drawdown-limit probability")
    ap.add_argument("--self-test", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("stats")
    s.add_argument("file")
    s.add_argument("--periods-per-year", type=float, default=252, help="252 trading days; 365 for crypto")
    lp = sub.add_parser("limit")
    lp.add_argument("file")
    lp.add_argument("--limit", type=float, required=True, help="drawdown limit as a fraction, e.g. 0.1")
    lp.add_argument("--horizon", type=int, required=True, help="periods (rows) ahead")
    lp.add_argument("--sims", type=int, default=20000)
    lp.add_argument("--block", type=int, default=5, help="block length for the bootstrap")
    lp.add_argument("--seed", type=int)
    lp.add_argument("--current-dd", type=float,
                    help="drawdown already taken, as a fraction (default: the series' current drawdown)")
    lp.add_argument("--static", action="store_true",
                    help="limit measured from a fixed level (e.g. starting balance), not the running peak")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    try:
        if a.cmd not in ("stats", "limit"):
            ap.print_help()
            return 2
        with open(a.file, encoding="utf-8-sig") as fh:
            eq, labels = load(fh.read())
        if a.cmd == "stats":
            if a.periods_per_year <= 0:
                raise ValueError("periods-per-year must be positive")
            d = drawdowns(eq)
            cagr, vol = annualised(eq, a.periods_per_year)
            print(f"{len(eq)} points from {labels[0]} to {labels[-1]}")
            if eq[-1] == 0:
                print("the account reached zero: 100% drawdown")
            print(f"max drawdown     {d['max_dd']:.2%}  (peak {labels[d['peak']]}, trough {labels[d['trough']]}, "
                  f"recovered {labels[d['recovery']] if d['recovery'] is not None else 'not yet'})")
            print(f"longest under water  {d['longest_underwater']} periods")
            print(f"current drawdown {d['current_dd']:.2%}")
            if cagr is None:
                print(f"annual return    n/a (less than {a.periods_per_year:g} periods; annualising would mislead)"
                      f"   annual volatility {vol:.2%}")
            else:
                print(f"annual return    {cagr:.2%}   annual volatility {vol:.2%}")
                if d["max_dd"] > 0:
                    print(f"Calmar ratio     {cagr / d['max_dd']:.2f}  (full-history CAGR / max drawdown; "
                          "Young's original uses 36 months)")
            return 0
        if any(v == 0 for v in eq):
            raise ValueError("the series reaches zero equity: there are no returns to resample after that")
        rets = [b / a_ - 1 for a_, b in itertools.pairwise(eq)]
        start_dd = drawdowns(eq)["current_dd"] if a.current_dd is None else a.current_dd
        p = hit_probability(rets, a.limit, a.horizon, a.sims, a.block, a.seed, start_dd, a.static)
        se = math.sqrt(p * (1 - p) / a.sims)
        kind = "static (fixed reference)" if a.static else "trailing (from the running peak)"
        print(f"P({kind} drawdown of {a.limit:.1%} within {a.horizon} periods, starting {start_dd:.2%} down) "
              f"~= {p:.1%}  (+/- {1.96 * se:.1%}, {a.sims} resamples of {a.block}-period blocks from "
              f"{len(rets)} returns)")
        print("note: daily-loss rules are not modelled; check them separately")
        print("note: resampling assumes the future looks like this history; stress-test separately")
        return 0
    except (OSError, ValueError, UnicodeDecodeError, ZeroDivisionError, OverflowError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
