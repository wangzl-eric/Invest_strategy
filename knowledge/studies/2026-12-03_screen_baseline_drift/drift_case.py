# 2026-12-03: created by researcher ml-signal-demo, plan G45 (RF-TEAM). Follows plan.md (committed ba03cae).
"""G45: how drift enters the screen's baseline comparison, and three drift-neutral variants.

SIMULATED WORLDS ONLY (G42's harness, ../2026-12-03_power_scout/scout.py). No real forward return is paired with
any score; nothing in alpha_research/signals/ is called or changed.

    python knowledge/studies/2026-12-03_screen_baseline_drift/drift_case.py run --workers 8
"""

from __future__ import annotations

import argparse
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
G42 = HERE.parent / "2026-12-03_power_scout"
sys.path.insert(0, str(G42))
import scout  # noqa: E402

DATA = HERE / "data"
H = 21
N_W = 200
DRIFTS = (1.0, 0.5, 0.0)
SEEDS = {"null": 21000, "W1": 22000, "T1": 23000}
AMP_IC = {
    "equity_us_sector_theme": 0.0214,
    "equity_international": 0.0214,
    "equity_us_broad_style": 0.0214,
    "rates": 0.0078,
    "credit": 0.0078,
    "commodities": 0.0142,
}
W1_KCAL = 0.9393  # G43 calibrated scale (power_table.csv)
T1_IC = 0.02
T1_PHI = 0.9
NOM = 1.50
MIN_DRIFT_BLOCKS = 24


def _rankz_in(x, cls, live):
    z = np.full(len(x), np.nan)
    for c in np.unique(cls[live]):
        m = live & (cls == c)
        if m.sum() >= 3:
            z[m] = scout._rankz(np.where(m, x, np.nan)[m])
    return z


