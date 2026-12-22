"""G251: how implied and realized volatility of the S&P 500 move together (exploration; panel list exploration_plan.md).

2026-12-22, researcher bond-state (Claude). Description only: no later return of a tradable asset, and no later
seller's payoff, is sorted by something known before it. Results go to ``data/`` beside this file (git-ignored: they
carry CME-derived numbers).

Usage (repo root): python knowledge/studies/2026-12-22_eda_spx-vol-dynamics/explore_spx_vol.py
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import exchange_calendars as xcals
import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import by_session, continuous
from alpha_research.quant_data.options.features import read_features, realized_vol
from alpha_research.quant_data.qconfig import QuantDataSettings
from knowledge.shared.eda.data import cutoff, load_etf_panel
from knowledge.shared.eda.explore import (
    align_on_events,
    nber_cycles,
    ols_nw,
    recession_months,
)
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
OUT = HERE / "data"
CUT = cutoff()  # 2025-09-30
WINDOW = 21
BIG = {
    "2020-02-20..04-30": ("2020-02-20", "2020-04-30"),
    "2007-06..2010-12": ("2007-06-01", "2010-12-31"),
}
TAIL_DAY = -0.03
#: the three periods of panel 4 (lead plan), also used to split panels 1b and 3
PERIODS = {
    "before_2017": (None, "2016-12-31"),
    "2017_2021": ("2017-01-01", "2021-12-31"),
    "2022_on": ("2022-01-01", None),
}
#: IDEA-080's daily file (OZB at-the-money implied, ZB trailing realised); git-ignored, so read from the main checkout
TREASURY_FILE = (
    "knowledge/studies/2026-12-08_eda_idea080_treasury_vrp/data/daily_vol.csv"
)


# ------------------------------------------------------------------------------------------------------------ inputs
def fred(series: str, start: str) -> pd.Series:
    """One series of the signed-off lake dataset ``fred/macro/global/native``, on its own observation dates (no
    publication lag: description of a period only, no decision rests on it)."""
    root = QuantDataSettings.from_env().data_lake_root
    f = pd.read_parquet(
        root / f"clean/fred/macro/global/native/series_id={series}/part-000.parquet"
    )
    x = (
        f.set_index(pd.DatetimeIndex(f["date"]))["value"]
        .astype(float)
        .dropna()
        .sort_index()
    )
    return x[(x.index >= start) & (x.index <= CUT)]


def es_daily() -> pd.DataFrame:
    """One row per ES session: ratio-adjusted level, simple and log return (vol points come later)."""
    s = by_session(continuous("ES")).series
    s = s[s.index <= CUT]
    out = pd.DataFrame({"level": s["ratio"].astype(float)})
    out["ret"] = out["level"].pct_change()
    out["r"] = np.log(out["level"]).diff()
    return out


def es_iv() -> pd.DataFrame:
    """Implied side of the recorded ES option features, on the session, in vol points."""
    f = read_features("iv_cm")
    f = f.set_index(pd.DatetimeIndex(f["reference_date"])).sort_index()
    f = f[(f.index <= CUT) & (pd.DatetimeIndex(f["date"]) <= CUT)]
    cols = ["atm_iv_30", "atm_iv_60", "atm_iv_90", "iv_25c_30", "iv_25p_30"]
    out = f[cols] * 100.0
    out["skew_30"] = f["skew_30"]
    return out


def past_rv(r: pd.Series) -> pd.Series:
    """Annualised vol points of the ``WINDOW`` sessions ending each day (what the market had seen)."""
    return 100.0 * np.sqrt(252.0 * (r**2).rolling(WINDOW, min_periods=WINDOW).mean())


def next_rv(r: pd.Series) -> pd.Series:
    """The same over the ``WINDOW`` sessions after each day (what the insurance seller paid)."""
    return past_rv(r).shift(-WINDOW)


def next_rv_calendar(r: pd.Series, days: int = 30) -> pd.Series:
    """Over the sessions of the next ``days`` calendar days; missing where the data end first."""
    last = r.index.max()
    out = {}
    for t in r.index:
        end = t + pd.Timedelta(days=days)
        if end > last:
            continue
        w = r[(r.index > t) & (r.index <= end)]
        out[t] = 100.0 * np.sqrt(252.0 * float((w**2).mean()))
    return pd.Series(out, dtype=float)


def monthly_firsts(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The first date of ``index`` in each calendar month."""
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).min().to_numpy())


def calendar_check(dates: pd.DatetimeIndex) -> list:
    """Months where the date used is not the XNYS calendar's first session (the second source)."""
    cal = xcals.get_calendar("XNYS", start=str(dates.min().replace(day=1).date()))
    sessions = pd.DatetimeIndex(cal.sessions).tz_localize(None)
    firsts = monthly_firsts(sessions)
    first_of = dict(zip(firsts.to_period("M"), firsts))
    return [
        {"used": str(d.date()), "xnys": str(first_of[d.to_period("M")].date())}
        for d in dates
        if first_of[d.to_period("M")] != d
    ]


