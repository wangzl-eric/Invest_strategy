"""G178: does IDEA-105's trend plus carry (TC) beat holding less of long-only (LO)? Plan: less_exposure_plan.md (d36b702f).

Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/less_exposure.py
Real data only, pysystemtrade 1993-01..2011-05, G163's engine (pst.py) unchanged. No trial, no look, no simulated return.
Writes results/less_exposure.json, results/less_exposure_daily.csv.gz and results/less_exposure_placebo.csv.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks as C  # noqa: E402
import pst  # noqa: E402

cta = pst.cta
OUT = HERE / "results"
BLOCK, DRAWS, SEED = 6, 2000, 20261219  # G163's bootstrap
N_OFFSETS, OFFSET_SEED, MIN_OFFSET = 500, 20261220, 252
PLANNING = 0.5  # % a month, G163's planning size
ALPHA = 0.10


def r(x, n=4):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def log(event: str, **kw) -> None:
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G178", "event": event,
           "trial": False, **kw}  # fmt: skip
    with (HERE / "sandbox_log.jsonl").open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


# ---------------------------------------------------------------- bootstrap
def boot_index(n: int) -> np.ndarray:
    """G163's draws (checks.rule): circular 6-month blocks, 2,000 draws, the same seed."""
    rng = np.random.default_rng(SEED)
    kk = int(np.ceil(n / BLOCK))
    return ((rng.integers(0, n, size=(DRAWS, kk))[:, :, None] + np.arange(BLOCK)[None, None, :]) % n).reshape(
        DRAWS, -1)[:, :n]  # fmt: skip


def beta(y: np.ndarray, x: np.ndarray, w: np.ndarray | None = None) -> np.ndarray:
    """Slope of y on x with a constant along the last axis; ``w`` a 0/1 mask."""
    w = np.ones_like(x, dtype=float) if w is None else w.astype(float)
    n = w.sum(-1, keepdims=True)
    xm, ym = (x * w).sum(-1, keepdims=True) / n, (y * w).sum(-1, keepdims=True) / n
    return ((x - xm) * (y - ym) * w).sum(-1) / (((x - xm) ** 2) * w).sum(-1)


def size(kind: str, tc, lo, m) -> np.ndarray:
    if kind == "A":
        return beta(tc, m) / beta(lo, m)
    if kind == "E":
        return beta(tc, m, m < 0) / beta(lo, m, m < 0)
    raise KeyError(kind)


def less(s, g, c):
    """L(s) = s G - |s| C."""
    s = np.asarray(s)[..., None]
    return s * g - np.abs(s) * c


def down_mean(x, m):
    d = m < 0
    return (x * d).sum(-1) / d.sum(-1)


def curvature(x, m) -> np.ndarray:
    """c in x = a + b m + c max(-m, 0) + e, by residualising on (1, m)."""
    z = np.maximum(-m, 0.0)
    zr = z - z.mean(-1, keepdims=True) - beta(z, m)[..., None] * (m - m.mean(-1, keepdims=True))  # fmt: skip
    return (zr * x).sum(-1) / (zr**2).sum(-1)


def test(tc, g, c, m, kind: str, fixed: float | None, idx=None) -> dict:
    """T(s), its p with the size re-estimated (A, E) or the given size, and the shape part."""
    lo = g - c
    s = float(size(kind, tc, lo, m)) if fixed is None else float(fixed)
    x = tc - less(s, g, c)
    idx = boot_index(len(m)) if idx is None else idx
    bt, bg, bc, bm = tc[idx], g[idx], c[idx], m[idx]
    sb = size(kind, bt, bg - bc, bm) if fixed is None else np.full(len(idx), s)
    bx = bt - less(sb, bg, bc)
    T, all_ = down_mean(bx, bm), bx.mean(-1)
    xf = x[idx]
    cv = curvature(bx, bm)
    q = lambda v: [r(100 * np.quantile(v, p), 3) for p in (0.05, 0.95)]  # noqa: E731
    t0, a0 = float(down_mean(x, m)), float(x.mean())
    return {
        "s": r(s), "months": len(m), "down_months": int((m < 0).sum()),
        "T_pct": r(100 * t0, 3), "p": r((T <= 0).mean()), "T_90ci_pct": q(T),
        "p_size_fixed": r((down_mean(xf, bm) <= 0).mean()),
        "mean_all_pct": r(100 * a0, 3), "p_mean_all": r((all_ <= 0).mean()),
        "shape_part_pct": r(100 * (t0 - a0), 3), "p_shape": r((T - all_ <= 0).mean()), "shape_90ci_pct": q(T - all_),
        "mean_up_pct": r(100 * float(x[m >= 0].mean()), 3),
        "curvature_c": r(curvature(x, m), 3), "p_curvature": r((cv <= 0).mean()),
        "c_90ci": [r(np.quantile(cv, p), 3) for p in (0.05, 0.95)],
        "s_boot_5_50_95": [r(np.quantile(sb, p), 3) for p in (0.05, 0.5, 0.95)],
    }  # fmt: skip


