# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (plan s.12 BH item 1; BE item 3 no. 1; lead 12:08).
"""The raw-unit columns of plan step 9 item 5 (s.12 BH item 1): the named features without the division by sigma.

(A) mom21/63/126/252 and mom12_1 as log-return differences, the three MACDs as fast minus slow, high252 as the log
distance to the 252-session high (still the ETF's own expanding z-score); (C) rank21 and rank12_1 ranked on those raw
returns; (B) value as the raw 1,260-session reversal (still its own z-score) and carry_rank on the carry not divided
by sigma; (E) dispersion of raw 21-session log returns. Columns made from these follow (turn63_252, mom252_mean,
carry_mean here; the logistic model's class x momentum and VR x momentum terms in ``panel.matrices``). Every other
column is the main run's, unchanged. Each raw column keeps the main column's missing pattern, so the events, the
training rows and every missing flag are the main run's; only the values differ.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_raw.py selftest
"""

from __future__ import annotations

import sys

import base  # first: it puts the G49 and G52 study folders on the path
import features_a
import features_b
import features_c
import numpy as np
import pandas as pd
import walk

OWN = (
    "mom21",
    "mom63",
    "mom126",
    "mom252",
    "mom12_1",
    "macd8_24",
    "macd16_48",
    "macd32_96",
    "high252",
    "turn63_252",
    "mom252_mean",
    "rank21",
    "rank12_1",
    "value",
    "carry_rank",
    "carry_mean",
)
MARKET = ("dispersion",)


def momentum_raw(tr: pd.Series) -> pd.DataFrame:
    """``features_a.momentum``'s named (A) columns for one ETF, without the division by sigma."""
    log = np.log(tr)
    out = {f"mom{h}": log - log.shift(h) for h in features_a.HORIZONS}
    out["mom12_1"] = log.shift(21) - log.shift(252)
    for f, s in features_a.MACD:
        fast = log.ewm(span=f, min_periods=s).mean()
        slow = log.ewm(span=s, min_periods=s).mean()
        out[f"macd{f}_{s}"] = fast - slow
    out["high252"] = features_a.own_z(log - log.rolling(252, min_periods=252).max())
    out["turn63_252"] = out["mom63"] - out["mom252"]
    return pd.DataFrame(out, index=tr.index)


def raw_columns(built: dict, carry: pd.DataFrame) -> tuple:
    """(own columns, market columns) in raw units, before the main run's missing pattern is put on them."""
    tr, sigma, classes = built["data"]["tr"], built["data"]["sigma"], built["classes"]
    per = {t: momentum_raw(tr[t].dropna()) for t in tr.columns}
    names = next(iter(per.values())).columns
    a = {
        n: pd.DataFrame({t: per[t][n] for t in tr.columns}, index=tr.index)
        for n in names
    }
    log = np.log(tr)
    rank = features_c.class_rank(carry.where(tr.notna()), classes)
    own = {
        **a,
        "mom252_mean": a["mom252"]
        .expanding(min_periods=walk.VOL_MIN)
        .mean()
        .where(tr.notna()),
        "rank21": features_c.class_rank(a["mom21"], classes),
        "rank12_1": features_c.class_rank(a["mom12_1"], classes),
        "value": features_a.own_z(-(log - log.shift(features_b.VALUE_DAYS))),
        "carry_rank": rank,
        "carry_mean": rank.expanding(min_periods=walk.VOL_MIN).mean().where(tr.notna()),
    }
    unit = np.log(tr / tr.shift(21)).where(sigma.notna())
    market = {"dispersion": unit.std(axis=1).where(unit.count(axis=1) >= 10)}
    return own, market


