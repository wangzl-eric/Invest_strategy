# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (lead 04:30: option 2 of plan s.12 AV, made-up data only).
# 2026-12-06: the world at real scale, its check, the model store and the reference runner (owner DX87, plan s.12 BC).
"""The random-price reference for the AUC within ETF x test year (owner DX87, plan s.12 BC; first proposed as plan
s.12 AV option 2): the fitted models scored on worlds with nothing to predict.

Owner DX87 (2026-12-06): the AUC is a description only, set beside this reference in its fixed form; the main read of
timing is the book's timing term. The world builder (``world_built``: ``panel.build`` on a world's prices) and its
check (``world_check``) are committed before the real fit; the reference (``reference``) runs after it, because the
fixed form needs the fitted models.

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
- ``fixed`` (plan AV's wording; owner DX87's reference): the models fitted on the data, unchanged, scored on each
  world. Its mean is what this model's own lean reads with nothing to predict; the real read is set beside it as the
  difference and the single-world SD, with no line (plan s.12 BC).
- ``refit`` (the lead's wording, 04:30): the unchanged pipeline on each world (features, labels, yearly
  walk-forward, both models). Made-up data only (``smoke``); not part of DX87's reference (plan s.12 AX).

The number of worlds (plan s.12 BC, fixed before any real result): worlds 0-9 give s10, the largest of the four
cells' (two labels x two models) SD of the AUC; n = min(250, max(10, ceil((1.96 x 1.293 x s10 / 0.005)^2))), where
1.293 = sqrt(9 / chi2_0.20,9) is the one-sided 80% upper bound of an SD from 10 worlds; worlds 0 to n - 1, no more.

``smoke`` and ``timing`` are the earlier made-up-data runs (lead 04:30): ``smoke`` stands
``controls_items.made_up_built`` in for the data; ``timing`` measures one world's features and design matrices at
G55's size on made-up prices (no fit).

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py same_panel <cache.pkl>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py world_check [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py reference <models.pkl> <out.csv> [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py smoke <worlds> <label> <out.csv>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/null_worlds.py timing <out.json>
"""

from __future__ import annotations

import json
import math
import pickle
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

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
from scipy.stats import chi2
from sklearn.metrics import roc_auc_score

SEED_TAG = 90  # the worlds' seeds: [walk.SEED, SEED_TAG, world]
HALF_WIDTH = 0.005  # precision asked of a reference mean: half the 0.01 band, at 95%
FIRST_WORLDS = 10  # plan s.12 BC: the worlds whose largest SD sets the number of worlds
WORLD_CAP = 250  # plan s.12 BC: never more worlds than this
# one-sided 80% upper bound on an SD estimated from the first 10 worlds: sqrt(9 / chi2_0.20,9) = 1.293
SD_UP = math.sqrt((FIRST_WORLDS - 1) / chi2.ppf(0.20, FIRST_WORLDS - 1))
READ_FROM = items.FIRST_OOS  # model one's reads start in 2006 (plan step 7)
PRICE_MARKET = (
    "breadth",
    "dispersion",
    "pair_corr",
)  # family E's columns built from the ETFs' prices
CHECK_PER_CLASS = (
    3  # world_check's synthetic universe: SPY and three ETFs of each peer class
)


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


def auc(ev: pd.DataFrame, p: np.ndarray, first: int = READ_FROM) -> float:
    """The AUC of P(+1) - P(-1) within ETF x test year from ``first``, as ``negative_dx82.score_rows`` takes it."""
    s = p[:, 2] - p[:, 0]
    test = np.isfinite(s) & (ev["t0"].dt.year.to_numpy() >= first)
    col, y, w = (ev[c].to_numpy()[test] for c in ("col", "y", "uniq"))
    year = ev["t0"].dt.year.to_numpy()[test]
    return negative_dx82.within_etf_year_auc(col, year, y, s[test], w)[0]


def pooled_auc(ev: pd.DataFrame, p: np.ndarray, first: int = READ_FROM) -> float:
    """The pooled AUC of P(+1) - P(-1), +1 against -1, as ``negative_dx82.score_rows`` takes it (description)."""
    s = p[:, 2] - p[:, 0]
    y, w = ev["y"].to_numpy(), ev["uniq"].to_numpy()
    use = np.isfinite(s) & (ev["t0"].dt.year.to_numpy() >= first) & (y != 0)
    return float(roc_auc_score(y[use] == 1, s[use], sample_weight=w[use]))


