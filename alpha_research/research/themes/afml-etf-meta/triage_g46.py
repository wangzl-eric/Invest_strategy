# 2026-12-06: created by researcher afml-etf-meta, goal G46 (RF-TEAM triage, non-trial). Plan: triage_g46.md.
# 2026-12-07: walk-forward by year, cutoff from the past only, side reads, part-by-part timing, PP-130 sources
# (the lead's call of 2026-12-06, plan sections 2-4 amended before run 3).
# 2026-12-07: stop rule 1 reads each primary's own halved-prior step (fix after run 4, reads only; plan s.9).
"""G46 triage: can the recorded delta-IC test tell a real take/skip skill from noise on the 104 core ETFs?

The plan is ``triage_g46.md`` (sections 0-10, committed before any run; amended before run 3 on the lead's call:
walk-forward by year, cutoff from the past only). Real data is read to 2021-12-31 only,
for the unconditional bar statistics of (a) and the shape of the synthetic worlds. Every power number comes from
synthetic worlds run through G49's pipeline (``walk.py``, imported unchanged). No real forward return is paired
with a score, a feature or a gate, so nothing here is a look, a screen or a trial.

Run from the repo root with PYTHONPATH=. (threads 1; see the plan, section 2):

    python alpha_research/research/themes/afml-etf-meta/triage_g46.py selftest      # run 1: made-up data only
    python alpha_research/research/themes/afml-etf-meta/triage_g46.py real          # run 2: (a), shape facts
    python alpha_research/research/themes/afml-etf-meta/triage_g46.py pilot -w 6    # run 3: kappa per grid AUC
    python alpha_research/research/themes/afml-etf-meta/triage_g46.py power -w 6    # run 4: (b) and (c)
    python alpha_research/research/themes/afml-etf-meta/triage_g46.py reads         # (b)-(e), JSON, worlds CSV

Large outputs go to the git-ignored ``data/planted_runs/g46/`` (PP-124). No ETF name is written in any DX38 or
short-route output: counts only.
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import sparse, stats  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from scipy.signal import lfilter  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "knowledge" / "studies" / "2026-12-04_afml_walkthrough"))

import walk  # noqa: E402  (G49, unchanged)

from alpha_research.backtests.stats.multiple_testing import fdr_correction  # noqa: E402
from alpha_research.signals.evaluate import daily_ic, hac_mean_test  # noqa: E402

REAL_CLOCK = (
    "2021-12-31"  # real data is read to here only (plan s.1, DX52 training period)
)
SYN_END = "2025-09-30"  # the synthetic calendar runs to the exploratory cutoff (DX42)
D = 0.4  # fracdiff d, G49's choice on data to 2021-12-31
SEED = 20261206
DF = 5  # Student-t shocks (G39)
GARCH_A, GARCH_B = 0.08, 0.90  # G39
PHI = 0.5 ** (1 / 21)  # planted state: AR(1), half-life 21 sessions
ENTRY_LAG = {
    "trend": 0,
    "reversion": 1,
}  # reversion enters at the next session's close (plan s.2)
Q_KEEP = 0.70  # keep share per ETF x side (plan s.3)
WARM = 20  # past-only cutoff: earlier probabilities an ETF x side needs before its own quantile is used
N_NULL = 100  # rotation-null draws per run
U_RANGE = (0.1, 0.9)
N0, N_POWER, N_C = (
    60,
    40,
    40,
)  # worlds: strength 0, each other strength, part (c) (timing rule may cut, s.4)
C_STEPS = (0, 2, 4)
TILT = {1: 0.8, -1: 0.4}  # review F1's tilt gate: keep longs at 0.8, shorts at 0.4
BH_MAX = 0.067
FAMILY = {  # ledger one-sided p-values (2026-12-06), padded looks at p = 1 (plan s.6)
    "trend": {
        "family": "ts_momentum",
        "recorded": [0.060376, 0.016378, 0.005870],
        "looks": 2,
    },
    "reversion": {
        "family": "flow_positioning",
        "recorded": [0.082420, 0.111644, 0.197777, 0.948703],
        "looks": 2,
    },
}
ALT_FAMILY = {"family": "value", "recorded": [0.999132, 0.945270], "looks": 2}
EDA_LOOKS = 3
PLAN_PZ = {"trend": (0.0335, 1.832), "reversion": (0.00957, 2.343)}
GRID = {
    "trend": [0.500, 0.508, 0.5165, 0.530, 0.550],
    "reversion": [0.500, 0.515, 0.527, 0.554, 0.580],
}
# Plan s.5: the prior is the better model's mean over the two sides in G49.
PRIOR_SOURCE = {"trend": 0.5165, "reversion": 0.554}
# Grid steps of the prior and the halved prior, per primary (plan s.5: halved trend 0.508, reversion 0.527).
# 2026-12-07 fix after run 4, reads only: one step 1 for both primaries read reversion's stop rule at 0.515.
PRIOR = {"trend": 2, "reversion": 3}
HALVED = {"trend": 1, "reversion": 2}
for _p, _src in PRIOR_SOURCE.items():
    assert GRID[_p][PRIOR[_p]] == _src, (_p, "prior step")
    assert abs(GRID[_p][HALVED[_p]] - (0.5 + (_src - 0.5) / 2)) < 1e-3, (
        _p,
        "halved-prior step",
    )
N_EXTRA = 40  # stop rule 1: worlds added once at the halved prior when 0.20 lies inside the Wilson interval
KAPPA_GRID = [0.0, 0.01, 0.02, 0.04, 0.08, 0.15, 0.3, 0.5]
KAPPA_MAX = 0.5
PILOT_WORLDS = [10_000 + i for i in range(4)]  # the pilot's own seeds
MODELS = walk.MODELS
SCOPES = ("pooled", "longs", "shorts")
C_FEATURES = ["trend_age", "stretch", "mom21", "vol", "vol_chg", "fracdiff", "planted"]
OUT = ROOT / "data" / "planted_runs" / "g46"
# PP-130 (lead, 2026-12-06): every block states its source, so no reader takes a simulated number for a real one
SOURCE_REAL = (
    "真实数据到 2021-12-31，只有无条件统计 (real data to 2021-12-31, unconditional statistics only)"
)
SOURCE_SYN = "合成世界 (synthetic worlds: simulated, not a research result on real data)"
SOURCE_MADEUP = "made-up random-walk panel (no real data): code checks and timing only"
SOURCE_LEDGER = "signal ledger p-values of the family (no data read)"
SIDE_MODELS = [
    f"{m}_{s}" for s in ("window", "5fold") for m in MODELS
]  # side reads (lead, 2026-12-06)
SIDE_MODES = (
    "none",
    "window",
    "both",
)  # side reads a power run carries; the timing rule picks (s.4)
JSON_OUT = HERE / "triage_g46.json"
CSV_OUT = HERE / "triage_g46_worlds.csv.gz"


# ----------------------------------------------------------------------------- honest n (plan s.6)
def p_star(recorded: list, looks: int, bh_max: float = BH_MAX) -> float:
    """Largest one-sided p that the ledger's own BH passes at ``bh_max`` beside the family and the padded looks."""
    base = np.r_[np.asarray(recorded, float), np.ones(looks)]
    lo, hi = 0.0, bh_max
    for _ in range(100):
        mid = (lo + hi) / 2
        if fdr_correction(np.r_[base, mid])[1][-1] <= bh_max:
            lo = mid
        else:
            hi = mid
    return lo


def honest_n() -> dict:
    out = {}
    for p, f in FAMILY.items():
        m = len(f["recorded"]) + f["looks"] + 1
        ps = p_star(f["recorded"], f["looks"])
        ps_eda = p_star(f["recorded"], f["looks"] + EDA_LOOKS)
        out[p] = {
            **f,
            "m": m,
            "p_star": ps,
            "z_star": float(stats.norm.isf(ps)),
            "with_eda_looks": {
                "m": m + EDA_LOOKS,
                "p_star": ps_eda,
                "z_star": float(stats.norm.isf(ps_eda)),
            },
        }
    ps = p_star(ALT_FAMILY["recorded"], ALT_FAMILY["looks"])
    out["reversion"]["alternative"] = {
        **ALT_FAMILY,
        "m": len(ALT_FAMILY["recorded"]) + ALT_FAMILY["looks"] + 1,
        "p_star": ps,
        "z_star": float(stats.norm.isf(ps)),
    }
    return out


HONEST = honest_n()
P_STAR = {p: HONEST[p]["p_star"] for p in FAMILY}
Z_STAR = {p: HONEST[p]["z_star"] for p in FAMILY}


# ----------------------------------------------------------------------------- real data (plan s.1)
def load_real() -> dict:
    """The one loader: total return, as-traded close, volume and DTB3, cut at REAL_CLOCK and asserted."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    tickers = walk.core_tickers()
    b = load_bundle(
        [
            SignalInput(kind="etf_bars", ids=tickers),
            SignalInput(kind="fred", ids=["DTB3"]),
        ],
        research_clock=REAL_CLOCK,
    )
    clock = pd.Timestamp(REAL_CLOCK)
    tr = b.etf("tr_index")[tickers].sort_index().dropna(how="all")
    close = b.etf("close")[tickers].reindex(tr.index)
    volume = b.etf("volume")[tickers].reindex(tr.index)
    for day in walk.CPER_BAD:  # ETF-KI-1, ETF-KI-2, as G49
        if "CPER" in tr:
            i = tr.index.get_loc(pd.Timestamp(day))
            tr.iloc[i, tr.columns.get_loc("CPER")] = tr["CPER"].iloc[i - 1]
            close.iloc[i, close.columns.get_loc("CPER")] = close["CPER"].iloc[i - 1]
    inside = tr.ffill().where(
        tr.bfill().notna()
    )  # a missing session inside a listing is carried (G49)
    n_filled = int((inside.notna() & tr.isna()).sum().sum())
    tr = inside
    close = close.ffill().where(tr.notna())
    macro = b.macro()
    assert (
        tr.index.max() <= clock
        and close.index.max() <= clock
        and volume.index.max() <= clock
    )
    assert macro.index.max() <= clock, "the loader returned data after the clock"
    dtb3 = macro["DTB3"].reindex(tr.index.union(macro.index)).ffill().reindex(tr.index)
    return {
        "tr": tr,
        "close": close,
        "volume": volume,
        "rf": walk.risk_free(dtb3),
        "n_filled": n_filled,
    }


def synthetic_calendar(real_index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Real sessions to 2021-12-31, then weekdays less US federal holidays to 2025-09-30 (dates, not data)."""
    from pandas.tseries.holiday import USFederalHolidayCalendar

    start = pd.Timestamp(REAL_CLOCK) + pd.Timedelta(days=1)
    after = pd.bdate_range(start, SYN_END)
    after = after.difference(USFederalHolidayCalendar().holidays(start, SYN_END))
    return pd.DatetimeIndex(
        real_index[real_index <= pd.Timestamp(REAL_CLOCK)].append(after)
    )


def shape_facts(real: dict) -> dict:
    """Each ETF's start, drift and volatility, and the correlation matrix, from data to 2021-12-31 (G38, G39)."""
    tr = real["tr"]
    ex = np.log(tr).diff().sub(np.log1p(real["rf"]), axis=0)  # daily log excess return
    c = ex.corr(min_periods=252).fillna(0.0).to_numpy().copy()
    np.fill_diagonal(c, 1.0)
    w, v = np.linalg.eigh(c)
    c = (v * np.clip(w, 1e-6, None)) @ v.T
    dd = np.sqrt(np.diag(c))
    c = c / np.outer(dd, dd)
    cal = synthetic_calendar(tr.index)
    first = np.array([cal.get_loc(tr[k].first_valid_index()) for k in tr.columns])
    return {
        "tickers": np.array(tr.columns, dtype=str),
        "mu": ex.mean().to_numpy(),
        "sigma": ex.std().to_numpy(),
        "L": np.linalg.cholesky(c),
        "first": first,
        "cal": cal.as_unit("ns").asi8,
        "n_real": int((cal <= pd.Timestamp(REAL_CLOCK)).sum()),
        "max_offdiag": float(np.max(c - np.eye(len(c)))),
        "min_eig": float(w.min()),
    }


