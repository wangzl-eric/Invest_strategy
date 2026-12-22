"""Exploration report numbers (G245, 2026-12-22): data, distribution and the credit spread over the business cycle.

Panels as listed in ``exploration_plan.md`` (committed before this file was run). Description only: no panel pairs a
state with a LATER return of a tradable asset. Data stop at the exploratory cutoff 2025-09-30.

Dating. ETF returns are read through the EDA loaders (cut at the clock). Macro series and spreads are read on their
REFERENCE month (the month a value describes), not on the day it became known, because the panels ask how the series
move together in calendar time and where they stand around NBER's turning points; when each turning point became known
is shown beside it from NBER's announcement dates. Reference months run to 2025-09 at the latest.

Reserved window RES-001 (1970-01..1992-12, Treasury yields): no Treasury-based spread or curve is read there. The long
spread is Moody's Baa minus Aaa (both corporate, 1919+); Baa minus the 10-year Treasury (BAA10Y) is read from 1993-01 on.

Run: PYTHONPATH=. python knowledge/studies/2026-12-21_eda_fallen-angels/exploration.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as ex
from knowledge.shared.eda.data import cutoff, load_etf_panel

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "exploration"
LAKE_FRED = None  # set in _fred_root()
ETFS = ["ANGL", "FALN", "HYG", "LQD", "IEF", "SPY"]
DAILY_FROM = {
    "ANGL": "2015-01-01",
    "FALN": "2018-01-01",
}  # SL-010: monthly returns only before these dates
RES001_END = pd.Period("1992-12", "M")
LAST_MONTH = pd.Period("2025-09", "M")


def _fred_root() -> Path:
    from alpha_research.quant_data.qconfig import QuantDataSettings

    return (
        QuantDataSettings.from_env().data_lake_root
        / "clean"
        / "fred"
        / "macro"
        / "global"
        / "native"
    )


def fred_ref(sid: str) -> pd.Series:
    """A FRED series on its reference dates (description; see the module note), to the cutoff."""
    d = pd.read_parquet(_fred_root() / f"series_id={sid}" / "part-000.parquet")
    s = pd.Series(
        d["value"].to_numpy(), index=pd.DatetimeIndex(d["date"]), name=sid
    ).sort_index()
    return s[s.index <= cutoff()]


def monthly(sid: str, how: str = "mean") -> pd.Series:
    s = fred_ref(sid)
    m = getattr(s.groupby(s.index.to_period("M")), how)()
    return m[m.index <= LAST_MONTH]


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (pd.Timestamp, pd.Period)):
        return str(x.date()) if isinstance(x, pd.Timestamp) else str(x)
    if x is pd.NaT:
        return None
    return x


def _frame(df: pd.DataFrame) -> list:
    return _clean(df.reset_index().to_dict(orient="records"))


# ------------------------------------------------------------------------------------------------------ section 2
def section2(p) -> dict:
    close, vol, ret = p["close"], p["volume"], p["ret"]
    rows = []
    for t in ETFS:
        c = close[t].dropna()
        v = vol[t].reindex(c.index)
        r = ret[t].reindex(c.index)
        rows.append(
            {
                "ticker": t,
                "first": c.index.min(),
                "last": c.index.max(),
                "days": len(c),
                "zero_volume_days": int((v == 0).sum()),
                "zero_volume_last": (v[v == 0].index.max() if (v == 0).any() else None),
                "zero_return_days": int((r == 0).sum()),
                "missing_return_days": int(r.isna().sum()),
            }
        )
    fred = []
    for sid in [
        "BAA",
        "AAA",
        "BAA10Y",
        "GS10",
        "FEDFUNDS",
        "USREC",
        "CPIAUCSL",
        "UNRATE",
        "INDPRO",
        "PAYEMS",
        "DFF",
        "T10Y2Y",
        "VIXCLS",
        "DRTSCILM",
        "BAMLH0A0HYM2",
    ]:
        s = fred_ref(sid)
        gaps = s.index.to_series().diff().dt.days
        fred.append(
            {
                "series": sid,
                "first": s.index.min(),
                "last": s.index.max(),
                "n": len(s),
                "longest_gap_days": float(gaps.max()) if len(gaps) > 1 else None,
            }
        )
    # USREC against the NBER table (consistency check of two sources of the same chronology)
    cyc = ex.nber_cycles()
    us = monthly("USREC", "max")
    us = us[us.index >= pd.Period("1953-01", "M")]
    ours = ex.recession_months(cyc, us.index)
    mismatch = [str(m) for m in us.index[(us.astype(int) != ours.astype(int))]]
    return {
        "etf": _clean(rows),
        "fred": _clean(fred),
        "usrec_vs_nber_mismatch_months": mismatch,
    }


# ------------------------------------------------------------------------------------------------------ section 3
def month_returns(ret: pd.DataFrame) -> pd.DataFrame:
    g = (1 + ret).groupby(ret.index.to_period("M")).prod() - 1
    counts = ret.notna().groupby(ret.index.to_period("M")).sum()
    return g.where(counts > 0)


def section3(p) -> dict:
    ret = p["ret"][ETFS]
    daily = ret.copy()
    for t, d in DAILY_FROM.items():
        daily.loc[daily.index < pd.Timestamp(d), t] = np.nan
    mret = month_returns(ret)
    # windows: each fund on its own (allowed) sample, and a common window so funds compare on the same days
    common_d = daily.loc["2018-01-01":].dropna()
    first_full = (
        max(mret[t].first_valid_index() for t in ETFS) + 1
    )  # first full month of the youngest fund
    common_m = mret.loc[first_full:].dropna()
    out = {
        "windows": {
            "daily_common": [common_d.index.min(), common_d.index.max(), len(common_d)],
            "monthly_common": [
                str(common_m.index.min()),
                str(common_m.index.max()),
                len(common_m),
            ],
        },
        "dist_daily_own": _frame(ex.distribution_summary(daily)),
        "dist_daily_common": _frame(ex.distribution_summary(common_d)),
        "dist_monthly_common": _frame(ex.distribution_summary(common_m)),
        "dist_monthly_own": _frame(ex.distribution_summary(mret.iloc[1:])),
        "tails_daily_common_10vol": _frame(ex.tail_table(common_d, freq="D")),
        "tails_monthly_common_10vol": _frame(ex.tail_table(common_m, freq="M")),
        "tails_daily_common_raw": _frame(
            ex.tail_table(common_d, freq="D", target_vol=None)
        ),
        "acf_daily": _frame(ex.acf_table(common_d)),
        "acf_daily_sq": _frame(
            ex.acf_table(common_d, lags=(1, 5, 10, 21), squared=True)
        ),
        "acf_monthly": _frame(ex.acf_table(common_m, lags=(1, 2, 3))),
        "worst_days": {t: _frame(ex.worst_periods(daily[t], 10)) for t in ETFS},
        "worst_months": {
            t: _clean(
                [
                    {"month": str(k), "return": v}
                    for k, v in mret[t].dropna().sort_values().head(10).items()
                ]
            )
            for t in ETFS
        },
        "drawdowns_monthly_own": {},
        "drawdowns_monthly_common": {},
    }
    for t in ETFS:
        mr = mret[t].dropna()
        mr.index = mr.index.to_timestamp(how="end").normalize()
        out["drawdowns_monthly_own"][t] = _frame(ex.drawdown_table(mr, 5))
        cm = common_m[t].copy()
        cm.index = cm.index.to_timestamp(how="end").normalize()
        out["drawdowns_monthly_common"][t] = _frame(ex.drawdown_table(cm, 3))
    # histograms against a normal of the same mean and sd (for the page's figure)
    hist = {}
    for t in ETFS:
        x = common_d[t]
        z = (x - x.mean()) / x.std()
        edges = np.linspace(-8, 8, 81)
        cnt, _ = np.histogram(z.clip(-8, 8), bins=edges)
        hist[t] = {"edges": edges.tolist(), "count": cnt.tolist(), "n": int(len(z))}
    out["hist_daily_common_z"] = hist
    # rolling 63-day volatility (volatility clustering picture), common window, sampled weekly
    rv = (daily.rolling(63).std() * np.sqrt(252)).loc["2007-06-01":].iloc[::5]
    out["rolling_vol"] = {
        "dates": [str(d.date()) for d in rv.index],
        **{t: _clean(rv[t].tolist()) for t in ETFS},
    }
    return out


# ------------------------------------------------------------------------------------------------------ section 5
def spreads() -> dict:
    baa, aaa, gs10 = monthly("BAA"), monthly("AAA"), monthly("GS10")
    baa_aaa = (baa - aaa).dropna().rename("baa_aaa")
    baa_gs10 = (baa - gs10).dropna()
    baa_gs10 = baa_gs10[
        (baa_gs10.index < pd.Period("1970-01", "M")) | (baa_gs10.index > RES001_END)
    ].rename("baa_gs10")
    b10 = monthly("BAA10Y")
    b10 = b10[b10.index > RES001_END].rename("baa10y")
    hy = monthly("BAMLH0A0HYM2").rename("hy_oas")
    return {"baa_aaa": baa_aaa, "baa_gs10": baa_gs10, "baa10y": b10, "hy_oas": hy}


def section5() -> dict:
    cyc = ex.nber_cycles()
    sp = spreads()
    post53 = cyc[cyc["peak"] >= pd.Period("1953-01", "M")]
    post93 = cyc[cyc["peak"] > RES001_END]
    out = {
        "recession_table_baa_aaa": _frame(ex.recession_table(sp["baa_aaa"], post53)),
        "recession_table_baa10y": _frame(ex.recession_table(sp["baa10y"], post93)),
        "recession_table_baa_aaa_18m_low": _frame(
            ex.recession_table(sp["baa_aaa"], post53, lookback=60)
        ),
        "recession_table_baa10y_60m_low": _frame(
            ex.recession_table(sp["baa10y"], post93, lookback=60)
        ),
    }
    # aligned on start (peak) and end (trough), ±36 months
    for name, s, c in (
        ("baa_aaa", sp["baa_aaa"], post53),
        ("baa10y", sp["baa10y"], post93),
    ):
        out[f"align_peak_{name}"] = _clean(
            ex.align_on_events(s, list(c["peak"])).to_dict(orient="list")
        )
        out[f"align_trough_{name}"] = _clean(
            ex.align_on_events(s, list(c["trough"])).to_dict(orient="list")
        )
    # widenings: a rise of at least 0.75 pp (BAA10Y) or 0.40 pp (Baa-Aaa) from the low of the previous 12 months
    rec_b10 = ex.recession_months(cyc, sp["baa10y"].index)
    rec_ba = ex.recession_months(cyc, sp["baa_aaa"].index)
    out["widenings_baa10y"] = _frame(
        ex.widening_episodes(sp["baa10y"], 0.75, 12, rec_b10)
    )
    out["widenings_baa_aaa"] = _frame(
        ex.widening_episodes(
            sp["baa_aaa"][sp["baa_aaa"].index >= pd.Period("1953-01", "M")],
            0.40,
            12,
            rec_ba,
        )
    )
    # lead-lag: 12-month change of the spread against activity, -24..+24 months
    ip = monthly("INDPRO", "last")
    pay = monthly("PAYEMS", "last")
    un = monthly("UNRATE", "last")
    act = {
        "ip_yoy": (np.log(ip).diff(12) * 100),
        "payrolls_yoy": (np.log(pay).diff(12) * 100),
        "unrate_chg12": un.diff(12),
    }
    ll = {}
    for sname, s, start in (
        ("baa_aaa", sp["baa_aaa"], "1955-01"),
        ("baa10y", sp["baa10y"], "1994-01"),
    ):
        ds = s.diff(12)
        ds = ds[ds.index >= pd.Period(start, "M")]
        for aname, a in act.items():
            ll[f"{sname}__{aname}"] = _frame(
                ex.lead_lag_corr(ds, a, range(-24, 25)).set_index("lag")
            )
        lvl = s[s.index >= pd.Period(start, "M")]
        for aname, a in act.items():
            ll[f"{sname}_level__{aname}"] = _frame(
                ex.lead_lag_corr(lvl, a, range(-24, 25)).set_index("lag")
            )
    out["lead_lag"] = ll
    # chart series
    out["series"] = {
        k: {"months": [str(m) for m in v.index], "values": _clean(v.tolist())}
        for k, v in sp.items()
    }
    out["cycles"] = _clean(
        cyc.assign(
            peak=cyc["peak"].astype(str), trough=cyc["trough"].astype(str)
        ).to_dict(orient="records")
    )
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = load_etf_panel(ETFS, start="2002-07-01")
    res = {"section2": section2(p), "section3": section3(p), "section5": section5()}
    for k, v in res.items():
        (OUT / f"{k}.json").write_text(
            json.dumps(_clean(v), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        )
    print("wrote", ", ".join(sorted(res)), "to", OUT)


if __name__ == "__main__":
    main()
