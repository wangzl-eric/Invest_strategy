"""IDEA-104 EDA (G168): standard panels P1, P4, P8 (eda_plan.md §3) on the seen markets US, DE, UK, JP.

Description only, train sandbox to 2021-12-31 (DX136), logged in sandbox_log.jsonl. Reuses checks.build_context.
Writes results/panels.json and results/monthly.csv.gz (the monthly books the page draws).
Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_eda_inflation-state-insurance/run_panels.py``.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
_s = importlib.util.spec_from_file_location("ideas104_checks", HERE / "checks.py")
K = importlib.util.module_from_spec(_s)
sys.modules["ideas104_checks"] = K
_s.loader.exec_module(K)

WINDOWS = {  # plan §3 P4, named before any run
    "1973–74": ("1973-01", "1974-12"),
    "1977–81": ("1977-01", "1981-12"),
    "1987": ("1987-01", "1987-12"),
    "1994": ("1994-01", "1994-12"),
    "2000–02": ("2000-01", "2002-12"),
    "2008": ("2008-01", "2008-12"),
    "2020-03": ("2020-02", "2020-03"),
}
SHOW = ("plain", "h1_12_A", "h1_2v_A", "d12_A", "both_A")


def p1(ctx) -> dict:
    out = {}
    for c in K.SEEN:
        mk, me = ctx.mk[c], ctx.m[c]
        st = me["state"].dropna()
        row = {"freq": mk.freq, "sample": mk.sample, "months": int(me["plain"].notna().sum()),
               "state1_share": K._f(float((st == 1).mean()), 3), "state_switches": int((st.diff().abs() > 0).sum()),
               "reproduced_g160": mk.repro}  # fmt: skip
        if c == "US":
            row[
                "inputs"
            ] = "FRED DGS10, DTB3 (signed off), Ken French daily Mkt-RF (spot-checked); audited in G157/G164"
        else:
            row["inputs"] = K.A.data_checks(K.A.load_country(mk.series), mk.series)
        out[c] = row
    return out


def p4(ctx) -> dict:
    out = {}
    for c in K.SEEN:
        me = ctx.m[c]
        dec = {}
        for a in range(1960, 2030, 10):
            x = me.loc[f"{a}":f"{a + 9}"]
            if not len(x) or x["state"].notna().sum() == 0:
                continue
            dec[f"{a}s"] = {
                "rho_mean": K._f(float(x["rho"].mean()), 2),
                "state1_share": K._f(float((x["state"] == 1).mean()), 2),
            }
        win = {}
        for name, (a, b) in WINDOWS.items():
            x = me.loc[a:b]
            if len(x) == 0 or x["plain"].isna().all():
                continue
            row = {}
            for k in SHOW:
                g = (1 + x[k].fillna(0)).cumprod()
                row[k] = {
                    "ret": K._f(float(g.iloc[-1] - 1), 3),
                    "dd": K._f(float((g / g.cummax().clip(lower=1) - 1).min()), 3),
                }
            row["state1_share"] = K._f(float((x["state"] == 1).mean()), 2)
            win[name] = row
        out[c] = {"by_decade": dec, "windows": win}
    return out


def p8(ctx) -> dict:
    out = {}
    for c in K.SEEN:
        me = ctx.m[c]
        g = (me["h1_12_A"] - me["plain"]).rename("h1")
        x = pd.DataFrame(
            {
                "h1": g,
                "d12": me["d12_A"] - me["plain"],
                "m110": me["both_A"] - me["plain"],
                "eq": me["eq"],
            }
        ).dropna()
        out[c] = {k: K._f(float(x["h1"].corr(x[k])), 2) for k in ("d12", "m110", "eq")}
        out[c]["months"] = len(x)
    return out


def main():
    OUT.mkdir(exist_ok=True)
    ctx = K.build_context()
    res = {"P1": p1(ctx), "P4": p4(ctx), "P8": p8(ctx)}
    (OUT / "panels.json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False, default=str) + "\n"
    )
    cols = list(SHOW) + ["h1_12_B", "h1_2v_B", "eq", "bd", "state", "L", "rho", "y"]
    frames = []
    for c in K.SEEN:
        f = ctx.m[c][cols].copy()
        f.columns = [f"{c}_{k}" for k in cols]
        frames.append(f)
    pd.concat(frames, axis=1).round(8).to_csv(OUT / "monthly.csv.gz")
    us = ctx.mk["US"]
    d = pd.DataFrame({k: us.daily[k] for k in SHOW})
    d["pos_h1_12_A"] = us.pos["h1_12_A"].reindex(d.index)
    d.round(8).to_csv(OUT / "us_daily.csv.gz")
    K.log("sandbox_run_panels", what="P1/P4/P8 on US, DE, GB, JP (seen in G160), description only",
          p8={c: res["P8"][c] for c in K.SEEN})  # fmt: skip
    for c in K.SEEN:
        print(
            c,
            res["P1"][c]["state1_share"],
            res["P1"][c]["state_switches"],
            res["P8"][c],
        )
    print(json.dumps(res["P4"]["US"]["windows"], ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