def madeup_facts(n_names: int = 104, start: str = "1993-01-29", seed: int = 7) -> dict:
    """A made-up panel shape for the selftest and the timing rule: no real data is read."""
    from pandas.tseries.holiday import USFederalHolidayCalendar

    rng = np.random.default_rng(seed)
    real_part = pd.bdate_range(start, REAL_CLOCK)
    real_part = real_part.difference(
        USFederalHolidayCalendar().holidays(start, REAL_CLOCK)
    )
    cal = synthetic_calendar(real_part)
    n_real = len(real_part)
    first = np.sort(rng.integers(0, int(0.7 * n_real), n_names))
    first[0] = 0
    beta = rng.uniform(0.2, 0.9, n_names)
    c = np.outer(beta, beta)
    np.fill_diagonal(c, 1.0)
    return {
        "tickers": np.array([f"M{i:03d}" for i in range(n_names)]),
        "mu": rng.normal(2e-4, 1.5e-4, n_names),
        "sigma": rng.uniform(0.005, 0.02, n_names),
        "L": np.linalg.cholesky(c),
        "first": first,
        "cal": cal.as_unit("ns").asi8,
        "n_real": n_real,
    }


def save_facts(facts: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, **facts)


def read_facts(path: Path) -> dict:
    z = np.load(path, allow_pickle=False)
    return {k: z[k] for k in z.files}


# ----------------------------------------------------------------------------- worlds (plan s.4)
def ar1(rng, t: int, n: int, phi: float = PHI) -> np.ndarray:
    """Unit-variance AR(1) paths, started in the stationary law."""
    eta = rng.standard_normal((t, n))
    g0 = rng.standard_normal(n)
    return lfilter(
        [np.sqrt(1 - phi**2)], [1.0, -phi], eta, axis=0, zi=(phi * g0)[None, :]
    )[0]


def world_noise(facts: dict, w: int) -> dict:
    """Shocks, GARCH multipliers and the two planted states of world ``w`` (the same at every strength)."""
    rng = np.random.default_rng([SEED, w])
    t, n = len(facts["cal"]), len(facts["mu"])
    e = (rng.standard_t(DF, size=(t, n)) * np.sqrt((DF - 2) / DF)) @ facts["L"].T
    h = np.empty((t, n))
    h[0] = 1.0
    for i in range(1, t):
        h[i] = (
            (1 - GARCH_A - GARCH_B)
            + GARCH_A * h[i - 1] * e[i - 1] ** 2
            + GARCH_B * h[i - 1]
        )
    g = {p: ar1(rng, t, n) for p in walk.PRIMARIES}
    return {"e": e, "h": h, "g": g}


def make_world(facts: dict, noise: dict, kappa: dict) -> dict:
    """Total-return paths: drift + sigma sqrt(h) e + the planted push of each primary (plan s.4)."""
    cal = pd.DatetimeIndex(facts["cal"])
    first, mu, sig = facts["first"], facts["mu"], facts["sigma"]
    t_n, n = noise["e"].shape
    scale = sig[None, :] * np.sqrt(noise["h"])
    base = mu[None, :] + scale * noise["e"]
    rows = np.arange(t_n)[:, None]
    k_t, k_r = float(kappa["trend"]), float(kappa["reversion"])
    sides = None
    if k_t == 0.0 and k_r == 0.0:
        logtr = np.cumsum(np.where(rows > first[None, :], base, 0.0), axis=0)
        tr = np.where(rows >= first[None, :], 100.0 * np.exp(logtr), np.nan)
    else:
        g_t, g_r = noise["g"]["trend"], noise["g"]["reversion"]
        tr = np.full((t_n, n), np.nan)
        sides = {"trend": np.zeros((t_n, n)), "reversion": np.zeros((t_n, n))}
        c1 = np.zeros(
            (t_n + 1, n)
        )  # prefix sums of TR and TR^2 (row t + 1 = through t)
        c2 = np.zeros((t_n + 1, n))
        logtr = np.zeros(n)
        push = np.zeros(n)
        for t in range(t_n):
            on = t >= first
            logtr = logtr + np.where(t > first, base[t] + push, 0.0)
            lvl = np.where(on, 100.0 * np.exp(logtr), 0.0)
            c1[t + 1] = c1[t] + lvl
            c2[t + 1] = c2[t] + lvl * lvl
            tr[t] = np.where(on, lvl, np.nan)
            if t + 1 == t_n:
                break
            n_obs = t - first + 1
            lo50, lo200, lo20 = max(t - 49, 0), max(t - 199, 0), max(t - 19, 0)
            s50 = (c1[t + 1] - c1[lo50]) / 50
            s200 = (c1[t + 1] - c1[lo200]) / 200
            m20 = (c1[t + 1] - c1[lo20]) / 20
            sd20 = np.sqrt(np.maximum((c2[t + 1] - c2[lo20]) / 20 - m20**2, 0.0))
            s_t = np.where(
                n_obs >= 200, np.sign(s50 - s200), 0.0
            )  # trend side at the close of t
            band = np.where(
                lvl > m20 + 2 * sd20, -1.0, np.where(lvl < m20 - 2 * sd20, 1.0, 0.0)
            )
            s_r = np.where(
                n_obs >= 20, band, 0.0
            )  # band side at the close of t, 0 inside the band
            sides["trend"][t], sides["reversion"][t] = s_t, s_r
            push = scale[t + 1] * (k_t * g_t[t] * s_t + k_r * g_r[t] * s_r)
    return {
        "tr": pd.DataFrame(tr, index=cal, columns=list(facts["tickers"])),
        "planted": noise["g"],
        "sides": sides,
    }


def cut_world(world: dict, n_rows: int) -> dict:
    return {
        "tr": world["tr"].iloc[:n_rows],
        "planted": {p: g[:n_rows] for p, g in world["planted"].items()},
    }


# ----------------------------------------------------------------------------- events and cells (plan s.2)
def build_events(
    tr: pd.DataFrame, planted: dict | None, labels: str = "full", cells: bool = False
) -> dict:
    """``walk.build_events`` with G46's two changes: reversion enters at the next session's close, and the planted
    column (g at the event close). ``labels``: "full", "t1" (label ends only, for (a)) or "none".
    """
    cal = tr.index
    t_n, n = tr.shape
    eligible = np.zeros((t_n, n), bool)
    rows = {p: [] for p in walk.PRIMARIES}
    cusum_pos, cell_rows = {}, []
    for k, ticker in enumerate(tr.columns):
        s = tr[ticker].dropna()
        if len(s) < 2:
            continue
        off = cal.get_loc(s.index[0])
        assert cal[off : off + len(s)].equals(s.index), "a listing must be contiguous"
        st = walk.series_state(s, D)
        good = st[walk.ELIGIBLE_COLS]
        ok = (good.notna().all(axis=1) & np.isfinite(good).all(axis=1)).to_numpy()
        eligible[off + np.flatnonzero(ok), k] = True
        pos, direction, size = walk.cusum_events(
            st["r"].to_numpy(), st["sigma"].to_numpy()
        )
        keep = ok[pos]
        pos, direction, size = pos[keep], direction[keep], size[keep]
        cusum_pos[ticker] = off + pos
        e = st.iloc[pos]
        for p in walk.PRIMARIES:
            lag = ENTRY_LAG[p]
            side = e["trend_side" if p == "trend" else "rev_side"].to_numpy(float)
            m = np.isfinite(side) & (side != 0) & (pos + lag < len(s))
            sd, ev, dr, mg, ps = side[m], e[m], direction[m], size[m], pos[m]
            if p == "trend":
                x = {
                    "trend_age": ev["trend_age"].to_numpy(),
                    "stretch": sd * ev["stretch_u"].to_numpy(),
                    "mom21": sd * ev["mom21_u"].to_numpy(),
                    "event_move": sd * dr * mg,
                }
            else:
                x = {
                    "band_excess": ev["band_excess"].to_numpy(),
                    "speed5": -sd * ev["speed5_u"].to_numpy(),
                    "trend_with": sd * ev["trend_gap_u"].to_numpy(),
                    "event_move": -sd * dr * mg,
                }
            x["vol"] = ev["vol"].to_numpy()
            x["vol_chg"] = ev["vol_chg"].to_numpy()
            x["fracdiff"] = sd * ev["fd_z"].to_numpy()
            names = list(walk.FEATURES[p])
            if planted is not None:
                x["planted"] = planted[p][off + ps, k]
                names.append("planted")
            f = pd.DataFrame(x)[names]
            f.insert(0, "ticker", ticker)
            f.insert(1, "col", k)
            f.insert(2, "t0", ev.index)
            f.insert(3, "p0", off + ps)
            f.insert(4, "pe", off + ps + lag)
            f.insert(5, "side", sd.astype(int))
            if labels != "none" and len(f):
                entry = s.index[ps + lag]
                lab = walk.side_labels(s, st["sigma"], entry, sd, walk.HORIZON[p])
                f["t1"] = lab["t1"].to_numpy()
                f["p1"] = cal.get_indexer(pd.DatetimeIndex(lab["t1"]))
                if labels == "full":
                    for c in ("ret", "meta", "censored"):
                        f[c] = lab[c].to_numpy()
                del lab  # (a) reads label ends only
            rows[p].append(f)
        if cells:
            cell_rows.append(
                trend_cells(
                    st, s, off, k, ok, planted["trend"] if planted is not None else None
                )
            )
    events = {
        p: pd.concat(v, ignore_index=True).sort_values(["p0", "col"], ignore_index=True)
        for p, v in rows.items()
    }
    out = {"events": events, "eligible": eligible, "cusum_pos": cusum_pos}
    if cells:
        out["cells"] = pd.concat(cell_rows, ignore_index=True).sort_values(
            ["p0", "col"], ignore_index=True
        )
    return out


def trend_cells(
    st: pd.DataFrame, s: pd.Series, off: int, k: int, ok: np.ndarray, g
) -> pd.DataFrame:
    """Part (c): every eligible session with a trend side is a cell; fixed 21-session label, no barriers."""
    h = walk.HORIZON["trend"]
    side = st["trend_side"].to_numpy()
    idx = np.flatnonzero(ok & np.isfinite(side) & (side != 0))
    idx = idx[idx + h < len(s)]
    v = s.to_numpy()
    fwd = v[idx + h] / v[idx] - 1
    sd = side[idx]
    return pd.DataFrame(
        {
            "col": k,
            "p0": off + idx,
            "pe": off + idx,
            "p1": off + idx + h,
            "side": sd.astype(int),
            "trend_age": st["trend_age"].to_numpy()[idx],
            "stretch": sd * st["stretch_u"].to_numpy()[idx],
            "mom21": sd * st["mom21_u"].to_numpy()[idx],
            "vol": st["vol"].to_numpy()[idx],
            "vol_chg": st["vol_chg"].to_numpy()[idx],
            "fracdiff": sd * st["fd_z"].to_numpy()[idx],
            "planted": g[off + idx, k] if g is not None else np.nan,
            "ret": sd * fwd,
            "meta": (sd * fwd > 0).astype(int),
        }
    )


