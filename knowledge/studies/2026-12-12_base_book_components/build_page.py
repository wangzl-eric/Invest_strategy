# 2026-12-13: created by researcher base-book-components (lead goal G120).
"""The interactive page ``components.html`` from the saved results: no backtest here, every number is read from results/.

    PYTHONPATH=. python <this folder>/build_page.py
"""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
SLEEVES = {
    "股票": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "国债": ["SHY", "IEF", "TLT"],
    "通胀债 TIP": ["TIP"],
    "信用债": ["LQD", "HYG", "EMB"],
    "商品": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
}
PRICE_LINES = ["SPY", "TLT", "IEF", "TIP", "LQD", "HYG", "EMB", "GLD"]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _num(values, digits: int) -> list:
    return [None if not np.isfinite(v) else round(float(v), digits) for v in values]


def payload() -> dict:
    an = _load("analyze")
    f = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    run = json.loads((OUT / "run.json").read_text())
    res = json.loads((OUT / "analysis.json").read_text())
    table = pd.read_csv(OUT / "table.csv", index_col="variant")
    rf = f["cash"]
    series, scale = {}, {}
    for c in f.columns.drop(["cash", "stress_on"]):
        series[c] = [int(round(x * 1e6)) for x in f[c]]
        ex = f[c] - rf
        scale[c] = [
            1.0,
            0.10 / float(ex.std() * np.sqrt(252)),
            an.k_for_drawdown(f[c], rf),
        ]
    codes = [c for c in table.index if c not in ("60/40", "SPY")]
    same = res["same_curve_as"]

    hold = pd.read_csv(OUT / "episode_holdings.csv.gz", parse_dates=["date"])
    market = pd.read_csv(
        OUT / "episode_market.csv.gz", parse_dates=["date"], index_col="date"
    )
    bounds = _load("variants").EPISODES
    episodes = {}
    for ep, (a, b) in bounds.items():
        sess = f.loc[a:b].index
        cal = pd.date_range(a, b, freq="D")
        m = market[market["episode"] == ep]
        h = hold[hold["episode"] == ep]
        rel = (1 + m[PRICE_LINES].iloc[1:]).cumprod() * 100
        rel.loc[sess[0]] = 100.0
        rel = rel.sort_index()
        books = {}
        for c in [x for x in codes if x not in same]:
            x = h[h["variant"] == c].set_index("date")
            w = x[x["what"] == "weight"]
            con = x[x["what"] == "contribution"]
            books[c] = {
                "weights": {
                    s: _num((w[t].sum(axis=1) * 100).reindex(cal), 2)
                    for s, t in SLEEVES.items()
                },
                "loss": {
                    t: round(float(con[t].iloc[1:].sum() * 100), 3)
                    for ts in SLEEVES.values()
                    for t in ts
                },
            }
        levels = {}
        for c in [x for x in codes if x not in same] + ["60/40", "SPY"]:
            lv = (1 + f[c].loc[sess].iloc[1:]).cumprod() * 100
            lv.loc[sess[0]] = 100.0
            levels[c] = _num(lv.sort_index().reindex(cal), 3)
        on = [
            [e["cash_from_open_of"], e["back_from_open_of"] or str(sess[-1].date())]
            for e in run["stress_episodes"]
            if e["cash_from_open_of"] <= b and (e["back_from_open_of"] or "9") > a
        ]
        episodes[ep] = {
            "cal": [str(d.date()) for d in cal],
            "n": len(sess),
            "levels": levels,
            "books": books,
            "prices": {t: _num(rel[t].reindex(cal), 2) for t in PRICE_LINES},
            "vix": _num(m["VIXCLS"].reindex(cal), 2),
            "vix3m": _num(m["VXVCLS"].reindex(cal), 2),
            "missing": int(m[["VIXCLS", "VXVCLS"]].reindex(sess).isna().sum().sum()),
            "on": on,
        }
    gate = pd.read_csv(OUT / "gate_episodes.csv")
    rows = table.drop(columns=[]).replace({np.nan: None}).to_dict("index")
    return {
        "dates": [str(d.date()) for d in f.index],
        "ret": series,
        "cash": [round(float(x) * 1e8) for x in rf],
        "scale": scale,
        "codes": codes,
        "same": same,
        "best": res["best"],
        "table": rows,
        "analysis": {
            k: res[k]
            for k in (
                "effects",
                "stress_gate_credit",
                "n_trials_after",
                "pair_tests",
                "worst_stretches",
                "distinct_curves",
            )
        },
        "by_year": pd.read_csv(OUT / "switch_by_year.csv").to_dict("list"),
        "gate": gate.replace({np.nan: None}).to_dict("list"),
        "episodes": episodes,
        "made": run["made_on"],
        "drawn": date.today().isoformat(),
        "window": run["window"],
        "sessions": run["sessions"],
    }


def main() -> None:
    html = (HERE / "page_template.html").read_text()
    data = json.dumps(
        payload(), separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    html = html.replace("/*PLOTLY*/", get_plotlyjs()).replace(
        "/*DATA*/null", data.replace("</", "<\\/")
    )
    path = HERE / "components.html"
    path.write_text("\n".join(line.rstrip() for line in html.splitlines()) + "\n")
    print(path.name, round(path.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
