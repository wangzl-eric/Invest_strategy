# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
# 2026-12-06: build split into inputs (loaded once) and assemble (from the prices), so a flip world can reuse the
# outside inputs (owner DX87, plan s.12 BC); the cached panel is reproduced item by item.
"""All features of model one in one place: date x ETF panels, date-level market state, event matrices.

plan.md s.3. The panels are saved outside the repository (a cache that can be rebuilt).

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/panel.py build <cache.pkl>
"""

from __future__ import annotations

import pickle
import sys

import base  # first: it puts the G49 and G52 study folders on the path
import features_a
import features_b
import features_c
import features_d
import features_e
import numpy as np
import pandas as pd
import walk

MOMENTUM = (
    "mom21",
    "mom63",
    "mom126",
    "mom252",
    "mom12_1",
)  # (F) logistic interactions
PERIOD = ("turn63_252", "vr21", "vr63")  # (I)
EFFECT = "etf_effect"  # (H), computed from labels, so added per label set


def build(clock: str = base.CLOCK_TRAIN) -> dict:
    data = base.load(clock)
    return assemble(data, inputs(data), base.feats.peer_classes())


def inputs(data: dict) -> dict:
    """What the features take from outside the ETFs' prices, loaded once: carry (dividends over the real close,
    yields, curves, EIA; the prices only give its dates, tickers and gaps) and the market-state series (macro, ES
    options, the event schedule). A flip world (null_worlds.py, plan s.12 BC) reuses them unchanged.
    """
    raw, spread12 = features_b.carry(
        data["tr"], data["close"], *features_b.load_real(data)
    )
    return {"carry": (raw, spread12), "market": features_e.load_inputs(data)}


def assemble(data: dict, ext: dict, classes: dict) -> dict:
    """Every feature from the ETFs' prices in ``data`` (with sigma, excess returns and eligibility derived from
    them) and the outside inputs ``ext`` of ``inputs``."""
    tr = data["tr"]
    a = features_a.panels(tr)
    raw, spread12 = ext["carry"]
    own = {
        **a,
        **features_b.panels(tr, data["sigma"], raw, spread12, classes),
        **features_c.panels(data, classes, a),
        **features_d.breaks(tr),
        "mom252_mean": a["mom252"]
        .expanding(min_periods=walk.VOL_MIN)
        .mean()
        .where(tr.notna()),
        **features_c.dummies(tr, classes),
    }
    keep = ("tr", "close", "sigma", "excess", "eligible", "rf")
    return {
        "data": {k: data[k] for k in keep},
        "classes": classes,
        "own": own,
        "market": features_e.build(tr, data["sigma"], *ext["market"]),
    }


def matrices(built: dict, ev: pd.DataFrame) -> tuple:
    """(HGB frame, logistic frame) for the events: same base columns; the logistic one gets 0 for a
    missing value plus a flag, the class x momentum and (VR - 1) x momentum terms."""
    p0, col = ev["p0"].to_numpy(), ev["col"].to_numpy()
    columns = {n: x.to_numpy()[p0, col] for n, x in built["own"].items()}
    columns |= {n: x.to_numpy()[p0] for n, x in built["market"].items()}
    columns[EFFECT] = features_d.etf_effect(
        ev, built["data"]["tr"], built["classes"]
    ).to_numpy()[p0, col]
    trees = pd.DataFrame(columns, dtype=np.float32)
    linear = trees.fillna(0.0)
    extra = {
        f"{n}_missing": trees[n].isna().astype(np.float32)
        for n in trees
        if trees[n].isna().any()
    }
    for c in [n for n in trees if n.startswith("class_")]:
        for m in MOMENTUM:
            extra[f"{c}_x_{m}"] = linear[c] * linear[m]
    for q in (21, 63):
        extra[f"vr{q}_x_mom{q}"] = ((trees[f"vr{q}"] - 1) * trees[f"mom{q}"]).fillna(
            0.0
        )
    return trees, pd.concat([linear, pd.DataFrame(extra)], axis=1)


def related(linear_columns, names) -> list:
    """The logistic columns that belong to the base columns ``names`` (their flags and VR terms)."""
    out = [
        c for c in linear_columns if c in names or c.removesuffix("_missing") in names
    ]
    out += [f"vr{q}_x_mom{q}" for q in (21, 63) if f"vr{q}" in names]
    return out


def main(path: str) -> None:
    built = build()
    with open(path, "wb") as f:
        pickle.dump(built, f)
    print(
        "saved",
        len(built["own"]),
        "ETF panels and",
        built["market"].shape[1],
        "market columns",
    )


if __name__ == "__main__":
    {"build": main}[sys.argv[1]](sys.argv[2])
