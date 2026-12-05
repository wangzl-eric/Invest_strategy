# 2026-12-05: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""ML EDA item A4 (DX80) for model one's features, on train dates 2006-2021 (plan.md s.12 AD).

No label is paired with a feature. For each feature: its rank correlation with the side of the primary rule
(G52's ungated tsmom: the sign of the 252-session return over cash), with sigma, and the share of its variance
that lies between ETFs; then the rank correlations between features, grouped by family. ``etf_effect`` is built
from labels that ended before t, as in (H).

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/eda_a4.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/eda_a4.py run <cache.pkl>
"""

from __future__ import annotations

import json
import pickle
import sys

import base  # first: it puts the G49 and G52 study folders on the path
import features_d
import loader
import numpy as np
import pandas as pd
import walk
from scipy.stats import spearmanr

FIRST, LAST = "2006-01-01", base.CLOCK_TRAIN
FAMILIES = {
    "A": (
        "mom21",
        "mom63",
        "mom126",
        "mom252",
        "mom12_1",
        "macd8_24",
        "macd16_48",
        "macd32_96",
        "high252",
        "age63",
        "trend_age",
        "stretch",
        "vol_chg",
        "fracdiff",
        "event_move",
        "vol_rel",
    ),
    "B": ("carry_rank", "spread12", "value"),
    "C": ("rank21", "rank12_1", "corr63"),
    "D": ("sadf", "csw", "entropy"),
    "E": (
        "ln_vix",
        "vix_term",
        "curve",
        "baa",
        "dbaa",
        "dusd",
        "breadth",
        "dispersion",
        "pair_corr",
        "rr25_30",
        "term_slope",
        "vrp",
        "n_fomc",
        "n_cpi",
        "n_nfp",
    ),
    "F": (
        "class_bond",
        "class_commodity",
        "class_country",
        "class_us_industry",
        "class_us_style",
    ),
    # (H): the ETF effect and the three Mundlak means (plan.md s.3 G and H)
    "H": (
        "etf_effect_cash",
        "etf_effect_drift",
        "mom252_mean",
        "carry_mean",
        "vol_mean",
    ),
    "I": ("turn63_252", "vr21", "vr63"),
    "J": ("s1",),
}
PAIR = 0.7  # |rank correlation| at which two features are read as a pair (DX79)
SAMPLE = 200_000  # ETF-days drawn for the feature-by-feature matrix
MIN_ETFS = 10  # a date's cross-section needs this many ETFs
OUT = base.HERE / "data" / "checks_a4.csv"
CORR = base.HERE / "data" / "checks_a4_corr.csv"
JSON = base.HERE / "data" / "checks_a4.json"


def tsmom_side(tr: pd.DataFrame, rf: pd.Series) -> pd.DataFrame:
    """G52's ungated tsmom side (feats.new_side), each ETF on its own dates."""
    out = pd.DataFrame(np.nan, index=tr.index, columns=tr.columns)
    for c in tr.columns:
        s = tr[c].dropna()
        cash = np.log1p(rf.reindex(s.index).fillna(0)).cumsum()
        excess = (s / s.shift(252) - 1) - np.expm1(cash - cash.shift(252))
        out.loc[s.index, c] = np.sign(excess)
    return out


def xs_spearman(x: pd.DataFrame, y: pd.DataFrame) -> float:
    """Mean over dates of the cross-sectional rank correlation (dates with MIN_ETFS ETFs holding both)."""
    both = x.notna() & y.notna()
    rx, ry = x.where(both).rank(axis=1), y.where(both).rank(axis=1)
    rx, ry = rx.sub(rx.mean(axis=1), axis=0), ry.sub(ry.mean(axis=1), axis=0)
    num = (rx * ry).sum(axis=1)
    den = np.sqrt((rx**2).sum(axis=1) * (ry**2).sum(axis=1))
    r = (num / den.where(den > 0)).where(both.sum(axis=1) >= MIN_ETFS)
    return float(r.mean())


def between_share(x: pd.DataFrame) -> float:
    """Share of the variance of the pooled ranks that lies between ETFs."""
    v = x.stack().dropna()  # pandas 3 keeps NaN rows when stacking
    r = v.rank()
    by = r.groupby(level=1)
    total = ((r - r.mean()) ** 2).sum()
    return float((by.size() * (by.mean() - r.mean()) ** 2).sum() / total)


def pooled_spearman(x: np.ndarray, y: np.ndarray) -> float:
    ok = np.isfinite(x) & np.isfinite(y)
    return float(spearmanr(x[ok], y[ok])[0]) if ok.sum() > 2 else np.nan


def table(features: dict, market: pd.DataFrame, side, sigma, mask) -> pd.DataFrame:
    """One row per feature. ``features``: name -> date x ETF; ``market``: date-level columns."""
    s = side.where(mask & (side != 0))
    rows = []
    for name, x in features.items():
        x = x.where(mask)
        rows.append(
            {
                "feature": name,
                "level": "etf",
                "missing": float((x.isna() & mask).sum().sum() / mask.sum().sum()),
                "side_pooled": pooled_spearman(
                    x.to_numpy().ravel(), s.to_numpy().ravel()
                ),
                "side_xs": xs_spearman(x, s),
                "sigma_xs": xs_spearman(x, sigma.where(mask)),
                "between_etf": between_share(x),
            }
        )
    days = mask.any(axis=1)
    for name in market:
        g = market[name].where(days)
        cells = pd.DataFrame(
            np.repeat(g.to_numpy()[:, None], mask.shape[1], axis=1), index=mask.index
        ).where(mask.to_numpy())
        rows.append(
            {
                "feature": name,
                "level": "date",
                "missing": float(g[days].isna().mean()),
                "side_pooled": pooled_spearman(
                    cells.to_numpy().ravel(), s.to_numpy().ravel()
                ),
                # the market-wide side: the share of ETFs long that day
                "side_mean": pooled_spearman(g.to_numpy(), s.mean(axis=1).to_numpy()),
                "side_xs": np.nan,
                "sigma_xs": np.nan,
                "between_etf": np.nan,
            }
        )
    out = pd.DataFrame(rows)
    family = {f: k for k, names in FAMILIES.items() for f in names}
    out.insert(0, "family", out["feature"].map(family))
    assert out["family"].notna().all(), out.loc[
        out["family"].isna(), "feature"
    ].tolist()
    return out


def correlations(features: dict, market: pd.DataFrame, mask, rng) -> pd.DataFrame:
    """Feature-by-feature rank correlations on SAMPLE ETF-days drawn from the mask."""
    cells = np.argwhere(mask.to_numpy())
    pick = cells[rng.choice(len(cells), min(SAMPLE, len(cells)), replace=False)]
    frame = {n: x.to_numpy()[pick[:, 0], pick[:, 1]] for n, x in features.items()}
    frame |= {n: market[n].to_numpy()[pick[:, 0]] for n in market}
    return pd.DataFrame(frame).corr(method="spearman", min_periods=1000)


def families(corr: pd.DataFrame) -> dict:
    family = {f: k for k, names in FAMILIES.items() for f in names}
    a = corr.abs().to_numpy()
    k = corr.columns.map(family).to_numpy()
    out = {}
    for f in sorted(set(k)):
        inside = a[np.ix_(k == f, k == f)][~np.eye((k == f).sum(), dtype=bool)]
        outside = a[np.ix_(k == f, k != f)]
        out[f] = {
            "within_mean_abs": float(np.nanmean(inside)) if inside.size else None,
            "across_mean_abs": float(np.nanmean(outside)),
        }
    pairs = [
        {
            "a": corr.columns[i],
            "b": corr.columns[j],
            "rho": round(float(corr.iat[i, j]), 3),
        }
        for i in range(len(corr))
        for j in range(i + 1, len(corr))
        if abs(corr.iat[i, j]) >= PAIR
    ]
    return {"families": out, "pairs_at_or_above": PAIR, "pairs": pairs}


def run(path: str) -> None:
    with open(path, "rb") as f:
        built = pickle.load(f)
    data = built["data"]
    tr = data["tr"]
    dates = (tr.index >= FIRST) & (tr.index <= LAST)
    mask = data["eligible"].astype(bool) & pd.DataFrame(
        np.repeat(dates[:, None], tr.shape[1], axis=1),
        index=tr.index,
        columns=tr.columns,
    )
    side = tsmom_side(tr, data["rf"])
    features = dict(built["own"])
    family = {f for names in FAMILIES.values() for f in names}
    unknown = [n for n in [*features, *built["market"]] if n not in family]
    assert not unknown, f"no family for {unknown}"
    for label in base.LABELS:
        ev = base.events(data, label, built["classes"])
        features[f"etf_effect_{label}"] = features_d.etf_effect(
            ev, tr, built["classes"]
        )
    out = table(features, built["market"], side, data["sigma"], mask)
    out.to_csv(OUT, index=False, float_format="%.4f")
    corr = correlations(
        features, built["market"], mask, np.random.default_rng(walk.SEED)
    )
    corr.round(3).to_csv(CORR)
    s = side.where(mask & (side != 0))
    summary = {
        "window": [FIRST, LAST],
        "etf_days": int(mask.sum().sum()),
        "side_long_share": float((s == 1).sum().sum() / s.notna().sum().sum()),
        "side_missing": float(1 - s.notna().sum().sum() / mask.sum().sum()),
        **families(corr),
    }
    JSON.write_text(json.dumps(summary, indent=1) + "\n")
    print(out.to_string(index=False))
    print(json.dumps(summary, indent=1))


def selftest() -> None:
    """Made-up data: a feature equal to the side reads 1, an ETF constant reads all-between, a date-level
    feature has no cross-section."""
    import controls_items

    built = controls_items.made_up_built()
    tr = built["data"]["tr"]
    mask = tr.notna() & (tr.index >= tr.index[300])[:, None]
    side = tsmom_side(tr, built["data"]["rf"])
    const = pd.DataFrame(
        np.tile(np.arange(tr.shape[1], dtype=float), (len(tr), 1)),
        index=tr.index,
        columns=tr.columns,
    )
    feats = {"mom21": side.copy(), "class_bond": const, "mom63": built["own"]["mom63"]}
    out = table(
        feats,
        built["market"].rename(columns={"m1": "ln_vix", "m2": "curve", "m3": "baa"}),
        side,
        built["data"]["sigma"],
        mask,
    ).set_index("feature")
    assert (
        abs(out.loc["mom21", "side_pooled"] - 1) < 1e-9
        and abs(out.loc["mom21", "side_xs"] - 1) < 1e-9
    ), out
    assert abs(out.loc["class_bond", "between_etf"] - 1) < 1e-9, out
    assert (
        out.loc["class_bond", "missing"] == 0 and out.loc["mom63", "missing"] < 0.05
    ), out
    assert (
        np.isnan(out.loc["ln_vix", "side_xs"]) and out.loc["ln_vix", "level"] == "date"
    )
    assert (
        out.loc["mom63", "side_pooled"] > 0.2
    ), out  # momentum agrees with the 252-session side
    print("selftest ok")
    print(out.round(3).to_string())


def refamily() -> None:
    """Family column and family summary again from the saved files, after a family was corrected (plan.md
    s.12 AM). Reads no data."""
    out = loader.results(OUT.name)
    family = {f: k for k, names in FAMILIES.items() for f in names}
    out["family"] = out["feature"].map(family)
    assert out["family"].notna().all()
    out.to_csv(OUT, index=False, float_format="%.4f")
    corr = loader.results(CORR.name)
    corr = corr.set_index(corr.columns[0]).rename_axis(None)
    summary = json.loads(JSON.read_text())
    summary.update(families(corr))
    JSON.write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary["families"], indent=1))


if __name__ == "__main__":
    {"selftest": selftest, "run": run, "refamily": refamily}[sys.argv[1]](*sys.argv[2:])
