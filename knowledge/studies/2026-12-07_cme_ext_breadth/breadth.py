"""G56 breadth EDA: reads R1-R4 of plan.md (written and pushed before the data).

Descriptive only: no signal is set against later returns (0 predictive looks). Effective
bets and the power read use sessions to 2021-12-31 (DX52); coverage uses data to
2025-09-30 (DX42). Every number from the 29 extension roots is from chains that are
**not signed off** yet (``databento/futures_chain/cme_ext/1d``; six currencies from the deeper
``databento/futures_chain/cme_fx/1d``, chosen after the first data check and before any R2-R4
number was computed: FUT-KI-7). Each root is read from the chain its spec names.

    PYTHONPATH=. python knowledge/studies/2026-12-07_cme_ext_breadth/breadth.py

Writes ``results.json`` and ``report_assets/*.json`` (figure data) beside this file.
"""

from __future__ import annotations

import json
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import (
    build_continuous,
    label_contracts,
    load_chain,
)
from alpha_research.quant_data.futures.curve_features import curve_features
from alpha_research.quant_data.futures.returns import continuous_returns
from alpha_research.quant_data.futures.spec import get_spec, lake_roots

warnings.filterwarnings("ignore")

HERE = Path(__file__).parent
START = "2010-06-01"
TRAIN_END = pd.Timestamp("2021-12-31")
CUTOFF = pd.Timestamp("2025-09-30")
LATE = pd.Timestamp("2011-01-31")  # a root first returning after this is a late starter
SHUFFLES = 200
SEED = 20261207
IC, N_TRIALS = 0.020, 9  # the IDEA-067 prior
#: the studied universes' cross-sectional bets (harness correlation model; plan.md R4)
STUDIED_XS_BETS = {"track_a": 4.96, "equity12": 5.14, "theme104": 10.49}
STUDIED_NAMES = {"equity12": 12, "track_a": 18, "theme104": 104}
SET_A = ["CL", "NG", "GC", "SI", "HG", "ZC", "ZS", "ZW"]  # IDEA-065's 8 roots
COMMODITY = ("energy", "metals", "agriculture", "livestock")


def _r(x, n=3):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


# --------------------------------------------------------------------------- data
def load_root(root: str) -> dict:
    """Held-contract daily returns, the continuous series, curve features, OI."""
    prices, liquidity = load_chain(root, START, CUTOFF)
    spec = get_spec(root)
    cs = build_continuous(prices, liquidity, spec)
    # dated="available": the index this study was recorded on (G111)
    ret = continuous_returns(cs, dated="available").dropna()
    curve = curve_features(prices, liquidity, spec)
    liq = label_contracts(liquidity.dropna(subset=["open_interest"]))
    oi = liq.set_index(["reference_date", "contract"])["open_interest"]
    held = cs.series.reset_index()[["reference_date", "contract"]]
    held_oi = oi.reindex(pd.MultiIndex.from_frame(held)).to_numpy(dtype=float)
    return {"ret": ret, "cs": cs, "curve": curve, "held_oi": held_oi}


# --------------------------------------------------------------------------- R1
def coverage(root: str, d: dict) -> dict:
    ret = d["ret"]
    curve = d["curve"]
    rolls = d["cs"].rolls
    rolls = rolls[rolls["reason"] != "start"]
    years = max((ret.index.max() - ret.index.min()).days / 365.25, 1e-9)
    return {
        "root": root,
        "asset_class": get_spec(root).asset_class,
        "chain": get_spec(root).lake_universe,
        "first_return": str(ret.index.min().date()),
        "sessions_to_cutoff": int(len(ret)),
        "carry_share": _r(curve["carry"].notna().mean()),
        "median_held_oi": _r(np.nanmedian(d["held_oi"]), 0),
        "rolls_per_year": _r(len(rolls) / years, 2),
        "late_starter": bool(ret.index.min() > LATE),
    }


# --------------------------------------------------------------------------- R2
def _pr(lam: np.ndarray) -> float:
    lam = np.clip(lam, 0.0, None)
    return float(lam.sum() ** 2 / (lam**2).sum())


def _bets(z: np.ndarray) -> tuple[float, float]:
    """Raw and cross-sectional participation ratio of a standardised T x n panel."""
    raw = _pr(np.linalg.eigvalsh(np.corrcoef(z, rowvar=False)))
    xs = z - z.mean(axis=1, keepdims=True)
    return raw, _pr(np.linalg.eigvalsh(np.cov(xs, rowvar=False)))