def uniqueness_fast(col: np.ndarray, p0: np.ndarray, p1: np.ndarray) -> np.ndarray:
    """``walk.uniqueness`` by difference arrays and prefix sums (the selftest asserts they are equal)."""
    out = np.full(len(p0), np.nan)
    for c in np.unique(col):
        i = np.flatnonzero(col == c)
        lo = int(p0[i].min())
        a = p0[i] - lo + 1  # first return day of the span (p0, p1]
        b = p1[i] - lo  # last return day
        size = int(b.max()) + 2
        conc = np.cumsum(
            np.bincount(a, minlength=size) - np.bincount(b + 1, minlength=size)
        )[: size - 1]
        inv = np.where(conc > 0, 1.0 / np.where(conc > 0, conc, 1), 0.0)
        pre = np.r_[0.0, np.cumsum(inv)]
        span = b - a + 1
        ok = span > 0
        out[i[ok]] = (pre[b[ok] + 1] - pre[a[ok]]) / span[ok]
    return out


# ----------------------------------------------------------------------------- fits, gate, scores, test (s.2-s.3)
def oof(df: pd.DataFrame, cal: pd.DatetimeIndex, features: list) -> dict:
    """Out-of-fold probabilities from G49's purged 5-fold on whole dates (embargo 21 sessions), both models."""
    x = df[features].to_numpy(float)
    y = df["meta"].to_numpy(int)
    w = df["w"].to_numpy(float)
    out = {m: np.full(len(df), np.nan) for m in MODELS}
    last, last_test = {}, None
    for tr_i, te_i in walk.purged_folds(df, cal):
        for m in MODELS:
            last[m] = walk.MetaModel(m).fit(x[tr_i], y[tr_i], w[tr_i])
            out[m][te_i] = last[m].predict(x[te_i])
        last_test = te_i
    # purged_kfold_split tests sessions [i * (n // 5), (i + 1) * (n // 5)), so the last n mod 5 sessions are in no
    # test fold. They sit after the last test block, inside its embargo, so the last fold's model (trained on
    # purged data before that block only) predicts them: every labelled event gets an out-of-fold probability.
    rest = np.flatnonzero(~np.isfinite(out[MODELS[0]]))
    if len(rest):
        p0 = df["p0"].to_numpy()
        assert (
            p0[rest].min() > p0[last_test].max()
        ), "untested events must follow the last test block"
        for m in MODELS:
            out[m][rest] = last[m].predict(x[rest])
    assert all(
        np.isfinite(v).all() for v in out.values()
    ), "every labelled event needs an out-of-fold probability"
    out["n_after_last_fold"] = int(len(rest))
    return out


def quantile_keep(
    value: np.ndarray, group: np.ndarray, q: float = Q_KEEP
) -> np.ndarray:
    """Keep a trade when its value is at or above the (1 - q) quantile of its ETF x side over the window."""
    thr = pd.Series(value).groupby(group).quantile(1 - q)
    return value >= thr.reindex(group).to_numpy()


class Rotation:
    """The side-matched rotation null (plan s.3): each ETF x side's keep flags, in time order, rotated by
    round(u n) places with one u per draw; the keep count of every group is asserted unchanged.
    """

    def __init__(self, group: np.ndarray, when: np.ndarray):
        self.group = group
        self.idx = np.lexsort((when, group))
        g = group[self.idx]
        starts = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
        sizes = np.diff(np.r_[starts, len(g)])
        self.n_of = np.repeat(sizes, sizes)
        self.start_of = np.repeat(starts, sizes)
        self.rank = np.arange(len(g)) - self.start_of

    def draw(self, keep: np.ndarray, u: float) -> np.ndarray:
        shift = np.rint(u * self.n_of).astype(int) % self.n_of
        src = self.idx[self.start_of + (self.rank - shift) % self.n_of]
        out = np.empty_like(keep)
        out[self.idx] = keep[src]
        assert np.array_equal(
            np.bincount(self.group, out.astype(float)),
            np.bincount(self.group, keep.astype(float)),
        ), "the rotation changed a keep share"
        return out


class FastIC:
    """``daily_ic``'s time-series IC and the delta-IC mean on fixed cells, in numpy (asserted equal)."""

    def __init__(self, y: np.ndarray, f: np.ndarray, cols: np.ndarray | None = None):
        mask = np.isfinite(y) & np.isfinite(f)
        if cols is not None:
            mask &= cols[None, :]
        self.mask = mask
        self.cnt = np.maximum(mask.sum(axis=0), 1)
        fm = np.where(mask, f, 0.0)
        rms = np.sqrt((fm**2).sum(axis=0) / self.cnt)
        self.b = np.where(mask, fm / np.where(rms > 0, rms, 1.0), 0.0)
        self.ic_y = self.ic(y)
        self.rows = np.isfinite(self.ic_y)

    def ic(self, s: np.ndarray) -> np.ndarray:
        sm = np.where(self.mask, s, 0.0)
        rms = np.sqrt((sm**2).sum(axis=0) / self.cnt)
        good = self.mask & (rms > 0)[None, :]
        a = np.where(good, sm / np.where(rms > 0, rms, 1.0), 0.0)
        den = good.sum(axis=1)
        return np.where(den > 0, (a * self.b).sum(axis=1) / np.maximum(den, 1), np.nan)

    def diff(self, g: np.ndarray) -> np.ndarray:
        return np.nan_to_num(self.ic(g)[self.rows]) - self.ic_y[self.rows]

    def mean(self, g: np.ndarray) -> float:
        return float(self.diff(g).mean())


def recorded_test(y, g, f, h: int, cal, cols) -> dict:
    """``signals condition``'s signal-base metric with its own functions: delta IC, Newey-West lag h, one-sided p."""
    fr = pd.DataFrame(f, index=cal, columns=cols)
    ic_u = daily_ic(pd.DataFrame(y, index=cal, columns=cols), fr, "time_series")
    ic_g = daily_ic(
        pd.DataFrame(g, index=cal, columns=cols), fr, "time_series"
    ).reindex(ic_u.index)
    diff = (ic_g.fillna(0.0) - ic_u)["ic"]
    return hac_mean_test(diff, h)


def forward(tr: np.ndarray, h: int) -> np.ndarray:
    """Excess return from the close of t to the close of t + h (cash earns 0 in the world)."""
    f = np.full(tr.shape, np.nan)
    f[:-h] = tr[h:] / tr[:-h] - 1
    return f


class Incidence:
    """Which cells each trade is in force on: after the close of t for entry <= t < exit (plan s.3)."""

    def __init__(self, pe: np.ndarray, p1: np.ndarray, col: np.ndarray, shape: tuple):
        t_n, n = shape
        length = np.maximum(p1 - pe, 0)
        who = np.repeat(np.arange(len(pe)), length)
        offset = np.arange(length.sum()) - np.repeat(np.cumsum(length) - length, length)
        cell = (np.repeat(pe, length) + offset) * n + np.repeat(col, length)
        self.m = sparse.csr_matrix(
            (np.ones(len(who)), (cell, who)), shape=(t_n * n, len(pe))
        )
        self.count = np.asarray(self.m.sum(axis=1)).ravel()
        self.shape = shape

    def score(self, value: np.ndarray, eligible: np.ndarray) -> np.ndarray:
        a = self.m @ value
        s = np.divide(
            a, self.count, out=np.zeros_like(a), where=self.count > 0
        ).reshape(self.shape)
        return np.where(eligible, s, np.nan)


def auc(y: np.ndarray, x: np.ndarray) -> float:
    return walk.auc(y, x) if len(y) else float("nan")


def null_rng(w: int, k: int, primary: str, gate: str) -> np.random.Generator:
    ids = {"trend": 0, "reversion": 1, "C1": 2, "C2": 3}
    gates = {
        "logistic": 0,
        "hgb": 1,
        "tilt": 2,
        "cluster": 3,
        "logistic_window": 4,
        "hgb_window": 5,
        "logistic_5fold": 6,
        "hgb_5fold": 7,
    }
    return np.random.default_rng([SEED, w, k, ids[primary], gates[gate]])


def common_state(w: int, t_n: int) -> np.ndarray:
    """The clustered gate's common date-level AR(1) state (21-session half-life), one path per world."""
    return ar1(np.random.default_rng([SEED, w, 99]), t_n, 1)[:, 0]


# ----------------------------------------------------------------------------- one design on one world
def read_design(
    lab: pd.DataFrame,
    tr: np.ndarray,
    eligible: np.ndarray,
    cal: pd.DatetimeIndex,
    tickers: list,
    name: str,
    h: int,
    gates: dict,
    w: int,
    k: int,
    scopes: dict,
    hold_free: np.ndarray | None,
    raw: dict,
) -> list:
    """Recorded test, rotation null and centred Z for every gate and scope of one design (plan s.3)."""
    side = lab["side"].to_numpy()
    ret = lab["ret"].to_numpy(float)
    group = lab["col"].to_numpy() * 2 + (side > 0)
    rot = Rotation(group, lab["p0"].to_numpy())
    f = forward(tr, h)
    sub = {s: np.flatnonzero(m) for s, m in scopes.items()}
    inc = {
        s: Incidence(
            lab["pe"].to_numpy()[i],
            lab["p1"].to_numpy()[i],
            lab["col"].to_numpy()[i],
            tr.shape,
        )
        for s, i in sub.items()
    }
    y = {s: inc[s].score(side[i].astype(float), eligible) for s, i in sub.items()}
    fast = {s: FastIC(y[s], f) for s in sub}
    if hold_free is not None:
        fast["hold_free"] = FastIC(y["pooled"], f, hold_free)
    rows = []
    for gate, keep in gates.items():
        us = null_rng(w, k, name, gate).uniform(*U_RANGE, N_NULL)
        nulls = {s: np.empty(N_NULL) for s in fast}
        for b, u in enumerate(us):
            kn = rot.draw(keep, u)
            for s, i in sub.items():
                g = inc[s].score((side * kn)[i].astype(float), eligible)
                nulls[s][b] = fast[s].mean(g)
                if s == "pooled" and "hold_free" in fast:
                    nulls["hold_free"][b] = fast["hold_free"].mean(g)
        raw[f"{name}_{gate}"] = np.stack([nulls[s] for s in fast])
        for s in fast:
            i = sub["pooled" if s == "hold_free" else s]
            g = inc["pooled" if s == "hold_free" else s].score(
                (side * keep)[i].astype(float), eligible
            )
            yy = y["pooled" if s == "hold_free" else s]
            if s == "hold_free":
                drop = ~hold_free[None, :]
                rt = recorded_test(
                    np.where(drop, np.nan, yy),
                    np.where(drop, np.nan, g),
                    f,
                    h,
                    cal,
                    tickers,
                )
            else:
                rt = recorded_test(yy, g, f, h, cal, tickers)
            s_fast = fast[s].mean(g)
            nm, nsd = float(nulls[s].mean()), float(nulls[s].std(ddof=1))
            lng, sht = side[i] > 0, side[i] < 0
            kk, rr = keep[i], ret[i]
            rows.append(
                {
                    "model": gate,
                    "scope": s,
                    "S": rt["mean"],
                    "S_fast": s_fast,
                    "t": rt["tstat"],
                    "p": rt["p_one_sided"],
                    "n_dates": rt["n_obs"],
                    "Z": (s_fast - nm) / nsd if nsd > 0 else float("nan"),
                    "null_mean": nm,
                    "null_sd": nsd,
                    "keep_L": float(kk[lng].mean()) if lng.any() else float("nan"),
                    "keep_S": float(kk[sht].mean()) if sht.any() else float("nan"),
                    "lift_L": float(rr[lng & kk].mean() - rr[lng].mean())
                    if lng.any()
                    else float("nan"),
                    "lift_S": float(rr[sht & kk].mean() - rr[sht].mean())
                    if sht.any()
                    else float("nan"),
                    "n_trades": int(len(i)),
                    "hold_free_names": int(hold_free.sum())
                    if s == "hold_free"
                    else None,
                }
            )
    return rows


