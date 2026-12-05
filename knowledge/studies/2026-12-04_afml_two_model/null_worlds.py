# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (lead 04:30: option 2 of plan s.12 AV, made-up data only).
"""A proposed null for the AUC within ETF x test year (plan s.12 AV, option 2): models on worlds with nothing to predict.

Proposed form only, not a decided control (lead 05:06): it runs at real scale only after the owner answers DX82 item 6
and after the real fit exists.

Why: inside one ETF-year an earlier event's label window is a later event's feature window, so a score built on the
trailing path reads away from 0.5 with no signal at all (momentum below, reversal above), and the shuffle control
cannot see it. A world that keeps the size of every move but not its direction shows that offset.

How a world is drawn (``flip_world``): all ETFs' log returns of one date are multiplied by one random sign, +1 or
-1, independent across dates. Kept exactly: each ETF's daily volatility path (so vol clustering), the correlation
between ETFs within a date (the product r_i r_j does not change), the missing-data pattern. Removed: drift and any
predictability of direction (momentum, reversal, one ETF leading another), skew and the leverage effect. At real
scale everything built from the ETFs' prices is recomputed on the world: families A, C and D, the price-based parts
of B, mom252_mean, etf_effect from the world's labels, and three columns of family E (breadth, dispersion,
pair_corr). What comes from other data stays as it is: the carry inputs (yields, dividends, curve, EIA), the rest of
family E (VIX and its term, the curve, the BAA spread, the dollar, the options columns, the event counts) and the
class dummies. A limit: on real data VIX, the BAA spread and the dollar move with the market's past path (VIX rises
after falls); in a world they keep their real values, which no longer line up with the world's path, so the part of
the offset that a model takes through them is not in the reference.

Two modes, on the same worlds:
- ``refit`` (the lead's wording, 04:30): the unchanged pipeline on each world (features, labels, yearly
  walk-forward, both models). Its spread across worlds is how far a pipeline with no signal anywhere can read.
- ``fixed`` (plan AV's wording; the proposed form): the models fitted on the data, unchanged, scored on each world.
  Its mean is what this model's own lean reads with nothing to predict; the real read would be compared with it.

Made-up data only until the owner answers (lead 04:30): ``smoke`` stands ``controls_items.made_up_built`` in for
the data and writes its rows to a file outside git; ``timing`` measures one world's features and design matrices
at G55's size on made-up prices (no fit; the running control measures the fits).

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py smoke <worlds> <label> <out.csv>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py timing <out.json>
"""

from __future__ import annotations

import json
import sys
import time

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import features_a
import features_c
import features_d
import model
import negative_dx82
import numpy as np
import pandas as pd
import panel
import walk

SEED_TAG = 90  # the worlds' seeds: [walk.SEED, SEED_TAG, world]
HALF_WIDTH = 0.005  # precision asked of a reference mean: half the 0.01 band, at 95%


def flip_world(tr: pd.DataFrame, rng) -> pd.DataFrame:
    """One world: every date's log returns of all ETFs times one random sign; first prices and gaps kept."""
    logp = np.log(tr)
    sign = rng.choice([-1.0, 1.0], len(tr))
    path = logp.bfill().iloc[0] + logp.diff().mul(sign, axis=0).fillna(0.0).cumsum()
    return np.exp(path).where(tr.notna())


def built_from(
    tr, classes: dict, market: pd.DataFrame, rf: pd.Series, spy: str
) -> dict:
    """The pipeline's inputs from one price frame, as ``controls_items.made_up_built`` builds them (families A and C
    and the class dummies from the prices; the market frame as it is)."""
    data = {"tr": tr, "rf": rf, **base.derive(tr, rf)}
    a = features_a.panels(tr)
    own = {
        **a,
        **features_c.panels(data, classes, a, spy=spy),
        **features_c.dummies(tr, classes),
    }
    return {"data": data, "classes": classes, "own": own, "market": market}


def frames_of(built: dict, ev: pd.DataFrame) -> dict:
    trees, linear = panel.matrices(built, ev)
    return {"logistic": linear, "hgb": trees}


