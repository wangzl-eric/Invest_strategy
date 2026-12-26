"""IDEA-116: the two counted looks of eda_plan.md section 4. Nothing runs without the lead's release line in the plan (G297).

    python knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/run_looks.py                  # says what is missing
    python knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/run_looks.py --record P7-1    # look 1, once
    python knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/run_looks.py --record P7-2    # look 2, only after look 1

The release line (section 9 of the plan) names the commit it releases. That commit must be on the remote, and nothing but
release lines may have changed since. The rule and the statistics are in ``rule.py``; tests on made-up numbers only:
``tests/unit/test_eda_idea116.py``.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import predictive
from knowledge.shared.eda.predictive import Look, LookRefused, declared_looks, run_look

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD = "IDEA-116"
DETAIL = {"P7-1": HERE / "look_one.json", "P7-2": HERE / "look_two.json"}
CODE = ("rule.py", "run_looks.py", "checks.py")
#: shared code that sets the dates, the errors and the section of the country file: also frozen by a release
SHARED = (
    ":/alpha_research/quant_data/pit.py",
    ":/alpha_research/quant_data/connectors/ken_french_countries.py",
    ":/knowledge/shared/eda/stats.py",
)
RELEASE = re.compile(r"^RELEASE (P7-[12]): lead, (\d{4}-\d{2}-\d{2}), plan commit ([0-9a-f]{8,40})$", re.M)  # fmt: skip
END = {"P7-1": "2021-12-31", "P7-2": "1996-03-31"}
#: return months, equation (1); a different count stops the look before it is recorded
MONTHS = {"P7-1": ("2006-05", "2021-12", 188), "P7-2": ("1979-01", "1996-03", 207)}
MONTHS_EQ2 = 195  # 1980-01 on: the twelve-month control needs D of 1979
FUNDS = ["EWA", "EWC", "EWG", "EWQ", "EWU"]
COUNTRIES = ["AUS", "CAN", "DEU", "FRA", "GBR"]
FUND_OF = dict(zip(COUNTRIES, FUNDS))
RATES = [
    "IR3TIB01AUM156N",
    "IR3TIB01CAM156N",
    "IR3TIB01DEM156N",
    "IR3TIB01FRM156N",
    "IR3TIB01GBM156N",
]
RESERVED_FROM, STOCKS_FROM = "1978-09-01", "1979-01-01"  # EXC-001 and EXC-002
COUNTRY_SLUG = "ken_french/factors/countries/native"
FREE_CHECKS = ("history_complete", "index_matches_monthly")  # must hold before look 2

_s = importlib.util.spec_from_file_location("idea116_rule", HERE / "rule.py")
R = importlib.util.module_from_spec(_s)
_s.loader.exec_module(R)


# --------------------------------------------------------------------------------------------------------- the release
def git(*args: str, folder: Path = HERE) -> str:
    r = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True)
    if r.returncode:
        raise LookRefused(f"git {args[0]} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def released_commit(look_id: str, plan: Path = PLAN) -> str:
    """The commit the lead released for this look. Refuses in every other case."""
    folder, text = plan.parent, plan.read_text()
    lines = [m for m in RELEASE.finditer(text) if m.group(1) == look_id]
    if len(lines) != 1:
        raise LookRefused(f"{look_id}: {len(lines)} release lines of the lead in {plan.name}, need exactly one")  # fmt: skip
    commit = lines[0].group(3)
    files = [plan.name, *CODE]
    for name in files:
        if not git("ls-files", "--", name, folder=folder) or git("status", "--porcelain", "--", name, folder=folder):  # fmt: skip
            raise LookRefused(f"{name} must be committed and unmodified before a look")
    if not git("branch", "-r", "--contains", commit, folder=folder):
        raise LookRefused(f"the released commit {commit[:8]} is on no remote branch: push the plan first")  # fmt: skip
    if git("status", "--porcelain", "--", *SHARED, folder=folder):
        raise LookRefused("shared code of the look is modified and not committed")
    if git("diff", "--name-only", commit, "HEAD", "--", *CODE, *SHARED, folder=folder):
        raise LookRefused(f"the code changed after the released commit {commit[:8]}")
    then = git("show", f"{commit}:./{plan.name}", folder=folder)
    if RELEASE.sub("", then).split() != RELEASE.sub("", text).split():
        raise LookRefused(f"the plan changed after the released commit {commit[:8]}")
    return commit


def order_kept(look_id: str) -> None:
    """Look 2 opens only after look 1 said go on, the checks without returns held, and the owner signed off the file."""
    if DETAIL[look_id].exists():
        raise LookRefused(f"{DETAIL[look_id].name} exists: the look was run")
    if look_id != "P7-2":
        return
    first = DETAIL["P7-1"]
    if not first.exists() or json.loads(first.read_text()).get("go_on") is not True:
        raise LookRefused("look 1 was not run or did not say go on: look 2 stays shut")
    res = HERE / "eda_results.json"
    held = {r["check"]: r["status"] for r in json.loads(res.read_text())} if res.exists() else {}  # fmt: skip
    short = [c for c in FREE_CHECKS if held.get(c) != "holds"]
    if short:
        raise LookRefused(f"these checks without returns do not hold yet: {short}")
    for p in (first, res):
        if git("status", "--porcelain", "--", p.name):
            raise LookRefused(f"{p.name} must be committed first")
    from alpha_research.quant_data.research import check_verified

    check_verified([COUNTRY_SLUG])


# --------------------------------------------------------------------------------------------------------------- data
def sessions(first: str, last: str) -> pd.DatetimeIndex:
    """New York trading days (the shared helper starts twenty years back, too late for 1978)."""
    import exchange_calendars as xcals

    return xcals.get_calendar("XNYS", start=first, end=last).sessions


def month_ends(days: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The last trading day of each month."""
    return pd.DatetimeIndex(pd.Series(days, index=days.to_period("M")).groupby(level=0).max())  # fmt: skip


