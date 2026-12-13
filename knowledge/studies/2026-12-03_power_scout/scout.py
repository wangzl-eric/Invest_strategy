# 2026-12-03: created by researcher ml-signal-demo, plan G42 (RF-TEAM power scout). Follows scout_plan.md.
"""G42 power scout: planted-run power of six lenses through their own pipelines (scout_plan.md).

SIMULATED WORLDS ONLY. Real data to 2021-12-31 shapes the worlds (first live date, mean and vol of
daily returns, top-5 principal components of the correlation, the cross-sectional spread of
h-session returns). No score is ever paired with a real forward return.

    python knowledge/studies/2026-12-03_power_scout/scout.py shape          # facts -> data/shape.pkl
    python knowledge/studies/2026-12-03_power_scout/scout.py run --workers 8
"""

from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DATA = HERE / "data"
CLOCK = "2021-12-31"
K_FACTORS = 5
GARCH = dict(alpha=0.08, beta=0.90)  # the G39 values
DF = 5
N_NULL, N_POWER = 200, 20
ROOTS = ["CL", "NG", "GC", "SI", "HG", "ZC", "ZS", "ZW", "ES", "NQ", "RTY", "ZN"]

# scout_plan.md section 2, fixed before any run
LENSES = {
    "L1": dict(
        name="XS 12-1 momentum, 114 ETFs",
        panel="etf",
        test="xs",
        h=21,
        score="mom",
        ic=0.020,
    ),
    "L2": dict(
        name="XS 5-day reversal, 114 ETFs",
        panel="etf",
        test="xs",
        h=5,
        score="rev",
        ic=0.010,
    ),
    "L3": dict(
        name="neg. skew within class, 104 core",
        panel="core",
        test="xs_class",
        h=21,
        score="negskew",
        ic=0.015,
    ),
    "L4": dict(
        name="futures carry XS, 12 roots",
        panel="fut",
        test="xs_ls",
        h=21,
        score="ar1",
        ic=0.020,
        phi=0.90,
    ),
    "L5": dict(
        name="futures TS 12-1 momentum, 12 roots",
        panel="fut",
        test="ts",
        h=21,
        score="tsmom",
        ic=0.030,
    ),
    "L6": dict(
        name="near 52-week high, 114 ETFs",
        panel="etf",
        test="xs",
        h=21,
        score="high52",
        ic=0.018,
    ),
}


# ---------------------------------------------------------------- shaping (real data, descriptive only)
def lake_etfs() -> list:
    from alpha_research.quant_data.lake import _lake_root

    d = _lake_root() / "yfinance" / "bars" / "etf_us" / "1d"
    return sorted(
        p.name.split("=", 1)[1] for p in d.iterdir() if p.name.startswith("symbol=")
    )


def _facts(ret: pd.DataFrame, start: str, classes: pd.Series | None = None) -> dict:
    ret = ret.loc[start:CLOCK].dropna(how="all", axis=1)
    first = ret.apply(lambda c: c.first_valid_index())
    corr = ret.corr(min_periods=250).fillna(0.0).to_numpy().copy()
    np.fill_diagonal(corr, 1.0)
    lam, vec = np.linalg.eigh(corr)
    lam, vec = lam[::-1].clip(min=0), vec[:, ::-1]
    load = vec[:, :K_FACTORS] * np.sqrt(lam[:K_FACTORS])
    idio = (1 - (load**2).sum(axis=1)).clip(min=0.05)
    model = load @ load.T + np.diag(idio)
    d = np.sqrt(np.diag(model))
    model = model / np.outer(d, d)
    ev = np.linalg.eigvalsh(model)
    n = len(ev)
    c = np.eye(n) - 1.0 / n  # cross-sectionally demeaned
    ev_xs = np.linalg.eigvalsh(c @ model @ c)[1:]
    sxs = {}
    for h in (5, 21):
        blk = np.log1p(ret).rolling(h).sum().iloc[h - 1 :: h]
        if classes is not None:
            cl = classes.reindex(blk.columns)
            blk = blk - blk.T.groupby(cl).transform("mean").T
        sxs[h] = float(blk.std(axis=1).median())
    return {
        "index": ret.index,
        "cols": list(ret.columns),
        "first": first,
        "mu": ret.mean(),
        "vol": ret.std(),
        "load": load / d[:, None],
        "idio": idio / d**2,
        "n_eff": float(ev.sum() ** 2 / (ev**2).sum()),
        "n_eff_xs": float(ev_xs.sum() ** 2 / (ev_xs**2).sum()),
        "top_eig_share": float(lam[0] / lam.sum()),
        "s_xs": sxs,
        "classes": classes.reindex(ret.columns) if classes is not None else None,
    }


