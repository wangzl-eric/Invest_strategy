"""IDEA-082 EDA: the declared P7 looks (eda_plan.md §4), each run once, training data only.

2026-12-08: written by Claude (researcher event-flows, plan G80). Run a look only after its
power_at_prior row cleared 0.20 (eda.md §6): `python .../run_looks.py P7-1` (or P7-2). P7-1's
statistic is the alpha after the ES return (run_look's statistic replaced for that call only);
P7-2 is run_look's own slope on the event indicator.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import predictive
from knowledge.shared.eda.data import train_end
from knowledge.shared.eda.predictive import Look, declared_looks, run_look
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
_spec = importlib.util.spec_from_file_location("idea082_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


def _look(look_id: str) -> Look:
    return Look(
        card="IDEA-082",
        look_id=look_id,
        family="carry",
        evidence_tier="novel",
        horizon=1,
        question=declared_looks(PLAN)[look_id],
        scope="time_series",
    )


def _series(d: pd.DataFrame, score: pd.Series, col: str):
    """Score on the entry session t-1, the day's P&L (decimal) on t; forward_returns pairs them."""
    idx = pd.DatetimeIndex(sorted(set(d["t_prev"]) | set(d["t"])))
    s = pd.DataFrame({"s": score.set_axis(d["t_prev"]).reindex(idx)})
    r = pd.DataFrame({"pi": d.set_index("t")[col].reindex(idx) / 1e4})
    return s, r


@contextmanager
def alpha_statistic(es: pd.Series):
    orig = predictive.statistic

    def stat(look, score, returns):
        fwd = predictive.forward_returns(returns, look.horizon)
        x = pd.concat([score.iloc[:, 0], fwd.iloc[:, 0], es], axis=1).dropna()
        fit = ols_hac(
            x.iloc[:, 1].to_numpy() * 1e4,
            np.column_stack([np.ones(len(x)), x.iloc[:, 2].to_numpy()]),
            lags=1,
        )
        a, se = float(fit["beta"][0]), float(fit["se"][0])
        return {"ic_mean": a, "mean": a, "t": a / se, "n": int(len(x))}

    predictive.statistic = stat
    try:
        yield
    finally:
        predictive.statistic = orig


def main(look_id: str) -> None:
    ctx = checks.build_context()
    if look_id == "P7-1":
        ev = checks.events(ctx)
        s, r = _series(ev, pd.Series(1.0, index=ev.index), "pi_net1_bp")
        with alpha_statistic(ev.set_index("t_prev")["es_ret_bp"]):
            res = run_look(_look("P7-1"), s, r, plan_path=PLAN, record=True)
    elif look_id == "P7-2":
        d = checks.ok(ctx)
        s, r = _series(d, d["is_event"].astype(float), "pi_net1_bp")
        res = run_look(_look("P7-2"), s, r, plan_path=PLAN, record=True)
    else:
        raise SystemExit("usage: run_looks.py P7-1|P7-2")
    print(
        json.dumps(
            {
                k: res.get(k)
                for k in (
                    "mean",
                    "slope",
                    "t",
                    "p_value",
                    "n",
                    "ledger_id",
                    "bh_adjusted_p",
                    "research_clock",
                )
            },
            default=str,
        )
    )
    assert pd.Timestamp(res.get("research_clock", train_end())) <= pd.Timestamp(
        train_end()
    )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
