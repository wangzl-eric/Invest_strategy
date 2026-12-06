# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Feature family (A), time-series momentum, and the stop checks (G) scale and (K) change frequency.

plan.md s.3. Everything at date t uses data to the close of t. No label is read.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_a.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_a.py check    # real features
"""

from __future__ import annotations

import json
import sys

import base  # first: it puts the G49 and G52 study folders on the path
import numpy as np
import pandas as pd
import walk

HORIZONS = (21, 63, 126, 252)
MACD = ((8, 24), (16, 48), (32, 96))
AGE_CAP = 4.0
OWN_MIN = 756  # values an ETF needs before its own z-score exists
G_BAND = (0.8, 1.25)
# return-like features: in sigma units, so their spread must not depend on the ETF's volatility
RETURN_LIKE = (
    *(f"mom{h}" for h in HORIZONS),
    "mom12_1",
    *(f"macd{f}_{s}" for f, s in MACD),
    "high252",
    "turn63_252",
    "stretch",
    "event_move",
)


def own_z(x):
    """The one conversion of a return-like feature that fails (G): its ETF's own expanding z-score."""
    past = x.expanding(min_periods=OWN_MIN)
    return (x - past.mean()) / past.std().where(past.std() > 0)


def momentum(tr: pd.Series) -> pd.DataFrame:
    """(A) for one ETF's total return index (no gaps)."""
    r = np.log(tr).diff()
    sigma = walk.daily_vol(r)
    log = np.log(tr)
    out = {}
    for h in HORIZONS:
        out[f"mom{h}"] = (log - log.shift(h)) / (sigma * np.sqrt(h))
    out["mom12_1"] = (log.shift(21) - log.shift(252)) / (sigma * np.sqrt(231))
    for f, s in MACD:
        fast = log.ewm(span=f, min_periods=s).mean()
        slow = log.ewm(span=s, min_periods=s).mean()
        out[f"macd{f}_{s}"] = (fast - slow) / (sigma * np.sqrt(s))
    # distance to the 252-session high, as the ETF's own expanding z-score (plan s.12 F, lead 2026-12-04)
    high = (log - log.rolling(252, min_periods=252).max()) / (sigma * np.sqrt(252))
    out["high252"] = own_z(high)
    sign = np.sign(out["mom63"])
    flips = (sign != sign.shift(1)) & sign.notna()
    age = sign.groupby(flips.cumsum()).cumcount().where(sign.notna())
    out["age63"] = (age / 63).clip(upper=AGE_CAP)
    out["turn63_252"] = out["mom63"] - out["mom252"]
    # the G49 trend feature set without a side (G49 plan s.7). Its mom21 equals mom21 above and its vol
    # level is replaced by vol_rel (plan s.3 G)
    state = walk.series_state(tr, base.feats.D_FFD)
    out["trend_age"] = state["trend_age"]
    out["stretch"] = state["stretch_u"]
    out["vol_chg"] = state["vol_chg"]
    out["fracdiff"] = state["fd_z"]
    # G49's event move was the size of the CUSUM move that raised the event; every session is an event
    # here, so it is the one-session move in sigma units
    out["event_move"] = r / sigma
    lnsig = np.log(sigma)
    out["vol_rel"] = lnsig - lnsig.expanding(min_periods=walk.VOL_MIN).mean()
    out["vol_mean"] = lnsig.expanding(min_periods=walk.VOL_MIN).mean()
    return pd.DataFrame(out, index=tr.index)


def panels(tr: pd.DataFrame) -> dict:
    """name -> date x ticker."""
    per = {t: momentum(tr[t].dropna()) for t in tr.columns}
    names = next(iter(per.values())).columns
    return {
        n: pd.DataFrame({t: per[t][n] for t in tr.columns}, index=tr.index)
        for n in names
    }


def scale_check(
    features: dict, sigma: pd.DataFrame, eligible: pd.DataFrame, names=RETURN_LIKE
) -> dict:
    """(G): mean over dates of std(high-vol third) / std(low-vol third) of each return-like feature."""
    vol = sigma.where(eligible)
    out = {}
    for name in names:
        x = features[name].where(eligible)
        rank = vol.where(x.notna()).rank(axis=1, pct=True)
        high, low = x.where(rank > 2 / 3), x.where(rank <= 1 / 3)
        ok = (high.count(axis=1) >= 5) & (low.count(axis=1) >= 5)
        ratio = (high.std(axis=1) / low.std(axis=1))[ok]
        out[name] = float(ratio.replace([np.inf, -np.inf], np.nan).mean())
    return out