def fred(series: list, first: str, last: str) -> pd.DataFrame:
    """FRED values by the date they belong to, nothing outside ``first`` to ``last``."""
    from alpha_research.quant_data import research

    d = research.load("fred", series, first, last, pd.Timestamp(last) + pd.Timedelta(days=90))  # fmt: skip
    if d.attrs["missing"]:
        raise LookRefused(f"not in the lake: {d.attrs['missing']}")
    return d.pivot(index="reference_date", columns="id", values="value").sort_index()


def dollar_switch(series: str, first: str, last: str, days: pd.DatetimeIndex) -> pd.DataFrame:  # fmt: skip
    from alpha_research.quant_data import pit

    index = fred([series], first, last)[series]
    if series == "TWEX":
        R.on_wednesdays(index.dropna())
    return R.switch(index, days, lambda d: pit.available_dates(series, d))


def compound(daily: pd.DataFrame) -> pd.DataFrame:
    m = daily.index.to_period("M")
    return (1 + daily).groupby(m).prod(min_count=1) - 1


def inputs_one() -> dict:
    """Five funds against SPY in dollars, 2006-01 to 2021-12. The first switch is the one of 2006-04."""
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    ret = load_etf_panel([*FUNDS, "SPY"], start="2005-12-01", clock=END["P7-1"])["ret"]
    totals = compound(ret.loc["2006-01-01":]).rename(columns={"SPY": R.US})
    cash = compound(load_cash(ret.index, clock=END["P7-1"]).to_frame("cash"))["cash"]
    days = month_ends(ret.loc["2006-01-01":].index)
    return {
        "d": totals[FUNDS].mean(axis=1) - totals[R.US],
        "u": totals[R.US] - cash.reindex(totals.index),
        "s": dollar_switch("DTWEXBGS", "2006-01-01", END["P7-1"], days)["S"],
        "totals": totals,
    }


def inputs_two() -> dict:
    """Five countries in local money above their own short rates against US stocks above bills, 1979-01 to 1996-03."""
    from alpha_research.quant_data import research
    from alpha_research.quant_data.pipelines.ingest_ken_french_countries import (
        load_countries,
    )

    last = END["P7-2"]
    local = load_countries().loc[STOCKS_FROM:last, COUNTRIES]
    local.index = local.index.to_period("M")
    fr = research.load("french_monthly", ["Mkt-RF", "RF"], STOCKS_FROM, last, "1996-12-31")  # fmt: skip
    fr = fr.pivot(index="reference_date", columns="id", values="value")
    fr.index = fr.index.to_period("M")
    rate = fred(RATES, "1978-12-01", last)
    rate.index = rate.index.to_period("M")
    own = rate.set_axis(COUNTRIES, axis=1) / 1200
    days = month_ends(sessions("1978-12-01", last))
    totals = local.rename(columns=FUND_OF)
    totals[R.US] = fr["Mkt-RF"] + fr["RF"]
    return {
        "d": (local - own.shift(1)).mean(axis=1, skipna=False) - fr["Mkt-RF"],
        "u": fr["Mkt-RF"],
        "s": dollar_switch("TWEX", RESERVED_FROM, last, days)["S"],
        "c": 12 * (own.mean(axis=1, skipna=False) - fr["RF"]),
        "totals": totals,
    }


