"""IDEA-105 P7 looks (G163): three counted looks, pysystemtrade only, 19 commodity roots, 1994-01..2011-05.

Run once: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/run_looks.py
Scores at each counted month-end; forward return = the root's next 21 sessions, each daily return scaled by
0.10 / its annualised volatility at the month-end (eda_plan.md §4).
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pst  # noqa: E402

cta = pst.cta
LOG = HERE / "sandbox_log.jsonl"
Q = "the {} at month-end vs each commodity root's next 21-session risk-scaled return; pysystemtrade, 19 roots, 1994-01..2011-05, pooled within"
QUESTIONS = {"P7-1": Q.format("trend forecast (mean of EWMAC 16/64, 32/128, 64/256)"),
             "P7-2": Q.format("carry forecast (current vs carry contract, smoothed)"),
             "P7-3": Q.format("combined forecast 1.2 x (0.6 trend + 0.4 carry)")}  # fmt: skip


def log(event: str, **kw) -> None:
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G163",
        "event": event,
        **kw,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def inputs(d: cta.Data):
    roots = list(d.ret.columns)
    ok = pst.live(d, roots)
    c = pst.counted(ok)
    start = c[c].index[0]
    a = pst.build(d, roots, pst.CLASS_OF, ok, start)
    me = c[c].index
    fc = {"P7-1": a.trend, "P7-2": a.carry, "P7-3": a.F}
    good = ok & a.sig.notna()
    scores = {k: v.where(good).reindex(me) for k, v in fc.items()}
    k = (0.10 / a.sig.where(good)).reindex(me)
    scale = k.reindex(d.ret.index).shift(1).ffill()
    return scores, (d.ret[roots] * scale).loc[start:], start


def main() -> None:
    from knowledge.shared.eda.predictive import Look, run_look

    scores, ret, start = inputs(pst.load())
    out = {}
    for lid in ("P7-1", "P7-2", "P7-3"):
        look = Look(card="IDEA-105", look_id=lid, family="ts_momentum", evidence_tier="documented", horizon=21,
                    question=QUESTIONS[lid], scope="time_series", pooling="pooled_within")  # fmt: skip
        r = run_look(look, scores[lid], ret, plan_path=HERE / "eda_plan.md")
        out[lid] = {k: r.get(k) for k in ("ic_mean", "slope", "t", "n", "n_dates", "n_etfs", "p_value",
                                          "bh_adjusted_p", "n_family_specs", "ledger_id")}  # fmt: skip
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
