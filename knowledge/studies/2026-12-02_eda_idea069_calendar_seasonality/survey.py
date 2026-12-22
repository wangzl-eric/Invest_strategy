"""IDEA-069 EDA: the standard panels (P1, P4, P5, P8) and the descriptive survey for the page.

2026-12-22: researcher session rf-team-g160-bond-state (G269). Descriptive only, to 2025-09-30: the score is never
paired with a later return here (the two looks are in run_looks.py). Writes survey_results.json.
Usage (repo root): python knowledge/studies/2026-12-02_eda_idea069_calendar_seasonality/survey.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from knowledge.shared.eda.data import load_fred
from knowledge.shared.eda.events import load_events
from knowledge.shared.eda.panels import cusum, rank_persistence, redundancy

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea069_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
season = checks.season

GROUPS = {
    "全部": season.UNIVERSE,
    "美国基金": season.US,
    "国家和地区基金": season.COUNTRY,
    "全球主题基金": season.THEMES,
}
YEARS = (5, 6, 8, 10, 12, 15, 17, 20)


def _f(x) -> float:
    return None if x is None or not np.isfinite(x) else round(float(x), 6)


def _series(s: pd.Series) -> dict:
    s = s.dropna()
    return {"date": [str(d.date()) for d in s.index], "value": [_f(v) for v in s]}


def panel_p1(ctx) -> dict:
    ret, z = ctx.ret, ctx.s["Z"]
    first = {c: ret[c].first_valid_index() for c in ret.columns}
    used = season.years_used(ctx.tr).loc[ctx.ends].where(z.notna())
    sz, sp = (
        ctx.s["Zb"].std(axis=1),
        (ctx.s["early"].std(axis=1) + ctx.s["late"].std(axis=1)) / 2,
    )
    d = pd.DatetimeIndex([ctx.tr.index[-1]])
    drift = {}
    for k in (1, 5, 10, 20):
        pos = len(ctx.tr.index) - 1
        gaps = [
            (
                ctx.tr.index[i - k * season.YEAR]
                - (ctx.tr.index[i] - pd.DateOffset(years=k))
            ).days
            for i in range(k * season.YEAR, pos + 1)
        ]
        drift[str(k)] = {
            "median_days": _f(np.median(gaps)),
            "p95_abs_days": _f(np.quantile(np.abs(gaps), 0.95)),
        }
    return {
        "funds": int(ret.shape[1]),
        "first_session": str(ret.index[0].date()),
        "last_session": str(d[0].date()),
        "duplicate_sessions": int(ret.index.duplicated().sum()),
        "missing_returns_after_first": int(
            sum(ret[c].loc[first[c] :].isna().sum() for c in ret.columns)
        ),
        "month_ends": len(ctx.ends),
        "names_first": int(z.notna().sum(axis=1).iloc[0]),
        "names_last": int(z.notna().sum(axis=1).iloc[-1]),
        "years_median_first": _f(used.iloc[0].median()),
        "years_median_last": _f(used.iloc[-1].median()),
        "names_by_month_end": _series(z.notna().sum(axis=1).astype(float)),
        "spread": {
            "score_median": _f(sz.median()),
            "placebo_median": _f(sp.median()),
            "score_acf1": _f(sz.autocorr(1)),
            "score_acf12": _f(sz.autocorr(12)),
            "placebo_acf1": _f(sp.autocorr(1)),
            "score_q10": _f(sz.quantile(0.1)),
            "score_q90": _f(sz.quantile(0.9)),
        },
        "drift_days": drift,
        "monthly_sd_median": _f(np.log(ctx.tr).diff(season.WIN).std().median()),
    }


def panel_time(ctx) -> dict:
    r = season.spread_ratio(ctx.s).ratio
    c = cusum(r)
    events = load_events()
    rows = []
    for _, e in events.iterrows():
        d = pd.Timestamp(e["date"])
        at = r.loc[d:]
        if len(at) and (at.index[0] - d).days <= 35:
            rows.append(
                {
                    "event": e["name"],
                    "month_end": str(at.index[0].date()),
                    "ratio": _f(at.iloc[0]),
                }
            )
    return {
        "ratio_12m_median": _series(r.rolling(12, min_periods=12).median()),
        "cusum": {
            k: str(v) if k == "argmax" else _f(v) for k, v in c.items() if k != "path"
        },
        "events": rows,
    }


def panel_years(ctx) -> dict:
    out = {}
    for n in YEARS:
        z = season.score(ctx.tr, n).loc[ctx.ends].where(ctx.s["Zb"].notna())
        a = (
            season.placebo(ctx.tr, -season.OFFSET, n)
            .loc[ctx.ends]
            .where(ctx.s["Zb"].notna())
        )
        b = (
            season.placebo(ctx.tr, season.OFFSET, n)
            .loc[ctx.ends]
            .where(ctx.s["Zb"].notna())
        )
        out[str(n)] = {
            "score": _f(z.std(axis=1).median()),
            "placebo": _f(((a.std(axis=1) + b.std(axis=1)) / 2).median()),
        }
    return out


def _yardsticks(ctx) -> dict:
    """A fund's 21-session noise two ways: measured on 21-session returns, or daily volatility times sqrt(21)."""
    logp = np.log(ctx.tr)
    return {
        "monthly": logp.diff(season.WIN)
        .expanding(min_periods=season.YEAR)
        .std()
        .loc[ctx.ends],
        "daily_scaled": logp.diff()
        .expanding(min_periods=season.YEAR)
        .std()
        .loc[ctx.ends]
        * np.sqrt(season.WIN),
    }