def without(frame: pd.DataFrame, names) -> pd.DataFrame:
    keep = np.ones(len(frame), bool)
    for n in names:
        a, b = BIG[n]
        keep &= ~((frame.index >= a) & (frame.index <= b))
    return frame[keep]


# ------------------------------------------------------------------------------------------------ panel 1: level, gap
def level_and_gap(m: pd.DataFrame) -> dict:
    """``m``: monthly observations with columns iv, rv_past, rv_next (vol points)."""
    d = m.dropna(subset=["iv", "rv_next"])
    gap = d["iv"] - d["rv_next"]
    k = max(1, int(np.ceil(0.05 * len(gap))))
    worst = gap.nsmallest(k)
    q = gap.quantile([0.05, 0.25, 0.5, 0.75, 0.95])
    return {
        "months": int(len(d)),
        "first": str(d.index.min().date()),
        "last": str(d.index.max().date()),
        "iv_mean": d["iv"].mean(),
        "iv_median": d["iv"].median(),
        # the same two in variance terms (root of the mean square): how a variance seller adds them up
        "iv_rms": float(np.sqrt((d["iv"] ** 2).mean())),
        "rv_next_rms": float(np.sqrt((d["rv_next"] ** 2).mean())),
        "variance_buyer_total_over_seller_total": float(
            (d["iv"] ** 2 - d["rv_next"] ** 2).clip(upper=0).sum()
            / -(d["iv"] ** 2 - d["rv_next"] ** 2).clip(lower=0).sum()
        ),
        "rv_past_mean": d["rv_past"].mean(),
        "rv_next_mean": d["rv_next"].mean(),
        "rv_next_median": d["rv_next"].median(),
        "gap_mean": gap.mean(),
        "gap_median": gap.median(),
        "gap_sd": gap.std(),
        "gap_skew": gap.skew(),
        "gap_q05": q[0.05],
        "gap_q25": q[0.25],
        "gap_q75": q[0.75],
        "gap_q95": q[0.95],
        "worst5_count": k,
        "worst5_mean": worst.mean(),
        "gap_min": gap.min(),
        "gap_min_month": str(gap.idxmin().date()),
        "buyer_ahead_months": int((gap < 0).sum()),
        "buyer_ahead_share": float((gap < 0).mean()),
        "iv_minus_rv_past_mean": (d["iv"] - d["rv_past"]).mean(),
        "iv_below_rv_past_share": float(
            (d["iv"] < d["rv_past"]).where(d["rv_past"].notna()).dropna().mean()
        ),
    }


# -------------------------------------------------------------------------------------------- panel 2: who moves first
def events(es: pd.DataFrame, start: pd.Timestamp) -> pd.DataFrame:
    """ES sessions at or below ``TAIL_DAY``; ``first`` = none in the ``WINDOW`` sessions before."""
    hit = (es["ret"] <= TAIL_DAY) & (es.index >= start)
    pos = np.flatnonzero(hit.to_numpy())
    first = [i == 0 or pos[i] - pos[i - 1] > WINDOW for i in range(len(pos))]
    prev = es.index.to_series().shift(1)
    return pd.DataFrame(
        {
            "ret_pct": 100 * es["ret"].iloc[pos].to_numpy(),
            "first": first,
            "days_since_previous_session": [
                (es.index[p] - prev.iloc[p]).days for p in pos
            ],
        },
        index=es.index[pos],
    )


def paths(series: pd.Series, when, before: int = 5, after: int = 60) -> pd.DataFrame:
    """``series`` on offsets -before..after sessions around each date (columns = dates)."""
    idx = series.index
    out = {}
    for t in when:
        i = idx.get_loc(t)
        out[t] = pd.Series(
            [
                series.iloc[i + k] if 0 <= i + k < len(idx) else np.nan
                for k in range(-before, after + 1)
            ],
            index=range(-before, after + 1),
        )
    return pd.DataFrame(out)


def first_k(mask: pd.Series, start: int = 1):
    hit = mask[(mask.index >= start) & mask.fillna(False)]
    return int(hit.index[0]) if len(hit) else None


def half_life_after_peak(path: pd.Series, base: float, peak_within: int):
    """Sessions from the peak (in 0..peak_within) until halfway back to the pre-event level ``base``."""
    window = path.loc[0:peak_within].dropna()
    kpk = int(window.idxmax())
    peak = float(window.max())
    if peak <= base:
        return kpk, peak, None
    back = first_k(path <= (peak + base) / 2.0, start=kpk + 1)
    return kpk, peak, None if back is None else back - kpk


