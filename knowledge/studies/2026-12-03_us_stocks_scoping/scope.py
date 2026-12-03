# 2026-12-03: created by researcher us-stocks-scoping, plan G44 (RF-TEAM scoping, DX56 re-task). Follows scoping_plan.md.
"""G44: breadth, power, orders and costs of price-only lenses on SYNTHETIC US stock worlds.

No stock data is read. Every parameter comes from params.json, which names its source.

    python knowledge/studies/2026-12-03_us_stocks_scoping/scope.py styles          # style-risk vol per lens
    python knowledge/studies/2026-12-03_us_stocks_scoping/scope.py power --workers 8
    python knowledge/studies/2026-12-03_us_stocks_scoping/scope.py books --workers 8
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DATA = HERE / "data"
sys.path.insert(0, str(HERE.parent / "2026-12-03_power_scout"))
from scout import alpha_t, nw_t, wilson  # noqa: E402  (the G42 harness)

from alpha_research.backtests.costs.ibkr import COST_MODELS, IBKRFixedCost  # noqa: E402

P = json.loads((HERE / "params.json").read_text())
H = 21
WARM = 252
BLOCKS = 264  # 22 years of monthly blocks
# months of test history; 32 = a 2018-05 start less the 12-month score warm-up, 44 = without it
WINDOWS = {"32m": 32, "44m": 44, "120m": 120, "168m": 168, "264m": 264}
BOOKS = (20, 30, 50)
N_NULL, N_GAIN, N_POWER = 200, 40, 200
NAV = 100_000.0
LENSES = tuple(P["lenses"])
RAW_ONLY = ("indmom",)  # a score shared by every member of an industry


def uniform_gap(q: float) -> float:
    """Mean rank-z of the top q share minus the bottom q share (rank z is uniform)."""
    return 2 * np.sqrt(3) * (1 - q)


def normal_gap(q: float) -> float:
    return 2 * norm.pdf(norm.ppf(1 - q)) / q


def xs_sd_month() -> float:
    """Cross-sectional sd of one-month stock returns implied by the variance parameters."""
    w = P["world"]
    v = (
        w["vol_industry_ann"] ** 2
        + w["vol_firm_ann"] ** 2
        + (w["beta_sd"] * w["vol_market_ann"]) ** 2
    )
    return float(np.sqrt(v / 12))


def plausible_ic(lens: str) -> float:
    """Published long-short mean -> rank IC (linear in normal score), then halved (as G42)."""
    L = P["lenses"][lens]
    full = L["pub_mean_month"] / (normal_gap(L["tail"]) * xs_sd_month())
    return float(full / 2)


# ---------------------------------------------------------------- ranking
def rank_z(s: np.ndarray, groups: np.ndarray | None = None) -> np.ndarray:
    """Rank z (mean 0, sd 1), across all names or within each group; ties share the mean rank."""
    n = len(s)
    g = np.zeros(n, int) if groups is None else groups
    order = np.lexsort((s, g))
    gs, ss = g[order], s[order]
    pos = np.arange(n, dtype=float)
    new = np.r_[True, (gs[1:] != gs[:-1]) | (ss[1:] != ss[:-1])]
    tie = np.cumsum(new) - 1
    pos = (np.bincount(tie, pos) / np.bincount(tie))[tie]
    size = np.bincount(gs, minlength=g.max() + 1).astype(float)
    start = np.r_[0.0, np.cumsum(size)[:-1]]
    k = size[gs]
    z = (pos - start[gs] - (k - 1) / 2) / np.sqrt(np.maximum(k * k - 1, 1) / 12)
    out = np.empty(n)
    out[order] = np.where(k >= 3, z, 0.0)
    return out


# ---------------------------------------------------------------- one world
class World:
    """Daily returns of N large-cap names: market (beta), industry, firm; optional lens style risk."""

    def __init__(self, n: int, seed: int):
        w = P["world"]
        self.rng = rng = np.random.default_rng(seed)
        self.n = n
        T = WARM + BLOCKS * H
        self.T = T
        k = w["n_industries"]
        self.ind = rng.permutation(np.arange(n) % k)
        zb = rng.standard_normal(n)
        c = w["beta_firmvol_corr"]
        zv = c * zb + np.sqrt(1 - c * c) * rng.standard_normal(n)
        self.beta = 1 + w["beta_sd"] * zb
        lv = np.exp(w["firmvol_logsd"] * zv)
        firm = w["vol_firm_ann"] * lv / np.sqrt(np.mean(lv**2)) / np.sqrt(252)
        df, a, b = w["t_df"], w["garch_alpha"], w["garch_beta"]
        scale = np.sqrt((df - 2) / df)
        fm = rng.standard_t(df, T) * scale
        hvar = np.empty(T)
        hv = 1.0
        for t in range(T):
            hvar[t] = hv
            hv = (1 - a - b) + a * hv * fm[t] ** 2 + b * hv
        self.sq = np.sqrt(hvar)
        mkt = w["vol_market_ann"] / np.sqrt(252) * fm * self.sq
        fi = rng.standard_t(df, (T, k)) * scale
        ind = w["vol_industry_ann"] / np.sqrt(252) * fi * self.sq[:, None]
        e = rng.standard_t(df, (T, n)) * scale
        e *= firm[None, :] * self.sq[:, None]
        mu = (w["rf_ann"] + self.beta * w["premium_ann"]) / 252
        r = mu[None, :] + mkt[:, None] * self.beta[None, :] + ind[:, self.ind] + e
        self.r = np.maximum(r, -0.9)
        self.style = rng.standard_t(df, T) * scale * self.sq
        self.price = np.exp(
            np.log(w["price_median"]) + w["price_logsd"] * rng.standard_normal(n)
        )

    def run(self, lens: str, within: bool, k_ic: float, style_vol_month: float):
        """Walk the monthly blocks: score from the world's own prices, add style risk and the
        planted drift to the next block, return per-block scores and returns."""
        r = self.r.copy()
        lr = np.log1p(r)
        logp = np.zeros_like(lr)
        logp[:WARM] = np.cumsum(lr[:WARM], axis=0)
        k = self.ind.max() + 1
        count = np.bincount(self.ind, minlength=k).astype(float)
        res = None
        if lens == "resmom":
            res = np.zeros_like(lr)
        done = 0
        s_xs = xs_sd_month()
        sg = style_vol_month / np.sqrt(H)
        Z, ZR, F, D = [], [], [], []
        for b in range(BLOCKS):
            i = WARM - 1 + b * H
            if lens == "mom":
                s = logp[i - 21] - logp[i - 251]
            elif lens == "high52":
                s = logp[i] - logp[i - 251 : i + 1].max(axis=0)
            elif lens == "lowvol":
                s = -lr[i - 251 : i + 1].std(axis=0)
            elif lens == "indmom":
                past = logp[i] - logp[i - 126]
                s = (np.bincount(self.ind, past, k) / count)[self.ind]
            elif lens == "resmom":
                for t in range(done, i + 1):
                    res[t] = lr[t] - (np.bincount(self.ind, lr[t], k) / count)[self.ind]
                done = i + 1
                w = res[i - 251 : i - 20]
                s = w.sum(axis=0) / w.std(axis=0)
            else:
                raise ValueError(lens)
            zraw = rank_z(s)
            z = rank_z(s, self.ind) if within else zraw
            j = slice(i + 1, i + 1 + H)
            add = np.zeros((H, self.n))
            if sg:
                add += sg * self.style[j][:, None] * zraw[None, :]
            if k_ic:
                add += k_ic * z[None, :] * s_xs / H
            r[j] = np.maximum(r[j] + add, -0.9)
            lr[j] = np.log1p(r[j])
            logp[j] = logp[i] + np.cumsum(lr[j], axis=0)
            Z.append(z)
            ZR.append(zraw)
            F.append(logp[i + H] - logp[i])
            D.append(r[j])
        return np.array(Z), np.array(ZR), np.array(F), np.array(D)


def block_ic(Z: np.ndarray, F: np.ndarray, groups=None) -> np.ndarray:
    out = np.empty(len(Z))
    for b in range(len(Z)):
        y = F[b]
        if groups is not None:
            cnt = np.bincount(groups)
            y = y - (np.bincount(groups, y) / cnt)[groups]
        ry = rank_z(y)
        out[b] = float(np.mean(Z[b] * ry) / max(np.std(Z[b]), 1e-12))
    return out


def top_names(z: np.ndarray, m: int) -> np.ndarray:
    return np.argpartition(-z, m)[:m]


def evaluate(world: World, lens, within, k_ic, sv) -> dict:
    Z, ZR, F, D = world.run(lens, within, k_ic, sv)
    ic = block_ic(Z, F, world.ind if within else None)
    base = D.mean(axis=2)  # block x day
    books = {
        m: np.array([D[b][:, top_names(Z[b], m)].mean(axis=1) for b in range(BLOCKS)])
        for m in BOOKS
    }
    q = P["lenses"][lens]["tail"]
    cut = int(round(q * world.n))
    spread = np.array(
        [
            np.prod(1 + D[b][:, top_names(ZR[b], cut)].mean(axis=1))
            - np.prod(1 + D[b][:, top_names(-ZR[b], cut)].mean(axis=1))
            for b in range(BLOCKS)
        ]
    )
    out = {"spread_mean": float(spread.mean()), "spread_sd": float(spread.std())}
    for lab, nb in WINDOWS.items():
        x = ic[-nb:]
        out[f"ic_mean_{lab}"] = float(x.mean())
        out[f"ic_t_{lab}"] = nw_t(x, 2)
        out[f"ic_var_{lab}"] = float(x.var(ddof=1))
        bs = base[-nb:].ravel()
        for m in BOOKS:
            y = books[m][-nb:].ravel()
            out[f"book{m}_t_{lab}"] = alpha_t(y, bs, H)
    return out


def job(args) -> dict:
    kind, lens, within, n, k_ic, sv, seed = args
    row = dict(kind=kind, lens=lens, within=within, n=n, k_ic=k_ic, style=sv, seed=seed)
    row.update(evaluate(World(n, seed), lens, within, k_ic, sv))
    return row


# ---------------------------------------------------------------- style risk
def styles(workers: int):
    """Style-risk monthly vol per lens: the part of the published spread sd that market,
    industry and firm risk do not produce (clean strength-0 worlds, 1,000 names)."""
    jobs = [
        ("clean", L, False, 1000, 0.0, 0.0, 100 + s) for L in LENSES for s in range(40)
    ]
    with ProcessPoolExecutor(workers) as ex:
        tab = pd.DataFrame(list(ex.map(job, jobs)))
    DATA.mkdir(exist_ok=True)
    out = {}
    for lens in LENSES:
        L = P["lenses"][lens]
        clean = float(np.sqrt((tab[tab.lens == lens].spread_sd ** 2).mean()))
        extra = np.sqrt(max(L["pub_sd_month"] ** 2 - clean**2, 0.0))
        out[lens] = {
            "published_spread_sd": L["pub_sd_month"],
            "clean_world_spread_sd": round(clean, 5),
            "style_vol_month": round(float(extra / uniform_gap(L["tail"])), 5),
            "plausible_ic": round(plausible_ic(lens), 5),
            "xs_sd_month": round(xs_sd_month(), 5),
        }
    (DATA / "styles.json").write_text(json.dumps(out, indent=2) + "\n")
    print(pd.DataFrame(out).T.to_string())


# ---------------------------------------------------------------- breadth and power
def combos():
    for lens in LENSES:
        for within in (False, True):
            if within and lens in RAW_ONLY:
                continue
            for n in (500, 1000):
                yield lens, within, n


def power(workers: int):
    st = json.loads((DATA / "styles.json").read_text())
    jobs = []
    for lens, within, n in combos():
        sv, ic = st[lens]["style_vol_month"], plausible_ic(lens)
        jobs += [("null", lens, within, n, 0.0, sv, 1000 + s) for s in range(N_NULL)]
        jobs += [("gain", lens, within, n, ic, sv, 1000 + s) for s in range(N_GAIN)]
        jobs += [("clean", lens, within, n, 0.0, 0.0, 1000 + s) for s in range(N_GAIN)]
        jobs += [
            ("half", lens, within, n, 0.0, sv / 2, 1000 + s) for s in range(N_NULL)
        ]
    t0 = time.time()
    with ProcessPoolExecutor(workers) as ex:
        runs = pd.DataFrame(list(ex.map(job, jobs, chunksize=2)))
        print(f"first pass {len(jobs)} worlds {time.time() - t0:.0f}s", flush=True)
        jobs2 = []
        kcal = {}
        for lens, within, n in combos():
            g = runs[(runs.lens == lens) & (runs.within == within) & (runs.n == n)]
            null = g[(g.kind == "null") & (g.seed < 1000 + N_GAIN)]
            gain = g[g.kind == "gain"].ic_mean_264m.mean() - null.ic_mean_264m.mean()
            ic = plausible_ic(lens)
            kc = float(ic * ic / gain)
            kcal[(lens, within, n)] = kc
            for kind, mult, sv in (
                ("cal", 1.0, 1.0),
                ("cal2", 2.0, 1.0),
                ("calhalf", 1.0, 0.5),
            ):
                jobs2 += [
                    (
                        kind,
                        lens,
                        within,
                        n,
                        kc * mult,
                        st[lens]["style_vol_month"] * sv,
                        9000 + s,
                    )
                    for s in range(N_POWER)
                ]
        runs2 = pd.DataFrame(list(ex.map(job, jobs2, chunksize=2)))
    runs = pd.concat([runs, runs2], ignore_index=True)
    runs.to_csv(DATA / "runs.csv.gz", index=False, float_format="%.5g")
    out = []
    for lens, within, n in combos():
        g = runs[(runs.lens == lens) & (runs.within == within) & (runs.n == n)]
        for read, kind, nullkind in (
            ("plausible", "cal", "null"),
            ("twice", "cal2", "null"),
            ("half_style", "calhalf", "half"),
        ):
            null, alt = g[g.kind == nullkind], g[g.kind == kind]
            for lab, nb in WINDOWS.items():
                icbar = null[f"ic_t_{lab}"].quantile(0.95)
                row = dict(
                    lens=lens,
                    ranking="within_industry" if within else "raw",
                    names=n,
                    read=read,
                    window=lab,
                    plausible_ic=plausible_ic(lens),
                    realised_gain=alt[f"ic_mean_{lab}"].mean()
                    - null[f"ic_mean_{lab}"].mean(),
                    breadth_B=1 / null[f"ic_var_{lab}"].mean(),
                    breadth_B_clean=1 / g[g.kind == "clean"][f"ic_var_{lab}"].mean(),
                    null_ic_t_mean=null[f"ic_t_{lab}"].mean(),
                    ic_bar=icbar,
                    ic_power=(alt[f"ic_t_{lab}"] > icbar).mean(),
                )
                for m in BOOKS:
                    bbar = null[f"book{m}_t_{lab}"].quantile(0.95)
                    both = (
                        (alt[f"ic_t_{lab}"] > icbar) & (alt[f"book{m}_t_{lab}"] > bbar)
                    ).mean()
                    lo, hi = wilson(both, len(alt))
                    row[f"book{m}_power"] = (alt[f"book{m}_t_{lab}"] > bbar).mean()
                    row[f"power{m}"] = both
                    row[f"power{m}_lo"], row[f"power{m}_hi"] = lo, hi
                out.append(row)
    tab = pd.DataFrame(out)
    tab.to_csv(HERE / "power_table.csv", index=False, float_format="%.4g")
    (DATA / "k_calibrated.json").write_text(
        json.dumps({f"{a}|{b}|{c}": v for (a, b, c), v in kcal.items()}, indent=1)
        + "\n"
    )
    print(f"done {time.time() - t0:.0f}s")
    s = tab[(tab.window == "264m") & (tab["read"] == "plausible")]
    print(
        s[
            [
                "lens",
                "ranking",
                "names",
                "plausible_ic",
                "realised_gain",
                "breadth_B",
                "breadth_B_clean",
                "ic_power",
                "power20",
                "power30",
                "power50",
            ]
        ]
        .round(3)
        .to_string()
    )


# ---------------------------------------------------------------- books: orders, costs, transfer
RULES = {
    # exit: leave the book when the name ranks below this top share (None = below top m)
    # band: rebalance a kept name only when its weight is off target by more than band x target
    "rebalance_all": dict(exit=None, band=0.0),
    "swap_only": dict(exit=None, band=None),
    "buffer": dict(exit=0.20, band=None),
    "buffer_band": dict(exit=0.20, band=0.5),
}


def trade_book(Z, D, price, m: int, rule: dict, fee_model: dict):
    n = Z.shape[1]
    w = np.zeros(n)
    px = price.copy()
    models = {k: IBKRFixedCost(nav=NAV, **COST_MODELS[k]) for k in fee_model}
    orders, traded, fees = [], [], {k: [] for k in fee_model}
    gross, base, tc = [], [], []
    for b in range(len(Z)):
        z = Z[b]
        rank = np.empty(n, int)
        rank[np.argsort(-z, kind="stable")] = np.arange(n)
        held = np.flatnonzero(w > 0)
        limit = m if rule["exit"] is None else max(m, int(round(rule["exit"] * n)))
        keep = held[rank[held] < limit]
        if len(keep) > m:
            keep = keep[np.argsort(rank[keep])][:m]
        cand = np.argsort(rank)
        new = cand[~np.isin(cand, keep)][: m - len(keep)]
        target = np.zeros(n)
        if (
            rule["band"] is None
        ):  # entries share the cash freed by exits; kept names drift
            target[keep] = w[keep]
            if len(new):
                target[new] = max(1 - w[keep].sum(), 0.0) / len(new)
        else:
            members = np.r_[keep, new].astype(int)
            target[members] = 1 / m
            ok = keep[np.abs(w[keep] - 1 / m) <= rule["band"] / m]
            if len(ok):
                target[ok] = w[ok]
                rest = np.setdiff1d(members, ok)
                if len(rest):
                    target[rest] = max(1 - w[ok].sum(), 0.0) / len(rest)
        dw = target - w
        live = np.abs(dw) * NAV > 1.0
        orders.append(int(live.sum()))
        traded.append(float(np.abs(dw[live]).sum()))
        for k, mod in models.items():
            shares = np.where(live, dw * NAV / px, 0.0)
            fees[k].append(float(mod.order_fees(shares, px)[0].sum()) / NAV)
        zc = z - z.mean()
        act = target - 1 / n
        tc.append(
            float(act @ zc / (np.linalg.norm(act - act.mean()) * np.linalg.norm(zc)))
        )
        growth = np.cumprod(1 + D[b], axis=0)
        value = growth @ target + (1 - target.sum())
        gross.append(value[-1] - 1)
        base.append(growth[-1].mean() - 1)
        w = target * growth[-1] / value[-1]
        px = price.copy()  # price level held at the draw: only the share count matters
    skip = 1  # the initial build is not a monthly order flow
    gross, base = np.array(gross[skip:]), np.array(base[skip:])
    X = np.column_stack([np.ones_like(base), base])
    coef = np.linalg.lstsq(X, gross, rcond=None)[0]
    out = {
        "orders_month": float(np.mean(orders[skip:])),
        "turnover_year": float(np.mean(traded[skip:]) * 12 / 2),
        "alpha_year": float(coef[0] * 12),
        "beta": float(coef[1]),
        "active_sd_year": float(np.std(gross - base) * np.sqrt(12)),
        "transfer_coef": float(np.mean(tc)),
    }
    for k in fee_model:
        out[f"fee_{k}_year"] = float(np.mean(fees[k][skip:]) * 12)
    return out


def book_job(args) -> list:
    lens, within, n, k_ic, sv, seed = args
    world = World(n, seed)
    Z, _, _, D = world.run(lens, within, k_ic, sv)
    ic = block_ic(
        Z, np.array([np.log1p(d).sum(axis=0) for d in D]), world.ind if within else None
    )
    # the "all names" reference: a unit-gross rank-weighted long-short on every name
    ls = np.array(
        [
            np.prod(1 + D[b] @ (Z[b] / np.abs(Z[b]).sum() * 2)[:, None], axis=0)[0] - 1
            for b in range(len(Z))
        ]
    )
    rows = []
    for m in BOOKS:
        for name, rule in RULES.items():
            row = dict(
                lens=lens,
                within=within,
                n=n,
                planted=k_ic > 0,
                seed=seed,
                m=m,
                rule=name,
            )
            row.update(
                trade_book(Z, D, world.price, m, rule, ("ibkr_fixed", "ibkr_tiered"))
            )
            row["ic_mean"] = float(ic.mean())
            row["ls_all_ir"] = float(ls.mean() / ls.std() * np.sqrt(12))
            rows.append(row)
    return rows


def books(workers: int, worlds: int = 40):
    st = json.loads((DATA / "styles.json").read_text())
    kcal = json.loads((DATA / "k_calibrated.json").read_text())
    jobs = []
    for lens, within, n in combos():
        for k in (0.0, kcal[f"{lens}|{within}|{n}"]):
            jobs += [
                (lens, within, n, k, st[lens]["style_vol_month"], 20000 + s)
                for s in range(worlds)
            ]
    t0 = time.time()
    with ProcessPoolExecutor(workers) as ex:
        rows = [r for chunk in ex.map(book_job, jobs, chunksize=2) for r in chunk]
    tab = pd.DataFrame(rows)
    agg = tab.groupby(["lens", "within", "n", "m", "rule", "planted"]).mean(
        numeric_only=True
    )
    agg.drop(columns="seed").reset_index().to_csv(
        HERE / "books_table.csv", index=False, float_format="%.4g"
    )
    print(f"{len(jobs)} book worlds {time.time() - t0:.0f}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["styles", "power", "books", "pilot"])
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if a.cmd == "pilot":
        for lens in LENSES:
            t0 = time.time()
            r = evaluate(World(500, 1), lens, False, 0.0, 0.0)
            print(
                lens,
                {
                    k: round(v, 4)
                    for k, v in r.items()
                    if k.endswith("264m") or k.startswith("spread")
                },
                f"{time.time() - t0:.1f}s",
            )
    else:
        {"styles": styles, "power": power, "books": books}[a.cmd](a.workers)


if __name__ == "__main__":
    main()