def walk_forward(
    lab: pd.DataFrame, cal: pd.DatetimeIndex, features: list, y0: int
) -> dict:
    """G49's out-of-sample reading (``walk.walk_forward``; lead, 2026-12-06): at each year start, both models are
    refitted on the trades whose labels ended before the year start less the 21-session embargo, weighted by their
    uniqueness over that training set, and score the trades of that year. Trades before ``y0`` get no probability.
    The weights use the span from entry to label end (reversion enters a session after the event).
    """
    x = lab[features].to_numpy(float)
    y = lab["meta"].to_numpy(int)
    col, pe, p1 = (lab[c].to_numpy() for c in ("col", "pe", "p1"))
    year = pd.DatetimeIndex(cal[lab["p0"].to_numpy()]).year.to_numpy()
    out = {m: np.full(len(lab), np.nan) for m in MODELS}
    n_train = []
    for yr in range(y0, cal[-1].year + 1):
        te = np.flatnonzero(year == yr)
        if not len(te):
            continue
        tr_i = np.flatnonzero(p1 < walk.year_start(cal, yr) - walk.EMBARGO)
        u = uniqueness_fast(col[tr_i], pe[tr_i], p1[tr_i])
        w = u / np.nanmean(u)
        for m in MODELS:
            out[m][te] = walk.MetaModel(m).fit(x[tr_i], y[tr_i], w).predict(x[te])
        n_train.append(len(tr_i))
    out["n_train_first"] = int(n_train[0]) if n_train else 0
    return out


def past_keep(
    p: np.ndarray,
    group: np.ndarray,
    side: np.ndarray,
    when: np.ndarray,
    q: float = Q_KEEP,
    warm: int = WARM,
) -> np.ndarray:
    """Cutoff from the past only (lead, 2026-12-06): a trade is taken when its out-of-sample probability is at or
    above the 30% quantile of the earlier out-of-sample probabilities of the same ETF x side (event closes strictly
    before its own). Warm-up: with fewer than ``warm`` earlier ones, the same quantile of the earlier probabilities
    of the same side across all ETFs is used; with fewer than ``warm`` there too, the trade is taken.
    """
    df = pd.DataFrame(
        {"p": p, "g": group, "s": side, "t": when, "i": np.arange(len(p))}
    )
    df = df.sort_values(["t", "g"], kind="stable").reset_index(drop=True)
    own = df.groupby("g", sort=False)["p"].transform(
        lambda x: x.expanding().quantile(1 - q).shift(1)
    )
    n_own = df.groupby("g", sort=False).cumcount().to_numpy()
    cut = np.where(n_own >= warm, own.to_numpy(), np.nan)
    t_all, s_all, p_all = df["t"].to_numpy(), df["s"].to_numpy(), df["p"]
    for s in (1, -1):
        m = np.flatnonzero(s_all == s)
        if not len(m):
            continue
        qi = p_all.iloc[m].expanding().quantile(1 - q).to_numpy()
        before = np.searchsorted(
            t_all[m], t_all[m], side="left"
        )  # same-side trades on strictly earlier days
        pooled = np.where(before >= warm, qi[np.maximum(before - 1, 0)], np.nan)
        cut[m] = np.where(np.isnan(cut[m]), pooled, cut[m])
    keep = np.empty(len(p), bool)
    keep[df["i"].to_numpy()] = df["p"].to_numpy() >= np.nan_to_num(cut, nan=-np.inf)
    return keep


def past_keep_slow(
    p, group, side, when, q: float = Q_KEEP, warm: int = WARM
) -> np.ndarray:
    """The same rule by brute force, for the selftest."""
    keep = np.empty(len(p), bool)
    for i in range(len(p)):
        own = p[(group == group[i]) & (when < when[i])]
        pool = p[(side == side[i]) & (when < when[i])]
        if len(own) >= warm:
            keep[i] = p[i] >= np.quantile(own, 1 - q)
        elif len(pool) >= warm:
            keep[i] = p[i] >= np.quantile(pool, 1 - q)
        else:
            keep[i] = True
    return keep


def design_rows(
    lab: pd.DataFrame,
    probs: dict,
    tr_df: pd.DataFrame,
    eligible: np.ndarray,
    name: str,
    h: int,
    w: int,
    k: int,
    scopes: dict,
    hold_free,
    raw: dict,
    extra_gates: dict,
    side_probs: dict | None,
    timer: dict,
    key: str = "null",
) -> list:
    """Main gates (out-of-sample walk-forward probability, past-only cutoff) on every scope; the null checks and the
    side reads (whole-window cutoff; purged 5-fold) on the pooled scope; AUCs per side. Each part is timed apart for
    the timing rule (s.4)."""
    cal, tickers = tr_df.index, list(tr_df.columns)
    side = lab["side"].to_numpy()
    group = lab["col"].to_numpy() * 2 + (side > 0)
    when = lab["p0"].to_numpy()
    tr = tr_df.to_numpy()
    one = {"pooled": np.ones(len(lab), bool)}

    def run(part: str, make_gates, sc: dict, hf) -> list:
        t0 = time.perf_counter()
        got = read_design(
            lab, tr, eligible, cal, tickers, name, h, make_gates(), w, k, sc, hf, raw
        )
        timer[part] = timer.get(part, 0.0) + time.perf_counter() - t0
        return got

    rows = run(
        key,
        lambda: {m: past_keep(probs[m], group, side, when) for m in MODELS},
        scopes,
        hold_free,
    )
    if extra_gates:  # the null checks of s.7, read on the pooled scope
        rows += run("null_checks", lambda: extra_gates, one, None)
    if side_probs is not None:  # side reads, pooled scope only
        rows += run(
            "side_window",
            lambda: {f"{m}_window": quantile_keep(probs[m], group) for m in MODELS},
            one,
            None,
        )
        if side_probs:
            rows += run(
                "side_5fold",
                lambda: {
                    f"{m}_5fold": quantile_keep(p, group) for m, p in side_probs.items()
                },
                one,
                None,
            )
    else:
        side_probs = {}
    meta = lab["meta"].to_numpy(int)
    lng, sht = side > 0, side < 0
    every = {**probs, **{f"{m}_5fold": p for m, p in side_probs.items()}}
    for r in rows:
        base = r["model"].replace("_window", "")
        if base in every:
            r["auc_L"] = auc(meta[lng], every[base][lng])
            r["auc_S"] = auc(meta[sht], every[base][sht])
    return rows


def read_primary(
    world: dict,
    ev: dict,
    primary: str,
    w: int,
    k: int,
    y0: int,
    checks: bool,
    hold_free,
    raw: dict,
    timer: dict,
    fivefold: bool = False,
    side_reads: bool = True,
    pooled_only: bool = False,
) -> list:
    """(b) for one primary on one world: walk-forward fits, past-only gate, recorded test, rotation null, AUCs,
    lifts, on the out-of-sample span from ``y0`` (plan s.7 b, lead 2026-12-06)."""
    tr_df = world["tr"]
    cal = tr_df.index
    e = ev["events"][primary]
    lab = e[~e["censored"].astype(bool)].reset_index(drop=True)
    assert (
        lab["p1"] > lab["pe"]
    ).all(), "a labelled trade is held at least one session"
    feats = walk.FEATURES[primary] + ["planted"]
    t0 = time.perf_counter()
    wf = walk_forward(lab, cal, feats, y0)
    five = {}
    timer["fit"] = timer.get("fit", 0.0) + time.perf_counter() - t0
    if fivefold:
        t5 = time.perf_counter()
        u_all = uniqueness_fast(
            lab["col"].to_numpy(), lab["pe"].to_numpy(), lab["p1"].to_numpy()
        )
        lab["w"] = u_all / np.nanmean(u_all)
        f5 = oof(lab, cal, feats)
        five = {m: f5[m] for m in MODELS}
        timer["fit5"] = timer.get("fit5", 0.0) + time.perf_counter() - t5
    start = walk.year_start(cal, y0)
    oos = lab["p0"].to_numpy() >= start
    assert (
        np.isfinite(wf[MODELS[0]][oos]).all()
        and not np.isfinite(wf[MODELS[0]][~oos]).any()
    )
    probs = {m: wf[m][oos] for m in MODELS}
    five = {m: v[oos] for m, v in five.items()}
    lab = lab[oos].reset_index(drop=True)
    side = lab["side"].to_numpy()
    extra = {}
    if checks:
        group = lab["col"].to_numpy() * 2 + (side > 0)
        rng = np.random.default_rng([SEED, w, k, 0 if primary == "trend" else 1, 7])
        extra["tilt"] = rng.random(len(lab)) < np.where(side > 0, TILT[1], TILT[-1])
        extra["cluster"] = quantile_keep(
            common_state(w, len(cal))[lab["p0"].to_numpy()], group
        )
    eligible = ev["eligible"].copy()
    eligible[:start] = False  # the test runs on the out-of-sample span only
    scopes = {"pooled": np.ones(len(lab), bool)}
    if not pooled_only:
        scopes.update({"longs": side > 0, "shorts": side < 0})
    rows = design_rows(
        lab,
        probs,
        tr_df,
        eligible,
        primary,
        walk.HORIZON[primary],
        w,
        k,
        scopes,
        hold_free if primary == "reversion" else None,
        raw,
        extra,
        five if side_reads else None,
        timer,
    )
    meta, pl = lab["meta"].to_numpy(int), lab["planted"].to_numpy()
    lng, sht = side > 0, side < 0
    u = uniqueness_fast(
        lab["col"].to_numpy(), lab["pe"].to_numpy(), lab["p1"].to_numpy()
    )
    common = {
        "y0": int(y0),
        "n_train_first": wf["n_train_first"],
        "planted_auc_L": auc(meta[lng], pl[lng]),
        "planted_auc_S": auc(meta[sht], pl[sht]),
        "direction_auc": auc(meta, side),
        "long_share": float(lng.mean()),
        "n_eff": float(np.nansum(u)),
        "base_rate_L": float(meta[lng].mean()) if lng.any() else float("nan"),
        "base_rate_S": float(meta[sht].mean()) if sht.any() else float("nan"),
    }
    for r in rows:
        r.update(common)
    return rows


def read_cells(
    world: dict, ev: dict, w: int, k: int, y0: int, raw: dict, timer: dict
) -> list:
    """(c) C1 (daily long/cash) and C2 (daily long/short), fixed 21-session labels, the same walk-forward and
    past-only gate on the same out-of-sample span as (b) (plan s.7 c)."""
    tr_df = world["tr"]
    cal = tr_df.index
    start = walk.year_start(cal, y0)
    eligible = ev["eligible"].copy()
    eligible[:start] = False
    rows = []
    for arm in ("C1", "C2"):
        cells = ev["cells"]
        lab = (cells[cells["side"] > 0] if arm == "C1" else cells).reset_index(
            drop=True
        )
        t0 = time.perf_counter()
        wf = walk_forward(lab, cal, C_FEATURES, y0)
        timer["fit_c"] = timer.get("fit_c", 0.0) + time.perf_counter() - t0
        oos = lab["p0"].to_numpy() >= start
        probs = {m: wf[m][oos] for m in MODELS}
        lab = lab[oos].reset_index(drop=True)
        one = {"pooled": np.ones(len(lab), bool)}
        sub_rows = design_rows(
            lab,
            probs,
            tr_df,
            eligible,
            arm,
            walk.HORIZON["trend"],
            w,
            k,
            one,
            None,
            raw,
            {},
            None,
            timer,
            "null_c",
        )
        side = lab["side"].to_numpy()
        meta, pl = lab["meta"].to_numpy(int), lab["planted"].to_numpy()
        lng, sht = side > 0, side < 0
        u = uniqueness_fast(
            lab["col"].to_numpy(), lab["p0"].to_numpy(), lab["p1"].to_numpy()
        )
        for r in sub_rows:
            r.update(
                {
                    "scope": arm if r["scope"] == "pooled" else r["scope"],
                    "y0": int(y0),
                    "planted_auc_L": auc(meta[lng], pl[lng]),
                    "planted_auc_S": auc(meta[sht], pl[sht]),
                    "direction_auc": auc(meta, side),
                    "long_share": float(lng.mean()),
                    "n_eff": float(np.nansum(u)),
                }
            )
        rows += sub_rows
    return rows


