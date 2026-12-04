# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Family (E), market state: one value per session, in both models.

plan.md s.3. Everything at date t is known at the close of t; the event counts use the published
schedule (scheduled events only). No label is read.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_e.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_e.py check    # real features
"""

from __future__ import annotations

import json
import sys

import base  # first: it puts the G49 and G52 study folders on the path
import features_a
import numpy as np
import pandas as pd

FRED = ["VIXCLS", "VXVCLS", "T10Y2Y", "BAA10Y", "DTWEXBGS"]
OPTIONS = ["rr25_30", "term_slope", "vrp"]  # ES, from 2010-06-07
EVENTS = ["FOMC", "CPI", "NFP"]
CORR_WIN = 63
HOLD = base.HOLD


def pairwise_corr(r: pd.DataFrame, window: int = CORR_WIN) -> pd.Series:
    """Mean correlation of every pair of ETFs with a full window of daily returns."""
    x = r.to_numpy()
    out = np.full(len(r), np.nan)
    for t in range(window - 1, len(r)):
        block = x[t - window + 1 : t + 1]
        block = block[:, np.isfinite(block).all(axis=0)]
        block = block - block.mean(axis=0)
        norm = np.sqrt((block**2).sum(axis=0))
        z = block[:, norm > 0] / norm[norm > 0]
        n = z.shape[1]
        if n >= 10:
            out[t] = ((z.sum(axis=1) ** 2).sum() - n) / (n * (n - 1))
    return pd.Series(out, index=r.index)


def event_counts(cal: pd.DatetimeIndex, events: pd.DataFrame) -> pd.DataFrame:
    """Scheduled events dated after t and no later than the HOLD-th session after t; NaN if past the end."""
    out = {}
    for name in EVENTS:
        days = np.sort(
            events.loc[
                (events["id"] == name) & events["scheduled"].astype(bool), "day"
            ].to_numpy()
        )
        upto = np.searchsorted(days, cal.to_numpy(), side="right")
        count = np.full(len(cal), np.nan)
        count[:-HOLD] = upto[HOLD:] - upto[:-HOLD]
        out[f"n_{name.lower()}"] = count
    return pd.DataFrame(out, index=cal)


def build(
    tr: pd.DataFrame,
    sigma: pd.DataFrame,
    macro: pd.DataFrame,
    options: pd.DataFrame,
    events: pd.DataFrame,
) -> pd.DataFrame:
    """``macro`` and ``options``: indexed by availability date; carried to the next session, never back."""
    cal = tr.index

    def onto(frame: pd.DataFrame) -> pd.DataFrame:
        return frame.reindex(cal.union(frame.index)).ffill(limit=10).reindex(cal)

    m, o = onto(macro), onto(options)
    vix = np.log(m["VIXCLS"].where(m["VIXCLS"] > 0))
    baa = m["BAA10Y"]
    usd = np.log(m["DTWEXBGS"])
    sma = tr.rolling(200, min_periods=200).mean()
    above = (tr > sma).where(sma.notna() & tr.notna())
    unit = np.log(tr / tr.shift(21)) / (sigma * np.sqrt(21))
    out = pd.DataFrame(
        {
            "ln_vix": vix,
            "vix_term": vix - np.log(m["VXVCLS"].where(m["VXVCLS"] > 0)),
            "curve": m["T10Y2Y"],
            "baa": baa,
            "dbaa": baa - baa.shift(21),
            "dusd": usd - usd.shift(21),
            "breadth": above.astype(float).mean(axis=1),
            "dispersion": unit.std(axis=1).where(unit.count(axis=1) >= 10),
            "pair_corr": pairwise_corr(np.log(tr).diff()),
        },
        index=cal,
    )
    return out.join(o[OPTIONS]).join(event_counts(cal, events))


def change_share(frame: pd.DataFrame) -> dict:
    """(K) for date-level features."""
    out = {}
    for name, x in frame.items():
        both = x.notna() & x.shift(1).notna()
        out[name] = float(((x != x.shift(1)) & both).sum() / both.sum())
    return out


def selftest() -> None:
    """Pairwise correlation and event counts against plain loops; later data cannot move earlier values."""
    rng = np.random.default_rng(1)
    cal = pd.bdate_range("2010-01-04", periods=600)
    common = rng.standard_normal((600, 1))
    r = pd.DataFrame(0.01 * (rng.standard_normal((600, 12)) + common), index=cal)
    got = pairwise_corr(r)
    c = r.iloc[200 - 62 : 201].corr().to_numpy()
    assert abs(got.iloc[200] - (c.sum() - 12) / (12 * 11)) < 1e-10
    days = pd.date_range("2010-01-08", periods=30, freq="28D")
    ev = pd.DataFrame({"id": "NFP", "scheduled": True, "day": days})
    ev = pd.concat(
        [ev, pd.DataFrame({"id": ["FOMC"], "scheduled": [False], "day": [cal[110]]})]
    )
    counts = event_counts(cal, ev)
    for t in (0, 100, 333):
        assert counts["n_nfp"].iloc[t] == sum(cal[t] < d <= cal[t + HOLD] for d in days)
    assert counts["n_fomc"].iloc[100] == 0 and np.isnan(counts["n_nfp"].iloc[-1])
    tr = np.exp(r.cumsum())
    sigma = base.derive(tr, pd.Series(0.0, index=cal))["sigma"]
    macro = pd.DataFrame(
        np.exp(0.01 * rng.standard_normal((600, 5)).cumsum(axis=0)),
        index=cal,
        columns=FRED,
    )
    options = pd.DataFrame(rng.standard_normal((600, 3)), index=cal, columns=OPTIONS)
    full = build(tr, sigma, macro, options, ev)
    cut = build(
        tr.iloc[:400], sigma.iloc[:400], macro.iloc[:400], options.iloc[:400], ev
    )
    same = [n for n in full.columns if not n.startswith("n_")]
    assert np.allclose(cut[same], full[same].iloc[:400], equal_nan=True)
    print("selftest ok")


def load_real(data: dict) -> pd.DataFrame:
    """Macro (PIT), ES option features and the event schedule to the clock of ``data``."""
    from alpha_research.quant_data import research
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    clock = str(data["tr"].index.max().date())
    macro = load_bundle(
        [SignalInput(kind="fred", ids=FRED)], research_clock=clock
    ).macro()
    options = research.load_wide(
        "option_features",
        ["ES"],
        "2010-01-01",
        clock,
        research_clock=clock,
        fields=OPTIONS,
    )
    options = pd.DataFrame({n: options[n]["ES"] for n in OPTIONS})
    events = research.load("events", EVENTS, "1999-01-01", clock, research_clock=clock)
    events = events.assign(day=pd.to_datetime(events["reference_date"]))
    assert max(macro.index.max(), options.index.max()) <= pd.Timestamp(clock)
    return build(data["tr"], data["sigma"], macro, options, events)


def check() -> None:
    """Real (E) to the train clock; (K) only (no cross-section, so (G) does not apply), dates 2006-2021."""
    data = base.load(base.CLOCK_TRAIN)
    full = load_real(data).loc[base.FIRST_STUDY :]
    change = change_share(full)
    out = {
        "family": "E, market state",
        "dates": [base.FIRST_STUDY, base.CLOCK_TRAIN],
        "change_share": {n: round(v, 4) for n, v in change.items()},
        "missing_share": {n: round(float(full[n].isna().mean()), 4) for n in full},
        "first_value": {n: str(full[n].first_valid_index().date()) for n in full},
        "stops": features_a.stops({}, change),
    }
    (base.HERE / "data" / "checks_e.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))
    if out["stops"]:
        sys.exit("stop (plan.md s.3): " + "; ".join(out["stops"]))


if __name__ == "__main__":
    {"selftest": selftest, "check": check}[sys.argv[1]]()
