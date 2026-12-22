"""IDEA-070 EDA: the standard panels (P1, P4, P8) and the descriptive survey for the page.

2026-12-23: researcher session rf-team-g160-bond-state (G270). Descriptive only, to 2025-09-30: nothing here pairs
the gate or the rank with a later return (the two looks are in run_looks.py). The autocorrelation of the spread is
not computed (amendment item 5). Writes survey_results.json.
Usage (repo root): python knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate/survey.py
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
from knowledge.shared.eda.panels import cusum, redundancy_ts, trailing_beta
from knowledge.shared.eda.stats import mean_nw, ols_hac

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea070_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
spread = checks.spread

GROUPS = {
    "美国风格": spread.US_STYLE,
    "美国板块": spread.US_SECTOR,
    "美国行业": spread.US_INDUSTRY,
    "国家和地区": spread.COUNTRY,
    "全球主题": spread.THEMES,
}
# the months the plan names for "with and without"
EPISODES = {
    "2008-09（雷曼）": ["2008-09"],
    "2009-03 至 05（熊市反弹）": ["2009-03", "2009-04", "2009-05"],
    "2020-03（疫情下跌）": ["2020-03"],
    "2020-11（疫苗消息后轮动）": ["2020-11"],
}


def _f(x) -> float | None:
    return None if x is None or not np.isfinite(x) else round(float(x), 6)


def _share(flag: pd.Series) -> dict:
    return {"share": _f(flag.mean()), "n": int(len(flag))}


def _series(s: pd.Series) -> dict:
    s = s.dropna()
    return {"date": [str(d.date()) for d in s.index], "value": [_f(v) for v in s]}


def panel_p1(ctx) -> dict:
    ret, vol = ctx.ret, ctx.volume
    first = {c: ret[c].first_valid_index() for c in ret.columns}
    return {
        "funds": int(ret.shape[1]),
        "first_session": str(ret.index[0].date()),
        "last_session": str(ret.index[-1].date()),
        "duplicate_sessions": int(ret.index.duplicated().sum()),
        "missing_returns_after_first": int(
            sum(ret[c].loc[first[c] :].isna().sum() for c in ret.columns)
        ),
        "missing_volume_after_first": int(
            sum(vol[c].loc[first[c] :].isna().sum() for c in vol.columns)
        ),
        "zero_volume_rows": int((vol == 0).sum().sum()),
        "month_ends": int(len(ctx.tab)),
        "names_first": int(ctx.tab.n.iloc[0]),
        "names_last": int(ctx.tab.n.iloc[-1]),
        "months_under_40_names": int((ctx.tab.n < 40).sum()),
        "thirds_first": int(ctx.tab.k.iloc[0]),
        "thirds_last": int(ctx.tab.k.iloc[-1]),
    }


def market(ctx) -> dict:
    """Is a losing month of winners minus losers just the market going against its past year? (same month)"""
    d = pd.DataFrame(
        {
            "F": ctx.tab.F,
            "off": ctx.tab.G == 0,
            "spy": ctx.mkt.spy_month,
            "up": ctx.mkt.spy_year > 0,
            "month_up": ctx.mkt.spy_month > 0,
        }
    )
    cells = {}
    for up, a in ((True, "过去一年涨"), (False, "过去一年跌")):
        for mup, b in ((True, "当月涨"), (False, "当月跌")):
            g = d[(d.up == up) & (d.month_up == mup)]
            cells[f"{a}·{b}"] = {
                "months": int(len(g)),
                "off": int(g.off.sum()),
                "off_share": _f(g.off.mean()),
            }
    fits = {}
    fitted = pd.Series(np.nan, index=d.index)
    for up, key in ((True, "up"), (False, "down")):
        g = d[d.up == up]
        X = np.column_stack([np.ones(len(g)), g.spy.to_numpy()])
        fit = ols_hac(g.F.to_numpy(), X, lags=1)
        a, b = fit["beta"]
        fitted.loc[g.index] = a + b * g.spy
        resid = g.F - fitted.loc[g.index]
        fits[key] = {
            "months": int(len(g)),
            "alpha": _f(a),
            "beta": _f(b),
            "beta_se": _f(fit["se"][1]),
            "r2": _f(1 - (resid**2).sum() / ((g.F - g.F.mean()) ** 2).sum()),
        }
    # the plainest rule: off when SPY's month went against the sign of its past year
    against = d.month_up != d.up
    slope = d.up.map({True: fits["up"]["beta"], False: fits["down"]["beta"]})
    without_market = d.F - slope * d.spy
    return {
        "cells": cells,
        "fits": fits,
        "off_share": _f(d.off.mean()),
        "rule_accuracy": _f((against == d.off).mean()),
        "always_on_accuracy": _f((~d.off).mean()),
        "rule_off_share_of_off": _f(against[d.off].mean()),
        "rule_off_share_of_on": _f(against[~d.off].mean()),
        "r2_all": _f(1 - ((d.F - fitted) ** 2).sum() / ((d.F - d.F.mean()) ** 2).sum()),
        "off_still_negative_after_market": _f((without_market[d.off] < 0).mean()),
        "off_after_up_year": _share(d.off[d.up]),
        "off_after_down_year": _share(d.off[~d.up]),
        "points": {
            "x": [_f(v) for v in d.spy],
            "y": [_f(v) for v in d.F],
            "up": [bool(v) for v in d.up],
            "month": [str(m.date()) for m in d.index],
        },
    }


def betas(ctx) -> dict:
    """Median 252-session beta to SPY of the names in each third, at the date the thirds are formed."""
    b = trailing_beta(ctx.ret, ctx.ret["SPY"], 252)
    ends = spread.month_ends(ctx.tr.index)
    prev = pd.Series(ends[:-1], index=ends[1:])
    rows = []
    for m, (top, bottom) in ctx.members.items():
        at = b.loc[prev[m]]
        rows.append(
            (
                m,
                at[top].median(),
                at[bottom].median(),
                bool(ctx.mkt.spy_year[m] > 0),
            )
        )
    t = pd.DataFrame(rows, columns=["m", "top", "bottom", "up"]).dropna()
    out = {}
    for up, key in ((True, "up"), (False, "down")):
        g = t[t.up == up]
        out[key] = {
            "months": int(len(g)),
            "top_beta": _f(g.top.mean()),
            "bottom_beta": _f(g.bottom.mean()),
            "top_higher_share": _f((g.top > g.bottom).mean()),
        }
    return out


def dist(ctx) -> dict:
    f = ctx.tab.F
    base = {
        "months": int(len(f)),
        "mean": _f(f.mean()),
        "median": _f(f.median()),
        "sd": _f(f.std()),
        "skew": _f(f.skew()),
        "excess_kurt": _f(f.kurt()),
        "share_negative": _f((f < 0).mean()),
    }
    ym = f.index.strftime("%Y-%m")
    without = {}
    allnames = [m for v in EPISODES.values() for m in v]
    for name, months in list(EPISODES.items()) + [("以上全部", allnames)]:
        g = f[~ym.isin(months)]
        without[name] = {
            "months_out": int(len(f) - len(g)),
            "mean": _f(g.mean()),
            "sd": _f(g.std()),
            "skew": _f(g.skew()),
            "share_negative": _f((g < 0).mean()),
            "sum_out": _f(f[ym.isin(months)].sum()),
        }
    worst = [
        {
            "month": str(m.date())[:7],
            "F": _f(v),
            "top": _f(ctx.tab.top[m]),
            "bottom": _f(ctx.tab.bottom[m]),
            "spy": _f(ctx.mkt.spy_month[m]),
            "spy_year": _f(ctx.mkt.spy_year[m]),
        }
        for m, v in f.sort_values().head(10).items()
    ]
    return {"base": base, "without": without, "worst": worst, "F": _series(f)}


def recessions(ctx) -> dict:
    cycles = yaml.safe_load(
        (
            Path(checks.__file__).parents[2] / "shared" / "eda" / "nber_cycles.yaml"
        ).read_text()
    )
    months = ctx.tab.index.to_period("M")
    inside = pd.Series(False, index=ctx.tab.index)
    spans = []
    for c in cycles["recessions"]:
        lo = pd.Period(str(c["peak"]), "M") + 1
        hi = pd.Period(str(c["trough"]), "M")
        hit = (months >= lo) & (months <= hi)
        inside |= hit
        if hit.any():
            spans.append([str(lo.start_time.date()), str(hi.end_time.date())])
    off = ctx.tab.G == 0
    return {
        "spans": spans,
        "inside": _share(off[inside]),
        "outside": _share(off[~inside]),
    }


def runs_vs_coin(ctx) -> dict:
    off = ctx.tab.G == 0
    lengths = spread.runs(off)
    p = float(off.mean())
    n_runs = len(lengths)
    ks = range(1, max(lengths) + 1)
    return {
        "off_share": _f(p),
        "runs": n_runs,
        "mean": _f(np.mean(lengths)),
        "coin_mean": _f(1 / (1 - p)),
        "longest": int(max(lengths)),
        "observed": [int(sum(1 for x in lengths if x == k)) for k in ks],
        "coin": [_f(n_runs * (1 - p) * p ** (k - 1)) for k in ks],
        "changes_per_month": _f(checks.changes(ctx.tab.G).mean()),
        "coin_changes": _f(2 * p * (1 - p)),
    }


def overlap(ctx) -> dict:
    off = (ctx.tab.G == 0).astype(float)
    states = {
        "大盘当月拐弯（和此前 63 天方向相反）": checks.turn(ctx.mkt),
        "大盘当月逆着过去一年走": ((ctx.mkt.spy_month > 0) != (ctx.mkt.spy_year > 0)).astype(
            float
        ),
        "大盘当月下跌": (ctx.mkt.spy_month < 0).astype(float),
        "熊市状态（SPY 两年回报为负）": (ctx.mkt.spy_2y < 0).astype(float),
        "高波动（VIX 高于 25）": ctx.reg.high_vol.astype(float),
    }
    rows = {}
    for name, s in states.items():
        rows[name] = {
            "share_all": _f(s.mean()),
            "share_off": _f(s[off > 0.5].mean()),
            "share_on": _f(s[off <= 0.5].mean()),
            "phi": _f(np.corrcoef(off, s)[0, 1]),
        }
    r = redundancy_ts(off, states)
    return {"rows": rows, "r2_all": _f(r.attrs.get("r2_all", float("nan")))}


def winners(ctx) -> dict:
    off = ctx.tab.G == 0
    count = {k: {True: 0, False: 0} for k in GROUPS}
    total = {True: 0, False: 0}
    names = {True: pd.Series(dtype=float), False: pd.Series(dtype=float)}
    for m, (top, _) in ctx.members.items():
        state = bool(off[m])
        total[state] += len(top)
        for g, members in GROUPS.items():
            count[g][state] += len(set(top) & set(members))
        names[state] = names[state].add(pd.Series(1.0, index=top), fill_value=0)
    univ = {g: len(v) / len(spread.UNIVERSE) for g, v in GROUPS.items()}
    n_months = {True: int(off.sum()), False: int((~off).sum())}
    kept = []
    prev = None
    for _, (top, _) in ctx.members.items():
        if prev is not None:
            kept.append(len(set(top) & prev) / len(top))
        prev = set(top)
    return {
        "groups": {
            g: {
                "off": _f(count[g][True] / total[True]),
                "on": _f(count[g][False] / total[False]),
                "universe": _f(univ[g]),
            }
            for g in GROUPS
        },
        "top_names": {
            ("off" if state else "on"): [
                [t, _f(v / n_months[state])]
                for t, v in names[state].sort_values(ascending=False).head(8).items()
            ]
            for state in (True, False)
        },
        "top_third_kept_next_month": _f(np.mean(kept)),
    }


def volume(ctx) -> dict:
    usd = (ctx.close * ctx.volume).rolling(21, min_periods=15).mean()
    ends = spread.month_ends(ctx.tr.index)
    at = usd.loc[ends]
    own = at / at.shift(1).rolling(12, min_periods=12).mean() - 1
    off = ctx.tab.G == 0
    med = pd.DataFrame(
        {
            "top": {m: own.loc[m, t].median() for m, (t, _) in ctx.members.items()},
            "bottom": {m: own.loc[m, b].median() for m, (_, b) in ctx.members.items()},
        }
    ).dropna()
    med["gap"] = med.top - med.bottom
    by = {
        k: checks.by_state(med[k], off.reindex(med.index), lags=12)
        for k in ("top", "bottom", "gap")
    }
    r = ctx.usd.ratio
    spy_top = pd.Series({m: "SPY" in t for m, (t, _) in ctx.members.items()})
    spy_bottom = pd.Series({m: "SPY" in b for m, (_, b) in ctx.members.items()})
    return {
        "row": {
            "ratio_q10": _f(r.quantile(0.1)),
            "ratio_median": _f(r.median()),
            "ratio_q90": _f(r.quantile(0.9)),
            "rel_median_off": _f(ctx.usd.rel[off].median()),
            "rel_median_on": _f(ctx.usd.rel[~off].median()),
            "ratio_median_spy_top": _f(r[spy_top].median()),
            "ratio_median_spy_bottom": _f(r[spy_bottom].median()),
            "months_spy_top": int(spy_top.sum()),
            "months_spy_bottom": int(spy_bottom.sum()),
        },
        "per_name_median": by,
        "series": _series(r),
    }


def macro(ctx) -> dict:
    off = ctx.tab.G == 0
    cpi = load_fred(["CPIAUCSL"], on=ctx.tr.index)["CPIAUCSL"]
    hot = (cpi / cpi.shift(252) - 1).reindex(ctx.tab.index) > 0.03
    states = {
        "CPI 同比高于 3%": hot,
        "加息周期（联邦基金利率 126 天升超 0.75 点）": ctx.reg.hiking_cycle > 0.5,
        "十年期收益率 63 天升超 0.5 点": ctx.reg.rates_rising > 0.5,
        "熊市（SPY 低于 252 日高点超 20%）": ctx.reg.equity_bear > 0.5,
        "高波动（VIX>25）": ctx.reg.high_vol > 0.5,
        "低波动（VIX<15）": ctx.reg.low_vol > 0.5,
        "VIX 急升": ctx.reg.vol_spike > 0.5,
        "2021 年以后": ctx.reg.post_2021 > 0.5,
    }
    rows = {}
    for name, s in states.items():
        s = s.astype(bool)
        rows[name] = {"inside": _share(off[s]), "outside": _share(off[~s])}
    return {"rows": rows, "base": _share(off)}


def time_panel(ctx) -> dict:
    off = (ctx.tab.G == 0).astype(float)
    c = cusum(off)
    rows = []
    for _, e in load_events().iterrows():
        d = pd.Timestamp(e["date"])
        at = ctx.tab.loc[d:]
        if len(at) and (at.index[0] - d).days <= 35:
            m = at.index[0]
            pos = ctx.tab.index.get_loc(m)
            rows.append(
                {
                    "event": e["name"],
                    "month_end": str(m.date()),
                    "F": _f(at.F.iloc[0]),
                    "gate": "开" if at.G.iloc[0] == 1 else "关",
                    "next_gate": ("开" if ctx.tab.G.iloc[pos + 1] == 1 else "关")
                    if pos + 1 < len(ctx.tab)
                    else "—",
                }
            )
    return {
        "off_12m": _series(off.rolling(12, min_periods=12).mean()),
        "cusum": {
            k: str(v) if k == "argmax" else _f(v) for k, v in c.items() if k != "path"
        },
        "events": rows,
    }


def spread_mean(ctx) -> dict:
    """The plain average of the gate's input over months (same-month description, no state)."""
    f = ctx.tab.F
    m = mean_nw(f, lags=1)
    train = mean_nw(f.loc[:"2021-12-31"], lags=1)
    return {
        "mean": _f(m["mean"]),
        "t": _f(m["mean"] / m["se"]),
        "train_mean": _f(train["mean"]),
        "train_t": _f(train["mean"] / train["se"]),
    }


if __name__ == "__main__":
    ctx = checks.build_context()
    out = {
        "p1": panel_p1(ctx),
        "market": market(ctx),
        "betas": betas(ctx),
        "dist": dist(ctx),
        "spread_mean": spread_mean(ctx),
        "recessions": recessions(ctx),
        "runs": runs_vs_coin(ctx),
        "overlap": overlap(ctx),
        "winners": winners(ctx),
        "volume": volume(ctx),
        "macro": macro(ctx),
        "time": time_panel(ctx),
    }
    (HERE / "survey_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    )
    skip = {"points", "F", "spans", "events", "off_12m"}

    def show(k, v, pre=""):
        if isinstance(v, dict):
            print(pre + k)
            for a, b in v.items():
                if a not in skip:
                    show(a, b, pre + "  ")
        else:
            print(f"{pre}{k}: {v}")

    for k, v in out.items():
        show(k, v)
