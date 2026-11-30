"""Standard EDA panels P1–P6 and P8 (UP-21, DX42). All descriptive: none uses forward returns.

Design: ``docs/plans/2026-11-19_eda_step_design.md`` §3. P1, P4 and P8 are required for
every card; P2, P3, P5 and P6 are chosen from the card's economic chain. P7 (the counted
predictive look) lives in :mod:`knowledge.shared.eda.predictive`.

Inputs are date × asset frames (or single series) already cut at the exploratory cutoff
by :mod:`knowledge.shared.eda.data`. Every function returns plain pandas objects or dicts
so a notebook can show them and ``eda.md`` can quote the numbers.
"""

from __future__ import annotations

from typing import Dict, Iterable, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from knowledge.shared.eda.stats import (
    mean_nw,
    ols_hac,
    row_spearman,
    two_sided_p,
    xs_rank,
)

Frame = pd.DataFrame


def _frame(x) -> Frame:
    return x.to_frame() if isinstance(x, pd.Series) else x


# =============================================================== P1 signal and input audit


def coverage(frame: Frame) -> Dict[str, pd.DataFrame]:
    """Coverage over time: valid names per date, and first/last/gaps per column."""
    frame = _frame(frame)
    valid = frame.notna()
    per_date = pd.DataFrame(
        {"n_valid": valid.sum(axis=1), "share_valid": valid.mean(axis=1)}
    )
    rows = []
    for col in frame.columns:
        s = frame[col]
        first, last = s.first_valid_index(), s.last_valid_index()
        if first is None:
            rows.append(
                {
                    "column": col,
                    "first": None,
                    "last": None,
                    "rows": 0,
                    "interior_missing": 0,
                    "max_gap": 0,
                }
            )
            continue
        inside = s.loc[first:last]
        miss = inside.isna()
        runs = (miss != miss.shift()).cumsum()[miss]
        max_gap = int(runs.value_counts().max()) if len(runs) else 0
        rows.append(
            {
                "column": col,
                "first": first.date(),
                "last": last.date(),
                "rows": int(inside.notna().sum()),
                "interior_missing": int(miss.sum()),
                "max_gap": max_gap,
            }
        )
    return {"per_date": per_date, "per_column": pd.DataFrame(rows).set_index("column")}


def survivorship(frame: Frame, slack_days: int = 5) -> Dict[str, list]:
    """Names that enter after the panel starts, or stop before it ends."""
    frame = _frame(frame)
    start, end = frame.index.min(), frame.index.max()
    enters, exits = [], []
    for col in frame.columns:
        s = frame[col]
        first, last = s.first_valid_index(), s.last_valid_index()
        if first is None:
            continue
        if first > start + pd.Timedelta(days=slack_days):
            enters.append((col, first.date()))
        if last < end - pd.Timedelta(days=slack_days):
            exits.append((col, last.date()))
    return {"enters_late": enters, "exits_early": exits}


def _month_end_flag(index: pd.DatetimeIndex, last_n: int = 3) -> pd.Series:
    s = pd.Series(1, index=index)
    pos_from_end = s.groupby([index.year, index.month]).cumcount(ascending=False)
    return pd.Series(pos_from_end.to_numpy() < last_n, index=index)


def missing_structure(frame: Frame) -> Dict[str, pd.DataFrame]:
    """Is missingness random? Missing share by weekday, month-end and year (inside each
    column's own life, so a late start is not counted as missing)."""
    frame = _frame(frame)
    alive = pd.DataFrame(False, index=frame.index, columns=frame.columns)
    for col in frame.columns:
        first, last = frame[col].first_valid_index(), frame[col].last_valid_index()
        if first is not None:
            alive.loc[first:last, col] = True
    miss = frame.isna() & alive
    share = miss.sum(axis=1) / alive.sum(axis=1).replace(0, np.nan)
    idx = frame.index
    out = {
        "by_weekday": share.groupby(idx.dayofweek)
        .mean()
        .rename("missing_share")
        .to_frame(),
        "by_month_end": share.groupby(_month_end_flag(idx).to_numpy())
        .mean()
        .rename("missing_share")
        .to_frame(),
        "by_year": share.groupby(idx.year).mean().rename("missing_share").to_frame(),
        "by_column": (miss.sum() / alive.sum().replace(0, np.nan))
        .rename("missing_share")
        .to_frame(),
    }
    overall = float(share.mean()) if share.notna().any() else 0.0
    wk = out["by_weekday"]["missing_share"]
    out["summary"] = pd.DataFrame(
        {
            "overall": [overall],
            "weekday_max_over_mean": [
                float(wk.max() / overall) if overall > 0 else np.nan
            ],
        }
    )
    return out


