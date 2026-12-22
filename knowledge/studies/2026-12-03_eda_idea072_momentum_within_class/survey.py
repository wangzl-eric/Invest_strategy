"""IDEA-072: the descriptive and divergent part (amendment items 5 and 7). No later return is sorted here by
anything known before, except the parts of the recorded P7-1 number, taken apart once.

2026-12-22: researcher session rf-team-g160-bond-state (G267). Lake only, cut at 2025-09-30.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from alpha_research.backtests.costs.screen_costs import etf_costs
from alpha_research.signals.features.price import trailing_return
from knowledge.shared.eda.data import load_fred
from knowledge.shared.eda.panels import beta_hac, exceedance_corr, tail_beta
from knowledge.shared.eda.predictive import forward_returns
from knowledge.shared.eda.stats import mean_nw, row_spearman

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_spec = importlib.util.spec_from_file_location("idea072_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
within = checks.within

NAMES = {
    "equity_us_sector_theme": "美国行业与主题",
    "equity_international": "国家和地区",
    "equity_us_broad_style": "美国大盘与风格",
    "commodities": "商品",
    "rates": "利率",
    "credit": "信用",
}
# the market whose beta is the natural yardstick of "winner" in each class
YARDSTICK = {c: "SPY" for c in NAMES}
YARDSTICK["rates"] = "IEF"
PERIODS = {
    "2001–2007": ("2001", "2007"),
    "2008–2012": ("2008", "2012"),
    "2013–2021": ("2013", "2021"),
}


def parts_of_p7() -> dict:
    """The recorded P7-1 number, taken apart once: by class and by period (amendment item 5)."""
    m = within.load(clock="2021-12-31")
    fwd = forward_returns(m.rel, 21).loc[m.z.index]
    pooled = row_spearman(m.z, fwd).dropna()
    recorded = [
        r
        for r in json.loads((HERE / "p7_looks.json").read_text())
        if r["look_id"] == "P7-1"
    ][0]
    if abs(pooled.mean() - recorded["ic_mean"]) > 1e-9 or len(pooled) != recorded["n"]:
        raise ValueError("the parts do not come from the recorded series")
    out = {"class": {}, "period": {}}
    for c, names in within.members(m.cls).items():
        s = row_spearman(m.z[names], fwd[names], min_names=3).dropna()
        r = mean_nw(s, lags=1)
        out["class"][c] = {
            "ic": r["mean"],
            "t": r["t"],
            "months": r["n"],
            "from": str(s.index[0].date())[:7],
        }
    for label, (a, b) in PERIODS.items():
        r = mean_nw(pooled.loc[a:b], lags=1)
        out["period"][label] = {"ic": r["mean"], "t": r["t"], "months": r["n"]}
    return out


def meaning(m) -> dict:
    """Month-end rank correlation of the within-class rank with beta to SPY, to IEF and with volatility."""
    measures = {
        "beta_spy": within.beta_to(m.ret, m.ret["SPY"], 252),
        "beta_ief": within.beta_to(m.ret, m.ret["IEF"], 252),
        "vol": m.ret.rolling(252, min_periods=200).std(),
    }
    corr = {}
    for c, names in within.members(m.cls).items():
        for key, x in measures.items():
            corr[(c, key)] = row_spearman(m.z[names], x.loc[m.ends, names], min_names=4)
    corr = pd.DataFrame(corr)
    window = {k: trailing_return(m.tr, 252, 21).loc[m.ends, k] for k in ("SPY", "IEF")}
    updown = []
    for c in NAMES:
        y = YARDSTICK[c]
        x = corr[(c, "beta_spy" if y == "SPY" else "beta_ief")].dropna()
        up = window[y].loc[x.index] > 0
        updown.append(
            {
                "class": c,
                "yardstick": y,
                "up": x[up].mean(),
                "down": x[~up].mean(),
                "months_up": int(up.sum()),
                "months_down": int((~up).sum()),
            }
        )
    return {
        "series": corr,
        "mean": corr.mean().unstack(),
        "abs": corr.abs().mean().unstack(),
        "updown": pd.DataFrame(updown).set_index("class"),
        "beta": {k: v.loc[m.ends] for k, v in measures.items()},
    }


def winners(m, top: pd.DataFrame, bottom: pd.DataFrame) -> pd.DataFrame:
    """Fund × year: share of month-ends among its class's winners less the share among its losers."""
    net = (top.astype(float) - bottom.astype(float)).where(m.z.notna())
    return net.groupby(net.index.year).mean().T