# --- the world at real scale: panel.build on a world's prices (owner DX87, plan s.12 BC) ---


def world_data(data: dict, rng) -> dict:
    """``data`` with the ETFs' prices replaced by one flip world; sigma, eligibility and excess returns derived
    from it; the real close (it only divides the dividends) and the cash rate kept."""
    have = data["tr"].notna()
    inside = have.cummax() & have[::-1].cummax()[::-1]
    # flip_world would set the move across a gap inside an ETF's history to 0; the 104 ETFs have none (2026-12-06)
    assert not (inside & ~have).to_numpy().any(), "a gap inside an ETF's history"
    tr = flip_world(data["tr"], rng)
    return {**data, "tr": tr, **base.derive(tr, data["rf"])}


def world_built(data: dict, ext: dict, classes: dict, rng) -> dict:
    """``panel.build`` on one world's prices: everything built from the prices recomputed, the outside inputs
    ``ext`` (``panel.inputs``) as loaded."""
    return panel.assemble(world_data(data, rng), ext, classes)


def same_inputs(a: dict, b: dict) -> bool:
    """Two ``panel.inputs`` results equal frame by frame, missing cells in the same places."""
    pairs = [
        (x, y) for k in ("carry", "market") for x, y in zip(a[k], b[k], strict=True)
    ]
    return all(x.equals(y) for x, y in pairs)


def items_of(built: dict) -> dict:
    """Every item of a built panel by name: the data entries, the ETF panels, the market columns."""
    out = {f"data:{k}": v for k, v in built["data"].items()}
    out |= {f"own:{k}": v for k, v in built["own"].items()}
    return out | {f"market:{c}": built["market"][c] for c in built["market"]}


def differences(a: dict, b: dict, rtol: float = 0.0, atol: float = 0.0) -> dict:
    """Item -> what differs between two built panels (names and order, index, columns, missing cells, values);
    empty when they agree item by item within the tolerance (0: bit for bit)."""
    out = {} if a["classes"] == b["classes"] else {"classes": "differ"}
    ia, ib = items_of(a), items_of(b)
    if list(ia) != list(ib):
        out["names"] = sorted(set(ia) ^ set(ib)) or "order"
    for name in [n for n in ia if n in ib]:
        x, y = ia[name], ib[name]
        if not x.index.equals(y.index) or (
            hasattr(x, "columns") and not x.columns.equals(y.columns)
        ):
            out[name] = "index or columns"
            continue
        u, v = x.to_numpy(np.float64), y.to_numpy(np.float64)
        if not np.array_equal(np.isnan(u), np.isnan(v)):
            out[
                name
            ] = f"missing cells differ: {int((np.isnan(u) != np.isnan(v)).sum())}"
        elif not np.allclose(u, v, rtol=rtol, atol=atol, equal_nan=True):
            out[name] = f"max abs difference {np.nanmax(np.abs(u - v)):.3g}"
    return out


def store_of(models: dict, frames: dict) -> dict:
    """What the fit keeps per label for the fixed form: each test year's fitted model (its scaler fitted on the
    training rows only) and the design columns it was fitted on."""
    return {
        "columns": {k: list(f.columns) for k, f in frames.items()},
        "models": models,
    }


def save_models(path, stores: dict) -> None:
    """``stores``: label -> ``store_of``; written once by the fit, read by ``reference``."""
    with open(path, "wb") as f:
        pickle.dump(stores, f)


def load_models(path) -> dict:
    with open(path, "rb") as f:
        return pickle.load(f)


def like_of(store: dict) -> dict:
    return {k: pd.DataFrame(columns=c) for k, c in store["columns"].items()}


def world_count(s10: float, cap: int = WORLD_CAP) -> int:
    """Plan s.12 BC: worlds for a reference mean within +/-HALF_WIDTH at 95%, from the largest SD of the four cells
    over the first 10 worlds, taken at its one-sided 80% upper bound; at least 10, at most ``cap``.
    """
    need = math.ceil((1.96 * SD_UP * s10 / HALF_WIDTH) ** 2)
    return min(cap, max(FIRST_WORLDS, need))


_W = {}


def _init_world(state: str) -> None:
    with open(state, "rb") as f:
        _W.update(pickle.load(f))


