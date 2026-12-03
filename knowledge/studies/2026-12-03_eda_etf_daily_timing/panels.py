"""IDEA-071 standard panels P1, P4, P8 (eda_plan.md §3): inputs only, never a forward return.

    python knowledge/studies/2026-12-03_eda_etf_daily_timing/panels.py   # -> data/panels.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pipeline as PL  # noqa: E402
from checks import build_context  # noqa: E402

CUTOFF = "2025-09-30"
MODEL_START = "2008-01-02"


def vix_bursts(vix: pd.Series, level: float = 30.0, gap: int = 21) -> list:
    """Closes above ``level``; runs closer than ``gap`` sessions are merged (the G31 burst rule)."""
    on = vix.dropna() > level
    days = list(on.index[on])
    out, start, last = [], None, None
    pos = {d: i for i, d in enumerate(on.index)}
    for d in days:
        if start is None:
            start, last = d, d
        elif pos[d] - pos[last] > gap:
            out.append((start, last))
            start, last = d, d
        else:
            last = d
    if start is not None:
        out.append((start, last))
    return [
        {"start": str(a.date()), "end": str(b.date()), "sessions": pos[b] - pos[a] + 1}
        for a, b in out
    ]


def main():
    ctx = build_context()
    cash = (ctx.fred["DTB3"] / 100 / 252).reindex(ctx.ret.index).ffill()
    ex = ctx.ret.sub(cash, axis=0).loc[:CUTOFF]
    vix, vix3m = ctx.fred["VIXCLS"].loc[:CUTOFF], ctx.fred["VXVCLS"].loc[:CUTOFF]
    feats = PL.features(ex, vix, vix3m)
    win = slice(MODEL_START, CUTOFF)
    out = {}

    # P1: coverage, start, missing, outliers per feature (pooled over ETFs), from MODEL_START
    p1 = {}
    live = ex.notna().loc[win]
    for group in ("dir", "vol"):
        for name, f in feats[group].items():
            f = f.loc[win].where(live)
            v = f.stack().replace([np.inf, -np.inf], np.nan)
            z = (v - v.median()) / (1.4826 * (v - v.median()).abs().median())
            p1[name] = {
                "coverage": float(f.notna().sum().sum() / live.sum().sum()),
                "inf": int(np.isinf(f.to_numpy(dtype=float)).sum()),
                "outlier_share_z8": float((z.abs() > 8).mean()),
                "p01": float(v.quantile(0.01)),
                "p99": float(v.quantile(0.99)),
            }
    starts = ex.apply(lambda c: c.first_valid_index())
    interior = {t: int(ex[t].loc[starts[t] :].isna().sum()) for t in ex.columns}
    out["P1"] = {
        "features": p1,
        "etf_start_min": str(starts.min().date()),
        "etf_start_max": str(starts.max().date()),
        "etfs_live_at_model_start": int((starts <= pd.Timestamp(MODEL_START)).sum()),
        "etfs_live_2012": int((starts <= pd.Timestamp("2012-01-03")).sum()),
        "etfs_with_interior_gaps": int(sum(v > 0 for v in interior.values())),
        "interior_gap_days_total": int(sum(interior.values())),
        "vix_first": str(vix.first_valid_index().date()),
        "vix3m_first": str(vix3m.first_valid_index().date()),
        "vix_missing_after_2008": int(vix.loc[win].isna().sum()),
        "vix3m_missing_after_2008": int(vix3m.loc[win].isna().sum()),
    }

    # P4: VIX bursts (G31 rule) and regime shares, inputs only
    reg = ctx.regimes.loc[win]
    out["P4"] = {
        "vix_bursts_gap21": vix_bursts(vix.loc["2003-01-01":], 30, 21),
        "vix_bursts_gap63_count": len(vix_bursts(vix.loc["2003-01-01":], 30, 63)),
        "regime_share": {c: float(reg[c].astype(float).mean()) for c in reg.columns},
        "regime_share_train": {
            c: float(reg[c].loc[:"2021-12-31"].astype(float).mean())
            for c in reg.columns
        },
    }

    # P8: redundancy inside and between the two feature sets (pooled Spearman, month-end samples)
    me = ex.loc[win].groupby(ex.loc[win].index.to_period("M")).tail(1).index
    cols = {}
    for group in ("dir", "vol"):
        for name, f in feats[group].items():
            if name in ("log_vix", "vix_ratio"):
                cols[name] = f.loc[me].iloc[:, 0].reindex(me)
                continue
            cols[name] = f.loc[me]
    stacked = pd.DataFrame(
        {k: v.stack() for k, v in cols.items() if isinstance(v, pd.DataFrame)}
    )
    mkt = pd.DataFrame({k: v for k, v in cols.items() if isinstance(v, pd.Series)})
    for k in mkt.columns:
        stacked[k] = mkt[k].reindex(stacked.index.get_level_values(0)).to_numpy()
    corr = stacked.rank().corr()
    dn, vn = list(feats["dir"]), list(feats["vol"])

    def block(a, b, same):
        m = corr.loc[a, b].to_numpy()
        vals = m[np.triu_indices_from(m, 1)] if same else m.ravel()
        return {
            "median_abs": float(np.nanmedian(np.abs(vals))),
            "max_abs": float(np.nanmax(np.abs(vals))),
        }

    pairs = [
        (a, b, float(corr.loc[a, b]))
        for i, a in enumerate(dn)
        for b in dn[i + 1 :]
        if abs(corr.loc[a, b]) >= 0.9
    ]
    cross = corr.loc[dn, vn].abs().stack().sort_values(ascending=False).head(5)
    out["P8"] = {
        "month_ends": len(me),
        "dir_within": block(dn, dn, True),
        "vol_within": block(vn, vn, True),
        "dir_vs_vol": block(dn, vn, False),
        "dir_pairs_abs_ge_0.9": pairs,
        "top_dir_vs_vol": [(a, b, float(corr.loc[a, b])) for (a, b) in cross.index],
        "mom12_1_vs_rv63": float(corr.loc["ret_252_21", "log_rv_63"]),
        "mom12_1_vs_log_vix": float(corr.loc["ret_252_21", "log_vix"]),
    }
    (HERE / "data" / "panels.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "P1"}, indent=1)[:4000])
    print({k: v for k, v in out["P1"].items() if k != "features"})
    bad = {
        k: v
        for k, v in out["P1"]["features"].items()
        if v["coverage"] < 0.9 or v["outlier_share_z8"] > 0.001
    }
    print("features with coverage < 0.9 or outliers > 0.1%:", json.dumps(bad, indent=1))


if __name__ == "__main__":
    main()
