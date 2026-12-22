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
COVID = (
    "2020-02-20",
    "2020-04-30",
)  # the 50 trading days the lead's review singled out (2026-12-22)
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


# Treasury-based series: their 1970-01..1992-12 rows are dropped as they are read (RES-001 lists DGS10 and T10Y2Y;
# GS10 and BAA10Y show the same 10-year yield, so they are held out the same way)
RES001_SERIES = {"DGS10", "T10Y2Y", "GS10", "BAA10Y"}


def fred_ref(sid: str, coverage_only: bool = False) -> pd.Series:
    """A FRED series on its reference dates (description; see the module note), to the cutoff.

    ``coverage_only``: the whole file, for the data table of section 2 (dates and counts only, no value is used).
    """
    d = pd.read_parquet(_fred_root() / f"series_id={sid}" / "part-000.parquet")
    s = pd.Series(
        d["value"].to_numpy(), index=pd.DatetimeIndex(d["date"]), name=sid
    ).sort_index()
    s = s[s.index <= cutoff()]
    if sid in RES001_SERIES and not coverage_only:
        s = s[
            (s.index < pd.Timestamp("1970-01-01"))
            | (s.index > pd.Timestamp("1992-12-31"))
        ]
    return s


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
        s = fred_ref(sid, coverage_only=True)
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
        "dist_monthly_own": _frame(
            ex.distribution_summary(
                pd.DataFrame({t: mret[t].dropna().iloc[1:] for t in ETFS})
            )
        ),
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
    # G245 lead review (2026-12-22): the tails with and without the 50 days of 2020-02-20..04-30
    win = (common_d.index >= COVID[0]) & (common_d.index <= COVID[1])
    out["covid_window"] = {
        "start": COVID[0],
        "end": COVID[1],
        "days": int(win.sum()),
        "of": len(common_d),
    }
    out["kurt_daily_common"] = {
        t: {
            "all": float(common_d[t].kurt()),
            "ex_covid": float(common_d[~win][t].kurt()),
        }
        for t in ETFS
    }
    out["tails_daily_common_10vol_ex_covid"] = _frame(
        ex.tail_table(common_d[~win], freq="D")
    )
    # each fund's long monthly sample (first full month on) beside SPY in the same months, 5% shortfall at 10% vol
    covid_m = pd.period_range("2020-02", "2020-04", freq="M")
    long_m = {}
    for t in ["ANGL", "FALN", "HYG", "LQD", "IEF"]:
        m = mret[[t, "SPY"]]
        m = m.loc[m[t].first_valid_index() + 1 :].dropna()
        row = {"first": str(m.index.min()), "last": str(m.index.max())}
        for lab, mm in (("all", m), ("ex_covid", m[~m.index.isin(covid_m)])):
            tt = ex.tail_table(mm, qs=(0.05, 0.01), freq="M")
            row[lab] = {
                "n": len(mm),
                "es5": float(tt.loc[t, "es_0.05"]),
                "es5_spy": float(tt.loc["SPY", "es_0.05"]),
                "es1": float(tt.loc[t, "es_0.01"]),
                "es1_spy": float(tt.loc["SPY", "es_0.01"]),
            }
        long_m[t] = row
    out["tails_monthly_long_vs_spy_10vol"] = long_m
    # daily drawdowns beside month-end ones, 2020 and 2022 (total return)
    dd = {}
    for t in ["ANGL", "FALN", "HYG", "LQD"]:
        w = (1 + daily[t].dropna()).cumprod()
        me = w.resample("ME").last()
        for a, b in (("2020-01-01", "2020-12-31"), ("2022-01-01", "2023-06-30")):
            tr = w.loc[a:b].idxmin()
            hi = w.loc[:tr].max()
            row = {
                "daily_depth": float(w[tr] / hi - 1),
                "daily_trough": str(tr.date()),
                "month_end_depth": float((me / me.cummax() - 1).loc[a:b].min()),
                "month_end_trough": str(
                    (me / me.cummax() - 1).loc[a:b].idxmin().date()
                ),
            }
            if a.startswith("2020"):
                row["recovered_by_2020_03_31"] = float(
                    (w.loc[:"2020-03-31"].iloc[-1] - w[tr]) / (hi - w[tr])
                )
            dd[f"{t}_{a[:4]}"] = row
    out["drawdowns_daily_vs_month_end"] = dd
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
    # G245 lead review (2026-12-22)
    # C: the low since the previous recession ended, and the start of the final widening (no fixed look-back)
    out["recession_lead_baa_aaa"] = _frame(
        ex.recession_lead_table(sp["baa_aaa"], post53).iloc[1:]
    )
    out["recession_lead_baa10y"] = _frame(ex.recession_lead_table(sp["baa10y"], post93))
    # D: the widest month inside each recession against NBER's announcement of its start (1980 on)
    nt_ba = ex.nber_timing_table(sp["baa_aaa"], post53)
    nt_b10 = ex.nber_timing_table(sp["baa10y"], post93)
    out["nber_timing"] = _frame(
        pd.concat(
            [
                nt_ba[nt_ba["peak"].isin(["1980-01", "1981-07", "1990-07"])].assign(
                    spread="baa_aaa"
                ),
                nt_b10.assign(spread="baa10y"),
            ]
        ).reset_index(drop=True)
    )
    # E: the lead-lag of BAA10Y and Baa-Aaa 12-month changes on industrial production without 2007-06..2010-12
    excl = pd.period_range("2007-06", "2010-12", freq="M")
    ipy = act["ip_yoy"].copy()
    ipy[ipy.index.isin(excl)] = np.nan
    ll_ex = {}
    for sname, s, start in (
        ("baa10y", sp["baa10y"], "1994-01"),
        ("baa_aaa", sp["baa_aaa"], "1955-01"),
    ):
        ds = s.diff(12)
        ds = ds[ds.index >= pd.Period(start, "M")]
        ds[ds.index.isin(excl)] = np.nan
        ll_ex[f"{sname}__ip_yoy"] = _frame(
            ex.lead_lag_corr(ds, ipy, range(-24, 25)).set_index("lag")
        )
    out["lead_lag_ex_2007_2010"] = ll_ex
    # F: widenings on each series' own scale since 1993 (top 10% of 12-month rises), classed against recessions
    wq = {}
    for name in ("baa10y", "baa_aaa"):
        s = sp[name][sp[name].index > RES001_END]
        thr, ep = ex.widening_by_quantile(s, cyc, q=0.90)
        rise = s - s.rolling(13, min_periods=13).min()
        wq[name] = {
            "threshold": thr,
            "episodes": _frame(ep),
            "rise_2011_09": float(rise[pd.Period("2011-09", "M")]),
            "rise_2022_max": float(
                rise.loc[pd.Period("2022-01", "M") : pd.Period("2022-12", "M")].max()
            ),
            "rise_2022_max_month": str(
                rise.loc[pd.Period("2022-01", "M") : pd.Period("2022-12", "M")].idxmax()
            ),
        }
    out["widenings_q90_since_1993"] = wq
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


