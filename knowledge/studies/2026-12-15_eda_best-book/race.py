# 2026-12-15: created by researcher base-book-components (lead goal G137). Plan: eda_plan.md, section 5B (committed first).
"""Does volatility inside the futures day forecast the ETFs' volatility better than daily closes do? Training years only.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/race.py      # results/race.json

Every year is forecast by a model that has not seen it. No return is forecast. Sandbox (DX136): no trial, no ledger row.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"
BENCH = HERE.parent / "2026-12-13_train_bench" / "bench.py"
FIRST = "2011-01-03"  # first decision that has its table inputs
TD, HORIZONS = 252, (5, 10, 21)
ROOT = {"SPY": "ES", "IWM": "ES", "EFA": "ES", "EEM": "ES", "EWJ": "ES"}
ROOT |= {"IEF": "ZN", "TLT": "ZN", "GLD": "GC", "USO": "CL"}
GROUPS = {
    "stocks": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "treasuries": ["IEF", "TLT"],
    "gold": ["GLD"],
    "oil": ["USO"],
}
CLOSES = ["c5", "c21", "c63"]
TABLE = ["t1", "t5", "t22", "overnight"]
MODELS = {  # inputs; fitted=False: only the level is set on the training years
    "std63": (["std63"], False),
    "ewma20": (["ewma20"], False),
    "closes": (CLOSES, True),
    "table": (TABLE, True),
    "both": (CLOSES + TABLE, True),
    "ewma20_ratio": (["ewma20", "ratio"], True),
}
FAST = {  # the same, with the row of the decision day itself
    "table_fast": ([x + "_fast" for x in TABLE], True),
    "both_fast": (CLOSES + [x + "_fast" for x in TABLE], True),
}
EMBARGO = 63  # sessions after the year left out whose inputs still reach into it


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def clean(v):
    """Plain numbers for json."""
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(x) for x in v]
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 6)
    return v


def record(run: str, changed: str, read: str, number) -> None:
    """One line per variant. The same run with the same number is not written twice."""
    past = [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
    line = {"run": run, "changed": changed, "read": read, "data_to": "2021-12-31"}
    line = json.loads(json.dumps({**line, "number": clean(number)}))
    if any({k: x[k] for k in line} == line for x in past):
        return
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": now, **line}, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------------------------------------ inputs and outcome
def ahead(r: pd.Series, h: int) -> pd.Series:
    """Variance a year of the next ``h`` sessions, seen from each close; blank when the data end before them."""
    return (TD / h) * (r**2).rolling(h).sum().shift(-h)


def closes_inputs(r: pd.Series) -> pd.DataFrame:
    """Log volatility from daily returns up to each close."""
    sq = r**2
    out = {f"c{w}": TD * sq.rolling(w).mean() for w in (5, 21, 63)}
    out["ewma20"] = TD * sq.ewm(halflife=20, min_periods=63).mean()
    out["std63"] = TD * r.rolling(63).var()
    return 0.5 * np.log(pd.DataFrame(out).where(lambda x: x > 0))


def table_inputs(rows: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Log volatility from the futures table, on the row's own date (not yet lagged). Nothing is filled in."""
    x = rows.set_index("date").reindex(sessions)
    night = TD * x["overnight_return"] ** 2
    v = x["realized_vol"] ** 2 + night
    out = pd.DataFrame({"t1": v})
    for w, least in ((5, 4), (22, 15)):
        out[f"t{w}"] = v.rolling(w, min_periods=least).mean()
    out = 0.5 * np.log(out.where(out > 0))
    out["overnight"] = night.where(v.notna()).rolling(22, min_periods=15).sum()
    out["overnight"] /= v.rolling(22, min_periods=15).sum()
    out["ratio"] = np.log(x["realized_vol_ratio"])
    return out.where(v.notna())


def panel(
    r: pd.Series, rows: pd.DataFrame | None, sessions: pd.DatetimeIndex
) -> pd.DataFrame:
    """Every input of one ETF as known at each close: closes to the same day, the table to the session before."""
    out = closes_inputs(r)
    if rows is not None:
        t = table_inputs(rows, sessions)
        out = out.join(t.shift(1)).join(t.add_suffix("_fast"))
    return out


# ------------------------------------------------------------------------------------------------ the race
def training(days: pd.DatetimeIndex, year: int, h: int) -> np.ndarray:
    """Days to fit on when ``year`` is left out: no outcome and no input of theirs reaches into it."""
    inside = np.flatnonzero(days.year == year)
    keep = np.ones(len(days), bool)
    keep[max(inside[0] - h, 0) : inside[-1] + 1 + EMBARGO] = False
    return keep


