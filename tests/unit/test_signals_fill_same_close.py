"""``fill: same_close`` (G261): an ETF screen that trades at the close of the score's date. Made-up prices only."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals import evaluate as E
from alpha_research.signals import registry
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.spec import SignalInput, SignalManifest

pytestmark = pytest.mark.unit

SESSIONS = pd.bdate_range("2022-01-03", periods=320)
ETFS = ["SPY", "IWM"]
#: decision days D; the score sits on the session before each
DECISION = SESSIONS[70::35]
FLAG = SESSIONS[SESSIONS.get_indexer(DECISION) - 1]


def _manifest(**over) -> SignalManifest:
    spec = dict(
        signal_id="made_up_close",
        family="flow_positioning",
        kind="direction",
        scope="time_series",
        primary_horizon=1,
        rebalance_days=1,
        signal_fn="made_up",
        inputs=[
            SignalInput(kind="etf_bars", ids=ETFS),
            SignalInput(kind="macro_calendar", ids=["FOMC"]),
        ],
        target_universe=ETFS,
        fill="same_close",
    )
    spec.update(over)
    return SignalManifest(**spec)


def _bundle(
    night_before=0.0, day=0.0, night_after=0.0, noise=0.0, seed=1
) -> SignalBundle:
    """Opens and closes with a move around each decision day D (no dividends, so tr = close)."""
    rng = np.random.default_rng(seed)
    opens = pd.DataFrame(index=SESSIONS, columns=ETFS, dtype=float)
    closes = opens.copy()
    last = np.full(len(ETFS), 100.0)
    for i, d in enumerate(SESSIONS):
        gap = night_before * (d in DECISION) + night_after * (
            i > 0 and SESSIONS[i - 1] in DECISION
        )
        o = last * (1 + gap + noise * rng.standard_normal(len(ETFS)))
        last = o * (1 + day * (d in DECISION) + noise * rng.standard_normal(len(ETFS)))
        opens.loc[d], closes.loc[d] = o, last
    event = pd.DataFrame(
        {"FOMC": range(len(DECISION))}, index=DECISION - pd.offsets.BDay(5), dtype=float
    )
    return SignalBundle(
        research_clock=SESSIONS[-1],
        data={
            "etf_bars": {"open": opens, "close": closes, "tr_index": closes.copy()},
            "macro_calendar": {"event_day": event},
        },
    )


def _scores() -> pd.DataFrame:
    s = pd.DataFrame(0.0, index=SESSIONS, columns=ETFS)
    s.loc[FLAG] = 1.0
    return s


def _book(bundle, fill) -> pd.DataFrame:
    frames = {}
    E.evaluate(
        _manifest(fill=fill),
        bundle,
        _scores(),
        cost_bps=0.0,
        capture=frames.__setitem__,
    )
    return frames["portfolio_signal"]


@pytest.mark.parametrize(
    "move, same_close, next_open",
    [("night_before", 0.01, 0.0), ("day", 0.01, 0.01), ("night_after", 0.0, 0.01)],
)
def test_the_two_fills_hold_different_nights(move, same_close, next_open):
    bundle = _bundle(**{move: 0.01})
    for fill, want in (("same_close", same_close), ("next_open", next_open)):
        gross = _book(bundle, fill)["gross"]
        assert gross.sum() == pytest.approx(want * len(DECISION)), fill


def test_the_return_is_booked_on_the_decision_day():
    gross = _book(_bundle(day=0.01), "same_close")["gross"]
    assert list(gross[gross.abs() > 1e-12].index) == list(DECISION)


def test_the_signal_function_sees_prices_to_the_session_before(monkeypatch):
    monkeypatch.setattr(
        registry, "resolve_signal_fn", lambda name: lambda b, p: b.etf("tr_index")
    )
    bundle = _bundle(noise=0.01)
    seen = registry.compute_scores(_manifest(), bundle)
    pd.testing.assert_frame_equal(
        seen, bundle.etf("tr_index").shift(1), check_freq=False
    )
    plain = registry.compute_scores(_manifest(fill="next_open"), bundle)
    pd.testing.assert_frame_equal(plain, bundle.etf("tr_index"), check_freq=False)
    lagged = bundle.lag_market_data()
    pd.testing.assert_frame_equal(
        lagged.get("macro_calendar", "event_day"),
        bundle.get("macro_calendar", "event_day"),
    )


def test_a_price_known_only_at_t_changes_no_weight_set_at_t():
    """Every book's turnover to t+1 (the trade decided at t) is the same with another close at t."""
    bundle = _bundle(noise=0.01)
    t = FLAG[-1]
    other = {f: frame.copy() for f, frame in bundle.data["etf_bars"].items()}
    other["tr_index"].loc[t, "SPY"] *= 1.2
    other["close"].loc[t, "SPY"] *= 1.2
    changed = SignalBundle(
        research_clock=SESSIONS[-1], data={**bundle.data, "etf_bars": other}
    )
    runs = []
    for b in (bundle, changed):
        frames = {}
        E.evaluate(_manifest(), b, _scores(), cost_bps=1.0, capture=frames.__setitem__)
        runs.append(frames)
    books = [k for k in runs[0] if k.startswith("portfolio_")]
    assert len(books) >= 3
    upto = SESSIONS[SESSIONS.get_loc(t) + 1]
    for k in books:
        pd.testing.assert_series_equal(
            runs[0][k]["turnover"][:upto], runs[1][k]["turnover"][:upto]
        )


@pytest.mark.parametrize(
    "over, message",
    [
        ({"inputs": [SignalInput(kind="etf_bars", ids=ETFS)]}, "macro_calendar"),
        ({"params": {"before_open": ["CPI"]}}, "before_open"),
        (
            {
                "inputs": [
                    SignalInput(kind="etf_bars", ids=ETFS),
                    SignalInput(kind="macro_calendar", ids=["FOMC"]),
                    SignalInput(kind="fred", ids=["DGS10"]),
                ]
            },
            "DTB3",
        ),
    ],
)
def test_same_close_is_refused_where_it_is_not_built(over, message):
    with pytest.raises(ValueError, match=message):
        _manifest(**over)


def test_only_same_close_enters_the_hash_and_the_yaml():
    plain, close = _manifest(fill="next_open"), _manifest()
    spec = plain.model_dump()
    spec.pop("fill")
    assert SignalManifest(**spec).spec_hash() == plain.spec_hash() != close.spec_hash()
    assert "fill" not in plain.to_yaml()
    assert "fill: same_close" in close.to_yaml()
    assert (plain.fill_delay, close.fill_delay) == (1, 0)
