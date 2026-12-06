# 2026-12-05: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74, DX82).
# 2026-12-06: after the queue ended, b5_summary lists the 20 shuffled-label values beside each band (lead 07:50).
"""The negative control, third design (owner DX82, plan.md s.12 AL).

AUC within ETF and test year; model one without etf_effect and its flag; the 60 bootstrap shuffles of s.12 AA.
Before it runs, two checks on the real events: the etf_effect path (each value equals one built directly from
the labels that ended before its date; changing labels that end at or after t leaves every value up to t
unchanged), and the yearly base-rate predictor, which must read 0.5 under the new statistic on the same shuffles.
Reference only, no line: the full model on the first 20 shuffles, and B5 (permutation importance of every real
feature, by family and by feature) on the same 20. Only shuffled labels are scored.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_dx82.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_dx82.py effect <cache.pkl>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_dx82.py baserate <cache.pkl>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_dx82.py timing <cache.pkl>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_dx82.py queue <cache.pkl> [workers] [yes|no: B5 too]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_dx82.py summary
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_dx82.py b5_summary
"""

from __future__ import annotations

import json
import pickle
import subprocess
import sys
import time

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import diag_negative as diag
import eda_a4
import features_c
import features_d
import loader
import model
import negative_boot as boot
import numpy as np
import pandas as pd
import panel
import reads
import walk
from sklearn.metrics import f1_score, roc_auc_score

DRAWS = boot.DRAWS  # 60, the shuffles of s.12 AA
REF_DRAWS = 20  # the full model and B5 run on the first 20
B5_TAG = 50  # seed tag of B5's permutations
CHECK_TAG = 82  # seed tag of the etf_effect checks
RANDOM_CUTS = 20
SAMPLE_ROWS = 200
DATA = base.HERE / "data"
ROWS = DATA / "controls_dx82.csv"
SUMMARY = DATA / "controls_dx82_summary.csv"
BASE_ROWS = DATA / "controls_dx82_baserate.csv"
EFFECT = DATA / "checks_effect.json"
TIMING = DATA / "controls_dx82_timing.json"
B5_ROWS = DATA / "controls_b5.csv"
B5_SUMMARY = DATA / "controls_b5_summary.csv"
CHAIN = "run_controls.py|controls.py insample"  # jobs this one queues behind
M2_SUMMARY = "controls_planted_m2_summary.csv"  # the chain's last stopping lines (run_controls.py)


def within_etf_year_auc(
    col: np.ndarray, year: np.ndarray, y: np.ndarray, score: np.ndarray, w: np.ndarray
) -> tuple:
    """One stratum = one ETF's +1 and -1 events in one test year; the AUC of ``score`` between them, weighted
    by uniqueness; the mean over strata weighted by the uniqueness of their +1 and -1 events. A stratum lacking
    either sign is skipped. Returns (AUC, strata used, strata skipped)."""
    values, sizes, skipped = [], [], 0
    for idx in pd.Series(np.arange(len(col))).groupby([col, year]).indices.values():
        idx = idx[y[idx] != 0]
        up = y[idx] == 1
        if not (up.any() and (~up).any()):
            skipped += 1
            continue
        values.append(roc_auc_score(up, score[idx], sample_weight=w[idx]))
        sizes.append(w[idx].sum())
    return float(np.average(values, weights=sizes)), len(values), skipped


# --- the etf_effect path (plan.md s.12 AL item 3) ---


def slow_effect(ev: pd.DataFrame, tr: pd.DataFrame, classes: dict, rows) -> np.ndarray:
    """etf_effect at ``rows``, built directly from the labels with p1 < row, one row at a time."""
    col, p1 = ev["col"].to_numpy(), ev["p1"].to_numpy()
    u, y = ev["uniq"].to_numpy(), ev["y"].to_numpy()
    k = tr.shape[1]
    groups = [tr.columns.get_indexer(g) for g in features_c.by_class(tr, classes)]
    out = np.full((len(rows), k), np.nan)
    for i, s in enumerate(rows):
        m = p1 < s
        den = np.bincount(col[m], u[m], k)
        num = np.bincount(col[m], u[m] * y[m], k)
        raw = np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)
        weight = den / (den + features_d.K_LABELS)
        for g in groups:
            mean = pd.Series(raw[g]).mean()
            out[i, g] = weight[g] * np.nan_to_num(raw[g]) + (1 - weight[g]) * mean
    return np.where(tr.notna().to_numpy()[rows], out, np.nan)


