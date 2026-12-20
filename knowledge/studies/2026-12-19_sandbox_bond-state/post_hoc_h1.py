"""G160 post hoc (written after run_state.py's result, so NOT part of the frozen rule): H1 of the failure review.

H1: in the hedge state (trailing 252-day stock-bond correlation <= 0) hold the bond sleeve always long, no insurance;
in the inflation state use G164's full score. Reason from the failure review: the frozen rule missed T2 because the
12-month vote, in state 0, kept selling bonds in the 2000-07 chop (premium), not because of 2008. Train sandbox,
logged, uncounted.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("g160_run_state", HERE / "run_state.py")
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
D, C, R = M.D, M.C, M.R


def main():
    ctx = C.build_context()
    j = D.market_frame(ctx)
    idx = j.index
    bk, _, _ = R.proxy_tables(ctx, ctx.sc)
    start = bk.index[0]
    plain = D.book_6040(j, None, 0, 0).loc[start:]
    jj = j.loc[start:]
    f = M.full_frame(ctx)
    pw = M.window_dd(plain)
    out, daily = {}, {}
    for n in (126, 252, 504, 756):
        rho = M.on_avail(M.rho_daily(f, n), ctx.r10.index)
        st = (rho > 0).astype(float).where(rho.notna())
        lv, sv = M.votes(ctx.r10, "ret")
        both = (0.5 * lv + 0.5 * sv).dropna()
        sc = both.where(
            st.reindex(both.index).isna() | (st.reindex(both.index) > 0), 1.0
        )
        pos = D.positions(sc, idx)
        for rule in "AB":
            b = D.book_6040(jj, pos[rule].loc[start:], *M.NET)
            sm = D.summarize(b, plain)
            sm["tests"] = M.window_dd(b)
            sm["verdict"] = M.verdict(sm["tests"], pw)
            sm["trading"] = D.trading(pos[rule].loc[start:])
            out[f"h1_corr{n}_{rule}"] = sm
            daily[f"h1_corr{n}_{rule}"] = b
            print(
                n,
                rule,
                sm["max_dd"],
                sm["calmar"],
                sm["1982-2021"]["calmar"],
                {k: v["dd"] for k, v in sm["tests"].items()},
                sm["verdict"],
            )
    (M.OUT / "post_hoc_h1.json").write_text(
        json.dumps(out, indent=1, default=str) + "\n"
    )
    pd.DataFrame(daily).round(8).to_csv(M.OUT / "post_hoc_h1_daily.csv.gz")
    M.log("sandbox_run_post_hoc", post_hoc=True, what="H1 (failure review): state 0 holds bonds always long, state 1 the full "
          "G164 score; correlation windows 126/252/504/756; written after run_state.py's result",
          main={r: {k: out[f"h1_corr252_{r}"][k] for k in ("max_dd", "calmar")} | {"verdict": out[f"h1_corr252_{r}"]["verdict"]} for r in "AB"})  # fmt: skip


if __name__ == "__main__":
    main()
