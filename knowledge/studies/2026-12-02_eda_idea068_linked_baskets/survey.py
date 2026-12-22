"""IDEA-068 EDA: the descriptive part (panels P1-P5, P8 and amendment item 7). Same-time descriptions only.

2026-12-22: researcher session rf-team-g160-bond-state (G266). Lake only, cut at 2025-09-30. No table here sorts
or regresses a fund's later return on something known before: each number is read at, or over, the same sessions.
``python survey.py`` writes survey_results.json (summary numbers; no VIX value day by day).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from knowledge.shared.eda.data import load_fred
from knowledge.shared.eda.panels import (
    exceedance_corr,
    rank_persistence,
    redundancy,
    tail_beta,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_spec = importlib.util.spec_from_file_location("idea068_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
linked = checks.linked

KS = [1, 2, 3, 5, 10, 21]
PERIODS = {
    "2001-2025": ("2001-02-01", "2025-09-30"),
    "2001-2007": ("2001-02-01", "2007-12-31"),
    "2008-2012": ("2008-01-01", "2012-12-31"),
    "2013-2019": ("2013-01-01", "2019-12-31"),
    "2020-2025": ("2020-01-01", "2025-09-30"),
}


def _mean(x) -> float:
    return float(np.nanmean(x)) if np.isfinite(x).any() else float("nan")


def ex_ante_linked(m) -> pd.DataFrame:
    """Daily mean return of each name's linked set, the set chosen at the previous month-end."""
    cols = list(m.ret.columns)
    arr = m.ret.to_numpy(dtype=float)
    out = np.full_like(arr, np.nan)
    ends = sorted(m.links)
    for i, t in enumerate(ends):
        a = m.ret.index.get_loc(t) + 1
        b = m.ret.index.get_loc(ends[i + 1]) + 1 if i + 1 < len(ends) else len(arr)
        out[a:b] = linked.linked_mean(arr[a:b], cols, m.links[t])
    return pd.DataFrame(out, index=m.ret.index, columns=cols)


