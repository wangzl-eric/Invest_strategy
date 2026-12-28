"""IDEA-120: looks 1 and 2 (P7-1, P7-2) and the falls, first of two programs (goal G317, 2026-12-28).

Written before the release, tested on hand-worked and made-up numbers only. On real prices it runs only with the commit
the research lead released in writing, and it prints no number: it writes them to a file, the second program writes its
own, and only when both agree does ``record`` show them and write the two ledger rows. Section numbers are the plan's.

    looks.py run --released COMMIT --out first.json
    looks.py record --released COMMIT --first first.json --second second.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Mapping, Sequence

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import market_state as ms  # noqa: E402

STEPS = ("step 2", "step 3")
OTHER_CLOCKS = {
    "10 and 63": {"fast": (10, 2.00), "slow": (63, 0.80)},
    "21 and 126": {"fast": (21, 1.58), "slow": (126, 0.42)},
}
NW_LAGS = 21


# ---------------------------------------------------------------- section 5: the words
def sharpe(ret: pd.Series, cash: pd.Series) -> float:
    x = ret - cash
    return float(x.mean() / x.std() * np.sqrt(252))


def to_ten(ret: pd.Series, cash: pd.Series):
    """The book at 10% volatility above bills, and its constant."""
    x = ret - cash
    k = ms.TARGET_VOL / float(x.std() * np.sqrt(252))
    return cash + k * x, k


def drawdown(ret: pd.Series) -> pd.Series:
    value = (1 + ret).cumprod()
    return value / value.cummax().clip(lower=1.0) - 1


def stretches(ret: pd.Series, n: int = 3) -> List[dict]:
    """The n deepest falls from a high to a new high: first day under the high, day of the low, depth."""
    d = drawdown(ret)
    group = (d == 0).cumsum()[d < 0]
    found = [
        {
            "from": str(x.index[0].date()),
            "low": str(x.idxmin().date()),
            "depth": float(x.min()),
        }
        for _, x in d[d < 0].groupby(group)
    ]
    return sorted(found, key=lambda x: x["depth"])[:n]


def inside_fall(days: pd.DatetimeIndex, fall) -> np.ndarray:
    """The sessions of a fall: after the high, up to the low."""
    return (days > fall.start) & (days <= fall.low)


def points(ret: pd.Series, falls: pd.DataFrame) -> np.ndarray:
    """Points of a book in each fall: the plain sum of its daily returns, times 100."""
    return np.array(
        [100 * ret[inside_fall(ret.index, f)].sum() for f in falls.itertuples()]
    )


def newey_west_t(x: pd.Series, lags: int = NW_LAGS) -> float:
    """t of a mean with Bartlett weights."""
    e, n = (x - x.mean()).to_numpy(), len(x)
    var = e @ e / n
    for j in range(1, min(lags, n - 1) + 1):
        var += 2 * (1 - j / (lags + 1)) * (e[j:] @ e[:-j]) / n
    return float(x.mean() / np.sqrt(var / n))


# ---------------------------------------------------------------- section 7: the lines
def lines(
    step: str,
    ret: Mapping[str, pd.Series],
    cash: pd.Series,
    falls: pd.DataFrame,
    gaps: Mapping[str, float],
) -> dict:
    """Lines 3 to 7 for one step. ``gaps``: Sharpe gap to the own fixed mix at the other pairs of speeds."""
    fixed, noise = f"fixed mix of {step}", f"noise mix of {step}"

    def three_and_four(keep: np.ndarray, use: pd.DataFrame):
        base = points(ret["step 1"], use).sum()
        won = {b: float(points(ret[b], use).sum() - base) for b in (step, fixed, noise)}
        s = {
            b: sharpe(ret[b][keep], cash[keep]) for b in (step, fixed, noise, "step 2m")
        }
        three = won[step] > won[fixed] and won[step] > won[noise]
        four = s[step] > s[fixed] and s[step] >= s[noise] and s[step] >= s["step 2m"]
        return bool(three), bool(four), {"avoided": won, "sharpe": s}

    everything = np.ones(len(cash), bool)
    three, four, shown = three_and_four(everything, falls)
    deepest = {b: float(drawdown(to_ten(ret[b], cash)[0]).min()) for b in (step, fixed)}
    best = int(np.argmax(points(ret[step], falls) - points(ret[fixed], falls)))
    keep = ~inside_fall(cash.index, falls.iloc[best])
    three6, four6, shown6 = three_and_four(keep, falls.drop(falls.index[best]))
    gap = shown["sharpe"][step] - shown["sharpe"][fixed]
    return {
        "3": three,
        "4": four,
        "5": bool(deepest[step] >= deepest[fixed]),
        "6": three6 and four6,
        "7": bool(all(np.sign(g) == np.sign(gap) for g in gaps.values())),
        "numbers": {
            "all falls": shown,
            "deepest": deepest,
            "best fall": str(falls.iloc[best].start.date()),
            "without the best fall": shown6,
            "sharpe gap at other speeds": dict(gaps),
        },
    }


def passes(line: dict) -> bool:
    return all(line[k] for k in "34567")


def replaces(line: Mapping[str, dict], ret, f, cash, falls) -> dict:
    """Does step 3 replace step 2? Every condition of section 7."""
    days = cash.index
    differ = (f["step 2"] != f["step 3"]).any(axis=1).reindex(days)
    seen = np.array(
        [bool(differ[inside_fall(days, x)].any()) for x in falls.itertuples()]
    )
    more = points(ret["step 3"], falls) > points(ret["step 2"], falls)
    out = {s: float((1 - f[s].reindex(days) @ ms.MIX).mean()) for s in STEPS}
    s = {b: sharpe(ret[b], cash) for b in STEPS}
    deep = {b: float(drawdown(to_ten(ret[b], cash)[0]).min()) for b in STEPS}
    n, better = int(seen.sum()), int((seen & more).sum())
    tests = {
        "differ in at least 15 falls": n >= 15,
        "avoids more in two thirds of them": n > 0 and 3 * better >= 2 * n,
        "out no more": out["step 3"] <= out["step 2"],
        "sharpe no worse": s["step 3"] >= s["step 2"],
        "deepest fall no worse": deep["step 3"] >= deep["step 2"],
        "passes lines 3 to 7": passes(line["step 3"]),
    }
    return {
        "tests": tests,
        "falls that differ": n,
        "avoids more in": better,
        "replaces": all(tests.values()),
    }


# ---------------------------------------------------------------- section 5: each fall
def ahead(first: pd.DataFrame, data, day: pd.Timestamp, fall) -> float:
    """Share of the fall of step 1 that is still ahead at the open of ``day``."""
    value = (1 + first["ret"]).cumprod()
    t = value.index.get_loc(day)
    before = value.index[t - 1]
    w = first.loc[before, ["SPY", "IEF"]].to_numpy(float)
    night = (
        data["open"].loc[day, ["SPY", "IEF"]]
        / data["close"].loc[before, ["SPY", "IEF"]]
    ).to_numpy(float)
    at_open = value.iloc[t - 1] * (w @ night + 1 - w.sum())
    return float((at_open - value[fall.low]) / (value[fall.start] - value[fall.low]))


def fall_table(
    books: Mapping[str, pd.DataFrame], f, data, falls: pd.DataFrame
) -> List[dict]:
    """One row a fall: points of every book, and when each step sold half of its shares."""
    days = books["step 1"].index
    p = {b: points(x["ret"], falls) for b, x in books.items()}
    rows = []
    for i, x in enumerate(falls.itertuples()):
        row: dict = {
            "start": str(x.start.date()),
            "low": str(x.low.date()),
            "sessions": int(x.sessions),
        }
        row["points"] = {b: float(p[b][i]) for b in books}
        for step in STEPS:
            half = f[step]["shares"].reindex(data["close"].index) <= 0.5
            here = half.index
            high = here.get_loc(x.start)
            told: dict = {
                "already out": bool(half.iloc[high - 1]),
                "sold": None,
                "share ahead": None,
                "caught": False,
            }
            window = here[high : here.get_loc(x.low)]
            turned = window[half[window].to_numpy()]
            if not told["already out"] and len(turned):
                day = here[here.get_loc(turned[0]) + 1]
                share = ahead(books["step 1"], data, day, x)
                told.update(
                    {
                        "sold": str(day.date()),
                        "share ahead": share,
                        "caught": share >= 0.5,
                    }
                )
            row[step] = told
        rows.append(row)
    assert all(d in days for d in falls["low"])
    return rows


# ---------------------------------------------------------------- section 2: the checks that go with the looks
def checks(data, f, eight, ret, falls: pd.DataFrame, ief_falls: pd.DataFrame) -> dict:
    close, days = data["close"], data["close"].index
    vol = data["ret"]["SPY"].ewm(span=ms.VOL_SPAN, min_periods=ms.VOL_SPAN).std()
    higher = int(sum(vol[x.low] > vol[x.start] for x in falls.itertuples()))
    weight, wait = ms.TARGET_VOL / (vol * np.sqrt(252)), []
    for x in falls.itertuples():
        path = weight[(days >= x.start) & (days <= x.low)].to_numpy()
        cut = path[0] - path[-1]
        wait.append(int(np.argmax(path <= path[0] - cut / 2)) if cut > 0 else 0)
    p = {b: points(r, falls) for b, r in ret.items()}
    short = (falls["sessions"] <= 10).to_numpy()
    crash = {}
    for step in STEPS:
        gap = ret[step] - ret[f"fixed mix of {step}"]
        after = 0.0
        for x in falls[short].itertuples():
            i = gap.index.get_loc(x.low)
            after += 100 * float(gap.iloc[i + 1 : i + 22].sum())
        crash[step] = {
            "in the falls": float((p[step] - p[f"fixed mix of {step}"])[short].sum()),
            "21 sessions after": after,
        }
    rose = np.array(
        [close["GSG"][x.low] > close["GSG"][x.start] for x in falls.itertuples()]
    )
    gold = [
        x for x in ief_falls.itertuples() if close["GLD"][x.low] > close["GLD"][x.start]
    ]
    turns = {}
    for name in ("fast", "slow"):
        first = {}
        for step in STEPS:
            bad = eight[f"{step}, treasuries {name}"] == 0
            first[step] = np.array([_first(bad, x) for x in gold])
        a, b = first["step 2"], first["step 3"]
        turns[name] = {
            "later": int((b > a).sum()),
            "same": int((b == a).sum()),
            "earlier": int((b < a).sum()),
        }
    return {
        "volatility higher at the low": higher,
        "median sessions to half the cut": float(np.median(wait)),
        "short falls": {"falls": int(short.sum()), **crash},
        "falls in which GSG rose": {
            "falls": int(rose.sum()),
            **{s: float((p[s] - p["step 1"])[rose].sum()) for s in STEPS},
        },
        "falls of IEF in which GLD rose": {"falls": len(gold), **turns},
    }


def _first(bad: pd.Series, x) -> float:
    """Sessions from the high to the first bad close, up to the low; never counts as later than any."""
    path = bad[(bad.index >= x.start) & (bad.index <= x.low)].to_numpy()
    return float(np.argmax(path)) if path.any() else np.inf


# ---------------------------------------------------------------- every book in numbers
def measure(
    book: pd.DataFrame, cash: pd.Series, spy: pd.Series, lever: pd.Series, years: float
) -> dict:
    ten, k = to_ten(book["ret"], cash)
    deepest = float(drawdown(ten).min())
    ex, market = ten - cash, spy - cash
    beta = float(ex.cov(market) / market.var())
    grown = float((1 + ten).prod() ** (1 / years) - 1)
    return {
        "sharpe": sharpe(book["ret"], cash),
        "k": k,
        "deepest": deepest,
        "calmar": grown / -deepest,
        "worst month": float(
            (1 + ten).groupby(ten.index.to_period("M")).prod().min() - 1
        ),
        "beta to SPY": beta,
        "beta to SPY at 10%": beta / to_ten(spy, cash)[1],
        "cost a year, %": float(100 * book["cost"].sum() / years),
        "average SPY": float(book["SPY"].mean()),
        "average IEF": float(book["IEF"].mean()),
        "sessions with k x L above 1.5": int((k * lever > ms.CAP).sum()),
        "worst stretches": stretches(ten),
    }


def evaluate(data, falls: pd.DataFrame, ief_falls: pd.DataFrame) -> dict:
    """Everything looks 1 and 2 give, from prices and the list of falls."""
    days = data["close"].index
    inside = ms.period(days)
    cash, spy = data["cash"][inside], data["ret"]["SPY"][inside]
    years = inside.sum() / 252
    lever = ms.size(data["ret"])
    eight, f = ms.books(data)
    book = {name: ms.book(data, x, lever) for name, x in f.items()}
    for step in STEPS:
        book[f"{step} into Treasuries"] = ms.book(data, f[step], lever, into=True)
    ret = {name: b["ret"] for name, b in book.items()}
    gaps: Dict[str, Dict[str, float]] = {step: {} for step in STEPS}
    for name, clocks in OTHER_CLOCKS.items():
        _, g = ms.books(data, clocks)
        for step in STEPS:
            pair = [
                sharpe(ms.book(data, g[b], lever)["ret"], cash)
                for b in (step, f"fixed mix of {step}")
            ]
            gaps[step][name] = pair[0] - pair[1]
    in_force = lever.shift(1)[inside]
    numbers = {name: measure(b, cash, spy, in_force, years) for name, b in book.items()}
    base = points(ret["step 1"], falls)
    in_falls = np.any([inside_fall(cash.index, x) for x in falls.itertuples()], axis=0)
    for name, x in numbers.items():
        won = float((points(ret[name], falls) - base).sum())
        rest = float(100 * (ret[name] - ret["step 1"])[~in_falls].sum())
        if abs(won + rest - 100 * (ret[name] - ret["step 1"]).sum()) > 1e-10:
            raise AssertionError(f"{name}: falls and other days do not add up")
        x.update(
            {
                "points avoided": won,
                "share avoided": won / -base.sum(),
                "points on other days": rest,
            }
        )
    for name, x in f.items():
        for times in (2, 3):
            dear = ms.book(data, x, lever, cost=times * ms.COST)["ret"]
            numbers[name][f"sharpe at {times} times the cost"] = sharpe(dear, cash)
    line = {step: lines(step, ret, cash, falls, gaps[step]) for step in STEPS}
    ledger = {}
    for look, step in (("P7-1", "step 2"), ("P7-2", "step 3")):
        gap = to_ten(ret[step], cash)[0] - to_ten(ret[f"fixed mix of {step}"], cash)[0]
        ledger[look] = {
            "mean gap a day": float(gap.mean()),
            "t": newey_west_t(gap),
            "n": len(gap),
        }
    return {
        "books": numbers,
        "lines": line,
        "step 3 for step 2": replaces(line, ret, f, cash, falls),
        "falls": fall_table(book, f, data, falls),
        "checks": checks(data, f, eight, ret, falls, ief_falls),
        "ledger": ledger,
    }


def when_bad(eight: pd.DataFrame, regimes: pd.DataFrame) -> dict:
    """Panel P4: share of sessions on which each switch is bad, by year and by regime. No return."""
    bad = eight[ms.period(eight.index)] == 0
    state = regimes.reindex(bad.index)
    return {
        "by year": {
            str(y): g.mean().round(3).to_dict() for y, g in bad.groupby(bad.index.year)
        },
        "by regime": {
            r: {
                "on": bad[state[r] == 1].mean().round(3).to_dict(),
                "off": bad[state[r] == 0].mean().round(3).to_dict(),
            }
            for r in state
        },
    }


def panels() -> dict:
    """P4 and P8, made after both programs agree."""
    import saved_gate

    from alpha_research.signals.regimes import regime_frame

    names = ["bear_rebound", "high_inflation", "stock_bond_corr_positive"]
    eight, f = ms.books(ms.load())
    return {
        "P4": when_bad(
            eight, regime_frame(names, research_clock=ms.END, start="1993-01-01")
        ),
        "P8": saved_gate.overlap(saved_gate.read()["gate"], f),
    }


def read_falls() -> Dict[str, pd.DataFrame]:
    x = pd.read_csv(HERE / "falls.csv", parse_dates=["start", "low"])
    return {name: g.reset_index(drop=True) for name, g in x.groupby("book")}


# ---------------------------------------------------------------- the release
def released(commit: str) -> str:
    """The full id, if the study's files are exactly those of the released commit. Anything else is a refusal."""

    def git(*a):
        return subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True)

    full = git("rev-parse", "--verify", f"{commit}^{{commit}}")
    if len(commit) < 8 or full.returncode:
        raise SystemExit(f"no such commit: {commit}")
    moved = git(
        "diff",
        "--name-only",
        commit,
        "--",
        "*.py",
        "eda_plan.md",
        "look_rules.md",
        "falls.csv",
    ).stdout.split()
    new = git("ls-files", "--others", "--exclude-standard", "--", "*.py").stdout.split()
    if moved or new:
        raise SystemExit(f"not the released files: {', '.join(moved + new)}")
    return full.stdout.strip()


