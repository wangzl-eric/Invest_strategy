# 2026-12-16: created by researcher session spare-4 (lead goal G142). Runs plan sections 2 and 4 only; training years only.
"""R0, the exact rebuild of both books from the module set, and the chain and failure checks of the plan. No fitting.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/r0.py

Reads G141's loaders and saved signal streams (``../2026-12-16_eda_signal-decomposition/``) and the G134 bench, whose
clock stops at 2021-12-31. Writes ``results/r0.json`` and ``results/r0_daily.csv.gz``; one line per run in
``sandbox_log.jsonl`` (DX136: not a look, not a trial).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
G141 = HERE.parent / "2026-12-16_eda_signal-decomposition"
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"
TD = 252
PASS_R2, PASS_MEAN = 0.95, 0.25  # plan section 4, written before this file ran
FAMILIES = {
    "EQ": ["EQ"],
    "DURATION": ["TERM", "TIPS"],
    "CREDIT": ["CREDIT"],
    "COMMOD": ["COMMOD"],
    "GOLD": ["GOLD"],
}
PROXIES = [
    "equity_drawdown",
    "stock_bond_corr_positive",
    "rates_rising",
    "bear_rebound",
    "vol_spike",
]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sg = load(G141 / "signals.py", "g141_signals")
PREMIA = sg.PREMIA


def record(run: str, changed: str, number) -> None:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    line = {
        "time": now,
        "run": run,
        "changed": changed,
        "read": "2006-08-01 to 2021-12-31",
        "data_to": "2021-12-31",
    }
    line["number"] = sg.clean(number)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")


def compare(y: pd.Series, x: pd.Series) -> dict:
    d = (y - x).dropna()
    y, x = y.reindex(d.index), x.reindex(d.index)
    return {
        "r2": sg.r2(y, x),
        "corr": float(y.corr(x)),
        "te": float(d.std() * np.sqrt(TD)),
        "resid_mean": float(d.mean() * TD),
        "book_mean": float(y.mean() * TD),
        "resid_share": float(d.mean() / y.mean()) if y.mean() != 0 else None,
        "n": int(len(d)),
    }


def nw_t(x: pd.Series, lags: int = 5) -> float:
    import statsmodels.api as sm

    x = x.dropna()
    fit = sm.OLS(x.to_numpy(), np.ones(len(x))).fit(
        cov_type="HAC", cov_kwds={"maxlags": lags}
    )
    return float(fit.tvalues[0])


# ------------------------------------------------------------------------------------------------ R0 (plan section 4)
def rebuild(s, books, idx: pd.DatetimeIndex) -> tuple[dict, pd.DataFrame]:
    cash = s.ctx.rf
    members = [t for ts in PREMIA.values() for t in ts]
    units = {k: sg.month_ends(s, s.unit[k]) for k in PREMIA}
    res, daily = {}, {}
    for book in ("recorded", "candidate"):
        path = s.paths[book]
        dates = path.index[path.index.isin(s.ctx.rebal)]
        pre = pd.concat([units[k].reindex(dates).fillna(0.0).mul(path.loc[dates, k], axis=0) for k in PREMIA], axis=1)  # fmt: skip
        if pre.sum(axis=1).max() <= 0:
            raise SystemExit(f"{book}: the rebuilt targets are empty")
        pre = pre.reindex(columns=members).fillna(0.0)
        g = s.gate.reindex(dates)[members].fillna(0.0)
        gbar = g.loc[g.index >= idx[0] - pd.Timedelta(days=40)].mean()
        risky = s.ctx.risky
        pre, g, gbar = pre.reindex(columns=risky, fill_value=0.0), g.reindex(columns=risky, fill_value=0.0), gbar.reindex(risky, fill_value=0.0)  # fmt: skip
        if book == "recorded":
            capped = pre.clip(upper=0.25)

            def run(w, tiers):
                return sg.passed(s, w, s.ctx.tiers if tiers else (), None)

            steps = {
                "A1 families at their average trend score": run(pre * gbar, False),
                "A2 + TREND timing": run(pre * g, False),
                "A3 + 25% cap before the score": run(capped * g, False),
                "A5 + DD tiers = R0": run(capped * g, True),
            }
            core = s.ctx.base["core"]
            core = core[core.index >= idx[0] - pd.Timedelta(days=40)]
            ref = sg.engine(
                s, core * s.gate.reindex(core.index)[core.columns].fillna(0.0)
            )
            y = books["recorded"]
        else:

            def run(w, line, cap, tiers):
                return books["_mod"].real_run(s, w, line, cap, cap, tiers).daily_returns

            steps = {
                "A1 families at their average trend score": run(
                    pre * gbar, False, False, False
                ),
                "A2 + TREND timing": run(pre * g, False, False, False),
                "A3 + 25% per ETF and 1.5x gross after the score": run(
                    pre * g, False, True, False
                ),
                "A4 + STRESS (deep VIX line)": run(pre * g, True, True, False),
                "A5 + DD tiers = R0": run(pre * g, True, True, True),
            }
            ref = books["_cand_ref"]
            y = books["candidate"]
        steps = {k: (v - cash.reindex(v.index)).reindex(idx) for k, v in steps.items()}
        r0 = steps[list(steps)[-1]]
        ref = (ref - cash.reindex(ref.index)).reindex(idx)
        y = y.reindex(idx)
        out = {
            "r0": compare(y, r0),
            "reference": compare(y, ref),
            "module_form": compare(ref, r0),
            "gbar": gbar.to_dict(),
            "notional_mean": {k: float(path.loc[dates, k].loc[dates >= idx[0] - pd.Timedelta(days=40)].mean()) for k in PREMIA},  # fmt: skip
        }
        out["pass"] = bool(
            out["r0"]["r2"] >= PASS_R2 and abs(out["r0"]["resid_share"]) <= PASS_MEAN
        )
        names = list(steps)
        attr, prev = {}, None
        for k in names:
            inc = steps[k] if prev is None else steps[k] - steps[prev]
            attr[k] = {
                "mean": float(inc.mean() * TD),
                "vol": float(inc.std() * np.sqrt(TD)),
            }
            prev = k
        attr["residual (book - R0)"] = {
            "mean": float((y - r0).mean() * TD),
            "vol": float((y - r0).std() * np.sqrt(TD)),
        }
        out["attribution"] = attr
        out["steps_r2"] = {k: sg.r2(y, v) for k, v in steps.items()}
        res[book] = out
        daily[book] = y
        daily[f"{book}|R0"] = r0
        daily[f"{book}|reference"] = ref
        for k, v in steps.items():
            daily[f"{book}|{k[:2]}"] = v
        record(f"R0 {book}", "plan section 4: modules x the book's own notionals, limits and tiers as constraints", {"r2": out["r0"]["r2"], "te": out["r0"]["te"], "resid_share": out["r0"]["resid_share"], "pass": out["pass"]})  # fmt: skip
    return res, pd.DataFrame(daily)


# ------------------------------------------------------------------------------------------------ plan section 2
def chain(s, f: pd.DataFrame, books_daily: pd.DataFrame) -> dict:
    from alpha_research.signals.regimes import regime_frame

    reg = regime_frame(
        PROXIES, research_clock="2021-12-31", start="2005-01-01"
    ).reindex(f.index)
    prem = list(PREMIA)
    bundle = f[prem].mean(axis=1)
    out: dict = {"days": {p: int((reg[p] == 1).sum()) for p in PROXIES}}

    def split(col: pd.Series, p: str) -> dict:
        on, off = col[reg[p] == 1], col[reg[p] == 0]
        return {
            "on": float(on.mean() * TD),
            "off": float(off.mean() * TD),
            "t_on": nw_t(on),
            "n_on": int(len(on)),
        }

    w = f.loc["2008-09-01":"2008-11-30"]
    out["C1"] = {k: float((1 + w[k]).prod() - 1) for k in prem}
    out["C2"] = {k: split(f[k], "equity_drawdown") for k in prem}
    members = [t for ts in PREMIA.values() for t in ts]
    me = (
        s.gate.reindex(s.ctx.rebal)[members]
        .mean(axis=1)
        .loc[f.index[0] : f.index[-1]]
        .dropna()
    )
    st = reg["equity_drawdown"].reindex(me.index)
    out["C3"] = {"score_drawdown": float(me[st == 1].mean()), "score_other": float(me[st == 0].mean()), "n_drawdown": int((st == 1).sum())}  # fmt: skip
    out["C4"] = {k: {"excess": float(f[k].mean() * TD), "t": nw_t(f[k])} for k in prem}
    out["C4"]["bundle"] = {"excess": float(bundle.mean() * TD), "t": nw_t(bundle)}

    def avg_corr(x: pd.DataFrame) -> float:
        c = x.corr().to_numpy()
        return float(c[np.triu_indices_from(c, 1)].mean())

    on, off = reg["stock_bond_corr_positive"] == 1, reg["stock_bond_corr_positive"] == 0

    def sharpe(x):
        return float(x.mean() / x.std() * np.sqrt(TD))

    out["F1"] = {"corr_on": avg_corr(f.loc[on, prem]), "corr_off": avg_corr(f.loc[off, prem]), "bundle_sharpe_on": sharpe(bundle[on]), "bundle_sharpe_off": sharpe(bundle[off])}  # fmt: skip
    out["F2"] = {k: split(f[k], "rates_rising") for k in ("TERM", "TIPS", "CREDIT")}
    out["F3"] = split(f["TREND"], "bear_rebound")
    spike = f["TREND"][reg["vol_spike"] == 1]
    slow = f["TREND"][(reg["equity_drawdown"] == 1) & (reg["vol_spike"] == 0)]
    out["F4"] = {"spike_mean": float(spike.mean() * TD), "spike_t": nw_t(spike), "slow_drawdown_mean": float(slow.mean() * TD), "slow_t": nw_t(slow), "n_spike": int(len(spike))}  # fmt: skip
    dd = (reg["equity_drawdown"] == 1).astype(int)
    on_days = np.flatnonzero(dd.to_numpy())
    spells, last = [], None
    for i in on_days:
        if last is None or i - last > 63:
            spells.append(str(f.index[i].date()))
        last = i
    out["F5"] = {"spells": len(spells), "starts": spells}
    # P2 cross-check: each book on the modules (no constant), the overlays as they are written in G141
    import statsmodels.api as sm

    cols = [*prem, "TREND", "STRESS", "DD"]
    out["P2"] = {}
    for book in ("recorded", "candidate"):
        y = books_daily[book].reindex(f.index).dropna()
        fit = sm.OLS(y.to_numpy(), f.loc[y.index, cols].to_numpy()).fit(
            cov_type="HAC", cov_kwds={"maxlags": 5}
        )
        out["P2"][book] = {"r2": float(1 - fit.ssr / ((y - y.mean()) ** 2).sum()), "beta": dict(zip(cols, map(float, fit.params))), "t": dict(zip(cols, map(float, fit.tvalues)))}  # fmt: skip
    record("chain and failure checks", "plan section 2 rows C1-C4, F1-F5, P2 on G141's saved streams", {"F5_spells": len(spells), "bundle_excess": out["C4"]["bundle"]["excess"]})  # fmt: skip
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    s = sg.setup()
    sg.notionals(s)  # sets s.paths: each book's own sleeve notionals before the score
    f = pd.read_csv(
        G141 / "results" / "daily.csv.gz", index_col="date", parse_dates=True
    )
    idx = f.index
    bk = sg.load_module(sg.BEST / "books.py", "g137_books")
    raw = bk.parts(s)
    base, k = bk.shaped(s, raw, "10|fixed|all|on", True)
    cand_ref = bk.real_run(s, k * base, True, True, True, True).daily_returns
    record(
        "reference candidate",
        "the G137 candidate's own targets through its own run (plumbing)",
        {"k": k},
    )
    books = {
        "recorded": s.saved["trend"] - s.saved["cash"],
        "candidate": s.cand["candidate"] - s.cand["cash"],
        "_mod": bk,
        "_cand_ref": cand_ref,
    }
    res, daily = rebuild(s, books, idx)
    res["chain"] = chain(s, f, daily)
    res["window"] = [str(idx[0].date()), str(idx[-1].date())]
    res["pass_line"] = {"r2": PASS_R2, "resid_share": PASS_MEAN}
    s.b.locked(daily)
    (OUT / "r0.json").write_text(
        json.dumps(sg.clean(res), indent=1, ensure_ascii=False)
    )
    daily.round(8).to_csv(
        OUT / "r0_daily.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    for b in ("recorded", "candidate"):
        print(
            b,
            {x: round(v, 4) for x, v in res[b]["r0"].items() if isinstance(v, float)},
            "pass",
            res[b]["pass"],
        )
        print(
            "   reference",
            round(res[b]["reference"]["r2"], 4),
            "module form",
            round(res[b]["module_form"]["r2"], 4),
        )


if __name__ == "__main__":
    main()
