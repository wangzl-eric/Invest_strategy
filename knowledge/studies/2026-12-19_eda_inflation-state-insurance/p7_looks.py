"""IDEA-104's two counted P7 looks (eda_plan.md §4). Written in G168, NOT RUN: they wait for the owner's data sign-off.

The looks read only markets not seen before (look markets from results/data_quality.json: Canada, Australia, France,
Sweden; the Netherlands and Switzerland dropped out under the plan's rule). They are recorded only through
``knowledge.shared.eda.predictive.run_look`` (signal ledger + p7_looks.json), once each, on train data to 2021-12-31.

    # the real run, once, after the owner's sign-off (the words and the decision id are logged):
    PYTHONPATH=. python knowledge/studies/2026-12-19_eda_inflation-state-insurance/p7_looks.py --signoff "<owner words, DXnnn>"
    # code test on made-up panels with a planted effect: reads no market data, records nothing
    PYTHONPATH=. python knowledge/studies/2026-12-19_eda_inflation-state-insurance/p7_looks.py --selftest

Construction (plan §4), reference month m:
- sleeve r_bd(m) = (y(m-1) - s(m-1))/12 - D(y(m-1)) (y(m) - y(m-1)); equity r_eq(m) = P(m)/P(m-1) - 1 - s(m-1)/12
- rho(m) = corr(r_eq, r_bd) over months m-35..m; I(m) = 1[rho(m) > 0]
- L(m) = sign(sum_{k=0..11} log(1 + r_bd(m-k)))
- score panel: the row for month m+1 carries L(m); P7-1 keeps it where I(m) = 1, P7-2 where I(m) = 0
- returns panel: r_bd by reference month; horizon 3 rows, so the forward return is months m+2..m+4
- a month with a bad print (owner's decision pending; plan: treated as missing) blanks every value that uses it
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
G160 = HERE.parent / "2026-12-19_sandbox_bond-state"
LOG = HERE / "sandbox_log.jsonl"
CARD, FAMILY, TIER, HORIZON = "IDEA-104", "ts_momentum", "novel", 3
CORR_MONTHS, TREND_MONTHS = 36, 12
MARKETS = {
    "CA": ("IRLTLT01CAM156N", "IR3TIB01CAM156N", "SPASTT01CAM661N"),
    "AU": ("IRLTLT01AUM156N", "IR3TIB01AUM156N", "SPASTT01AUM661N"),
    "FR": ("IRLTLT01FRM156N", "IR3TIB01FRM156N", "SPASTT01FRM661N"),
    "SE": ("IRLTLT01SEM156N", "IR3TIB01SEM156N", "SPASTT01SEM661N"),
}
# treated as missing, as proposed to the owner; set to what the owner decides at the sign-off, before the looks run
BAD_PRINTS = {
    "IR3TIB01AUM156N": [
        "1969-11"
    ],  # 0.00 between 5.60 and 5.65, tracker FRED-KI-OECD-1
    "SPASTT01FRM661N": [
        "1982-03"
    ],  # -24.5% then +27.7%, suspected, tracker FRED-KI-OECD-2
}


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def par_duration(n, y):
    return (1.0 / y) * (1.0 - (1.0 + y / 2.0) ** (-2 * n))


def market_returns(f: pd.DataFrame, ids) -> pd.DataFrame:
    """Monthly sleeve and equity excess returns on a full month range: a missing month stays a blank row."""
    full = pd.date_range(f.index.min(), f.index.max(), freq="MS")
    f = f.reindex(full)
    y, s3, p = f[ids[0]] / 100, f[ids[1]] / 100, f[ids[2]]
    lag_y = y.shift(1)
    bd = (lag_y - s3.shift(1)) / 12 - par_duration(10, lag_y) * (y - lag_y)
    eq = p / p.shift(1) - 1 - s3.shift(1) / 12
    return pd.DataFrame({"eq": eq, "bd": bd})


def state_and_vote(r: pd.DataFrame):
    rho = r["eq"].rolling(CORR_MONTHS, min_periods=CORR_MONTHS).corr(r["bd"])
    state = (rho > 0).astype(float).where(rho.notna())
    lv = np.sign(
        np.log1p(r["bd"]).rolling(TREND_MONTHS, min_periods=TREND_MONTHS).sum()
    )
    return state, lv


def _next_row(x: pd.Series) -> pd.Series:
    """The row for month m + 1 carries the value of reference month m."""
    return x.set_axis(x.index + pd.offsets.MonthBegin(1))


def panels(rets: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(P7-1 score, P7-2 score, returns): one column per market, rows = months (month start)."""
    s1, s0, ret = {}, {}, {}
    for c, r in rets.items():
        state, lv = state_and_vote(r)
        ok = lv.notna() & state.notna()
        s1[c] = _next_row(lv.where(ok & (state == 1)))
        s0[c] = _next_row(lv.where(ok & (state == 0)))
        ret[c] = r["bd"]
    return pd.DataFrame(s1), pd.DataFrame(s0), pd.DataFrame(ret)