def second_source(a: Frame, b: Frame, rel_tol: float = 0.01) -> pd.DataFrame:
    """Compare a series with a second source: share of dates off by more than ``rel_tol``."""
    a, b = _frame(a).align(_frame(b), join="inner")
    rows = []
    for col in a.columns:
        x, y = a[col], b[col]
        m = x.notna() & y.notna()
        if not m.any():
            rows.append({"column": col, "n_overlap": 0})
            continue
        rel = ((x[m] - y[m]).abs() / y[m].abs().replace(0, np.nan)).fillna(0)
        rows.append(
            {
                "column": col,
                "n_overlap": int(m.sum()),
                "share_off": float((rel > rel_tol).mean()),
                "max_rel_diff": float(rel.max()),
                "worst_date": rel.idxmax().date(),
            }
        )
    return pd.DataFrame(rows).set_index("column")


def duplicates(frame: Frame, tol: float = 1e-10) -> list:
    """Pairs of columns that are numerically identical where both exist."""
    frame = _frame(frame)
    cols, out = list(frame.columns), []
    for i, c1 in enumerate(cols):
        for c2 in cols[i + 1 :]:
            m = frame[c1].notna() & frame[c2].notna()
            if m.sum() > 10 and float((frame[c1][m] - frame[c2][m]).abs().max()) <= tol:
                out.append((c1, c2))
    return out


def sentinels(
    frame: Frame, values: Sequence[float] = (0.0, -999.0, -9999.0), stale_days: int = 10
) -> pd.DataFrame:
    """Sentinel values and the longest run of an unchanged value per column."""
    frame = _frame(frame)
    rows = []
    for col in frame.columns:
        s = frame[col].dropna()
        same = s.diff().eq(0)
        runs = (same != same.shift()).cumsum()[same]
        longest = int(runs.value_counts().max()) + 1 if len(runs) else 1
        rows.append(
            {
                "column": col,
                "n_sentinel": int(s.isin(list(values)).sum()),
                "longest_unchanged_run": longest,
                "stale": longest >= stale_days,
            }
        )
    return pd.DataFrame(rows).set_index("column")


def distribution(frame: Frame, clip_share: float = 0.01) -> pd.DataFrame:
    """Mean, sd, skew, excess kurtosis, 1%/99% quantiles and a clipping flag per column.

    Clipping: at least ``clip_share`` of observations sit exactly at the minimum or the
    maximum (a winsorised or capped series piles up at its ends).
    """
    frame = _frame(frame)
    rows = []
    for col in frame.columns:
        s = frame[col].dropna()
        if len(s) < 3:
            rows.append({"column": col, "n": len(s)})
            continue
        at_min = float((s == s.min()).mean())
        at_max = float((s == s.max()).mean())
        rows.append(
            {
                "column": col,
                "n": len(s),
                "mean": s.mean(),
                "sd": s.std(),
                "skew": s.skew(),
                "kurt": s.kurt(),
                "q01": s.quantile(0.01),
                "q99": s.quantile(0.99),
                "min": s.min(),
                "max": s.max(),
                "share_at_min": at_min,
                "share_at_max": at_max,
                "clipped": bool(at_min >= clip_share or at_max >= clip_share),
            }
        )
    return pd.DataFrame(rows).set_index("column")


def scale_dispersion(frame: Frame) -> Dict[str, float]:
    """How different the columns' scales are: ratio of the largest to the smallest sd.
    A large ratio says: rank or z-score before comparing across names."""
    sd = _frame(frame).std()
    sd = sd[sd > 0]
    return {
        "sd_min": float(sd.min()),
        "sd_max": float(sd.max()),
        "ratio_max_min": float(sd.max() / sd.min()) if len(sd) else float("nan"),
    }


