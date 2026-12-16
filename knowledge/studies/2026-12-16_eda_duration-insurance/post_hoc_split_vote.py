"""IDEA-103 EDA (G157), POST HOC (after the 60/40 result): the split-vote variants A0 / B0 on the 60/40 proxy's bond side.

Not in plan §6 for the proxy (A0 / B0 were sleeve-only variants); sandbox, logged, never counted. Writes results/post_hoc.json.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("idea103_rest", HERE / "run_rest.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def book(ctx, sc, rule, fee):
    s = {"A0": (sc >= 0).astype(float), "B0": sc.where(sc != 0, 1.0)}[rule]
    return R.book_6040(
        ctx, s, "B", fee
    )  # rule "B" uses the series as the position itself


if __name__ == "__main__":
    ctx = R.C.build_context()
    sc = R.C.trend_score(ctx.mret, 12)
    bk = pd.DataFrame({"plain": R.book_6040(ctx, sc, "L", 0), "A0": book(ctx, sc, "A0", 0), "B0": book(ctx, sc, "B0", R.SHORT_FEE)}).dropna()  # fmt: skip
    out = {
        "note": "post hoc, after the 60/40 result; sandbox, uncounted",
        "proxy_6040": {c: R.metrics(bk[c]) for c in bk},
    }
    out["proxy_6040_1982_2021"] = {c: R.metrics(bk[c].loc["1982-01-01":]) for c in bk}
    out["windows"] = {w: {c: round(float((1 + bk[c].loc[a:b]).prod() - 1), 4) for c in bk} for w, (a, b) in R.WINDOWS_6040.items()}  # fmt: skip
    (HERE / "results" / "post_hoc.json").write_text(json.dumps(out, indent=1) + "\n")
    R.log(
        "post_hoc_run",
        trial=False,
        counted_look=False,
        what="split-vote A0/B0 on the 60/40 proxy bond side",
    )
    for c, v in out["proxy_6040"].items():
        print(c, {k: v[k] for k in ("sharpe", "max_dd", "calmar", "ann_return")})
    print(out["windows"])