# ---------------------------------------------------------------- books
def arm(sub, F, sig, ok, start):
    """One scaled arm: daily net and cost (both times the ex-ante scale), and the scale."""
    b = pst.run_book(sub, F, sig, ok, pst.CLASS_OF, start)
    k = C.scale_ex_ante(b.net.loc[start:])
    return (k * b.net.loc[start:]).dropna(), (k * b.cost.loc[start:]).dropna(), k, b


def setup() -> dict:
    d = pst.load()
    roots = list(d.ret.columns)
    ok = pst.live(d, roots)
    cnt = pst.counted(ok)
    start = cnt[cnt].index[0]
    a = pst.build(d, roots, pst.CLASS_OF, ok, start)
    lab = pst.label_returns()
    return {"a": a, "ok": ok, "start": start, "lab": lab}


def monthly_sum(x: pd.Series) -> pd.Series:
    m = x.groupby(x.index.to_period("M")).sum()
    m.index = m.index.to_timestamp("M")
    return m


def book(legs: dict, sleeve: pd.Series | None, first) -> pd.Series:
    """G163's base-book proxy (run_rest.base_book_proxy): three legs, equal weight, then 10%."""
    s = sleeve if sleeve is not None else legs["SP500"] * 0.0
    b = pd.concat([legs["SP500"], legs["US10"], s], axis=1).dropna().mean(axis=1)
    return (C.scale_ex_ante(b) * b).dropna().loc[first:]


def dd_calmar(m: np.ndarray):
    g = np.cumprod(1 + m, axis=-1)
    peak = np.maximum(np.maximum.accumulate(g, axis=-1), 1.0)
    dd = (g / peak - 1).min(-1)
    cagr = g[..., -1] ** (12 / m.shape[-1]) - 1
    return dd, cagr / -dd


# ---------------------------------------------------------------- placebo
_W: dict = {}


def _init():
    _W.update(setup())


def shift_panel(F: pd.DataFrame, ok: pd.DataFrame, off: int) -> pd.DataFrame:
    """Each root's forecast moved by ``off`` sessions, circularly inside its live span (from its first live, scored day)."""
    out = F.copy()
    for c in F:
        good = ok[c] & F[c].notna()
        i0 = int(np.argmax(good.to_numpy()))
        v = F[c].to_numpy()[i0:].copy()
        out.iloc[i0:, out.columns.get_loc(c)] = np.roll(v, off % len(v))
    return out


