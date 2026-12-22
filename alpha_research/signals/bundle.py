"""The data a ``signal_fn`` sees: point-in-time frames cut at the research clock.

A :class:`SignalBundle` holds one wide frame per ``(kind, field)`` —
``DatetimeIndex x id`` — keyed by **availability date**: the day a value became
known, not the day it describes (``quant_data.lake`` re-keys every dataset that
carries ``*_available_at`` companions). One kind is keyed by its session instead:
``futures_returns``, a return already earned, whose settle is published before the
next session (:meth:`SignalBundle.futures`, G111). The ``research_clock`` is the embargo
cutoff: every frame is hard-truncated at it, so nothing after the clock can
reach a signal, and :meth:`SignalBundle.truncate` gives the view an earlier
clock would have had — the basis of the truncation-invariance test.

Loaders go through the research facade (``quant_data/research.py``): lake
only (no network), PIT, and refused unless the dataset is signed off; each
frame carries the sign-off ids in ``frame.attrs["verification"]``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Mapping, Optional, Sequence

import pandas as pd

from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.signals.spec import SignalInput, SignalManifest

#: Fields each kind exposes (wide frames, one per field).
KIND_FIELDS: Dict[str, tuple[str, ...]] = {
    "etf_bars": ("open", "high", "low", "close", "volume", "ret_total", "tr_index"),
    "fred": ("value",),
    # G69: scheduled FOMC / CPI / payroll releases, dated ahead; the release day as a day number
    "macro_calendar": ("event_day",),
    "treasury_auctions": (
        "offering_amt",
        "total_accepted",
        "soma_accepted",
        "public_accepted",
        "n_auctions",
    ),
    # G65: coupon auctions keyed by the announcement date; the auction date as a day number
    "treasury_auction_calendar": ("auction_day", "offering_amt"),
    "futures_curve": ("carry", "slope", "curvature", "roll_yield"),
    # UP-6: daily return of the contract held overnight (returns only, never levels)
    "futures_returns": ("ret",),
    "futures_range_vol": (
        "gap",
        "intraday",
        "parkinson_21",
        "garman_klass_21",
        "rogers_satchell_21",
        "rv_5m_21",
        "yang_zhang_21",
        "gap_vol_21",
        "overnight_share_21",
        "gap_z",
    ),
    "option_features": (
        "atm_iv_30",
        "atm_iv_90",
        "rr25_30",
        "bf25_30",
        "skew_30",
        "term_slope",
        "rv_21",
        "vrp",
    ),
}

Frames = Dict[str, pd.DataFrame]  # field -> wide frame
Loader = Callable[[List[str], pd.Timestamp, pd.Timestamp, QuantDataSettings], Frames]


@dataclass(frozen=True)
class SignalBundle:
    """Availability-keyed wide frames, every one truncated at ``research_clock``."""

    research_clock: pd.Timestamp
    data: Mapping[str, Mapping[str, pd.DataFrame]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        clock = pd.Timestamp(self.research_clock).normalize()
        object.__setattr__(self, "research_clock", clock)
        cut = {
            kind: {f: _cut(frame, clock) for f, frame in fields.items()}
            for kind, fields in self.data.items()
        }
        object.__setattr__(self, "data", cut)

    # -- access ----------------------------------------------------------
    def get(self, kind: str, field_name: str) -> pd.DataFrame:
        try:
            return self.data[kind][field_name]
        except KeyError:
            have = {k: sorted(v) for k, v in self.data.items()}
            raise KeyError(f"bundle has no {kind}.{field_name}; has {have}") from None

    def etf(self, field_name: str = "tr_index") -> pd.DataFrame:
        """ETF bars field, e.g. ``tr_index`` (total return) or ``close`` (as traded)."""
        return self.get("etf_bars", field_name)

    def macro(self) -> pd.DataFrame:
        """FRED values by availability date (sparse: not forward-filled).

        A fifth of the dates are days the market is closed: a Friday close is dated
        Saturday. Carry the values first, then take the sessions:
        ``m.reindex(cal.union(m.index)).ffill().reindex(cal)``. With the sessions first,
        ``m.reindex(cal).ffill()``, Friday's value is lost and Monday shows Thursday's
        (G123). :meth:`curve` and :meth:`options` date a Friday settlement Sunday.
        """
        return self.get("fred", "value")

    def curve(self, field_name: str = "carry") -> pd.DataFrame:
        return self.get("futures_curve", field_name)

    def range_vol(self, field_name: str = "yang_zhang_21") -> pd.DataFrame:
        """Range-vol and overnight-gap features by futures root."""
        return self.get("futures_range_vol", field_name)

    def options(self, field_name: str = "atm_iv_30") -> pd.DataFrame:
        """Constant-maturity option features by underlying (e.g. ``ES``)."""
        return self.get("option_features", field_name)

    def futures(self, field_name: str = "ret") -> pd.DataFrame:
        """Daily held-contract returns by futures root (UP-6; NaN before a root starts).

        One row per session, on the session's date (G111): the settle of *t* is published
        after *t* and before the next session, so a score at *t* may use it and trades at
        the settle of *t+1*.
        """
        return self.get("futures_returns", field_name)

    def futures_index(self) -> pd.DataFrame:
        """Cumulative return index of each root, 1.0 at its first return.

        A research convenience for trend and momentum signals: built from returns
        only, so it never changes after a later roll (back-adjusted levels do).
        NaN before a root's first return; a missing session carries the last value.
        """
        return returns_index(self.futures("ret"))

    @property
    def calendar(self) -> pd.DatetimeIndex:
        """Trading sessions: the ETF bar dates, else the futures return dates, else the
        union of every frame."""
        if "etf_bars" in self.data:
            return next(iter(self.data["etf_bars"].values())).index
        if "futures_returns" in self.data:
            return self.futures("ret").index
        idx = pd.DatetimeIndex([])
        for fields in self.data.values():
            for frame in fields.values():
                idx = idx.union(frame.index)
        return idx

    def lag_market_data(self) -> "SignalBundle":
        """Every market frame one row later, so the row of t holds what was known at t-1
        (G261, ``fill: same_close``). The published macro calendar is left as it is."""
        data = {
            kind: fields
            if kind == "macro_calendar"
            else {f: frame.shift(1) for f, frame in fields.items()}
            for kind, fields in self.data.items()
        }
        return SignalBundle(research_clock=self.research_clock, data=data)

    def truncate(self, clock: str | pd.Timestamp) -> "SignalBundle":
        """The bundle as of an earlier clock (never later than this one)."""
        clock = min(pd.Timestamp(clock).normalize(), self.research_clock)
        return SignalBundle(research_clock=clock, data=self.data)


def returns_index(ret: pd.DataFrame) -> pd.DataFrame:
    """``(1 + ret).cumprod()`` per column, NaN before each column's first return.

    A NaN return inside a column's life (a missing session) adds nothing: the index
    carries its last value.
    """
    started = ret.notna().cummax()
    return (1.0 + ret.fillna(0.0)).cumprod().where(started)


def _cut(frame: pd.DataFrame, clock: pd.Timestamp) -> pd.DataFrame:
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError("bundle frames must have a DatetimeIndex")
    return frame.loc[frame.index <= clock]


# ---------------------------------------------------------------------------
# Loaders: the research facade (lake only, PIT, verification-gated)
# ---------------------------------------------------------------------------


def _facade_loader(kind: str) -> Loader:
    def load(ids, start, end, settings) -> Frames:
        from alpha_research.quant_data import research

        return research.load_wide(
            kind,
            ids,
            start,
            end,
            research_clock=end,
            fields=KIND_FIELDS[kind],
            settings=settings,
        )

    load.__qualname__ = f"research.load[{kind}]"
    return load


LOADERS: Dict[str, Loader] = {kind: _facade_loader(kind) for kind in KIND_FIELDS}
load_etf_bars = LOADERS["etf_bars"]
load_fred = LOADERS["fred"]
load_futures_curve = LOADERS["futures_curve"]


def load_bundle(
    inputs: Sequence[SignalInput],
    *,
    research_clock: str | pd.Timestamp,
    start: str | pd.Timestamp = "1990-01-01",
    settings: QuantDataSettings | None = None,
    loaders: Optional[Mapping[str, Loader]] = None,
) -> SignalBundle:
    """Read every declared input from the lake, cut at ``research_clock``."""
    settings = settings or QuantDataSettings.from_env()
    loaders = {**LOADERS, **(loaders or {})}
    clock, t0 = pd.Timestamp(research_clock), pd.Timestamp(start)
    data: Dict[str, Frames] = {}
    for inp in inputs:
        frames = loaders[inp.kind](list(inp.ids), t0, clock, settings)
        merged = data.setdefault(inp.kind, {})
        for f, frame in frames.items():
            merged[f] = frame if f not in merged else merged[f].combine_first(frame)
    return SignalBundle(research_clock=clock, data=data)


def bundle_for(
    manifest: SignalManifest,
    *,
    research_clock: str | pd.Timestamp,
    settings: QuantDataSettings | None = None,
) -> SignalBundle:
    """The bundle a manifest declares, from ``manifest.start`` to the clock."""
    return load_bundle(
        manifest.inputs,
        research_clock=research_clock,
        start=manifest.start or "1990-01-01",
        settings=settings,
    )


__all__ = [
    "KIND_FIELDS",
    "LOADERS",
    "SignalBundle",
    "bundle_for",
    "load_bundle",
    "returns_index",
]
