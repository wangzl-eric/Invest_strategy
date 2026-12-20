# 2026-12-19: created for G169 (IDEA-100 volatility-scaling sandbox). Plan: plan.md (6bd59268), committed before any data.
"""Variants V0-V3 and VW of the hedged credit pair, the neighbourhood and diagnostics D1-D6 of plan.md, train only.

    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/run.py

Nothing after 2021-12-31 is read (DX136). Uncounted; every run appends to sandbox_log.jsonl. Writes results/.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
G162 = HERE.parent / "2026-12-16_eda_credit-spread-hedged"
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"
spec = importlib.util.spec_from_file_location("idea100_checks", G162 / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
TD, VOL, T_HOLD = 252, 0.10, 4.0
DEC = ("2008-05-01", "2021-12-31")
EARLY = ("2003-08-01", "2008-04-30")
FUNDS = ["LQD", "HYG"]


def log(event: str, **kw) -> None:
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G169",
        "event": event,
        "trial": False,
        "data_to": "2021-12-31",
        **kw,
    }  # noqa: E501
    with LOG.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=float) + "\n")


def nw_t(m: pd.Series, lags: int = 3) -> float:
    return C._nw_t(m.dropna(), lags)


def stats(
    d: pd.Series, lev: pd.Series | None = None, w: pd.DataFrame | None = None
) -> dict:
    d = d.dropna()
    m = C.monthly(d)
    g = (1 + d).cumprod()
    s = float(d.mean() / d.std() * np.sqrt(TD))
    out = {
        "start": str(d.index[0].date()),
        "ann_mean": float(d.mean() * TD),
        "ann_vol": float(d.std() * np.sqrt(TD)),
        "sharpe": s,
        "nw_t": nw_t(m),
        "months": int(len(m)),
        "max_dd": float((g / g.cummax() - 1).min()),
        "worst_month": float(m.min()),
        "skew_monthly": float(m.skew()),
        "P_pass_2022": float(norm.cdf(s * np.sqrt(T_HOLD) - 2.0)),
    }
    if lev is not None:
        out.update(lev_mean=float(lev.mean()), lev_max=float(lev.max()))
    if w is not None:
        out["turnover_a_year"] = float(w.diff().abs().sum(axis=1).mean() * 12)
    return out


class Pair:
    """The hedged legs for one hedge window: x (excess returns), h (month-end hedge ratios), month-ends."""

    def __init__(self, ret: pd.DataFrame, rf: pd.Series, win_h: int = 252):
        hc = C.build_hc(ret, rf, win=win_h)
        self.h = hc.h.reindex(columns=FUNDS)
        self.x = ret[FUNDS + ["IEF"]].sub(rf, axis=0).loc[: C.TRAIN_END]
        self.hc_daily = hc.daily

    def run(
        self,
        weights: str,
        est: int | None,
        scale: bool,
        cap: float | None = None,
        start: str | None = None,
    ):
        """Month-end weights -> daily return. weights 'equal' or 'risk'; est = window (sessions) of the vol estimates."""
        rows, pred = {}, {}
        for m, hrow in self.h.iterrows():
            if start and m < pd.Timestamp(start) - pd.Timedelta(days=40):
                continue
            fs = [f for f in FUNDS if np.isfinite(hrow.get(f, np.nan))]
            past = self.x.loc[:m].iloc[-(est or 63) :]
            uu = pd.DataFrame({f: past[f] - hrow[f] * past["IEF"] for f in fs})
            if weights == "equal":
                a = pd.Series(1.0 / len(fs), index=fs)
            else:
                inv = 1.0 / uu.std()
                a = inv / inv.sum()
            sig = float((uu @ a).std() * np.sqrt(TD))
            c = VOL / sig if scale else 1.0
            if cap is not None:
                c = min(c, cap / float(a.sum()))
            w = (c * a).reindex(FUNDS).fillna(0.0)
            w["IEF"] = -float(sum(w[f] * hrow[f] for f in fs))
            rows[m], pred[m] = w, sig
        W = pd.DataFrame(rows).T
        held = W.reindex(self.x.index).ffill().shift(1)
        d = (
            (held * self.x[W.columns])
            .sum(axis=1)
            .where(held.notna().any(axis=1))
            .dropna()
        )
        return d, W, pd.Series(pred)


def main() -> None:
    ctx = C.build_context()
    P = Pair(ctx.ret, ctx.rf)
    V = {
        "V0": dict(weights="equal", est=None, scale=False),
        "V1": dict(weights="risk", est=63, scale=True),
        "V2": dict(weights="risk", est=252, scale=True),
        "V3": dict(weights="risk", est=63, scale=True, cap=1.0),
        "VW": dict(weights="risk", est=63, scale=False),
    }
    runs = {k: P.run(**v) for k, v in V.items()}
    # check: V1 is G162's HC to the last digit
    diff = float((runs["V1"][0] - P.hc_daily.reindex(runs["V1"][0].index)).abs().max())
    log("V1 vs G162 HC", max_abs_daily_diff=diff)
    res = {"V1_vs_G162_HC_max_diff": diff}

    def gross(W):
        return W.abs().sum(axis=1)

    a, b = DEC
    res["step0_recompute"] = {
        "V0_decision": {
            k: stats(runs["V0"][0].loc[a:b])[k]
            for k in ("sharpe", "nw_t", "months", "start")
        },
        "G162_printed": {"sharpe": 0.547, "nw_t": 2.31},
    }  # noqa: E501
    res["decision"] = {
        k: stats(
            d.loc[a:b],
            gross(W).loc[pd.Timestamp(a) - pd.Timedelta(days=40) : b],
            W.loc[pd.Timestamp(a) - pd.Timedelta(days=40) : b],
        )
        for k, (d, W, _) in runs.items()
    }  # noqa: E501
    ea, eb = EARLY
    res["D1_early_LQD_only"] = {
        k: stats(runs[k][0].loc[ea:eb]) for k in ("V0", "V1", "V2", "V3")
    }
    res["D1_full_2003"] = {
        k: stats(runs[k][0].loc[ea:b]) for k in ("V0", "V1", "V2", "V3")
    }

    # D3: realised next-month vol of the unscaled a-weighted pair vs predicted, by quintile of the prediction
    d3 = {}
    for k in ("V1", "V2"):
        d, W, pred = runs[k]
        c = W[FUNDS].sum(axis=1)  # = c * sum(a) = c
        # month m's prediction against the daily returns of month m+1
        realised = {}
        for i, m in enumerate(pred.index[:-1]):
            nxt = pred.index[i + 1]
            r = d.loc[m + pd.Timedelta(days=1) : nxt] / float(c.loc[m])
            if len(r) > 5:
                realised[m] = float(r.std() * np.sqrt(TD))
        rs = pd.Series(realised).loc[a:b]
        pr = pred.reindex(rs.index)
        q = pd.qcut(pr, 5, labels=False)
        d3[k] = {
            "ratio_by_pred_quintile": [
                float((rs[q == i] / pr[q == i]).median()) for i in range(5)
            ],
            "pred_vol_quintile_means": [float(pr[q == i].mean()) for i in range(5)],
            "ratio_overall_median": float((rs / pr).median()),
            "share_ratio_above_2": float(((rs / pr) > 2).mean()),
            "months": int(len(rs)),
        }
    res["D3_estimate_lags"] = d3

    # D4: V1's monthly return by quintile of its gross leverage at the month-end before
    d, W, _ = runs["V1"]
    mret = C.monthly(d.loc[a:b])
    g = gross(W).shift(1).reindex(mret.index, method="ffill")
    gq = pd.qcut(g, 5, labels=False)
    tot_loss = float(mret[mret < 0].sum())
    res["D4_leverage"] = {
        "gross_quintile_means": [float(g[gq == i].mean()) for i in range(5)],
        "mean_return_by_quintile": [float(mret[gq == i].mean()) for i in range(5)],
        "sum_return_by_quintile": [float(mret[gq == i].sum()) for i in range(5)],
        "share_of_losses_top_quintile": float(
            mret[(gq == 4) & (mret < 0)].sum() / tot_loss
        ),
        "gross_at_window_start": {
            k: float(gross(W).loc[: pd.Timestamp(s0)].iloc[-1])
            for k, (s0, _) in C.WINDOWS.items()
        },
        "V0_gross_at_window_start": {
            k: float(gross(runs["V0"][1]).loc[: pd.Timestamp(s0)].iloc[-1])
            for k, (s0, _) in C.WINDOWS.items()
        },  # noqa: E501
    }

    # D5: monthly beta on IEF by half, and the hedge-window neighbourhood of V0
    ief = C.monthly(ctx.ret["IEF"].sub(ctx.rf).loc[: C.TRAIN_END])
    d5 = {}
    for k, (d, _, _) in runs.items():
        out = {}
        for lab, (s0, s1) in {
            "2008-05..2014-12": (a, "2014-12-31"),
            "2015-01..2021-12": ("2015-01-01", b),
        }.items():
            m = C.monthly(d.loc[s0:s1])
            j = pd.concat([m, ief], axis=1).dropna()
            out[lab] = float(np.polyfit(j.iloc[:, 1], j.iloc[:, 0], 1)[0])
        d5[k] = out
    hedge_nb = {}
    for wh in (126, 252, 504):
        Pw = Pair(ctx.ret, ctx.rf, win_h=wh)
        dd, _, _ = Pw.run(**V["V0"])
        hedge_nb[wh] = {k: stats(dd.loc[a:b])[k] for k in ("sharpe", "nw_t", "max_dd")}
    res["D5_hedge"] = {"beta_on_IEF_monthly": d5, "V0_hedge_window": hedge_nb}

    # D6: crash windows in and out
    d6 = {}
    for k, (d, _, _) in runs.items():
        dd = d.loc[a:b]
        mask = pd.Series(False, index=dd.index)
        for s0, s1 in C.WINDOWS.values():
            mask |= (dd.index >= pd.Timestamp(s0)) & (dd.index <= pd.Timestamp(s1))
        win = {
            wk: float((1 + dd.loc[s0:s1]).prod() - 1)
            for wk, (s0, s1) in C.WINDOWS.items()
        }
        out_ = dd[~mask]
        d6[k] = {
            "windows": win,
            "sharpe_ex_windows": float(out_.mean() / out_.std() * np.sqrt(TD)),
            "ann_mean_ex_windows": float(out_.mean() * TD),
            "share_days_in_windows": float(mask.mean()),
            "sum_log_in_windows": float(np.log1p(dd[mask]).sum()),
            "sum_log_outside": float(np.log1p(out_).sum()),
        }
    res["D6_crash_windows"] = d6

    # neighbourhood
    nb_est = {
        e: {
            k: stats(P.run("risk", e, True)[0].loc[a:b])[k]
            for k in ("sharpe", "nw_t", "max_dd", "P_pass_2022")
        }
        for e in (21, 63, 126, 252, 504)
    }  # noqa: E501
    nb_cap = {}
    for cp in (0.5, 1.0, 1.5, 2.0, 3.0):
        d, W, _ = P.run("risk", 63, True, cap=cp)
        nb_cap[cp] = {
            k: stats(d.loc[a:b])[k] for k in ("sharpe", "nw_t", "max_dd", "P_pass_2022")
        }
        nb_cap[cp]["share_months_capped"] = float(
            (W[FUNDS].sum(axis=1).loc[a:b] >= cp - 1e-9).mean()
        )
    res["neighbourhood"] = {"estimator_window": nb_est, "long_cap": nb_cap}

    OUT.mkdir(exist_ok=True)
    daily = pd.DataFrame({k: d for k, (d, _, _) in runs.items()}).loc[: C.TRAIN_END]
    daily.round(10).to_csv(OUT / "variants_daily.csv.gz")
    pd.concat({k: W for k, (_, W, _) in runs.items()}, names=["variant", "date"]).round(
        6
    ).to_csv(OUT / "variants_weights.csv.gz")
    (OUT / "results.json").write_text(
        json.dumps(res, indent=1, default=float, ensure_ascii=False)
    )
    log(
        "variants V0-V3, VW, D1-D6, neighbourhood",
        decision={
            k: {m: round(v[m], 4) for m in ("sharpe", "nw_t", "P_pass_2022")}
            for k, v in res["decision"].items()
        },
    )  # noqa: E501
    print(
        json.dumps(
            {
                "V1_vs_HC": diff,
                "step0": res["step0_recompute"],
                "decision": {
                    k: {
                        m: round(v[m], 3)
                        for m in (
                            "ann_mean",
                            "ann_vol",
                            "sharpe",
                            "nw_t",
                            "max_dd",
                            "lev_mean",
                            "lev_max",
                            "turnover_a_year",
                            "P_pass_2022",
                        )
                    }
                    for k, v in res["decision"].items()
                },
            },
            indent=1,
        )
    )  # noqa: E501


if __name__ == "__main__":
    main()