def placebo(args):
    kind, off, ref = args
    a, ok, start = _W["a"], _W["ok"], _W["start"]
    ca = shift_panel(a.carry, ok, off) if kind == "P-all" else a.carry
    F = cta.combined(shift_panel(a.trend, ok, off), ca)
    net, _, _, _ = arm(a.d, F, a.sig, ok, start)
    tc = C.month(net.loc[ref["first"]:]).reindex(ref["idx"]).to_numpy()  # fmt: skip
    g, c, m, keep = ref["g"], ref["c"], ref["m"], ref["keep"]
    D = pd.Series(tc - (g - c), index=ref["idx"])
    lab = pd.Series(m, index=ref["idx"])
    full, ex = C.rule(D, lab), C.rule(D[keep], lab[keep])
    A, Aex = test(tc, g, c, m, "A", None), test(
        tc[keep], g[keep], c[keep], m[keep], "A", None
    )
    B, Bex = test(tc, g, c, m, "B", 0.0), test(
        tc[keep], g[keep], c[keep], m[keep], "B", 0.0
    )
    return {
        "kind": kind, "offset": off, "D_down": full["mean_down_pct"], "D_p": full["p"], "D_p_ex08": ex["p"],
        "mean_all": r(100 * tc.mean(), 3), "s": A["s"], "T_A": A["T_pct"], "p_A": A["p"], "p_A_ex08": Aex["p"],
        "T_B": B["T_pct"], "p_B": B["p"], "p_B_ex08": Bex["p"], "shape_A": A["shape_part_pct"], "c_A": A["curvature_c"],
        "corr_60_40": r(np.corrcoef(tc, m)[0, 1], 3),
    }  # fmt: skip


def placebo_summary(df: pd.DataFrame, real: dict) -> dict:
    p = lambda x: r(float(x.mean()), 4)  # noqa: E731
    old = (df.D_p <= ALPHA) & (df.D_p_ex08 <= ALPHA) & (df.D_down > 0)
    newA = (df.p_A <= ALPHA) & (df.p_A_ex08 <= ALPHA) & (df.T_A > 0)
    newB = (df.p_B <= ALPHA) & (df.p_B_ex08 <= ALPHA) & (df.T_B > 0)
    return {
        "n": len(df), "share_pass_G163_rule": p(old), "share_pass_A": p(newA), "share_pass_A_and_B": p(newA & newB),
        "median": {c: r(df[c].median(), 3) for c in ("D_down", "T_A", "T_B", "mean_all", "shape_A", "c_A", "s", "corr_60_40")},
        "q10_q90_T_A": [r(df.T_A.quantile(q), 3) for q in (0.1, 0.9)],
        "share_at_or_above_real": {c: p(df[c] >= v) for c, v in real.items()},
    }  # fmt: skip