def aligned(frames: dict, like: dict) -> dict:
    """A world's design matrices in the data's columns; only missing-value flags may be absent (read as 0)."""
    out = {}
    for kind, f in frames.items():
        cols = like[kind].columns
        odd = set(f.columns) ^ set(cols)
        assert all(c.endswith("_missing") for c in odd), sorted(odd)
        out[kind] = f.reindex(columns=cols, fill_value=0.0)
    return out


def fit_by_year(frames: dict, ev: pd.DataFrame, cal, first: int) -> dict:
    """``controls_items.walk_forward``'s yearly refits, keeping each fitted model: kind -> {test year: model}."""
    y, year = ev["y"].to_numpy(int), ev["t0"].dt.year.to_numpy()
    out = {}
    for kind, frame in frames.items():
        x = frame.to_numpy(np.float64 if kind == "logistic" else np.float32)
        out[kind] = {}
        for target in range(first, cal[-1].year + 1):
            train = (ev["p1"] < walk.year_start(cal, target) - walk.EMBARGO).to_numpy()
            if (year == target).any():
                fitted = model.Model3(kind).fit(
                    x[train], y[train], model.weights(ev[train])
                )
                out[kind][target] = fitted
    return out


def score_by_year(models: dict, frames: dict, ev: pd.DataFrame) -> dict:
    """Each test year's events scored by that year's fitted model: kind -> (events x 3) probabilities."""
    year = ev["t0"].dt.year.to_numpy()
    out = {}
    for kind, by_year in models.items():
        x = frames[kind].to_numpy(np.float64 if kind == "logistic" else np.float32)
        p = np.full((len(ev), 3), np.nan)
        for target, fitted in by_year.items():
            test = year == target
            if test.any():
                p[test] = fitted.proba(x[test])
        out[kind] = p
    return out


def auc(ev: pd.DataFrame, p: np.ndarray) -> float:
    """DX82's main read: the AUC of P(+1) - P(-1) within ETF x test year, as ``negative_dx82.score_rows`` takes it."""
    s = p[:, 2] - p[:, 0]
    test = np.isfinite(s)
    col, y, w = (ev[c].to_numpy()[test] for c in ("col", "y", "uniq"))
    year = ev["t0"].dt.year.to_numpy()[test]
    return negative_dx82.within_etf_year_auc(col, year, y, s[test], w)[0]


def selftest() -> None:
    """The flip keeps |r|, the pairwise products and the gaps; the kept models are the walk-forward's."""
    built = items.made_up_built(n=900, k=8)
    tr, classes, market = built["data"]["tr"], built["classes"], built["market"]
    world = flip_world(tr, np.random.default_rng(0))
    r, rw = np.log(tr).diff().to_numpy(), np.log(world).diff().to_numpy()
    assert np.array_equal(np.isnan(r), np.isnan(rw))
    ok = ~np.isnan(r)
    assert np.allclose(np.abs(rw[ok]), np.abs(r[ok]), rtol=1e-10, atol=1e-14)
    both = ok[:, 0] & ok[:, 1]
    assert np.allclose(
        rw[both, 0] * rw[both, 1], r[both, 0] * r[both, 1], rtol=1e-9, atol=1e-18
    )
    assert np.isclose(np.mean(np.sign(rw[ok]) == np.sign(r[ok])), 0.5, atol=0.05)
    cal = tr.index
    rf = pd.Series(0.0, index=cal)
    data_built = built_from(tr, classes, market, rf, "E00")
    ev = base.events(data_built["data"], "cash", classes)
    frames = frames_of(data_built, ev)
    first = cal[-1].year - 1
    kept = score_by_year(fit_by_year(frames, ev, cal, first), frames, ev)
    ref = items.walk_forward(frames, ev, cal, first)
    for kind in frames:
        assert np.allclose(
            kept[kind], ref[kind], rtol=0, atol=1e-12, equal_nan=True
        ), kind
    print("null_worlds selftest ok")


