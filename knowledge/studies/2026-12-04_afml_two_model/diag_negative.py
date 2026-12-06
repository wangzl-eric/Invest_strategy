# 2026-12-05: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Diagnostic of the failed negative control (plan.md s.12 Y): a predictor that knows only base rates.

Same 20 block shuffles and same yearly walk-forward as the negative control. Its score for an ETF's test
events in a year is the share of +1 among that ETF's +1 and -1 training events. Only shuffled labels are
scored. It changes no line and no model.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/diag_negative.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/diag_negative.py run <cache.pkl>
"""

from __future__ import annotations

import pickle
import sys

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import loader
import numpy as np
import pandas as pd
import walk

OUT = base.HERE / "data" / "controls_negative_baserate.csv"
SUMMARY = base.HERE / "data" / "controls_negative_baserate_summary.csv"


def base_rate(ev: pd.DataFrame, cal: pd.DatetimeIndex, first: int) -> np.ndarray:
    """Per event from year ``first``: its ETF's share of +1 among the +1 and -1 events the walk-forward
    trains that year on. An ETF with none there gets the share over all ETFs. NaN before ``first``.
    """
    y, col = ev["y"].to_numpy(), ev["col"].to_numpy()
    year = ev["t0"].dt.year.to_numpy()
    score = np.full(len(ev), np.nan)
    for target in range(first, cal[-1].year + 1):
        train = (ev["p1"] < walk.year_start(cal, target) - walk.EMBARGO).to_numpy()
        test = year == target
        if not test.any():
            continue
        signed = train & (y != 0)
        share = pd.Series(y[signed] == 1).groupby(col[signed]).mean()
        score[test] = (
            pd.Series(col[test]).map(share).fillna((y[signed] == 1).mean()).to_numpy()
        )
    return score


def up_share(ev: pd.DataFrame) -> pd.Series:
    s = ev[ev["y"] != 0]
    return (s["y"] == 1).groupby(s["col"]).mean()


def one(built: dict, real: pd.DataFrame, label: str, draw: int, first: int) -> dict:
    """One draw of the first design (block permutation, the negative control's seeds)."""
    cal = built["data"]["tr"].index
    rng = np.random.default_rng([walk.SEED, base.LABELS.index(label), 20, draw])
    ev = items.shuffle_blocks(real, len(cal), rng)
    return {"label": label, "draw": draw, **measure(ev, real, cal, first)}


def measure(
    ev: pd.DataFrame, real: pd.DataFrame, cal: pd.DatetimeIndex, first: int
) -> dict:
    """The base-rate predictor on the shuffled labels ``ev`` (``real``: before shuffling)."""
    score = base_rate(ev, cal, first)
    test = np.isfinite(score)
    col, y, w = (ev[c].to_numpy()[test] for c in ("col", "y", "uniq"))
    auc, used, skipped = items.within_etf_auc(col, y, score[test], w)
    change = (up_share(ev) - up_share(real)).abs()
    return {
        "auc_within": auc,
        "etfs_used": used,
        "etfs_skipped": skipped,
        # how far the shuffle keeps each ETF's own mix of labels
        "events_kept": len(ev) / len(real),
        "share_change_mean": float(change.mean()),
        "share_change_max": float(change.max()),
    }


def run(path: str) -> None:
    with open(path, "rb") as f:
        built = pickle.load(f)
    negative = loader.results(items.NEG.name)
    rows = []
    for label in base.LABELS:
        real = base.events(built["data"], label, built["classes"])
        for draw in range(items.DRAWS):
            row = one(built, real, label, draw, items.FIRST_OOS)
            # the same shuffle as the control's: the same ETFs are usable
            seen = negative[(negative["label"] == label) & (negative["draw"] == draw)]
            assert (seen["etfs_used"] == row["etfs_used"]).all(), (label, draw)
            assert (seen["etfs_skipped"] == row["etfs_skipped"]).all(), (label, draw)
            rows.append(row)
            print(label, draw, round(row["auc_within"], 4), flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(OUT, index=False, float_format="%.8g")
    summary = []
    for label in base.LABELS:
        mine = out[out["label"] == label].set_index("draw")
        model = negative[negative["label"] == label].pivot(
            index="draw", columns="model", values="auc_within"
        )
        for name, x in [("base_rate", mine["auc_within"]), *model.items()]:
            x = x.sort_index()
            summary.append(
                {
                    "label": label,
                    "predictor": name,
                    "mean": x.mean(),
                    "sd": x.std(),
                    "se": x.std() / np.sqrt(len(x)),
                    "min": x.min(),
                    "max": x.max(),
                    "below_half": int((x < 0.5).sum()),
                    "corr_with_base_rate": x.corr(mine["auc_within"].sort_index()),
                    "draws": len(x),
                }
            )
        print(
            label,
            "events kept",
            round(mine["events_kept"].mean(), 4),
            "mean |change of an ETF's up share|",
            round(mine["share_change_mean"].mean(), 4),
            "largest",
            round(mine["share_change_max"].max(), 4),
        )
    summary = pd.DataFrame(summary)
    summary.to_csv(SUMMARY, index=False, float_format="%.4g")
    print(summary.to_string(index=False))


def selftest() -> None:
    """Made-up data: the score is the training share, counted by hand, and uses no later label."""
    built = items.made_up_built()
    cal = built["data"]["tr"].index
    real = base.events(built["data"], "drift", built["classes"])
    first = cal[-1].year - 1
    score = base_rate(real, cal, first)
    year = real["t0"].dt.year
    assert np.isfinite(score[(year >= first).to_numpy()]).all()
    assert np.isnan(score[(year < first).to_numpy()]).all()
    for target in (first, cal[-1].year):
        for c in (0, 7):
            cut = walk.year_start(cal, target) - walk.EMBARGO
            train = real[(real["p1"] < cut) & (real["col"] == c) & (real["y"] != 0)]
            mine = ((year == target) & (real["col"] == c)).to_numpy()
            assert np.allclose(score[mine], (train["y"] == 1).mean())
    later = real.assign(y=np.where(year >= first, 1, real["y"]))
    assert np.allclose(
        base_rate(later, cal, first)[(year == first).to_numpy()],
        score[(year == first).to_numpy()],
    )
    row = one(built, real, "drift", 0, first)
    assert 0.2 < row["auc_within"] < 0.8 and 0.5 < row["events_kept"] <= 1, row
    print("selftest ok", {k: row[k] for k in ("auc_within", "events_kept")})


if __name__ == "__main__":
    {"selftest": selftest, "run": run}[sys.argv[1]](*sys.argv[2:])