def stays(top: pd.DataFrame, m) -> pd.DataFrame:
    """Class × months ahead: the chance a winner is still a winner."""
    out = {}
    for c, names in within.members(m.cls).items():
        now = top[names].astype(float)
        ranked = m.z[names].notna()
        out[c] = {
            h: float(
                (now * now.shift(-h).where(ranked.shift(-h, fill_value=False)))
                .sum()
                .sum()
                / now.where(ranked.shift(-h, fill_value=False)).sum().sum()
            )
            for h in (1, 3, 6, 12)
        }
    return pd.DataFrame(out).T


def spread(m) -> pd.DataFrame:
    x = m.mom.where(m.z.notna())
    return pd.DataFrame(
        {c: x[names].std(axis=1) for c, names in within.members(m.cls).items()}
    )


def class_returns(m) -> pd.DataFrame:
    return pd.DataFrame(
        {c: m.ret[names].mean(axis=1) for c, names in within.members(m.cls).items()}
    )


def distributions(m) -> tuple:
    daily = class_returns(m)
    monthly = (1 + daily).resample("ME").prod(min_count=15) - 1
    monthly = monthly.loc["2001-01":]
    rows = {}
    for c in daily.columns:
        x = monthly[c].dropna()
        d = daily[c].dropna()
        t = tail_beta(d, m.ret["SPY"])
        e = exceedance_corr(m.ret["SPY"], d, qs=(0.05,))
        ief = beta_hac(d, m.ret["IEF"].reindex(d.index))
        rows[c] = {
            "months": len(x),
            "vol": x.std() * np.sqrt(12),
            "skew": x.skew(),
            "kurt": x.kurt(),
            "worst": x.min(),
            "worst_month": str(x.idxmin())[:7],
            "beta_spy": t["full"]["beta"],
            "beta_spy_se": t["full"]["se"],
            "beta_ief": ief["beta"],
            "beta_ief_se": ief["se"],
            "beta_down": t["down"].get("beta", np.nan),
            "beta_up": t["up"].get("beta", np.nan),
            "corr_low5": e.loc[0.05, "lower_corr"],
            "corr_high5": e.loc[0.05, "upper_corr"],
        }
    return monthly, pd.DataFrame(rows).T


def beta_gap(m, top, bottom, mean: dict) -> pd.DataFrame:
    """Winners' beta less losers' beta at each month-end, against each class's yardstick."""
    out = {}
    for c, names in within.members(m.cls).items():
        b = mean["beta"]["beta_spy" if YARDSTICK[c] == "SPY" else "beta_ief"][names]
        out[c] = b.where(top[names]).mean(axis=1) - b.where(bottom[names]).mean(axis=1)
    return pd.DataFrame(out)


def one_list(m, top: pd.DataFrame) -> dict:
    """The top third of one list of all funds against the six within-class top thirds."""
    ranked = m.mom.where(m.z.notna())
    every = ranked.rank(axis=1, pct=True) > 2 / 3
    share = pd.DataFrame(
        {c: every[names].sum(axis=1) for c, names in within.members(m.cls).items()}
    ).div(every.sum(axis=1), axis=0)
    funds = pd.DataFrame(
        {
            c: ranked[names].notna().sum(axis=1)
            for c, names in within.members(m.cls).items()
        }
    ).div(ranked.notna().sum(axis=1), axis=0)
    differ = (every & ~top).sum(axis=1) / every.sum(axis=1)
    return {
        "share": share.groupby(share.index.year).mean(),
        "funds": funds.groupby(funds.index.year).mean(),
        "differ": float(differ.mean()),
        "differ_by_year": differ.groupby(differ.index.year).mean(),
    }


