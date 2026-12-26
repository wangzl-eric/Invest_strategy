"""IDEA-115: the one declared look (eda_plan.md section 4): QUAL against a SPY position of the same beta. NOT RUN when written (2026-12-24).

    python knowledge/studies/2026-12-24_eda_profitable-companies/run_looks.py            # refuses: says what is missing
    python knowledge/studies/2026-12-24_eda_profitable-companies/run_looks.py --check    # SPY in QUAL's place: must give zero
    python knowledge/studies/2026-12-24_eda_profitable-companies/run_looks.py --record   # only on the lead's release

``--check`` puts SPY in QUAL's place, so the beta must be 1 and every monthly difference 0: it tests the arithmetic and reads
nothing of QUAL but its trading days. Plan, code and descriptive results must be committed and unmodified before ``--record``.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from knowledge.shared.eda import predictive
from knowledge.shared.eda.data import load_cash, load_etf_panel
from knowledge.shared.eda.predictive import Look, LookRefused, declared_looks, run_look

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
DETAIL = HERE / "p7_detail.json"
FROZEN = ("eda_plan.md", "checks.py", "run_looks.py", "eda_results.json")
CLOCK = "2021-12-31"
WINDOW = 252
_s = importlib.util.spec_from_file_location("idea115_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(C)


def load() -> tuple:
    """Daily total returns of QUAL and SPY and the bill rate, to 2021-12-31."""
    ret = load_etf_panel(["QUAL", "SPY"], start="2013-01-01", clock=CLOCK)["ret"]
    ret = ret.dropna()
    return ret, load_cash(ret.index, clock=CLOCK).reindex(ret.index)


def difference(ret: pd.DataFrame, cash: pd.Series, fund: str = "QUAL") -> pd.DataFrame:
    """One row a month: the beta known the session before the month's eve, and the fund minus SPY at that beta."""
    ex = ret.sub(cash, axis=0)
    beta = ex[fund].rolling(WINDOW).cov(ex["SPY"]) / ex["SPY"].rolling(WINDOW).var()
    month = ret.index.to_period("M")
    # shift(1): at the last session of month m-1 only the sessions up to the one before it are used
    known = beta.shift(1).groupby(month).last().shift(1)
    mon = C.to_months(ret).sub(C.to_months(cash.to_frame("c"))["c"], axis=0)
    d = pd.DataFrame({"beta": known, "fund": mon[fund], "spy": mon["SPY"]}).dropna()
    d["d"] = d["fund"] - d["beta"] * d["spy"]
    return d


def summary(d: pd.DataFrame) -> dict:
    x = d["d"]
    n = len(x)
    year = x.groupby(x.index.year).sum()
    path = (1 + x).cumprod()
    worst = C.worst_tenth(d["spy"])
    return dict(
        n=n,
        first=str(d.index[0]),
        last=str(d.index[-1]),
        mean_month=float(x.mean()),
        mean_year=float(12 * x.mean()),
        t=float(x.mean() / x.std() * n**0.5),
        t_nw3=float(predictive.mean_nw(x, lags=3)["t"]),
        vol_year=float(12**0.5 * x.std()),
        beta_low=float(d["beta"].min()),
        beta_high=float(d["beta"].max()),
        by_year={str(k): float(v) for k, v in year.items()},
        mean_year_without_best_year=float(12 * x[x.index.year != year.idxmax()].mean()),
        largest_fall=float((path / path.cummax().clip(lower=1) - 1).min()),
        mean_in_spy_worst_tenth=float(x[worst].mean()),
        months_in_spy_worst_tenth=int(worst.sum()),
    )


@contextmanager
def swapped(stat_fn):
    orig = predictive.statistic
    predictive.statistic = stat_fn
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


def check() -> int:
    ret, cash = load()
    d = difference(ret, cash, fund="SPY")
    print(len(d), "months", d.index[0], "to", d.index[-1])
    print("beta", d["beta"].min(), d["beta"].max(), "largest difference", d["d"].abs().max())  # fmt: skip
    ok = bool((d["beta"] - 1).abs().max() < 1e-9 and d["d"].abs().max() < 1e-9)
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


def main() -> int:
    if "--check" in sys.argv:
        return check()
    if "--record" not in sys.argv:
        print("not run: the lead releases the look; then --record")
        return 2
    commit = frozen_commit()
    ret, cash = load()
    detail: dict = {}

    def stat(look, s, r):
        out = detail["P7-1"] = summary(difference(ret, cash))
        # no rank version was declared: the ledger's ic column takes the monthly mean difference
        return {"ic_mean": out["mean_month"], "difference": out["mean_month"], "t": out["t"], "n": out["n"]}  # fmt: skip

    look = Look(
        card="IDEA-115",
        look_id="P7-1",
        family="defensive_vol",
        evidence_tier="novel",
        horizon=21,
        question=declared_looks(PLAN)["P7-1"],
        scope="time_series",
    )
    with swapped(stat):
        run_look(look, ret[["SPY"]], ret[["QUAL"]], plan_path=PLAN, clock=CLOCK, record=True)  # fmt: skip
    DETAIL.write_text(json.dumps(detail | {"commit": commit}, indent=1) + "\n")
    print(json.dumps(detail, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