def fit(x: np.ndarray, y: np.ndarray, v: np.ndarray, fitted: bool) -> dict:
    """Least squares with a constant (or the level alone), and the factor that makes the variance right on average."""
    if fitted:
        b = np.linalg.lstsq(np.c_[np.ones(len(x)), x], y, rcond=None)[0]
    else:
        b = np.r_[(y - x[:, 0]).mean(), 1.0]
    said = b[0] + x @ b[1:]
    return {"b": b, "c": float((v / np.exp(2 * said)).mean()), "mean": float(y.mean())}


def say(m: dict, x: np.ndarray) -> np.ndarray:
    return m["b"][0] + x @ m["b"][1:]


def run_one(
    p: pd.DataFrame, r: pd.Series, h: int, models: dict, need: list[str]
) -> pd.DataFrame:
    """Out-of-year and in-sample forecasts of one ETF at one horizon on the window, wherever the inputs exist.

    Scored rows need every input in ``need``, so that all models are read on the same days.
    """
    v = ahead(r, h).reindex(p.index)
    y = 0.5 * np.log(v.where(v > 0))
    days = p.index
    ok = (p[need].notna().all(axis=1) & y.notna()).to_numpy()
    out = {"v": v, "y": y, "scored": pd.Series(ok, index=days)}
    for name, (cols, fitted) in models.items():
        x = p[cols].to_numpy(float)
        has = np.isfinite(x).all(axis=1)
        for tag in ("out", "in"):
            said, var, mean = (np.full(len(days), np.nan) for _ in range(3))
            for year in sorted(set(days.year)) if tag == "out" else [None]:
                use = ok & has
                at = has if year is None else has & (days.year == year)
                if year is not None:
                    use = use & training(days, year, h)
                if use.sum() < 250:
                    continue
                m = fit(x[use], y.to_numpy()[use], v.to_numpy()[use], fitted)
                said[at] = say(m, x[at])
                var[at], mean[at] = m["c"] * np.exp(2 * said[at]), m["mean"]
            out[f"{name}|{tag}|said"] = said
            out[f"{name}|{tag}|var"] = var
            out[f"{name}|{tag}|mean"] = mean
    return pd.DataFrame(out, index=days)


def qlike(v, f):
    """Twice the volatility forecast costs 1.61, half of it 0.64, exactly right 0."""
    q = v / f
    return q - np.log(q) - 1


def nw_t(x: np.ndarray, lags: int = 3) -> float:
    """t of a mean with Newey-West errors."""
    x = np.asarray(x, float)
    e, n = x - x.mean(), len(x)
    s = (e @ e) / n
    for k in range(1, lags + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean() / np.sqrt(s / n))


def score(runs: dict[str, pd.DataFrame], models: dict, no_2020: bool = False) -> dict:
    """Per model: R-squared out of year and in sample, mean QLIKE, share of days with over twice the volatility forecast."""
    out = {}
    for name in models:
        row = {}
        for tag in ("out", "in"):
            err = tot = 0.0
            loss, twice = [], []
            for f in runs.values():
                g = f[f["scored"]]
                if no_2020:
                    g = g[g.index.year != 2020]
                g = g[g[f"{name}|{tag}|var"].notna()]
                err += float(((g["y"] - g[f"{name}|{tag}|said"]) ** 2).sum())
                tot += float(((g["y"] - g[f"{name}|{tag}|mean"]) ** 2).sum())
                q = g["v"] / g[f"{name}|{tag}|var"]
                loss.append(float((q - np.log(q) - 1).mean()))
                twice.append(float((q > 4).mean()))
            row[tag] = {
                "r2": 1 - err / tot,
                "qlike": float(np.mean(loss)),
                "twice": float(np.mean(twice)),
            }
        out[name] = row
    return out