def load_markets(end: str = "2021-12-31") -> dict:
    A = _load("g160_run_abroad", G160 / "run_abroad.py")
    out = {}
    for c, ids in MARKETS.items():
        f = A.load_country(list(ids)).loc[:end]
        for sid, months in BAD_PRINTS.items():
            if sid in f:
                f.loc[[pd.Period(m).to_timestamp() for m in months], sid] = np.nan
        out[c] = market_returns(f, ids)
    return out


def looks():
    from knowledge.shared.eda.predictive import Look, declared_looks

    q = declared_looks(PLAN)
    return [
        Look(
            CARD,
            k,
            FAMILY,
            TIER,
            HORIZON,
            q[k],
            scope="time_series",
            pooling="pooled_within",
        )
        for k in ("P7-1", "P7-2")
    ]


def log(event: str, **kw):
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G168",
        "event": event,
    }
    rec.update(kw)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def selftest() -> dict:
    """Made-up markets: in state 1 the sleeve trends, in state 0 it does not. Checks the plumbing, not the data."""
    from knowledge.shared.eda.predictive import statistic

    rng = np.random.default_rng(104)
    idx = pd.date_range("1960-01-01", "2021-12-01", freq="MS")
    rets = {}
    for i in range(4):
        n = len(idx)
        regime = (np.arange(n) // 120) % 2  # 10-year blocks
        eq = rng.normal(0.005, 0.045, n)
        bd = np.zeros(n)
        for t in range(1, n):
            if regime[t] == 1:  # trending, and stocks and bonds fall together
                bd[t] = 0.4 * bd[t - 1] + 0.3 * eq[t] * 0.2 + rng.normal(0, 0.015)
            else:  # no trend, bonds hedge
                bd[t] = -0.3 * eq[t] * 0.2 + rng.normal(0.001, 0.015)
        rets[f"X{i}"] = pd.DataFrame({"eq": eq, "bd": bd}, index=idx)
    s1, s0, ret = panels(rets)
    lk = looks()
    a, b = statistic(lk[0], s1, ret), statistic(lk[1], s0, ret)
    ok = a["slope"] > 0 and a["t"] > b["t"] and a["n"] > 0 and b["n"] > 0
    return {
        "P7-1": {k: round(float(v), 4) for k, v in a.items()},
        "P7-2": {k: round(float(v), 4) for k, v in b.items()},
        "ok": bool(ok),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument(
        "--signoff",
        help="the owner's words signing off the series, and the decision id",
    )
    g.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = selftest()
        print(json.dumps(res, indent=1))
        return 0 if res["ok"] else 1
    from knowledge.shared.eda.predictive import run_look

    rets = load_markets()
    s1, s0, ret = panels(rets)
    out = {}
    for lk, sc in zip(looks(), (s1, s0)):
        out[lk.look_id] = run_look(lk, sc, ret, plan_path=PLAN)
    log("p7_looks_counted", signoff=a.signoff, markets=list(MARKETS), trial=False, counted_look=True,
        results={k: {x: v.get(x) for x in ("slope", "t", "ic_mean", "n", "p_value", "bh_adjusted_p")} for k, v in out.items()})  # fmt: skip
    print(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