def world_rows(world: int) -> list:
    """One world of the reference: the fit's models, unchanged, on the world's events of both labels."""
    rng = np.random.default_rng([walk.SEED, SEED_TAG, world])
    wb = world_built(_W["data"], _W["ext"], _W["classes"], rng)
    rows = []
    for label, store in _W["stores"].items():
        ev = base.events(wb["data"], label, wb["classes"])
        frames = aligned(frames_of(wb, ev), like_of(store))
        read = (ev["t0"].dt.year.to_numpy() >= READ_FROM)[:, None]
        for kind, p in score_by_year(store["models"], frames, ev).items():
            rows.append(
                {
                    "world": world,
                    "label": label,
                    "model": kind,
                    "auc_within_year": auc(ev, p),
                    "auc_pooled": pooled_auc(ev, p),
                    "scored": int((np.isfinite(p) & read).all(axis=1).sum()),
                }
            )
    return rows


def prepare(data: dict, ext: dict, classes: dict, stores: dict, state: Path) -> None:
    """The workers' inputs in one file: the prices to flip, the outside inputs, the classes, the fit's models."""
    keep = {k: data[k] for k in ("tr", "close", "rf")}
    with open(state, "wb") as f:
        pickle.dump({"data": keep, "ext": ext, "classes": classes, "stores": stores}, f)


def run_worlds(state: Path, worlds: list, out: Path, workers: int) -> None:
    if not worlds:
        return
    with ProcessPoolExecutor(
        workers, initializer=_init_world, initargs=(str(state),)
    ) as pool:
        futures = [pool.submit(world_rows, w) for w in worlds]
        for n, future in enumerate(as_completed(futures), 1):
            pd.DataFrame(future.result()).to_csv(
                out, mode="a", header=not out.exists(), index=False, float_format="%.8g"
            )
            print("world", f"{n}/{len(worlds)}", flush=True)


def run_reference(state: Path, out: Path, workers: int, cap: int = WORLD_CAP) -> dict:
    """Worlds 0-9, then ``world_count`` of the largest SD of the four cells over them, worlds 10 to n - 1; worlds
    already in ``out`` are not redone. The decision is written beside ``out``."""

    def done() -> set:
        return set(pd.read_csv(out)["world"]) if out.exists() else set()

    first = [w for w in range(FIRST_WORLDS) if w not in done()]
    run_worlds(state, first, out, workers)
    rows = pd.read_csv(out)
    head = rows[rows["world"] < FIRST_WORLDS].groupby(["label", "model"])
    assert (
        head["world"].nunique().eq(FIRST_WORLDS).all()
    ), "a cell lacks one of the first 10 worlds"
    s10 = float(head["auc_within_year"].std(ddof=1).max())
    n = world_count(s10, cap)
    decision = {"s10": s10, "sd_up": SD_UP, "s_up": SD_UP * s10, "n": n, "cap": cap}
    out.with_suffix(".n.json").write_text(json.dumps(decision, indent=1) + "\n")
    run_worlds(
        state, [w for w in range(FIRST_WORLDS, n) if w not in done()], out, workers
    )
    return decision


def reference_summary(out) -> pd.DataFrame:
    """Per label and model: worlds, the mean and single-world SD of the AUC within ETF x year, the mean's 95%
    half-width; the pooled AUC alike (description)."""
    s = (
        pd.read_csv(out)
        .groupby(["label", "model"])
        .agg(
            worlds=("world", "nunique"),
            mean=("auc_within_year", "mean"),
            sd=("auc_within_year", "std"),
            pooled_mean=("auc_pooled", "mean"),
            pooled_sd=("auc_pooled", "std"),
        )
        .reset_index()
    )
    return s.assign(half_width=1.96 * s["sd"] / np.sqrt(s["worlds"]))


def against(real: pd.DataFrame, summary: pd.DataFrame) -> pd.DataFrame:
    """Plan s.12 BC: the real AUC beside the reference, the difference d, the single-world SD and d / SD; no line.
    ``real``: label, model, auc_within_year."""
    t = real.merge(summary, on=["label", "model"], validate="one_to_one")
    t["d"] = t["auc_within_year"] - t["mean"]
    return t.assign(d_over_sd=t["d"] / t["sd"])