def gain(runs: dict[str, pd.DataFrame], better: str, than: str) -> dict:
    """``better`` against ``than``: how much lower the loss is, its t over months, years won, and the same without 2020."""
    d, base = [], []
    for f in runs.values():
        g = f[f["scored"]]
        a = qlike(g["v"], g[f"{better}|out|var"])
        b = qlike(g["v"], g[f"{than}|out|var"])
        d.append(b - a)
        base.append(b)
    d = pd.concat(d, axis=1).mean(axis=1).dropna()
    base = pd.concat(base, axis=1).mean(axis=1).dropna()
    month = d.groupby(d.index.to_period("M")).mean()
    year = d.groupby(d.index.year).mean()
    rest = d[d.index.year != 2020]
    m_rest = rest.groupby(rest.index.to_period("M")).mean()
    res = {
        "lower_by": float(d.mean() / base.mean()),
        "t": nw_t(month.to_numpy()),
        "years_won": int((year > 0).sum()),
        "years": int(len(year)),
        "lower_by_no_2020": float(rest.mean() / base[base.index.year != 2020].mean()),
        "t_no_2020": nw_t(m_rest.to_numpy()),
        "by_year": {int(k): float(v) for k, v in year.items()},
    }
    met = [res["t"] >= 1.645, res["years_won"] >= 7, res["lower_by_no_2020"] > 0]
    res["verdict"] = (
        "no"
        if res["lower_by"] <= 0 or not any(met)
        else ("yes" if all(met) else "in part")
    )
    return res


def hac(x: np.ndarray, y: np.ndarray, lags: int) -> tuple[np.ndarray, np.ndarray]:
    """Least-squares coefficients with a constant, and their Newey-West errors."""
    x = np.c_[np.ones(len(x)), x]
    inv = np.linalg.inv(x.T @ x)
    b = inv @ x.T @ y
    u = x * (y - x @ b)[:, None]
    s = u.T @ u
    for k in range(1, lags + 1):
        g = u[k:].T @ u[:-k]
        s += (1 - k / (lags + 1)) * (g + g.T)
    return b, np.sqrt(np.diag(inv @ s @ inv))


def setup() -> SimpleNamespace:
    """The bench, the table and every ETF's inputs. Everything ends at the bench's clock, 2021-12-31."""
    from alpha_research.quant_data.futures import flow_features as ff
    from knowledge.shared.eda.data import load_fred

    b = load_module(BENCH, "g134_bench")
    ctx = b.load()
    days = ctx.universe.index
    raw = ff.read_table(sorted(set(ROOT.values())), end=b.CLOCK)
    b.locked(raw.set_index("date"))
    tables = {r: g.reset_index(drop=True) for r, g in raw.groupby("root")}
    ret = ctx.universe.ffill().pct_change(fill_method=None)
    vix = load_fred(["VIXCLS"], on=days, clock=str(b.CLOCK.date()))["VIXCLS"]
    window = days[days >= pd.Timestamp(FIRST)]
    panels = {}
    for t in ctx.risky:
        p = panel(ret[t], tables.get(ROOT.get(t)), days)
        p["vix"] = np.log(vix / 100)
        panels[t] = p
    return SimpleNamespace(
        b=b,
        ctx=ctx,
        days=days,
        window=window,
        ret=ret,
        tables=tables,
        panels=panels,
        vix=vix,
    )


