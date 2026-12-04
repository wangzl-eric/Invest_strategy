# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Sampling (every session, every core ETF with a year of history) and the two direction labels.

plan.md s.1, s.2 and s.12 A. No feature is paired with a label here.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/base.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/base.py counts   # labels, counts only
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
for folder in ("2026-12-04_afml_features", "2026-12-04_afml_walkthrough"):
    sys.path.append(str(HERE.parent / folder))

import feats  # noqa: E402  (G52)
import loader  # noqa: E402
import walk  # noqa: E402  (G49)

CLOCK_TRAIN = "2021-12-31"
FIRST_STUDY = "2006-01-01"
HISTORY = 252  # earlier values an ETF needs to be sampled
HOLD = 21  # vertical barrier, sessions
BARRIER = 1.0  # in units of sigma * sqrt(HOLD)
T0_YEARS = 25.0  # shrinkage of the Sharpe towards the class
MIN_YEARS = 3.0  # below this the class mean alone
YEAR = 252
LABELS = ("cash", "drift")


def load(clock: str = CLOCK_TRAIN) -> dict:
    """G52's panel and macro through loader.py, cut at ``clock``, plus sigma, eligibility and excess returns."""
    data = loader.panel(clock)
    return {**data, **derive(data["tr"], data["rf"])}


def derive(tr: pd.DataFrame, rf: pd.Series) -> dict:
    """sigma (G49), the eligibility mask and the daily simple return over cash."""
    sigma = np.log(tr).diff().apply(walk.daily_vol)
    have = tr.notna()
    eligible = have & (have.cumsum().shift(1, fill_value=0) >= HISTORY) & sigma.notna()
    excess = tr.pct_change(fill_method=None).sub(rf, axis=0)
    return {"sigma": sigma, "eligible": eligible, "excess": excess}


def drift(excess: pd.DataFrame, classes: dict) -> pd.DataFrame:
    """mu_hat per (t0, ETF): the ETF's Sharpe shrunk to its class mean, times its own std; data before t0."""
    past = excess.shift(1)
    n = past.notna().cumsum()
    mean = past.expanding(min_periods=HISTORY - 1).mean()
    std = past.expanding(min_periods=HISTORY - 1).std()
    sharpe = mean / std  # daily units
    cls = pd.Series(classes).reindex(excess.columns)
    assert cls.notna().all()
    class_mean = pd.DataFrame(index=excess.index, columns=excess.columns, dtype=float)
    for _, names in cls.groupby(cls):
        average = sharpe[names.index].mean(axis=1)
        class_mean[names.index] = np.repeat(average.to_numpy()[:, None], len(names), 1)
    years = n / YEAR
    w = (years / (years + T0_YEARS)).where(years >= MIN_YEARS, 0.0)
    return (w * sharpe.fillna(0.0) + (1 - w) * class_mean) * std


def barrier_labels(
    x: np.ndarray, mu: np.ndarray, sigma: np.ndarray, hold: int = HOLD
) -> tuple:
    """For one ETF, every t0 with ``hold`` sessions after it.

    The path is the running sum of (x - mu[t0]) from the close of t0. Returns (label, sessions to exit,
    path value at exit); label +1 upper barrier first, -1 lower first, 0 neither. Closes only.
    """
    n = len(x) - hold
    if n <= 0:
        return np.empty(0, int), np.empty(0, int), np.empty(0)
    steps = np.lib.stride_tricks.sliding_window_view(x[1:], hold)[:n]
    path = np.cumsum(steps - mu[:n, None], axis=1)
    width = (BARRIER * sigma[:n] * np.sqrt(hold))[:, None]
    up, down = path >= width, path <= -width
    hit = up | down
    touched = hit.any(axis=1)
    length = np.where(touched, hit.argmax(axis=1) + 1, hold)
    value = path[np.arange(n), length - 1]
    label = np.where(touched, np.where(up[np.arange(n), length - 1], 1, -1), 0)
    bad = ~np.isfinite(path).all(axis=1) | ~np.isfinite(width[:, 0])
    return np.where(bad, np.iinfo(int).min, label), length, value


def events(data: dict, kind: str, classes: dict) -> pd.DataFrame:
    """One row per eligible (t0, ETF) with a full window: positions p0, p1, label, path value, sigma, mu."""
    assert kind in LABELS
    excess, sigma, eligible = data["excess"], data["sigma"], data["eligible"]
    mu = (
        drift(excess, classes)
        if kind == "drift"
        else pd.DataFrame(0.0, index=excess.index, columns=excess.columns)
    )
    out = []
    for c, name in enumerate(excess.columns):
        first = excess[name].first_valid_index()
        if first is None:
            continue
        s = excess.index.get_loc(first)
        label, length, value = barrier_labels(
            excess[name].to_numpy()[s:],
            mu[name].to_numpy()[s:],
            sigma[name].to_numpy()[s:],
        )
        p0 = s + np.arange(len(label))
        keep = eligible[name].to_numpy()[p0] & (label != np.iinfo(int).min)
        p0 = p0[keep]
        out.append(
            pd.DataFrame(
                {
                    "ticker": name,
                    "col": c,
                    "p0": p0,
                    "p1": p0 + length[keep],
                    "t0": excess.index[p0],
                    "t1": excess.index[p0 + length[keep]],
                    "y": label[keep],
                    "value": value[keep],
                    "sigma": sigma[name].to_numpy()[p0],
                    "mu": mu[name].to_numpy()[p0],
                }
            )
        )
    ev = pd.concat(out, ignore_index=True)
    ev["uniq"] = walk.uniqueness(
        ev["col"].to_numpy(), ev["p0"].to_numpy(), ev["p1"].to_numpy()
    )
    return ev