def event_rows(ev: pd.DataFrame, iv: pd.Series, rv: pd.Series) -> list:
    rows = []
    pi, pr = paths(iv, ev.index), paths(rv, ev.index)
    for t, e in ev.iterrows():
        a, b = pi[t], pr[t]
        iv_k, iv_pk, iv_hl = half_life_after_peak(a, a[-1], 20)
        rv_k, rv_pk, rv_hl = half_life_after_peak(b, b[-1], 40)
        rows.append(
            {
                "date": str(t.date()),
                "es_ret_pct": e["ret_pct"],
                "first_of_cluster": bool(e["first"]),
                "days_since_previous_session": int(e["days_since_previous_session"]),
                "iv_before": a[-1],
                "iv_day": a[0],
                "rv_past_before": b[-1],
                "rv_past_day": b[0],
                "k_iv_under_rv_past": first_k(a < b),
                "k_iv_back_to_before": first_k(a <= a[-1]),
                "iv_peak": iv_pk,
                "iv_peak_k": iv_k,
                "iv_half_life": iv_hl,
                "rv_peak": rv_pk,
                "rv_peak_k": rv_k,
                "rv_half_life": rv_hl,
            }
        )
    return rows


def event_medians(rows: list) -> dict:
    """Median of each timing column, with the number of days that have it (the others never got there)."""
    d = pd.DataFrame(rows)
    cols = [
        "k_iv_under_rv_past",
        "k_iv_back_to_before",
        "iv_peak_k",
        "iv_half_life",
        "rv_peak_k",
        "rv_half_life",
    ]
    sets = {
        "all": d,
        "first": d[d["first_of_cluster"]],
        "first_without_2020": d[
            d["first_of_cluster"] & ~d["date"].between("2020-02-20", "2020-04-30")
        ],
    }
    out = {}
    for name, f in sets.items():
        jump = f["iv_day"] - f["iv_before"]
        out[name] = {
            "days": int(len(f)),
            "iv_jump_median": float(jump.median()),
            "iv_over_rv_past_on_the_day": int((f["iv_day"] > f["rv_past_day"]).sum()),
            **{
                c: {
                    "median": float(f[c].dropna().median()),
                    "n": int(f[c].notna().sum()),
                }
                for c in cols
            },
        }
    return out


def average_paths(ev: pd.DataFrame, iv: pd.Series, rv: pd.Series) -> dict:
    """Mean IV and trailing RV around the days."""
    out = {}
    sets = {
        "all": ev,
        "all_without_2020": without(ev, ["2020-02-20..04-30"]),
        "first": ev[ev["first"]],
        "first_without_2020": without(ev[ev["first"]], ["2020-02-20..04-30"]),
    }
    for name, e in sets.items():
        if not len(e):
            continue
        a, b = paths(iv, e.index), paths(rv, e.index)
        out[name] = {
            "n": int(len(e)),
            "iv": a.mean(axis=1).to_dict(),
            "rv_past": b.mean(axis=1).to_dict(),
        }
    return out


def ar1_half_life(x: pd.Series) -> dict:
    """AR(1) of a monthly series' log; half-life in months. Consecutive months only."""
    s = np.log(x.dropna())
    s.index = s.index.to_period("M")
    s = s.reindex(pd.period_range(s.index.min(), s.index.max(), freq="M"))
    d = pd.DataFrame({"y": s, "x": s.shift(1)}).dropna()
    phi = float(np.polyfit(d["x"], d["y"], 1)[0])
    return {"n": int(len(d)), "phi": phi, "half_life_months": np.log(0.5) / np.log(phi)}


def iv_reaction(es: pd.DataFrame, iv: pd.Series) -> dict:
    """Same-day change of IV (points) on the day's ES return (percent), down and up days separately."""
    d = pd.DataFrame({"ret": 100 * es["ret"], "iv": iv.reindex(es.index)})
    d["div"] = d["iv"].diff()
    d = d.dropna(subset=["ret", "div"])
    out = {}
    for name, frame in (
        ("all", d),
        ("without_2020", without(d, ["2020-02-20..04-30"])),
    ):
        X = np.column_stack(
            [
                np.ones(len(frame)),
                np.minimum(frame["ret"], 0.0),
                np.maximum(frame["ret"], 0.0),
            ]
        )
        fit = ols_hac(frame["div"].to_numpy(), X, lags=5)
        b, se = fit["beta"], fit["se"]
        buckets = pd.cut(
            frame["ret"], [-np.inf, -3, -2, -1, -0.25, 0.25, 1, 2, 3, np.inf]
        )
        g = frame.groupby(buckets, observed=False)["div"]
        out[name] = {
            "days": int(len(frame)),
            "iv_points_per_1pct_down": float(-b[1]),
            "t_down": float(-b[1] / se[1]),
            "iv_points_per_1pct_up": float(b[2]),
            "t_up": float(b[2] / se[2]),
            "r2": float(fit["r2"]),
            "median_change_by_day_return": {
                str(k): {"days": int(n), "median_div": float(v)}
                for k, n, v in zip(g.median().index, g.size(), g.median())
            },
        }
    return out


