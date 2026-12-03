#!/usr/bin/env python3
"""Track A re-scoped: trend overlay on a risk-parity core (2026-10-24).

Implements exactly the design pre-registered in
``alpha_research/research/strategies/track_a_trend_overlay_2026-10-24/preregistration.md``
(commit 2cdfdae) and judges its three pass criteria. Reuses the composite runner
(WP-2.3), the Track A signals, the review engine and the IBKR Tiered cost preset; reads
only the verified lake and stops at the embargo cutoff.

    python scripts/track_a_overlay_study.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from alpha_research.backtests.costs.ibkr import IBKRFixedCost  # noqa: E402
from alpha_research.backtests.runners.composite import (  # noqa: E402
    build_weights,
    signal_scores,
)
from alpha_research.factory.config import load_factory_config  # noqa: E402
from alpha_research.portfolio import combine, construct  # noqa: E402
from alpha_research.quant_data.qconfig import QuantDataSettings  # noqa: E402
from alpha_research.review.engine import run_weights_backtest  # noqa: E402
from alpha_research.review.pipeline import COST_MODELS  # noqa: E402
from alpha_research.signals.bundle import load_etf_bars, load_fred  # noqa: E402

OUT = ROOT / "alpha_research/research/strategies/track_a_trend_overlay_2026-10-24"
CLOCK = pd.Timestamp("2025-04-24")  # embargo cutoff (preregistration)
CLASSES = {
    **{t: "equity" for t in ["SPY", "IWM", "EFA", "EEM", "EWJ"]},
    **{t: "rates" for t in ["SHY", "IEF", "TLT"]},
    "TIP": "inflation",
    **{t: "credit" for t in ["LQD", "HYG", "EMB"]},
    **{t: "commodity" for t in ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"]},
}
UNIVERSE = list(CLASSES)
CASH = ["SGOV", "BIL"]
CORE = {
    "method": "risk_parity",
    "vol_target": 0.10,
    "vol_window": 63,
    "cov_window": 252,
    "asset_classes": CLASSES,
    "max_weight": 0.25,
    "long_only": True,
    "gross_max": 1.0,
    "cash_instruments": CASH,
}
SIGNALS = [{"signal": "ewmac_multi"}, {"signal": "breakout_multi"}]


def load():
    s = QuantDataSettings.from_env()
    bars = load_etf_bars(
        UNIVERSE + CASH + ["SPY", "IEF"], pd.Timestamp("2004-01-01"), CLOCK, s
    )
    tr, close, opn = bars["tr_index"], bars["close"], bars["open"]
    adj_open = opn * tr / close  # open on the total-return basis, for t+1 open fills
    fred = load_fred(["DTB3"], pd.Timestamp("2004-01-01"), CLOCK, s)["value"]["DTB3"]
    rf = (fred.reindex(tr.index).ffill() / 100.0 / 252.0).fillna(0.0)
    return tr.loc[:CLOCK], adj_open.loc[:CLOCK], rf.loc[:CLOCK]


def books(tr: pd.DataFrame):
    px = tr[UNIVERSE + CASH]
    core = build_weights(
        px, None, {"signals": [], "construct": CORE, "rebalance": "monthly"}
    )
    scores = signal_scores(tr[UNIVERSE], None, SIGNALS, {})
    forecast = combine.ew_z(scores, cap=2.0)
    rows = core.dropna(how="all").index
    gate = (forecast.reindex(rows).clip(0.0, 2.0) / 2.0).fillna(0.0)
    risky = core.loc[rows, UNIVERSE].fillna(0.0)
    overlay = construct.add_cash(risky * gate[UNIVERSE], px, CASH).reindex(core.index)
    # start where the core holds every asset class (preregistration: window)
    held = risky.gt(0).T.groupby(pd.Series(CLASSES)).any().T.all(axis=1)
    start = held[held].index[0]
    core.loc[: start - pd.Timedelta(days=1)] = np.nan
    overlay.loc[: start - pd.Timedelta(days=1)] = np.nan
    return core, overlay, gate, start


def run(weights, tr, adj_open, rf):
    cfg = load_factory_config()
    cost = IBKRFixedCost(
        nav=cfg.design_capital(), slippage_bps=5.0, **COST_MODELS["ibkr_tiered"]
    )
    cols = [c for c in weights.columns]
    return run_weights_backtest(
        weights[cols],
        tr[cols],
        shift_bars=1,
        open_prices=adj_open[cols],
        cash_rate=rf,
        financing_spread=cfg.financing_spread(),
        cost_fn=cost,
    )


def stats(res, rf) -> dict:
    r = res.daily_returns
    ex = r - rf.reindex(r.index).fillna(0.0)
    eq = (1 + r).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    years = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / years) - 1
    return {
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(252)),
        "cagr": float(cagr),
        "vol": float(r.std() * np.sqrt(252)),
        "max_drawdown": float(dd),
        "calmar": float(cagr / abs(dd)) if dd < 0 else None,
        "turnover_annual": float(res.weights.diff().abs().sum(axis=1).sum() / years),
        "avg_cash_or_idle": float(
            1 - res.weights.drop(columns=CASH, errors="ignore").sum(axis=1).mean()
        ),
    }


def monthly(r: pd.Series) -> pd.Series:
    return (1 + r).resample(pd.offsets.MonthEnd()).prod() - 1


def main() -> int:
    tr, adj_open, rf = load()
    core_w, ovl_w, gate, start = books(tr)
    core, ovl = run(core_w, tr, adj_open, rf), run(ovl_w, tr, adj_open, rf)
    idx = core.daily_returns.index.intersection(ovl.daily_returns.index)
    rc, ro = core.daily_returns.loc[idx], ovl.daily_returns.loc[idx]

    b6040 = (
        0.6 * tr["SPY"].ffill().pct_change(fill_method=None)
        + 0.4 * tr["IEF"].ffill().pct_change(fill_method=None)
    ).loc[idx]
    m6040, mc, mo = monthly(b6040), monthly(rc), monthly(ro)
    worst = m6040[m6040 <= m6040.quantile(0.10)].index
    s_core, s_ovl = stats(core, rf), stats(ovl, rf)
    halves = {}
    for name, (a, b) in {
        "2006-2015": ("2006", "2015"),
        "2016-2025": ("2016", "2025"),
    }.items():
        halves[name] = {
            "core_sharpe": float(
                (rc.loc[a:b] - rf.loc[a:b]).mean() / rc.loc[a:b].std() * np.sqrt(252)
            ),
            "overlay_sharpe": float(
                (ro.loc[a:b] - rf.loc[a:b]).mean() / ro.loc[a:b].std() * np.sqrt(252)
            ),
        }
    crit = {
        "C1_worst_decile_6040_months": {
            "overlay": float(mo.loc[worst].mean()),
            "core": float(mc.loc[worst].mean()),
            "pass": bool(mo.loc[worst].mean() > mc.loc[worst].mean()),
        },
        "C2_max_drawdown": {
            "overlay": s_ovl["max_drawdown"],
            "core": s_core["max_drawdown"],
            "limit": 0.8 * s_core["max_drawdown"],
            "pass": bool(
                abs(s_ovl["max_drawdown"]) <= 0.8 * abs(s_core["max_drawdown"])
            ),
        },
        "C3_sharpe": {
            "overlay": s_ovl["sharpe"],
            "core": s_core["sharpe"],
            "pass": bool(s_ovl["sharpe"] >= s_core["sharpe"] - 0.10),
        },
    }
    verdict = "PASS" if all(c["pass"] for c in crit.values()) else "FAIL"
    worst_tbl = pd.DataFrame(
        {"60/40": m6040.loc[worst], "core": mc.loc[worst], "overlay": mo.loc[worst]}
    )
    out = {
        "verdict": verdict,
        "window": [str(idx[0].date()), str(idx[-1].date())],
        "start_rule_date": str(start.date()),
        "criteria": crit,
        "core": s_core,
        "overlay": s_ovl,
        "iii_overlay_positive_in_worst_months": bool(mo.loc[worst].mean() > 0),
        "worst_months": {
            str(k.date()): v for k, v in worst_tbl.round(4).T.to_dict().items()
        },
        "n_worst_months": int(len(worst)),
        "avg_gate": float(gate.loc[idx[0] :].mean().mean()),
        "subperiods": halves,
        "cost_model": "ibkr_tiered (pass-through fees) + 5 bps slippage",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(out, indent=2))
    print(
        json.dumps(
            {
                k: out[k]
                for k in (
                    "verdict",
                    "window",
                    "criteria",
                    "core",
                    "overlay",
                    "iii_overlay_positive_in_worst_months",
                    "avg_gate",
                    "subperiods",
                )
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
