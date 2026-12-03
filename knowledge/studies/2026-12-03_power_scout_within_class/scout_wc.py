# 2026-12-03: created by researcher ml-signal-demo, plan G43 (RF-TEAM power scout round 2). Follows scout_plan.md.
"""G43: W1 (12-1 momentum) and W6 (52-week high) ranked within asset class, on G42's simulated worlds.

SIMULATED WORLDS ONLY. The worlds, the tests and the helpers are G42's (../2026-12-03_power_scout/scout.py),
imported unchanged. What is new here: within-class ranking for these two scores, a per-class planted strength
(W1), an equity-only universe (W6) and calibration from 200 worlds.

The diag_* columns were added after the first run (not the pass rule): the screen's cross-sectional
baseline rule (rule set 1, kept by set 2) against momentum_12_1 ranked across the whole universe, i.e. a
higher mean raw rank IC than that baseline and a positive spanning alpha over its top-third book.

    python knowledge/studies/2026-12-03_power_scout_within_class/scout_wc.py run --workers 8
"""

from __future__ import annotations

import argparse
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
G42 = HERE.parent / "2026-12-03_power_scout"
sys.path.insert(0, str(G42))
import scout  # noqa: E402  (G42 harness: simulate, _rankz, nw_t, alpha_t, wilson, shape)

DATA = HERE / "data"
H = 21
N_W = 200
EQUITY = ("equity_us_sector_theme", "equity_international", "equity_us_broad_style")

# scout_plan.md section 2: halved ICs, AMP (2013) Table I Panel B momentum Factor Sharpe
AMP_IC = {
    "equity_us_sector_theme": 0.0214,
    "equity_international": 0.0214,
    "equity_us_broad_style": 0.0214,
    "rates": 0.0078,
    "credit": 0.0078,
    "commodities": 0.0142,
}
LENSES = {
    "W1": dict(
        name="12-1 momentum within class, 104 core",
        score="mom",
        classes=tuple(AMP_IC),
        ic_by_class=AMP_IC,
    ),
    "W6": dict(
        name="52-week high within equity class, 77 equity",
        score="high52",
        classes=EQUITY,
        ic_by_class={c: 0.018 for c in EQUITY},
    ),
}
if os.environ.get(
    "G43_W6_ALL_CLASSES"
):  # --w6-all-classes: rank W6 in all six, IC 0 outside equity
    LENSES["W6"]["classes"] = tuple(AMP_IC)
    LENSES["W6"]["ic_by_class"] = {c: (0.018 if c in EQUITY else 0.0) for c in AMP_IC}


def pooled_ic(lid: str, cls: np.ndarray) -> float:
    """Name-weighted plausible IC over the lens's universe (scout_plan.md section 2)."""
    L = LENSES[lid]
    v = [L["ic_by_class"][c] for c in cls if c in L["classes"]]
    return float(np.mean(v))


def world(args) -> dict:
    """One simulated world; `scale` multiplies the per-class plausible ICs (0 = null, 1 = planted at the IC)."""
    lid, scale, seed, f = args
    L = LENSES[lid]
    rng = np.random.default_rng(seed)
    r = scout.simulate(f, rng)
    T, N = r.shape
    cls = f["classes"].to_numpy()
    inside = np.isin(cls, L["classes"])
    kname = np.array([L["ic_by_class"].get(c, 0.0) for c in cls]) * scale
    S = f["s_xs"][H]
    lr = np.log1p(np.nan_to_num(r, nan=0.0))
    ics, books, bases, used = [], [], [], []
    raw_s, raw_b, bbooks = [], [], []  # diagnostic: the screen's momentum_12_1 baseline
    for i in range(252, T - H, H):
        live = np.isfinite(r[i - 251 : i + H + 1]).all(axis=0) & inside
        if live.sum() < 5:
            continue
        logp = np.cumsum(lr[: i + 1], axis=0)  # through the block date
        if L["score"] == "mom":
            s = logp[i - 21] - logp[i - 252]
        else:  # high52
            s = logp[i] - logp[i - 251 : i + 1].max(axis=0)
        z = np.full(N, np.nan)
        for c in np.unique(cls[live]):
            m = live & (cls == c)
            if m.sum() >= 3:
                z[m] = scout._rankz(s[m])
        m = np.isfinite(z)
        if m.sum() < 5:
            continue
        if scale:  # plant: per-class strength, drift over the next H sessions
            add = np.where(m, kname * z * S / H, 0.0)
            r[i + 1 : i + H + 1] += add
            lr[i + 1 : i + H + 1] = np.log1p(
                np.nan_to_num(r[i + 1 : i + H + 1], nan=0.0)
            )
        fwd = lr[i + 1 : i + H + 1].sum(axis=0)
        fd = fwd.copy()
        for c in np.unique(cls[m]):
            mm = m & (cls == c)
            fd[mm] = fwd[mm] - fwd[mm].mean()
        ics.append(
            float(np.corrcoef(z[m], scout._rankz(np.where(m, fd, np.nan))[m])[0, 1])
        )
        day = r[i + 1 : i + H + 1][:, m]
        zz = z[m]
        books.append(day[:, zz >= np.quantile(zz, 2 / 3)].mean(axis=1))
        # baseline: 12-1 ranked across the lens's whole universe; ICs against raw forward ranks
        zb = scout._rankz(np.where(m, logp[i - 21] - logp[i - 252], np.nan))[m]
        fr = scout._rankz(np.where(m, fwd, np.nan))[m]
        raw_s.append(float(np.corrcoef(zz, fr)[0, 1]))
        raw_b.append(float(np.corrcoef(zb, fr)[0, 1]))
        bbooks.append(day[:, zb >= np.quantile(zb, 2 / 3)].mean(axis=1))
        bases.append(day.mean(axis=1))
        used.append(int(m.sum()))
    ics = np.array(ics)
    return {
        "lens": lid,
        "scale": scale,
        "seed": seed,
        "ic_mean": float(np.nanmean(ics)),
        "ic_t": scout.nw_t(ics, 2),
        "book_t": scout.alpha_t(np.concatenate(books), np.concatenate(bases), H),
        "n_blocks": len(ics),
        "names_avg": float(np.mean(used)),
        "raw_ic_spec": float(np.nanmean(raw_s)),
        "raw_ic_mom_base": float(np.nanmean(raw_b)),
        "span_t_vs_mom": scout.alpha_t(
            np.concatenate(books), np.concatenate(bbooks), H
        ),
    }


