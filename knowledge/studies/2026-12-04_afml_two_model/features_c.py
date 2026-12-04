# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Families (C) strength within the class, (F) class dummies, (I) variance ratios, (J) seasonality.

plan.md s.3. Everything at date t uses data to the close of t. No label is read.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_c.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_c.py check    # real features
"""

from __future__ import annotations

import json
import sys

import base  # first: it puts the G49 and G52 study folders on the path
import features_a
import numpy as np
import pandas as pd
import walk

VR = {21: 5.0, 63: 15.0}  # horizon -> shrinkage years
VR_MIN = 756
S1_MIN, S1_MAX = 5, 15  # years
S1_T0 = 20.0
HOLD = base.HOLD
RETURN_LIKE = ("rank21", "rank12_1", "s1")


def by_class(frame: pd.DataFrame, classes: dict):
    cls = pd.Series(classes).reindex(frame.columns)
    assert cls.notna().all()
    for _, names in cls.groupby(cls):
        yield list(names.index)


def class_rank(frame: pd.DataFrame, classes: dict) -> pd.DataFrame:
    """(C) rank within the class, -0.5 to 0.5; 0 when the ETF is alone."""
    out = pd.DataFrame(np.nan, index=frame.index, columns=frame.columns)
    for cols in by_class(frame, classes):
        block = frame[cols]
        n = block.count(axis=1)
        rank = (block.rank(axis=1) - 1).div((n - 1).where(n > 1), axis=0) - 0.5
        out[cols] = rank.where(n > 1, 0.0, axis=0).where(block.notna())
    return out


def corr_spy(tr: pd.DataFrame, spy: str = "SPY") -> pd.DataFrame:
    r = np.log(tr).diff()
    out = {}
    for t in tr.columns:
        own = r[t].dropna()
        out[t] = (
            own.rolling(63, min_periods=63)
            .corr(r[spy].reindex(own.index))
            .reindex(tr.index)
        )
    return pd.DataFrame(out, index=tr.index)


def variance_ratio(r: np.ndarray, q: int) -> np.ndarray:
    """Lo-MacKinlay overlapping VR(q) of r[0..t] for every t (r without gaps)."""
    n = np.arange(1, len(r) + 1, dtype=float)
    mean = np.cumsum(r) / n
    one = (np.cumsum(r**2) - n * mean**2) / np.where(n > 1, n - 1, np.nan)
    total = np.concatenate([[0.0], np.cumsum(r)])
    sums = np.zeros(len(r))
    sums[q - 1 :] = total[q:] - total[:-q]
    count = np.maximum(n - q + 1, 0)
    ss = np.cumsum(sums**2) - 2 * q * mean * np.cumsum(sums) + count * (q * mean) ** 2
    m = q * count * (1 - q / n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(m > 0, ss / np.where(m > 0, m, 1.0), np.nan) / one


def shrink_to_class(
    raw: pd.DataFrame, weight: pd.DataFrame, classes: dict
) -> pd.DataFrame:
    out = pd.DataFrame(np.nan, index=raw.index, columns=raw.columns)
    for cols in by_class(raw, classes):
        mean = raw[cols].mean(axis=1)
        out[cols] = weight[cols] * raw[cols] + (1 - weight[cols]).mul(mean, axis=0)
    return out.where(raw.notna())


def variance_ratios(tr: pd.DataFrame, classes: dict) -> dict:
    """(I) VR(21), VR(63) on daily log returns, at least 3 years, shrunk to the class mean."""
    r = np.log(tr).diff()
    years = r.notna().cumsum() / base.YEAR
    out = {}
    for q, t0 in VR.items():
        raw = pd.DataFrame(np.nan, index=tr.index, columns=tr.columns)
        for t in tr.columns:
            own = r[t].dropna()
            value = variance_ratio(own.to_numpy(), q)
            value[: VR_MIN - 1] = np.nan
            raw.loc[own.index, t] = value
        out[f"vr{q}"] = shrink_to_class(raw, years / (years + t0), classes)
    return out


def anchors(cal: pd.DatetimeIndex) -> np.ndarray:
    """(dates, years back 1..S1_MAX): the last session on or before the same month and day; -1 if none."""
    cols = [
        cal.searchsorted(cal - pd.DateOffset(years=k), side="right") - 1
        for k in range(1, S1_MAX + 1)
    ]
    return np.column_stack(cols)


def season_one(g: np.ndarray, a: np.ndarray) -> tuple:
    """For one ETF. g[i]: excess return of sessions i+1..i+HOLD over sigma_i sqrt(HOLD), NaN if unknown.

    Returns (mean of g at the anchors minus the mean of every g from the oldest anchor used to t-HOLD,
    number of years). Years count back from 1 without a break.
    """
    t = np.arange(len(g))
    at = np.where(a >= 0, g[np.maximum(a, 0)], np.nan)
    valid = np.cumprod(np.isfinite(at), axis=1).astype(bool)
    years = valid.sum(axis=1)
    same = np.where(valid, at, 0.0).sum(axis=1) / np.maximum(years, 1)
    known = np.isfinite(g)
    total = np.concatenate([[0.0], np.cumsum(np.where(known, g, 0.0))])
    count = np.concatenate([[0], np.cumsum(known)])
    first = np.maximum(a[t, np.maximum(years - 1, 0)], 0)
    end = np.maximum(t - HOLD + 1, first)  # exclusive: windows ending at or before t
    n = count[end] - count[first]
    every = (total[end] - total[first]) / np.maximum(n, 1)
    return np.where((years >= S1_MIN) & (n > 0), same - every, np.nan), years


def window_returns(excess: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    total = np.cumsum(np.nan_to_num(excess))
    known = np.cumsum(np.isfinite(excess))
    g = np.full(len(excess), np.nan)
    g[:-HOLD] = (total[HOLD:] - total[:-HOLD]) / (sigma[:-HOLD] * np.sqrt(HOLD))
    full = np.zeros(len(excess), bool)
    full[:-HOLD] = known[HOLD:] - known[:-HOLD] == HOLD
    return np.where(full, g, np.nan)


def seasonality(excess: pd.DataFrame, sigma: pd.DataFrame, classes: dict) -> dict:
    """(J) S1, shrunk to the class mean with weight Y / (Y + 20)."""
    a = anchors(excess.index)
    raw = pd.DataFrame(np.nan, index=excess.index, columns=excess.columns)
    years = raw.copy()
    for t in excess.columns:
        g = window_returns(excess[t].to_numpy(), sigma[t].to_numpy())
        raw[t], years[t] = season_one(g, a)
    raw = raw.where(excess.notna())
    return {"s1": shrink_to_class(raw, years / (years + S1_T0), classes)}


def dummies(tr: pd.DataFrame, classes: dict) -> dict:
    """(F) one column per asset class."""
    cls = pd.Series(classes).reindex(tr.columns)
    return {
        f"class_{c}": pd.DataFrame(
            np.tile((cls == c).to_numpy(float), (len(tr), 1)),
            index=tr.index,
            columns=tr.columns,
        )
        for c in sorted(cls.unique())
    }


def panels(data: dict, classes: dict, a: dict, spy: str = "SPY") -> dict:
    """(C), (I), (J); ``a`` is features_a.panels of the same panel."""
    return {
        "rank21": class_rank(a["mom21"], classes),
        "rank12_1": class_rank(a["mom12_1"], classes),
        "corr63": corr_spy(data["tr"], spy),
        **variance_ratios(data["tr"], classes),
        **seasonality(data["excess"], data["sigma"], classes),
    }


def made_up(n: int = 4300, k: int = 30) -> tuple:
    rng = np.random.default_rng(walk.SEED)
    vol = np.geomspace(0.0008, 0.03, k)
    dates = pd.bdate_range("2001-01-02", periods=n)
    names = [f"E{i:02d}" for i in range(k)]
    tr = pd.DataFrame(
        np.exp(np.cumsum(rng.standard_normal((n, k)) * vol, axis=0)),
        index=dates,
        columns=names,
    )
    tr.iloc[:700, 5] = np.nan
    return {"tr": tr, **base.derive(tr, pd.Series(0.0, index=dates))}, {
        t: "abc"[i % 3] for i, t in enumerate(names)
    }


def selftest() -> None:
    """Vectorised VR and S1 against plain loops; ranks bounded; no look-ahead; (G)(K) on made-up data."""
    data, classes = made_up()
    tr = data["tr"]
    r = np.log(tr["E01"]).diff().dropna().to_numpy()
    for q in VR:
        fast = variance_ratio(r, q)
        for t in (800, 2000, len(r) - 1):
            x = r[: t + 1]
            n, mu = len(x), x.mean()
            long = sum(
                (x[i - q + 1 : i + 1].sum() - q * mu) ** 2 for i in range(q - 1, n)
            )
            want = long / (q * (n - q + 1) * (1 - q / n)) / x.var(ddof=1)
            assert abs(fast[t] - want) < 1e-9, (q, t, fast[t], want)
    cal = tr.index
    a = anchors(cal)
    ex, sg = data["excess"]["E05"].to_numpy(), data["sigma"]["E05"].to_numpy()
    s1, years = season_one(window_returns(ex, sg), a)

    def window(i: int) -> float:
        w = ex[i + 1 : i + 1 + HOLD]
        return w.sum() / (sg[i] * np.sqrt(HOLD)) if np.isfinite(w).all() else np.nan

    seen = 0
    for t in (1500, 2600, 3500, len(cal) - 1):
        same = []
        for k in range(1, S1_MAX + 1):
            i = cal.searchsorted(cal[t] - pd.DateOffset(years=k), side="right") - 1
            if i < 0 or not np.isfinite(window(i)):
                break
            same.append((i, window(i)))
        assert years[t] == len(same)
        if len(same) < S1_MIN:
            assert np.isnan(s1[t])
            continue
        every = np.nanmean([window(i) for i in range(same[-1][0], t - HOLD + 1)])
        assert abs(s1[t] - (np.mean([v for _, v in same]) - every)) < 1e-9, t
        seen += 1
    assert seen >= 2
    a_panels = features_a.panels(tr)
    full = panels(data, classes, a_panels, spy="E00")
    assert full["rank21"].stack().abs().max() <= 0.5
    cut_tr = tr.iloc[:3000]
    cut_data = {"tr": cut_tr, **base.derive(cut_tr, pd.Series(0.0, index=cut_tr.index))}
    cut = panels(cut_data, classes, features_a.panels(cut_tr), spy="E00")
    for name, frame in cut.items():
        assert np.allclose(
            frame, full[name].iloc[:3000], equal_nan=True, atol=1e-9
        ), name
    window_ = {n: x.iloc[2000:] for n, x in full.items()}
    eligible = data["eligible"].iloc[2000:]
    scale = features_a.scale_check(
        window_, data["sigma"].iloc[2000:], eligible, RETURN_LIKE
    )
    change = features_a.change_share(window_, eligible)
    assert not features_a.stops(scale, change), features_a.stops(scale, change)
    print(
        "selftest ok; (G)",
        {n: round(v, 2) for n, v in scale.items()},
        "(K)",
        {n: round(v, 2) for n, v in change.items()},
    )


def check() -> None:
    """Real features to the train clock; (G) and (K) on dates 2006-2021."""
    data = base.load(base.CLOCK_TRAIN)
    classes = base.feats.peer_classes()
    full = panels(data, classes, features_a.panels(data["tr"]))
    eligible = data["eligible"].loc[base.FIRST_STUDY :]
    full = {n: x.loc[base.FIRST_STUDY :] for n, x in full.items()}
    scale = features_a.scale_check(
        full, data["sigma"].loc[base.FIRST_STUDY :], eligible, RETURN_LIKE
    )
    change = features_a.change_share(full, eligible)
    total = eligible.to_numpy().sum()
    out = {
        "family": "C, I (variance ratios), J; the F dummies are constant and exempt from (K)",
        "dates": [base.FIRST_STUDY, base.CLOCK_TRAIN],
        "scale_ratio": {n: round(v, 4) for n, v in scale.items()},
        "change_share": {n: round(v, 4) for n, v in change.items()},
        "missing_share": {
            n: round(float((x.isna() & eligible).to_numpy().sum() / total), 4)
            for n, x in full.items()
        },
        "stops": features_a.stops(scale, change),
    }
    (base.HERE / "data" / "checks_c.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))
    if out["stops"]:
        sys.exit("stop (plan.md s.3): " + "; ".join(out["stops"]))


if __name__ == "__main__":
    {"selftest": selftest, "check": check}[sys.argv[1]]()