# ----------------------------------------------------------------------------- tasks
_FACTS: dict = {}


def facts_for(path: str) -> dict:
    if path not in _FACTS:
        _FACTS[path] = read_facts(Path(path))
    return _FACTS[path]


def run_task(task: dict) -> dict:
    """One world at one strength: (b) for both primaries (+ null checks at strength 0), the window to 2021-12-31
    alone, and (c) when asked. Writes its result file; returns the rows."""
    facts = facts_for(task["facts"])
    w, k = task["w"], task["k"]
    kappa = task["kappa"]
    timer: dict = {}
    t_all = time.perf_counter()
    t0 = time.perf_counter()
    world = make_world(facts, world_noise(facts, w), kappa)
    timer["world"] = time.perf_counter() - t0
    hold_free = (
        np.asarray(task["hold_free"], bool)
        if task.get("hold_free") is not None
        else None
    )
    raw: dict = {}
    rows = []
    t0 = time.perf_counter()
    ev = build_events(world["tr"], world["planted"], "full", cells=task["with_c"])
    timer["events"] = time.perf_counter() - t0
    # G49's rule: the first year with 2,000 ended labels per primary (the small selftest world sets a lower count)
    min_train = int(task.get("min_train", walk.MIN_TRAIN))
    y0, _ = walk.first_oos_year(ev["events"], world["tr"].index, min_train)
    assert y0 is not None, "too few events for a first out-of-sample year"
    side = task.get("side", "window")
    assert side in SIDE_MODES, side
    for p in walk.PRIMARIES:
        for r in read_primary(
            world,
            ev,
            p,
            w,
            k,
            y0,
            task["checks"],
            hold_free,
            raw,
            timer,
            side == "both",
            side != "none",
        ):
            rows.append({"part": "b", "primary": p, **r})
    if task["with_c"]:
        for r in read_cells(world, ev, w, k, y0, raw, timer):
            rows.append({"part": "c", "primary": "trend", **r})
    if task["window"]:
        t0 = time.perf_counter()
        cw = cut_world(world, int(facts["n_real"]))
        evc = build_events(cw["tr"], cw["planted"], "full")
        raw_c: dict = {}
        for p in walk.PRIMARIES:
            for r in read_primary(
                cw, evc, p, w, k, y0, False, None, raw_c, {}, False, False, True
            ):
                if r["scope"] == "pooled" and r["model"] in MODELS:
                    rows.append({"part": "b_to2021", "primary": p, **r})
        raw.update({f"to2021_{a}": b for a, b in raw_c.items()})
        timer["window"] = time.perf_counter() - t0
    for r in rows:
        r.update(
            {
                "w": w,
                "k": k,
                "kappa_trend": kappa["trend"],
                "kappa_reversion": kappa["reversion"],
            }
        )
    timer["total"] = time.perf_counter() - t_all
    out = {
        "task": {a: b for a, b in task.items() if a != "hold_free"},
        "rows": rows,
        "timer": timer,
    }
    if task.get("out"):
        dest = Path(task["out"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(dest.with_suffix(".npz"), **raw)
        dest.write_text(json.dumps(out, default=float))
    return out


def pilot_task(task: dict) -> dict:
    """The pilot fits no model: within-side AUC of the planted column against the meta-label, per primary."""
    facts = facts_for(task["facts"])
    kap = task["kappa"]
    world = make_world(
        facts, world_noise(facts, task["w"]), {"trend": kap, "reversion": kap}
    )
    ev = build_events(world["tr"], world["planted"], "full")
    out = {"w": task["w"], "kappa": kap}
    for p in walk.PRIMARIES:
        e = ev["events"][p]
        e = e[~e["censored"].astype(bool)]
        side, meta, pl = (
            e["side"].to_numpy(),
            e["meta"].to_numpy(int),
            e["planted"].to_numpy(),
        )
        a_l, a_s = auc(meta[side > 0], pl[side > 0]), auc(meta[side < 0], pl[side < 0])
        out[p] = {"auc_L": a_l, "auc_S": a_s, "auc": (a_l + a_s) / 2, "n": int(len(e))}
    if task.get("out"):
        Path(task["out"]).parent.mkdir(parents=True, exist_ok=True)
        Path(task["out"]).write_text(json.dumps(out))
    return out


def pool_map(fn, tasks: list, workers: int) -> list:
    if workers <= 1:
        return [fn(t) for t in tasks]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, tasks))


# ----------------------------------------------------------------------------- (a) bars on real data
def bar_stats(x: np.ndarray) -> dict | None:
    x = x[np.isfinite(x)]
    if len(x) < 30:
        return None
    jb = float(stats.jarque_bera(x).statistic)
    return {
        "n": int(len(x)),
        "ac1": float(np.corrcoef(x[1:], x[:-1])[0, 1]),
        "skew": float(stats.skew(x)),
        "exkurt": float(stats.kurtosis(x)),
        "jb": jb,
        "jb_per_bar": jb / len(x),
    }


def dollar_bar_closes(dv: np.ndarray, start: int) -> np.ndarray:
    """A bar closes when close x volume summed since the last bar reaches 10 x the trailing 252-session mean
    daily dollar value (data <= t)."""
    trailing = pd.Series(dv).rolling(252, min_periods=252).mean().to_numpy()
    closes, cum = [], 0.0
    for t in range(start, len(dv)):
        cum += dv[t] if np.isfinite(dv[t]) else 0.0
        if np.isfinite(trailing[t]) and trailing[t] > 0 and cum >= 10 * trailing[t]:
            closes.append(t)
            cum = 0.0
    return np.array(closes, int)


def summarise(values: list) -> dict:
    v = np.array([x for x in values if x is not None and np.isfinite(x)])
    if not len(v):
        return {"n": 0}
    return {
        "n": int(len(v)),
        "median": float(np.median(v)),
        "p10": float(np.percentile(v, 10)),
        "p90": float(np.percentile(v, 90)),
    }


def part_a(real: dict, facts: dict) -> dict:
    """(a): events, uniqueness, long share and AFML ch. 2 bar statistics, real data to 2021-12-31, unconditional.
    No label value, barrier type or trade return is read: the label ends feed uniqueness only.
    """
    tr = real["tr"]
    cal = tr.index
    ev = build_events(tr, None, labels="t1")
    elig = ev["eligible"]
    etf_years = float(elig.sum() / 252)
    out = {
        "eligible_etf_years": etf_years,
        "n_etfs": int(elig.any(axis=0).sum()),
        "n_filled": real["n_filled"],
    }
    n_cusum = sum(len(v) for v in ev["cusum_pos"].values())
    out["events_per_etf_year"] = {"cusum": n_cusum / etf_years}
    mu = pd.Series(facts["mu"], index=facts["tickers"])
    for p in walk.PRIMARIES:
        e = ev["events"][p]
        h = walk.HORIZON[p]
        out["events_per_etf_year"][p] = len(e) / etf_years
        full = e[
            (e["pe"] + h <= len(cal) - 1) & (e["p1"] >= 0)
        ]  # H sessions after entry: never censored
        u = walk.uniqueness(
            full["col"].to_numpy(), full["pe"].to_numpy(), full["p1"].to_numpy()
        )
        n_by = e.groupby("ticker").size()
        out[p] = {
            "trades": int(len(e)),
            "trades_with_h_sessions_left": int(len(full)),
            "mean_uniqueness": float(np.nanmean(u)),
            "effective_n": float(np.nansum(u)),
            "long_share": float((e["side"] > 0).mean()),
            "mu_h_trade_weighted": float(
                (mu.reindex(n_by.index) * h * n_by).sum() / n_by.sum()
            ),
        }
    logtr = np.log(tr.to_numpy())
    dv = (real["close"] * real["volume"]).to_numpy(float)
    per = {"daily": [], "cusum_event": [], "dollar_value": []}
    bars_per_year = {"daily": [], "cusum_event": [], "dollar_value": []}
    for k, ticker in enumerate(tr.columns):
        ok = np.flatnonzero(elig[:, k])
        if len(ok) < 300:
            continue
        a, b = ok[0], ok[-1]
        years = (b - a + 1) / 252
        x = np.diff(logtr[a : b + 1, k])
        per["daily"].append(bar_stats(x))
        bars_per_year["daily"].append(len(x) / years)
        pos = ev["cusum_pos"].get(ticker, np.array([], int))
        per["cusum_event"].append(bar_stats(np.diff(logtr[pos, k])))
        bars_per_year["cusum_event"].append(len(pos) / years)
        col_dv = dv[:, k]
        if np.nansum(col_dv) > 0:
            closes = dollar_bar_closes(col_dv, a)
            per["dollar_value"].append(bar_stats(np.diff(logtr[closes, k])))
            bars_per_year["dollar_value"].append(len(closes) / years)
    out["bars"] = {}
    for kind, items in per.items():
        good = [i for i in items if i is not None]
        out["bars"][kind] = {
            "etfs": len(good),
            "bars_per_etf_year": summarise(bars_per_year[kind]),
            **{
                s: summarise([i[s] for i in good])
                for s in ("ac1", "skew", "exkurt", "jb", "jb_per_bar")
            },
        }
    return out


def break_even(a: dict) -> dict:
    """(d) rule 3, both drift terms, at the planned gate and for the tilt gate."""
    out = {}
    for p in walk.PRIMARIES:
        pl = a[p]["long_share"]
        ps = 1 - pl
        mu_h = a[p]["mu_h_trade_weighted"]
        tilt = (TILT[1] * pl * mu_h - TILT[-1] * ps * mu_h) / np.sqrt(
            TILT[1] * pl + TILT[-1] * ps
        ) - (pl - ps) * mu_h
        out[p] = {
            "pi_L": pl,
            "pi_S": ps,
            "mu_H": mu_h,
            "required_lift_per_trade": (1 / np.sqrt(Q_KEEP) - 1) * (pl - ps) * mu_h,
            "factor": 1 / np.sqrt(Q_KEEP) - 1,
            "tilt_gate_drift_term": float(tilt),
        }
    return out


# ----------------------------------------------------------------------------- reads (b)-(e)
def wilson(k: int, n: int, z: float = 1.96) -> list:
    if n == 0:
        return [float("nan"), float("nan")]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [float(c - h), float(c + h)]


def above_nominal(k: int, n: int, p: float) -> float:
    return (
        float(stats.binomtest(k, n, p, alternative="greater").pvalue)
        if n
        else float("nan")
    )


def probit_min_effect(x: np.ndarray, y: np.ndarray, level: float = 0.20) -> dict:
    """(e): the planted within-side AUC at which a probit of the world-level pass on AUC - 0.5 crosses ``level``."""
    if len(np.unique(y)) < 2:
        return {"auc_at_level": None, "note": "no variation in the pass indicator"}

    def nll(b):
        q = np.clip(stats.norm.cdf(b[0] + b[1] * x), 1e-12, 1 - 1e-12)
        return -np.sum(y * np.log(q) + (1 - y) * np.log(1 - q))

    res = minimize(
        nll, [stats.norm.ppf(np.clip(y.mean(), 0.01, 0.99)), 10.0], method="Nelder-Mead"
    )
    a, b = res.x
    if b <= 0:
        return {
            "auc_at_level": None,
            "note": "fitted slope is not positive",
            "a": float(a),
            "b": float(b),
        }
    x_l = (stats.norm.ppf(level) - a) / b
    return {
        "auc_at_level": float(0.5 + x_l),
        "extrapolated": bool(x_l > x.max()),
        "a": float(a),
        "b": float(b),
    }