def change_share(features: dict, eligible: pd.DataFrame) -> dict:
    """(K): share of sampled ETF-days on which the value differs from the previous session's."""
    out = {}
    for name, x in features.items():
        both = eligible & x.notna() & x.shift(1).notna()
        out[name] = float(
            ((x != x.shift(1)) & both).to_numpy().sum() / both.to_numpy().sum()
        )
    return out


def stops(scale: dict, change: dict) -> list:
    """Names that stop the run. Monthly or slower means a change on at most 1 session in 21."""
    bad = [
        f"G {n} {v:.3f}" for n, v in scale.items() if not G_BAND[0] <= v <= G_BAND[1]
    ]
    bad += [f"K {n} {v:.3f}" for n, v in change.items() if v <= 1 / 21]
    return bad


def selftest() -> None:
    """Made-up panel with very different volatilities: sigma units pass (G), raw units are caught."""
    rng = np.random.default_rng(walk.SEED)
    n, k = 2500, 30
    vol = np.geomspace(0.0008, 0.03, k)
    dates = pd.bdate_range("2005-01-03", periods=n)
    names = [f"E{i:02d}" for i in range(k)]
    tr = pd.DataFrame(
        np.exp(np.cumsum(rng.standard_normal((n, k)) * vol, axis=0)),
        index=dates,
        columns=names,
    )
    data = base.derive(tr, pd.Series(0.0, index=dates))
    feats_ = panels(tr)
    eligible = data["eligible"]
    assert (
        int(feats_["high252"]["E00"].notna().to_numpy().argmax()) == 251 + OWN_MIN - 1
    )
    scale = scale_check(feats_, data["sigma"], eligible)
    change = change_share(feats_, eligible)
    assert not stops(scale, change), stops(scale, change)
    raw = {"mom21": np.log(tr / tr.shift(21))}
    assert stops(
        scale_check(raw, data["sigma"], eligible, ("mom21",)), {}
    ), "raw units must stop the run"
    monthly = {"m": tr.resample("ME").last().reindex(dates, method="ffill")}
    assert stops(
        {}, change_share(monthly, eligible)
    ), "a month-end value must stop the run"
    # no look-ahead: cutting the panel does not move earlier values
    cut = panels(tr.iloc[:1800])
    for name, frame in cut.items():
        assert np.allclose(
            frame, feats_[name].iloc[:1800], equal_nan=True, atol=1e-9
        ), name
    print("selftest ok; (G) ratios", {n: round(v, 2) for n, v in scale.items()})


def check() -> None:
    """Real features to the train clock; (G) and (K) only, dates 2006-2021."""
    data = base.load(base.CLOCK_TRAIN)
    feats_ = panels(data["tr"])
    eligible = data["eligible"].loc[base.FIRST_STUDY :]
    feats_ = {n: x.loc[base.FIRST_STUDY :] for n, x in feats_.items()}
    scale = scale_check(feats_, data["sigma"].loc[base.FIRST_STUDY :], eligible)
    change = change_share(feats_, eligible)
    out = {
        "family": "A and the G49 trend set",
        "dates": [base.FIRST_STUDY, base.CLOCK_TRAIN],
        "band": G_BAND,
        "scale_ratio": {n: round(v, 4) for n, v in scale.items()},
        "change_share": {n: round(v, 4) for n, v in change.items()},
        "missing_share": {
            n: round(
                float(
                    (x.isna() & eligible).to_numpy().sum() / eligible.to_numpy().sum()
                ),
                4,
            )
            for n, x in feats_.items()
        },
        "stops": stops(scale, change),
    }
    (base.HERE / "data" / "checks_a.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))
    if out["stops"]:
        sys.exit("stop (plan.md s.3): " + "; ".join(out["stops"]))


if __name__ == "__main__":
    {"selftest": selftest, "check": check}[sys.argv[1]]()