def shape():
    sys.path.insert(0, str(REPO / "knowledge/studies/2026-12-03_eda_etf_daily_timing"))
    from checks import core_universe

    from alpha_research.quant_data.futures.continuous import continuous
    from alpha_research.quant_data.futures.returns import continuous_returns
    from knowledge.shared.eda.data import load_etf_panel

    tick = lake_etfs()
    etf = load_etf_panel(tick, start="2005-01-01", clock=CLOCK)["ret"]
    core = core_universe()
    fut = {}
    for r in ROOTS:
        # dated="available": the index this study was recorded on (G111)
        cs = continuous(r, start="2010-01-01", end=CLOCK)
        fut[r] = continuous_returns(cs, dated="available")
    fut = pd.DataFrame(fut).loc[:CLOCK]
    fut = fut.where(
        fut.abs() < 0.5
    )  # roll artefacts: a held contract does not move 50% in a day
    facts = {
        "etf": _facts(etf, "2006-01-01"),
        "core": _facts(etf[list(core.index)], "2006-01-01", core),
        "fut": _facts(fut, "2010-06-07"),
    }
    DATA.mkdir(exist_ok=True)
    (DATA / "shape.pkl").write_bytes(pickle.dumps(facts))
    summ = {
        k: {
            "n_names": len(v["cols"]),
            "sessions": len(v["index"]),
            "start": str(v["index"][0].date()),
            "end": str(v["index"][-1].date()),
            "n_eff": round(v["n_eff"], 2),
            "n_eff_xs_demeaned": round(v["n_eff_xs"], 2),
            "top_eigen_share": round(v["top_eig_share"], 3),
            "median_xs_sd_5": round(v["s_xs"][5], 4),
            "median_xs_sd_21": round(v["s_xs"][21], 4),
            "median_daily_vol": round(float(v["vol"].median()), 4),
        }
        for k, v in facts.items()
    }
    (DATA / "shape_summary.json").write_text(json.dumps(summ, indent=2) + "\n")
    print(json.dumps(summ, indent=1))


# ---------------------------------------------------------------- one world
def simulate(f: dict, rng) -> np.ndarray:
    T, N = len(f["index"]), len(f["cols"])
    a, b = GARCH["alpha"], GARCH["beta"]
    scale = np.sqrt((DF - 2) / DF)
    fs = rng.standard_t(DF, size=(T, K_FACTORS)) * scale
    es = rng.standard_t(DF, size=(T, N)) * scale
    hvar = np.empty(T)
    hv = 1.0
    for t in range(
        T
    ):  # a common GARCH(1,1) multiplier, unit mean, driven by the first factor
        hvar[t] = hv
        hv = (1 - a - b) + a * hv * fs[t, 0] ** 2 + b * hv
    z = (fs @ f["load"].T + es * np.sqrt(f["idio"])) * np.sqrt(hvar)[:, None]
    r = f["mu"].to_numpy() + f["vol"].to_numpy() * z
    pos = np.searchsorted(f["index"], f["first"].to_numpy())
    r[np.arange(T)[:, None] < pos[None, :]] = np.nan
    return r


def _rankz(x: np.ndarray) -> np.ndarray:
    o = np.full_like(x, np.nan)
    m = np.isfinite(x)
    if m.sum() < 3:
        return o
    rk = pd.Series(x[m]).rank().to_numpy()
    o[m] = (rk - rk.mean()) / rk.std()
    return o


