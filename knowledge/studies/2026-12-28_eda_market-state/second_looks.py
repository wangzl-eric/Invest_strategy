"""Second, independent program for looks 1 and 2 of IDEA-120 and the reading of IDEA-086.

Written from eda_plan.md and look_rules.md only. Arguments:
known | run --released COMMIT --out FILE. Returns are fractions, points are percent.
"""

import argparse
import contextlib
import io
import json
import math
import os
import re
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import second_program as sp

from alpha_research.backtests.costs.ibkr import ibkr_cost
from alpha_research.factory.config import load_factory_config
from alpha_research.review.engine import run_weights_backtest

HERE = Path(__file__).resolve().parent
YEAR = 252
NW_LAGS = 21
OTHER_SPEEDS = {
    "10 and 63": ({"fast": 10, "slow": 63}, {"fast": 2.00, "slow": 0.80}),
    "21 and 126": ({"fast": 21, "slow": 126}, {"fast": 1.58, "slow": 0.42}),
}
# name in the result -> name in second_program's books
BOOKS = {
    "step 1": "1",
    "step 2": "2",
    "step 3": "3",
    "step 2m": "2m",
    "fixed mix of step 2": "fixed 2",
    "noise mix of step 2": "noise 2",
    "fixed mix of step 2m": "fixed 2m",
    "noise mix of step 2m": "noise 2m",
    "fixed mix of step 3": "fixed 3",
    "noise mix of step 3": "noise 3",
}

SAVED_FUNDS = ["SPY", "IEF", "SGOV", "BIL"]
SAVED_STAGES = (
    "data/signal_runs/cond_trend_gate_6040_equity_leg/"
    "b536673e126ec06cdb7ec9399ffba979b1a1025b62e8039cfe996d0ada522065/stages"
)
SAVED_FILES = {
    "targets": "03_scores/weights_gated.parquet",
    "saved": "05_portfolio/returns_gated.parquet",
    "tr": "01_data/etf_bars.tr_index.parquet",
    "close": "01_data/etf_bars.close.parquet",
    "open": "01_data/etf_bars.open.parquet",
    "bill": "01_data/fred.value.parquet",
}


def day(stamp):
    return stamp.strftime("%Y-%m-%d")


# ----------------------------------------------------------------- measures


def sharpe(excess):
    return float(np.mean(excess) / np.std(excess, ddof=1) * math.sqrt(YEAR))


def size_for_ten(excess):
    """k that gives the return above bills 10% volatility."""
    return float(0.10 / (np.std(excess, ddof=1) * math.sqrt(YEAR)))


def at_ten(excess, bills):
    return bills + size_for_ten(excess) * excess


def drawdowns(returns):
    value = np.cumprod(1.0 + returns)
    return value / np.maximum(np.maximum.accumulate(value), 1.0) - 1.0


def worst_stretches(returns, days):
    fall = pd.Series(drawdowns(returns), index=days)
    below = fall < 0
    run = (below != below.shift()).cumsum()
    found = [
        {
            "from": day(part.index[0]),
            "low": day(part.idxmin()),
            "depth": float(part.min()),
        }
        for _, part in fall[below].groupby(run[below])
    ]
    return sorted(found, key=lambda stretch: stretch["depth"])[:3]


def book_measures(book, days, bills, spy_excess, size_in_force):
    excess = book["ret"].to_numpy() - bills
    k = size_for_ten(excess)
    ten = at_ten(excess, bills)
    years = len(days) / YEAR
    deepest = float(drawdowns(ten).min())
    growth = float(np.prod(1.0 + ten)) ** (1.0 / years) - 1.0
    months = pd.Series(1.0 + ten, index=days).groupby(days.to_period("M")).prod()
    cov = np.cov(k * excess, spy_excess, ddof=1)
    beta = float(cov[0, 1] / cov[1, 1])
    return {
        "sharpe": sharpe(excess),
        "k": k,
        "deepest": deepest,
        "calmar": growth / abs(deepest),
        "worst month": float(months.min() - 1.0),
        "beta to SPY": beta,
        "beta to SPY at 10%": beta / size_for_ten(spy_excess),
        "cost a year, %": float(book["cost"].sum() * 100.0 / years),
        "average SPY": float(book["w_spy"].mean()),
        "average IEF": float(book["w_ief"].mean()),
        "sessions with k x L above 1.5": int((k * size_in_force > 1.5).sum()),
        "worst stretches": worst_stretches(ten, days),
    }


