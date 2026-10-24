"""The data a ``signal_fn`` sees: point-in-time frames cut at the research clock.

A :class:`SignalBundle` holds one wide frame per ``(kind, field)`` —
``DatetimeIndex x id`` — keyed by **availability date**: the day a value became
known, not the day it describes (``quant_data.lake`` re-keys every dataset that
carries ``*_available_at`` companions). The ``research_clock`` is the embargo
cutoff: every frame is hard-truncated at it, so nothing after the clock can
reach a signal, and :meth:`SignalBundle.truncate` gives the view an earlier
clock would have had — the basis of the truncation-invariance test.

Loaders are lake-only (no network). They read the verified lakes directly
until the research facade (``quant_data/research.py``, WP-1.1c) lands, which
will add the verification gate in one place.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence

import pandas as pd

from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.signals.spec import SignalInput, SignalManifest

log = logging.getLogger(__name__)

#: Fields each kind exposes (wide frames, one per field).
KIND_FIELDS: Dict[str, tuple[str, ...]] = {
    "etf_bars": ("open", "high", "low", "close", "volume", "ret_total", "tr_index"),
    "fred": ("value",),
    "futures_curve": ("carry", "slope", "curvature", "roll_yield"),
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
        """FRED values by availability date (sparse: not forward-filled)."""
        return self.get("fred", "value")

    def curve(self, field_name: str = "carry") -> pd.DataFrame:
        return self.get("futures_curve", field_name)

    @property
    def calendar(self) -> pd.DatetimeIndex:
        """Trading sessions: the ETF bar dates, else the union of every frame."""
        if "etf_bars" in self.data:
            return next(iter(self.data["etf_bars"].values())).index
        idx = pd.DatetimeIndex([])
        for fields in self.data.values():
            for frame in fields.values():
                idx = idx.union(frame.index)
        return idx

    def truncate(self, clock: str | pd.Timestamp) -> "SignalBundle":
        """The bundle as of an earlier clock (never later than this one)."""
        clock = min(pd.Timestamp(clock).normalize(), self.research_clock)
        return SignalBundle(research_clock=clock, data=self.data)


def _cut(frame: pd.DataFrame, clock: pd.Timestamp) -> pd.DataFrame:
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError("bundle frames must have a DatetimeIndex")
    return frame.loc[frame.index <= clock]


# ---------------------------------------------------------------------------
# Lake loaders (PIT by availability date)
# ---------------------------------------------------------------------------


def _wide(long: pd.DataFrame, id_col: str, fields: Sequence[str]) -> Frames:
    """Pivot a PIT long frame to one wide frame per field.

    Two sessions can become known on the same day (a holiday publication
    backlog); the later session wins, as it is the newer information.
    """
    if long.empty:
        return {f: pd.DataFrame(dtype=float) for f in fields}
    long = long.sort_values(["date", "reference_date"])
    long = long.drop_duplicates(["date", id_col], keep="last")
    out: Frames = {}
    for f in fields:
        wide = long.pivot(index="date", columns=id_col, values=f).sort_index()
        wide.index = pd.DatetimeIndex(wide.index).normalize()
        wide.columns.name = None
        out[f] = wide.astype(float)
    return out


def load_etf_bars(ids, start, end, settings) -> Frames:
    from alpha_research.quant_data.lake import scan

    long = scan(
        kind="bars",
        universe="etf_us",
        provider="yfinance",
        start=start,
        end=end,
        filters={"symbol": list(ids)},
        settings=settings,
    )
    _warn_missing("etf_bars", ids, long.get("symbol"))
    return _wide(long, "symbol", KIND_FIELDS["etf_bars"])


def load_fred(ids, start, end, settings) -> Frames:
    from alpha_research.quant_data.lake import scan

    long = scan(
        kind="macro",
        universe="global",
        provider="fred",
        start=start,
        end=end,
        filters={"series_id": list(ids)},
        settings=settings,
    )
    _warn_missing("fred", ids, long.get("series_id"))
    return _wide(long, "series_id", KIND_FIELDS["fred"])


def load_futures_curve(ids, start, end, settings) -> Frames:
    from alpha_research.quant_data.futures.curve_features import futures_curve

    fields = KIND_FIELDS["futures_curve"]
    per_root = {r: futures_curve(r, start, end, settings=settings) for r in ids}
    return {
        f: pd.DataFrame({r: df[f] for r, df in per_root.items()}).astype(float)
        for f in fields
    }


def _warn_missing(kind: str, ids: Iterable[str], got: Optional[pd.Series]) -> None:
    have = set() if got is None else set(got.unique())
    missing = sorted(set(ids) - have)
    if missing:
        log.warning("%s: no lake rows for %s", kind, missing)


LOADERS: Dict[str, Loader] = {
    "etf_bars": load_etf_bars,
    "fred": load_fred,
    "futures_curve": load_futures_curve,
}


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
]