def brute(x: np.ndarray, mu: float, width: float, t: int, hold: int = HOLD) -> tuple:
    total = 0.0
    for k in range(1, hold + 1):
        total += x[t + k] - mu
        if total >= width:
            return 1, k, total
        if total <= -width:
            return -1, k, total
    return 0, hold, total


def selftest() -> None:
    """Made-up panel: the vectorised labels equal a plain loop; the drift line removes a known drift."""
    rng = np.random.default_rng(walk.SEED)
    n, names = 6000, [f"E{k}" for k in range(8)]
    vol = np.array([0.0008, 0.004, 0.006, 0.01, 0.012, 0.015, 0.02, 0.028])
    sharpe = 0.8  # annual, the same for every name: a strong common drift
    r = rng.standard_normal((n, len(names))) * vol + sharpe / np.sqrt(YEAR) * vol
    dates = pd.bdate_range("1998-01-01", periods=n)
    tr = pd.DataFrame(np.cumprod(1 + r, axis=0), index=dates, columns=names)
    tr.iloc[:900, 3] = np.nan  # a late listing
    data = {"tr": tr, **derive(tr, pd.Series(0.0, index=dates))}
    classes = {name: ("a" if k < 4 else "b") for k, name in enumerate(names)}
    shares = {}
    for kind in LABELS:
        ev = events(data, kind, classes)
        for row in ev.sample(400, random_state=1).itertuples():
            x = data["excess"][row.ticker].to_numpy()
            width = row.sigma * np.sqrt(HOLD)
            want = brute(x, row.mu, width, row.p0)
            assert want[:2] == (row.y, row.p1 - row.p0), (kind, row)
            assert abs(want[2] - row.value) < 1e-12
        assert (ev["p1"] <= len(dates) - 1).all()
        assert ev["p0"].max() == len(dates) - 1 - HOLD
        assert len(ev) == int(data["eligible"].iloc[:-HOLD].to_numpy().sum()), kind
        assert ev.loc[ev["ticker"] == "E3", "p0"].min() == 900 + HISTORY
        touched = ev[ev["y"] != 0]
        shares[kind] = float((touched["y"] == 1).mean())
    # no look-ahead: mu at t0 does not move when later returns change
    mu = drift(data["excess"], classes)
    moved = data["excess"].copy()
    moved.iloc[3000:] += 0.01
    assert np.allclose(
        mu.iloc[:3001], drift(moved, classes).iloc[:3001], equal_nan=True
    )
    assert shares["cash"] > 0.58 and abs(shares["drift"] - 0.5) < 0.04, shares
    print(
        "selftest ok; up-first share among touches:",
        {k: round(v, 3) for k, v in shares.items()},
    )


def counts() -> None:
    """Real panel to the train clock: sample sizes and barrier shares per label. No feature is read."""
    data = load(CLOCK_TRAIN)
    classes = feats.peer_classes()
    study = data["eligible"].loc[FIRST_STUDY:]
    assert (
        int(study.to_numpy().sum())
        == json.loads((HERE / "data" / "sample_count.json").read_text())[
            "etf_days_2006_2021"
        ]
    )
    out = {
        "clock": CLOCK_TRAIN,
        "eligible_etf_days_2006_2021": int(study.to_numpy().sum()),
    }
    for kind in LABELS:
        ev = events(data, kind, classes)
        assert ev["t1"].max() <= pd.Timestamp(CLOCK_TRAIN)
        ev["class"] = ev["ticker"].map(classes)
        ev["sample"] = np.where(ev["t0"] >= FIRST_STUDY, "2006_2021", "before_2006")
        block = {}
        for sample, g in ev.groupby("sample"):
            block[sample] = {
                "events": int(len(g)),
                "effective": round(float(g["uniq"].sum())),
            }
            for name, h in [("all", g), *g.groupby("class")]:
                share = h["y"].value_counts(normalize=True)
                block[sample][name] = {
                    "up": round(float(share.get(1, 0)), 4),
                    "down": round(float(share.get(-1, 0)), 4),
                    "neither": round(float(share.get(0, 0)), 4),
                }
        out[kind] = block
    (HERE / "data" / "labels_summary.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))


if __name__ == "__main__":
    {"selftest": selftest, "counts": counts}[sys.argv[1]]()