def newey_west_t(gap):
    n = len(gap)
    e = gap - gap.mean()
    var = e @ e / n
    for lag in range(1, NW_LAGS + 1):
        weight = 1.0 - lag / (NW_LAGS + 1)
        var += 2.0 * weight * (e[lag:] @ e[:-lag]) / n
    return float(gap.mean() / math.sqrt(var / n))


# ----------------------------------------------------------------- lines 3 to 7


def mixes_of(step):
    return f"fixed mix of {step}", f"noise mix of {step}"


def compared(step, excess, points, falls_kept, sessions_kept):
    """Points avoided and Sharpe ratios of a step and what it is held against."""
    three = (step, *mixes_of(step))
    return {
        "avoided": {
            n: float((points[n] - points["step 1"])[falls_kept].sum()) for n in three
        },
        "sharpe": {n: sharpe(excess[n][sessions_kept]) for n in (*three, "step 2m")},
    }


def line_3(numbers, step):
    fixed, noise = mixes_of(step)
    a = numbers["avoided"]
    return a[step] > a[fixed] and a[step] > a[noise]


def line_4(numbers, step):
    fixed, noise = mixes_of(step)
    s = numbers["sharpe"]
    return s[step] > s[fixed] and s[step] >= s[noise] and s[step] >= s["step 2m"]


def lines_of(step, excess, points, masks, starts, bills, other_gaps):
    """excess: book -> daily return less bills; points: book -> one number a fall;
    masks: the sessions of each fall; other_gaps: speeds -> Sharpe gap to the fixed mix.
    """
    fixed, _ = mixes_of(step)
    falls_kept = np.ones(len(masks), dtype=bool)
    every = compared(step, excess, points, falls_kept, np.ones(len(bills), dtype=bool))
    best = int(np.argmax(points[step] - points[fixed]))
    falls_kept[best] = False
    without = compared(step, excess, points, falls_kept, ~masks[best])
    deep = {n: float(drawdowns(at_ten(excess[n], bills)).min()) for n in (step, fixed)}
    gap = every["sharpe"][step] - every["sharpe"][fixed]
    return {
        "3": bool(line_3(every, step)),
        "4": bool(line_4(every, step)),
        "5": bool(deep[step] >= deep[fixed]),
        "6": bool(line_3(without, step) and line_4(without, step)),
        "7": bool(all(np.sign(g) == np.sign(gap) for g in other_gaps.values())),
        "numbers": {
            "all falls": every,
            "deepest": deep,
            "best fall": starts[best],
            "without the best fall": without,
            "sharpe gap at other speeds": other_gaps,
        },
    }


def replacement(out, books, points, masks, lines):
    """Does step 3 replace step 2."""
    i0, i1 = out["i0"], out["i1"]
    f2, f3 = (
        {leg: out["f"][s][leg][i0 : i1 + 1] for leg in sp.LEGS} for s in ("2", "3")
    )
    differs = (f2["shares"] != f3["shares"]) | (f2["treasuries"] != f3["treasuries"])
    different = np.array([differs[m].any() for m in masks])
    more = int((different & (points["step 3"] > points["step 2"])).sum())
    count = int(different.sum())
    # in tenths of the book, so that equal amounts compare exactly
    held2, held3 = ((6 * f["shares"] + 4 * f["treasuries"]).sum() for f in (f2, f3))
    two, three = books["step 2"], books["step 3"]
    tests = {
        "differ in at least 15 falls": count >= 15,
        "avoids more in two thirds of them": count > 0 and 3 * more >= 2 * count,
        "out no more": bool(held3 >= held2),
        "sharpe no worse": three["sharpe"] >= two["sharpe"],
        "deepest fall no worse": three["deepest"] >= two["deepest"],
        "passes lines 3 to 7": all(lines["step 3"][n] for n in "34567"),
    }
    return {
        "tests": tests,
        "falls that differ": count,
        "avoids more in": more,
        "replaces": all(tests.values()),
    }


# ----------------------------------------------------------------- the falls


def fall_positions(days, falls):
    """(position of the high, of the low) of every fall among ``days``."""
    return [
        (days.get_loc(pd.Timestamp(x.start)), days.get_loc(pd.Timestamp(x.low)))
        for x in falls.itertuples()
    ]