def period_returns(daily: pd.DataFrame, freq: str) -> pd.DataFrame:
    """Compounded returns per period; NaN when a root had no session in it."""
    grp = (1.0 + daily).resample(freq)
    out = grp.prod(min_count=1) - 1.0
    return out.where(grp.count() > 0)


def bets(panel: pd.DataFrame, roots: list[str], rng: np.random.Generator) -> dict:
    m = panel[roots].dropna()
    z = ((m - m.mean()) / m.std()).to_numpy()
    raw, xs = _bets(z)
    null = np.array(
        [
            _bets(
                np.column_stack([rng.permutation(z[:, j]) for j in range(z.shape[1])])
            )
            for _ in range(SHUFFLES)
        ]
    )
    off = np.corrcoef(z, rowvar=False)[np.triu_indices(len(roots), 1)]
    return {
        "roots": len(roots),
        "periods": int(len(m)),
        "first": str(m.index.min().date()),
        "last": str(m.index.max().date()),
        "bets_raw": _r(raw, 2),
        "bets_xs": _r(xs, 2),
        "yardstick_raw": _r(null[:, 0].mean(), 2),
        "yardstick_xs": _r(null[:, 1].mean(), 2),
        "mean_pair_corr": _r(off.mean()),
    }


# --------------------------------------------------------------------------- R3
def carry_dispersion(carry: pd.DataFrame, roots: list[str], classes: dict) -> dict:
    c = carry[[r for r in roots if r in carry]].loc[:TRAIN_END]
    sd = c.std(axis=1, ddof=1)
    shares = []
    for _, row in c.iterrows():
        row = row.dropna()
        if len(row) < 3:
            continue
        total = ((row - row.mean()) ** 2).sum()
        if total <= 0:
            continue
        g = row.groupby(row.index.map(classes))
        within = sum(((x - x.mean()) ** 2).sum() for _, x in g)
        shares.append(1.0 - within / total)
    return {
        "months": int(sd.notna().sum()),
        "median_roots_with_carry": _r(c.notna().sum(axis=1).median(), 1),
        "median_xs_sd": _r(sd.median(), 4),
        "between_class_share": _r(np.mean(shares)) if shares else None,
    }