def costs() -> dict:
    """Today's measured one-way cost of the six funds (screen rule set 3: 2 bp floor, design capital)."""
    from alpha_research.backtests.costs.screen_costs import etf_costs

    c, _ = etf_costs([*FUNDS, "SPY"], capital=100_000, floor_bps=2.0, missing_bps=5.0)
    return {R.US if k == "SPY" else k: v for k, v in c.items()}


# ----------------------------------------------------------------------------------------------------------- the looks
def frames(x: dict) -> tuple:
    """What ``run_look`` cuts at the clock: known values and returns, one row a month, dated by the month's last day."""
    score = pd.DataFrame({k: x[k] for k in ("s", "c") if k in x})
    back = pd.concat([x["d"].rename("d"), x["u"].rename("u"), x["totals"]], axis=1)
    for f in (score, back):
        f.index = f.index.to_timestamp(how="end").normalize()
    return score, back


def evaluate(look_id: str, score: pd.DataFrame, back: pd.DataFrame, bp: dict) -> dict:
    """The look's numbers from the cut tables only."""
    score, back = (f.set_axis(f.index.to_period("M")) for f in (score, back))
    a = (back["d"], back["u"], score["s"])
    totals = back[[*FUNDS, R.US]]
    if look_id == "P7-1":
        return R.look_one(*a, totals, bp)
    return R.look_two(*a, score["c"], totals, bp)


def right_months(look_id: str, out: dict) -> None:
    f = out["dollar_rule"] if look_id == "P7-1" else out["equation_1"]
    got = (out["first_return"], out["last_return"], f["n"])
    if got != MONTHS[look_id]:
        raise LookRefused(f"{look_id}: months {got}, the plan says {MONTHS[look_id]}")
    if look_id == "P7-2" and out["equation_2"]["n"] != MONTHS_EQ2:
        raise LookRefused(f"equation (2) has {out['equation_2']['n']} months, the plan says {MONTHS_EQ2}")  # fmt: skip


@contextmanager
def own_statistic(fn):
    orig = predictive.statistic
    predictive.statistic = fn
    try:
        yield
    finally:
        predictive.statistic = orig


def run(look_id: str, x: dict, bp: dict, commit: str, *, plan: Path = PLAN, record: bool = True, ledger=None, committed: bool = True) -> dict:  # fmt: skip
    """One look through ``run_look``: ledger row, p7_looks.json, and the numbers the plan allows."""
    kept: dict = {}

    def stat(look, score, back):
        out = evaluate(look_id, score, back, bp)
        right_months(look_id, out)
        kept.update(out)
        f = out["dollar_rule"] if look_id == "P7-1" else out["equation_1"]
        # the ledger's ic column takes the slope b: no rank correlation was declared
        return {"ic_mean": f["b"], "t": f["t"], "n": f["n"], "plan_commit": commit}

    look = Look(
        card=CARD,
        look_id=look_id,
        family="macro_regime",
        evidence_tier="novel",
        horizon=21,
        question=declared_looks(plan)[look_id],
        scope="time_series",
    )
    score, back = frames(x)
    with own_statistic(stat):
        rec = run_look(look, score, back, plan_path=plan, clock=END[look_id], record=record, ledger=ledger, require_committed=committed)  # fmt: skip
    return {
        "look": look_id,
        "plan_commit": commit,
        "ledger_id": rec.get("ledger_id"),
        "p_value": rec["p_value"],
        **kept,
    }


def main(argv: list) -> int:
    look_id = argv[1] if len(argv) == 2 and argv[0] == "--record" else None
    if look_id not in DETAIL:
        text = PLAN.read_text()
        said = {m.group(1) for m in RELEASE.finditer(text)}
        for k in DETAIL:
            print(k, "released" if k in said else "not released", "| run" if DETAIL[k].exists() else "| not run")  # fmt: skip
        print("nothing was run; --record P7-1 or --record P7-2 is the one run of a look")  # fmt: skip
        return 2
    commit = released_commit(look_id)
    order_kept(look_id)
    x = inputs_one() if look_id == "P7-1" else inputs_two()
    out = run(look_id, x, costs(), commit)
    text = json.dumps(out, indent=1, default=lambda v: v.item() if isinstance(v, np.generic) else str(v))  # fmt: skip
    DETAIL[look_id].write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
