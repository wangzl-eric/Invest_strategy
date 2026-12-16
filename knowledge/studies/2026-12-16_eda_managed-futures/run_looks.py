"""IDEA-102 P7 looks (G161): three counted looks, CME settles only, 41 roots, train only (to 2021-12-31).

Run once: PYTHONPATH=. python knowledge/studies/2026-12-16_eda_managed-futures/run_looks.py
Score at each month-end from the book start; forward return = the root's next 21 sessions, with each daily return
scaled by 0.10 / its annualised volatility at the month-end (so the return is in units of its own risk).
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cta  # noqa: E402

LOG = HERE / "sandbox_log.jsonl"
QUESTIONS = {
    "P7-1": "trend forecast (mean of EWMAC 16/64, 32/128, 64/256) at month-end vs each root's next 21-session risk-scaled return; CME, 41 roots, pooled within",
    "P7-2": "carry forecast (front vs next active month, smoothed) at month-end vs each root's next 21-session risk-scaled return; CME, 41 roots, pooled within",
    "P7-3": "combined forecast 1.2 x (0.6 trend + 0.4 carry) at month-end vs each root's next 21-session risk-scaled return; CME, 41 roots, pooled within",
}


def log(event: str, **kw) -> None:
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G161",
        "event": event,
        **kw,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def inputs(d: cta.Data):
    sig = cta.ann_vol(d.ret)
    tr, ca = cta.trend_forecast(d, sig), cta.carry_forecast(d, sig)
    fc = {"P7-1": tr, "P7-2": ca, "P7-3": cta.combined(tr, ca)}
    start = cta.book_start(d)
    ok = cta.live(d) & sig.notna()
    me = d.ret.groupby(d.ret.index.to_period("M")).tail(1).index
    me = me[(me >= start) & (me <= pd.Timestamp(cta.END))]
    scores = {k: v.where(ok).loc[me] for k, v in fc.items()}
    k = (0.10 / sig.where(ok)).loc[me]
    scale = k.reindex(d.ret.index).shift(1).ffill()
    ret = (d.ret * scale).loc[start:]
    return scores, ret, start


def main() -> None:
    from knowledge.shared.eda.predictive import Look, run_look

    d = cta.load()
    scores, ret, start = inputs(d)
    out = {}
    for lid in ("P7-1", "P7-2", "P7-3"):
        look = Look(
            card="IDEA-102",
            look_id=lid,
            family="ts_momentum",
            evidence_tier="documented",
            horizon=21,
            question=QUESTIONS[lid],
            scope="time_series",
            pooling="pooled_within",
        )
        r = run_look(look, scores[lid], ret, plan_path=HERE / "eda_plan.md")
        out[lid] = {
            k: r.get(k)
            for k in (
                "ic_mean",
                "slope",
                "t",
                "n",
                "n_dates",
                "n_etfs",
                "p_value",
                "bh_adjusted_p",
                "n_family_specs",
                "ledger_id",
            )
        }
        log(
            "p7_look",
            look=lid,
            trial=False,
            counted_look=True,
            book_start=str(start.date()),
            **out[lid],
        )
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