def to_raw(built: dict, ext: dict) -> dict:
    """A copy of ``built`` (``panel.assemble``'s output) with the s.12 BH item 1 columns in raw units."""
    own, market = raw_columns(built, ext["carry"][0])
    assert set(own) == set(OWN) and set(market) == set(MARKET)
    out = dict(built)
    out["own"] = dict(built["own"])
    for n in OWN:
        out["own"][n] = own[n].where(built["own"][n].notna())
    out["market"] = built["market"].copy()
    for n in MARKET:
        out["market"][n] = market[n].where(built["market"][n].notna())
    return out


def selftest() -> None:
    """On made-up prices: the raw columns equal the main ones times sigma where that is the only change, keep the
    main missing pattern, and leave every other column untouched."""
    rng = np.random.default_rng(0)
    cal = pd.bdate_range("2000-01-03", periods=2200)
    tickers = [f"E{i:02d}" for i in range(12)]
    r = rng.normal(0.0002, 0.01, (len(cal), len(tickers)))
    tr = pd.DataFrame(np.exp(np.cumsum(r, axis=0)), index=cal, columns=tickers)
    tr.iloc[:300, 3] = np.nan  # a late listing
    sigma = tr.apply(lambda c: walk.daily_vol(np.log(c.dropna()).diff()).reindex(cal))
    classes = {t: ("a" if i < 6 else "b") for i, t in enumerate(tickers)}
    a = features_a.panels(tr)
    carry = pd.DataFrame(rng.normal(0.02, 0.01, tr.shape), index=cal, columns=tickers)
    main_rank = features_c.class_rank(
        (carry / (sigma * np.sqrt(base.YEAR))).where(tr.notna()), classes
    )
    unit = np.log(tr / tr.shift(21)) / (sigma * np.sqrt(21))
    built = {
        "data": {"tr": tr, "sigma": sigma},
        "classes": classes,
        "own": {
            **a,
            "mom252_mean": a["mom252"].expanding(min_periods=walk.VOL_MIN).mean(),
            "rank21": features_c.class_rank(a["mom21"], classes),
            "rank12_1": features_c.class_rank(a["mom12_1"], classes),
            "value": features_a.own_z(
                -(np.log(tr) - np.log(tr).shift(features_b.VALUE_DAYS))
                / (sigma * np.sqrt(features_b.VALUE_DAYS))
            ),
            "carry_rank": main_rank,
            "carry_mean": main_rank.expanding(min_periods=walk.VOL_MIN).mean(),
        },
        "market": pd.DataFrame(
            {"dispersion": unit.std(axis=1).where(unit.count(axis=1) >= 10)}, index=cal
        ),
    }
    raw = to_raw(built, {"carry": (carry, None)})
    for n in built["own"]:
        same = built["own"][n].notna().equals(raw["own"][n].notna())
        assert same, f"{n}: the missing pattern moved"
    for n in ("vol_rel", "fracdiff", "stretch", "event_move", "age63"):
        assert raw["own"][n] is built["own"][n], f"{n} changed"

    def back_equal(name: str, scale: float) -> bool:
        ok = built["own"][name].notna().to_numpy()
        back = (raw["own"][name] / (sigma * scale)).to_numpy()[ok]
        return np.allclose(back, built["own"][name].to_numpy()[ok], atol=1e-12)

    for h in features_a.HORIZONS:
        assert back_equal(f"mom{h}", np.sqrt(h)), h
    assert back_equal("macd32_96", np.sqrt(96))
    # ranks on raw returns differ from ranks on sigma units somewhere, and stay inside -0.5..0.5
    ok = built["own"]["rank21"].notna().to_numpy()
    assert (raw["own"]["rank21"] != built["own"]["rank21"]).to_numpy()[ok].any()
    assert raw["own"]["rank21"].abs().max().max() <= 0.5
    d = raw["market"]["dispersion"]
    assert d.notna().equals(built["market"]["dispersion"].notna())
    assert not np.allclose(
        d.dropna(), built["market"]["dispersion"].dropna()
    ), "dispersion did not change"
    print("features_raw selftest ok")


if __name__ == "__main__":
    {"selftest": selftest}[sys.argv[1]]()