# ------------------------------------------------------------------------------------- panel 5: worst months to sell
def worst_months(m: pd.DataFrame, iv: pd.Series, es: pd.DataFrame, n: int = 10) -> list:
    d = m.dropna(subset=["iv", "rv_next"]).copy()
    d["gap"] = d["iv"] - d["rv_next"]
    idx = es.index
    rows = []
    for t, r in d.nsmallest(n, "gap").iterrows():
        i = idx.get_loc(t)
        after = es["ret"].iloc[i + 1 : i + 1 + WINDOW]
        p = iv.reindex(idx).iloc[i : i + 1 + WINDOW].reset_index(drop=True)
        reached = p[p >= r["rv_next"]]
        rows.append(
            {
                "start": str(t.date()),
                "iv": r["iv"],
                "rv_past": r["rv_past"],
                "rv_next": r["rv_next"],
                "gap": r["gap"],
                "worst_day": str(after.idxmin().date()),
                "worst_day_pct": 100 * after.min(),
                "worst_day_k": int(idx.get_loc(after.idxmin()) - i),
                "k_iv_reached_rv_next": int(reached.index[0]) if len(reached) else None,
                "iv_peak": float(p.max()),
                "iv_peak_k": int(p.idxmax()),
            }
        )
    return rows


# ------------------------------------------------------------------------------------------ panel 1b: night and day
def night_and_day() -> pd.DataFrame:
    """SPY's log return split at the open: ``night`` = previous close to open (the dividend included, it leaves the
    price at the open), ``day`` = open to close."""
    p = load_etf_panel(["SPY"], start="1993-01-01")
    day = np.log(p["close"]["SPY"] / p["open"]["SPY"])
    night = np.log1p(p["ret"]["SPY"]) - day
    out = pd.DataFrame({"night": night, "day": day}).dropna()
    out["open_equals_previous_close"] = (
        p["open"]["SPY"] / p["close"]["SPY"].shift(1) - 1.0
    ).abs().reindex(out.index) < 1e-9
    return out


def variance_shares(x: pd.DataFrame) -> dict:
    n2, d2 = float((x["night"] ** 2).sum()), float((x["day"] ** 2).sum())
    cross = 2.0 * float((x["night"] * x["day"]).sum())
    total = n2 + d2 + cross
    ann = lambda v: 100.0 * np.sqrt(252.0 * v / len(x))  # noqa: E731
    return {
        "days": int(len(x)),
        "first": str(x.index.min().date()),
        "last": str(x.index.max().date()),
        "night_share": n2 / (n2 + d2),
        "day_share": d2 / (n2 + d2),
        "cross_over_total": cross / total,
        "vol_total": ann(total),
        "vol_night": ann(n2),
        "vol_day": ann(d2),
        "open_equals_previous_close_share": float(
            x["open_equals_previous_close"].mean()
        ),
    }


def between(frame, a, b):
    keep = np.ones(len(frame), bool)
    if a:
        keep &= frame.index >= a
    if b:
        keep &= frame.index <= b
    return frame[keep]


def panel_night_day(x: pd.DataFrame) -> dict:
    sets = {
        "all": x,
        "from_1996": between(x, "1996-01-01", None),
        "without_2020": without(x, ["2020-02-20..04-30"]),
        "without_2007_2010": without(x, ["2007-06..2010-12"]),
        "without_both": without(x, list(BIG)),
        **{k: between(x, *v) for k, v in PERIODS.items()},
        "2017_2021_without_2020": without(
            between(x, *PERIODS["2017_2021"]), ["2020-02-20..04-30"]
        ),
    }
    out = {k: variance_shares(v) for k, v in sets.items()}
    out["by_year"] = {int(y): variance_shares(g) for y, g in x.groupby(x.index.year)}
    return out


# --------------------------------------------------------------------------------------------- panel 3: term structure
def runs(mask: pd.Series) -> list:
    """Maximal stretches of consecutive True rows, as (first position, last position)."""
    v = mask.to_numpy().astype(int)
    edge = np.flatnonzero(np.diff(np.concatenate([[0], v, [0]])))
    return [(int(a), int(b) - 1) for a, b in zip(edge[::2], edge[1::2])]


def panel_term_structure(daily: pd.DataFrame) -> dict:
    """90 minus 30 days of the at-the-money vol. Everything here describes the state on the same days."""
    d = daily.dropna(subset=["atm_iv_30", "atm_iv_90"]).copy()
    d["slope"] = d["atm_iv_90"] - d["atm_iv_30"]
    inv = d["slope"] < 0

    def state(frame):
        flag = frame["slope"] < 0
        lengths = [b - a + 1 for a, b in runs(flag)]
        return {
            "days": int(len(frame)),
            "inverted_days": int(flag.sum()),
            "inverted_share": float(flag.mean()),
            "slope_median": float(frame["slope"].median()),
            "runs": len(lengths),
            "run_length_median": float(np.median(lengths)) if lengths else None,
            "run_length_max": int(max(lengths)) if lengths else None,
            "runs_one_or_two_sessions": int(sum(n <= 2 for n in lengths)),
            "iv30_median_inverted": float(frame.loc[flag, "atm_iv_30"].median()),
            "iv30_median_not_inverted": float(frame.loc[~flag, "atm_iv_30"].median()),
            "rv_past_median_inverted": float(frame.loc[flag, "rv_past"].median()),
            "rv_past_median_not_inverted": float(frame.loc[~flag, "rv_past"].median()),
        }

    out = {
        "all": state(d),
        "without_2020": state(without(d, ["2020-02-20..04-30"])),
        **{k: state(between(d, *v)) for k, v in PERIODS.items()},
    }
    long_runs = []
    for a, b in runs(inv):
        if b - a + 1 < 5:
            continue
        w = d.iloc[a : b + 1]
        long_runs.append(
            {
                "start": str(w.index[0].date()),
                "end": str(w.index[-1].date()),
                "sessions": int(len(w)),
                "deepest_slope": float(w["slope"].min()),
                "rv_during": 100.0 * np.sqrt(252.0 * float((w["r"] ** 2).mean())),
            }
        )
    out["runs_of_5_or_more"] = long_runs
    return out