def _skew(w: np.ndarray) -> np.ndarray:
    m = w.mean(axis=0)
    s = w.std(axis=0)
    return ((w - m) ** 3).mean(axis=0) / np.where(s > 0, s**3, np.nan)


def nw_t(x: np.ndarray, lags: int) -> float:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 10:
        return np.nan
    u = x - x.mean()
    s = u @ u / n
    for k in range(1, lags + 1):
        s += 2 * (1 - k / (lags + 1)) * (u[k:] @ u[:-k]) / n
    return float(x.mean() / np.sqrt(s / n))


def alpha_t(y: np.ndarray, x: np.ndarray, lags: int) -> float:
    m = np.isfinite(y) & np.isfinite(x)
    y, x = y[m], x[m]
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    n = len(y)
    g = X * e[:, None]
    S = g.T @ g / n
    for k in range(1, lags + 1):
        w = 1 - k / (lags + 1)
        G = g[k:].T @ g[:-k] / n
        S += w * (G + G.T)
    Q = np.linalg.inv(X.T @ X / n)
    V = Q @ S @ Q / n
    return float(beta[0] / np.sqrt(V[0, 0]))


def world(args) -> dict:
    lens_id, k, seed, f = args
    L = LENSES[lens_id]
    rng = np.random.default_rng(seed)
    r = simulate(f, rng)
    T, N = r.shape
    h = L["h"]
    vol = f["vol"].to_numpy()
    cls = f["classes"].to_numpy() if f["classes"] is not None else None
    S = f["s_xs"][h]
    lr = np.log1p(np.nan_to_num(r, nan=0.0))
    ar = rng.standard_normal(N) if L["score"] == "ar1" else None
    blocks = range(252, T - h, h)
    ics, books, bases, used = [], [], [], []
    for i in blocks:
        live = np.isfinite(r[i - 251 : i + h + 1]).all(axis=0)
        if live.sum() < 5:
            continue
        logp = np.cumsum(
            lr[: i + 1], axis=0
        )  # through the block date (planting so far included)
        sc = L["score"]
        if sc in ("mom", "tsmom"):
            s = logp[i - 21] - logp[i - 252]
        elif sc == "rev":
            s = -(logp[i] - logp[i - 5])
        elif sc == "high52":
            s = logp[i] - logp[i - 251 : i + 1].max(axis=0)
        elif sc == "negskew":
            s = -_skew(lr[i - 251 : i + 1])
        else:  # ar1, persistence phi per block
            phi = L["phi"]
            ar = phi * ar + np.sqrt(1 - phi**2) * rng.standard_normal(N)
            s = ar.copy()
        s = np.where(live, s, np.nan)
        if L["test"] == "ts":
            z = s / (vol * np.sqrt(231))
            z = z / np.sqrt(np.nanmean(z**2))
            unit = vol * np.sqrt(h)
        elif L["test"] == "xs_class":
            z = np.full(N, np.nan)
            for c in np.unique(cls[live]):
                m = live & (cls == c)
                if m.sum() >= 3:
                    z[m] = _rankz(s[m])
            unit = np.full(N, S)
        else:
            z = _rankz(s)
            unit = np.full(N, S)
        m = np.isfinite(z)
        if m.sum() < 5:
            continue
        # plant: drift over the next h sessions
        if k:
            add = np.where(m, k * z * unit / h, 0.0)
            r[i + 1 : i + h + 1] += add
            lr[i + 1 : i + h + 1] = np.log1p(
                np.nan_to_num(r[i + 1 : i + h + 1], nan=0.0)
            )
        fwd = lr[i + 1 : i + h + 1].sum(axis=0)
        if L["test"] == "ts":
            ics.append(float(np.mean(z[m] * fwd[m] / unit[m])))
        elif L["test"] == "xs_class":
            fd = fwd.copy()
            for c in np.unique(cls[m]):
                mm = m & (cls == c)
                fd[mm] = fwd[mm] - fwd[mm].mean()
            ics.append(
                float(np.corrcoef(z[m], _rankz(np.where(m, fd, np.nan))[m])[0, 1])
            )
        else:
            ics.append(
                float(np.corrcoef(z[m], _rankz(np.where(m, fwd, np.nan))[m])[0, 1])
            )
        day = r[i + 1 : i + h + 1][:, m]
        zz = z[m]
        top = zz >= np.quantile(zz, 2 / 3)
        bot = zz <= np.quantile(zz, 1 / 3)
        if L["test"] == "ts":
            bk = (day * np.sign(zz)).mean(axis=1)
        elif L["test"] == "xs_ls":
            bk = day[:, top].mean(axis=1) - day[:, bot].mean(axis=1)
        else:
            bk = day[:, top].mean(axis=1)
        books.append(bk)
        bases.append(day.mean(axis=1))
        used.append(int(m.sum()))
    ics = np.array(ics)
    bk, bs = np.concatenate(books), np.concatenate(bases)
    return {
        "lens": lens_id,
        "k": k,
        "seed": seed,
        "ic_mean": float(np.nanmean(ics)),
        "ic_t": nw_t(ics, 2),
        "book_t": alpha_t(bk, bs, h),
        "n_blocks": len(ics),
        "names_avg": float(np.mean(used)),
    }