def _pmap(jobs, workers):
    with ProcessPoolExecutor(workers) as ex:
        return pd.DataFrame(list(ex.map(world, jobs, chunksize=4)))


def run(workers: int):
    p = G42 / "data" / "shape.pkl"
    if not p.exists():
        scout.shape()
    f = pickle.loads(p.read_bytes())["core"]
    cls = f["classes"].to_numpy()
    DATA.mkdir(exist_ok=True)
    first = []
    for lid in LENSES:
        first += [(lid, 0.0, 1000 + s, f) for s in range(N_W)]
        first += [(lid, 1.0, 5000 + s, f) for s in range(N_W)]
    runs = _pmap(first, workers)
    rows, second = {}, []
    for lid in LENSES:
        g = runs[runs.lens == lid]
        ic = pooled_ic(lid, cls)
        inc = g[g.scale == 1].ic_mean.mean() - g[g.scale == 0].ic_mean.mean()
        cal = ic / inc  # realised pooled increment = the plausible pooled IC
        rows[lid] = dict(ic=ic, inc=inc, cal=cal)
        second += [(lid, cal, 9000 + s, f) for s in range(N_W)]
        second += [(lid, 2 * cal, 10000 + s, f) for s in range(N_W)]
    runs = pd.concat([runs, _pmap(second, workers)], ignore_index=True)
    runs.to_csv(DATA / "runs.csv", index=False, float_format="%.6g")
    out = []
    for lid, L in LENSES.items():
        g = runs[runs.lens == lid]
        null = g[g.scale == 0]
        ic_bar, bk_bar = null.ic_t.quantile(0.95), null.book_t.quantile(0.95)
        R = rows[lid]
        for lab, sc in (
            ("0", 0.0),
            ("planted", 1.0),
            ("calibrated", R["cal"]),
            ("calibrated_twice", 2 * R["cal"]),
        ):
            sub = g[np.isclose(g.scale, sc)]
            both = ((sub.ic_t > ic_bar) & (sub.book_t > bk_bar)).mean()
            lo, hi = scout.wilson(both, len(sub))
            vs_mom = (sub.raw_ic_spec > sub.raw_ic_mom_base) & (sub.span_t_vs_mom > 0)
            both_mom = ((sub.ic_t > ic_bar) & (sub.book_t > bk_bar) & vs_mom).mean()
            out.append(
                dict(
                    lens=lid,
                    name=L["name"],
                    strength=lab,
                    scale=sc,
                    pooled_plausible_ic=R["ic"],
                    increment_at_planted=R["inc"],
                    worlds=len(sub),
                    power=both,
                    power_lo95=lo,
                    power_hi95=hi,
                    ic_only_power=(sub.ic_t > ic_bar).mean(),
                    book_only_power=(sub.book_t > bk_bar).mean(),
                    realised_ic_mean=sub.ic_mean.mean(),
                    realised_increment=sub.ic_mean.mean() - null.ic_mean.mean(),
                    ic_t_mean=sub.ic_t.mean(),
                    book_t_mean=sub.book_t.mean(),
                    ic_bar_null95=ic_bar,
                    book_bar_null95=bk_bar,
                    null_ic_t_mean=null.ic_t.mean(),
                    null_ic_sd_across_worlds=null.ic_mean.std(),
                    blocks=sub.n_blocks.mean(),
                    names_avg=sub.names_avg.mean(),
                    diag_beats_mom_share=vs_mom.mean(),
                    diag_power_with_mom_rule=both_mom,
                    diag_raw_ic_spec=sub.raw_ic_spec.mean(),
                    diag_raw_ic_mom_base=sub.raw_ic_mom_base.mean(),
                    diag_span_t_vs_mom=sub.span_t_vs_mom.mean(),
                )
            )
    tab = pd.DataFrame(out)
    tab.to_csv(HERE / "power_table.csv", index=False, float_format="%.4g")
    c = ["lens", "strength", "power", "power_lo95", "power_hi95", "ic_only_power"]
    c += ["book_only_power", "realised_increment", "ic_t_mean", "ic_bar_null95"]
    print(tab[c].round(3).to_string())
    d = ["lens", "strength", "diag_beats_mom_share", "diag_power_with_mom_rule"]
    d += ["diag_raw_ic_spec", "diag_raw_ic_mom_base", "diag_span_t_vs_mom"]
    print(tab[d].round(3).to_string())


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--w6-all-classes", action="store_true")
    a = ap.parse_args()
    if a.w6_all_classes and not os.environ.get("G43_W6_ALL_CLASSES"):
        os.environ["G43_W6_ALL_CLASSES"] = "1"  # spawned workers re-import the module
        os.execv(sys.executable, [sys.executable] + sys.argv)
    run(a.workers)


if __name__ == "__main__":
    main()
