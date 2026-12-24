"""IDEA-098: the one released look (eda_plan.md section 4a): carry rank against the next month's duration-neutral return, seven countries.

2026-12-24, goal G288. Written and committed with section 4a before the run.

    python knowledge/studies/2026-12-24_eda_country-bond-carry/run_looks.py            # refuses: says what is missing
    python knowledge/studies/2026-12-24_eda_country-bond-carry/run_looks.py --check    # made-up numbers only: tests timing and arithmetic
    python knowledge/studies/2026-12-24_eda_country-bond-carry/run_looks.py --record   # the one run; needs plan and code committed

Row t is a month. The score on row t is the slope of month t-1; the return paired with it is row t+1 (run_look's one-row horizon), that is the
change from the average of t to the average of t+1 plus one month of the slope of t. Nothing is printed but the lines section 4a declares.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import predictive
from knowledge.shared.eda.predictive import Look, LookRefused, declared_looks, run_look
from knowledge.shared.eda.stats import mean_nw, row_spearman

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
DETAIL = HERE / "p7_detail.json"
FROZEN = ("eda_plan.md", "checks.py", "run_looks.py", "eda_results.json")
SEVEN = ["AU", "CA", "DE", "FR", "GB", "SE", "US"]
FIRST = pd.Period("1986-12", "M")  # carry; the first month with six of the seven
LAST = pd.Period("2021-12", "M")  # return
DECADES = {"1987-1989": (1987, 1989), "1990-1999": (1990, 1999), "2000-2009": (2000, 2009), "2010-2019": (2010, 2019), "2020-2021": (2020, 2021)}  # fmt: skip
_s = importlib.util.spec_from_file_location("idea098_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(C)


def derive(y10: pd.DataFrame, s3: pd.DataFrame) -> dict:
    """Slope, carry of one month and yield change, points of yield, for the seven; nothing after 2021-12."""
    y = y10[SEVEN].loc[:LAST]
    slope = y - s3[SEVEN].reindex(y.index)
    carry = slope.shift(1) / (12.0 * C.par_duration(y).shift(1))
    ychg = -y.diff()
    keep = carry.notna() & ychg.notna()
    return {
        "score": slope.shift(1).loc[FIRST + 1 :],
        "carry": carry.where(keep).loc[FIRST + 1 :],
        "yield": ychg.where(keep).loc[FIRST + 1 :],
    }


def paired(d: dict, cols: list, least: int) -> dict:
    """Score of row t beside the parts of row t+1; the row is named by the month of the RETURN."""
    s = d["score"][cols].shift(1)
    c, y = d["carry"][cols], d["yield"][cols]
    ok = s.notna() & c.notna() & y.notna()
    full = ok.sum(axis=1) >= least
    return {k: v.where(ok)[full] for k, v in {"score": s, "carry": c, "yield": y}.items()}  # fmt: skip


def money(p: dict) -> pd.DataFrame:
    """Steepest two minus flattest two by the score, half each, equal duration: points of yield a month, and who lost most."""
    s = p["score"]
    hi = s.rank(axis=1, ascending=False, method="first").le(2)
    lo = s.rank(axis=1, ascending=True, method="first").le(2)
    w = hi * 0.5 - lo * 0.5
    q = p["carry"] + p["yield"]
    part = w * q.sub(q.mean(axis=1), axis=0)
    out = pd.DataFrame(
        {
            "total": (w * q).sum(axis=1),
            "carry": (w * p["carry"]).sum(axis=1),
            "yield": (w * p["yield"]).sum(axis=1),
            "loser": part.where(w != 0).idxmin(axis=1),
        }
    )
    out["loser_part"] = part.where(w != 0).min(axis=1)
    out["loser_side"] = [
        "long" if w.at[m, c] > 0 else "short" for m, c in out["loser"].items()
    ]
    return out


def line(d: dict, cols: list, least: int, keep=None) -> dict:
    """One line of section 4a: the statistic, its t, the months, and the money line a year."""
    p = paired(d, cols, least)
    ic = row_spearman(p["score"], p["carry"] + p["yield"])
    m = money(p)["total"]
    if keep is not None:
        sel = keep(p)
        ic, m = ic[sel], m[sel]
    r = mean_nw(ic, lags=1)
    return {
        "ic": r["mean"],
        "t": r["t"],
        "n": int(r["n"]),
        "money_year": float(12 * m.mean()),
    }


def book(m: pd.DataFrame) -> dict:
    x = m["total"]
    run = x.cumsum()
    vol = float(x.std() * 12**0.5)
    return {
        "mean_year": float(12 * x.mean()),
        "vol_year": vol,
        "sharpe": float(12 * x.mean() / vol),
        "largest_fall": float((run - run.cummax().clip(lower=0)).min()),
        "carry_year": float(12 * m["carry"].mean()),
        "yield_year": float(12 * m["yield"].mean()),
        "n": len(x),
    }


def summary(d: dict, stock: pd.Series) -> tuple:
    """Every line section 4a declares, and the monthly series behind the chart."""
    p = paired(d, SEVEN, 6)
    ic = row_spearman(p["score"], p["carry"] + p["yield"])
    m = money(p)
    us = p["score"]["US"]
    top = p["score"].idxmax(axis=1)
    out = {"all_seven": line(d, SEVEN, 6)}
    drop = {}
    for c in ["US"] + [c for c in SEVEN if c != "US"]:
        drop[c] = line(d, [k for k in SEVEN if k != c], 5)
    out["without"] = drop

    def years(a, b):
        return lambda q: (q["score"].index.year >= a) & (q["score"].index.year <= b)

    out["without_2011_12"] = line(d, SEVEN, 6, lambda q: ~years(2011, 2012)(q))
    out["by_decade"] = {k: line(d, SEVEN, 6, years(*v)) for k, v in DECADES.items()}
    out["by_us_place"] = {
        "us_present_not_steepest": line(d, SEVEN, 6, lambda q: us.notna() & (top != "US")),
        "us_steepest": line(d, SEVEN, 6, lambda q: top == "US"),
        "before_the_us": line(d, SEVEN, 6, lambda q: us.isna()),
    }  # fmt: skip
    ry = mean_nw(row_spearman(p["score"], p["yield"]), lags=1)
    out["score_on_yield_change_alone"] = {"ic": ry["mean"], "t": ry["t"], "n": int(ry["n"])}  # fmt: skip
    b = book(m)
    st = stock.reindex(m.index)
    worst = st <= st.quantile(0.1)
    b["mean_month_in_worst_tenth_of_stocks"] = float(m["total"][worst].mean())
    b["months_in_worst_tenth_of_stocks"] = int(worst.sum())
    b["five_worst"] = [
        {"month": str(i), "total": float(r["total"]), "country": r["loser"], "side": r["loser_side"], "its_part": float(r["loser_part"])}
        for i, r in m.nsmallest(5, "total").iterrows()
    ]  # fmt: skip
    out["money"] = b
    six = book(money(paired(d, [c for c in SEVEN if c != "US"], 5)))
    out["money_without_us"] = {k: six[k] for k in ("mean_year", "vol_year", "sharpe", "carry_year", "yield_year", "n")}  # fmt: skip
    a = out["all_seven"]
    others = [v["ic"] for k, v in drop.items() if k != "US"] + [out["without_2011_12"]["ic"]]  # fmt: skip
    out["refutation"] = {
        "R1_statistic_zero_or_negative": bool(a["ic"] <= 0),
        "R2_zero_or_negative_without_us": bool(drop["US"]["ic"] <= 0),
        "R3_one_other_country_or_2011_12_takes_it_to_zero": bool(min(others) <= 0),
        "R4_yield_change_gives_back_all_carry": bool(b["mean_year"] <= 0),
        "t_below_1_65": bool(a["t"] < 1.65),
    }
    out["first_return"], out["last_return"] = str(m.index[0]), str(m.index[-1])
    series = {
        str(i): [round(float(ic[i]), 4), *(round(float(m.at[i, k]), 5) for k in ("total", "carry", "yield")), top[i]]
        for i in m.index
    }  # fmt: skip
    return out, series


# --------------------------------------------------------------------------------------------------- made-up numbers
def made_up(sign: float, gap: int = 2, seed: int = 0) -> tuple:
    """Seven invented countries. The yield change of month m+gap is minus ``sign`` times the slope of month m, plus a common shock."""
    rng = np.random.default_rng(seed)
    idx = pd.period_range("1986-01", "2022-06", freq="M")
    slope = pd.DataFrame(rng.normal(1.0, 1.0, (len(idx), 7)), idx, SEVEN)
    dy = (
        -sign * 0.2 * slope.shift(gap).fillna(0).sub(slope.shift(gap).mean(axis=1).fillna(0), axis=0)
    ).add(rng.normal(0, 0.1, len(idx)), axis=0)  # fmt: skip
    y = dy.cumsum()
    y = y - y.min().min() + 1.0  # above zero, every change as planted
    slope.loc[:"1992-12", "US"] = np.nan
    return y, y - slope, slope


def check() -> int:
    ok = {}
    stock = pd.Series(np.random.default_rng(1).normal(0, 4, 438), pd.period_range("1986-01", "2022-06", freq="M"))  # fmt: skip
    for sign in (1.0, -1.0):
        y, s, _ = made_up(sign)
        out, _ = summary(derive(y, s), stock)
        ok[f"planted at two months, sign {sign:+.0f}: statistic"] = sign * out["all_seven"]["ic"] > 0.95  # fmt: skip
        r = out["refutation"]
        ok[f"planted at two months, sign {sign:+.0f}: rules"] = (not any(r.values())) if sign > 0 else all(r.values())  # fmt: skip
        ok[f"sign {sign:+.0f}: 419 months 1987-02 to 2021-12"] = (
            out["all_seven"]["n"], out["first_return"], out["last_return"]) == (419, "1987-02", "2021-12")  # fmt: skip
        three = out["by_us_place"]
        ok[f"sign {sign:+.0f}: the three US groups add up"] = sum(v["n"] for v in three.values()) == 419 and three["before_the_us"]["n"] == 73  # fmt: skip
        ok[f"sign {sign:+.0f}: decades add up"] = sum(v["n"] for v in out["by_decade"].values()) == 419  # fmt: skip
        b = out["money"]
        ok[f"sign {sign:+.0f}: carry plus yield change is the total"] = abs(b["carry_year"] + b["yield_year"] - b["mean_year"]) < 1e-9  # fmt: skip
    for gap in (0, 1, 3):  # an effect at another gap must not be seen
        y, s, _ = made_up(1.0, gap)
        ic = line(derive(y, s), SEVEN, 6)["ic"]
        ok[f"planted at {gap} months: not seen"] = abs(ic) < 0.12
    # one month by hand, in plain loops
    y, s, slope = made_up(1.0, 2, seed=5)
    m = pd.Period("2003-04", "M")
    rank = slope.loc[m].sort_values()
    legs = {rank.index[-1]: 0.5, rank.index[-2]: 0.5, rank.index[0]: -0.5, rank.index[1]: -0.5}  # fmt: skip
    hand = 0.0
    for c, w in legs.items():
        v = y.at[m + 1, c] / 100
        dur = (1 - (1 + v / 2) ** -20) / v
        hand += w * (slope.at[m + 1, c] / (12 * dur) - (y.at[m + 2, c] - y.at[m + 1, c]))  # fmt: skip
    got = money(paired(derive(y, s), SEVEN, 6)).at[m + 2, "total"]
    ok["one month by hand"] = abs(hand - got) < 1e-9
    # the path run_look takes gives the same statistic
    sc, rt = frames(derive(y, s))
    look = Look("IDEA-098", "P7-1", "carry", "novel", 1, "made-up")
    a, b = predictive.statistic(look, sc, rt), line(derive(y, s), SEVEN, 6)
    ok["ledger statistic is the plan's"] = abs(a["ic_mean"] - b["ic"]) < 1e-12 and abs(a["t"] - b["t"]) < 1e-9 and a["n"] == b["n"] and a["nw_lag"] == 1  # fmt: skip
    for k, v in ok.items():
        print("ok  " if v else "FAIL", k)
    return 0 if all(ok.values()) else 1


# ------------------------------------------------------------------------------------------------------- the one run
def frames(d: dict) -> tuple:
    """Score and return as run_look wants them: month-end dates, returns as fractions at eight years of duration."""
    s, q = d["score"], (d["carry"] + d["yield"]) * C.BOOK_D / 100
    # a country without a score is not ranked by its return either (the US return of 1993-02)
    q = q.where(s.shift(1).notna())
    q = q.sub(q.mean(axis=1), axis=0)
    both = s.notna() & q.shift(-1).notna()
    s = s.where(both)[both.sum(axis=1) >= 6]
    s.index, q.index = (f.index.to_timestamp(how="end").normalize() for f in (s, q))
    return s, q


@contextmanager
def with_commit(commit: str):
    """The look's record (p7_looks.json) carries the commit of plan and code."""
    orig = predictive.statistic
    predictive.statistic = lambda look, s, r: {**orig(look, s, r), "plan_and_code_commit": commit}  # fmt: skip
    try:
        yield
    finally:
        predictive.statistic = orig