def states(m) -> pd.DataFrame:
    nber = yaml.safe_load((ROOT / "knowledge/shared/eda/nber_cycles.yaml").read_text())
    rec = pd.Series(0.0, index=m.ends)
    for c in nber["recessions"]:
        first = pd.Timestamp(str(c["peak"])[:7] + "-01") + pd.offsets.MonthBegin(1)
        last = pd.Timestamp(str(c["trough"])[:7] + "-01") + pd.offsets.MonthEnd(1)
        rec[(m.ends >= first) & (m.ends <= last)] = 1.0
    cpi = load_fred(["CPIAUCSL"], start="1999-01-01")["CPIAUCSL"].dropna()
    yoy = (cpi / cpi.shift(12) - 1).dropna().reindex(m.ends, method="ffill")
    y10 = load_fred(["DGS10"], on=m.ret.index, start="1999-01-01")["DGS10"]
    change = (y10 - y10.shift(63)).reindex(m.ends)
    vol = (m.ret["SPY"].rolling(63).std() * np.sqrt(252)).reindex(m.ends)
    return pd.DataFrame(
        {
            "recession": rec,
            "cpi_above_3": (yoy > 0.03).astype(float).where(yoy.notna()),
            "ten_year_up": (change > 0).astype(float).where(change.notna()),
            "spy_vol_above_20": (vol > 0.20).astype(float).where(vol.notna()),
        },
        index=m.ends,
    )


def by_state(st: pd.DataFrame, table: pd.DataFrame) -> dict:
    """Class × state: the mean inside the state and outside it."""
    return {
        (c, s): (
            float(table[c][st[s] > 0.5].mean()),
            float(table[c][st[s] <= 0.5].mean()),
        )
        for c in table.columns
        for s in st.columns
    }


def trading(m, top: pd.DataFrame) -> pd.DataFrame:
    """What a top-third book of each class would trade a month, and its measured cost (weights only)."""
    costs, info = etf_costs(
        list(m.ret.columns), capital=100_000, floor_bps=2.0, missing_bps=5.0
    )
    c_bp = pd.Series(costs)
    rows = {}
    for c, names in within.members(m.cls).items():
        w = top[names].astype(float)
        w = w.div(w.sum(axis=1), axis=0).dropna(how="all").fillna(0.0)
        moved = w.diff().abs().iloc[1:]
        rows[c] = {
            "turnover_month": float(moved.sum(axis=1).mean() / 2),
            "cost_bp_year": float(
                moved.mul(c_bp[names], axis=1).sum(axis=1).mean() * 12
            ),
            "cost_bp_median_fund": float(c_bp[names].median()),
            "funds_held": float(top[names].sum(axis=1)[top[names].any(axis=1)].mean()),
        }
    out = pd.DataFrame(rows).T
    out.attrs["table"] = info.get("table_date", "")
    return out


def redundancy(m) -> dict:
    """Mean month-end rank correlation of the within-class rank with three other ranks (panel P8)."""
    near = (m.tr / m.tr.rolling(252, min_periods=252).max()).loc[m.ends]
    inv = -(m.ret.rolling(63, min_periods=50).std()).loc[m.ends]
    equity = [n for n, c in m.cls.items() if c.startswith("equity")]
    ranked = m.z.notna()
    return {
        "one_list_12_1": float(row_spearman(m.z, m.one.where(ranked)).mean()),
        "inverse_volatility": float(
            row_spearman(m.z, within.rank_z(inv.where(ranked), m.cls)).mean()
        ),
        "nearness_high_equity": float(
            row_spearman(
                m.z[equity], within.rank_z(near.where(ranked), m.cls)[equity]
            ).mean()
        ),
    }


