"""IDEA-108 EDA: standard panels P1-P4, P6, P8 (eda_plan.md §7), the per-year table and the failure review's
scope comparison. Summary statistics only (Cboe's terms: counts, shares, dates, means, correlations).

2026-12-21: written by researcher session rf-team-g160-bond-state (G227), after the looks were recorded (ledger rows
83-84). The scope comparison is post hoc and descriptive, training months only (train sandbox, DX136); it adds no
look and decides nothing.

Usage (repo root, the ibkr-analytics env): python knowledge/studies/2026-12-21_eda_vix-term-premium/run_panels.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.eda.data import train_end

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea108_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
vx = checks.vxdata
TRAIN0 = pd.Timestamp("2013-07-01")


def p1(ctx) -> dict:
    d = ctx.d
    raw = vx.load_vx_monthly(ctx.when)
    from alpha_research.quant_data.pipelines.ingest_cboe import load_vx
    from alpha_research.quant_data.research import VX_RANKS_FROM

    allrows = load_vx(vx._settings())
    allrows = allrows[allrows["trade_date"] <= ctx.when]
    es = vx.es_returns("2011-06-01", ctx.when)
    from alpha_research.quant_data.futures.continuous import by_session, continuous

    rolls = by_session(continuous("ES", "2011-06-01", ctx.when)).rolls
    return {
        "vx_rows_by_duration_type": {
            str(k): int(v) for k, v in allrows["duration_type"].value_counts().items()
        },
        "weeklies_told_apart_by": "duration_type (M = monthly, W = weekly); only M kept",
        "first_session_used": str(d.index[0].date()),
        "why_first_session": f"the lake holds no 2012 contract, so before {VX_RANKS_FROM.date()} the nearest listed expiry is not the front month",
        "sessions": int(len(d)),
        "sessions_without_short_return": int(d["short_ret"].isna().sum()),
        "sessions_without_es_return": int(d["es_ret"].isna().sum()),
        "sessions_without_es_return_dates": [
            str(x.date()) for x in d.index[d["es_ret"].isna()]
        ],
        "es_sessions_on_cfe_closed_days_folded_into_next": int(
            (d["es_moved"] > 1).sum()
        ),
        "vix_missing_on_vx_sessions": int(d["vix"].isna().sum()),
        "svxy_missing_on_vx_sessions": int(d["svxy_ret"].isna().sum()),
        "T1_days": [float(d["T1"].min()), float(d["T1"].max())],
        "T2_days": [float(d["T2"].min()), float(d["T2"].max())],
        "w1_mean": float(d["w1"].mean()),
        "monthly_contracts_held_first": str(raw["expiry"].min().date()),
        "es_roll_rule": "the continuous module's rule: roll to the next quarterly contract when its open interest exceeds the held one's, or at the deadline; never on the last trading session",
        "es_rolls": int(len(rolls) - 1),
        "es_roll_reasons": {
            str(k): int(v) for k, v in rolls["reason"].value_counts().items()
        },
        "svxy_leverage": "-1x to 2018-02-27, -0.5x after (config/universe/signed_off_products.yaml)",
        "cftc_code": checks.CFTC_CODE,
        "first_beta_session": str(d["beta2"].first_valid_index().date()),
        "first_month_with_beta": "2013-07",
        "training_months": int(len(checks.train(ctx.m))),
        "es_sessions_with_return": int(es["es_ret"].notna().sum()),
    }


def p3(ctx) -> dict:
    d = ctx.d.dropna(subset=["short_ret", "es_ret"])
    tr = d[d.index <= train_end()]
    lo, hi = tr["es_ret"].quantile([0.1, 0.9])
    worst = tr["short_ret"].nsmallest(10)
    return {
        "skew_daily_short_train": float(tr["short_ret"].skew()),
        "skew_daily_alpha_train": float(tr["alpha_net1"].skew()),
        "kurt_daily_short_train": float(tr["short_ret"].kurt()),
        "worst10_sessions": [
            str(k.date()) for k in worst.index
        ],  # dates only (Cboe's terms), with their mean
        "worst10_sessions_mean_short_pct": round(float(100 * worst.mean()), 1),
        "exceedance_corr_es_down10pct": float(
            tr.loc[tr["es_ret"] <= lo, ["short_ret", "es_ret"]].corr().iloc[0, 1]
        ),
        "exceedance_corr_es_up10pct": float(
            tr.loc[tr["es_ret"] >= hi, ["short_ret", "es_ret"]].corr().iloc[0, 1]
        ),
        "corr_all_train": float(tr[["short_ret", "es_ret"]].corr().iloc[0, 1]),
        "share_of_short_sum_from_worst10": float(worst.sum() / tr["short_ret"].sum()),
    }


def p4(ctx) -> dict:
    reg = ctx.reg.loc[ctx.d.index]
    out = {"sessions_per_state": {}}
    for k in reg:
        x = reg[k]
        out["sessions_per_state"][k] = {
            "in": int((x == 1).sum()),
            "out": int((x == 0).sum()),
            "unknown": int(x.isna().sum()),
        }
    b = ctx.d["basis"]
    inv = (b < 0).astype(int)
    spells = inv.groupby((inv != inv.shift()).cumsum())
    rows = []
    for _, s in spells:
        if s.iloc[0] == 1 and len(s) >= 5:
            rows.append(
                {
                    "start": str(s.index[0].date()),
                    "end": str(s.index[-1].date()),
                    "sessions": int(len(s)),
                }
            )
    out["inversions_5_sessions_or_more"] = rows
    return out


def p6(ctx) -> dict:
    d = ctx.d.dropna(subset=["basis"])
    from alpha_research.quant_data.vix_term import monthly_settles, nth_contract

    wide = monthly_settles(vx.load_vx_monthly(ctx.when), d.index)
    prem = {}
    for n in range(1, 5):
        f = nth_contract(wide, n)
        x = (f / d["vix"] - 1).dropna()
        prem[f"F{n}"] = {
            "mean_over_vix": round(float(x.mean()), 4),
            "share_above_vix": round(float((x > 0).mean()), 3),
        }
    return {"mean_premium_over_vix_by_contract": prem}


def p8(ctx) -> dict:
    m = checks.train(ctx.m)
    a = m["alpha_net1"]
    out = {
        "months": int(len(m)),
        "corr_alpha_with_es_month": float(a.corr(m["es_ret"])),
        "corr_alpha_with_svxy_alpha": float(a.corr(m["svxy_alpha"])),
        "corr_short_with_es_month": float(m["short_net1"].corr(m["es_ret"])),
        "es_month_mean_train_pct": float(100 * m["es_ret"].mean()),
    }
    st = HERE.parent / "2026-12-08_eda_idea079_iv_carry" / "data" / "straddles.csv"
    if st.exists():
        s = pd.read_csv(st)
        s = s.assign(period=pd.PeriodIndex(s["month"], freq="M")).set_index("period")[
            "pi_net1_bp"
        ]
        z = pd.concat([a.set_axis(m["period"]), s], axis=1).dropna()
        out["corr_alpha_with_idea079_straddle"] = float(z.iloc[:, 0].corr(z.iloc[:, 1]))
        out["months_with_idea079"] = int(len(z))
    from alpha_research.quant_data import research

    ff = research.load(
        "french_monthly", ["Mkt-RF"], "2013-01-01", research_clock=ctx.when
    )
    ff = research.wide(ff, "value")
    if not ff.empty:
        f = ff.iloc[:, 0]
        f.index = pd.DatetimeIndex(f.index).to_period("M")
        z = pd.concat([a.set_axis(m["period"]), f], axis=1).dropna()
        out["corr_alpha_with_french_mkt_rf"] = float(z.iloc[:, 0].corr(z.iloc[:, 1]))
        out["months_with_french"] = int(len(z))
    return out


def by_year(ctx) -> dict:
    m = ctx.m[ctx.m.index >= TRAIN0]
    g = m.groupby(m.index.year)
    return {
        "mean_month_pct": {
            c: {int(y): round(float(100 * v), 2) for y, v in g[c].mean().items()}
            for c in ("short_net1", "alpha_net1", "svxy_ret", "svxy_alpha", "es_ret")
        },
        "months": {int(y): int(v) for y, v in g.size().items()},
        "note": "mean monthly return in each calendar year, % of notional; 2025 to September",
    }


def scope(ctx) -> dict:
    """Post hoc, descriptive, training months: the same residual under the choices the plan fixed by assumption."""
    d = ctx.d
    tr_end = train_end()
    sess = d.index
    raw = vx.load_vx_monthly(ctx.when)

    def residual(short, cost, beta):
        b = beta.shift(1)
        hedge = (b * d["es_ret"]).where(b != 0, 0.0)  # no hedge: no ES return needed
        es_cost = vx.ES_COST * (
            b.diff().abs().fillna(0.0)
            + 2 * b.abs() * d["es_roll"].fillna(False).astype(float)
        )
        a = short - hedge - cost.fillna(0) - es_cost
        mm = a.groupby(a.index.to_period("M")).sum(min_count=1)
        mm = mm[
            (mm.index >= pd.Period("2013-07")) & (mm.index <= pd.Period(tr_end, "M"))
        ]
        crash = mm.index.astype(str).isin(checks.CRASH_MONTHS)
        r = checks.nw_mean(mm)
        return {
            "mean_pct": round(100 * r["mean"], 2),
            "t": round(r["t"], 2),
            "n": r["n"],
            "without_crash_pct": round(100 * mm[~crash].mean(), 2),
            "worst_month_pct": round(100 * mm.min(), 1),
            "mean_beta": round(float(beta.loc[:tr_end].mean()), 2),
        }

    rows = {}
    s30, c30 = d["short_ret"], d["vx_cost"]
    rows["CM30, two-session beta, 252 sessions (the plan)"] = residual(
        s30, c30, d["beta2"]
    )
    for w, mp in ((126, 63), (504, 252)):
        rows[f"CM30, two-session beta, {w} sessions"] = residual(
            s30, c30, vx.trailing_beta(s30, d["es_ret"], w, mp).ffill()
        )
    rows["CM30, same-day beta, 252 sessions"] = residual(s30, c30, d["beta1"])
    zero = pd.Series(0.0, index=sess)
    rows["CM30, no hedge (beta 0)"] = residual(s30, c30, zero)
    for k in (60, 90):
        x = vx.cm_k(raw, sess, k)
        rows[f"CM{k}, two-session beta, 252 sessions"] = residual(
            x["short_ret"],
            x["vx_cost"],
            vx.trailing_beta(x["short_ret"], d["es_ret"]).ffill(),
        )
    sv = d["svxy_ret"]
    rows["SVXY (ETF), two-session beta, 252 sessions, gross"] = residual(
        sv, zero, d["svxy_beta2"]
    )
    return {
        "rows": rows,
        "kind": "post hoc, descriptive, training months 2013-07 to 2021-12, net of 1x costs; adds no look, decides nothing",
    }


def main() -> None:
    ctx = checks.build_context()
    out = {
        "P1": p1(ctx),
        "P3": p3(ctx),
        "P4": p4(ctx),
        "P6": p6(ctx),
        "P8": p8(ctx),
        "by_year": by_year(ctx),
        "scope": scope(ctx),
    }
    (HERE / "data").mkdir(exist_ok=True)
    checks.PANELS_FILE.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(
        json.dumps(
            {k: out[k] for k in ("P3", "P6", "P8", "scope")}, indent=1, default=str
        )
    )


if __name__ == "__main__":
    main()