def reference(models: str, out: str, workers: str = "6") -> None:
    """After the real fit: its saved models (``models``, label -> ``store_of``) scored unchanged on flip worlds of
    the real prices to the training clock; one row per world, label and model to ``out`` (outside git while it
    runs), the count decision beside it."""
    data, out = base.load(base.CLOCK_TRAIN), Path(out)
    state = out.with_suffix(".state.pkl")
    prepare(
        data, panel.inputs(data), base.feats.peer_classes(), load_models(models), state
    )
    print(run_reference(state, out, int(workers)))
    print(reference_summary(out).to_string(index=False))


def same_panel(cache: str) -> None:
    """``panel.build`` after its inputs / assemble split against the panel cache the controls used (built
    2026-12-05 00:51 by the code before the split), item by item, bit for bit. Features only, no labels.
    """
    with open(cache, "rb") as f:
        old = pickle.load(f)
    new = panel.build()
    diff = differences(new, old)
    print(len(items_of(new)), "items:", "identical, bit for bit" if not diff else diff)
    assert not diff, diff


class _AllPlus:
    """A generator whose every sign is +1: the identity world."""

    @staticmethod
    def choice(values, n):
        return np.ones(n)


def world_check(workers: str = "6") -> None:
    """Plan s.12 BC, before the real fit: the world builder against ``panel.build`` on synthetic prices, item by
    item. SPY and three ETFs of each peer class, their real gaps, prices a seeded random walk; the outside inputs
    are those ETFs' real ones (inputs only: no label is read with them).
    (1) A world whose signs are all +1 is ``panel.build`` on the same prices, to float rounding.
    (2) A flip world is ``panel.build`` on the flipped prices, bit for bit, labels and design matrices included:
        the outside inputs loaded again on the flipped prices equal the ones the world reuses.
    (3) On it the items from outside the prices are bit for bit unchanged; the rest are recomputed.
    (4) Both labels come from the world's prices, on the same events.
    (5) The fit's store, saved and loaded, scores the identity world as it scores the data.
    (6) The reference runner on these worlds: worlds 0-9, the count rule, one row per world, label and model.
    """
    real, classes_all = base.load(base.CLOCK_TRAIN), base.feats.peer_classes()
    tickers = ["SPY"]
    for k in sorted(set(classes_all.values())):
        tickers += [
            t for t in real["tr"].columns if classes_all.get(t) == k and t != "SPY"
        ][:CHECK_PER_CLASS]
    classes = {t: classes_all[t] for t in tickers}
    tr0 = real["tr"][tickers]
    rng = np.random.default_rng([walk.SEED, SEED_TAG, 10_000])
    steps = pd.DataFrame(
        rng.normal(0.0, 0.012, tr0.shape), index=tr0.index, columns=tickers
    )
    syn = np.exp(np.log(tr0.bfill().iloc[0]) + steps.cumsum()).where(tr0.notna())
    data = {"tr": syn, "close": real["close"][tickers], "rf": real["rf"]}
    data |= base.derive(syn, real["rf"])
    ext = panel.inputs(data)
    p0 = panel.assemble(data, ext, classes)
    n_items = len(items_of(p0))
    # (1)
    d1 = differences(
        world_built(data, ext, classes, _AllPlus()), p0, rtol=1e-9, atol=1e-12
    )
    assert not d1, d1
    print(
        f"(1) identity world = panel.build on the same prices: {n_items} items within 1e-9",
        flush=True,
    )
    # (2)
    seed = [walk.SEED, SEED_TAG, 10_001]
    w2 = world_built(data, ext, classes, np.random.default_rng(seed))
    flipped = flip_world(data["tr"], np.random.default_rng(seed))
    wd = {**data, "tr": flipped, **base.derive(flipped, data["rf"])}
    ext_w = panel.inputs(wd)
    assert same_inputs(ext_w, ext), "the outside inputs read the price values"
    direct = panel.assemble(wd, ext_w, classes)
    d2 = differences(w2, direct)
    assert not d2, d2
    print(
        f"(2) flip world = panel.build on the flipped prices, bit for bit ({n_items} items; outside inputs "
        "loaded again on the flipped prices: equal)",
        flush=True,
    )
    # (3)
    i2, i0 = items_of(w2), items_of(p0)

    def equal(name: str) -> bool:
        x, y = i2[name], i0[name]
        return x.index.equals(y.index) and np.array_equal(
            x.to_numpy(np.float64), y.to_numpy(np.float64), equal_nan=True
        )

    kept = [f"market:{c}" for c in p0["market"] if c not in PRICE_MARKET]
    kept += [n for n in i0 if n.startswith("own:class_")] + ["data:close", "data:rf"]
    assert all(equal(n) for n in kept), [n for n in kept if not equal(n)]
    same = sorted(n for n in i0 if n not in kept and equal(n))
    must = [
        "data:tr",
        "data:excess",
        "data:sigma",
        *(f"own:{m}" for m in panel.MOMENTUM),
    ]
    must += [f"market:{c}" for c in PRICE_MARKET]
    assert not set(must) & set(same), sorted(set(must) & set(same))
    print(
        f"(3) unchanged in the world, as they should be: {len(kept)} items from outside the prices; recomputed: "
        f"{n_items - len(kept)}, of which unchanged by the flip: {same or 'none'}",
        flush=True,
    )
    # (4)
    for label in base.LABELS:
        e0 = base.events(p0["data"], label, classes)
        e2 = base.events(w2["data"], label, classes)
        assert e2.equals(base.events(direct["data"], label, classes)), label
        assert np.array_equal(
            e2[["p0", "col"]].to_numpy(), e0[["p0", "col"]].to_numpy()
        ), label
        f2, fd = frames_of(w2, e2), frames_of(
            direct, base.events(direct["data"], label, classes)
        )
        assert all(f2[k].equals(fd[k]) for k in f2), label
        moved = float((e2["y"].to_numpy() != e0["y"].to_numpy()).mean())
        print(
            f"(4) {label}: {len(e2):,} events, the same as the data's; labels changed on {moved:.1%}",
            flush=True,
        )
    # (5) and (6)
    cal = data["tr"].index
    first = cal[-1].year - 2
    stores = {}
    for label in base.LABELS:
        ev = base.events(p0["data"], label, classes)
        frames = frames_of(p0, ev)
        stores[label] = store_of(fit_by_year(frames, ev, cal, first), frames)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        save_models(tmp / "models.pkl", stores)
        back = load_models(tmp / "models.pkl")
        w1 = world_built(data, ext, classes, _AllPlus())
        for label, store in back.items():
            e0, e1 = (base.events(b["data"], label, classes) for b in (p0, w1))
            s0 = score_by_year(
                store["models"], aligned(frames_of(p0, e0), like_of(store)), e0
            )
            s1 = score_by_year(
                store["models"], aligned(frames_of(w1, e1), like_of(store)), e1
            )
            for kind in s0:
                gap = abs(auc(e0, s0[kind], first) - auc(e1, s1[kind], first))
                assert gap < 1e-9, (label, kind, gap)
        print(
            "(5) the store scores the identity world as the data (AUC within ETF x year, |difference| < 1e-9)",
            flush=True,
        )
        prepare(data, ext, classes, back, tmp / "state.pkl")
        decision = run_reference(
            tmp / "state.pkl", tmp / "worlds.csv", int(workers), cap=12
        )
        rows = pd.read_csv(tmp / "worlds.csv")
        assert (
            len(rows) == decision["n"] * 4
            and not rows.duplicated(["world", "label", "model"]).any()
        )
        assert decision["n"] == world_count(decision["s10"], 12)
        print(
            f"(6) runner: {decision['n']} worlds x 2 labels x 2 models, the count rule as written:",
            decision,
            flush=True,
        )
        print(reference_summary(tmp / "worlds.csv").round(4).to_string(index=False))
    print("world_check ok")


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
    # the count rule's numbers as plan s.12 BC writes them
    assert abs(SD_UP - 1.2934) < 1e-4
    assert world_count(0.021) == 114 and world_count(0.024) == 149
    assert world_count(0.001) == FIRST_WORLDS and world_count(0.0315) == WORLD_CAP
    summary = pd.DataFrame(
        {
            "label": ["cash"],
            "model": ["hgb"],
            "worlds": [100],
            "mean": [0.53],
            "sd": [0.02],
        }
    )
    real = pd.DataFrame(
        {"label": ["cash"], "model": ["hgb"], "auc_within_year": [0.56]}
    )
    t = against(real, summary)
    assert np.isclose(t["d"].iloc[0], 0.03) and np.isclose(t["d_over_sd"].iloc[0], 1.5)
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
    commands = {
        "selftest": selftest,
        "same_panel": same_panel,
        "world_check": world_check,
        "reference": reference,
        "smoke": smoke,
        "timing": timing,
    }
    commands[sys.argv[1]](*sys.argv[2:])