def panel_noise(ctx) -> dict:
    used = season.years_used(ctx.tr).loc[ctx.ends].where(ctx.s["Z"].notna())
    unit = {k: v / np.sqrt(used) for k, v in _yardsticks(ctx).items()}
    out = {}
    for k, u in unit.items():
        real = (ctx.s["Zb"] / u) ** 2
        fake = ((ctx.s["early"] / u) ** 2 + (ctx.s["late"] / u) ** 2) / 2
        out[k] = {
            g: {
                "score": _f(real[n].stack().mean()),
                "placebo": _f(fake[n].stack().mean()),
            }
            for g, n in GROUPS.items()
        }
    u2 = (ctx.s["Z"] / unit["monthly"]) ** 2
    stacked = pd.DataFrame({"u2": u2.stack(), "years": used.stack()}).dropna()
    bins = {"5-9 年": (5, 9), "10-14 年": (10, 14), "15-19 年": (15, 19), "20 年": (20, 20)}
    out["by_years"] = {
        k: _f(stacked.u2[(stacked.years >= a) & (stacked.years <= b)].mean())
        for k, (a, b) in bins.items()
    }
    return out


def panel_map(ctx) -> dict:
    """The score itself, fund × coming calendar month, at the last twelve month-ends; and without one decade."""
    last = ctx.ends[-12:]
    used = season.years_used(ctx.tr).loc[last]
    unit = _yardsticks(ctx)["monthly"].loc[last] / np.sqrt(used)
    full = season.score(ctx.tr).loc[last]
    recent = season.score(ctx.tr, 10).loc[last]
    older = season.placebo(ctx.tr, 0, season.KMAX, 11).loc[last]
    z = full / unit
    fake = pd.concat(
        [
            (season.placebo(ctx.tr, o).loc[last] / unit).stack()
            for o in (-season.OFFSET, season.OFFSET)
        ]
    )
    coming = [int((d.month % 12) + 1) for d in last]
    order = np.argsort(coming)
    have20 = used.min(axis=0) >= season.KMAX
    cols = [c for c in ctx.tr.columns if have20[c]]

    def corr(other):
        d = pd.concat([full[cols].stack(), other[cols].stack()], axis=1).dropna()
        return _f(d.iloc[:, 0].corr(d.iloc[:, 1]))

    cells = z.stack().dropna()
    return {
        "months": [coming[i] for i in order],
        "z": {c: [_f(z[c].iloc[i]) for i in order] for c in ctx.tr.columns},
        "cells": int(len(cells)),
        "share_beyond_2": _f((cells.abs() > 2).mean()),
        "share_beyond_2_placebo": _f((fake.dropna().abs() > 2).mean()),
        "funds_with_20_years": len(cols),
        "corr_full_vs_recent_ten": corr(recent),
        "corr_full_vs_older_ten": corr(older),
        "corr_expected_from_overlap": _f(np.sqrt(0.5)),
    }


