# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G176). Committed before its first run.
"""False passes, fake hedges and power of a rule that confirms a hedge ("risk role"). Design and simulation only.

Reads saved train-period results and nothing else: no price, nothing after 2021-12-31, and no row before 1993-01-01
(1970-1992 is reserved, RES-001; those rows of one file are dropped as text before any number is parsed).

FIXED HERE, BEFORE THE FIRST RUN
--------------------------------
Weekly returns over cash. M = the 60/40, h = the hedge net of its costs at 10% volatility, B = the base book, E = US stocks.

1. SHAPE. h = a + b_up max(M,0) + b_dn min(M,0) + e (Henriksson and Merton 1981). Down state: a week in which the 60/40
   loses to cash; about 4 weeks in 10, known without a model, frequent enough to count. Pass: b_dn < 0 by a one-sided
   circular block bootstrap (26 weeks, 2,000 draws), on the full window AND without its first year. LEVEL: the largest
   one at which zero effect passes at most 2.2% of the time at 4.75, 10 and 20 years alike (G171's recorded rate).
2. COST. alpha = mean(h) - beta mean(M), a year: what the hedge earns beyond holding less of the 60/40 at the same beta.
   Cost = -alpha. Pass: H0 "cost >= CAP" rejected at one-sided 10% by the same bootstrap (non-inferiority).
   Cost is read over ALL weeks: leaving the crash weeks out would fail every fairly priced option-like hedge.
   CAP, written before any run: the book's own arithmetic. One slot = a third of the book's volatility. The best hedge we
   can imagine (correlation -0.5 with the book) then cuts volatility, and roughly the drawdown, by
   1 - sqrt(1 + 1/9 - 1/3) = 12%. Calmar rises only if return falls by less. Book: 3.2% volatility, Sharpe 0.5, so 1.6% a
   year; 12% of it is 0.19%, on a slot of 1.07% volatility. That is 1.8% a year at 10% volatility, rounded to CAP = 2%.
3. BOOK. B + w h against "just hold less stock": B plus a trim of E with the same beta to M as w h has in the window.
   Pass: max drawdown shallower AND Calmar higher AND return above zero on the window, AND both better in at least a share
   Q of 300 bootstrapped paths. Q: the smallest of 0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95 at which EVERY fake hedge passes the
   full rule at most 5% of the time at all three lengths; 0.95, and said so, if none does.
   The level and Q are chosen on one set of simulated histories; every rate reported comes from a second, separate set.

Fakes (10% volatility): short stocks at 0.2% a year; the same as a plain cut of the equity weight, free; short ANOTHER
stock index (correlation 0.9) at 0.2%; long volatility that bleeds 8% a year (b_dn -0.9, b_up -0.6); pure noise.
Priors at 10% volatility, "half" halves the effect and leaves the running cost:
  IDEA-105  half of the saved betas; down months +0.574%, up months -0.25% (G171's written prior).
  IDEA-103  half of the saved betas and of the saved mean, 1993-2021 (no spec, so no prior number existed; the 1968-74
            drawdown that carried its EDA lies in the reserved window and is not used).
  IDEA-100  Sharpe 0.187 (G170's written prior) with its saved betas.
Positive controls: an option-like hedge (b_dn -0.9, b_up -0.3) that is fairly priced (alpha 0), or earns 2% or 5% a year.
Markets: M keeps its saved weekly shape, mean set to 4% a year (Sharpe about 0.4); E has volatility 16%, correlation 0.95
with M and no alpha to it; B has its saved beta, residual and link to the idea's residual, and Sharpe 0.5.

Pre-declared alternatives, reported beside the rule and never swapped in silently: plain slope in step 1; cap 5%; cost
level 5% and 20%; the 60/40 itself as the book; CONVEXITY (b_dn < b_up at 5%) in place of the share Q; step 1 + 2 alone.
TODAY: mean of h in the 60/40's down months, block 6, both legs at 0.0352 (IDEA-105's rule, G171), on the same histories.

Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=. python docs/plans/2026-12-20_risk_role_confirmation_rule_sim.py   (about 10 minutes on 6 processes)
"""