# ------------------------------------------------------------------------------------------------------ panel 4: skew
def panel_skew(daily: pd.DataFrame) -> dict:
    """25-delta put vol over the 25-delta call vol, in points and as a share of at-the-money vol."""
    d = daily.dropna(subset=["atm_iv_30", "iv_25p_30", "iv_25c_30"]).copy()
    d["skew_pts"] = d["iv_25p_30"] - d["iv_25c_30"]
    d["skew_rel"] = d["skew_30"]
    for c in ("skew_pts", "skew_rel", "atm_iv_30"):
        d["d_" + c] = d[c].diff()

    def state(f):
        g = f.dropna(subset=["d_skew_pts", "d_atm_iv_30"])
        slope = float(np.polyfit(g["d_atm_iv_30"], g["d_skew_pts"], 1)[0])
        return {
            "days": int(len(f)),
            "atm_median": float(f["atm_iv_30"].median()),
            "skew_pts_median": float(f["skew_pts"].median()),
            "skew_rel_median": float(f["skew_rel"].median()),
            "put_over_call_share": float((f["skew_pts"] > 0).mean()),
            "corr_level_pts": float(f["skew_pts"].corr(f["atm_iv_30"])),
            "corr_level_rel": float(f["skew_rel"].corr(f["atm_iv_30"])),
            "corr_change_pts": float(g["d_skew_pts"].corr(g["d_atm_iv_30"])),
            "corr_change_rel": float(g["d_skew_rel"].corr(g["d_atm_iv_30"])),
            "skew_pts_per_1pt_atm_change": slope,
        }

    out = {
        "all": state(d),
        "without_2020": state(without(d, ["2020-02-20..04-30"])),
        **{k: state(between(d, *v)) for k, v in PERIODS.items()},
    }
    out["by_year"] = {
        int(y): {
            "days": int(len(g)),
            "atm_median": float(g["atm_iv_30"].median()),
            "skew_pts_median": float(g["skew_pts"].median()),
            "skew_rel_median": float(g["skew_rel"].median()),
        }
        for y, g in d.groupby(d.index.year)
    }
    return out


# -------------------------------------------------------------------------------------------- panel 6: business cycle
def monthly_state(
    long: pd.DataFrame, long_m: pd.DataFrame, spy_r: pd.Series
) -> pd.DataFrame:
    """One row per month from 1993: averages of the daily state, the first-session gap, spreads and inflation."""
    by = lambda s: s.groupby(s.index.to_period("M"))  # noqa: E731
    m = pd.DataFrame(
        {
            "vix": by(long["iv"]).mean(),
            "rv_past": by(long["rv_past"]).mean(),
            "vix_minus_rv_past": by(long["iv"] - long["rv_past"]).mean(),
            "rv_month": by(spy_r).apply(
                lambda r: 100.0 * np.sqrt(252.0 * float((r**2).mean()))
            ),
            "spy_return": by(spy_r).sum() * 100.0,
        }
    )
    first = long_m.copy()
    first.index = first.index.to_period("M")
    m["gap_next"] = (first["iv"] - first["rv_next"]).reindex(m.index)
    # nothing before 1993 is asked for: BAA10Y and GS10 of 1970-1992 are reserved (RES-001)
    m["baa10y"] = by(fred("BAA10Y", "1993-01-01")).mean().reindex(m.index)
    m["dgs10"] = by(fred("DGS10", "1993-01-01")).mean().reindex(m.index)
    cpi = fred("CPIAUCSL", "1992-01-01")
    cpi.index = cpi.index.to_period("M")
    cpi = cpi.reindex(pd.period_range(cpi.index.min(), cpi.index.max(), freq="M"))
    m["cpi_yoy"] = (100.0 * (cpi / cpi.shift(12) - 1.0)).reindex(m.index)
    end = lambda s: by(s.dropna()).last()  # noqa: E731
    m["vix_end"] = end(long["iv"]).reindex(m.index)
    m["baa10y_end"] = end(fred("BAA10Y", "1993-01-01")).reindex(m.index)
    m["dgs10_end"] = end(fred("DGS10", "1993-01-01")).reindex(m.index)
    return m.loc[m.index >= pd.Period("1993-02", "M")]


