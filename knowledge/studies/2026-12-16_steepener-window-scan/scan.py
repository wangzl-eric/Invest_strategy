"""G155: the steepener momentum lookback scanned under plan.md (training sandbox, DX136; data to 2021-12-31).

Reuses G148's construction (../2026-12-16_eda_curve-steepener/checks.py) from the lake, no new data:
the FRED DV01-neutral steepener and the ZT/ZN futures steepener, each at 10% volatility ex ante, kept apart (DX146).
For each lookback L the position is sign(slope_m - slope_{m-L}) at month-end m, held the next month.
Writes results/grid.json and results/daily.csv.gz; logs the run in sandbox_log.jsonl. Nothing is counted.

    PYTHONPATH=. python knowledge/studies/2026-12-16_steepener-window-scan/scan.py
"""

from __future__ import annotations

import gzip
import importlib.util
import io
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
G148 = HERE.parent / "2026-12-16_eda_curve-steepener" / "checks.py"
GRID = [21, 42, 63, 84, 126, 189, 252]
TD = 252
END = "2021-12-31"
RECENT = ("2010-06-01", END)
FUT = ("2010-10-01", END)
DRAWS, SEED, LINE_Q = 2000, 155, 0.95
# cost per unit of notional traded: the repo's native futures terms (FuturesTerms.from_spec, UP-6/DX40) at stated prices
PRICE = {"ZT": 108.0, "ZN": 125.0}


def load_checks():
    spec = importlib.util.spec_from_file_location("g148_checks", G148)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def unit_cost() -> dict:
    from alpha_research.backtests.native.futures import FuturesTerms

    out = {}
    for r, s in PRICE.items():
        t = FuturesTerms.from_spec(r)
        out[r] = {
            "multiplier": t.multiplier,
            "tick": t.tick_size,
            "fee": t.fee_per_contract,
            "slippage_ticks": t.slippage_ticks,
            "price": s,
            "per_notional": t.fee_per_contract / (s * t.multiplier)
            + t.slippage_ticks * t.tick_size / s,
        }
    return out


def log(event: str, **kw) -> None:
    line = {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G155",
        "event": event,
    }
    line.update({"trial": False, "counted_look": False}, **kw)
    with open(HERE / "sandbox_log.jsonl", "a") as fh:
        fh.write(json.dumps(line) + "\n")


def monthly(r: pd.Series) -> pd.Series:
    return (1.0 + r).groupby(r.index.to_period("M")).prod() - 1.0


def sharpe(r: pd.Series) -> float:
    r = r.dropna()
    return (
        float(r.mean() / r.std() * np.sqrt(TD))
        if len(r) > 20 and r.std() > 0
        else float("nan")
    )


def stats(
    r: pd.Series, pos: pd.Series, cost: pd.Series, ief_x: pd.Series, dch: pd.Series
) -> dict:
    yrs = len(r) / TD
    out = {}
    for tag, x in (("gross", r), ("net", r - cost)):
        g = (1.0 + x).cumprod()
        cagr = float(g.iloc[-1] ** (1 / yrs) - 1)
        dd = float((g / g.cummax() - 1).min())
        s = sharpe(x)
        out[tag] = {
            "sharpe": s,
            "t": s * np.sqrt(yrs),
            "annual": cagr,
            "max_dd": dd,
            "calmar": cagr / abs(dd) if dd < 0 else float("nan"),
            "worst_month": float(monthly(x).min()),
        }
    chg = pos.diff().abs().fillna(0.0)
    out["turnover_a_year"] = float(chg.sum() / yrs)
    out["cost_a_year"] = float(cost.sum() / yrs)
    m = pd.concat({"s": monthly(r), "i": monthly(ief_x)}, axis=1).dropna()
    out["ief_beta"] = float(np.polyfit(m["i"], m["s"], 1)[0]) if len(m) > 24 else None
    out["ief_months"] = int(len(m))
    st = dch.reindex(r.index).ffill().shift(1)
    easing, hiking = st < -0.75, st > 0.75
    out["sharpe_easing"] = sharpe(r[easing])
    out["sharpe_not_easing"] = sharpe(r[~easing])
    out["sharpe_hiking"] = sharpe(r[hiking])
    out["days_easing"] = int(easing.sum())
    out["days_hiking"] = int(hiking.sum())
    return out


