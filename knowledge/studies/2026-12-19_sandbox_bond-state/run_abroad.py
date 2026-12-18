"""G160 step 4 (plan.md §5): the frozen state rule on Germany, the UK and Japan, monthly, FRED / OECD MEI only.

Train sandbox (DX136): reference months to 2021-12, nothing later is read. Every run is logged in sandbox_log.jsonl.

Data (one vendor end to end, DX146): FRED's copies of OECD MEI monthly series, ingested 2026-12-19 on the lead's go.
- long-term government yield IRLTLT01{DE,GB,JP}M156N, 3-month rate IR3TIB01{DE,GB,JP}M156N, share price index
  SPASTT01{DE,GB,JP}M661N (price only, no dividends). All are monthly averages.
Point in time: read through the lake's PIT reader (``load_fred``: availability = reference month + 45 days, the
in-process lag used at ingest, as for IRLTLT01JPM156N in pit.py). The study then applies the lead's conservative lag:
the value for reference month m is used only from the first day of month m + 2, so a position held in month h uses
data for months <= h - 2. Returns in month h use the averages of months h - 1 and h, so signal and return never share
a month of data.

Rule (frozen, plan.md §2/§5, monthly form): rho = corr over 36 months of equity and bond monthly excess returns;
state 1 if rho > 0: S = 1/2 sign(12-month bond excess) + 1/2 sign(1-month); state 0: S = sign(12-month).
A holds bonds if S > 0; B holds S. 60/40 monthly; bond side cost 2 bp per unit change, short 0.50% a year.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
G157 = HERE.parent / "2026-12-16_eda_duration-insurance"
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"
END = "2021-12-31"
INGEST_LAG = 45  # days, as stored in the lake's availability column
USE_LAG_MONTHS = 2  # lead's conservative lag, from the reference month
BP, FEE = 0.0002, 0.005
COUNTRIES = {
    "DE": ("德国", "IRLTLT01DEM156N", "IR3TIB01DEM156N", "SPASTT01DEM661N"),
    "GB": ("英国", "IRLTLT01GBM156N", "IR3TIB01GBM156N", "SPASTT01GBM661N"),
    "JP": ("日本", "IRLTLT01JPM156N", "IR3TIB01JPM156N", "SPASTT01JPM661N"),
}


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


C = _load("g157_checks", G157 / "checks.py")


def log(event: str, **kw):
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G160", "event": event,
           "trial": False, "counted_look": False}  # fmt: skip
    rec.update(kw)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def load_country(ids) -> pd.DataFrame:
    """Reference-month frame (month start) of the three series, recovered from the PIT availability dates."""
    from knowledge.shared.eda.data import load_fred

    v = load_fred(list(ids), start="1950-01-01", clock=END)
    out = {}
    for sid in ids:
        s = v[sid].dropna()
        ref = (s.index - pd.Timedelta(days=INGEST_LAG)).to_period("M").to_timestamp()
        out[sid] = pd.Series(s.to_numpy(), index=ref)
    f = pd.DataFrame(out).sort_index()
    return f.loc[: pd.Timestamp(END).to_period("M").to_timestamp()]


def data_checks(f: pd.DataFrame, ids) -> dict:
    """WARN-level checks: coverage, missing months, large jumps (train sandbox only, not a sign-off)."""
    out = {}
    for sid, kind in zip(ids, ("yield", "rate", "price")):
        s = f[sid].dropna()
        full = pd.period_range(s.index[0], s.index[-1], freq="M")
        miss = len(full) - len(s)
        if kind == "price":
            ch = s.pct_change().abs()
            jumps = ch[ch > 0.20]
            jt = "price index monthly change > 20%"
        else:
            ch = s.diff().abs()
            jumps = ch[ch > 1.5]
            jt = "change > 1.5 percentage points in a month"
        out[sid] = {"first": str(s.index[0].date())[:7], "last": str(s.index[-1].date())[:7], "months": len(s),
                    "missing_inside": int(miss), "min": round(float(s.min()), 2), "max": round(float(s.max()), 2),
                    "jump_rule": jt, "jumps": [(str(d.date())[:7], round(float(x), 3)) for d, x in jumps.items()],
                    "level": "WARN"}  # fmt: skip
    return out


def returns(f, ids) -> pd.DataFrame:
    y = f[ids[0]] / 100
    s3 = f[ids[1]] / 100
    p = f[ids[2]]
    lag_y = y.shift(1)
    bd = (lag_y - s3.shift(1)) / 12 - C.par_duration(10, lag_y) * y.diff()
    eq = p.pct_change() - s3.shift(1) / 12
    return pd.DataFrame({"eq": eq, "bd": bd}).dropna()


def scores(r: pd.DataFrame) -> dict:
    lv = np.sign(np.log1p(r["bd"]).rolling(12).sum())
    sv = np.sign(r["bd"])
    rho = r["eq"].rolling(36).corr(r["bd"])
    st = (rho > 0).astype(float).where(rho.notna())
    both = 0.5 * lv + 0.5 * sv
    ok = lv.notna() & rho.notna()
    return {"rho": rho, "state": st,
            "both": both.where(ok), "long12": lv.where(ok),
            "rule": both.where(st > 0, lv).where(ok),
            "h1": both.where(st > 0, 1.0).where(ok)}  # fmt: skip


def book(r: pd.DataFrame, sc: pd.Series | None, rule: str) -> pd.Series:
    if sc is None:
        return 0.6 * r["eq"] + 0.4 * r["bd"]
    s = sc.shift(USE_LAG_MONTHS)  # data for reference month m used in month m + 2
    x = (s > 0).astype(float).where(s.notna()) if rule == "A" else s
    x = x.reindex(r.index)
    side = x * r["bd"] - BP * x.diff().abs() - FEE / 12 * (x < 0) * x.abs()
    return (0.6 * r["eq"] + 0.4 * side).where(x.notna())


def metrics(m: pd.Series) -> dict:
    m = m.dropna()
    g = (1 + m).cumprod()
    dd = g / g.cummax() - 1
    yrs = len(m) / 12
    cagr = g.iloc[-1] ** (1 / yrs) - 1
    t = dd.idxmin()
    return {"ann": round(float(cagr), 4), "vol": round(float(m.std() * np.sqrt(12)), 4),
            "sharpe": round(float(m.mean() / m.std() * np.sqrt(12)), 3), "max_dd": round(float(dd.min()), 4),
            "calmar": round(float(cagr / abs(dd.min())), 3), "trough": str(t.date())[:7],
            "peak": str(g.loc[:t].idxmax().date())[:7]}  # fmt: skip


def main():
    OUT.mkdir(exist_ok=True)
    res, curves = {}, {}
    for c, (cn, *ids) in COUNTRIES.items():
        f = load_country(ids)
        chk = data_checks(f, ids)
        r = returns(f, ids)
        sc = scores(r)
        start = sc["rule"].dropna().index[0] + pd.offsets.MonthBegin(USE_LAG_MONTHS)
        rr = r.loc[start:]
        books = {"plain": book(rr, None, "A")}
        for k in ("both", "long12", "rule", "h1"):
            for rule in "AB":
                books[f"{k}_{rule}"] = book(r, sc[k], rule).loc[start:]
        rho = sc["rho"]
        dec = {}
        for a, b in (
            ("1970", "1979"),
            ("1980", "1989"),
            ("1990", "1999"),
            ("2000", "2009"),
            ("2010", "2021"),
        ):
            x = rho.loc[a:b].dropna()
            if len(x):
                dec[f"{a}s"] = {
                    "mean": round(float(x.mean()), 3),
                    "share_pos": round(float((x > 0).mean()), 3),
                }
        res[c] = {"name": cn, "series": ids, "checks": chk, "sample": [str(start.date())[:7], str(rr.index[-1].date())[:7]],
                  "months": len(rr), "rho_by_decade": dec,
                  "share_state1": round(float(sc["state"].loc[start:].mean()), 3),
                  "books": {k: metrics(v) for k, v in books.items()},
                  "by_state": {}}  # fmt: skip
        # return gap vs plain by state (the state the rule used in each month)
        st_used = sc["state"].shift(USE_LAG_MONTHS).reindex(rr.index)
        for k in ("rule_A", "long12_A", "both_A", "h1_A", "rule_B", "h1_B"):
            gap = (books[k] - books["plain"]).dropna()
            res[c]["by_state"][k] = {f"state{int(s)}": round(float(gap[st_used.reindex(gap.index) == s].sum()), 4)
                                     for s in (0, 1)}  # fmt: skip
        for k, v in books.items():
            curves[f"{c}_{k}"] = v
        curves[f"{c}_rho36"] = rho.loc[start:]
        print(c, res[c]["sample"], res[c]["rho_by_decade"],
              {k: (v["calmar"], v["max_dd"]) for k, v in res[c]["books"].items()})  # fmt: skip
    (OUT / "abroad.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    pd.DataFrame(curves).round(8).to_csv(OUT / "abroad_monthly.csv")
    log("sandbox_run_abroad", what="plan.md §5 frozen rule (36-month rho, monthly) on DE, GB, JP with OECD MEI via FRED; "
        "baselines both votes / 12-month only / plain; post-hoc H1 labelled; lag ref month + 2 months; to 2021-12",
        main={c: {k: res[c]["books"][k]["calmar"] for k in ("plain", "both_A", "long12_A", "rule_A", "h1_A")} for c in res})  # fmt: skip


if __name__ == "__main__":
    main()