def main(argv: Sequence[str] = ()) -> None:
    import saved_gate

    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["run", "record"])
    ap.add_argument("--released", required=True, metavar="COMMIT")
    ap.add_argument("--out")
    ap.add_argument("--first")
    ap.add_argument("--second")
    a = ap.parse_args(list(argv) or None)
    commit = released(a.released)
    falls = read_falls()
    if a.what == "run":
        data = ms.load()
        out = evaluate(data, falls["60/40"], falls["IEF"])
        out["IDEA-086"] = saved_gate.evaluate(saved_gate.read(), falls["60/40"])
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
        print("written; no number is shown before both programs agree")
        return
    from compare import disagreements

    one, two = (json.loads(Path(p).read_text()) for p in (a.first, a.second))
    bad = disagreements(one, two)
    if bad:
        raise SystemExit(
            "the two programs differ, nothing is recorded:\n" + "\n".join(bad[:40])
        )
    write_ledger(one["ledger"], commit)
    (HERE / "looks.json").write_text(
        json.dumps({"released": commit, **one, **panels()}, indent=1) + "\n"
    )
    print(
        json.dumps(
            {k: one[k] for k in ("lines", "step 3 for step 2", "checks", "ledger")},
            indent=1,
        )
    )


def write_ledger(told: Mapping[str, dict], commit: str, **kw) -> None:
    """Two rows through the repo's own look tool, with the statistic the plan names."""
    from knowledge.shared.eda import predictive as pr

    data = ms.load()
    _, f = ms.books(data)
    plan = HERE / "eda_plan.md"
    mixed = (data["ret"][["SPY", "IEF"]] @ ms.MIX).to_frame("60/40")
    keep, ms_inside = pr.statistic, ms.period(data["close"].index)
    for look_id, step in (("P7-1", "step 2"), ("P7-2", "step 3")):
        x = told[look_id]
        look = pr.Look(
            card="IDEA-120",
            look_id=look_id,
            family="macro_regime",
            evidence_tier="novel",
            horizon=1,
            question=pr.declared_looks(plan)[look_id],
            scope="time_series",
        )
        score = (f[step] @ ms.MIX).to_frame("60/40")[ms_inside]
        pr.statistic = lambda *_: {
            "ic_mean": x["mean gap a day"],
            "t": x["t"],
            "n": x["n"],
            "released": commit,
        }
        try:
            pr.run_look(
                look, score, mixed[ms_inside], plan_path=plan, clock=ms.END, **kw
            )
        finally:
            pr.statistic = keep


if __name__ == "__main__":
    main()