# ------------------------------------------------------------------------------------------------------ section 4
def stress_months(p) -> pd.Series:
    """1 in a month when VIX closed at 30 or more on some day, or SPY was more than 20% below its 252-day high on some
    day (the proxies vix_high and equity_bear of the regime table, read within the same month: description only).
    """
    vix = fred_ref("VIXCLS")
    vm = (vix >= 30).groupby(vix.index.to_period("M")).max()
    spy = p["close"]["SPY"].dropna()
    bear = spy / spy.rolling(252, min_periods=126).max() - 1 <= -0.20
    bm = bear.groupby(bear.index.to_period("M")).max()
    return (vm.reindex(bm.index).fillna(False) | bm).astype(int)


def section4(p) -> dict:
    mret = month_returns(p["ret"][ETFS])
    X = mret[["SPY", "IEF"]]
    stress = stress_months(p)
    out = {"stress_months": int(stress.sum()), "fits": {}, "rolling": {}}
    for t in ["ANGL", "FALN", "HYG", "LQD"]:
        y = mret[t].dropna().iloc[1:]  # a fund's first month is partial
        f = {
            "all": ex.ols_nw(y, X, lags=3),
            "spy_only": ex.ols_nw(y, X[["SPY"]], lags=3),
            "calm": ex.ols_nw(y, X, lags=3, mask=(stress == 0)),
            "stress": ex.ols_nw(y, X, lags=3, mask=(stress == 1)),
        }
        if t == "ANGL":
            f["before_2020_02"] = ex.ols_nw(
                y[y.index <= pd.Period("2020-02", "M")], X, lags=3
            )
            f["after_2020_02"] = ex.ols_nw(
                y[y.index > pd.Period("2020-02", "M")], X, lags=3
            )
        out["fits"][t] = f
        rb = ex.rolling_betas(y, X, 36)
        out["rolling"][t] = {
            "months": [str(m) for m in rb.index],
            "SPY": _clean(rb["SPY"].tolist()),
            "IEF": _clean(rb["IEF"].tolist()),
        }
    # weekly returns (Wednesday to Wednesday) beside the monthly ones: stale daily prices bias daily betas down
    w = (1 + p["ret"][ETFS]).resample("W-WED").prod() - 1
    out["weekly_fits"] = {
        t: ex.ols_nw(
            w[t].loc["2018-01-01":], w[["SPY", "IEF"]].loc["2018-01-01":], lags=4
        )
        for t in ["ANGL", "FALN", "HYG", "LQD"]
    }
    d = p["ret"][ETFS].loc["2018-01-01":]
    out["daily_fits"] = {
        t: ex.ols_nw(d[t], d[["SPY", "IEF"]], lags=5)
        for t in ["ANGL", "FALN", "HYG", "LQD"]
    }
    return out