def wilson(p, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    d = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / d
    w = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return (max(0.0, c - w), min(1.0, c + w))


def run(workers: int):
    facts = pickle.loads((DATA / "shape.pkl").read_bytes())
    jobs = []
    for lid, L in LENSES.items():
        f = facts[L["panel"]]
        for s in range(N_NULL):
            jobs.append((lid, 0.0, 1000 + s, f))
        for mult in (1, 2):
            for s in range(N_POWER):
                jobs.append((lid, L["ic"] * mult, 5000 * mult + s, f))
    t0 = time.time()
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(world, jobs, chunksize=4))
    runs = pd.DataFrame(rows)
    runs.to_csv(DATA / "scout_runs.csv", index=False, float_format="%.6g")
    out = []
    for lid, L in LENSES.items():
        g = runs[runs.lens == lid]
        null = g[g.k == 0]
        ic_bar, bk_bar = null.ic_t.quantile(0.95), null.book_t.quantile(0.95)
        for lab, kk, sub in (
            ("0", 0.0, null.iloc[:N_POWER]),
            ("plausible", L["ic"], g[np.isclose(g.k, L["ic"])]),
            ("twice", 2 * L["ic"], g[np.isclose(g.k, 2 * L["ic"])]),
        ):
            both = ((sub.ic_t > ic_bar) & (sub.book_t > bk_bar)).mean()
            lo, hi = wilson(both, len(sub))
            out.append(
                {
                    "lens": lid,
                    "name": L["name"],
                    "test": L["test"],
                    "h": L["h"],
                    "strength": lab,
                    "planted_ic": kk,
                    "worlds": len(sub),
                    "power": both,
                    "power_lo95": lo,
                    "power_hi95": hi,
                    "ic_only_power": (sub.ic_t > ic_bar).mean(),
                    "book_only_power": (sub.book_t > bk_bar).mean(),
                    "realised_ic_mean": sub.ic_mean.mean(),
                    "ic_t_mean": sub.ic_t.mean(),
                    "book_t_mean": sub.book_t.mean(),
                    "ic_bar_null95": ic_bar,
                    "book_bar_null95": bk_bar,
                    "null_ic_t_mean": null.ic_t.mean(),
                    "null_ic_t_sd": null.ic_t.std(),
                    "null_book_t_mean": null.book_t.mean(),
                    "null_book_t_sd": null.book_t.std(),
                    "blocks": sub.n_blocks.mean(),
                    "names_avg": sub.names_avg.mean(),
                }
            )
    tab = pd.DataFrame(out)
    tab.to_csv(HERE / "power_table.csv", index=False, float_format="%.4g")
    print(f"{len(jobs)} worlds in {time.time() - t0:.0f}s")
    cols = [
        "lens",
        "strength",
        "planted_ic",
        "power",
        "power_lo95",
        "power_hi95",
        "ic_only_power",
    ]
    cols += [
        "book_only_power",
        "realised_ic_mean",
        "ic_t_mean",
        "ic_bar_null95",
        "null_ic_t_mean",
        "book_bar_null95",
    ]
    print(tab[cols].round(3).to_string())