def centred(df: pd.DataFrame, z_star: float, k_steps: list, n0: int, n: int) -> dict:
    """Bar from the strength-0 worlds, power per strength with a Wilson interval and the normal approximation."""
    z0 = df[(df["k"] == 0) & (df["w"] < n0)]["Z"].dropna().to_numpy()
    if len(z0) < 3:
        return {}
    bar = float(z0.mean() + z_star * z0.std(ddof=1))
    out = {
        "n0": int(len(z0)),
        "bar": bar,
        "z0_mean": float(z0.mean()),
        "z0_sd": float(z0.std(ddof=1)),
        "z0_skew": float(stats.skew(z0)),
        "z0_exkurt": float(stats.kurtosis(z0)),
        "strength0_pass_rate": float((z0 > bar).mean()),
        "power": {},
    }
    for k in k_steps:
        if k == 0:
            continue
        nk = (
            n[int(k)] if isinstance(n, dict) else n
        )  # stop rule 1 may add worlds at one step
        zk = df[(df["k"] == k) & (df["w"] < nk)]["Z"].dropna().to_numpy()
        if not len(zk):
            continue
        hits = int((zk > bar).sum())
        out["power"][int(k)] = {
            "n": int(len(zk)),
            "passes": hits,
            "power": hits / len(zk),
            "wilson95": wilson(hits, len(zk)),
            "normal_approx": float(stats.norm.cdf((zk.mean() - bar) / zk.std(ddof=1)))
            if len(zk) > 2
            else None,
            "z_mean": float(zk.mean()),
        }
    return out


def reads(
    df: pd.DataFrame,
    a: dict | None,
    pilot: dict | None,
    n0: int,
    n: int,
    n_c: int,
    extra: dict | None = None,
) -> dict:
    """(b)-(e) and the stop reads. ``extra`` maps a primary to the step where stop rule 1 added N_EXTRA worlds;
    only that primary's read at that step uses them (the bar stays)."""

    def n_for(p: str) -> dict:
        return {
            k: n + N_EXTRA if (extra or {}).get(p) == k else n
            for k in range(1, len(GRID[p]))
        }

    out: dict = {
        "b": {},
        "null_checks": {},
        "to2021": {},
        "c": {},
        "e": {},
        "stop": {},
        "dropped_steps": {},
    }
    for (
        p
    ) in (
        walk.PRIMARIES
    ):  # stop rule 5: a grid point the pilot cannot reach is read nowhere
        gone = [
            int(s)
            for s, v in (pilot or {}).get(p, {}).get("kappa", {}).items()
            if v is None
        ]
        out["dropped_steps"][p] = gone
        df = df[~((df["primary"] == p) & df["k"].isin(gone))]
    b = df[df["part"] == "b"]
    for p in walk.PRIMARIES:
        zs = Z_STAR[p]
        ps = P_STAR[p]
        n_p = n_for(p)
        bp = b[b["primary"] == p]
        out["b"][p] = {}
        for m in MODELS:
            out["b"][p][m] = {}
            for s in list(SCOPES) + (["hold_free"] if p == "reversion" else []):
                d = bp[(bp["model"] == m) & (bp["scope"] == s)]
                if d.empty:
                    continue
                d0 = d[(d["k"] == 0) & (d["w"] < n0)]
                fp = int(((d0["p"] <= ps) & (d0["S"] > 0)).sum())
                read = {
                    "recorded_test_strength0": {
                        "n": int(len(d0)),
                        "false_passes": fp,
                        "rate": fp / max(len(d0), 1),
                        "binomial_p_vs_p_star": above_nominal(fp, len(d0), ps),
                        "t_mean": float(d0["t"].mean()),
                        "t_sd": float(d0["t"].std(ddof=1)),
                        "S_mean": float(d0["S"].mean()),
                        "S_sd": float(d0["S"].std(ddof=1)),
                    },
                    "centred": centred(d, zs, sorted(d["k"].unique()), n0, n_p),
                    "by_step": {},
                }
                for k in sorted(d["k"].unique()):
                    dk = d[(d["k"] == k) & (d["w"] < (n0 if k == 0 else n_p[int(k)]))]
                    read["by_step"][int(k)] = {
                        "target_auc": GRID[p][int(k)],
                        "planted_auc": float(
                            ((dk["planted_auc_L"] + dk["planted_auc_S"]) / 2).mean()
                        ),
                        "model_auc_L": float(dk["auc_L"].mean()),
                        "model_auc_S": float(dk["auc_S"].mean()),
                        "direction_auc": float(dk["direction_auc"].mean()),
                        "lift_L": float(dk["lift_L"].mean()),
                        "lift_S": float(dk["lift_S"].mean()),
                        "keep_L": float(dk["keep_L"].mean()),
                        "keep_S": float(dk["keep_S"].mean()),
                        "recorded_pass_rate": float(
                            ((dk["p"] <= ps) & (dk["S"] > 0)).mean()
                        ),
                    }
                if s == "hold_free":
                    read["hold_free_names"] = int(d["hold_free_names"].dropna().iloc[0])
                out["b"][p][m][s] = read
        # null checks at strength 0, pooled
        nc = {}
        for gate in ("tilt", "cluster"):
            d0 = bp[(bp["model"] == gate) & (bp["scope"] == "pooled") & (bp["k"] == 0)]
            if d0.empty:
                continue
            fp = int(((d0["p"] <= ps) & (d0["S"] > 0)).sum())
            row = {
                "n": int(len(d0)),
                "recorded_passes": fp,
                "recorded_rate": fp / len(d0),
                "recorded_binomial_p": above_nominal(fp, len(d0), ps),
                "z_mean": float(d0["Z"].mean()),
                "z_sd": float(d0["Z"].std(ddof=1)),
                "keep_L": float(d0["keep_L"].mean()),
                "keep_S": float(d0["keep_S"].mean()),
            }
            for m in MODELS:
                bar = out["b"][p][m].get("pooled", {}).get("centred", {}).get("bar")
                if bar is None:
                    continue
                hits = int((d0["Z"] > bar).sum())
                row[f"centred_vs_{m}_bar"] = {
                    "passes": hits,
                    "rate": hits / len(d0),
                    "binomial_p": above_nominal(hits, len(d0), ps),
                }
            nc[gate] = row
        out["null_checks"][p] = nc
        # the window to 2021-12-31 alone
        bw = df[(df["part"] == "b_to2021") & (df["primary"] == p)]
        out["to2021"][p] = {
            m: centred(bw[bw["model"] == m], zs, sorted(bw["k"].unique()), n0, n)
            for m in MODELS
        }
        # (e) probit, pooled and per side, both models
        out["e"][p] = {}
        for m in MODELS:
            out["e"][p][m] = {}
            for s in SCOPES:
                c = out["b"][p][m].get(s, {}).get("centred", {})
                if not c:
                    continue
                d = bp[(bp["model"] == m) & (bp["scope"] == s)]
                d = d[
                    d["w"] < np.array([n0 if k == 0 else n_p[int(k)] for k in d["k"]])
                ]
                x = np.array([GRID[p][int(k)] - 0.5 for k in d["k"]])
                y = (d["Z"].to_numpy() > c["bar"]).astype(float)
                out["e"][p][m][s] = probit_min_effect(x, y)
    # (c): own bars from w < n_c at strength 0
    c = df[df["part"] == "c"]
    bt = b[b["primary"] == "trend"]
    arms = {
        "C1": c[c["scope"] == "C1"],
        "C2": c[c["scope"] == "C2"],
        "C3": bt[bt["scope"] == "pooled"],
        "C4": bt[bt["scope"] == "longs"],
    }
    for arm, d in arms.items():
        d = d[(d["w"] < n_c) & d["k"].isin(C_STEPS)]
        out["c"][arm] = {
            m: centred(d[d["model"] == m], Z_STAR["trend"], list(C_STEPS), n_c, n_c)
            for m in MODELS
        }
    # stop reads (plan s.7)
    for p in walk.PRIMARIES:
        r = out["b"][p]
        sc1 = {}
        for m in MODELS:
            pw = (
                r[m]
                .get("pooled", {})
                .get("centred", {})
                .get("power", {})
                .get(HALVED[p])
            )
            sc1[m] = pw
        below = all(v is not None and v["power"] < 0.20 for v in sc1.values())
        near = any(
            v is not None and v["wilson95"][0] <= 0.20 <= v["wilson95"][1]
            for v in sc1.values()
        )
        hold = any(
            r[m]
            .get("pooled", {})
            .get("recorded_test_strength0", {})
            .get("binomial_p_vs_p_star", 1)
            < 0.05
            for m in MODELS
        )
        tilt = out["null_checks"][p].get("tilt", {})
        null_fail = any(
            tilt.get(f"centred_vs_{m}_bar", {}).get("binomial_p", 1) < 0.05
            for m in MODELS
        )
        out["stop"][p] = {
            "halved_prior_step": HALVED[p],
            "halved_prior_auc": GRID[p][HALVED[p]],
            "power_at_halved_prior": sc1,
            "stop_condition_1": bool(below),
            "near_the_line": bool(near),
            "hold_rule_5": bool(hold),
            "null_check_failed": bool(null_fail),
            "extra_worlds_at_step": (extra or {}).get(p),
        }
    # side reads, pooled scope: the whole-window cutoff on the walk-forward probabilities; purged 5-fold
    out["side_reads"] = {}
    for p in walk.PRIMARIES:
        bp = b[(b["primary"] == p) & (b["scope"] == "pooled")]
        sr = {}
        for m in SIDE_MODELS:
            d = bp[bp["model"] == m]
            if d.empty:
                continue
            d0 = d[(d["k"] == 0) & (d["w"] < n0)]
            fp = int(((d0["p"] <= P_STAR[p]) & (d0["S"] > 0)).sum())
            steps = sorted(d["k"].unique())
            sr[m] = {
                "recorded_test_strength0": {
                    "n": int(len(d0)),
                    "false_passes": fp,
                    "rate": fp / max(len(d0), 1),
                    "binomial_p_vs_p_star": above_nominal(fp, len(d0), P_STAR[p]),
                },
                "centred": centred(d, Z_STAR[p], steps, n0, n_for(p)),
                "model_auc_by_step": {
                    int(k): float(
                        ((d[d["k"] == k]["auc_L"] + d[d["k"] == k]["auc_S"]) / 2).mean()
                    )
                    for k in steps
                },
            }
        out["side_reads"][p] = sr
    # the first out-of-sample year per world (G49's rule: 2,000 ended labels per primary) and the first training set
    first = b.drop_duplicates(["primary", "w", "k"])
    out["oos_start"] = {
        p: {
            "y0_min": int(first[first["primary"] == p]["y0"].min()),
            "y0_median": float(first[first["primary"] == p]["y0"].median()),
            "y0_max": int(first[first["primary"] == p]["y0"].max()),
            "n_train_first_median": float(
                first[first["primary"] == p]["n_train_first"].median()
            ),
        }
        for p in walk.PRIMARIES
        if (first["primary"] == p).any()
    }
    if a is not None:
        out["d"] = {"source": SOURCE_REAL + " (arithmetic on (a))", **break_even(a)}
    if pilot is not None:
        out["pilot"] = {"source": SOURCE_SYN, **pilot}
    for key in (
        "b",
        "null_checks",
        "to2021",
        "c",
        "e",
        "stop",
        "dropped_steps",
        "side_reads",
        "oos_start",
    ):
        out[key] = {"source": SOURCE_SYN, **out[key]}
    return out


# ----------------------------------------------------------------------------- outputs
def write_worlds_csv(df: pd.DataFrame, path: Path) -> None:
    cols = [
        "source",
        "part",
        "w",
        "k",
        "primary",
        "model",
        "scope",
        "kappa_trend",
        "kappa_reversion",
        "S",
        "t",
        "p",
        "Z",
        "null_mean",
        "null_sd",
        "keep_L",
        "keep_S",
        "auc_L",
        "auc_S",
        "lift_L",
        "lift_S",
        "planted_auc_L",
        "planted_auc_S",
        "direction_auc",
        "long_share",
        "n_trades",
        "n_eff",
        "y0",
        "n_train_first",
    ]
    d = (
        df.assign(source=SOURCE_SYN)
        .reindex(columns=cols)
        .sort_values(["part", "primary", "model", "scope", "k", "w"])
    )
    buf = io.StringIO()
    d.to_csv(buf, index=False, float_format="%.6g")
    with open(path, "wb") as fh, gzip.GzipFile(
        filename="", mode="wb", fileobj=fh, mtime=0
    ) as gz:
        gz.write(buf.getvalue().encode())