def panel_month_p(ctx) -> dict:
    p = checks.month_effects(ctx.ret)
    hist = np.histogram(p, bins=np.arange(0, 1.0001, 0.05))[0]
    return {
        "p": {k: _f(v) for k, v in p.sort_values().items()},
        "hist": [int(x) for x in hist],
        "below_005": int((p < 0.05).sum()),
        "below_010": int((p < 0.10).sum()),
        "expected_005": _f(0.05 * len(p)),
        "median_p": _f(p.median()),
    }


def panel_calendar(ctx) -> dict:
    """By calendar month, all funds to 2025-09-30: payouts, realised volatility and dollar volume."""
    by = ctx.ret.index.to_period("M")
    price = ctx.close.pct_change(fill_method=None)
    gap = (ctx.ret - price).where(
        (ctx.ret - price).abs() < 0.2
    )  # a split is not a payout
    paid = gap.groupby(by).sum(min_count=10)
    vol = ctx.ret.groupby(by).std() * np.sqrt(252)
    dollars = (ctx.close * ctx.volume).groupby(by).mean()
    out = {}
    for label, names in GROUPS.items():
        names = list(names)
        year = paid.index.year
        rel = {}
        for key, m in (("vol", vol[names]), ("dollar_volume", dollars[names])):
            r = m / m.groupby(year).transform("mean").where(
                m.groupby(year).transform("count") >= 12
            )
            rel[key] = [
                _f(r[r.index.month == k].stack().median()) for k in range(1, 13)
            ]
            # The ratio is skewed: its median over all months is below 1, so a month's median is read against it.
            rel[f"{key}_all_months_median"] = _f(r.stack().median())
            avg = r.mean(axis=1).dropna()  # the average fund, one value per month
            g = avg.groupby(avg.index.month)
            rel[f"{key}_mean"] = [_f(v) for v in g.mean()]
            rel[f"{key}_mean_se"] = [_f(v) for v in g.std() / np.sqrt(g.size())]
            rel[f"{key}_years"] = int(g.size().max())
            if key == "vol":
                rank = avg.groupby(avg.index.year).rank(ascending=False)
                rel["august_high_years"] = [
                    {"year": int(p.year), "ratio": _f(v), "rank_in_year": int(rank[p])}
                    for p, v in avg[avg.index.month == 8].items()
                    if v >= 1.2
                ]
        rel["payout_bp"] = [
            _f(paid[names][paid.index.month == k].stack().mean() * 1e4)
            for k in range(1, 13)
        ]
        out[label] = rel
    # A young fund's trading still grows, so its December is large against its own year: split by full years of life.
    year = dollars.index.year
    share = dollars / dollars.groupby(year).transform("mean").where(
        dollars.groupby(year).transform("count") >= 12
    )
    lived = share.notna().groupby(year).max().astype(int).cumsum()
    age = lived.reindex(year).set_axis(share.index)
    december = share[share.index.month == 12]
    out["全部"]["december_dollar_volume_by_age"] = [
        {"from": lo, "to": hi, "mean": _f(x.mean()), "n": int(len(x))}
        for lo, hi in ((1, 1), (2, 3), (4, 8), (9, 99))
        for x in [
            december.where(age.loc[december.index].isin(range(lo, hi + 1)))
            .stack()
            .dropna()
        ]
    ]
    mature = share.where(age > 8)
    out["全部"]["dollar_volume_mean_mature"] = [
        _f(mature[mature.index.month == k].stack().dropna().mean())
        for k in range(1, 13)
    ]
    return out


def _by_name(table: pd.DataFrame) -> pd.Series:
    t = (
        table
        if "characteristic" in table.columns
        else table.rename_axis("characteristic").reset_index()
    )
    return t.set_index("characteristic")["mean_rank_corr"]


