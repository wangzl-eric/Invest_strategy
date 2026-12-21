# 2026-12-21: created by researcher session spare-4 (G197).
"""Post hoc to signoff_reread.py, written after its numbers were seen: where the moved figures come from. Not counted, no verdict.

1. G163's recorded books and arms on the same months as the monthly ones (saved files, no price read).
2. The monthly arms with carry dropped when its price is missing, as eda_plan.md says. G163's engine kept the last smoothed value instead.
Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/signoff_reread_posthoc.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import signoff_reread as S  # noqa: E402

C, F, r = S.C, S.F, S.r


def main() -> None:
    old = pd.read_csv(HERE / "results/daily.csv.gz", index_col=0, parse_dates=True)
    om = pd.DataFrame({c: C.month(old[c].dropna()) for c in old}).loc[: S.END]
    new = pd.read_csv(HERE / "results/signoff_reread_monthly.csv", index_col=0, parse_dates=True)  # fmt: skip
    nb = new[["book_TC", "book_LO"]].dropna()
    out = {"books_same_months": {"from": str(nb.index[0].date())[:7], "to": str(nb.index[-1].date())[:7], "months": len(nb),
           "recorded": {n: C.stats_m(om["BB_" + n].reindex(nb.index)) for n in ("TC", "LO")},
           "monthly": {n: C.stats_m(nb["book_" + n]) for n in ("TC", "LO")}}}  # fmt: skip
    reg = C.load_regimes(C.REGIMES, start=S.START, clock="2021-12-31").loc[S.START : S.END]  # fmt: skip
    share = reg.groupby(reg.index.to_period("M")).mean()
    share.index = share.index.to_timestamp("M")
    me, states = new.index, {}
    for name in ("high_inflation", "equity_drawdown", "dollar_rally"):
        on = (share[name].reindex(me).fillna(0.0) > 0.5).to_numpy()
        states[name] = {"months_on": int(on.sum())}
        for tag in ("recorded", "monthly"):
            D = new[f"TC_{tag}"] - new[f"LO_{tag}"]
            a, b = D[on], D[~on]
            se = np.sqrt(a.var() / len(a) + b.var() / len(b))
            states[name][tag] = {"on": r(1200 * a.mean(), 1), "off": r(1200 * b.mean(), 1), "t_of_difference": r((a.mean() - b.mean()) / se, 2)}  # fmt: skip
    out["states_same_months_pct_a_year"] = states
    ep = new.loc["2000-09":"2002-09"]
    out["episode_2000_09_2002_09_pct"] = {c: r(100 * ((1 + ep[c]).prod() - 1), 1) for c in ("TC_recorded", "TC_monthly", "LO_recorded", "LO_monthly")}  # fmt: skip
    z = np.zeros(len(me))
    rec = (new["TC_recorded"] - new["LO_recorded"]).to_numpy()
    rt = (new["trend_recorded"] - new["LO_recorded"]).to_numpy()
    k = me.year <= 2005
    out["recorded_gap_down_to_2005"] = {n: F.test(x, z, z, new["label_6040"].to_numpy(), "B", 0.0, k)["down"] for n, x in (("TC", rec), ("trend", rt))}  # fmt: skip

    d = S.load(S.pst.ROOTS)
    base = S.signals
    missing = d.carry.isna()
    a0 = S.build(d)
    live = a0.ok.loc[a0.after]
    out["live_root_months_without_a_carry_price_pct"] = r(100 * float((missing.loc[a0.after] & live).sum().sum() / live.sum().sum()), 1)  # fmt: skip

    def literal(d, span):
        sig, trend, carry = base(d, span)
        return sig, trend, carry.where(~missing)

    S.signals = literal
    a1 = S.build(d)
    S.signals = base
    m = new["label_6040"].reindex(a1.net.index)
    out["carry_dropped_when_missing"] = S.headline(a1.net["TC"], a1.net["LO"], a1.cost["LO"], m)  # fmt: skip
    (HERE / "results/signoff_reread_posthoc.json").write_text(json.dumps(out, indent=1) + "\n")  # fmt: skip
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