def audit(m) -> dict:
    """Coverage of the input (panel P1)."""
    first = m.ret.apply(lambda x: x.first_valid_index())
    out = {
        "funds": int(m.ret.shape[1]),
        "sessions": int(len(m.ret)),
        "split_days": int(m.factors.notna().sum().sum()),
        "funds_with_a_split": int((m.factors.notna().sum() > 0).sum()),
        "missing_returns_after_start": int(
            sum(m.ret[c].loc[first[c] :].isna().sum() for c in m.ret.columns)
        ),
        "by_class": {},
    }
    for c, names in within.members(m.cls).items():
        out["by_class"][c] = {
            "funds": len(names),
            "first_price": str(first[names].min().date())[:7],
            "last_first_price": str(first[names].max().date())[:7],
        }
    return out


def build() -> dict:
    ctx = checks.build_context()
    m, top, bottom = ctx.m, ctx.top, ctx.bottom
    mean = meaning(m)
    st = states(m)
    spr = spread(m)
    gap = beta_gap(m, top, bottom, mean)
    monthly, dist = distributions(m)
    counts = pd.DataFrame(
        {
            c: m.z[names].notna().sum(axis=1)
            for c, names in within.members(m.cls).items()
        }
    )
    return {
        "ctx": ctx,
        "redundancy": redundancy(m),
        "audit": audit(m),
        "parts": parts_of_p7(),
        "meaning": mean,
        "winners": winners(m, top, bottom),
        "stays": stays(top, m),
        "spread": spr,
        "monthly": monthly,
        "dist": dist,
        "beta_gap": gap,
        "one_list": one_list(m, top),
        "states": st,
        "spread_by_state": by_state(st, spr),
        "gap_by_state": by_state(st, gap),
        "trading": trading(m, top),
        "counts": counts,
        "first_month": {
            c: str(counts.index[counts[c] > 0][0].date())[:7] for c in counts
        },
    }


def summary(r: dict) -> dict:
    """The numbers the text quotes, saved beside the checks."""

    def table(df):
        return json.loads(df.round(4).to_json(orient="index"))

    return {
        "parts_of_p7_1": r["parts"],
        "redundancy": r["redundancy"],
        "audit": r["audit"],
        "first_month_by_class": r["first_month"],
        "funds_by_class_and_year": table(
            r["counts"].groupby(r["counts"].index.year).max()
        ),
        "rank_vs_mean": table(r["meaning"]["mean"]),
        "rank_vs_mean_abs": table(r["meaning"]["abs"]),
        "rank_vs_updown": table(r["meaning"]["updown"]),
        "winner_stays": table(r["stays"]),
        "spread_median": r["spread"].median().round(4).to_dict(),
        "distributions": table(r["dist"]),
        "beta_gap_mean": r["beta_gap"].mean().round(4).to_dict(),
        "one_list_share": table(r["one_list"]["share"].mean().to_frame("share")),
        "one_list_funds": table(r["one_list"]["funds"].mean().to_frame("funds")),
        "one_list_differ": round(r["one_list"]["differ"], 4),
        "spread_by_state": {
            f"{c}|{s}": v for (c, s), v in r["spread_by_state"].items()
        },
        "beta_gap_by_state": {f"{c}|{s}": v for (c, s), v in r["gap_by_state"].items()},
        "state_months": r["states"].sum().astype(int).to_dict(),
        "trading": table(r["trading"]),
    }


if __name__ == "__main__":
    out = summary(build())
    (HERE / "survey_results.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False, default=float) + "\n"
    )
    for key in (
        "redundancy",
        "audit",
        "rank_vs_mean_abs",
        "rank_vs_updown",
        "winner_stays",
        "spread_median",
        "beta_gap_mean",
        "one_list_share",
        "one_list_funds",
        "one_list_differ",
        "state_months",
        "trading",
    ):
        print(key, json.dumps(out[key], ensure_ascii=False, default=float))