def panel_traits(ctx) -> dict:
    z = ctx.s["Z"]
    mom = (ctx.tr.shift(21) / ctx.tr.shift(252) - 1).loc[ctx.ends]
    iv = (1 / ctx.ret.rolling(63, min_periods=50).std()).loc[ctx.ends]
    spy = ctx.ret["SPY"]
    beta = (
        ctx.ret.rolling(252, min_periods=200)
        .cov(spy)
        .div(spy.rolling(252, min_periods=200).var(), axis=0)
    )
    beta = beta.loc[ctx.ends]
    traits = {"12-1 动量": mom, "对 SPY 的 beta": beta, "波动率倒数": iv}
    rows = {}
    for label, names in GROUPS.items():
        names = list(names)
        rows[label] = {}
        for k, x in traits.items():
            a, b = z[names], x[names]
            both = a.notna() & b.notna()
            c = a.where(both).rank(axis=1).corrwith(b.where(both).rank(axis=1), axis=1)
            rows[label][k] = _f(c[both.sum(axis=1) >= 5].mean())
    red = redundancy(z, traits)
    pers = rank_persistence(z, lags=(1, 12))
    return {
        "by_group": rows,
        "redundancy": {str(k): _f(v) for k, v in _by_name(red["table"]).items()},
        "residual_share": _f(red["residual_share_mean"]),
        "persistence": json.loads(pers.to_json()),
    }


def panel_macro(ctx) -> dict:
    ends = ctx.ends
    r = season.spread_ratio(ctx.s).ratio
    used = season.years_used(ctx.tr).loc[ctx.ends]
    u2 = ((ctx.s["Z"] / (_yardsticks(ctx)["monthly"] / np.sqrt(used))) ** 2).mean(
        axis=1
    )
    cycles = yaml.safe_load(
        (
            Path(checks.__file__).parents[2] / "shared" / "eda" / "nber_cycles.yaml"
        ).read_text()
    )
    rec = pd.Series(0.0, index=ends)
    for c in cycles["recessions"]:
        lo = pd.Period(str(c["peak"]), "M") + 1
        hi = pd.Period(str(c["trough"]), "M")
        rec[(ends.to_period("M") >= lo) & (ends.to_period("M") <= hi)] = 1.0
    cpi = load_fred(["CPIAUCSL"], on=ctx.tr.index)["CPIAUCSL"]
    hot = (cpi / cpi.shift(252) - 1 > 0.03).astype(float).loc[ends]
    rv = (
        (ctx.ret["SPY"].rolling(63).std() * np.sqrt(252) > 0.20).astype(float).loc[ends]
    )
    states = {
        "NBER 衰退": rec,
        "通胀高于 3%": hot,
        "SPY 波动高于 20%": rv,
        "熊市（SPY 离一年内高点超过 20%）": ctx.reg["equity_bear"],
        "高波动（VIX 高于 25）": ctx.reg["high_vol"],
    }
    later = checks.later_over_score(ctx)
    out = {}
    for label, s in states.items():
        a = checks.inside_outside(r, s)
        b = checks.inside_outside(later, s)
        u_in, u_out = (
            u2[s.reindex(u2.index) > 0.5].mean(),
            u2[s.reindex(u2.index) <= 0.5].mean(),
        )
        out[label] = {
            "months_inside": a["months_inside"],
            "ratio_inside": _f(a["inside"]),
            "ratio_outside": _f(a["outside"]),
            "noise2_inside": _f(u_in),
            "noise2_outside": _f(u_out),
            "later_over_score_inside": _f(b["inside"]),
            "later_over_score_outside": _f(b["outside"]),
        }
    return out


if __name__ == "__main__":
    ctx = checks.build_context()
    out = {
        "p1": panel_p1(ctx),
        "time": panel_time(ctx),
        "years": panel_years(ctx),
        "noise": panel_noise(ctx),
        "map": panel_map(ctx),
        "month_p": panel_month_p(ctx),
        "calendar": panel_calendar(ctx),
        "traits": panel_traits(ctx),
        "macro": panel_macro(ctx),
    }
    (HERE / "survey_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    )
    p1, mp = out["p1"], out["map"]
    print({k: v for k, v in p1.items() if k not in ("names_by_month_end",)})
    print("noise", out["noise"])
    print("years", out["years"])
    print("map", {k: v for k, v in mp.items() if k not in ("z", "months")})
    print("month_p", {k: v for k, v in out["month_p"].items() if k not in ("p",)})
    print("cusum", out["time"]["cusum"])
