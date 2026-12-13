"""Lake-only data access for an EDA, cut at the exploratory cutoff (UP-21, DX42).

Every panel reads through here so no EDA can see data after the fixed cutoff
(``rigor.exploratory_cutoff`` in ``factory_config.yaml``, 2025-09-30). A later clock
needs a written ``override`` reason, which the EDA's ``study.yaml`` must repeat as
``cutoff_override``.

Two windows (owner decision DX52, 2026-12-01): the descriptive panels and checks read to
the cutoff; a P7 predictive look reads the training period only, to :func:`train_end`
(2021-12-31), and has no override.
"""

from __future__ import annotations

from typing import Dict, Optional, Sequence

import pandas as pd


class CutoffError(ValueError):
    """An EDA asked for data after the exploratory cutoff without a reason."""


def cutoff() -> pd.Timestamp:
    """The last date any EDA may see (the screens' cutoff; one source of truth)."""
    from alpha_research.signals.screen import embargo_cutoff

    return embargo_cutoff()


def train_end() -> pd.Timestamp:
    """The last date a P7 predictive look may read (owner decision DX52).

    The train end of the fixed calendar split (DX43, ``paper_split.TRAIN_END``), never
    later than the exploratory cutoff. It is the same date for every card: a series
    that starts late gets a shorter look, never a later one.
    """
    from alpha_research.backtests.stats.paper_split import TRAIN_END

    return min(pd.Timestamp(TRAIN_END).normalize(), cutoff())


def check_clock(
    clock: Optional[str | pd.Timestamp] = None, override: Optional[str] = None
) -> pd.Timestamp:
    """The clock to use: the cutoff by default; later only with a written reason."""
    limit = cutoff()
    when = limit if clock is None else pd.Timestamp(clock).normalize()
    if when > limit and not (override or "").strip():
        raise CutoffError(
            f"clock {when.date()} is after the exploratory cutoff {limit.date()}; "
            "pass override='<reason>' (and set cutoff_override in study.yaml)"
        )
    return when


def cut(frame: pd.DataFrame | pd.Series, clock: pd.Timestamp):
    """Rows on or before ``clock``."""
    return frame.loc[frame.index <= pd.Timestamp(clock)]


def load_etf_panel(
    tickers: Sequence[str],
    *,
    start: str | pd.Timestamp = "1990-01-01",
    clock: Optional[str | pd.Timestamp] = None,
    override: Optional[str] = None,
) -> Dict[str, pd.DataFrame]:
    """ETF bars from the lake (research facade), date × ticker frames.

    Returns ``close``, ``ret`` (daily total return), ``volume``, ``high``, ``low``,
    ``open``, all cut at the clock.
    """
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    when = check_clock(clock, override)
    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=list(tickers))],
        research_clock=when,
        start=start,
    )
    bars = b.data["etf_bars"]
    out = {
        "close": bars["close"],
        "ret": bars["ret_total"],
        "volume": bars["volume"],
        "high": bars["high"],
        "low": bars["low"],
        "open": bars["open"],
    }
    return {k: cut(v.reindex(columns=list(tickers)), when) for k, v in out.items()}


def load_fred(
    series: Sequence[str],
    *,
    start: str | pd.Timestamp = "1990-01-01",
    clock: Optional[str | pd.Timestamp] = None,
    override: Optional[str] = None,
) -> pd.DataFrame:
    """FRED series (point-in-time, keyed by availability date), date × series.

    A Friday close is dated Saturday, so carry the values before taking the sessions:
    ``x.reindex(days.union(x.index)).ffill().reindex(days)``. ``x.reindex(days).ffill()``
    loses Friday's value and Monday shows Thursday's (G123); ``method="ffill"`` leaves a
    hole where only another series has a row.
    """
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    when = check_clock(clock, override)
    b = load_bundle(
        [SignalInput(kind="fred", ids=list(series))], research_clock=when, start=start
    )
    return cut(b.data["fred"]["value"], when)


def load_regimes(
    names: Sequence[str],
    *,
    start: str | pd.Timestamp = "1990-01-01",
    clock: Optional[str | pd.Timestamp] = None,
    override: Optional[str] = None,
) -> pd.DataFrame:
    """Daily 1/0 regime states from ``alpha_research.signals.regimes``."""
    from alpha_research.signals.regimes import regime_frame

    when = check_clock(clock, override)
    return regime_frame(list(names), research_clock=when, start=start)


__all__ = [
    "CutoffError",
    "check_clock",
    "cut",
    "cutoff",
    "load_etf_panel",
    "load_fred",
    "load_regimes",
    "train_end",
]