# ---------------------------------------------------------------- main
def main() -> None:
    t0 = time.time()
    S = setup()
    a, ok, start, lab = S["a"], S["ok"], S["start"], S["lab"]
    net, cost, k, bk = {}, {}, {}, {}
    for n, F in (
        ("LO", pd.DataFrame(10.0, index=a.sig.index, columns=a.sig.columns)),
        ("TC", a.F),
    ):
        net[n], cost[n], k[n], bk[n] = arm(a.d, F, a.sig, ok, start)
    saved = pd.read_csv(OUT / "daily.csv.gz", index_col=0, parse_dates=True)
    first = saved.index[0]
    gap = max(float((net[n].reindex(saved.index) - saved[n]).abs().max()) for n in net)
    mon = {n: C.month(x.loc[first:]) for n, x in net.items()}
    M = C.month(lab["6040"].dropna().loc[first:])
    idx = mon["TC"].index.intersection(M.index)
    TC, LO, m = mon["TC"].reindex(idx), mon["LO"].reindex(idx), M.reindex(idx)
    g163 = C.rule(TC - LO, m)
    assert gap < 1e-6 and (g163["mean_down_pct"], g163["p"], len(idx)) == (
        1.147,
        0.006,
        207,
    ), (gap, g163)
    log("g178_gate", largest_daily_gap=gap, rule_full=g163)

    cm = monthly_sum(cost["LO"].loc[first:]).reindex(idx)
    tc, c, mm = TC.to_numpy(), cm.to_numpy(), m.to_numpy()
    g = LO.to_numpy() + c
    yr = idx.year
    win = {
        "full": np.ones(len(idx), bool),
        "without_2008": yr != 2008,
        "1994_2005": yr <= 2005,
    }

    import statsmodels.api as sm

    def hac(y, x):
        f = sm.OLS(y, sm.add_constant(x)).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
        return {"beta": r(f.params[1], 3), "t": r(f.tvalues[1], 2), "const_pct": r(100 * f.params[0], 3), "t_const": r(f.tvalues[0], 2)}  # fmt: skip

    dn = mm < 0
    lo = LO.to_numpy()
    betas = {"TC_on_6040": hac(tc, mm), "LO_on_6040": hac(lo, mm), "TC_on_6040_down": hac(tc[dn], mm[dn]),
             "LO_on_6040_down": hac(lo[dn], mm[dn]), "TC_on_LO": hac(tc, lo), "TC_on_LO_down": hac(tc[dn], lo[dn])}  # fmt: skip

    held = {n: bk[n].weights.shift(1).mul(k[n], axis=0).loc[first:] for n in bk}
    gross = {n: float(h.abs().sum(axis=1).mean()) for n, h in held.items()}
    netx = {n: float(h.sum(axis=1).mean()) for n, h in held.items()}
    fixed = {"B": 0.0, "C": gross["TC"] / gross["LO"], "D": netx["TC"] / netx["LO"]}
    exposure = {"gross": {n: r(v, 3) for n, v in gross.items()}, "net": {n: r(v, 3) for n, v in netx.items()},
                "share_of_days_TC_net_short": r(float((held["TC"].sum(axis=1) < 0).mean()), 3)}  # fmt: skip

    def sizes(w) -> dict:
        """C and D re-read inside a window, from that window's days."""
        per = set(idx[w].to_period("M"))
        day = np.array([p in per for p in held["TC"].index.to_period("M")])
        e = {
            n: (
                float(h[day].abs().sum(axis=1).mean()),
                float(h[day].sum(axis=1).mean()),
            )
            for n, h in held.items()
        }
        return {"B": 0.0, "C": e["TC"][0] / e["LO"][0], "D": e["TC"][1] / e["LO"][1]}

    # net-matched size re-estimated per draw needs monthly exposure: use monthly means of daily net notional
    nm = {
        n: h.sum(axis=1).groupby(h.index.to_period("M")).mean().to_numpy()
        for n, h in held.items()
    }
    versions, Ls = {}, {}
    for v in "ABCDE":
        versions[v] = {}
        for w, kmask in win.items():
            fx = None if v in "AE" else sizes(kmask)[v]
            versions[v][w] = test(tc[kmask], g[kmask], c[kmask], mm[kmask], v, fx)
        s = versions[v]["full"]["s"]
        s = float(size(v, tc, lo, mm)) if v in "AE" else fixed[v]
        Ls[v] = (s, less(s, g, c))
    # D with the size re-estimated in each draw (plan §4)
    for w, kmask in win.items():
        ix = boot_index(int(kmask.sum()))
        sb = nm["TC"][kmask][ix].mean(-1) / nm["LO"][kmask][ix].mean(-1)
        T = down_mean(
            tc[kmask][ix] - less(sb, g[kmask][ix], c[kmask][ix]), mm[kmask][ix]
        )
        versions["D"][w]["p"] = r((T <= 0).mean())
        versions["D"][w]["T_90ci_pct"] = [
            r(100 * np.quantile(T, q), 3) for q in (0.05, 0.95)
        ]

    ser = lambda x: pd.Series(x, index=idx)  # noqa: E731
    stats = {"TC": C.stats_m(TC), "LO": C.stats_m(LO)}
    stats_ex08 = {"TC": C.stats_m(TC[yr != 2008]), "LO": C.stats_m(LO[yr != 2008])}
    stats_early = {"TC": C.stats_m(TC[yr <= 2005]), "LO": C.stats_m(LO[yr <= 2005])}
    for v, (s, L) in Ls.items():
        if s == 0:
            continue
        stats[v], stats_ex08[v], stats_early[v] = (
            C.stats_m(ser(L)[w]) for w in win.values()
        )

    LO_down = float(lo[dn].mean())
    split = {v: {"G163_gap_pct": r(100 * float((tc - lo)[dn].mean()), 3), "beyond_exposure_T_pct": versions[v]["full"]["T_pct"],
                 "exposure_part_pct": r(100 * float((L - lo)[dn].mean()), 3)} for v, (s, L) in Ls.items()}  # fmt: skip
    down_means = {"TC_pct": r(100 * float(tc[dn].mean()), 3), "LO_pct": r(100 * LO_down, 3),
                  "TC_up_pct": r(100 * float(tc[~dn].mean()), 3), "LO_up_pct": r(100 * float(lo[~dn].mean()), 3)}  # fmt: skip

    q = pd.qcut(mm, 5, labels=False)
    quint = [{"quintile": i + 1, "months": int((q == i).sum()), "m6040_pct": r(100 * mm[q == i].mean(), 2),
              "TC_pct": r(100 * tc[q == i].mean(), 3), "LO_pct": r(100 * lo[q == i].mean(), 3),
              "A_pct": r(100 * Ls["A"][1][q == i].mean(), 3), "D_pct": r(100 * Ls["D"][1][q == i].mean(), 3),
              "TC_minus_A_pct": r(100 * (tc - Ls["A"][1])[q == i].mean(), 3),
              "TC_minus_A_se_pct": r(100 * (tc - Ls["A"][1])[q == i].std(ddof=1) / np.sqrt((q == i).sum()), 3)}
             for i in range(5)]  # fmt: skip
    ix = boot_index(len(idx))
    tc_curv = {
        "c": r(curvature(tc, mm), 3),
        "p": r((curvature(tc[ix], mm[ix]) <= 0).mean()),
    }

    # books
    lab_d = lab.loc[start:]
    legs = {
        x: C.scale_ex_ante(lab_d[x].fillna(0.0)) * lab_d[x].fillna(0.0)
        for x in ("SP500", "US10")
    }
    gd = net["LO"] + cost["LO"]
    sleeves = {"TC": net["TC"], "LO": net["LO"], "B": None}
    sleeves.update(
        {v: s * gd - abs(s) * cost["LO"] for v, (s, _) in Ls.items() if s != 0}
    )
    bd = {n: book(legs, x, first) for n, x in sleeves.items()}
    bb = {n: C.month(x).reindex(idx) for n, x in bd.items()}
    chk = max(
        float((bd[n].reindex(saved.index) - saved["BB_" + n]).abs().max())
        for n in ("TC", "LO")
    )
    assert chk < 1e-6, chk
    # a book's own scale needs its own history, so it starts after the arms; G163 dropped those months too
    has = pd.DataFrame(bb).notna().all(axis=1).to_numpy()
    books = {
        n: {w: C.stats_m(x[kmask & has]) for w, kmask in win.items()}
        for n, x in bb.items()
    }
    for n, x in bb.items():
        books[n]["mean_down_pct"] = r(100 * float(x.to_numpy()[dn & has].mean()), 3)
    old = json.loads((OUT / "rest.json").read_text())["base_book_proxy"]
    assert all(books[n]["full"] == old[n] for n in ("TC", "LO")), (books, old)
    bb = {n: x[has] for n, x in bb.items()}
    ix = boot_index(int(has.sum()))
    d1, c1 = dd_calmar(bb["TC"].to_numpy()[ix])
    better = {}
    for n in bb:
        if n == "TC":
            continue
        d2, c2 = dd_calmar(bb[n].to_numpy()[ix])
        sh = lambda y: y.mean(-1) / y.std(-1)  # noqa: E731
        better[n] = {"share_draws_shallower_dd": r((d1 > d2).mean(), 3), "share_draws_higher_calmar": r((c1 > c2).mean(), 3),
                     "share_draws_both": r(((d1 > d2) & (c1 > c2)).mean(), 3),
                     "share_draws_higher_sharpe": r((sh(bb["TC"].to_numpy()[ix]) > sh(bb[n].to_numpy()[ix])).mean(), 3)}  # fmt: skip

    # known fake hedges through G163's rule
    keep = win["without_2008"]
    bM = float(beta(tc, mm))
    fake = {}
    for n, x in (
        ("bills_instead_of_LO", np.zeros_like(tc)),
        ("half_LO", less(0.5, g, c)),
        ("short_6040_at_TC_beta", bM * mm),
    ):
        D = ser(x - lo)
        fake[n] = {"full": C.rule(D, m), "without_2008": C.rule(D[keep], m[keep])}
    short_vs_A = {"TC_minus_short_6040": test(tc, mm, np.zeros_like(mm), mm, "S", bM)}

    # placebo
    n_live = int((ok.index >= first).sum())
    offs = np.random.default_rng(OFFSET_SEED).choice(
        np.arange(MIN_OFFSET, n_live - MIN_OFFSET), N_OFFSETS, replace=False
    )
    ref = {"first": first, "idx": idx, "g": g, "c": c, "m": mm, "keep": keep}
    jobs = [(kd, int(o), ref) for kd in ("P-trend", "P-all") for o in offs]
    with ProcessPoolExecutor(6, initializer=_init) as ex:
        rows = list(ex.map(placebo, jobs, chunksize=10))
    pl = pd.DataFrame(rows)
    A = versions["A"]["full"]
    real = {"D_down": g163["mean_down_pct"], "T_A": A["T_pct"], "T_B": versions["B"]["full"]["T_pct"],
            "shape_A": A["shape_part_pct"], "c_A": A["curvature_c"], "mean_all": r(100 * tc.mean(), 3)}  # fmt: skip
    plac = {kd: placebo_summary(pl[pl.kind == kd], real) for kd in ("P-trend", "P-all")}

    # verdict, plan §6
    vA, vB = versions["A"], versions["B"]
    passes = lambda v: all(  # noqa: E731
        v[w]["T_pct"] > 0 and v[w]["p"] <= ALPHA for w in ("full", "without_2008")
    )  # noqa: E731
    fb = {n: books[n]["full"] for n in books}
    cond = {
        "a_beats_less_exposure": passes(vA) and passes(vB),
        "b_not_luck_of_recipe": all(plac[x]["share_at_or_above_real"]["T_A"] <= 0.10 for x in plac),
        "c_helps_book": all(fb["TC"]["maxdd_pct"] > fb[n]["maxdd_pct"] and fb["TC"]["calmar"] > fb[n]["calmar"] for n in "AB"),
        "d_protective_shape": (A["shape_part_pct"] > 0 and A["p_shape"] <= ALPHA)
        or (A["curvature_c"] > 0 and A["p_curvature"] <= ALPHA and quint[0]["TC_minus_A_pct"] > quint[1]["TC_minus_A_pct"]),
    }  # fmt: skip
    if all(cond.values()):
        verdict = "a hedge beyond less exposure"
    elif all(v for x, v in cond.items() if x[0] in "abc"):
        verdict = "better than holding less, but as a source of return, not as a hedge"
    elif A["T_pct"] <= 0 or A["T_90ci_pct"][1] < PLANNING:
        verdict = "only less exposure"
    else:
        verdict = "cannot tell"

    out = {"run_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "plan_commit": "d36b702f",
           "window": f"{idx[0].date()}..{idx[-1].date()}", "verdict": verdict, "conditions": cond, "G163_rule": g163, "betas": betas,
           "exposure": exposure, "down_up_means": down_means, "versions": versions, "split_of_G163_gap": split,
           "stats": {"full": stats, "without_2008": stats_ex08, "1994_2005": stats_early},
           "quintiles": quint, "TC_own_curvature": tc_curv, "books": books, "book_months": int(has.sum()), "book_TC_better_share_of_draws": better,
           "fake_hedges_in_G163_rule": fake, "reference": short_vs_A, "placebo": plac}  # fmt: skip
    (OUT / "less_exposure.json").write_text(
        json.dumps(out, indent=1, default=str) + "\n"
    )
    pl.to_csv(OUT / "less_exposure_placebo.csv", index=False)
    daily = pd.DataFrame({"TC": net["TC"], "LO": net["LO"], **{v: sleeves[v] for v in sleeves if v in "ACDE"},
                          **{"BB_" + n: x for n, x in bd.items()}}).loc[first:]  # fmt: skip
    daily.round(7).to_csv(
        OUT / "less_exposure_daily.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    log("g178_run", verdict=verdict, conditions=cond, seconds=round(time.time() - t0))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