def luck(base: pd.Series, poss: dict, rng: np.random.Generator) -> dict:
    """Best-of-seven Sharpe of random Markov signs, each with its variant's monthly flip rate, on the same returns."""
    per = base.index.to_period("M")
    s1 = base.groupby(per).sum().to_numpy()
    s2 = (base**2).groupby(per).sum().to_numpy()
    n, nm = len(base), len(s1)
    sims = {}
    for L, pos in poss.items():
        sg = np.sign(pos.dropna().to_numpy())
        p = float(
            np.sum(sg[1:] != sg[:-1]) / (nm - 1)
        )  # sign changes of the daily path per month
        flips = rng.random((DRAWS, nm)) < p
        flips[:, 0] = False
        start = np.where(rng.random(DRAWS) < 0.5, -1.0, 1.0)[:, None]
        sign = start * np.where(np.cumsum(flips, axis=1) % 2 == 0, 1.0, -1.0)
        mean = sign @ s1 / n
        var = s2.sum() / n - mean**2
        sims[L] = {"flip_rate": p, "sharpe": mean / np.sqrt(var) * np.sqrt(TD)}
    best = np.max(np.vstack([v["sharpe"] for v in sims.values()]), axis=0)
    return {
        "best_of_seven_q95": float(np.quantile(best, LINE_Q)),
        "best_of_seven_q50": float(np.quantile(best, 0.5)),
        "single_q95": {
            str(L): float(np.quantile(v["sharpe"], LINE_Q)) for L, v in sims.items()
        },
        "flip_rate": {str(L): v["flip_rate"] for L, v in sims.items()},
        "best_hist": dict(
            zip(("counts", "edges"), (x.tolist() for x in np.histogram(best, bins=40)))
        ),
        "_sims": sims,
        "_best": best,
    }