def sale(f_shares, high, low, value, weights, opens, closes, days):
    """The sale of the shares in one fall; value and weights are step 1's at the close."""
    found = {
        "already out": bool(f_shares[high - 1] <= 0.5),
        "sold": None,
        "share ahead": None,
        "caught": False,
    }
    if found["already out"]:
        return found
    for close in range(high, low):
        if f_shares[close] <= 0.5:
            night = weights[close] @ (opens[close + 1] / closes[close] - 1.0)
            at_trade = value[close] * (1.0 + night)
            ahead = (at_trade - value[low]) / (value[high] - value[low])
            found["sold"] = day(days[close + 1])
            found["share ahead"] = float(ahead)
            found["caught"] = bool(ahead >= 0.5)
            break
    return found


def fall_rows(data, out, bounds, points):
    days, i0, i1 = data["days"], out["i0"], out["i1"]
    one = out["books"]["1"]
    value = np.full(len(days), np.nan)
    value[i0 - 1] = 1.0
    value[i0 : i1 + 1] = np.cumprod(1.0 + one["ret"].to_numpy())
    weights = np.zeros((len(days), 2))
    weights[i0 : i1 + 1] = one[["w_spy", "w_ief"]].to_numpy()
    opens = data["open"][["SPY", "IEF"]].to_numpy()
    closes = data["close"][["SPY", "IEF"]].to_numpy()
    rows = []
    for number, (high, low) in enumerate(bounds):
        row = {
            "start": day(days[high]),
            "low": day(days[low]),
            "sessions": int(low - high),
            "points": {name: float(p[number]) for name, p in points.items()},
        }
        for step in ("2", "3"):
            row[f"step {step}"] = sale(
                out["f"][step]["shares"],
                high,
                low,
                value,
                weights,
                opens,
                closes,
                days,
            )
        rows.append(row)
    return rows


def first_bad(switch, high, low):
    """Sessions from the high to the first bad close of a fall; never is infinity."""
    return next((t - high for t in range(high, low + 1) if switch[t] == 0.0), math.inf)


def half_cut(weight, high, low):
    cut = weight[high] - weight[low]
    if cut <= 0:
        return 0
    return next(
        t - high for t in range(high, low + 1) if weight[high] - weight[t] >= 0.5 * cut
    )


def checks(data, out, bounds, ief_bounds, points, rets):
    i0, i1 = out["i0"], out["i1"]
    sigma = sp.readings(data["ret"], data["cash"])[1]["SPY"].to_numpy()
    rule = 0.10 / (sigma * math.sqrt(YEAR))
    short = np.array([low - high <= 10 for high, low in bounds])
    after = [
        slice(low + 1 - i0, min(low + 21, i1) + 1 - i0)
        for (_, low), is_short in zip(bounds, short)
        if is_short
    ]
    result = {
        "volatility higher at the low": int(
            sum(sigma[low] > sigma[high] for high, low in bounds)
        ),
        "median sessions to half the cut": float(
            np.median([half_cut(rule, high, low) for high, low in bounds])
        ),
        "short falls": {"falls": int(short.sum())},
    }
    for step in ("step 2", "step 3"):
        fixed, _ = mixes_of(step)
        gap = (rets[step] - rets[fixed]) * 100.0
        result["short falls"][step] = {
            "in the falls": float((points[step] - points[fixed])[short].sum()),
            "21 sessions after": float(sum(gap[part].sum() for part in after)),
        }

    gsg = data["close"]["GSG"].to_numpy()
    rose = np.array([gsg[low] > gsg[high] for high, low in bounds])
    result["falls in which GSG rose"] = {"falls": int(rose.sum())}
    for step in ("step 2", "step 3"):
        avoided = points[step] - points["step 1"]
        result["falls in which GSG rose"][step] = float(avoided[rose].sum())

    gld = data["close"]["GLD"].to_numpy()
    hidden = [(high, low) for high, low in ief_bounds if gld[low] > gld[high]]
    result["falls of IEF in which GLD rose"] = {"falls": len(hidden)}
    for clock in sp.CLOCKS:
        own, average = (
            out["switch"][f"step {s}, treasuries {clock}"].to_numpy() for s in (2, 3)
        )
        pairs = [
            (first_bad(average, high, low), first_bad(own, high, low))
            for high, low in hidden
        ]
        result["falls of IEF in which GLD rose"][clock] = {
            "later": sum(a > b for a, b in pairs),
            "same": sum(a == b for a, b in pairs),
            "earlier": sum(a < b for a, b in pairs),
        }
    return result