def env() -> dict:
    import scipy
    import sklearn

    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "scikit-learn": sklearn.__version__,
        "threads": {
            v: os.environ.get(v)
            for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
        },
    }


def jdump(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=float) + "\n")


def log_run(cmd: str, **info) -> None:
    """Append one line per finished command to the run log (plan s.9), with the commit it ran on."""
    import subprocess

    head = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    dirty = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT
    )
    row = {
        "cmd": cmd,
        "finished": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "commit": head.stdout.strip(),
        "uncommitted_files": len([x for x in dirty.stdout.splitlines() if x.strip()]),
        **info,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "runlog.jsonl", "a") as fh:
        fh.write(json.dumps(row, default=float) + "\n")


# ----------------------------------------------------------------------------- selftest (run 1)
def selftest(timing: bool, workers: int) -> dict:
    """Made-up panels only (no real data): the pipeline end to end, the vectorised uniqueness equals G49's, the
    rotation keeps every keep share, the numpy IC equals daily_ic, the honest n matches the plan; then the timing
    rule of plan s.4 on a full-size made-up panel."""
    res: dict = {}
    for p, (ps, zs) in PLAN_PZ.items():
        assert abs(P_STAR[p] - ps) / ps < 0.005 and abs(Z_STAR[p] - zs) < 0.0015, (
            p,
            P_STAR[p],
            Z_STAR[p],
        )
    alt = HONEST["reversion"]["alternative"]["z_star"]
    assert (
        abs(alt - 2.214) < 0.0015
        and abs(HONEST["trend"]["with_eda_looks"]["z_star"] - 2.008) < 0.0015
    )
    assert abs(HONEST["reversion"]["with_eda_looks"]["z_star"] - 2.473) < 0.0015
    res["honest_n"] = HONEST
    small = madeup_facts(n_names=10, start="2006-01-03", seed=3)
    path = OUT / "selftest" / "facts_small.npz"
    save_facts(small, path)
    noise = world_noise(small, 0)
    w0 = make_world(small, noise, {"trend": 0.0, "reversion": 0.0})
    # the sequential path at kappa 0 is the vectorised path
    tiny = make_world(small, noise, {"trend": 1e-300, "reversion": 0.0})
    assert np.allclose(
        w0["tr"].to_numpy(), tiny["tr"].to_numpy(), equal_nan=True, rtol=1e-12
    )
    w1 = make_world(small, noise, {"trend": 0.3, "reversion": 0.3})
    # the sides the generator pushes with are walk.series_state's sides on the generated prices
    agree = {"trend": [], "reversion": []}
    for k, c in enumerate(w1["tr"].columns):
        s = w1["tr"][c].dropna()
        assert np.isfinite(s.to_numpy()).all()
        st = walk.series_state(s, D)
        off = int(small["first"][k])
        for p, colname in (("trend", "trend_side"), ("reversion", "rev_side")):
            gen = w1["sides"][p][off : off + len(s), k][:-1]
            ref = st[colname].fillna(0.0).to_numpy()[:-1]
            agree[p].append(float(np.mean(gen == ref)))
    res["generator_side_agreement_min"] = {p: min(v) for p, v in agree.items()}
    assert min(res["generator_side_agreement_min"].values()) >= 0.9999, res[
        "generator_side_agreement_min"
    ]
    ev = build_events(w1["tr"], w1["planted"], "full", cells=True)
    for p in walk.PRIMARIES:
        e = ev["events"][p]
        e = e[~e["censored"].astype(bool)]
        a = walk.uniqueness(e["col"].to_numpy(), e["pe"].to_numpy(), e["p1"].to_numpy())
        b = uniqueness_fast(e["col"].to_numpy(), e["pe"].to_numpy(), e["p1"].to_numpy())
        assert np.allclose(a, b, equal_nan=True, rtol=1e-12, atol=1e-14), p
        res[f"events_{p}"] = int(len(e))
        assert (e["pe"] - e["p0"] == ENTRY_LAG[p]).all()
    cells = ev["cells"]
    a = walk.uniqueness(
        cells["col"].to_numpy(), cells["p0"].to_numpy(), cells["p1"].to_numpy()
    )
    b = uniqueness_fast(
        cells["col"].to_numpy(), cells["p0"].to_numpy(), cells["p1"].to_numpy()
    )
    assert np.allclose(a, b, equal_nan=True, rtol=1e-12, atol=1e-14)
    res["cells"] = int(len(cells))
    # numpy IC = daily_ic, and its mean = hac_mean_test's mean
    e = ev["events"]["trend"]
    e = e[~e["censored"].astype(bool)].reset_index(drop=True)
    side = e["side"].to_numpy()
    inc = Incidence(
        e["pe"].to_numpy(), e["p1"].to_numpy(), e["col"].to_numpy(), w1["tr"].shape
    )
    y = inc.score(side.astype(float), ev["eligible"])
    rng = np.random.default_rng(1)
    keep = rng.random(len(e)) < 0.7
    g = inc.score(side * keep.astype(float), ev["eligible"])
    f = forward(w1["tr"].to_numpy(), 21)
    fast = FastIC(y, f)
    cal, cols = w1["tr"].index, list(w1["tr"].columns)
    ref_y = daily_ic(
        pd.DataFrame(y, cal, cols), pd.DataFrame(f, cal, cols), "time_series"
    )["ic"]
    got_y = pd.Series(fast.ic_y, cal).dropna()
    assert np.allclose(
        got_y.reindex(ref_y.dropna().index), ref_y.dropna(), rtol=1e-10, atol=1e-13
    )
    rt = recorded_test(y, g, f, 21, cal, cols)
    assert abs(rt["mean"] - fast.mean(g)) < 1e-12, (rt["mean"], fast.mean(g))
    # a gate that keeps nothing in one ETF: daily_ic drops that ETF's cells; FastIC must too
    keep2 = keep.copy()
    keep2[e["col"].to_numpy() == 0] = False
    g2 = inc.score(side * keep2.astype(float), ev["eligible"])
    assert abs(recorded_test(y, g2, f, 21, cal, cols)["mean"] - fast.mean(g2)) < 1e-12
    # the past-only cutoff equals its brute-force definition (same-day trades across ETFs included)
    rng2 = np.random.default_rng(5)
    n_t = 3000
    when_t = np.sort(rng2.integers(0, 400, n_t))
    group_t = rng2.integers(0, 12, n_t)
    side_t = np.where(group_t % 2 == 1, 1, -1)
    keep_t = np.unique(np.c_[when_t, group_t], axis=0, return_index=True)[
        1
    ]  # one trade per group and day
    when_t, group_t, side_t = when_t[keep_t], group_t[keep_t], side_t[keep_t]
    p_t = rng2.random(len(when_t))
    fast_k = past_keep(p_t, group_t, side_t, when_t)
    slow_k = past_keep_slow(p_t, group_t, side_t, when_t)
    assert np.array_equal(fast_k, slow_k), int((fast_k != slow_k).sum())
    res["past_keep_share"] = float(fast_k.mean())
    # rotation keeps every group's keep count (asserted inside draw) and moves the flags
    group = e["col"].to_numpy() * 2 + (side > 0)
    rot = Rotation(group, e["p0"].to_numpy())
    kn = rot.draw(keep, 0.5)
    res["rotation_changed_share"] = float((kn != keep).mean())
    assert res["rotation_changed_share"] > 0.2
    # one full task on the small world: every read finite
    t = {
        "facts": str(path),
        "w": 0,
        "k": 1,
        "kappa": {"trend": 0.05, "reversion": 0.1},
        "checks": True,
        "with_c": True,
        "window": True,
        "side": "both",
        "min_train": 300,  # 10 made-up names give too few events for G49's 2,000
        "hold_free": list(np.arange(10) % 2 == 0),
        "out": str(OUT / "selftest" / "task_small.json"),
    }
    out = run_task(t)
    df = pd.DataFrame(out["rows"])
    need = ["S", "t", "p", "Z", "null_sd"]
    assert df[need].notna().all().all(), df[df[need].isna().any(axis=1)][
        ["part", "primary", "model", "scope"]
    ]
    assert np.allclose(df["S"], df["S_fast"], rtol=1e-9, atol=1e-12)
    assert set(df["part"]) == {"b", "c", "b_to2021"}
    b_models = set(df[df["part"] == "b"]["model"])
    assert b_models == set(MODELS) | {"tilt", "cluster"} | set(SIDE_MODELS), b_models
    assert set(df[df["part"] != "b"]["model"]) == set(MODELS)
    assert (df[df["part"] == "b_to2021"]["scope"] == "pooled").all()
    res["small_task_y0"] = int(df["y0"].iloc[0])
    res["small_task_rows"] = int(len(df))
    res["small_task_timer"] = out["timer"]
    if timing:
        res["timing"] = timing_rule(workers)
    jdump(res, OUT / "selftest" / "selftest.json")
    log_run("selftest", data="made-up panels only", timing=bool(timing))
    return res


def timing_rule(workers: int) -> dict:
    """Plan s.4, amended for the walk-forward design (lead, 2026-12-06). ``workers`` full-size made-up tasks run in
    parallel at strength 0 with every part on: (b) with the null checks, the window to 2021, (c) and both side
    reads. The full set is projected part by part. The main set is (b), the null checks, the window to 2021 and
    (c). Above 90 minutes on ``workers`` processes, N0, N and N_C are cut in proportion, to no fewer than 40, 30
    and 30; if the main set still does not fit at the floors, the run stops and the projection is reported. Side
    reads are then added at the chosen counts in the lead's order (whole-window cutoff, then purged 5-fold) while
    the projection stays within 90 minutes."""
    big = madeup_facts(n_names=104)
    path = OUT / "selftest" / "facts_full.npz"
    save_facts(big, path)
    base = {"facts": str(path), "hold_free": list(np.arange(104) % 2 == 0), "out": None}
    batch = [
        {
            **base,
            "w": 500 + i,
            "k": 0,
            "kappa": {"trend": 0.0, "reversion": 0.0},
            "checks": True,
            "with_c": True,
            "window": True,
            "side": "both",
        }
        for i in range(workers)
    ]
    t0 = time.perf_counter()
    outs = pool_map(run_task, batch, workers)
    wall = time.perf_counter() - t0
    tm = pd.DataFrame([o["timer"] for o in outs]).fillna(0.0).mean()

    def part(*keys: str) -> float:
        return float(sum(tm.get(x, 0.0) for x in keys))

    total = part("total")
    parts = {
        "checks": part("null_checks"),
        "side_window": part("side_window"),
        "side_5fold": part("fit5", "side_5fold"),
        "window_to2021": part("window"),
        "c": part("fit_c", "null_c"),
    }
    parts["b_main"] = total - sum(parts.values())
    slow = (
        wall / total
    )  # the batch's wall time over one task's mean time (task imbalance)

    def project(n0: int, n: int, n_c: int, side: str) -> float:
        extra = {
            "none": 0.0,
            "window": parts["side_window"],
            "both": parts["side_window"] + parts["side_5fold"],
        }
        per = parts["b_main"] + parts["window_to2021"] + extra[side]
        sec = (
            n0 * (per + parts["checks"]) + 4 * n * per + n_c * len(C_STEPS) * parts["c"]
        )
        return sec * slow / workers / 60

    counts = None
    for f in np.linspace(1, 0, 101):
        cand = (max(int(N0 * f), 40), max(int(N_POWER * f), 30), max(int(N_C * f), 30))
        if project(*cand, "none") <= 90:
            counts = cand
            break
        if cand == (40, 30, 30):
            break
    if counts is None:
        decision = {
            "stop": True,
            "projected_minutes_at_floors": project(40, 30, 30, "none"),
        }
    else:
        side = "none"
        for s_mode in ("window", "both"):
            if project(*counts, s_mode) > 90:
                break
            side = s_mode
        decision = {
            "stop": False,
            "N0": counts[0],
            "N": counts[1],
            "N_C": counts[2],
            "side": side,
            "projected_minutes": project(*counts, side),
        }
    return {
        "source": SOURCE_MADEUP,
        "workers": workers,
        "batch_wall_s": wall,
        "task_mean_s": total,
        "parts_s": parts,
        "timer_mean_s": {a: float(b) for a, b in tm.items()},
        "parallel_slowdown": slow,
        "projected_minutes_full_counts": {
            m: project(N0, N_POWER, N_C, m) for m in SIDE_MODES
        },
        "decision": decision,
    }