def frozen_commit() -> str:
    """The commit that holds plan, code and descriptive results. Refuses when one is not committed or has edits."""

    def git(*args: str) -> str:
        r = subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True)
        if r.returncode:
            raise LookRefused(f"git {args[0]} failed: {r.stderr.strip()}")
        return r.stdout.strip()

    for name in FROZEN:
        if not git("ls-files", "--", name) or git("status", "--porcelain", "--", name):
            raise LookRefused(f"{name} must be committed and unmodified before a look")
    return git("rev-parse", "HEAD")


def main() -> int:
    if "--check" in sys.argv:
        return check()
    if "--record" not in sys.argv:
        print("not run: --check tests the code on made-up numbers, --record is the one run")  # fmt: skip
        return 2
    commit = frozen_commit()
    if DETAIL.exists():
        raise LookRefused(f"{DETAIL.name} exists: the look was run")
    ctx = C.build_context()
    d = derive(ctx.y10, ctx.s3)
    same = (d["carry"] + d["yield"]) - ctx.q[SEVEN].loc[FIRST + 1 : LAST]
    if same.abs().max().max() > 1e-12:
        raise RuntimeError("the return differs from checks.py")
    if paired(d, SEVEN, 6)["score"].shape[0] != 419:
        raise RuntimeError("not the 419 months the plan states")
    out, series = summary(d, ctx.stock)
    look = Look(
        card="IDEA-098",
        look_id="P7-1",
        family="carry",
        evidence_tier="novel",
        horizon=1,
        question=declared_looks(PLAN)["P7-1"],
        scope="cross_sectional",
    )
    score, ret = frames(d)
    with with_commit(commit):
        rec = run_look(look, score, ret, plan_path=PLAN, record=True)
    DETAIL.write_text(
        json.dumps(
            {"commit": commit, "ledger_id": rec["ledger_id"], "p_value": rec["p_value"], **out,
             "series_columns": ["rank_correlation", "total", "carry", "yield_change", "steepest"], "series": series},
            indent=1,
        )
        + "\n"
    )  # fmt: skip
    if abs(rec["ic_mean"] - out["all_seven"]["ic"]) > 1e-9 or rec["n"] != out["all_seven"]["n"]:  # fmt: skip
        print("WARNING: ledger statistic and breakdown differ")
    keys = ("ledger_id", "ic_mean", "t", "p_value", "n", "nw_lag", "n_family_specs", "bh_adjusted_p", "research_clock")  # fmt: skip
    print(json.dumps({k: rec[k] for k in keys}, indent=1, default=str))
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