def _rank_corr(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 5:
        return np.nan
    ra = pd.Series(a[m]).rank().to_numpy()
    rb = pd.Series(b[m]).rank().to_numpy()
    return float(np.corrcoef(ra, rb)[0, 1])


def _xs_book(score, live):
    s = np.where(live & np.isfinite(score), score, np.nan)
    s = s - np.nanmean(s)
    s = np.nan_to_num(s)
    g = np.abs(s).sum()
    return s / g if g > 0 else s


def _ts_book(score, live):
    s = np.nan_to_num(np.where(live, score, 0.0))
    g = np.abs(s).sum()
    return s / g if g > 0 else s


def _resid_xs(y, X, live):
    m = live & np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    out = np.full(len(y), np.nan)
    if m.sum() < X.shape[1] + 3:
        return out
    A = np.column_stack([np.ones(m.sum()), X[m]])
    A = A[:, np.r_[True, A[:, 1:].std(axis=0) > 0]]
    beta, *_ = np.linalg.lstsq(A, y[m], rcond=None)
    out[m] = y[m] - A @ beta
    return out


def _alpha_t_multi(y, X, lags):
    m = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y, X = y[m], X[m]
    keep = X.std(axis=0) > 0
    X = np.column_stack([np.ones(len(y)), X[:, keep]])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    n = len(y)
    g = X * e[:, None]
    S = g.T @ g / n
    for k in range(1, lags + 1):
        G = g[k:].T @ g[:-k] / n
        S += (1 - k / (lags + 1)) * (G + G.T)
    Q = np.linalg.inv(X.T @ X / n)
    V = Q @ S @ Q / n
    return float(beta[0] / np.sqrt(V[0, 0]))


def world(args) -> list:
    wtype, d, seed, f = args
    f = dict(f)
    mu = f["mu"]
    f["mu"] = mu.mean() + d * (mu - mu.mean())
    rng = np.random.default_rng(seed)
    r = scout.simulate(f, rng)
    T, N = r.shape
    cls = f["classes"].to_numpy()
    S = f["s_xs"][H]
    vol = f["vol"].to_numpy()
    k_w1 = np.array([AMP_IC[c] for c in cls]) * W1_KCAL
    blocks = list(range(252, T - H, H))
    # T1: exogenous zero-mean AR(1) per name, monthly phi, unit variance
    nb = len(blocks)
    e = rng.standard_normal((nb, N))
    ts = np.empty((nb, N))
    ts[0] = e[0]
    for b in range(1, nb):
        ts[b] = T1_PHI * ts[b - 1] + np.sqrt(1 - T1_PHI**2) * e[b]
    noise = rng.standard_normal((nb, N))
    lr = np.log1p(np.nan_to_num(r, nan=0.0))
    rec = {k: [] for k in ("W1", "D", "T1")}
    hist = []  # past block returns, for the expanding drift
    for bi, i in enumerate(blocks):
        live = np.isfinite(r[i - 251 : i + H + 1]).all(axis=0)
        if live.sum() < 10:
            hist.append(np.full(N, np.nan))
            continue
        logp = np.cumsum(lr[: i + 1], axis=0)
        mom = logp[i - 21] - logp[i - 252]
        dvol = np.nanstd(r[i - 62 : i + 1], axis=0)
        invv = np.where(live, 1.0 / dvol, np.nan)
        mom_u = scout._rankz(np.where(live, mom, np.nan))
        mom_c = _rankz_in(mom, cls, live)
        inv_c = _rankz_in(invv, cls, live)
        w1 = mom_c
        dz = np.where(live, mom_u + noise[bi], np.nan)
        t1 = np.where(live, ts[bi], np.nan)
        if wtype == "W1":
            add = np.where(np.isfinite(w1), k_w1 * w1 * S / H, 0.0)
            r[i + 1 : i + H + 1] += add
        elif wtype == "T1":
            add = np.where(live, T1_IC * t1 * vol * np.sqrt(H) / H, 0.0)
            r[i + 1 : i + H + 1] += add
        if wtype != "null":
            lr[i + 1 : i + H + 1] = np.log1p(
                np.nan_to_num(r[i + 1 : i + H + 1], nan=0.0)
            )
        day = np.nan_to_num(r[i + 1 : i + H + 1])  # simple daily returns over the block
        fwd = np.where(live, lr[i + 1 : i + H + 1].sum(axis=0), np.nan)
        past = np.array(hist) if hist else np.empty((0, N))
        enough = (
            (np.isfinite(past).sum(axis=0) >= MIN_DRIFT_BLOCKS)
            if len(past)
            else np.zeros(N, bool)
        )
        drift = np.where(
            enough, np.nanmean(past, axis=0) if len(past) else np.nan, np.nan
        )
        fnet = np.where(enough, fwd - drift, np.nan)
        daynet = day - np.nan_to_num(drift / H)  # per-session drift removed
        # VB' (added after the smoke world): the drift estimate leaves out the last 12 blocks,
        # so it does not share the 12-1 window with momentum scores
        old_ = past[:-12] if len(past) > 12 else np.empty((0, N))
        en2 = (
            (np.isfinite(old_).sum(axis=0) >= MIN_DRIFT_BLOCKS)
            if len(old_)
            else np.zeros(N, bool)
        )
        dr2 = np.where(en2, np.nanmean(old_, axis=0) if len(old_) else np.nan, np.nan)
        flag = np.where(en2, fwd - dr2, np.nan)
        daylag = day - np.nan_to_num(dr2 / H)
        # VD (added after the smoke world): returns demeaned within the spec's groups (classes)
        fgrp = fwd.copy()
        daygrp = day.copy()
        for c in np.unique(cls[live]):
            mm = live & (cls == c)
            fgrp[mm] = fwd[mm] - fwd[mm].mean()
            daygrp[:, mm] = day[:, mm] - day[:, mm].mean(axis=1, keepdims=True)
        hist.append(fwd)
        base_u = {"inverse_vol": invv, "momentum_12_1": mom_u}
        base_c = {"inverse_vol": inv_c, "momentum_12_1": mom_c}
        for name, sc in (("W1", w1), ("D", dz)):
            frs = {"": fwd, "_net": fnet, "_lag": flag, "_grp": fgrp}
            dys = {"": day, "_net": daynet, "_lag": daylag, "_grp": daygrp}
            bk = _xs_book(sc, live)
            row = {}
            for lab in frs:
                row[f"ic{lab}"] = _rank_corr(sc, frs[lab])
                row[f"book{lab}"] = dys[lab] @ bk
            for tag, bset in (("u", base_u), ("c", base_c)):
                for bn, b in bset.items():
                    bb = _xs_book(b, live)
                    for lab in frs:
                        row[f"bic{lab}_{tag}_{bn}"] = _rank_corr(b, frs[lab])
                        row[f"bbook{lab}_{tag}_{bn}"] = dys[lab] @ bb
            X = np.column_stack([np.ones(N), invv, mom_u])
            res = _resid_xs(sc, X[:, 1:], live)
            row["ic_inc"] = _rank_corr(res, fwd)
            rec[name].append(row)
        # T1, time-series scope: store the per-name pieces; pooled IC needs whole-sample rms
        rec["T1"].append(
            {
                "s": np.where(live, t1, np.nan),
                "f": fwd,
                "fnet": fnet,
                "flag": flag,
                "mom": np.where(live, mom, np.nan),
                "invv": invv,
                "book": day @ _ts_book(t1, live),
                "book_net": daynet @ _ts_book(t1, live),
                "b_ew": day @ _ts_book(np.ones(N), live),
                "b_iv": day @ _ts_book(invv, live),
                "b_mom": day @ _ts_book(mom, live),
                "b_ew_net": daynet @ _ts_book(np.ones(N), live),
                "b_iv_net": daynet @ _ts_book(invv, live),
                "b_mom_net": daynet @ _ts_book(mom, live),
            }
        )
    out = []
    for name in ("W1", "D"):
        df = pd.DataFrame(rec[name])
        o = {"world": wtype, "d": d, "seed": seed, "spec": name}
        o["ic_inc_mean"] = df.ic_inc.mean()
        o["ic_inc_t"] = scout.nw_t(df.ic_inc.to_numpy(), 2)
        for lab in ("", "_net", "_lag", "_grp"):
            o[f"ic{lab}_mean"] = df[f"ic{lab}"].mean()
            o[f"ic{lab}_t"] = scout.nw_t(df[f"ic{lab}"].to_numpy(), 2)
            bk = np.concatenate(df[f"book{lab}"].to_list())
            for tag in ("u", "c"):
                for bn in ("inverse_vol", "momentum_12_1"):
                    o[f"bic{lab}_{tag}_{bn}"] = df[f"bic{lab}_{tag}_{bn}"].mean()
                    o[f"span{lab}_{tag}_{bn}"] = scout.alpha_t(
                        bk, np.concatenate(df[f"bbook{lab}_{tag}_{bn}"].to_list()), H
                    )
                    # identical score and baseline (W1 vs within-class momentum): not beaten
                    if np.allclose(
                        bk, np.concatenate(df[f"bbook{lab}_{tag}_{bn}"].to_list())
                    ):
                        o[f"span{lab}_{tag}_{bn}"] = 0.0
        out.append(o)
    # T1 pooled undemeaned IC (screen's time-series ic), per block
    S_ = np.array([x["s"] for x in rec["T1"]])
    F_ = np.array([x["f"] for x in rec["T1"]])
    Fn = np.array([x["fnet"] for x in rec["T1"]])
    Fl = np.array([x["flag"] for x in rec["T1"]])
    M_ = np.array([x["mom"] for x in rec["T1"]])
    I_ = np.array([x["invv"] for x in rec["T1"]])
    E_ = np.where(np.isfinite(S_), 1.0, np.nan)

    def pooled(s, fr):
        m = np.isfinite(s) & np.isfinite(fr)
        s, fr = np.where(m, s, np.nan), np.where(m, fr, np.nan)
        rs = np.sqrt(np.nanmean(s**2, axis=0))
        rf = np.sqrt(np.nanmean(fr**2, axis=0))
        return np.nanmean((s / rs) * (fr / rf), axis=1)

    o = {"world": wtype, "d": d, "seed": seed, "spec": "T1"}
    for lab, fr in (("", F_), ("_net", Fn), ("_lag", Fl)):
        ic = pooled(S_, fr)
        o[f"ic{lab}_mean"], o[f"ic{lab}_t"] = np.nanmean(ic), scout.nw_t(ic, 2)
        for bn, b in (("equal_weight", E_), ("inverse_vol", I_), ("momentum_12_1", M_)):
            o[f"bic{lab}_ts_{bn}"] = np.nanmean(pooled(b, fr))
    # increment: residualise per name on the three baselines (time series), as _residualise does
    R_ = np.full_like(S_, np.nan)
    for j in range(S_.shape[1]):
        X = np.column_stack([I_[:, j], M_[:, j]])
        m = np.isfinite(S_[:, j]) & np.all(np.isfinite(X), axis=1)
        if m.sum() < 24:
            continue
        A = np.column_stack([np.ones(m.sum()), X[m]])
        beta, *_ = np.linalg.lstsq(A, S_[m, j], rcond=None)
        R_[m, j] = S_[m, j] - A @ beta + beta[0]
    ic = pooled(R_, F_)
    o["ic_inc_mean"], o["ic_inc_t"] = np.nanmean(ic), scout.nw_t(ic, 2)
    tb = {
        k: np.concatenate([x[k] for x in rec["T1"]])
        for k in rec["T1"][0]
        if k.startswith(("book", "b_"))
    }
    for lab in ("", "_net"):
        y = tb[f"book{lab}"]
        for bn, key in (
            ("equal_weight", "b_ew"),
            ("inverse_vol", "b_iv"),
            ("momentum_12_1", "b_mom"),
        ):
            o[f"span{lab}_ts_{bn}"] = scout.alpha_t(y, tb[f"{key}{lab}"], H)
        o[f"span{lab}_joint"] = _alpha_t_multi(
            y,
            np.column_stack([tb[f"b_ew{lab}"], tb[f"b_iv{lab}"], tb[f"b_mom{lab}"]]),
            H,
        )
    out.append(o)
    return out


def _pmap(jobs, workers):
    rows = []
    with ProcessPoolExecutor(workers) as ex:
        for res in ex.map(world, jobs, chunksize=4):
            rows += res
    return pd.DataFrame(rows)


def run(workers: int):
    p = G42 / "data" / "shape.pkl"
    if not p.exists():
        scout.shape()
    f = pickle.loads(p.read_bytes())["core"]
    jobs = [
        (w, d, s0 + s, f) for d in DRIFTS for w, s0 in SEEDS.items() for s in range(N_W)
    ]
    runs = _pmap(jobs, workers)
    DATA.mkdir(exist_ok=True)
    runs.to_csv(DATA / "runs.csv", index=False, float_format="%.6g")
    print(len(runs), "rows")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--workers", type=int, default=8)
    p = sub.add_parser("smoke")
    a = ap.parse_args()
    if a.cmd == "smoke":
        f = pickle.loads((G42 / "data" / "shape.pkl").read_bytes())["core"]
        for w in SEEDS:
            for o in world((w, 1.0, 1, f)):
                print(
                    {
                        k: (round(v, 3) if isinstance(v, float) else v)
                        for k, v in o.items()
                    }
                )
        return
    run(a.workers)


if __name__ == "__main__":
    main()