from __future__ import annotations

import gzip
import io
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parents[1] / "knowledge/studies"
OUT = HERE / "2026-12-20_risk_role_confirmation_rule_sim.json"
FIRST, LAST = "1993-01-01", "2021-12-31"

SIMS, DRAWS, PATHS, SEED = 2000, 2000, 300, 20261220
BLOCK, YEAR = 26, 52
WEEKS = {4.75: 248, 10: 522, 20: 1044}
VOL, MEAN_M, SHARPE_B, VOL_B, SLOT = 0.10, 0.04, 0.5, 0.032, 1 / 3
VOL_E, RHO_E = 0.16, 0.95
CAP, CAP_WIDE, COST_LEVEL = 0.02, 0.05, 0.10
NULL_MAX, FAKE_MAX = 0.022, 0.05
Q_GRID = (0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
TODAY_LEVEL = 0.0352
FAKES = ("short_stocks", "cut_equity_weight", "short_other_index", "bleeding_long_vol", "noise")  # fmt: skip
IDEAS = ("IDEA-105", "IDEA-103", "IDEA-100")
CONTROLS = {"option_like_fair": 0.0, "option_like_2pct": 0.02, "option_like_5pct": 0.05}


# ---------------------------------------------------------------- saved train months
def read(path: str) -> pd.DataFrame:
    """Rows from 1993 to 2021 only; the others are dropped as text."""
    f = STUDIES / path
    with gzip.open(f, "rt") if f.suffix == ".gz" else open(f) as fh:
        head = next(fh)
        rows = [r for r in fh if FIRST <= r[:10] <= LAST]
    return pd.read_csv(io.StringIO(head + "".join(rows)), index_col=0, parse_dates=True)


def week(r: pd.Series) -> pd.Series:
    return (1 + r.dropna()).resample("W-FRI").prod() - 1


def split(h: np.ndarray, m: np.ndarray) -> tuple[float, float, np.ndarray]:
    """b_up, b_dn and the residual of the two-slope regression."""
    x = np.column_stack([np.ones(len(m)), np.maximum(m, 0), np.minimum(m, 0)])
    c = np.linalg.lstsq(x, h, rcond=None)[0]
    return float(c[1]), float(c[2]), h - x @ c


@lru_cache(maxsize=1)
def sources() -> dict:
    com = "2026-12-19_eda_commodity-trend-carry/results/"
    pst, cme = read(com + "daily.csv.gz"), read(com + "seen_cme_daily.csv.gz")
    lab = read(com + "seen_cme_label.csv")["P6040"]
    ins = read("2026-12-16_eda_duration-insurance/results/proxy_daily.csv.gz")
    v0 = read("2026-12-19_sandbox_credit-vol-scaling/results/variants_daily.csv.gz")[
        "V0"
    ]
    r1 = week(
        read("2026-12-19_sandbox_credit-v0-book/results/book_daily.csv.gz")["A"].dropna()  # fmt: skip
    )
    pairs = {
        "IDEA-105": [
            (week(pst["TC"]) - week(pst["LO"]), week(pst["P6040"])),
            (week(cme["TC"]) - week(cme["LO"]), week(lab)),
        ],
        "IDEA-103": [(week(ins["A"]) - week(ins["plain"]), week(ins["plain"]))],
        "IDEA-100": [(week(v0), week(ins["plain"]))],
    }
    out: dict = {"ideas": {}}
    mw = week(ins["plain"])
    for name, ps in pairs.items():
        parts = []
        for h, m in ps:
            j = pd.concat([h, m], axis=1, keys=["h", "m"], sort=True).dropna()
            own = float(j["h"].std() * np.sqrt(YEAR))
            j["h"] *= VOL / own
            up, dn, e = split(j["h"].to_numpy(), j["m"].to_numpy())
            # the book's link to this hedge's residual, where the two overlap (2010-2021)
            k = pd.concat(
                [r1, mw, pd.Series(e, j.index)], axis=1, keys=["b", "m", "e"], sort=True
            ).dropna()
            lam = 0.0
            if len(k) > 100:
                x = np.column_stack([np.ones(len(k)), k["m"], k["e"]])
                lam = float(np.linalg.lstsq(x, k["b"].to_numpy(), rcond=None)[0][2])
            parts.append(
                {
                    "m": j["m"].to_numpy(),
                    "e": e,
                    "up": up,
                    "dn": dn,
                    "lam": lam,
                    "own_vol": own,
                    "mean": float(j["h"].mean() * YEAR),
                    "weeks": len(j),
                    "from": str(j.index[0].date()),
                    "to": str(j.index[-1].date()),
                }
            )
        if len({p["lam"] == 0.0 for p in parts}) == 2:  # the early sample has no book
            lam = next(p["lam"] for p in parts if p["lam"])
            for p in parts:
                p["lam"] = lam
        out["ideas"][name] = parts
    k = pd.concat([r1, mw], axis=1, keys=["b", "m"], sort=True).dropna()
    beta = float(k.cov().loc["b", "m"] / k["m"].var())
    res = (k["b"] - beta * k["m"]).to_numpy()
    out["book"] = {"beta": beta, "res": res - res.mean(), "weeks": len(k)}
    return out


def draw(n: int, size: int, rng: np.random.Generator) -> np.ndarray:
    start = rng.integers(0, size, int(np.ceil(n / BLOCK)))
    return ((start[:, None] + np.arange(BLOCK)) % size).reshape(-1)[:n]


# ---------------------------------------------------------------- one simulated history
def history(kind: str, effect: float, n: int, rng: np.random.Generator) -> dict:
    src = sources()
    idea = kind if kind in IDEAS else "IDEA-105"
    parts = src["ideas"][idea]
    p = parts[rng.integers(len(parts))]
    m0 = p["m"] - p["m"].mean() + MEAN_M / YEAR
    idx = draw(n, len(m0), rng)
    m = m0[idx]
    sd_e, sd_w = VOL_E / np.sqrt(YEAR), VOL / np.sqrt(YEAR)
    noise = rng.standard_t(5, (2, n)) / np.sqrt(5 / 3)
    load = RHO_E * sd_e / m0.std(ddof=1)
    stocks = load * m + np.sqrt(1 - RHO_E**2) * sd_e * noise[0]
    s10 = stocks * sd_w / sd_e  # stocks at 10% volatility
    lam, e = 0.0, np.zeros(n)

    def two_slope(up: float, dn: float, res0: np.ndarray | None, mean: float | None, alpha: float):  # fmt: skip
        """Two-slope hedge whose long-run mean is ``mean``, or beta times the 60/40's plus ``alpha`` (a year)."""
        core0 = up * np.maximum(m0, 0) + dn * np.minimum(m0, 0)
        beta = np.cov(core0, m0)[0, 1] / m0.var(ddof=1)
        target = mean if mean is not None else beta * MEAN_M + alpha
        if res0 is None:
            left = max(sd_w**2 - core0.var(ddof=1), (0.3 * sd_w) ** 2)
            res = np.sqrt(left) * noise[1]
        else:
            res = (res0 - res0.mean())[idx]
        return core0[idx] - core0.mean() + res + target / YEAR, res

    if kind in IDEAS:
        lam = p["lam"]
        if kind == "IDEA-105":
            down = 0.333  # share of down months in the two saved samples (G174)
            mean = 12 * (down * 0.005735 * effect - (1 - down) * 0.0025)
            mean *= VOL / p["own_vol"]
            w = 0.5 * effect
        elif kind == "IDEA-103":
            mean, w = 0.5 * p["mean"], 0.5 * effect
        else:
            mean, w = 0.187 * effect * VOL, 1.0
        h, e = two_slope(w * p["up"], w * p["dn"], p["e"], mean, 0.0)
    elif kind == "zero":
        h, e = two_slope(0.0, 0.0, p["e"], 0.0, 0.0)
    elif kind == "noise":
        h = sd_w * noise[1]
    elif kind == "cut_equity_weight":
        h = -s10
    elif kind == "short_stocks":
        h = -s10 - 0.002 / YEAR
    elif kind == "short_other_index":
        h = -(0.9 * s10 + np.sqrt(1 - 0.81) * sd_w * noise[1]) - 0.002 / YEAR
    elif kind == "bleeding_long_vol":
        h, _ = two_slope(-0.6, -0.9, None, None, -0.08)
    else:
        h, _ = two_slope(-0.3, -0.9, None, None, CONTROLS[kind])

    b = src["book"]
    u = b["res"][draw(n, len(b["res"]), rng)]
    book = b["beta"] * (m - MEAN_M / YEAR) + lam * e + u
    book = book + SHARPE_B * VOL_B / YEAR
    return {"h": h, "m": m, "stocks": stocks, "book": book}


# ---------------------------------------------------------------- the tests
def boot_sums(x: np.ndarray, block: int, rng: np.random.Generator) -> np.ndarray:
    """Circular block bootstrap sums of the rows of ``x``: (rows, DRAWS)."""
    n = x.shape[1]
    k = int(np.ceil(n / block))
    last = n - block * (k - 1)
    start = rng.integers(0, n, (DRAWS, k))
    c = np.concatenate(
        [np.zeros((len(x), 1)), np.cumsum(np.hstack([x, x[:, :block]]), axis=1)], 1
    )
    full, part = c[:, block : block + n] - c[:, :n], c[:, last : last + n] - c[:, :n]  # fmt: skip
    return full[:, start[:, :-1]].sum(2) + part[:, start[:, -1]]


def regressions(h: np.ndarray, m: np.ndarray, rng: np.random.Generator) -> dict:
    """Bootstrap p-values: b_dn >= 0, slope >= 0, b_dn >= b_up, and cost >= each cap."""
    up, dn = np.maximum(m, 0), np.minimum(m, 0)
    n = len(h)
    s = boot_sums(np.stack([up, dn, h, up * up, dn * dn, up * h, dn * h]), BLOCK, rng)
    uu = s[3] - s[0] ** 2 / n
    dd = s[4] - s[1] ** 2 / n
    ud = -s[0] * s[1] / n
    uh = s[5] - s[0] * s[2] / n
    dh = s[6] - s[1] * s[2] / n
    det = uu * dd - ud**2
    b_dn, b_up = (uu * dh - ud * uh) / det, (dd * uh - ud * dh) / det
    slope = (uh + dh) / (uu + dd + 2 * ud)
    alpha = (s[2] - slope * (s[0] + s[1])) / n * YEAR
    return {
        "down": float((b_dn >= 0).mean()),
        "slope": float((slope >= 0).mean()),
        "convex": float((b_dn >= b_up).mean()),
        "cost": float((alpha <= -CAP).mean()),
        "cost_wide": float((alpha <= -CAP_WIDE).mean()),
    }


def today(h: np.ndarray, m: np.ndarray, rng: np.random.Generator) -> float:
    """IDEA-105's rule: larger p of the two legs of 'mean in down months <= 0', months of 52/12 weeks."""
    edge = np.round(np.arange(0, len(h), YEAR / 12)).astype(int)
    edge = edge[edge < len(h)]
    hm, mm = np.add.reduceat(h, edge), np.add.reduceat(m, edge)
    ps = []
    for k in (0, 12):
        bad = (mm[k:] < 0).astype(float)
        s = boot_sums(np.stack([hm[k:] * bad, bad]), 6, rng)
        ps.append(float((s[0] / np.maximum(s[1], 1) <= 1e-15).mean()))
    return max(ps)


def paths(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Max drawdown (positive), return a year and Calmar of each row, by simple sums."""
    c = np.cumsum(x, axis=1)
    peak = np.maximum(np.maximum.accumulate(c, axis=1), 0)
    dd = np.maximum((peak - c).max(axis=1), 1e-9)
    ret = x.mean(axis=1) * YEAR
    return dd, ret, ret / dd


def against_less_stock(x: dict, book: np.ndarray, vol: float, idx: np.ndarray) -> tuple[bool, float, float]:  # fmt: skip
    """(better on the window, share of bootstrapped paths better on both, drawdown change)."""
    h, m, s = x["h"], x["m"], x["stocks"]
    w = SLOT * vol / VOL
    mc = m - m.mean()
    trim = w * (h @ mc) / (s @ mc)  # same beta to the 60/40 as w h
    a, b = book + w * h, book + trim * s
    da, ra, ca = paths(np.vstack([a, a[idx]]))
    db, _, cb = paths(np.vstack([b, b[idx]]))
    better = (da < db - 1e-9) & (ca > cb + 1e-9) & (ra > 0)
    return bool(better[0]), float(better[1:].mean()), float(da[0] / db[0] - 1)


def cell(job: dict) -> dict:
    rng = np.random.default_rng([SEED, job["set"], job["id"]])
    n = WEEKS[job["years"]]
    k = int(np.ceil(n / BLOCK))
    rows = []
    for _ in range(SIMS):
        x = history(job["kind"], job["effect"], n, rng)
        full = regressions(x["h"], x["m"], rng)
        late = regressions(x["h"][YEAR:], x["m"][YEAR:], rng)
        idx = (rng.integers(0, n, (PATHS, k))[:, :, None] + np.arange(BLOCK)) % n
        idx = idx.reshape(PATHS, -1)[:, :n]
        base = against_less_stock(x, x["book"], VOL_B, idx)
        mix = against_less_stock(x, x["m"], VOL, idx)
        rows.append(
            [
                max(full["down"], late["down"]),
                max(full["slope"], late["slope"]),
                full["convex"],
                full["cost"],
                full["cost_wide"],
                *base,
                *mix,
                today(x["h"], x["m"], rng),
            ]
        )
    return {**job, "rows": np.array(rows, float)}


COLS = ("down", "slope", "convex", "cost", "cost_wide", "base_pt", "base_q", "base_dd", "mix_pt", "mix_q", "mix_dd", "today")  # fmt: skip


def level_at(cells: list[dict], col: str) -> float:
    """Largest p-value cut-off at which zero effect passes at most NULL_MAX at every length."""
    cuts = []
    for c in cells:
        p = np.sort(c["rows"][:, COLS.index(col)])
        cuts.append(p[int(NULL_MAX * len(p))] - 1e-9)
    return float(min(cuts))


def verdict(r: np.ndarray, lv: dict, q: float, **alt) -> np.ndarray:
    c = {k: r[:, i] for i, k in enumerate(COLS)}
    shape = alt.get("shape", "down")
    book = alt.get("book", "base")
    ok = c[shape] <= lv[shape]
    ok &= c[alt.get("cap", "cost")] <= alt.get("cost_level", COST_LEVEL)
    if alt.get("steps") == 2:
        return ok
    ok &= c[f"{book}_pt"] > 0
    if alt.get("convex"):
        return ok & (c["convex"] <= 0.05)
    return ok & (c[f"{book}_q"] >= q)


def pick_q(cells: list[dict], lv: dict, **alt) -> tuple[float, bool]:
    for q in Q_GRID:
        if max(verdict(c["rows"], lv, q, **alt).mean() for c in cells) <= FAKE_MAX:
            return q, True
    return Q_GRID[-1], False


ALTS = {
    "rule": {},
    "plain slope in step 1": {"shape": "slope"},
    "cap 5%": {"cap": "cost_wide"},
    "cost level 5%": {"cost_level": 0.05},
    "cost level 20%": {"cost_level": 0.20},
    "60/40 as the book": {"book": "mix"},
    "convexity instead of Q": {"convex": True},
    "convexity instead of Q, cap 5%": {"convex": True, "cap": "cost_wide"},
    "steps 1 and 2 only": {"steps": 2},
}


def main() -> None:
    jobs = []
    for y in WEEKS:
        for s in (0, 1):  # 0 chooses the level and Q, 1 is reported
            for k in ("zero", *FAKES):
                jobs.append({"set": s, "kind": k, "effect": 1.0, "years": y})
        for k in IDEAS:
            for w in (1.0, 0.5):
                jobs.append({"set": 1, "kind": k, "effect": w, "years": y})
        for k in CONTROLS:
            jobs.append({"set": 1, "kind": k, "effect": 1.0, "years": y})
    for i, j in enumerate(jobs):
        j["id"] = i
    order = sorted(jobs, key=lambda j: -j["years"])
    with ProcessPoolExecutor(6) as ex:
        cells = list(ex.map(cell, order))
    cal = [c for c in cells if c["set"] == 0]
    rep = [c for c in cells if c["set"] == 1]
    zeros = [c for c in cal if c["kind"] == "zero"]
    fakes = [c for c in cal if c["kind"] in FAKES]
    lv = {k: level_at(zeros, k) for k in ("down", "slope")}

    chosen, tables = {}, {}
    for name, alt in ALTS.items():
        q, met = pick_q(fakes, lv, **alt)
        uses_q = not (alt.get("convex") or alt.get("steps"))
        chosen[name] = {"q": q if uses_q else None, "all_fakes_under_5pct": met}
        tables[name] = {
            f"{c['kind']} x{c['effect']:g} {c['years']}y": round(
                float(verdict(c["rows"], lv, q, **alt).mean()), 4
            )  # fmt: skip
            for c in rep
        }
    q = chosen["rule"]["q"]
    steps = {}
    for c in rep:
        r = {k: c["rows"][:, i] for i, k in enumerate(COLS)}
        steps[f"{c['kind']} x{c['effect']:g} {c['years']}y"] = {
            "shape": float((r["down"] <= lv["down"]).mean()),
            "cost": float((r["cost"] <= COST_LEVEL).mean()),
            "book_point": float((r["base_pt"] > 0).mean()),
            "book_with_q": float(((r["base_pt"] > 0) & (r["base_q"] >= q)).mean()),
            "convexity": float((r["convex"] <= 0.05).mean()),
            "today": float((r["today"] <= TODAY_LEVEL).mean()),
            "median_drawdown_change_base": float(np.median(r["base_dd"])),
            "median_drawdown_change_6040": float(np.median(r["mix_dd"])),
        }
    src = sources()
    z = norm.ppf(1 - COST_LEVEL)
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "sims": SIMS,
        "levels": lv,
        "chosen": chosen,
        "pass_rates": tables,
        "step_by_step": steps,
        "saved_inputs": {
            k: [{a: b for a, b in p.items() if a not in ("m", "e")} for p in ps]
            for k, ps in src["ideas"].items()
        },
        "book_beta": src["book"]["beta"],
        "book_residual_vol": float(src["book"]["res"].std() * np.sqrt(YEAR)),
        "cost_test_closed_form": {
            f"cap {c:.0%}": {
                "power_at_zero_cost": {y: float(norm.cdf(c * np.sqrt(y) / VOL - z)) for y in WEEKS},  # fmt: skip
                "years_for_80pct": float(((z + norm.ppf(0.8)) * VOL / c) ** 2),
                "years_for_50pct": float((z * VOL / c) ** 2),
            }
            for c in (0.02, 0.05, 0.10)
        },
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("levels", "chosen")}, indent=1))


if __name__ == "__main__":
    main()