def races(s, models: dict = MODELS, need: list[str] | None = None) -> dict:
    """{(ETF, horizon): forecasts} for the nine ETFs that have a future."""
    need = need or CLOSES + ["std63", "ewma20", "ratio"] + TABLE
    return {
        (t, h): run_one(s.panels[t].loc[s.window], s.ret[t], h, models, need)
        for t in ROOT
        for h in HORIZONS
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    s = setup()
    runs = races(s)
    res: dict = {
        "window": [str(s.window[0].date()), str(s.window[-1].date())],
        "scores": {},
        "gains": {},
        "by_etf": {},
        "scored_days": {
            f"{t}|{h}": int(f["scored"].sum()) for (t, h), f in runs.items()
        },
    }
    pairs = [("both", "closes"), ("table", "closes"), ("both", "std63"), ("closes", "std63"), ("ewma20_ratio", "ewma20")]  # fmt: skip
    for g, names in GROUPS.items():
        for h in HORIZONS:
            part = {t: runs[(t, h)] for t in names}
            res["scores"][f"{g}|{h}"] = {
                "all": score(part, MODELS),
                "no_2020": score(part, MODELS, no_2020=True),
            }
            res["gains"][f"{g}|{h}"] = {
                f"{a} - {b}": gain(part, a, b) for a, b in pairs
            }
            for m in MODELS:
                one = res["scores"][f"{g}|{h}"]["all"][m]["out"]
                record(f"race {g} {h} {m}", "forecast of volatility, one year left out at a time", "R-squared and QLIKE out of year, 2011-2021", one)  # fmt: skip
    for t in ROOT:
        for h in HORIZONS:
            x = gain({t: runs[(t, h)]}, "both", "closes")
            res["by_etf"][f"{t}|{h}"] = {k: x[k] for k in ("lower_by", "t", "years_won", "verdict")}  # fmt: skip

    # one session fresher; and with VIX known
    need = CLOSES + TABLE + [x + "_fast" for x in TABLE]
    quick = {"closes": MODELS["closes"], "both": MODELS["both"], **FAST}
    res["faster"] = {}
    for g, names in GROUPS.items():
        for h in HORIZONS:
            part = {t: run_one(s.panels[t].loc[s.window], s.ret[t], h, quick, need) for t in names}  # fmt: skip
            res["faster"][f"{g}|{h}"] = {
                "as_used": gain(part, "both", "closes"),
                "fresher": gain(part, "both_fast", "closes"),
            }
            record(f"race {g} {h} fresher row", "table row of the decision day itself", "QLIKE against closes", res["faster"][f"{g}|{h}"]["fresher"]["lower_by"])  # fmt: skip
    v = {
        "vix": (["vix"], True),
        "closes_vix": (CLOSES + ["vix"], True),
        "both_vix": (CLOSES + TABLE + ["vix"], True),
        "both": MODELS["both"],
        "closes": MODELS["closes"],
    }
    res["vix"] = {}
    for h in HORIZONS:
        part = {"SPY": run_one(s.panels["SPY"].loc[s.window], s.ret["SPY"], h, v, CLOSES + TABLE + ["vix"])}  # fmt: skip
        res["vix"][str(h)] = {
            "scores": score(part, v),
            "table_on_top": gain(part, "both_vix", "closes_vix"),
            "vix_on_top": gain(part, "closes_vix", "closes"),
        }
        record(f"race SPY {h} with VIX", "VIX among the inputs", "QLIKE of both+VIX against closes+VIX", res["vix"][str(h)]["table_on_top"]["lower_by"])  # fmt: skip

    # P2: coefficients; P8: how alike the forecasts are
    res["coefficients"] = {}
    for t in ("SPY", "TLT", "GLD", "USO"):
        for h in (5, 21):
            f = runs[(t, h)]
            g = f["scored"]
            cols = CLOSES + TABLE
            x = s.panels[t].loc[s.window][cols][g].to_numpy(float)
            b, se = hac(x, f["y"][g].to_numpy(), 2 * h)
            res["coefficients"][f"{t}|{h}"] = {c: [float(b[i + 1]), float(se[i + 1])] for i, c in enumerate(cols)}  # fmt: skip
    f = runs[("SPY", 21)]
    like = pd.DataFrame({m: f[f"{m}|out|said"] for m in MODELS})
    like["vix"] = s.panels["SPY"].loc[s.window]["vix"]
    res["alike"] = like[f["scored"]].corr().round(3).to_dict()

    # P1: coverage, and the futures' volatility beside the fund's
    res["coverage"] = {}
    for root, t in (("ES", "SPY"), ("ZN", "IEF"), ("GC", "GLD"), ("CL", "USO")):
        p = s.panels[t].loc[s.window]
        own = 0.5 * np.log(TD * (s.ret[t] ** 2).rolling(22).mean()).loc[s.window]
        both_there = p["t22"].notna() & own.notna()
        res["coverage"][root] = {
            "fund": t,
            "first": str(s.tables[root]["date"].min().date()),
            "missing": float(p["t1"].isna().mean()),
            "same_22_days": float(p["t22"][both_there].corr(own.shift(1)[both_there])),
            "ratio": float(np.exp((p["t22"] - own.shift(1))[both_there].median())),
        }

    # curves for the page: SPY, 21 sessions
    keep = f[["v", "scored"] + [f"{m}|out|var" for m in ("std63", "closes", "both")]]
    keep = 100 * np.sqrt(keep.drop(columns="scored")).where(keep["scored"])
    keep.columns = ["came", "std63", "closes", "both"]
    keep.index.name = "date"
    s.b.module(s.b.G120, "variants").write_gz(keep, OUT / "spy_vol.csv.gz")
    (OUT / "race.json").write_text(json.dumps(clean(res), indent=1) + "\n")
    for k, x in res["gains"].items():
        a, b2 = x["both - closes"], x["both - std63"]
        o = res["scores"][k]["all"]
        print(f"{k:14s} R2 std63 {o['std63']['out']['r2']:.2f} closes {o['closes']['out']['r2']:.2f} table {o['table']['out']['r2']:.2f} both {o['both']['out']['r2']:.2f} | both vs closes {100 * a['lower_by']:+.1f}% t {a['t']:+.2f} yrs {a['years_won']} no2020 {100 * a['lower_by_no_2020']:+.1f}% {a['verdict']} | vs std63 {100 * b2['lower_by']:+.1f}% t {b2['t']:+.2f}")  # fmt: skip


if __name__ == "__main__":
    main()
