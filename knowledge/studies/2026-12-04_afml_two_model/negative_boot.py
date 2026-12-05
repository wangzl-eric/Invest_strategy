# 2026-12-05: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""The negative control, second design (plan.md s.12 AA, owner-approved): 21-session label blocks drawn with
replacement, 60 new draws per label. The base-rate predictor checks the instrument first, on the same draws;
the negative control runs only if that check passes. The 20 draws of the first design are not reused.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_boot.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_boot.py predict [worlds]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_boot.py instrument <cache.pkl>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_boot.py negative <cache.pkl> [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_boot.py queue <cache.pkl> [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_boot.py summary
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/negative_boot.py options [worlds]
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
import loader
import numpy as np
import pandas as pd
import walk

DRAWS = 60
TAG = 30  # seed tag of this design; the first design used 20
BAND = (
    0.495,
    0.505,
)  # the instrument: the base-rate predictor's mean within-ETF AUC, each label
DATA = base.HERE / "data"
BASE_ROWS = DATA / "controls_negative_boot_baserate.csv"
BASE_SUMMARY = DATA / "controls_negative_boot_baserate_summary.csv"
ROWS = DATA / "controls_negative_boot.csv"
SUMMARY = DATA / "controls_negative_boot_summary.csv"
PREDICT = DATA / "controls_negative_boot_predict.csv"


def shuffle(real: pd.DataFrame, n_days: int, label: str, draw: int) -> pd.DataFrame:
    rng = np.random.default_rng([walk.SEED, base.LABELS.index(label), TAG, draw])
    return items.shuffle_blocks(real, n_days, rng, replace=True)


def stats(x: pd.Series) -> dict:
    sd = x.std()
    return {
        "mean": x.mean(),
        "sd": sd,
        "se": sd / np.sqrt(len(x)),
        "min": x.min(),
        "max": x.max(),
    }


def instrument(path: str) -> None:
    """The base-rate predictor on the 60 shuffles of each label; stops unless both means sit in BAND."""
    with open(path, "rb") as f:
        built = pickle.load(f)
    cal = built["data"]["tr"].index
    rows = []
    for label in base.LABELS:
        real = base.events(built["data"], label, built["classes"])
        for draw in range(DRAWS):
            ev = shuffle(real, len(cal), label, draw)
            rows.append(
                {
                    "label": label,
                    "draw": draw,
                    "events": len(ev),
                    **diag.measure(ev, real, cal, items.FIRST_OOS),
                }
            )
            print(label, draw, round(rows[-1]["auc_within"], 4), flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(BASE_ROWS, index=False, float_format="%.8g")
    summary = pd.DataFrame(
        [
            {
                "label": label,
                **stats(g["auc_within"]),
                "below_half": int((g["auc_within"] < 0.5).sum()),
                "events_kept": g["events_kept"].mean(),
                "share_change_mean": g["share_change_mean"].mean(),
                "draws": len(g),
            }
            for label, g in out.groupby("label")
        ]
    )
    summary["pass"] = (summary["draws"] == DRAWS) & summary["mean"].between(*BAND)
    summary.to_csv(BASE_SUMMARY, index=False, float_format="%.4g")
    print(summary.to_string(index=False))
    if len(summary) != len(base.LABELS) or not summary["pass"].all():
        sys.exit("stop: the instrument check failed (plan.md s.12 AA)")


def instrument_passed() -> bool:
    if not BASE_SUMMARY.exists():
        return False
    s = loader.results(BASE_SUMMARY.name)
    return len(s) == len(base.LABELS) and bool(s["pass"].all())


def one(draw: int) -> list:
    """One draw of the negative control on this design's shuffle (a worker of ``items._run``)."""
    built, real, label = (
        items._STATE["built"],
        items._STATE["ev"],
        items._STATE["label"],
    )
    ev = shuffle(real, len(built["data"]["tr"].index), label, draw)
    return [{**r, "events": len(ev)} for r in items.score_negative(ev, draw)]


def negative(path: str, workers: str = "4") -> None:
    if not instrument_passed():
        sys.exit("refused: the instrument check has not passed (plan.md s.12 AA)")
    for label in base.LABELS:
        done = set()
        if ROWS.exists():
            done = {
                tuple(r)
                for r in loader.results(ROWS.name)[["label", "draw"]]
                .to_numpy()
                .tolist()
            }
        tasks = [d for d in range(DRAWS) if (label, d) not in done]
        items._run(one, tasks, ROWS, path, label, workers)
    summary()


def queue(path: str, workers: str = "5") -> None:
    """Run the negative control once the controls chain already running has ended (plan.md s.12 AA)."""
    while (
        subprocess.run(
            ["pgrep", "-f", "run_controls.py"], capture_output=True
        ).returncode
        == 0
    ):
        time.sleep(60)
    negative(path, workers)


def summary() -> None:
    r = loader.results(ROWS.name)
    b = loader.results(BASE_ROWS.name)
    # the same shuffles as the instrument check
    both = r.merge(
        b[["label", "draw", "events", "etfs_used", "etfs_skipped"]],
        on=["label", "draw"],
        suffixes=("", "_base"),
    )
    assert len(both) == len(r)
    for c in ("events", "etfs_used", "etfs_skipped"):
        assert (both[c] == both[c + "_base"]).all(), c
    rows = []
    for (label, model), g in r.groupby(["label", "model"]):
        a, t = stats(g["auc_within"]), stats(g["timing_sharpe"])
        rows.append(
            {
                "label": label,
                "model": model,
                "auc_within": a["mean"],  # the line applies to this one
                "auc_within_sd": a["sd"],
                "auc_within_se": a["se"],
                "auc_pooled": g["auc_pooled"].mean(),  # reported, no line
                "auc_pooled_sd": g["auc_pooled"].std(),
                "timing_sharpe": t["mean"],
                "timing_sharpe_sd": t["sd"],
                "timing_sharpe_se": t["se"],
                "etfs_used_min": g["etfs_used"].min(),
                "etfs_skipped_max": g["etfs_skipped"].max(),
                "draws": len(g),
            }
        )
    out = pd.DataFrame(rows)
    out["pass"] = (
        (out["draws"] == DRAWS)
        & out["auc_within"].between(*items.AUC_BAND)
        & (out["timing_sharpe"].abs() <= items.MAX_TIMING)
    )
    out.to_csv(SUMMARY, index=False, float_format="%.4g")
    print(out.to_string(index=False))
    if len(out) != 2 * len(base.LABELS) or not out["pass"].all():
        sys.exit("stop: the negative control failed (plan.md s.12 AA)")


# A synthetic prediction, written before the instrument check ran (plan.md s.12 AB). No data is read: only
# the presence counts already in data/sample_count.json, for the year each ETF's events start.
SIM_FIRST, SIM_LAST = 1993, 2021  # years of the panel calendar
PER_YEAR, PER_BLOCK, SIM_EMBARGO = (
    12,
    15,
    2,
)  # blocks a year; +1/-1 events a block; blocks left out


def first_years() -> np.ndarray:
    counts = json.loads((DATA / "sample_count.json").read_text())
    have = {
        int(y): round(v / base.YEAR)
        for y, v in counts["etf_days_by_year"].items()
        if int(y) < 2006
    }
    have |= {int(y): v for y, v in counts["etfs_first_session_by_year"].items()}
    out, before = [], 0
    for year in sorted(have):
        out += [year] * max(have[year] - before, 0)
        before = max(before, have[year])
    assert len(out) == counts["etfs"]
    return np.array(out)


def simulate(first: np.ndarray, a: float, design: str, spread: float, rng) -> float:
    """One synthetic world and one shuffle of it: the base-rate predictor's within-ETF AUC.

    Each ETF has PER_BLOCK labelled events per 21-session block from its first year; a block's up share is
    Beta(a p, a (1 - p)) with p the ETF's own rate, so two labels of one block correlate 1 / (a + 1).
    Blocks are permuted (first design) or drawn with replacement (second), the same for every ETF; a block
    whose source predates the ETF has no events. Scores and the AUC follow diag_negative and s.12 U.
    """
    k, n_blocks = len(first), (SIM_LAST - SIM_FIRST + 1) * PER_YEAR
    p = 0.5 + spread * (rng.random(k) - 0.5)
    up, n = np.zeros((k, n_blocks)), np.zeros((k, n_blocks))
    for i, f in enumerate((first - SIM_FIRST) * PER_YEAR):
        share = rng.beta(a * p[i], a * (1 - p[i]), n_blocks - f)
        up[i, f:], n[i, f:] = rng.binomial(PER_BLOCK, share), PER_BLOCK
    source = (
        rng.permutation(n_blocks)
        if design == "permute"
        else rng.integers(0, n_blocks, n_blocks)
    )
    keep = n[:, source] > 0
    up, n = np.where(keep, up[:, source], 0.0), np.where(keep, n[:, source], 0.0)
    years = range(items.FIRST_OOS, SIM_LAST + 1)
    score, ups, downs = (np.zeros((k, len(years))) for _ in range(3))
    for t, year in enumerate(years):
        start = (year - SIM_FIRST) * PER_YEAR
        u, m = up[:, : start - SIM_EMBARGO].sum(axis=1), n[
            :, : start - SIM_EMBARGO
        ].sum(axis=1)
        score[:, t] = np.where(m > 0, u / np.maximum(m, 1), u.sum() / m.sum())
        ups[:, t] = up[:, start : start + PER_YEAR].sum(axis=1)
        downs[:, t] = (n - up)[:, start : start + PER_YEAR].sum(axis=1)
    values, sizes = [], []
    for i in range(k):
        if ups[i].sum() > 0 and downs[i].sum() > 0:
            s = score[i]
            above = (s[:, None] > s[None, :]) + 0.5 * (s[:, None] == s[None, :])
            values.append(ups[i] @ above @ downs[i] / (ups[i].sum() * downs[i].sum()))
            sizes.append(ups[i].sum() + downs[i].sum())
    return float(np.average(values, weights=sizes))


def predict(worlds: str = "60") -> None:
    first = first_years()
    rng = np.random.default_rng(walk.SEED)
    rows = []
    # spread 0.24: ETF up rates from 0.38 to 0.62, about the spread of the cash label (plan.md s.8 (H))
    for spread in (0.0, 0.24):
        for a in (0.5, 1.0, 2.0, 4.0, 16.0):
            for design in ("permute", "boot"):
                x = pd.Series(
                    [
                        simulate(first, a, design, spread, rng)
                        for _ in range(int(worlds))
                    ]
                )
                rows.append(
                    {
                        "spread": spread,
                        "a": a,
                        "block_corr": 1 / (a + 1),
                        "design": design,
                        **stats(x),
                        "draws": len(x),
                    }
                )
                print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(PREDICT, index=False, float_format="%.4g")


def options(worlds: str = "30") -> None:
    """Post hoc, synthetic only (plan.md s.12 AC, after the instrument failed): the base-rate predictor's AUC
    pooled over test years against inside each ETF and test year, for a score refit once a year and for one
    updated as labels end (like (H)'s etf_effect), on this design's shuffle."""
    first, rng = first_years(), np.random.default_rng(7)
    start, n_blocks = (items.FIRST_OOS - SIM_FIRST) * PER_YEAR, (
        SIM_LAST - SIM_FIRST + 1
    ) * PER_YEAR

    def auc(u, d, s):
        above = (s[:, None] > s[None, :]) + 0.5 * (s[:, None] == s[None, :])
        return u @ above @ d / (u.sum() * d.sum()), u.sum() + d.sum()

    rows = []
    for a in (0.5, 2.0, 16.0):
        for w in range(int(worlds)):
            up, n = np.zeros((len(first), n_blocks)), np.zeros((len(first), n_blocks))
            for i, f in enumerate((first - SIM_FIRST) * PER_YEAR):
                share = rng.beta(a * 0.5, a * 0.5, n_blocks - f)
                up[i, f:], n[i, f:] = rng.binomial(PER_BLOCK, share), PER_BLOCK
            source = rng.integers(0, n_blocks, n_blocks)
            keep = n[:, source] > 0
            up, n = np.where(keep, up[:, source], 0.0), np.where(
                keep, n[:, source], 0.0
            )
            cu, cn = np.cumsum(up, axis=1), np.cumsum(n, axis=1)
            for update in ("yearly", "as_labels_end"):
                score = np.full(up.shape, np.nan)
                for b in range(start, n_blocks):
                    cut = (
                        (b // PER_YEAR) * PER_YEAR - SIM_EMBARGO
                        if update == "yearly"
                        else b - 1
                    )
                    u, m = cu[:, cut - 1], cn[:, cut - 1]
                    score[:, b] = np.where(
                        m > 0, u / np.maximum(m, 1), u.sum() / m.sum()
                    )
                for stratum in ("etf", "etf_year"):
                    spans = (
                        [slice(start, n_blocks)]
                        if stratum == "etf"
                        else [
                            slice(b, b + PER_YEAR)
                            for b in range(start, n_blocks, PER_YEAR)
                        ]
                    )
                    got = [
                        auc(up[i, sl], (n - up)[i, sl], score[i, sl])
                        for i in range(len(first))
                        for sl in spans
                        if up[i, sl].sum() > 0 and (n - up)[i, sl].sum() > 0
                    ]
                    value = np.average([v for v, _ in got], weights=[k for _, k in got])
                    rows.append(
                        {
                            "block_corr": 1 / (a + 1),
                            "update": update,
                            "stratum": stratum,
                            "world": w,
                            "auc": value,
                        }
                    )
    out = (
        pd.DataFrame(rows)
        .groupby(["block_corr", "update", "stratum"])["auc"]
        .agg(["mean", "std", "size"])
    )
    out.reset_index().to_csv(
        DATA / "controls_negative_options_sim.csv", index=False, float_format="%.4f"
    )
    print(out.round(4).to_string())


def selftest() -> None:
    """Made-up data: the shuffle does what s.12 AA says, the first design's shuffle is unchanged, and every
    path runs."""
    built = items.made_up_built()
    cal = built["data"]["tr"].index
    n, size = len(cal), items.BLOCK
    blocks = n // size
    real = base.events(built["data"], "drift", built["classes"])
    # the source of each date: whole blocks drawn with replacement; the dates after the last block keep their own
    src = items.block_source(n, np.random.default_rng(5), replace=True)
    lead = src[: blocks * size].reshape(blocks, size)
    assert (lead[:, 0] % size == 0).all() and (np.diff(lead, axis=1) == 1).all()
    assert (
        len(np.unique(lead[:, 0])) < blocks
    )  # some source block is drawn more than once
    assert (src[blocks * size :] == np.arange(blocks * size, n)).all()
    # the first design's source: the same generator calls as before this change
    order = np.random.default_rng(5).permutation(blocks)
    old = np.arange(n)
    old[: blocks * size] = (order[:, None] * size + np.arange(size)).ravel()
    assert (items.block_source(n, np.random.default_rng(5)) == old).all()
    # an event keeps its date and ETF and takes the label and length of the source date's event, same ETF
    ev = shuffle(real, n, "drift", 0)
    rng = np.random.default_rng([walk.SEED, base.LABELS.index("drift"), TAG, 0])
    src = items.block_source(n, rng, replace=True)
    look = real.set_index(["p0", "col"])
    got = look.loc[list(zip(src[ev["p0"].to_numpy()], ev["col"]))]
    assert (got["y"].to_numpy() == ev["y"].to_numpy()).all()
    assert (
        got["p1"].to_numpy() - got.index.get_level_values(0).to_numpy()
        == (ev["p1"] - ev["p0"]).to_numpy()
    ).all()
    assert set(zip(ev["p0"], ev["col"])) <= set(zip(real["p0"], real["col"]))
    assert np.allclose(
        ev["uniq"],
        walk.uniqueness(ev["col"].to_numpy(), ev["p0"].to_numpy(), ev["p1"].to_numpy()),
    )
    assert ev.equals(shuffle(real, n, "drift", 0))
    assert not ev.equals(shuffle(real, n, "drift", 1))
    # the instrument and one draw of the control
    first_oos = cal[-1].year - 1
    row = diag.measure(ev, real, cal, first_oos)
    assert 0.2 < row["auc_within"] < 0.8, row
    items._STATE.update(built=built, ev=real, label="drift", first=first_oos)
    rows = one(0)
    assert len(rows) == 2 and all(
        np.isfinite(r["auc_within"]) and r["events"] == len(ev) for r in rows
    ), rows
    # the synthetic prediction: with labels alike inside a block the score falls below 0.5 under both designs
    first, g = first_years(), np.random.default_rng(1)
    for design in ("permute", "boot"):
        x = [simulate(first, 0.5, design, 0.0, g) for _ in range(3)]
        assert all(0.3 < v < 0.5 for v in x), (design, x)
    print(
        "selftest ok",
        round(row["auc_within"], 3),
        [round(r["auc_within"], 3) for r in rows],
    )


if __name__ == "__main__":
    {
        "selftest": selftest,
        "predict": predict,
        "instrument": instrument,
        "negative": negative,
        "queue": queue,
        "options": options,
        "summary": summary,
    }[sys.argv[1]](*sys.argv[2:])