def panel_cycle(m: pd.DataFrame) -> dict:
    cycles = nber_cycles()
    cycles = cycles[cycles["peak"] >= m.index.min()].reset_index(drop=True)
    rec = recession_months(cycles, m.index) == 1
    episodes = []
    for _, c in cycles.iterrows():
        w = m[(m.index > c["peak"]) & (m.index <= c["trough"])]
        pre = m[(m.index > c["peak"] - 24) & (m.index <= c["peak"])]
        episodes.append(
            {
                "peak": str(c["peak"]),
                "trough": str(c["trough"]),
                "peak_announced": str(c["peak_announced"].date()),
                "trough_announced": str(c["trough_announced"].date()),
                "vix_low_24m_before": float(pre["vix"].min()),
                "vix_low_month": str(pre["vix"].idxmin()),
                "vix_at_peak": float(m.loc[c["peak"], "vix"]),
                "vix_mean_in_recession": float(w["vix"].mean()),
                "vix_max": float(w["vix"].max()),
                "vix_max_month": str(w["vix"].idxmax()),
                "vix_minus_rv_past_mean": float(w["vix_minus_rv_past"].mean()),
                "gap_next_mean": float(w["gap_next"].mean()),
                "buyer_ahead_months": int((w["gap_next"] < 0).sum()),
                "months": int(len(w)),
                "baa10y_max": float(w["baa10y"].max()),
                "cpi_yoy_at_peak": float(m.loc[c["peak"], "cpi_yoy"]),
            }
        )

    def state(f, payoff: bool):
        out = {
            "months": int(len(f)),
            "vix": float(f["vix"].mean()),
            "rv_past": float(f["rv_past"].mean()),
            "vix_minus_rv_past": float(f["vix_minus_rv_past"].mean()),
            "baa10y": float(f["baa10y"].mean()),
        }
        if (
            payoff
        ):  # only for labels nobody knew at the time (NBER dates come months later)
            g = f["gap_next"].dropna()
            out["gap_next_mean"] = float(g.mean())
            out["gap_next_median"] = float(g.median())
            out["buyer_ahead_share"] = float((g < 0).mean())
            out["gap_months"] = int(len(g))
        return out

    big = m.index.isin(pd.period_range("2007-06", "2010-12", freq="M")) | m.index.isin(
        pd.period_range("2020-02", "2020-04", freq="M")
    )
    out = {
        "episodes": episodes,
        "expansion": state(m[~rec], True),
        "recession": state(m[rec], True),
        "expansion_without_big": state(m[~rec & ~big], True),
        "recession_without_big": state(m[rec & ~big], True),
        # CPI is known at the time, so only the state of the month is split, never what the seller got afterwards
        "cpi_above_3": state(m[m["cpi_yoy"] > 3.0], False),
        "cpi_3_or_below": state(m[m["cpi_yoy"] <= 3.0], False),
    }
    around = align_on_events(m["vix"], list(cycles["peak"]), 24, 24)
    out["vix_around_peaks"] = {c: around[c].to_dict() for c in around}
    chg = pd.DataFrame(
        {
            "d_vix": m["vix_end"].diff(),
            "spy_return": m["spy_return"],
            "d_baa10y": m["baa10y_end"].diff(),
            "d_dgs10": m["dgs10_end"].diff(),
        }
    )
    X = chg[["spy_return", "d_baa10y", "d_dgs10"]]
    out["regression_monthly_change_vix"] = {
        "all": ols_nw(chg["d_vix"], X, lags=6),
        "without_big": ols_nw(
            chg["d_vix"], X, lags=6, mask=pd.Series(~big, index=m.index)
        ),
        "spy_only": ols_nw(chg["d_vix"], chg[["spy_return"]], lags=6),
    }
    out["corr_level_vix_baa10y"] = float(m["vix"].corr(m["baa10y"]))
    out["corr_level_vix_baa10y_without_big"] = float(
        m.loc[~big, "vix"].corr(m.loc[~big, "baa10y"])
    )
    return out


# ------------------------------------------------------------------------------------------- panel 7: beside Treasuries
def treasury_daily() -> pd.DataFrame:
    """IDEA-080's daily OZB implied and ZB trailing realised vol, in points, with the realised vol of the next 21 rows."""
    root = HERE.parents[2]
    path = root / TREASURY_FILE
    if (
        not path.exists()
    ):  # a git-ignored file: it lives in the main checkout, not in a worktree
        common = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=HERE,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        path = Path(common).parent / TREASURY_FILE
    t = pd.read_csv(path, parse_dates=["date"]).set_index("date").sort_index()
    t = t[(t.index <= CUT) & (t["status"] == "ok")]
    out = pd.DataFrame({"iv": 100.0 * t["iv"], "rv_past": 100.0 * t["rv21"]})
    out["rv_next"] = out["rv_past"].shift(-WINDOW)
    out["expiry_days"] = t["T_days"]
    return out


