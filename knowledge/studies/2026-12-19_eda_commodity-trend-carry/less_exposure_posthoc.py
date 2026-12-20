"""G178 post hoc reads, written after the first run of less_exposure.py. None is counted, none changes the verdict.

1. Where G163's down-minus-up gap comes from: LO's beta dropped, against TC's own tilt.
2. A full-size short of the 60/40 (10% volatility, G176's fake hedge) through G163's rule, on 1994-03..2011-05.
3. The seen CME window, 2011-08..2021-12 (G161 and G163 read it; G161's engine, one vendor): does TC beat bills and the
   beta-matched LO there? Never joined to the pysystemtrade window (DX146).
Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/less_exposure_posthoc.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import less_exposure as L  # noqa: E402

C, cta, r = L.C, L.cta, L.r


def means(x, dn) -> dict:
    return {"down_pct": r(100 * x[dn].mean(), 3), "up_pct": r(100 * x[~dn].mean(), 3), "all_pct": r(100 * x.mean(), 3),
            "down_minus_up_pct": r(100 * (x[dn].mean() - x[~dn].mean()), 3)}  # fmt: skip


def first_window() -> dict:
    saved = pd.read_csv(HERE / "results/daily.csv.gz", index_col=0, parse_dates=True)
    m = C.month(L.pst.label_returns()["6040"].dropna().loc[saved.index[0] :])
    tc, lo = C.month(saved["TC"]).reindex(m.index), C.month(saved["LO"]).reindex(
        m.index
    )
    dn = (m < 0).to_numpy()
    k = 0.10 / (float(m.std()) * np.sqrt(12))
    D = -k * m - lo
    keep = m.index.year != 2008
    return {"months": len(m), "TC": means(tc.to_numpy(), dn), "LO": means(lo.to_numpy(), dn),
            "full_size_short_6040": {"size": r(-k, 2), "full": C.rule(D, m), "without_2008": C.rule(D[keep], m[keep])}}  # fmt: skip


def seen_window() -> dict:
    d = cta.load()
    sig = cta.ann_vol(d.ret)
    F = cta.combined(cta.trend_forecast(d, sig), cta.carry_forecast(d, sig))
    start = cta.book_start(d)
    ten = pd.DataFrame(10.0, index=sig.index, columns=sig.columns)
    mon, cost = {}, {}
    for n, f in (("LO", ten), ("TC", F)):
        b = cta.run_book(d, f, sig, classes=cta.COMMODITY, start=start)
        k = C.scale_ex_ante(b.net.loc[start:])
        mon[n] = C.month((k * b.net.loc[start:]).dropna().loc["2011-06-01":])
        cost[n] = L.monthly_sum((k * b.cost.loc[start:]).dropna().loc["2011-06-01":])
    idx = mon["TC"].index
    es = d.ret["ES"].fillna(0.0) * 0.6 + d.ret["ZN"].fillna(0.0) * 0.4
    r1 = pd.read_csv(HERE.parent / "2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz", index_col=0, parse_dates=True)["R1"]  # fmt: skip
    old = json.loads((HERE / "results/rest.json").read_text())["seen_cme"]
    tc, lo = mon["TC"].to_numpy(), mon["LO"].to_numpy()
    c = cost["LO"].reindex(idx).to_numpy()
    out = {"window": f"{idx[0].date()}..{idx[-1].date()}"}
    for name, lab, key in (("cme_6040", C.month(es.loc["2011-06-01" : cta.END]), "rule_on_cme_6040_down"),
                           ("R1", C.month(r1.loc[: cta.END]), "rule_on_R1_down")):  # fmt: skip
        m = lab.reindex(idx)
        assert (
            C.rule(mon["TC"] - mon["LO"], m) == old[key]
        ), key  # G163's recorded numbers
        mm = m.to_numpy()
        out[name] = {"TC": means(tc, mm < 0), "LO": means(lo, mm < 0), "beta_TC": r(L.beta(tc, mm), 3), "beta_LO": r(L.beta(lo, mm), 3),
                     "A": L.test(tc, lo + c, c, mm, "A", None), "B": L.test(tc, lo + c, c, mm, "B", 0.0)}  # fmt: skip
    return out


def main() -> None:
    out = {"first_window": first_window(), "seen_cme": seen_window()}
    (HERE / "results/less_exposure_posthoc.json").write_text(
        json.dumps(out, indent=1) + "\n"
    )
    L.log("g178_posthoc", note="written after the first run; not counted, no verdict")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