# ----------------------------------------------------------------- looks 1 and 2


def gaps_at_other_speeds(data, bills):
    gaps = {"step 2": {}, "step 3": {}}
    for label, (half_life, bad_at) in OTHER_SPEEDS.items():
        other = sp.build(data, half_life=half_life, bad_at=bad_at)["books"]
        for step in ("2", "3"):
            own = sharpe(other[step]["ret"].to_numpy() - bills)
            fixed = sharpe(other[f"fixed {step}"]["ret"].to_numpy() - bills)
            gaps[f"step {step}"][label] = own - fixed
    return gaps


def evaluate(data, falls, ief_falls):
    out = sp.build(data)
    i0, i1 = out["i0"], out["i1"]
    days = data["days"][i0 : i1 + 1]
    bills = data["cash"].to_numpy()[i0 : i1 + 1]
    spy_excess = data["ret"]["SPY"].to_numpy()[i0 : i1 + 1] - bills
    size_in_force = out["size"][i0 - 1 : i1]

    frames = {name: out["books"][inner] for name, inner in BOOKS.items()}
    for step in ("2", "3"):
        frames[f"step {step} into Treasuries"] = sp.book_of(
            data, out, out["fs"][step], into_treasuries=True
        )
    rets = {name: frame["ret"].to_numpy() for name, frame in frames.items()}
    excess = {name: ret - bills for name, ret in rets.items()}

    bounds = fall_positions(data["days"], falls)
    ief_bounds = fall_positions(data["days"], ief_falls)
    masks = [
        (days > data["days"][high]) & (days <= data["days"][low])
        for high, low in bounds
    ]
    in_no_fall = ~np.logical_or.reduce(masks)
    points = {
        name: np.array([100.0 * ret[m].sum() for m in masks])
        for name, ret in rets.items()
    }

    books = {}
    for name, frame in frames.items():
        measures = book_measures(frame, days, bills, spy_excess, size_in_force)
        gap = (rets[name] - rets["step 1"]) * 100.0
        avoided = float((points[name] - points["step 1"]).sum())
        other = float(gap[in_no_fall].sum())
        if abs(avoided + other - gap.sum()) > 1e-10:
            raise RuntimeError(f"stop: falls and other days do not add up, {name}")
        measures["points avoided"] = avoided
        measures["share avoided"] = float(avoided / -points["step 1"].sum())
        measures["points on other days"] = other
        if name in BOOKS:
            for times in (2, 3):
                dearer = sp.book_of(
                    data, out, out["fs"][BOOKS[name]], cost=times * sp.COST
                )
                measures[f"sharpe at {times} times the cost"] = sharpe(
                    dearer["ret"].to_numpy() - bills
                )
        books[name] = measures

    other_gaps = gaps_at_other_speeds(data, bills)
    starts = [day(data["days"][high]) for high, _ in bounds]
    lines = {
        step: lines_of(step, excess, points, masks, starts, bills, other_gaps[step])
        for step in ("step 2", "step 3")
    }

    ledger = {}
    for look, step in (("P7-1", "step 2"), ("P7-2", "step 3")):
        fixed, _ = mixes_of(step)
        gap = at_ten(excess[step], bills) - at_ten(excess[fixed], bills)
        ledger[look] = {
            "mean gap a day": float(gap.mean()),
            "t": newey_west_t(gap),
            "n": len(gap),
        }

    return {
        "books": books,
        "lines": lines,
        "step 3 for step 2": replacement(out, books, points, masks, lines),
        "falls": fall_rows(data, out, bounds, points),
        "checks": checks(data, out, bounds, ief_bounds, points, rets),
        "ledger": ledger,
    }


# ----------------------------------------------------------------- IDEA-086's saved book