def panel_treasuries(es_m: pd.DataFrame, t: pd.DataFrame) -> dict:
    """The same monthly table for both markets, on the months both have."""
    zb = t.loc[monthly_firsts(t.dropna(subset=["iv"]).index)].copy()
    es = es_m.copy()
    for f in (es, zb):
        f["month"] = f.index.to_period("M")
        f.dropna(subset=["iv", "rv_next"], inplace=True)
    common = sorted(set(es["month"]) & set(zb["month"]))
    es = es[es["month"].isin(common)]
    zb = zb[zb["month"].isin(common)]

    def state(f):
        x = level_and_gap(f)
        gap = f["iv"] - f["rv_next"]
        x["gap_mean_over_sd"] = float(gap.mean() / gap.std())
        x["iv_over_rv_next_median"] = float((f["iv"] / f["rv_next"]).median())
        x["gap_over_iv_median"] = float((gap / f["iv"]).median())
        return x

    big = ["2020-02-20..04-30"]
    ge = (es["iv"] - es["rv_next"]).set_axis(es["month"])
    gz = (zb["iv"] - zb["rv_next"]).set_axis(zb["month"])
    both = pd.DataFrame({"es": ge, "zb": gz}).dropna()
    calm = both[~both.index.isin(pd.period_range("2020-02", "2020-04", freq="M"))]
    worst = both.nsmallest(10, "zb")
    return {
        "es": state(es),
        "zb": state(zb),
        "es_without_2020": state(without(es, big)),
        "zb_without_2020": state(without(zb, big)),
        "expiry_days_median": float(zb["expiry_days"].median()),
        "gap_corr": float(both["es"].corr(both["zb"])),
        "gap_corr_without_2020": float(calm["es"].corr(calm["zb"])),
        "both_buyer_ahead_months": int(((both["es"] < 0) & (both["zb"] < 0)).sum()),
        "es_buyer_ahead_months": int((both["es"] < 0).sum()),
        "zb_buyer_ahead_months": int((both["zb"] < 0).sum()),
        "months": int(len(both)),
        "zb_worst_ten": [
            {"month": str(k), "zb_gap": float(r["zb"]), "es_gap": float(r["es"])}
            for k, r in worst.iterrows()
        ],
        "monthly_gap": {
            str(k): {"es": float(r["es"]), "zb": float(r["zb"])}
            for k, r in both.iterrows()
        },
    }