def curve(m, lr: pd.DataFrame) -> pd.DataFrame:
    """Correlation of a fund with its linked set over the same k sessions, by group and period."""
    rows = []
    for period, (a, b) in PERIODS.items():
        own, other = m.ret.loc[a:b].to_numpy(float), lr.loc[a:b].to_numpy(float)
        for k in KS:
            r = linked.corr_cols(
                linked.blocks(own, k), linked.blocks(other, k), max(20, 200 // k)
            )
            r = pd.Series(r, index=m.ret.columns)
            for group, names in linked.SPLIT.items():
                rows.append(
                    {
                        "period": period,
                        "k": k,
                        "group": group,
                        "corr": _mean(r[names].to_numpy()),
                    }
                )
    return pd.DataFrame(rows)


def link_map(m) -> dict:
    group_of = {n: g for g, names in linked.GROUPS.items() for n in names}
    dates = sorted(m.links)
    pair = pd.DataFrame(0.0, index=list(linked.GROUPS), columns=list(linked.GROUPS))
    hubs = pd.Series(0.0, index=m.ret.columns)
    for t in dates:
        for name, members in m.links[t].items():
            for other in members:
                pair.loc[group_of[name], group_of[other]] += 1
                hubs[other] += 1
    survive = {lag: checks.kept(m.links, lag) for lag in (1, 3, 6, 12, 24, 60)}
    by_group = {
        g: {
            "kept_1m": checks.kept(m.links, 1, names),
            "kept_12m": checks.kept(m.links, 12, names),
        }
        for g, names in linked.GROUPS.items()
    }
    last = {n: m.links[dates[-1]].get(n, []) for n in m.ret.columns}
    return {
        "share": pair.div(pair.sum(axis=1), axis=0),
        "hubs": (hubs / len(dates)).sort_values(ascending=False),
        "survive": survive,
        "by_group": by_group,
        "last": last,
    }


def monthly(m) -> pd.DataFrame:
    """Month × name total returns, months from 2001."""
    lr = np.log1p(m.ret)
    out = np.expm1(lr.groupby(lr.index.to_period("M")).sum(min_count=15))
    return out.loc["2001-01":]


def tails(m) -> dict:
    mo = monthly(m)
    rows, spells = [], {}
    for g, names in linked.GROUPS.items():
        x = mo[names].stack().dropna()
        worst = x.idxmin()
        rows.append(
            {
                "group": g,
                "fund_months": len(x),
                "vol_annual": x.std() * np.sqrt(12),
                "skew": x.skew(),
                "excess_kurtosis": x.kurt(),
                "share_below_minus10": (x < -0.10).mean(),
                "worst": x.min(),
                "worst_month": str(worst[0]),
                "worst_fund": worst[1],
            }
        )
        spells[g] = x
    spy = m.ret["SPY"]
    tb = []
    for name in m.ret.columns:
        if name == "SPY" or m.ret[name].notna().sum() < 750:
            continue
        t = tail_beta(m.ret[name], spy)
        e = exceedance_corr(spy, m.ret[name], qs=(0.05,))
        tb.append(
            {
                "name": name,
                "beta_full": t["full"]["beta"],
                "beta_down": t["down"].get("beta", np.nan),
                "beta_up": t["up"].get("beta", np.nan),
                "corr_low5": e.loc[0.05, "lower_corr"],
                "corr_high5": e.loc[0.05, "upper_corr"],
            }
        )
    tb = pd.DataFrame(tb).set_index("name")
    by_group = pd.DataFrame(
        {
            g: tb.reindex([n for n in names if n in tb.index]).mean()
            for g, names in linked.GROUPS.items()
        }
    ).T
    return {
        "by_group": pd.DataFrame(rows).set_index("group"),
        "monthly": spells,
        "tail": by_group,
    }


def together(m, ends) -> pd.DataFrame:
    """Month-end: mean pairwise correlation (63d), first component's share (252d), spread of 21d returns."""
    out = []
    for t in ends:
        w = m.ret.loc[:t].tail(252)
        c = w.loc[:, w.notna().sum() >= 200].corr(min_periods=200)
        pc1 = float(
            np.linalg.eigvalsh(c.fillna(c.stack().mean()).to_numpy())[-1] / len(c)
        )
        r = m.r21.loc[t].dropna()
        out.append(
            {
                "date": t,
                "pc1": pc1,
                "spread": r.quantile(0.75) - r.quantile(0.25),
                "funds": len(r),
            }
        )
    f = pd.DataFrame(out).set_index("date")
    f["corr63"] = checks.pair_corr(m.ret, ends)
    return f


def states(ctx) -> pd.DataFrame:
    """1/0 month-end states of amendment item 7, then the plan's VIX-based states."""
    ends, m = ctx.ends, ctx.m
    nber = yaml.safe_load((ROOT / "knowledge/shared/eda/nber_cycles.yaml").read_text())
    rec = pd.Series(0.0, index=ends)
    for c in nber["recessions"]:
        first = pd.Timestamp(str(c["peak"])[:7] + "-01") + pd.offsets.MonthBegin(1)
        last = pd.Timestamp(str(c["trough"])[:7] + "-01") + pd.offsets.MonthEnd(1)
        rec[(ends >= first) & (ends <= last)] = 1.0
    cpi = load_fred(["CPIAUCSL"], start="2000-01-01")["CPIAUCSL"].dropna()
    yoy = (cpi / cpi.shift(12) - 1).dropna()
    y10 = load_fred(["DGS10"], on=m.ret.index, start="2000-01-01")["DGS10"]
    spy_vol = m.ret["SPY"].rolling(63).std() * np.sqrt(252)
    cpi_at = yoy.reindex(ends, method="ffill")
    change = (y10 - y10.shift(63)).reindex(ends)
    out = pd.DataFrame(
        {
            "recession": rec,
            "cpi_above_3": (cpi_at > 0.03).astype(float).where(cpi_at.notna()),
            "ten_year_up": (change > 0).astype(float).where(change.notna()),
            "spy_vol_above_20": (spy_vol.reindex(ends) > 0.20).astype(float),
        },
        index=ends,
    )
    return out.join(ctx.reg.astype(float))


def macro(ctx, tog: pd.DataFrame, st: pd.DataFrame) -> pd.DataFrame:
    gap_wd = (ctx.m.d5 - ctx.m.d1).mean(axis=1)
    series = {
        "corr63": tog["corr63"],
        "spread": tog["spread"],
        "gap_range": ctx.spread,
        "weekly_minus_daily": gap_wd,
        "linked_spy": ctx.m.linked_spy63.mean(axis=1),
    }
    rows = []
    for state in st.columns:
        for key, x in series.items():
            d = checks.inside_outside(x, st[state])
            rows.append({"state": state, "measure": key, **d})
    return pd.DataFrame(rows)


def traded(ctx) -> pd.DataFrame:
    most, least = linked.thirds(ctx.m)
    diff = (ctx.m.S - ctx.m.own).abs()
    rows = {}
    for label, mask in (("most traded third", most), ("least traded third", least)):
        rows[label] = {
            "weekly_minus_daily": checks.gap_stats(ctx.gap.where(mask))["gap"],
            "daily_corr": ctx.m.d1.where(mask).mean(axis=1).mean(),
            "abs_gap": diff.where(mask).mean(axis=1).mean(),
            "median_dollar_volume_musd": ctx.m.DV.where(mask).median(axis=1).median()
            / 1e6,
        }
    return pd.DataFrame(rows).T


def alternatives(ctx) -> pd.DataFrame:
    """The first row's gap when the linked set is chosen another way (same funds, same sessions)."""
    m = ctx.m
    cols = list(m.ret.columns)
    arr = m.ret.to_numpy(float)
    spy = cols.index("SPY")

    def pick(win: np.ndarray, k: int, cap: float, strip: bool) -> dict:
        w = pd.DataFrame(win, columns=cols)
        ok = w.columns[w.notna().sum() >= linked.MIN_OBS]
        basis = w[ok]
        if strip:  # links on what is left after each fund's own beta to SPY
            x = w["SPY"]
            beta = basis.apply(lambda s: s.cov(x) / x[s.notna()].var())
            basis = basis - np.outer(x.to_numpy(), beta.to_numpy())
        c = basis.corr(min_periods=linked.MIN_OBS)
        if strip:
            c[["SPY"]] = np.nan
        out = {}
        for name in ok:
            row = c[name].drop(name).dropna()
            out[name] = list(row[row < cap].nlargest(k).index)
        return out

    variants = {
        "as planned: 5 links, copies left out": (5, linked.COPY, False),
        "1 link": (1, linked.COPY, False),
        "10 links": (10, linked.COPY, False),
        "5 links, copies kept": (5, 1.01, False),
        "5 links chosen after removing SPY": (5, linked.COPY, True),
    }
    assert spy >= 0
    ends = ctx.ends
    out = {}
    for label, (k, cap, strip) in variants.items():
        gaps, level = [], []
        for t in ends:
            p = m.ret.index.get_loc(t)
            win = arr[p + 1 - linked.WINDOW : p + 1]
            links = pick(win, k, cap, strip)
            members = {n: v for n, v in links.items() if len(v) >= min(3, k)}
            lm = np.full_like(win, np.nan)
            for name, v in members.items():
                sub = win[:, [cols.index(x) for x in v]]
                have = (~np.isnan(sub)).sum(1)
                lm[:, cols.index(name)] = np.where(
                    have > 0, np.nansum(sub, 1) / np.maximum(have, 1), np.nan
                )
            d1, d5 = linked.weekly_minus_daily(win, lm)
            gaps.append(pd.Series(d5 - d1, index=cols, name=t))
            level.append(_mean(d1))
        g = pd.DataFrame(gaps)
        row = {
            key: checks.gap_stats(g, linked.SPLIT[key])["gap"]
            for key in ("all", "us", "country")
        }
        row["daily_corr"] = float(np.mean(level))
        out[label] = row
    return pd.DataFrame(out).T


def audit(ctx) -> dict:
    """P1: coverage, gaps, duplicates, volume, the two spreads and the linked sets."""
    m = ctx.m
    ret, vol = m.panel["ret"], m.panel["volume"]
    first = ret.apply(lambda s: s.first_valid_index())
    holes = int(sum(ret[c].loc[first[c] :].isna().sum() for c in ret.columns))
    iqr_s = m.S.quantile(0.75, axis=1) - m.S.quantile(0.25, axis=1)
    iqr_z = m.Z.quantile(0.75, axis=1) - m.Z.quantile(0.25, axis=1)
    copies = [_mean(np.array(list(c.values()), float)) for c in m.copies.values()]
    sizes = [
        _mean(np.array([len(v) for v in links.values()], float))
        for links in m.links.values()
    ]
    names = m.Z.notna().sum(axis=1)
    return {
        "funds": int(ret.shape[1]),
        "first_session": str(ret.index[0].date()),
        "last_session": str(ret.index[-1].date()),
        "duplicate_sessions": int(ret.index.duplicated().sum()),
        "missing_returns_after_first": holes,
        "zero_volume_fund_days": int(((vol == 0) & ret.notna()).sum().sum()),
        "month_ends": len(ctx.ends),
        "funds_scored_first": int(names.iloc[0]),
        "funds_scored_median": float(names.median()),
        "funds_scored_last": int(names.iloc[-1]),
        "linked_set_size_mean": float(np.mean(sizes)),
        "copies_left_out_per_fund": float(np.mean(copies)),
        "range_S_median": float(iqr_s.median()),
        "range_S_acf1": float(iqr_s.autocorr(1)),
        "range_S_acf12": float(iqr_s.autocorr(12)),
        "range_Z_median": float(iqr_z.median()),
        "range_Z_acf1": float(iqr_z.autocorr(1)),
    }


def redundancy_panel(ctx) -> dict:
    """P8 and P5: what the score is made of, and how fast it turns over."""
    m = ctx.m
    tr = (1 + m.ret.fillna(0)).cumprod().where(m.ret.notna())
    mom = (tr.shift(21) / tr.shift(252) - 1).reindex(ctx.ends)
    iv = (1 / m.ret.rolling(63, min_periods=50).std()).reindex(ctx.ends)
    spy = m.ret["SPY"]
    beta = (
        m.ret.rolling(252, min_periods=200)
        .cov(spy)
        .div(spy.rolling(252, min_periods=200).var(), axis=0)
    )
    beta = beta.reindex(ctx.ends)
    red = redundancy(
        m.Z,
        {
            "12-1 momentum": mom,
            "inverse volatility": iv,
            "own 21 sessions": m.own,
            "beta to SPY": beta,
        },
    )
    up = m.r21["SPY"].reindex(ctx.ends) > 0
    by_sign = {}
    for label, mask in (("SPY month up", up), ("SPY month down", ~up)):
        c = m.Z[mask].rank(axis=1).corrwith(beta[mask].rank(axis=1), axis=1)
        by_sign[label] = {
            "mean_rank_corr": float(c.mean()),
            "months": int(c.notna().sum()),
        }
    return {
        "redundancy": red,
        "beta_by_sign": by_sign,
        "persistence": rank_persistence(m.Z, lags=(1, 3)),
    }


def same_month(ctx) -> pd.DataFrame:
    """P2: the fund's month against its linked set's month, the same 21 sessions, pooled by group."""
    rows = {}
    for g, names in linked.GROUPS.items():
        d = pd.DataFrame(
            {"own": ctx.m.own[names].stack(), "linked": ctx.m.S[names].stack()}
        ).dropna()
        c = d.cov()
        slope = c.loc["own", "linked"] / c.loc["linked", "linked"]
        rows[g] = {
            "slope": slope,
            "r2": d.corr().iloc[0, 1] ** 2,
            "fund_months": len(d),
        }
    return pd.DataFrame(rows).T


def events(ctx) -> pd.DataFrame:
    """P4: the owner's event list, the month-end that closes each event's month."""
    ev = yaml.safe_load((ROOT / "knowledge/shared/eda/events.yaml").read_text())[
        "events"
    ]
    wd = (ctx.m.d5 - ctx.m.d1).mean(axis=1)
    rows = []
    for e in ev:
        t = ctx.ends[ctx.ends >= pd.Timestamp(e["date"])]
        if len(t):
            t = t[0]
            rank = float((ctx.spread <= ctx.spread.loc[t]).mean())
            rows.append(
                {
                    "event": e["name"],
                    "month_end": t,
                    "gap_range": ctx.spread.loc[t],
                    "gap_range_rank": rank,
                    "weekly_minus_daily": wd.loc[t],
                }
            )
    return pd.DataFrame(rows).set_index("event")


def example(ctx) -> dict:
    """One month-end, to show what the score is (no return after it): April 2020's widest gap."""
    t = ctx.ends[ctx.ends.to_period("M") == pd.Period("2020-04")][0]
    diff = (ctx.m.S.loc[t] - ctx.m.own.loc[t]).dropna().sort_values()
    name = diff.index[-1]
    members = ctx.m.links[t][name]
    return {
        "date": str(t.date()),
        "fund": name,
        "own_21": float(ctx.m.own.loc[t, name]),
        "linked": {x: float(ctx.m.own.loc[t, x]) for x in members},
        "S": float(ctx.m.S.loc[t, name]),
        "gap": float(diff.iloc[-1]),
    }


def build(ctx=None) -> dict:
    ctx = ctx or checks.build_context()
    m = ctx.m
    tog = together(m, ctx.ends)
    st = states(ctx)
    wd = pd.DataFrame(
        {k: (ctx.m.d5 - ctx.m.d1)[v].mean(axis=1) for k, v in linked.SPLIT.items()}
    )
    return {
        "ctx": ctx,
        "curve": curve(m, ex_ante_linked(m)),
        "links": link_map(m),
        "tails": tails(m),
        "together": tog,
        "states": st,
        "macro": macro(ctx, tog, st),
        "traded": traded(ctx),
        "alternatives": alternatives(ctx),
        "audit": audit(ctx),
        "traits": redundancy_panel(ctx),
        "same_month": same_month(ctx),
        "events": events(ctx),
        "example": example(ctx),
        "gap_by_group": wd,
    }


def gap_periods(wd: pd.DataFrame) -> dict:
    """The first row's gap by period and group, with the share of month-ends at or above its 0.02 line."""
    out = {}
    for period, (a, b) in PERIODS.items():
        x = wd.loc[a:b]
        out[period] = {
            k: {
                "gap": float(x[k].mean()),
                "share_at_line": float((x[k].dropna() >= 0.02).mean()),
            }
            for k in x.columns
        }
    return out


def traded_by_period(ctx) -> pd.DataFrame:
    """By period: the gap of the most and least traded third, and the typical dollar volume (millions)."""
    most, least = linked.thirds(ctx.m)
    rows = []
    for period, (a, b) in PERIODS.items():
        row = {"period": period}
        for label, mask in (("most", most), ("least", least)):
            row[f"gap_{label}_traded"] = float(
                ctx.gap.where(mask).loc[a:b].mean(axis=1).mean()
            )
        for label, names in (("us", linked.US), ("country", linked.COUNTRY)):
            row[f"dollar_volume_{label}_musd"] = float(
                ctx.m.DV[names].loc[a:b].median(axis=1).median() / 1e6
            )
        rows.append(row)
    return pd.DataFrame(rows).set_index("period")


def _plain(x):
    if isinstance(x, pd.DataFrame):
        return json.loads(
            x.to_json(orient="split", date_format="iso", double_precision=5)
        )
    if isinstance(x, pd.Series):
        return json.loads(x.to_json(date_format="iso", double_precision=5))
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 5)
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