def planned(lead_call: str | None = None) -> dict:
    """The counts and side reads the timing rule chose (s.4). Power and reads refuse to run without them, unless
    the timing rule stopped the run and the lead's call (s.9 row 1b) is passed with explicit counts.
    """
    st = OUT / "selftest" / "selftest.json"
    dec = (
        json.loads(st.read_text()).get("timing", {}).get("decision")
        if st.exists()
        else None
    )
    if not dec:
        raise SystemExit(
            "no timing decision: run `selftest` with timing first (plan s.4)"
        )
    if dec["stop"] and not lead_call:
        raise SystemExit(f"the timing rule stopped the run (plan s.4): {dec}")
    return dec


# ----------------------------------------------------------------------------- CLI
def cmd_real() -> None:
    real = load_real()
    facts = shape_facts(real)
    save_facts(facts, OUT / "facts.npz")
    a = part_a(real, facts)
    shape = {
        "sessions_real": int(facts["n_real"]),
        "sessions_total": int(len(facts["cal"])),
        "first_session": str(pd.Timestamp(facts["cal"][0]).date()),
        "etfs": int(len(facts["tickers"])),
        "mu_daily_median": float(np.median(facts["mu"])),
        "mu_annual_median": float(np.median(facts["mu"]) * 252),
        "sigma_annual_median": float(np.median(facts["sigma"]) * np.sqrt(252)),
        "sigma_annual_p10_p90": [
            float(np.percentile(facts["sigma"] * np.sqrt(252), q)) for q in (10, 90)
        ],
        "corr_max_offdiag": facts["max_offdiag"],
        "corr_min_eigenvalue_before_floor": facts["min_eig"],
    }
    a = {"source": SOURCE_REAL, **a}
    shape = {
        "source": SOURCE_REAL + "; used only to shape the synthetic worlds",
        **shape,
    }
    jdump({"a": a, "d": break_even(a), "shape": shape, "env": env()}, OUT / "real.json")
    log_run("real", data="lake to 2021-12-31")
    print(
        json.dumps(
            {"a": a, "d": break_even(a), "shape": shape}, indent=1, default=float
        )
    )


def cmd_pilot(workers: int) -> None:
    fpath = str(OUT / "facts.npz")
    tasks = [
        {
            "facts": fpath,
            "w": w,
            "kappa": k,
            "out": str(OUT / "pilot" / f"k{k}_w{w}.json"),
        }
        for k in KAPPA_GRID
        for w in PILOT_WORLDS
    ]
    todo = [t for t in tasks if not Path(t["out"]).exists()]
    pool_map(pilot_task, todo, workers)
    res = [json.loads(Path(t["out"]).read_text()) for t in tasks]
    table = {}
    for p in walk.PRIMARIES:
        by = (
            pd.DataFrame([{"kappa": r["kappa"], "auc": r[p]["auc"]} for r in res])
            .groupby("kappa")["auc"]
            .mean()
        )
        x, yv = by.index.to_numpy(), np.maximum.accumulate(by.to_numpy() - 0.5)
        kap = {}
        for step, target in enumerate(GRID[p]):
            if step == 0:
                kap[step] = 0.0
            elif target - 0.5 > yv.max():
                kap[step] = None  # stop rule 5: unreachable with kappa <= 0.5
            else:
                kap[step] = float(np.interp(target - 0.5, yv, x))
        table[p] = {
            "auc_by_kappa": {str(a): float(b) for a, b in by.items()},
            "kappa": kap,
        }
    jdump(table, OUT / "pilot.json")
    log_run("pilot", data="synthetic", worlds=len(tasks))
    print(json.dumps(table, indent=1))


def cmd_power(
    workers: int,
    n0: int,
    n: int,
    n_c: int,
    window: bool,
    extra: str | None,
    side: str,
    lead_call: str | None,
) -> None:
    from core.universe import TradableRegistry

    fpath = str(OUT / "facts.npz")
    facts = read_facts(Path(fpath))
    reg = TradableRegistry.load()
    if not reg.available:
        raise SystemExit(
            "the local tradable list is unavailable: F7 cannot be read; stopping (plan s.7 b4)"
        )
    held = reg.hold_map(list(facts["tickers"]))
    hold_free = [
        t not in held for t in facts["tickers"]
    ]  # in memory only; never written per name
    pilot = json.loads((OUT / "pilot.json").read_text())
    tasks = []
    steps = [(w, 0) for w in range(n0)] + [
        (w, k) for k in range(1, 5) for w in range(n)
    ]
    if extra:
        k_extra = int(extra)
        steps = [(w, k_extra) for w in range(n, n + N_EXTRA)]
    for w, k in steps:
        kap = {p: pilot[p]["kappa"][str(k)] for p in walk.PRIMARIES}
        # stop rule 5: a point the pilot cannot reach is dropped for that primary (reads skip it); the world is
        # still built at kappa 0.5 so the other primary's point runs
        kap = {p: (v if v is not None else KAPPA_MAX) for p, v in kap.items()}
        tasks.append(
            {
                "facts": fpath,
                "w": w,
                "k": k,
                "kappa": kap,
                "checks": k == 0,
                "with_c": (not extra) and k in C_STEPS and w < n_c,
                "window": window and not extra,
                "side": side,
                "hold_free": hold_free,
                "out": str(OUT / "tasks" / f"w{w:03d}_k{k}.json"),
            }
        )
    todo = [t for t in tasks if not Path(t["out"]).exists()]
    print(f"{len(tasks)} tasks, {len(todo)} to run, {workers} workers", flush=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, o in enumerate(ex.map(run_task, todo)):
            print(
                f"[{time.perf_counter() - t0:7.0f}s] {i + 1}/{len(todo)} w={o['task']['w']} k={o['task']['k']} "
                f"{o['timer']['total']:.0f}s",
                flush=True,
            )
    log_run(
        "power",
        data="synthetic",
        tasks=len(tasks),
        ran=len(todo),
        wall_s=time.perf_counter() - t0,
        n0=n0,
        n=n,
        n_c=n_c,
        extra_step=extra,
        side=side,
        lead_call=lead_call,
        hold_free_names=int(sum(hold_free)),
    )


def cmd_reads(
    n0: int, n: int, n_c: int, extra: dict, side: str, lead_call: str | None
) -> None:
    rows = []
    for fp in sorted((OUT / "tasks").glob("w*_k*.json")):
        rows += json.loads(fp.read_text())["rows"]
    df = pd.DataFrame(rows)
    real = (
        json.loads((OUT / "real.json").read_text())
        if (OUT / "real.json").exists()
        else None
    )
    pilot = (
        json.loads((OUT / "pilot.json").read_text())
        if (OUT / "pilot.json").exists()
        else None
    )
    st_path = OUT / "selftest" / "selftest.json"
    selftest_json = json.loads(st_path.read_text()) if st_path.exists() else {}
    log = OUT / "runlog.jsonl"
    runlog = (
        [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    )
    r = reads(df, real["a"] if real else None, pilot, n0, n, n_c, extra)
    timing = selftest_json.get("timing")
    out = {
        "goal": "G46",
        "kind": "triage (non-trial)",
        "plan": "triage_g46.md",
        "sources": {
            "a, d, shape": SOURCE_REAL,
            "b, c, e, null_checks, to2021, side_reads, oos_start, stop, pilot": SOURCE_SYN,
            "timing_rule": SOURCE_MADEUP,
            "honest_n": SOURCE_LEDGER,
        },
        "settings": {
            "seed": SEED,
            "q_keep": Q_KEEP,
            "n_null": N_NULL,
            "n0": n0,
            "n": n,
            "n_c": n_c,
            "grid": GRID,
            "kappa_grid": KAPPA_GRID,
            "fracdiff_d": D,
            "real_clock": REAL_CLOCK,
            "synthetic_end": SYN_END,
            "warm": WARM,
            "side_reads": side,
            "extra_worlds": {
                p: {"step": k, "worlds": N_EXTRA} for p, k in extra.items()
            },
            "lead_call": lead_call,
        },
        "honest_n": {"source": SOURCE_LEDGER, **HONEST},
        "a": {**real["a"], "source": SOURCE_REAL} if real else None,
        "shape": {
            **real["shape"],
            "source": SOURCE_REAL + "; used only to shape the synthetic worlds",
        }
        if real
        else None,
        **r,
        "timing_rule": {**timing, "source": SOURCE_MADEUP} if timing else None,
        "run_log": runlog,
        "env": env(),
    }
    jdump(out, JSON_OUT)
    write_worlds_csv(df, CSV_OUT)
    print(json.dumps(r["stop"], indent=1, default=float))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["selftest", "real", "pilot", "power", "reads"])
    ap.add_argument("-w", "--workers", type=int, default=6)
    ap.add_argument("--no-timing", action="store_true")
    ap.add_argument(
        "--n0", type=int, default=None, help="default: the timing decision (s.4)"
    )
    ap.add_argument(
        "--n", type=int, default=None, help="default: the timing decision (s.4)"
    )
    ap.add_argument(
        "--n-c", type=int, default=None, help="default: the timing decision (s.4)"
    )
    ap.add_argument(
        "--side",
        choices=SIDE_MODES,
        default=None,
        help="default: the timing decision (s.4)",
    )
    ap.add_argument("--no-window", action="store_true")
    ap.add_argument(
        "--extra-step",
        default=None,
        help="stop rule 1: 40 more worlds once at this step (the halved prior: trend 1, reversion 2)",
    )
    ap.add_argument(
        "--extra-for",
        default="",
        help="reads: primaries (comma list) for which stop rule 1 added worlds at the halved prior",
    )
    ap.add_argument(
        "--lead-call",
        default=None,
        help="the lead's call after a timing stop (plan s.9 row 1b); counts and --side are then explicit",
    )
    a = ap.parse_args()
    if a.cmd == "selftest":
        print(json.dumps(selftest(not a.no_timing, a.workers), indent=1, default=float))
    elif a.cmd == "real":
        cmd_real()
    elif a.cmd == "pilot":
        cmd_pilot(a.workers)
    else:
        dec = planned(a.lead_call)
        if dec["stop"] and (None in (a.n0, a.n, a.n_c) or a.side is None):
            raise SystemExit(
                "after a timing stop the lead's call sets the run: pass --n0, --n, --n-c and --side"
            )
        n0 = a.n0 if a.n0 is not None else dec["N0"]
        n = a.n if a.n is not None else dec["N"]
        n_c = a.n_c if a.n_c is not None else dec["N_C"]
        side = a.side or dec["side"]
        if a.cmd == "power":
            cmd_power(
                a.workers, n0, n, n_c, not a.no_window, a.extra_step, side, a.lead_call
            )
        else:
            extra = {p: HALVED[p] for p in a.extra_for.split(",") if p}
            assert set(extra) <= set(walk.PRIMARIES), extra
            cmd_reads(n0, n, n_c, extra, side, a.lead_call)


if __name__ == "__main__":
    main()