def calibrate(workers: int, n: int = 200):
    """Added after the first run (the plan's calibration check): planting into a price-based score
    feeds back into the score, so the realised IC gain over the null differs from the planted k.
    Re-plant at k_cal = ic * ic / (realised gain at k = ic), so the realised gain is the plausible
    IC, and run n worlds; bars stay those of the 200 strength-0 worlds."""
    facts = pickle.loads((DATA / "shape.pkl").read_bytes())
    runs = pd.read_csv(DATA / "scout_runs.csv")
    jobs, kcal = [], {}
    for lid, L in LENSES.items():
        g = runs[runs.lens == lid]
        gain = g[np.isclose(g.k, L["ic"])].ic_mean.mean() - g[g.k == 0].ic_mean.mean()
        kcal[lid] = float(L["ic"] * L["ic"] / gain)
        jobs += [(lid, kcal[lid], 9000 + s, facts[L["panel"]]) for s in range(n)]
    with ProcessPoolExecutor(workers) as ex:
        cal = pd.DataFrame(list(ex.map(world, jobs, chunksize=4)))
    cal.to_csv(DATA / "scout_runs_calibrated.csv", index=False, float_format="%.6g")
    tab = pd.read_csv(HERE / "power_table.csv")
    tab = tab[tab.strength != "calibrated"]
    out = []
    for lid, L in LENSES.items():
        g, sub = runs[(runs.lens == lid) & (runs.k == 0)], cal[cal.lens == lid]
        ic_bar, bk_bar = g.ic_t.quantile(0.95), g.book_t.quantile(0.95)
        both = ((sub.ic_t > ic_bar) & (sub.book_t > bk_bar)).mean()
        lo, hi = wilson(both, len(sub))
        row = tab[(tab.lens == lid) & (tab.strength == "0")].iloc[0].to_dict()
        row.update(
            strength="calibrated",
            planted_ic=kcal[lid],
            worlds=len(sub),
            power=both,
            power_lo95=lo,
            power_hi95=hi,
            ic_only_power=(sub.ic_t > ic_bar).mean(),
            book_only_power=(sub.book_t > bk_bar).mean(),
            realised_ic_mean=sub.ic_mean.mean(),
            ic_t_mean=sub.ic_t.mean(),
            book_t_mean=sub.book_t.mean(),
            blocks=sub.n_blocks.mean(),
            names_avg=sub.names_avg.mean(),
        )
        out.append(row)
    tab = pd.concat([tab, pd.DataFrame(out)], ignore_index=True)
    tab.to_csv(HERE / "power_table.csv", index=False, float_format="%.4g")
    c = [
        "lens",
        "strength",
        "planted_ic",
        "worlds",
        "power",
        "power_lo95",
        "power_hi95",
        "ic_only_power",
    ]
    print(
        tab[tab.strength == "calibrated"][c + ["book_only_power", "realised_ic_mean"]]
        .round(3)
        .to_string()
    )


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("shape")
    p = sub.add_parser("run")
    p.add_argument("--workers", type=int, default=8)
    p = sub.add_parser("calibrate")
    p.add_argument("--workers", type=int, default=8)
    p = sub.add_parser("pilot")
    p.add_argument("--lens", default="L1")
    a = ap.parse_args()
    if a.cmd == "shape":
        shape()
    elif a.cmd == "run":
        run(a.workers)
    elif a.cmd == "calibrate":
        calibrate(a.workers)
    else:
        facts = pickle.loads((DATA / "shape.pkl").read_bytes())
        L = LENSES[a.lens]
        t0 = time.time()
        for k in (0.0, L["ic"], 4 * L["ic"]):
            print(
                k, world((a.lens, k, 7, facts[L["panel"]])), f"{time.time() - t0:.1f}s"
            )


if __name__ == "__main__":
    main()