def xs_dispersion(
    score: Frame, window: int = 63, low_pct: float = 0.2
) -> Dict[str, object]:
    """Cross-sectional spread of the score per date, and the periods where it collapses
    (rolling mean below its own ``low_pct`` quantile): no real bet in those periods."""
    score = _frame(score)
    disp = score.std(axis=1)
    roll = disp.rolling(window, min_periods=window // 2).mean()
    thr = roll.quantile(low_pct)
    low = roll < thr
    return {
        "dispersion": disp,
        "rolling": roll,
        "threshold": float(thr),
        "share_low": float(low.mean()),
        "low": low,
    }


def acf(series: pd.Series, lags: Iterable[int] = (1, 5, 21, 63)) -> pd.Series:
    s = pd.Series(series).dropna()
    return pd.Series({lag: s.autocorr(lag) for lag in lags}, name="acf")


def adf(series: pd.Series) -> Dict[str, float]:
    """Augmented Dickey-Fuller test of the level (statsmodels)."""
    from statsmodels.tsa.stattools import adfuller

    s = pd.Series(series).dropna()
    stat, p, used, n, *_ = adfuller(s.to_numpy(), autolag="AIC")
    return {
        "adf_stat": float(stat),
        "p_value": float(p),
        "lags": int(used),
        "n": int(n),
    }


def calendar_effects(series: pd.Series) -> pd.DataFrame:
    """Mean of a daily series by weekday, month-end (last 3 sessions) and quarter-end,
    each against the rest, with a Newey-West t."""
    s = pd.Series(series).dropna()
    idx = s.index
    groups = {f"weekday_{d}": idx.dayofweek == d for d in range(5)}
    me = _month_end_flag(idx).to_numpy()
    groups["month_end"] = me
    groups["quarter_end"] = me & np.isin(idx.month, [3, 6, 9, 12])
    rows = []
    for name, mask in groups.items():
        diff = s.where(mask) - s[~mask].mean()
        r = mean_nw(diff.dropna())
        rows.append(
            {
                "bucket": name,
                "mean": float(s[mask].mean()),
                "rest": float(s[~mask].mean()),
                "t_diff": r["t"],
                "n": int(mask.sum()),
            }
        )
    return pd.DataFrame(rows).set_index("bucket")


def audit(
    inputs: Mapping[str, Frame],
    score: Optional[Frame] = None,
    second: Optional[Mapping[str, Frame]] = None,
) -> Dict[str, object]:
    """P1 in one call: the audit of every input and of the score itself."""
    out: Dict[str, object] = {"inputs": {}}
    for name, frame in inputs.items():
        out["inputs"][name] = {
            "coverage": coverage(frame)["per_column"],
            "survivorship": survivorship(frame),
            "missing": missing_structure(frame)["summary"],
            "sentinels": sentinels(frame),
            "duplicates": duplicates(frame),
            "distribution": distribution(frame),
        }
        if second and name in second:
            out["inputs"][name]["second_source"] = second_source(frame, second[name])
    if score is not None:
        sc = _frame(score)
        chg = sc.diff()
        out["score"] = {
            "coverage": coverage(sc),
            "missing": missing_structure(sc),
            "distribution_level": distribution(sc),
            "distribution_change": distribution(chg),
            "scale": scale_dispersion(sc),
            "acf_change": pd.DataFrame({c: acf(chg[c]) for c in sc.columns}),
            "acf_level": pd.DataFrame({c: acf(sc[c]) for c in sc.columns}),
        }
        if sc.shape[1] >= 3:
            out["score"]["xs_dispersion"] = xs_dispersion(sc)
    return out


# =============================================================== P2 linear relation


def beta_hac(
    y: pd.Series, x: pd.Series, lags: Optional[int] = None
) -> Dict[str, float]:
    """Δy on Δx with Newey-West SE: beta ± 2 SE and R²."""
    d = pd.concat([y, x], axis=1).dropna()
    if len(d) < 10:
        return {"beta": float("nan"), "se": float("nan"), "n": len(d)}
    X = np.column_stack([np.ones(len(d)), d.iloc[:, 1].to_numpy()])
    fit = ols_hac(d.iloc[:, 0].to_numpy(), X, lags)
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {
        "alpha": float(fit["beta"][0]),
        "beta": b,
        "se": se,
        "lo": b - 2 * se,
        "hi": b + 2 * se,
        "t": b / se if se > 0 else float("nan"),
        "r2": fit["r2"],
        "n": fit["n"],
        "lags": fit["lags"],
    }


def rolling_beta(y: pd.Series, x: pd.Series, window: int = 252) -> pd.DataFrame:
    """Rolling OLS beta with an iid ±2 SE band (cheap; the full-sample NW SE is in beta_hac)."""
    d = pd.concat([y.rename("y"), x.rename("x")], axis=1).dropna()
    cov = d["y"].rolling(window).cov(d["x"])
    var = d["x"].rolling(window).var()
    beta = cov / var
    resid_var = d["y"].rolling(window).var() - beta**2 * var
    se = np.sqrt(
        (resid_var.clip(lower=0) / (var * (window - 2))).replace([np.inf], np.nan)
    )
    return pd.DataFrame(
        {"beta": beta, "se": se, "lo": beta - 2 * se, "hi": beta + 2 * se}
    )


def beta_stability(y: pd.Series, x: pd.Series, split: pd.Series) -> Dict[str, float]:
    """Beta inside vs outside a split (e.g. post-2021 or a regime), with a z-test of the gap."""
    split = split.reindex(y.index).fillna(0).astype(bool)
    a = beta_hac(y[split], x[split])
    b = beta_hac(y[~split], x[~split])
    se = float(np.hypot(a["se"], b["se"]))
    z = (a["beta"] - b["beta"]) / se if se > 0 else float("nan")
    return {
        "beta_in": a["beta"],
        "se_in": a["se"],
        "n_in": a["n"],
        "beta_out": b["beta"],
        "se_out": b["se"],
        "n_out": b["n"],
        "diff": a["beta"] - b["beta"],
        "z": z,
        "p": two_sided_p(z),
    }


# =============================================================== P3 tails


def exceedance_corr(
    x: pd.Series, y: pd.Series, qs: Sequence[float] = (0.10, 0.05)
) -> pd.DataFrame:
    """Longin-Solnik exceedance correlation: corr on days both are below q (lower) or
    above 1-q (upper)."""
    d = pd.concat([x, y], axis=1).dropna()
    a, b = d.iloc[:, 0], d.iloc[:, 1]
    rows = []
    for q in qs:
        lo = (a <= a.quantile(q)) & (b <= b.quantile(q))
        hi = (a >= a.quantile(1 - q)) & (b >= b.quantile(1 - q))
        rows.append(
            {
                "q": q,
                "lower_corr": float(a[lo].corr(b[lo])) if lo.sum() > 5 else np.nan,
                "n_lower": int(lo.sum()),
                "upper_corr": float(a[hi].corr(b[hi])) if hi.sum() > 5 else np.nan,
                "n_upper": int(hi.sum()),
            }
        )
    return pd.DataFrame(rows).set_index("q")


def tail_beta(
    y: pd.Series, x: pd.Series, k: float = 2.0
) -> Dict[str, Dict[str, float]]:
    """Beta on days |Δx| > k sd, down and up days apart, and the divergence from the
    full-sample beta with its SE (a significant gap: the normal relation breaks in a crisis).
    """
    d = pd.concat([y.rename("y"), x.rename("x")], axis=1).dropna()
    sd = d["x"].std()
    full = beta_hac(d["y"], d["x"])
    out = {"full": full}
    for name, mask in (("down", d["x"] < -k * sd), ("up", d["x"] > k * sd)):
        t = beta_hac(d["y"][mask], d["x"][mask])
        se = float(np.hypot(t.get("se", np.nan), full["se"]))
        div = t["beta"] - full["beta"]
        out[name] = {
            **t,
            "divergence": div,
            "divergence_se": se,
            "divergence_z": div / se if se > 0 else float("nan"),
        }
    return out


# =============================================================== P4 events, regimes, change over time


def event_windows(
    level: pd.Series, events: pd.DataFrame, window: int = 20
) -> Dict[str, pd.DataFrame]:
    """Normalised paths ±window sessions around each event (level = 1 at the anchor) and a
    table of the change over the window and the worst drawdown inside it."""
    level = pd.Series(level).dropna()
    idx = level.index
    paths, rows = {}, []
    for _, ev in events.iterrows():
        anchor = pd.Timestamp(ev["date"])
        pos = idx.searchsorted(anchor)
        if pos >= len(idx) or pos - window < 0:
            continue
        seg = level.iloc[max(0, pos - window) : pos + window + 1]
        base = level.iloc[pos]
        rel = seg / base
        rel.index = range(
            -(pos - max(0, pos - window)), len(seg) - (pos - max(0, pos - window))
        )
        paths[ev["name"]] = rel
        dd = float((seg / seg.cummax() - 1).min())
        rows.append(
            {
                "event": ev["name"],
                "date": idx[pos].date(),
                "change_pre": float(base / seg.iloc[0] - 1),
                "change_post": float(seg.iloc[-1] / base - 1),
                "max_drawdown": dd,
            }
        )
    table = pd.DataFrame(rows).set_index("event") if rows else pd.DataFrame()
    return {"paths": pd.DataFrame(paths), "table": table}


def event_corr(
    x: pd.Series, y: pd.Series, events: pd.DataFrame, window: int = 20
) -> pd.DataFrame:
    """Correlation of two daily series inside each event window vs the full sample:
    a flip of sign is the relation breaking in that event."""
    d = pd.concat([x, y], axis=1).dropna()
    full = float(d.iloc[:, 0].corr(d.iloc[:, 1]))
    rows = []
    for _, ev in events.iterrows():
        pos = d.index.searchsorted(pd.Timestamp(ev["date"]))
        seg = d.iloc[max(0, pos - window) : pos + window + 1]
        if len(seg) < 10:
            continue
        c = float(seg.iloc[:, 0].corr(seg.iloc[:, 1]))
        rows.append(
            {
                "event": ev["name"],
                "corr": c,
                "full": full,
                "flipped": bool(np.sign(c) != np.sign(full)),
            }
        )
    return pd.DataFrame(rows).set_index("event") if rows else pd.DataFrame()


def by_regime(series: pd.Series, regimes: pd.DataFrame) -> pd.DataFrame:
    """Mean, sd and count of a daily series inside and outside each regime state."""
    s = pd.Series(series)
    rows = []
    for name in regimes.columns:
        st = regimes[name].reindex(s.index)
        inside, outside = s[st == 1].dropna(), s[st == 0].dropna()
        rows.append(
            {
                "regime": name,
                "mean_in": inside.mean(),
                "sd_in": inside.std(),
                "n_in": len(inside),
                "mean_out": outside.mean(),
                "sd_out": outside.std(),
                "n_out": len(outside),
            }
        )
    return pd.DataFrame(rows).set_index("regime")


def rolling_stats(series: pd.Series, window: int = 252) -> pd.DataFrame:
    s = pd.Series(series)
    return pd.DataFrame(
        {
            "mean": s.rolling(window, min_periods=window // 2).mean(),
            "sd": s.rolling(window, min_periods=window // 2).std(),
        }
    )


def cusum(series: pd.Series) -> Dict[str, object]:
    """CUSUM test of a constant mean: sup |S_k| / (sigma sqrt n), against the Brownian
    bridge (5% critical value 1.358). Uses a long-run (NW) sigma so persistence does not
    fake a break."""
    s = pd.Series(series).dropna()
    n = len(s)
    dev = s - s.mean()
    path = dev.cumsum()
    sigma = mean_nw(s)["se"] * np.sqrt(n)
    stat = float(path.abs().max() / (sigma * np.sqrt(n))) if sigma > 0 else float("nan")
    # Kolmogorov distribution tail for the sup of a Brownian bridge
    p = (
        float(
            2
            * sum(
                (-1) ** (k - 1) * np.exp(-2 * k * k * stat * stat)
                for k in range(1, 101)
            )
        )
        if np.isfinite(stat)
        else float("nan")
    )
    return {
        "stat": stat,
        "p_value": min(max(p, 0.0), 1.0),
        "crit_5pct": 1.358,
        "argmax": path.abs().idxmax().date() if n else None,
        "path": path,
    }


def mean_breaks(
    series: pd.Series, max_breaks: int = 3, min_size: int = 252
) -> Dict[str, object]:
    """Breaks in the mean by binary segmentation, each kept only if it lowers the BIC
    (a light stand-in for Bai-Perron). Returns the break dates and the segment means."""
    s = pd.Series(series).dropna()
    x = s.to_numpy()
    n = len(x)
    if n < 2 * min_size:
        return {"breaks": [], "segments": pd.DataFrame()}
    var = float(np.var(x)) or 1e-12

    def best_split(lo: int, hi: int):
        seg = x[lo:hi]
        if len(seg) < 2 * min_size:
            return None
        cs = np.cumsum(seg)
        total = cs[-1]
        k = np.arange(min_size, len(seg) - min_size + 1)
        left = cs[k - 1] / k
        right = (total - cs[k - 1]) / (len(seg) - k)
        gain = k * (len(seg) - k) / len(seg) * (left - right) ** 2
        j = int(np.argmax(gain))
        return lo + int(k[j]), float(gain[j])

    cuts = [0, n]
    for _ in range(max_breaks):
        cands = [best_split(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
        cands = [c for c in cands if c]
        if not cands:
            break
        pos, gain = max(cands, key=lambda c: c[1])
        # BIC: keep the break if the RSS drop beats the penalty for 2 more parameters
        if gain / var <= 2 * np.log(n):
            break
        cuts = sorted(cuts + [pos])
    breaks = [s.index[c].date() for c in cuts[1:-1]]
    segs = [
        {
            "start": s.index[a].date(),
            "end": s.index[b - 1].date(),
            "mean": float(x[a:b].mean()),
            "n": b - a,
        }
        for a, b in zip(cuts[:-1], cuts[1:])
    ]
    return {"breaks": breaks, "segments": pd.DataFrame(segs)}


# =============================================================== P5 multi-asset rotation


def rank_persistence(
    score: Frame, lags: Sequence[int] = (1, 5, 21, 63)
) -> pd.DataFrame:
    """Mean cross-sectional Spearman between the ranking at t and at t-lag, with its NW t.
    Zero is a ranking that reshuffles at random."""
    rows = []
    for lag in lags:
        c = row_spearman(score, score.shift(lag), min_names=3)
        r = mean_nw(c.dropna(), lags=lag)
        rows.append({"lag": lag, "mean_rank_corr": r["mean"], "t": r["t"], "n": r["n"]})
    return pd.DataFrame(rows).set_index("lag")


def leader_tenure(score: Frame, top: float = 1 / 3) -> Dict[str, object]:
    """How long a name stays in the top bucket once it gets there (spell lengths, sessions)."""
    rk = xs_rank(score)
    inside = rk >= 1 - top
    spells = []
    for col in inside.columns:
        s = inside[col].where(rk[col].notna())
        run = 0
        for v in s.to_numpy():
            if v is True or v == 1.0:
                run += 1
            elif run:
                spells.append(run)
                run = 0
        if run:
            spells.append(run)
    sp = pd.Series(spells, dtype=float)
    return {
        "spells": sp,
        "mean": float(sp.mean()) if len(sp) else float("nan"),
        "median": float(sp.median()) if len(sp) else float("nan"),
    }


def rotation_cycle(spread: pd.Series, max_lag: int = 252) -> Dict[str, object]:
    """ACF and the dominant period (periodogram peak) of a top-minus-bottom spread series."""
    s = pd.Series(spread).dropna()
    ac = pd.Series(
        {k: s.autocorr(k) for k in range(1, min(max_lag, len(s) // 3))}, name="acf"
    )
    x = (s - s.mean()).to_numpy()
    power = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x))
    ok = (freqs > 0) & (1 / np.where(freqs > 0, freqs, np.inf) <= max_lag)
    period = float(1 / freqs[ok][np.argmax(power[ok])]) if ok.any() else float("nan")
    return {"acf": ac, "dominant_period": period}


def tercile_spread(returns: Frame, score: Frame) -> pd.Series:
    """Same-day return of the top third minus the bottom third of a ranking lagged one day.

    Rank by a **return** (e.g. trailing 21-session return) to see how the universe rotates.
    Never pass the card's signal as ``score``: a spread sorted on the signal and measured on
    later returns is a forward return grouped by the signal, i.e. a P7 look.
    """
    rk = xs_rank(score.shift(1))
    top = returns.where(rk >= 2 / 3).mean(axis=1)
    bot = returns.where(rk <= 1 / 3).mean(axis=1)
    return (top - bot).rename("tercile_spread")


def pca_stability(
    returns: Frame, n: int = 3, window: int = 756, step: int = 63
) -> Dict[str, pd.DataFrame]:
    """Rolling PCA of the return panel: share explained by the first ``n`` components
    (absorption ratio) and the stability of PC1's loadings (|cosine| to the previous window).
    """
    r = returns.dropna(how="all")
    rows, prev = [], None
    for end in range(window, len(r) + 1, step):
        seg = (
            r.iloc[end - window : end].dropna(axis=1, thresh=int(window * 0.9)).dropna()
        )
        if seg.shape[1] < n + 1 or len(seg) < window // 2:
            continue
        z = (seg - seg.mean()) / seg.std()
        vals, vecs = np.linalg.eigh(np.cov(z.to_numpy().T))
        order = np.argsort(vals)[::-1]
        vals, vecs = vals[order], vecs[:, order]
        pc1 = pd.Series(vecs[:, 0], index=seg.columns)
        stab = np.nan
        if prev is not None:
            common = pc1.index.intersection(prev.index)
            a, b = pc1[common], prev[common]
            stab = float(abs(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b)))
        prev = pc1
        rec = {"date": r.index[end - 1], "pc1_stability": stab}
        for i in range(n):
            rec[f"explained_{i + 1}"] = float(vals[i] / vals.sum())
        rows.append(rec)
    return {"rolling": pd.DataFrame(rows).set_index("date") if rows else pd.DataFrame()}


# =============================================================== P6 futures curve


def curve_metrics(curve: Frame, days_between: float = 30.0) -> pd.DataFrame:
    """Front-back spread, log slope and annualised roll yield from a date × tenor frame
    (columns ordered front first). Contango: the next contract above the front."""
    f1, f2 = curve.iloc[:, 0], curve.iloc[:, 1]
    slope = np.log(f2 / f1)
    return pd.DataFrame(
        {
            "front_back": f2 - f1,
            "log_slope": slope,
            "roll_yield_ann": -slope * 365.0 / days_between,
            "contango": (slope > 0).astype(float).where(slope.notna()),
        }
    )


def curve_pca(curve: Frame) -> Dict[str, object]:
    """PCA of daily log changes across tenors: level / slope / curvature shares and loadings."""
    d = np.log(curve).diff().dropna()
    vals, vecs = np.linalg.eigh(np.cov(d.to_numpy().T))
    order = np.argsort(vals)[::-1]
    vals, vecs = vals[order], vecs[:, order]
    k = min(3, len(vals))
    return {
        "explained": pd.Series(
            vals[:k] / vals.sum(), index=["level", "slope", "curvature"][:k]
        ),
        "loadings": pd.DataFrame(
            vecs[:, :k],
            index=curve.columns,
            columns=["level", "slope", "curvature"][:k],
        ),
    }


def curve_snapshots(curve: Frame, dates: Iterable) -> pd.DataFrame:
    """The curve on (or just before) each date."""
    rows = {}
    for dte in dates:
        sub = curve.loc[: pd.Timestamp(dte)]
        if len(sub):
            rows[sub.index[-1].date()] = sub.iloc[-1]
    return pd.DataFrame(rows).T


# =============================================================== P8 redundancy


def trailing_vol(returns: Frame, window: int = 252) -> Frame:
    return returns.rolling(window, min_periods=window // 2).std() * np.sqrt(252)


def trailing_beta(returns: Frame, market: pd.Series, window: int = 252) -> Frame:
    cov = returns.rolling(window, min_periods=window // 2).cov(market)
    var = market.rolling(window, min_periods=window // 2).var()
    return cov.div(var, axis=0)


def momentum_12_1(close: Frame) -> Frame:
    return close.shift(21) / close.shift(252) - 1


def redundancy(
    score: Frame,
    characteristics: Mapping[str, Frame],
    classes: Optional[Mapping[str, str]] = None,
    min_names: int = 5,
) -> Dict[str, object]:
    """P8: is the signal more than known traits?

    - per-date cross-sectional Spearman of the score with each characteristic (mean, NW t,
      share of dates with |corr| > 0.5);
    - residual share: per date, regress the score's ranks on the characteristics' ranks
      (plus asset-class dummies when ``classes`` maps asset → class) and keep the residual
      variance over the total; 1 = nothing explained, 0 = a relabelled trait.
    For a time-series signal (one column) the per-date correlation is not defined; use
    :func:`redundancy_ts` instead.
    """
    rows = []
    for name, ch in characteristics.items():
        c = row_spearman(score, ch, min_names=min_names).dropna()
        r = mean_nw(c, lags=21)
        rows.append(
            {
                "characteristic": name,
                "mean_rank_corr": r["mean"],
                "t": r["t"],
                "share_abs_gt_0_5": float((c.abs() > 0.5).mean()) if len(c) else np.nan,
                "n_dates": r["n"],
            }
        )
    table = pd.DataFrame(rows).set_index("characteristic") if rows else pd.DataFrame()

    ranks = {k: xs_rank(v.reindex_like(score)) for k, v in characteristics.items()}
    sr = xs_rank(score)
    dummies = None
    if classes:
        cls = pd.Series(classes).reindex(score.columns)
        dummies = pd.get_dummies(cls, drop_first=True, dtype=float)
    resid_share = []
    for dte in sr.index[::5]:
        y = sr.loc[dte]
        cols = [ranks[k].loc[dte].rename(k) for k in ranks]
        X = pd.concat(cols, axis=1) if cols else pd.DataFrame(index=y.index)
        if dummies is not None:
            X = pd.concat([X, dummies], axis=1)
        d = pd.concat([y.rename("y"), X], axis=1).dropna()
        if len(d) < max(min_names, d.shape[1] + 2):
            continue
        A = np.column_stack([np.ones(len(d)), d.drop(columns="y").to_numpy()])
        coef, *_ = np.linalg.lstsq(A, d["y"].to_numpy(), rcond=None)
        res = d["y"].to_numpy() - A @ coef
        tot = float(((d["y"] - d["y"].mean()) ** 2).sum())
        if tot > 0:
            resid_share.append((dte, float((res**2).sum() / tot)))
    rs = pd.Series(dict(resid_share), name="residual_share")
    return {
        "table": table,
        "residual_share": rs,
        "residual_share_mean": float(rs.mean()) if len(rs) else float("nan"),
    }


def redundancy_ts(score: pd.Series, others: Mapping[str, pd.Series]) -> pd.DataFrame:
    """P8 for a time-series signal: correlation of the score (levels and changes) with
    each other series, and the R² of the score on all of them."""
    s = pd.Series(score)
    rows = []
    for name, o in others.items():
        d = pd.concat([s, o], axis=1).dropna()
        rows.append(
            {
                "series": name,
                "corr_level": float(d.iloc[:, 0].corr(d.iloc[:, 1])),
                "corr_change": float(d.iloc[:, 0].diff().corr(d.iloc[:, 1].diff())),
                "n": len(d),
            }
        )
    out = pd.DataFrame(rows).set_index("series")
    d = pd.concat(
        [s.rename("y")] + [pd.Series(o).rename(k) for k, o in others.items()], axis=1
    ).dropna()
    if len(d) > d.shape[1] + 2:
        A = np.column_stack([np.ones(len(d)), d.drop(columns="y").to_numpy()])
        coef, *_ = np.linalg.lstsq(A, d["y"].to_numpy(), rcond=None)
        res = d["y"].to_numpy() - A @ coef
        out.attrs["r2_all"] = 1 - float(
            (res**2).sum() / ((d["y"] - d["y"].mean()) ** 2).sum()
        )
    return out


__all__ = [
    "acf",
    "adf",
    "audit",
    "beta_hac",
    "beta_stability",
    "by_regime",
    "calendar_effects",
    "coverage",
    "curve_metrics",
    "curve_pca",
    "curve_snapshots",
    "cusum",
    "distribution",
    "duplicates",
    "event_corr",
    "event_windows",
    "exceedance_corr",
    "leader_tenure",
    "mean_breaks",
    "missing_structure",
    "momentum_12_1",
    "pca_stability",
    "rank_persistence",
    "redundancy",
    "redundancy_ts",
    "rolling_beta",
    "rolling_stats",
    "rotation_cycle",
    "scale_dispersion",
    "second_source",
    "sentinels",
    "survivorship",
    "tail_beta",
    "tercile_spread",
    "trailing_beta",
    "trailing_vol",
    "xs_dispersion",
]