def main() -> None:
    C = load_checks()
    ctx = C.build_context()
    st, k = ctx.st.loc[:END], ctx.k
    slope = ctx.slope.dropna().loc[:END]
    me = C.month_ends(slope.index)
    dch = (ctx.fred["DFF"] - ctx.fred["DFF"].shift(126)).loc[:END]
    uc = unit_cost()
    d2, d10 = ctx.D["D2"].shift(1), ctx.D["D10"].shift(1)
    per_k_fred = (
        uc["ZT"]["per_notional"] / d2 + uc["ZN"]["per_notional"] / d10
    ).reindex(st.index)

    # futures steepener and its leg durations (the same lines as G148's futures_steepener)
    fut = C.futures_steepener(ctx)
    kf = C.scale_ex_ante(fut)
    fs = (kf * fut).dropna().loc[:END]
    y = ctx.y.copy()
    y.index = y.index - pd.Timedelta(days=1)
    y = y.reindex(fs.index.union(y.index)).ffill().reindex(fs.index)
    y7 = y["DGS5"] + (y["DGS10"] - y["DGS5"]) * 0.4
    dzt = pd.Series(C.par_duration(2, y["DGS2"]), index=fs.index).shift(1)
    dzn = pd.Series(C.par_duration(7, y7), index=fs.index).shift(1)
    per_k_fut = uc["ZT"]["per_notional"] / dzt + uc["ZN"]["per_notional"] / dzn
    kf = kf.reindex(fs.index)

    ief = ctx.etf["ret"]["IEF"].dropna()
    cash = (ctx.fred["DTB3"] / 100.0 / TD).shift(1)
    cash.index = cash.index - pd.Timedelta(
        days=1
    )  # PIT availability -> reference date for the ETF calendar
    ief_x = (ief - cash.reindex(ief.index).ffill()).dropna().loc[:END]

    pos_f, pos_fut = {}, {}
    for L in GRID:
        sig = np.sign((slope - slope.shift(L)).loc[me]).dropna()
        pos = (
            sig.reindex(st.index).shift(1).ffill()
        )  # set at month-end m, held from the next session (as G148)
        pos_f[L] = pos
        pos_fut[L] = pos.reindex(fs.index.union(pos.index)).ffill().reindex(fs.index)
    start = max(p.first_valid_index() for p in pos_f.values())
    full = (pd.Timestamp(start).to_period("M") + 1).start_time.strftime("%Y-%m-%d")
    panels = {
        "fred_full": (st, pos_f, k.reindex(st.index) * per_k_fred, (full, END)),
        "fred_recent": (st, pos_f, k.reindex(st.index) * per_k_fred, RECENT),
        "futures": (fs, pos_fut, kf * per_k_fut, FUT),
    }
    rng = np.random.default_rng(SEED)
    res = {
        "grid": GRID,
        "unit_cost": uc,
        "periods": {},
        "luck": {},
        "built": datetime.now().isoformat(timespec="seconds"),
    }
    daily = {}
    for name, (base, poss, per_unit, (a, b)) in panels.items():
        base = base.loc[a:b]
        res["periods"][name] = {
            "from": str(base.index[0].date()),
            "to": str(base.index[-1].date()),
        }
        sub = {L: p.reindex(base.index) for L, p in poss.items()}
        rows = {}
        for L, pos in sub.items():
            r = (pos * base).fillna(0.0)
            cost = (pos.diff().abs().fillna(0.0) * per_unit.reindex(base.index)).fillna(
                0.0
            )
            rows[str(L)] = stats(r, pos, cost, ief_x, dch)
            if name != "fred_recent":
                daily[f"{name}_{L}"] = r
        lk = luck(base, sub, rng)
        best = lk.pop("_best")
        sims = lk.pop("_sims")
        for L in GRID:
            s = rows[str(L)]["gross"]["sharpe"]
            rows[str(L)]["null_pct_single"] = float(np.mean(sims[L]["sharpe"] < s))
            rows[str(L)]["null_pct_best_of_seven"] = float(np.mean(best < s))
        res["luck"][name] = lk
        res["periods"][name]["rows"] = rows
        res["periods"][name]["always_steepener"] = stats(
            base,
            pd.Series(1.0, index=base.index),
            pd.Series(0.0, index=base.index),
            ief_x,
            dch,
        )
        if name != "fred_recent":
            daily[f"{name}_always"] = base
    OUT.mkdir(exist_ok=True)
    (OUT / "grid.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    buf = io.StringIO()
    pd.DataFrame(daily).loc[:END].to_csv(
        buf, float_format="%.7g", date_format="%Y-%m-%d"
    )
    with open(OUT / "daily.csv.gz", "wb") as fh, gzip.GzipFile(
        fileobj=fh, mode="wb", mtime=0, filename=""
    ) as gz:
        gz.write(buf.getvalue().encode())
    if max(pd.DataFrame(daily).index) > pd.Timestamp(END):
        raise SystemExit("a row after 2021-12-31")
    log(
        "window_scan",
        grid=GRID,
        periods={n: [v["from"], v["to"]] for n, v in res["periods"].items()},
        luck={n: round(v["best_of_seven_q95"], 3) for n, v in res["luck"].items()},
        note="plan.md grid; FRED and futures panels kept apart (DX146)",
    )
    for name in panels:
        print(
            name,
            res["periods"][name]["from"],
            res["periods"][name]["to"],
            "luck95",
            round(res["luck"][name]["best_of_seven_q95"], 3),
        )
        for L in GRID:
            x = res["periods"][name]["rows"][str(L)]
            print(
                f"  L={L:3d} SR {x['gross']['sharpe']:+.2f} net {x['net']['sharpe']:+.2f} t {x['gross']['t']:+.2f} "
                f"dd {x['gross']['max_dd']:+.1%} turn {x['turnover_a_year']:.1f} cost {x['cost_a_year']:.4%} "
                f"beta {x['ief_beta']} ease {x['sharpe_easing']:+.2f}/{x['sharpe_not_easing']:+.2f} hike {x['sharpe_hiking']:+.2f}"
            )
        a = res["periods"][name]["always_steepener"]["gross"]
        print(f"  always SR {a['sharpe']:+.2f} dd {a['max_dd']:+.1%}")


if __name__ == "__main__":
    main()