def check_effect(ev: pd.DataFrame, tr: pd.DataFrame, classes: dict, fn, rng) -> dict:
    """``fn(ev)`` -> the effect panel. Passes when it equals the slow build on sampled dates and when changing
    every label that ends at or after t leaves all values up to t as they were."""
    eff = fn(ev).to_numpy()
    n = len(tr)
    rows = np.sort(rng.choice(np.arange(1, n), min(SAMPLE_ROWS, n - 1), replace=False))
    slow = slow_effect(ev, tr, classes, rows)
    same_nan = bool(np.array_equal(np.isnan(eff[rows]), np.isnan(slow)))
    close = same_nan and bool(
        np.allclose(eff[rows], slow, rtol=1e-10, atol=1e-12, equal_nan=True)
    )
    gap = np.abs(eff[rows] - slow)
    years = range(max(items.FIRST_OOS, tr.index[0].year + 1), tr.index[-1].year + 1)
    cuts = [walk.year_start(tr.index, y) for y in years]
    cuts += sorted(
        rng.choice(np.arange(n // 10, n - 1), RANDOM_CUTS, replace=False).tolist()
    )
    tamper = []
    for t in cuts:
        later = ev["p1"].to_numpy() >= t
        redrawn = rng.choice(np.array([-1, 0, 1]), len(ev))
        new = fn(ev.assign(y=np.where(later, redrawn, ev["y"].to_numpy()))).to_numpy()
        tamper.append(
            {
                "t": str(tr.index[t].date()),
                "labels_redrawn": int(later.sum()),
                "kept_up_to_t": bool(
                    np.array_equal(new[: t + 1], eff[: t + 1], equal_nan=True)
                ),
                "moved_after_t": bool(
                    not np.array_equal(new[t + 1 :], eff[t + 1 :], equal_nan=True)
                ),
            }
        )
    return {
        "sampled_dates": len(rows),
        "slow_build_matches": close,
        "max_abs_gap": float(np.nanmax(gap)) if np.isfinite(gap).any() else 0.0,
        "cuts": len(tamper),
        "cuts_kept": sum(x["kept_up_to_t"] for x in tamper),
        "cuts_moved_after": sum(x["moved_after_t"] for x in tamper),
        "tamper": tamper,
        "pass": close and all(x["kept_up_to_t"] for x in tamper),
    }


def effect(path: str) -> None:
    built = _load(path)
    data, classes = built["data"], built["classes"]
    tr = data["tr"]
    out = {}
    for label in base.LABELS:
        ev = base.events(data, label, classes)
        rng = np.random.default_rng([walk.SEED, CHECK_TAG, base.LABELS.index(label)])
        out[label] = check_effect(
            ev, tr, classes, lambda e: features_d.etf_effect(e, tr, classes), rng
        )
        r = out[label]
        print(label, {k: r[k] for k in r if k != "tamper"}, flush=True)
    EFFECT.write_text(json.dumps(out, indent=1) + "\n")
    if not all(out[label]["pass"] for label in base.LABELS):
        sys.exit("stop: the etf_effect check failed (plan.md s.12 AL)")


# --- the base-rate predictor under the new statistic ---


def baserate(path: str) -> None:
    built = _load(path)
    cal = built["data"]["tr"].index
    rows = []
    for label in base.LABELS:
        real = base.events(built["data"], label, built["classes"])
        for draw in range(DRAWS):
            ev = boot.shuffle(real, len(cal), label, draw)
            s = diag.base_rate(ev, cal, items.FIRST_OOS)
            test = np.isfinite(s)
            col, y, w = (ev[c].to_numpy()[test] for c in ("col", "y", "uniq"))
            year = ev["t0"].dt.year.to_numpy()[test]
            auc, used, skipped = within_etf_year_auc(col, year, y, s[test], w)
            rows.append(
                {
                    "label": label,
                    "draw": draw,
                    "events": len(ev),
                    "auc_within_year": auc,
                    "strata_used": used,
                    "strata_skipped": skipped,
                }
            )
            print(label, draw, auc, used, skipped, flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(BASE_ROWS, index=False, float_format="%.12g")
    print(out.groupby("label")["auc_within_year"].agg(["mean", "min", "max", "size"]))
    if not baserate_passed():
        sys.exit("stop: the base-rate predictor does not read 0.5 (plan.md s.12 AL)")


def baserate_passed() -> bool:
    if not BASE_ROWS.exists():
        return False
    b = loader.results(BASE_ROWS.name)
    return len(b) == DRAWS * len(base.LABELS) and bool(
        ((b["auc_within_year"] - 0.5).abs() < 1e-12).all()
    )


def checks_passed() -> bool:
    if not EFFECT.exists():
        return False
    e = json.loads(EFFECT.read_text())
    return (
        all(e.get(label, {}).get("pass") for label in base.LABELS) and baserate_passed()
    )


# --- the control ---


def control_frames(trees: pd.DataFrame, linear: pd.DataFrame, full: bool) -> dict:
    """Model one's inputs; without etf_effect and its flag unless ``full``."""
    if full:
        return {"logistic": linear, "hgb": trees}
    out = {
        "logistic": linear.drop(columns=panel.related(list(linear), [panel.EFFECT])),
        "hgb": trees.drop(columns=[panel.EFFECT]),
    }
    assert not [c for f in out.values() for c in f if panel.EFFECT in c]
    return out


def score_rows(built, real, ev, probs: dict, label: str, draw: int, kind: str) -> list:
    rows = []
    year_all = ev["t0"].dt.year.to_numpy()
    for name, p in probs.items():
        s = p[:, 2] - p[:, 0]
        test = np.isfinite(s)
        col, y, w = (ev[c].to_numpy()[test] for c in ("col", "y", "uniq"))
        within_year, used, skipped = within_etf_year_auc(
            col, year_all[test], y, s[test], w
        )
        within, _, _ = items.within_etf_auc(col, y, s[test], w)
        signed = y != 0
        pooled = roc_auc_score(y[signed] == 1, s[test][signed], sample_weight=w[signed])
        guess = np.array(model.CLASSES)[p[test].argmax(axis=1)]
        oos = ev[test][["p0", "col"]].assign(side=np.sign(s[test]))
        signals = oos.merge(real[["p0", "col", "p1"]], on=["p0", "col"], how="inner")
        rows.append(
            {
                "label": label,
                "draw": draw,
                "set": kind,  # control (the line) or full (reference, no line)
                "model": name,
                "auc_within_year": within_year,
                "auc_within": within,  # the old pooled-years statistic, no line
                "auc_pooled": float(pooled),  # no line
                "f1_macro": f1_score(
                    y,
                    guess,
                    labels=list(model.CLASSES),
                    average="macro",
                    sample_weight=w,
                    zero_division=0,
                ),
                "strata_used": used,
                "strata_skipped": skipped,
                "events": len(ev),
                "timing_sharpe": items.timing_sharpe(built, signals),
            }
        )
    return rows


def one(draw: int) -> list:
    """One shuffle: the control, and on the first REF_DRAWS also the full model (a worker of items._run)."""
    built, real, label = (
        items._STATE["built"],
        items._STATE["ev"],
        items._STATE["label"],
    )
    cal = built["data"]["tr"].index
    ev = boot.shuffle(real, len(cal), label, draw)
    trees, linear = panel.matrices(built, ev)
    rows = []
    for full in (False, True) if draw < REF_DRAWS else (False,):
        frames = control_frames(trees, linear, full)
        probs = items.walk_forward(frames, ev, cal, items._STATE["first"])
        rows += score_rows(
            built, real, ev, probs, label, draw, "full" if full else "control"
        )
    return rows


def _done(path, keys) -> set:
    if not path.exists():
        return set()
    return {
        tuple(r)
        for r in loader.results(path.name)[keys].drop_duplicates().to_numpy().tolist()
    }


def control(path: str, label: str, workers: str = "6") -> None:
    if not checks_passed():
        sys.exit(
            "refused: the etf_effect and base-rate checks have not passed (plan.md s.12 AL)"
        )
    done = _done(ROWS, ["label", "draw"])
    tasks = [d for d in range(DRAWS) if (label, d) not in done]
    items._run(one, tasks, ROWS, path, label, workers)


def summary() -> dict:
    """Per label and model: the line on the control rows; the reference rows with no line. Returns
    label -> pass, for labels whose control has all draws."""
    r = loader.results(ROWS.name)
    b = loader.results(BASE_ROWS.name)
    both = r.merge(b, on=["label", "draw"], suffixes=("", "_base"))
    assert len(both) == len(r)
    for c in ("events", "strata_used", "strata_skipped"):
        assert (
            both[c] == both[c + "_base"]
        ).all(), c  # the same shuffles as the base-rate check
    rows = []
    for (label, kind, name), g in r.groupby(["label", "set", "model"]):
        a, t = boot.stats(g["auc_within_year"]), boot.stats(g["timing_sharpe"])
        rows.append(
            {
                "label": label,
                "set": kind,
                "model": name,
                "auc_within_year": a["mean"],
                "auc_within_year_sd": a["sd"],
                "auc_within_year_se": a["se"],
                "auc_within_year_min": a["min"],
                "auc_within_year_max": a["max"],
                "below_half": int((g["auc_within_year"] < 0.5).sum()),
                "auc_within": g["auc_within"].mean(),
                "auc_pooled": g["auc_pooled"].mean(),
                "f1_macro": g["f1_macro"].mean(),
                "f1_macro_sd": g["f1_macro"].std(),
                "timing_sharpe": t["mean"],
                "timing_sharpe_sd": t["sd"],
                "timing_sharpe_se": t["se"],
                "strata_used_min": g["strata_used"].min(),
                "strata_skipped_max": g["strata_skipped"].max(),
                "draws": len(g),
            }
        )
    out = pd.DataFrame(rows)
    line = out["set"] == "control"
    out["pass"] = ""
    out.loc[line, "pass"] = (
        (out.loc[line, "draws"] == DRAWS)
        & out.loc[line, "auc_within_year"].between(*items.AUC_BAND)
        & (out.loc[line, "timing_sharpe"].abs() <= items.MAX_TIMING)
    ).map({True: "pass", False: "FAIL"})
    out.to_csv(SUMMARY, index=False, float_format="%.4g")
    print(out.to_string(index=False))
    status = {}
    for label, g in out[line].groupby("label"):
        if (g["draws"] == DRAWS).all() and len(g) == len(walk.MODELS):
            status[label] = bool((g["pass"] == "pass").all())
    return status


# --- B5: the noise band of importance (plan.md s.12 AI, AL item 4) ---


def model_families() -> dict:
    fam = {
        f: k
        for k, names in eda_a4.FAMILIES.items()
        for f in names
        if not f.startswith(panel.EFFECT)
    }
    fam[panel.EFFECT] = "H"
    return fam


def groups(frames: dict) -> dict:
    """name -> model -> columns: each family, then each feature. Every logistic column sits in one family."""
    linear, trees = list(frames["logistic"]), list(frames["hgb"])
    fam = model_families()
    of = {n: fam.get(n) or ("F" if n.startswith("class_") else None) for n in trees}
    assert all(of.values()), [n for n, f in of.items() if f is None]
    out = {}
    for k in sorted(set(of.values())):
        names = [n for n in trees if of[n] == k]
        lin = panel.related(linear, names)
        if k == "F":
            lin += [c for c in linear if c.startswith("class_") and "_x_" in c]
        out[f"family:{k}"] = {"logistic": lin, "hgb": names}
    placed = [c for g, m in out.items() for c in m["logistic"]]
    assert sorted(placed) == sorted(linear), set(linear) ^ set(placed)
    for n in trees:
        out[f"feature:{n}"] = {"logistic": panel.related(linear, [n]), "hgb": [n]}
    return out


def b5_one(draw: int) -> list:
    built, real, label = (
        items._STATE["built"],
        items._STATE["ev"],
        items._STATE["label"],
    )
    cal = built["data"]["tr"].index
    ev = boot.shuffle(real, len(cal), label, draw)
    trees, linear = panel.matrices(built, ev)
    frames = {"logistic": linear, "hgb": trees}
    seed = [walk.SEED, base.LABELS.index(label), B5_TAG, draw]
    rows = model.importance(frames, ev, reads.folds(ev, cal), groups(frames), {}, seed)
    return [{"label": label, "draw": draw, **r} for r in rows]


def b5(path: str, label: str, workers: str = "6") -> None:
    status = summary()
    if not all(status.get(lb) for lb in base.LABELS):
        sys.exit(
            "refused: B5 runs only after the control passes under both labels (plan.md s.12 AL)"
        )
    done = _done(B5_ROWS, ["label", "draw"])
    tasks = [d for d in range(REF_DRAWS) if (label, d) not in done]
    items._run(b5_one, tasks, B5_ROWS, path, label, workers)


def b5_summary() -> None:
    """The noise band per label, model and group (median, 95% quantile, max, draws whose interval sits above 0),
    with the 20 shuffled-label values themselves beside it in draw order (``draw_00`` ...; lead 2026-12-06 07:50).
    """
    r = loader.results(B5_ROWS.name)
    keys = ["label", "model", "group"]
    out = (
        r.groupby(keys)
        .agg(
            draws=("value", "size"),
            median=("value", "median"),
            q95=("value", lambda v: float(np.quantile(v, 0.95))),
            max=("value", "max"),
            lo_above_0=("lo", lambda v: int((v > 0).sum())),
        )
        .reset_index()
    )
    # unstack raises on a repeated draw
    raw = r.set_index([*keys, "draw"])["value"].unstack("draw")
    assert np.allclose(raw.median(axis=1), out.set_index(keys)["median"].loc[raw.index])
    raw.columns = [f"draw_{d:02d}" for d in raw.columns]
    out = out.merge(raw.reset_index(), on=keys, how="left", validate="one_to_one")
    out.to_csv(B5_SUMMARY, index=False, float_format="%.4g")
    band = [*keys, "draws", "median", "q95", "max", "lo_above_0"]
    print(out[band].to_string(index=False))


# --- running it ---


def timing(path: str) -> None:
    """One control draw (with its reference) and one B5 draw, single process, on L-cash draw 0. The control
    rows are kept (the checks have passed); the B5 rows are not, since B5 waits for the control.
    """
    if not checks_passed():
        sys.exit(
            "refused: the etf_effect and base-rate checks have not passed (plan.md s.12 AL)"
        )
    items._init(path, "cash", items.FIRST_OOS)
    took = {}
    if ("cash", 0) not in _done(ROWS, ["label", "draw"]):
        start = time.time()
        rows = one(0)
        took["control_and_full_draw_s"] = round(time.time() - start, 1)
        pd.DataFrame(rows).to_csv(
            ROWS, mode="a", header=not ROWS.exists(), index=False, float_format="%.8g"
        )
    start = time.time()
    b5_one(0)
    took["b5_draw_s"] = round(time.time() - start, 1)
    TIMING.write_text(json.dumps(took, indent=1) + "\n")
    print(took)


def chain_ok(r: pd.DataFrame) -> bool:
    """Model two's stopping lines pass under both labels: the two IC 0 lines and the per-ETF line, three rows
    a label (the rule of ``run_controls.planted_ok``; a missed date-level line is "below detection").
    """
    for label in base.LABELS:
        x = r[r["label"] == label]
        must = x[(x["ic"] == 0) | ((x["kind"] == "etf") & (x["ic"] > 0))]
        if len(must) != 3 or not must["pass"].all():
            return False
    return True


def chain_passed() -> bool:
    return (DATA / M2_SUMMARY).exists() and chain_ok(loader.results(M2_SUMMARY))


def queue(path: str, workers: str = "6", with_b5: str = "yes") -> None:
    """After the step 8 chain, and only if it ended with model two's lines passing: L-cash, then L-drift only
    if every L-cash row passed, then B5 unless ``with_b5`` is "no". A failed row anywhere stops the queue
    (lead 2026-12-05 23:12 SGT; plan.md s.12 AQ).
    """
    while subprocess.run(["pgrep", "-f", CHAIN], capture_output=True).returncode == 0:
        time.sleep(60)
    if not chain_passed():
        sys.exit(
            "stop: the step 8 chain did not end with model two's lines passing (plan.md s.12 AQ)"
        )
    for label in base.LABELS:
        control(path, label, workers)
        if not summary().get(label):
            sys.exit(
                f"stop: a row of the negative control failed under {label} (plan.md s.12 AL)"
            )
    if with_b5 != "yes":
        return
    for label in base.LABELS:
        b5(path, label, workers)
    b5_summary()


def _load(path: str) -> dict:
    with open(path, "rb") as f:
        return pickle.load(f)


def selftest() -> None:
    """Made-up data: the new statistic on hand cases; the base-rate predictor reads 0.5 under it; the effect
    checks pass on the real code and catch a planted leak; the control model holds no etf_effect; one draw of
    the control and of B5 runs."""
    rng = np.random.default_rng(0)
    col, year = rng.integers(0, 5, 4000), rng.integers(2006, 2010, 4000)
    y, w = rng.choice([-1, 0, 1], 4000), rng.random(4000) + 0.5
    flat = (col * 10 + year).astype(float)  # constant inside each stratum
    assert within_etf_year_auc(col, year, y, flat, w)[0] == 0.5
    assert abs(within_etf_year_auc(col, year, y, y.astype(float), w)[0] - 1) < 1e-12
    y2 = np.where(col == 0, 1, y)  # ETF 0 has no -1: its 4 strata are skipped
    assert within_etf_year_auc(col, year, y2, flat, w)[2] == 4

    n = len(base.LABELS)
    lines = pd.DataFrame(
        {
            "label": np.repeat(base.LABELS, 4),
            "kind": ["date", "etf", "etf", "date"] * n,
            "ic": [0, 0, 0.05, 0.10] * n,
            "pass": [True, True, True, False] * n,
        }
    )
    assert chain_ok(lines)  # a missed date-level IC 0.10 line does not stop the queue
    assert not chain_ok(lines.assign(**{"pass": [True, False, True, True] * n}))
    assert not chain_ok(
        lines[lines["label"] == base.LABELS[0]]
    )  # the second label never ran

    built = items.made_up_built()
    data, classes = built["data"], built["classes"]
    tr, cal = data["tr"], data["tr"].index
    first = cal[-1].year - 1
    real = base.events(data, "drift", classes)
    ev = boot.shuffle(real, len(cal), "drift", 0)
    s = diag.base_rate(ev, cal, first)
    test = np.isfinite(s)
    got = within_etf_year_auc(
        ev["col"].to_numpy()[test],
        ev["t0"].dt.year.to_numpy()[test],
        ev["y"].to_numpy()[test],
        s[test],
        ev["uniq"].to_numpy()[test],
    )
    assert got[0] == 0.5 and got[1] > 0, got

    check = np.random.default_rng(1)
    good = check_effect(
        real, tr, classes, lambda e: features_d.etf_effect(e, tr, classes), check
    )
    assert good["pass"] and good["cuts_moved_after"] > 0, {
        k: good[k] for k in good if k != "tamper"
    }
    leak = check_effect(
        real,
        tr,
        classes,
        lambda e: features_d.etf_effect(e.assign(p1=e["p1"] - 3), tr, classes),
        check,
    )
    assert (
        not leak["slow_build_matches"] and leak["cuts_kept"] < leak["cuts"]
    ), "a 3-session leak went unseen"

    trees, linear = panel.matrices(built, ev)
    small = control_frames(trees, linear, False)
    assert panel.EFFECT in trees and not [
        c for f in small.values() for c in f if "effect" in c
    ]
    renamed = {
        "logistic": linear.rename(columns={"m1": "ln_vix", "m2": "curve", "m3": "baa"}),
        "hgb": trees.rename(columns={"m1": "ln_vix", "m2": "curve", "m3": "baa"}),
    }
    g = groups(renamed)
    assert (
        panel.EFFECT in g["family:H"]["hgb"] and "vol_mean" in g["family:H"]["hgb"]
    ), g["family:H"]

    items._STATE.update(built=built, ev=real, label="drift", first=first)
    rows = one(0)
    assert {r["set"] for r in rows} == {"control", "full"} and len(rows) == 4, rows
    for r in rows:
        assert 0 < r["auc_within_year"] < 1 and r["strata_used"] > 0, r
    print(
        "selftest ok",
        [(r["set"], r["model"], round(r["auc_within_year"], 3)) for r in rows],
    )
    print({k: good[k] for k in good if k != "tamper"})
    print({k: leak[k] for k in leak if k != "tamper"})


if __name__ == "__main__":
    commands = {
        "selftest": selftest,
        "effect": effect,
        "baserate": baserate,
        "timing": timing,
        "queue": queue,
        "summary": summary,
        "b5_summary": b5_summary,
    }
    out = commands[sys.argv[1]](*sys.argv[2:])
    if sys.argv[1] == "summary" and not all(out.get(lb, False) for lb in base.LABELS):
        sys.exit(1)