# ------------------------------------------------------------------------------------------------------ section 6
def macro_frame() -> pd.DataFrame:
    cpi = monthly("CPIAUCSL", "last")
    f = pd.DataFrame(
        {
            "cpi_yoy": (cpi / cpi.shift(12) - 1) * 100,
            "unrate": monthly("UNRATE", "last"),
            "fedfunds": monthly("FEDFUNDS"),
            "curve_10y2y": monthly("T10Y2Y"),
            "vix": monthly("VIXCLS"),
        }
    )
    f.loc[
        (f.index >= pd.Period("1970-01", "M")) & (f.index <= RES001_END), "curve_10y2y"
    ] = np.nan  # RES-001
    return f


def _fit_block(y, X, lags=12):
    f = ex.ols_nw(y, X, lags=lags)
    d = pd.concat([y, X], axis=1).dropna()
    f["sd"] = {c: float(d[c].std()) for c in X.columns}
    f["one_sd_effect"] = {c: f["coef"][c] * f["sd"][c] for c in X.columns}
    f["y_mean"], f["y_sd"] = float(d.iloc[:, 0].mean()), float(d.iloc[:, 0].std())
    return f


def section6() -> dict:
    sp = spreads()
    m = macro_frame()
    out = {}
    cols = ["cpi_yoy", "unrate", "fedfunds", "curve_10y2y", "vix"]
    b10 = sp["baa10y"]
    out["baa10y_1993"] = _fit_block(b10, m[cols])
    out["baa10y_by_decade"] = {}
    for a, b in (
        ("1993-01", "1999-12"),
        ("2000-01", "2009-12"),
        ("2010-01", "2019-12"),
        ("2020-01", "2025-09"),
    ):
        sel = (b10.index >= pd.Period(a, "M")) & (b10.index <= pd.Period(b, "M"))
        out["baa10y_by_decade"][f"{a[:4]}-{b[:4]}"] = _fit_block(b10[sel], m[cols])
    ba = sp["baa_aaa"][sp["baa_aaa"].index >= pd.Period("1955-01", "M")]
    lcols = ["cpi_yoy", "unrate", "fedfunds"]
    out["baa_aaa_1955"] = _fit_block(ba, m[lcols])
    out["baa_aaa_by_decade"] = {}
    for a in range(1955, 2025, 10):
        sel = (ba.index >= pd.Period(f"{a}-01", "M")) & (
            ba.index <= pd.Period(f"{min(a + 9, 2025)}-12", "M")
        )
        out["baa_aaa_by_decade"][f"{a}-{min(a + 9, 2025)}"] = _fit_block(
            ba[sel], m[lcols]
        )
    # added after the plan (listed in exploration_plan.md section 9): the same regressions in 12-month changes, because
    # levels of slow-moving series can show a high R-squared by accident
    out["baa10y_1993_changes"] = _fit_block(b10.diff(12), m[cols].diff(12))
    out["baa_aaa_1955_changes"] = _fit_block(ba.diff(12), m[lcols].diff(12))
    out["baa_aaa_1993_same_regressors"] = _fit_block(ba[ba.index > RES001_END], m[cols])
    # 2022 as its own case: the months 2021-01 .. 2023-12, every series side by side
    case = pd.concat([b10.rename("baa10y"), sp["baa_aaa"].rename("baa_aaa"), m], axis=1)
    case = case[
        (case.index >= pd.Period("2021-01", "M"))
        & (case.index <= pd.Period("2023-12", "M"))
    ]
    case.index = case.index.astype(str)
    case.index.name = "month"
    out["case_2022"] = _clean(case.reset_index().to_dict(orient="records"))
    # 6d (G245 lead review, 2026-12-22, after DRTSCILM's second verification passed): bank lending standards against
    # both spreads, by quarter, description only: levels, 12-month changes, lead-lag with and without 2007-06..2010-12
    out["lending_standards"] = lending_standards(sp)
    out["macro_series"] = {
        c: {
            "months": [str(x) for x in m[c].dropna().index],
            "values": _clean(m[c].dropna().tolist()),
        }
        for c in cols
    }
    return out