def rebuild(x, targets):
    """The daily book of ``targets`` as the recorded test ran it: held weights,
    ``ret`` and ``cash``, the bill rate of the session.
    """
    config = load_factory_config()
    tr = x["tr"]
    bill = x["bill"]["DTB3"].dropna().reindex(tr.index, method="ffill") / 100 / YEAR
    result = run_weights_backtest(
        targets,
        tr,
        open_prices=x["open"] * tr / x["close"],
        cash_rate=bill,
        financing_spread=config.financing_spread(),
        cost_fn=ibkr_cost("ibkr_tiered", config.design_capital(), slippage_bps=5.0),
    )
    frame = result.weights.reindex(columns=SAVED_FUNDS, fill_value=0.0)
    frame["ret"] = result.daily_returns
    frame["cash"] = bill.reindex(frame.index).fillna(0.0)
    return frame


def fixed_targets(targets, days):
    """The mean SPY and IEF targets in force in the period, at the same month ends."""
    rows = targets[targets.notna().any(axis=1)]
    rows = rows.reindex(columns=SAVED_FUNDS).fillna(0.0)
    in_force = rows.reindex(days).ffill().shift(1)
    in_period = (days >= sp.PERIOD_START) & (days <= sp.PERIOD_END)
    spy, ief = in_force.loc[in_period, ["SPY", "IEF"]].mean()
    rest = 1.0 - spy - ief
    held_sgov = rows["SGOV"] > 0
    fixed = pd.DataFrame({"SPY": spy, "IEF": ief}, index=rows.index)
    fixed["SGOV"] = rest * held_sgov
    fixed["BIL"] = rest * ((rows["BIL"] > 0) & ~held_sgov)
    return fixed, float(spy)


def below_half(held, high, low):
    """First session of the fall with SPY below 0.30, and the first one back."""
    under = held < 0.30 - 1e-12
    first = next((t for t in range(high, low + 1) if under[t]), None)
    if first is None:
        return None, None
    if first == high:
        while first > 0 and under[first - 1]:
            first -= 1
    back = next((t for t in range(first + 1, len(under)) if not under[t]), None)
    return first, back


def saved_gate(x, falls):
    gated = rebuild(x, x["targets"])
    saved = x["saved"].iloc[:, 0]
    if not gated.index.equals(saved.index) or not np.all(
        np.abs(gated["ret"].to_numpy() - saved.to_numpy()) <= 1e-10
    ):
        raise RuntimeError(
            "the rebuild does not give the saved daily returns: nothing is shown"
        )
    targets, average_spy = fixed_targets(x["targets"], x["tr"].index)
    mix = rebuild(x, targets)

    days = gated.index
    held = gated["SPY"].to_numpy()
    rows, begins_2008 = [], []
    for high, low in fall_positions(days, falls):
        inside = slice(high + 1, low + 1)
        ours = float(100.0 * gated["ret"].iloc[inside].sum())
        theirs = float(100.0 * mix["ret"].iloc[inside].sum())
        sold, back = below_half(held, high, low)
        rows.append(
            {
                "start": day(days[high]),
                "low": day(days[low]),
                "gated": ours,
                "fixed mix": theirs,
                "avoided": ours - theirs,
                "SPY below half from": None if sold is None else day(days[sold]),
                "back from": None if back is None else day(days[back]),
            }
        )
        begins_2008.append(days[high].year == 2008)

    in_period = (days >= sp.PERIOD_START) & (days <= sp.PERIOD_END)
    return {
        "falls": rows,
        "avoided, all falls": float(sum(r["avoided"] for r in rows)),
        "avoided, without the falls that begin in 2008": float(
            sum(r["avoided"] for r, early in zip(rows, begins_2008) if not early)
        ),
        "sharpe": {
            name: sharpe((frame["ret"] - frame["cash"])[in_period])
            for name, frame in (("gated", gated), ("fixed mix", mix))
        },
        "average SPY": average_spy,
    }


def read_saved():
    """The recorded run of IDEA-086, every frame cut at 2021-12-31."""
    root = Path(os.environ["IBKR_SHARED_ROOT"]) / SAVED_STAGES

    def read(name):
        frame = pd.read_parquet(root / name)
        frame.index = pd.to_datetime(frame.index)
        return frame.loc[: sp.PERIOD_END]

    return {key: read(name) for key, name in SAVED_FILES.items()}


# ----------------------------------------------------------------- the command line