if __name__ == "__main__":
    s = build()
    links = s["links"]
    keep = {
        "curve": s["curve"],
        "links": {
            "share": links["share"],
            "hubs": links["hubs"].head(15),
            "survive": links["survive"],
            "by_group": links["by_group"],
        },
        "tails": {"by_group": s["tails"]["by_group"], "tail": s["tails"]["tail"]},
        "states_share": s["states"].mean(),
        "macro": s["macro"],
        "traded": s["traded"],
        "alternatives": s["alternatives"],
        "audit": s["audit"],
        "traits": {
            "redundancy": {
                k: v
                for k, v in s["traits"]["redundancy"].items()
                if k != "residual_share"
            },
            "beta_by_sign": s["traits"]["beta_by_sign"],
            "persistence": s["traits"]["persistence"],
        },
        "gap_periods": gap_periods(s["gap_by_group"]),
        "traded_by_period": traded_by_period(s["ctx"]),
        "same_month": s["same_month"],
        "events": s["events"],
        "example": s["example"],
    }
    (HERE / "survey_results.json").write_text(json.dumps(_plain(keep), indent=1) + "\n")
    print(links["share"].round(2).to_string())
    print("hubs", links["hubs"].head(8).round(1).to_dict())
    print("survive", {k: round(v, 2) for k, v in links["survive"].items()})
    c = s["curve"]
    print(
        c[c.period == "2001-2025"]
        .pivot(index="group", columns="k", values="corr")
        .round(3)
        .to_string()
    )
    print(
        c[c.group == "us"]
        .pivot(index="period", columns="k", values="corr")
        .round(3)
        .to_string()
    )
    print(s["tails"]["by_group"].round(3).T.to_string())
    print(s["tails"]["tail"].round(2).to_string())
    print(
        s["macro"]
        .pivot(index="state", columns="measure", values="diff")
        .round(3)
        .to_string()
    )
    print(s["states"].mean().round(2).to_dict())
    print(s["traded"].round(4).to_string())
    print(s["alternatives"].round(4).to_string())
    print(s["audit"])
    print(
        s["traits"]["redundancy"],
        s["traits"]["beta_by_sign"],
        s["traits"]["persistence"],
        sep="\n",
    )
    print(s["same_month"].round(2).to_string())
    print(s["events"].round(3).to_string())
    print(s["example"])