def lending_standards(sp: dict) -> dict:
    """DRTSCILM (net share of banks tightening C&I standards, quarterly, FRED dates a survey on its quarter's first day)
    against the quarter mean of each spread. corr(DRTSCILM_t, spread_{t+k}): k > 0, the survey moves first.
    """
    dr = fred_ref("DRTSCILM")
    dr.index = dr.index.to_period("Q")
    dr = dr[dr.index <= pd.Period("2025Q3", "Q")].rename("drtscilm")
    excl = pd.period_range("2007Q2", "2010Q4", freq="Q")
    out = {
        "quarters": [str(q) for q in dr.index],
        "drtscilm": _clean(dr.tolist()),
        "excluded": [str(excl[0]), str(excl[-1])],
        "spreads": {},
        "lead_lag": {},
        "summary": {},
    }
    for name, start in (("baa_aaa", "1990Q1"), ("baa10y", "1993Q1")):
        s = sp[name]
        g = s.groupby(s.index.asfreq("Q"))
        sq = g.mean()[g.count() == 3]
        sq = sq[sq.index >= pd.Period(start, "Q")]
        out["spreads"][name] = {
            "quarters": [str(q) for q in sq.index],
            "values": _clean(sq.tolist()),
        }
        for form, y in (("level", sq), ("chg4", sq.diff(4))):
            for ex_tag, drop in (("", False), ("_ex", True)):
                xx, yy = dr.copy(), y.copy()
                if drop:
                    xx[xx.index.isin(excl)] = np.nan
                    yy[yy.index.isin(excl)] = np.nan
                ll = ex.lead_lag_corr(xx, yy, range(-8, 9)).set_index("lag")
                key = f"{name}_{form}{ex_tag}"
                out["lead_lag"][key] = _frame(ll)
                best = ll["corr"].abs().idxmax()
                out["summary"][key] = {
                    "corr_0": float(ll.loc[0, "corr"]),
                    "n_0": int(ll.loc[0, "n"]),
                    "best_lag": int(best),
                    "corr_best": float(ll.loc[best, "corr"]),
                }
    top = dr.sort_values()
    out["extremes"] = {
        "max": [str(top.index[-1]), float(top.iloc[-1])],
        "min": [str(top.index[0]), float(top.iloc[0])],
        "n_quarters": int(dr.size),
        "n_tightening": int((dr > 0).sum()),
        "peaks_over_40": [[str(q), float(v)] for q, v in dr[dr > 40].items()],
    }
    return out


def hy_oas_aggregate() -> dict:
    """ICE's high-yield spread against both Moody's spreads, as aggregates only (G245 lead, 2026-12-22): ICE's values
    are not written out, so the page compares them in one sentence. Full months only: the lake starts on 2023-11-28.
    """
    sp = spreads()
    hy = sp["hy_oas"]
    days = fred_ref("BAMLH0A0HYM2").groupby(lambda d: pd.Period(d, "M")).size()
    hy = hy[hy.index > pd.Period("2023-11", "M")]
    out = {
        "first_month": str(hy.index[0]),
        "last_month": str(hy.index[-1]),
        "days_in_first_lake_month": int(days.iloc[0]),
    }
    for name in ("baa_aaa", "baa10y"):
        d = pd.concat([hy.diff(), sp[name].diff()], axis=1).dropna()
        out[name] = {
            "corr_monthly_changes": float(d.iloc[:, 0].corr(d.iloc[:, 1])),
            "n_months": int(len(d)),
        }
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = load_etf_panel(ETFS, start="2002-07-01")
    res = {
        "section2": section2(p),
        "section3": section3(p),
        "section4": section4(p),
        "section5": section5(),
        "section6": section6(),
    }
    res["hy_oas_aggregate"] = hy_oas_aggregate()
    for k, v in res.items():
        (OUT / f"{k}.json").write_text(
            json.dumps(_clean(v), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        )
    print("wrote", ", ".join(sorted(res)), "to", OUT)


if __name__ == "__main__":
    main()