def check_release(commit):
    """Refuse unless the code, plan, rules and falls are those of ``commit``."""

    def git(*args):
        return subprocess.run(
            ["git", "-C", str(HERE), *args], capture_output=True, text=True
        )

    known = re.fullmatch(r"[0-9a-f]{8,40}", commit) and not (
        git("rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}").returncode
    )
    if not known:
        raise SystemExit("refused: not a commit of at least 8 characters")
    frozen = ("*.py", "eda_plan.md", "look_rules.md", "falls.csv")
    changed = git("diff", "--name-only", commit, "--", *frozen)
    # a diff does not list a file git does not track yet
    untracked = git("ls-files", "--others", "--exclude-standard", "--", *frozen)
    if changed.returncode or untracked.returncode:
        raise SystemExit("refused: git could not compare with the commit")
    if changed.stdout.strip() or untracked.stdout.strip():
        raise SystemExit("refused: code, plan, rules or falls differ from the commit")


def read_falls():
    falls = pd.read_csv(HERE / "falls.csv", parse_dates=["start", "low"])
    return falls[falls["book"] == "60/40"], falls[falls["book"] == "IEF"]


def run(commit, path):
    check_release(commit)
    falls, ief_falls = read_falls()
    with contextlib.redirect_stdout(io.StringIO()):
        result = evaluate(sp.load(), falls, ief_falls)
        result["IDEA-086"] = saved_gate(read_saved(), falls)
    Path(path).write_text(json.dumps(result, indent=1, allow_nan=False))
    print("written")


# ----------------------------------------------------------------- known answers


def known_answers():
    """Six sessions: a fall on the first two, another on the next two, two more days."""
    masks = [np.arange(6) // 2 == 0, np.arange(6) // 2 == 1]
    fixed = [-0.015, -0.015, -0.0075, -0.0075, 0.015, 0.015]
    base = {
        "step 1": [-0.02, -0.02, -0.01, -0.01, 0.02, 0.02],
        "step 2": [-0.01, -0.01, -0.005, -0.005, 0.02, 0.01],
        "fixed mix of step 2": fixed,
        "noise mix of step 2": [-0.016, -0.016, -0.008, -0.008, 0.016, 0.016],
        "step 2m": fixed,
    }
    up = {"10 and 63": 0.1, "21 and 126": 0.2}
    # what is changed in the base case -> the lines 3 to 7 worked out by hand
    cases = [
        ("all five pass", {}, up, "PPPPP"),
        (
            "noise mix avoids as much (3)",
            {"noise mix of step 2": base["step 2"]},
            up,
            "FPPFP",
        ),
        (
            "month-end book has a higher Sharpe (4)",
            {"step 2m": [0.0, 0.0, 0.0, 0.0, 0.02, 0.01]},
            up,
            "PFPFP",
        ),
        (
            "fixed mix has the shallower fall (5)",
            {"fixed mix of step 2": [*fixed[:4], 0.1, -0.1]},
            up,
            "PPFPP",
        ),
        (
            "only the best fall beats the fixed mix (6)",
            {"step 2": [-0.01, -0.01, -0.0075, -0.0075, 0.02, 0.01]},
            up,
            "PPPFP",
        ),
        (
            "the gap turns at another speed (7)",
            {},
            {**up, "10 and 63": -0.1},
            "PPPPF",
        ),
    ]
    results = []
    for text, changed, gaps, expected in cases:
        excess = {n: np.array(r) for n, r in {**base, **changed}.items()}
        points = {
            n: np.array([100.0 * r[m].sum() for m in masks]) for n, r in excess.items()
        }
        lines = lines_of("step 2", excess, points, masks, ["A", "B"], np.zeros(6), gaps)
        got = "".join("P" if lines[n] else "F" for n in "34567")
        ok = got == expected and lines["numbers"]["best fall"] == "A"
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {text}: lines 3 to 7 read {got}")

    excess = {n: np.array(r) for n, r in base.items()}
    points = {
        n: np.array([100.0 * r[m].sum() for m in masks]) for n, r in excess.items()
    }
    avoided = compared("step 2", excess, points, [True, True], np.arange(6))["avoided"]
    ok = [round(v, 10) for v in avoided.values()] == [3.0, 1.5, 1.2]
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  points avoided are 3.0, 1.5 and 1.2")
    print("ALL PASS" if all(results) else "NOT ALL PASS")
    return all(results)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("known")
    real = commands.add_parser("run")
    real.add_argument("--released", required=True)
    real.add_argument("--out", required=True)
    args = parser.parse_args()
    if args.command == "known":
        raise SystemExit(0 if known_answers() else 1)
    run(args.released, args.out)


if __name__ == "__main__":
    main()