# --------------------------------------------------------------------------- R4
def lead_power(universe: str) -> str:
    out = subprocess.run(
        [
            sys.executable, "-m", "alpha_research.lead", "power", "--test", "screen",
            "--universe", universe, "--scope", "cross_sectional", "--ic", str(IC),
            "--n-trials", str(N_TRIALS),
        ],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    return out.stdout.strip()


def nearest_names(n: int) -> str:
    return min(STUDIED_NAMES, key=lambda u: abs(np.log(n / STUDIED_NAMES[u])))


def by_bets(xs_bets: float, power: dict) -> dict:
    """plan.md R4.2: nearest studied universe in cross-sectional bets; the smaller
    probability when the set sits between two studied universes."""
    lo = min(STUDIED_XS_BETS.values())
    hi = max(STUDIED_XS_BETS.values())
    if xs_bets >= hi:
        u = max(STUDIED_XS_BETS, key=STUDIED_XS_BETS.get)
        how = "at or above the largest studied bets"
    elif xs_bets <= lo:
        u = min(STUDIED_XS_BETS, key=STUDIED_XS_BETS.get)
        how = "at or below the smallest studied bets"
    else:
        below = [u for u, b in STUDIED_XS_BETS.items() if b <= xs_bets]
        above = [u for u, b in STUDIED_XS_BETS.items() if b > xs_bets]
        pair = [
            max(below, key=STUDIED_XS_BETS.get),
            min(above, key=STUDIED_XS_BETS.get),
        ]
        u = min(pair, key=lambda x: power[x])
        how = f"between {pair[0]} and {pair[1]}: the smaller probability"
    return {"universe": u, "power": power[u], "how": how}


# --------------------------------------------------------------------------- main
def main() -> None:
    roots = lake_roots()
    classes = {r: get_spec(r).asset_class for r in roots}
    data = {r: load_root(r) for r in roots}

    r1 = [coverage(r, data[r]) for r in roots]
    late = sorted(x["root"] for x in r1 if x["late_starter"])

    daily = pd.DataFrame({r: data[r]["ret"] for r in roots}).sort_index()
    daily = daily.loc[pd.Timestamp("2010-07-01") : TRAIN_END]
    weekly = period_returns(daily, "W-WED")
    monthly = period_returns(daily, "ME")

    cme = lake_roots("cme")
    keep = [r for r in roots if r not in late]
    sets = {
        "a_idea065_8": SET_A,
        "b_cme15": [r for r in cme if r not in late],
        "c_commodities": [r for r in keep if classes[r] in COMMODITY],
        "d_all": keep,
    }
    for cls in sorted(set(classes.values())):
        members = [r for r in keep if classes[r] == cls]
        if len(members) >= 2:
            sets[f"e_{cls}"] = members

    rng = np.random.default_rng(SEED)
    r2 = {
        name: {
            "weekly": bets(weekly, members, rng),
            "monthly": bets(monthly, members, rng),
        }
        for name, members in sets.items()
    }

    carry = {}
    for r in roots:
        c = data[r]["curve"]["carry"].dropna()
        carry[r] = c.groupby(c.index.to_period("M")).last()
    carry = pd.DataFrame(carry)
    carry.index = carry.index.to_timestamp("M")
    r3 = {
        name: carry_dispersion(carry, sets[name], classes)
        for name in ("b_cme15", "d_all")
    }

    power = {u: float(lead_power(u).split()[0]) for u in STUDIED_NAMES}
    r4 = {
        "ic": IC,
        "n_trials": N_TRIALS,
        "lead_power": {u: lead_power(u) for u in STUDIED_NAMES},
        "studied_xs_bets": STUDIED_XS_BETS,
    }
    full = {  # every root a card could use, late starters included (raw-names read)
        "a_idea065_8": len(SET_A),
        "b_cme15": len(cme),
        "c_commodities": sum(classes[r] in COMMODITY for r in roots),
        "d_all": len(roots),
    }
    for name in ("a_idea065_8", "b_cme15", "c_commodities", "d_all"):
        n = full[name]
        xs = r2[name]["weekly"]["bets_xs"]
        r4[name] = {
            "names": n,
            "by_names": {
                "universe": nearest_names(n),
                "power": power[nearest_names(n)],
            },
            "by_bets": by_bets(xs, power),
            "xs_bets_weekly": xs,
        }
    b, d = r4["b_cme15"]["by_bets"]["power"], r4["d_all"]["by_bets"]["power"]
    a, c = (
        r4["a_idea065_8"]["by_bets"]["power"],
        r4["c_commodities"]["by_bets"]["power"],
    )
    verdict = {
        "cross_asset": "improvement" if d >= 0.20 and b < 0.20 else "no improvement",
        "commodities": "improvement" if c >= 0.20 and a < 0.20 else "no improvement",
        "bets_ratio_d_over_b_weekly_xs": _r(
            r2["d_all"]["weekly"]["bets_xs"] / r2["b_cme15"]["weekly"]["bets_xs"], 2
        ),
        "method_check_a_monthly_raw": r2["a_idea065_8"]["monthly"]["bets_raw"],
        "method_check_target": 4.67,
    }

    out = {
        "note": "descriptive; 0 predictive looks; cme_ext and cme_fx data NOT signed off",
        "windows": {
            "bets_and_power": "2010-07-01..2021-12-31",
            "coverage": "..2025-09-30",
        },
        "late_starters": late,
        "sets": sets,
        "R1_coverage": r1,
        "R2_bets": r2,
        "R3_carry": r3,
        "R4_power": r4,
        "verdict": verdict,
    }
    (HERE / "results.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    assets = HERE / "report_assets"
    assets.mkdir(exist_ok=True)
    z = weekly[sets["d_all"]].dropna()
    corr = z.corr().round(3)
    order = sorted(sets["d_all"], key=lambda r: (classes[r], r))
    corr = corr.loc[order, order]
    (assets / "corr_weekly_train.json").write_text(
        json.dumps({"roots": order, "classes": [classes[r] for r in order],
                    "matrix": corr.to_numpy().tolist()})  # fmt: skip
    )
    sd = pd.DataFrame(
        {
            name: carry[[r for r in sets[name] if r in carry]]
            .loc[:TRAIN_END]
            .std(axis=1)
            for name in ("b_cme15", "d_all")
        }
    ).round(4)
    (assets / "carry_xs_sd.json").write_text(
        json.dumps({"dates": [str(x.date()) for x in sd.index],
                    **{k: sd[k].where(sd[k].notna(), None).tolist() for k in sd}})  # fmt: skip
    )
    print(json.dumps({"late": late, "R2": {k: v["weekly"] for k, v in r2.items()},
                      "R4": {k: v for k, v in r4.items() if k.startswith(("a_", "b_", "c_", "d_"))},
                      "verdict": verdict}, indent=1, default=str))  # fmt: skip


if __name__ == "__main__":
    main()