# --------------------------------------------------------------------------------------------------------------- run
def clean(x):
    """JSON-ready: numpy scalars to Python, NaN to None, floats to four decimals."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 4)
    return x


def data_checks(es: pd.DataFrame) -> dict:
    """rv_21 of the files against ``es_realized_vol``, and version 2's implied columns against the recorded file."""
    from alpha_research.quant_data.options.features import es_realized_vol

    root = QuantDataSettings.from_env().data_lake_root
    ref = es_realized_vol()
    ref = ref[ref.index <= CUT]
    out = {}
    v1 = read_features("iv_cm").set_index("date")
    v1 = v1[v1.index <= CUT]
    v2_file = root / "features/options/iv_cm_v2/cme_es/1d/part-000.parquet"
    frames = {"v1_recorded": v1}
    if v2_file.exists():
        v2 = pd.read_parquet(v2_file).set_index("date")
        frames["v2_unmerged"] = v2[v2.index <= CUT]
    for name, f in frames.items():
        both = pd.concat([f["rv_21"], ref.rename("ref")], axis=1).dropna()
        diff = (both["rv_21"] - both["ref"]).abs()
        out[f"rv_21_{name}"] = {
            "days": int(len(both)),
            "days_differing_over_0.01pt": int((diff > 1e-4).sum()),
            "max_abs_diff_pts": 100 * float(diff.max()),
        }
    if "v2_unmerged" in frames:
        a, b = frames["v1_recorded"], frames["v2_unmerged"]
        common = a.index.intersection(b.index)
        cols = ["atm_iv_30", "atm_iv_60", "atm_iv_90", "iv_25c_30", "iv_25p_30"]
        out["implied_v1_vs_v2"] = {
            "days_v1": int(len(a)),
            "days_v2": int(len(b)),
            "days_common": int(len(common)),
            "max_abs_diff_pts": 100
            * float((a.loc[common, cols] - b.loc[common, cols]).abs().max().max()),
        }
    # the two ways of counting past RV here: this script's (on the session) and the platform's (on publication day)
    mine = 100 * realized_vol(es["level"])
    s = by_session(continuous("ES")).series
    s = s[s.index <= CUT]
    theirs = pd.Series(
        100 * ref.reindex(pd.DatetimeIndex(s["available"])).to_numpy(), index=s.index
    )
    d = (mine - theirs).abs().dropna()
    out["rv_past_session_vs_publication_day"] = {
        "days": int(len(d)),
        "max_abs_diff_pts": float(d.max()),
    }
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    es = es_daily()
    iv = es_iv()
    daily = es.join(iv)
    daily["rv_past"] = past_rv(es["r"])
    daily["rv_next"] = next_rv(es["r"])
    daily["rv_next_30d"] = next_rv_calendar(es["r"])

    have = daily.dropna(subset=["atm_iv_30"])
    firsts = monthly_firsts(have.index)
    m = have.loc[firsts].rename(columns={"atm_iv_30": "iv"})

    spy = load_etf_panel(["SPY"], start="1993-01-01")
    spy_r = np.log1p(spy["ret"]["SPY"]).dropna()
    vix = fred("VIXCLS", "1993-01-01")
    long = pd.DataFrame({"rv_past": past_rv(spy_r), "rv_next": next_rv(spy_r)})
    long["iv"] = vix.reindex(long.index)
    long_m = long.loc[monthly_firsts(long.dropna(subset=["iv"]).index)]

    panel1 = {
        "es": level_and_gap(m),
        "es_without_2020": level_and_gap(without(m, ["2020-02-20..04-30"])),
        "es_next_30_calendar_days": level_and_gap(
            m.drop(columns="rv_next").rename(columns={"rv_next_30d": "rv_next"})
        ),
        "vix_spy_1993": level_and_gap(long_m),
        "vix_spy_1993_without_2020": level_and_gap(
            without(long_m, ["2020-02-20..04-30"])
        ),
        "vix_spy_1993_without_2007_2010": level_and_gap(
            without(long_m, ["2007-06..2010-12"])
        ),
        "vix_spy_same_months_as_es": level_and_gap(
            long_m[
                long_m.index.to_period("M").isin(
                    m.dropna(subset=["rv_next"]).index.to_period("M")
                )
            ]
        ),
    }

    ev = events(es, iv.index.min())
    atm = daily["atm_iv_30"].rename("iv")
    month_rv = 100 * np.sqrt(252 * (es["r"] ** 2).resample("MS").mean())
    month_rv = month_rv[month_rv.index >= "2010-07-01"]
    iv_m = m["iv"]
    panel2 = {
        "events": event_rows(ev, atm, daily["rv_past"]),
        "average_paths": average_paths(ev, atm, daily["rv_past"]),
        "event_medians": event_medians(event_rows(ev, atm, daily["rv_past"])),
        "ar1_monthly": {
            "iv": ar1_half_life(iv_m),
            "iv_without_2020": ar1_half_life(
                without(iv_m.to_frame(), ["2020-02-20..04-30"])["iv"]
            ),
            "rv": ar1_half_life(month_rv),
            "rv_without_2020": ar1_half_life(
                month_rv[
                    ~month_rv.index.to_period("M").isin(
                        pd.period_range("2020-02", "2020-04", freq="M")
                    )
                ]
            ),
        },
        "iv_reaction": iv_reaction(es, atm),
    }

    panel5 = {
        "es": worst_months(m, atm, es),
        "vix_spy_1993": worst_months(
            long_m,
            long["iv"],
            pd.DataFrame({"ret": np.expm1(spy_r)}).reindex(long.index),
        ),
    }

    for key in ("es", "vix_spy_1993"):
        panel5[f"{key}_never_reached"] = sum(
            x["k_iv_reached_rv_next"] is None for x in panel5[key]
        )

    nd = night_and_day()
    state = monthly_state(long, long_m, spy_r)
    treasury = treasury_daily()
    panel1b = panel_night_day(nd)
    panel3 = panel_term_structure(daily)
    panel4 = panel_skew(daily)
    panel6 = panel_cycle(state)
    panel7 = panel_treasuries(m, treasury)

    meta = {
        "cutoff": str(CUT.date()),
        "calendar_differences_es": calendar_check(m.index),
        "calendar_differences_spy": calendar_check(long_m.index),
        "months_with_iv": int(len(m)),
        "es_sessions_without_iv": [
            str(d.date())
            for d in daily.index[
                (daily.index >= iv.index.min()) & daily["atm_iv_30"].isna()
            ]
        ],
        "es_sessions_without_iv_count": int(
            daily.loc[daily.index >= iv.index.min(), "atm_iv_30"].isna().sum()
        ),
        "vix_days_missing_on_spy_days": int(long["iv"].isna().sum()),
        "checks": data_checks(es),
    }
    for name, obj in (
        ("meta", meta),
        ("panel1", panel1),
        ("panel2", panel2),
        ("panel5", panel5),
        ("panel1b", panel1b),
        ("panel3", panel3),
        ("panel4", panel4),
        ("panel6", panel6),
        ("panel7", panel7),
    ):
        (OUT / f"{name}.json").write_text(json.dumps(clean(obj), indent=1))
    daily.to_csv(OUT / "es_daily.csv")
    long.loc[long["iv"].notna()].to_csv(OUT / "vix_spy_daily.csv")
    state.to_csv(OUT / "monthly_state.csv", index_label="month")
    treasury.to_csv(OUT / "ozb_daily.csv")


if __name__ == "__main__":
    main()