def smoke(worlds: str, label: str, out: str) -> None:
    """Both modes on ``worlds`` flipped worlds of the made-up data, one label; per-world rows to ``out``."""
    built = items.made_up_built()
    tr, classes, market = built["data"]["tr"], built["classes"], built["market"]
    cal = tr.index
    rf = pd.Series(0.00008, index=cal)
    first = cal[-1].year - 2
    data_built = built_from(tr, classes, market, rf, "E00")
    ev = base.events(data_built["data"], label, classes)
    frames = frames_of(data_built, ev)
    clock = time.process_time()
    models = fit_by_year(frames, ev, cal, first)
    cpu_fit = time.process_time() - clock
    read = {k: auc(ev, p) for k, p in score_by_year(models, frames, ev).items()}
    print(
        "the data (made up):",
        {k: round(v, 4) for k, v in read.items()},
        f"fit {cpu_fit:.1f} s CPU",
        flush=True,
    )
    rows = []
    for w in range(int(worlds)):
        rng = np.random.default_rng([walk.SEED, SEED_TAG, w])
        clock = time.process_time()
        world = built_from(flip_world(tr, rng), classes, market, rf, "E00")
        ev_w = base.events(world["data"], label, classes)
        own = frames_of(world, ev_w)
        cpu_world = time.process_time() - clock
        clock = time.process_time()
        fixed = score_by_year(models, aligned(own, frames), ev_w)
        cpu_fixed = time.process_time() - clock
        clock = time.process_time()
        refit = items.walk_forward(own, ev_w, cal, first)
        cpu_refit = time.process_time() - clock
        for kind in frames:
            rows.append(
                {
                    "label": label,
                    "world": w,
                    "model": kind,
                    "read": read[kind],
                    "fixed": auc(ev_w, fixed[kind]),
                    "refit": auc(ev_w, refit[kind]),
                    "cpu_world": cpu_world,
                    "cpu_fixed": cpu_fixed,
                    "cpu_refit": cpu_refit,
                    "cpu_fit_data": cpu_fit,
                }
            )
        print(
            w,
            [
                (r["model"], round(r["fixed"], 4), round(r["refit"], 4))
                for r in rows[-2:]
            ],
            flush=True,
        )
    t = pd.DataFrame(rows)
    t.to_csv(out, index=False, float_format="%.8g")
    for kind, g in t.groupby("model"):
        for mode in ("fixed", "refit"):
            sd = g[mode].std()
            need = int(np.ceil((1.96 * sd / HALF_WIDTH) ** 2))
            print(
                f"{kind} {mode}: mean {g[mode].mean():.4f} sd {sd:.4f} over {len(g)} worlds; "
                f"worlds for +-{HALF_WIDTH} at 95%: {need}; the data reads {g['read'].iloc[0]:.4f}"
            )
    print(
        t[["cpu_world", "cpu_fixed", "cpu_refit"]].median().round(1).to_dict(),
        "s CPU per world (median)",
    )


def timing(out: str) -> None:
    """CPU seconds of one world's features, labels and design matrices at G55's size (104 ETFs, 2001 to 2025-09) on
    made-up prices; family D's breaks timed alone. No model is fitted. Not timed: the price-based parts of B,
    mom252_mean, etf_effect and family E's three price columns."""
    n = len(pd.bdate_range("2001-01-02", "2025-09-30"))
    data, classes = features_c.made_up(n=n, k=104)
    tr = data["tr"]
    rf = pd.Series(0.00008, index=tr.index)
    market = pd.DataFrame(  # three made-up market columns, as made_up_built draws them
        np.random.default_rng(3).standard_normal((n, 3)).cumsum(axis=0),
        index=tr.index,
        columns=["m1", "m2", "m3"],
    )
    times = {"sessions": n, "etfs": 104}
    clock = time.process_time()
    world = built_from(
        flip_world(tr, np.random.default_rng(1)), classes, market, rf, "E00"
    )
    times["features_a_c_dummies"] = time.process_time() - clock
    clock = time.process_time()
    features_d.breaks(world["data"]["tr"])
    times["features_d_breaks"] = time.process_time() - clock
    clock = time.process_time()
    ev = base.events(world["data"], "cash", classes)
    times["labels"] = time.process_time() - clock
    clock = time.process_time()
    frames_of(world, ev)
    times["design_matrices"] = time.process_time() - clock
    times["events"] = len(ev)
    with open(out, "w") as f:
        json.dump(
            {k: round(v, 1) if isinstance(v, float) else v for k, v in times.items()},
            f,
            indent=1,
        )
    print(times)


if __name__ == "__main__":
    {"selftest": selftest, "smoke": smoke, "timing": timing}[sys.argv[1]](*sys.argv[2:])
