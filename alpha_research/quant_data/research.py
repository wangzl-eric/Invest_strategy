"""Research facade — the one read path from the verified lake to research (WP-1.1c).

Every research consumer (the signal bundle, the one-call review) reads market
data through :func:`load`. Three rules hold here, in one place:

1. **Lake only.** Nothing in this module touches the network: data that is not
   in the lake is missing, and the caller is told which ids to ingest.
2. **Point in time by availability.** Rows are keyed by ``date`` = the day the
   value became *known* (``quant_data.lake`` re-keys every dataset that carries
   ``*_available_at`` companions); the day it describes is ``reference_date``.
   ``start``/``end`` bound the reference date; ``research_clock`` (the embargo
   cutoff) hard-truncates by availability, so nothing known after the clock
   can reach research. One kind is *used* by the day it describes: a realized
   futures return (``futures_returns``) belongs to its session, so :func:`wide`
   indexes it by ``reference_date`` (G111).
3. **Verified or refused.** A kind reads from one or more lake datasets; each
   must carry a PASS or WARN sign-off in the data ledger
   (``docs/data/ledger.jsonl``) or :func:`load` raises
   :class:`UnverifiedDataError` — unless ``allow_unverified=True``, which logs
   a warning and records the gap on the frame. The sign-offs used are stamped
   on ``frame.attrs["verification"]`` so every artifact can cite them.

Derived kinds (``futures_curve``, ``futures_range_vol``, ``option_features``,
``futures_returns``) are computed from or built on signed-off chains; they are gated on
those source datasets. ``futures_returns`` (UP-6) is the daily return of the contract held
overnight — CME continuous, with EIA NYMEX history spliced in front for CL, NG, HO and RB —
gated on the root's CME chain and, for those roots, the EIA dataset.

Usage::

    from alpha_research.quant_data import research

    bars = research.load("etf_bars", ["SPY", "TLT"], "2015-01-01", research_clock="2024-12-31")
    bars.attrs["verification"]        # ['yfinance/bars/etf_us/1d@2026-10-24T16:26:21+00:00']
    close = research.wide(bars, "tr_index")

``events`` and ``news`` are long-only (their fields are not numeric): use
:func:`load`, not :func:`wide`. No news kind is in the signal bundle, and the news
dataset has no sign-off, so a read needs ``allow_unverified=True`` until history
has accrued (EXECUTION_PLAN D17).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date as _date
from typing import Callable, Dict, Iterable, List, Optional, Sequence

import pandas as pd

from alpha_research.quant_data.qconfig import QuantDataSettings

log = logging.getLogger(__name__)

#: Sign-off statuses that make a dataset usable for research.
VERIFIED_STATUSES = ("PASS", "WARN")

Reader = Callable[
    [List[str], pd.Timestamp, pd.Timestamp, QuantDataSettings], pd.DataFrame
]


class UnverifiedDataError(RuntimeError):
    """A research read touched a dataset without a PASS / WARN sign-off."""


@dataclass(frozen=True)
class Verification:
    """The latest sign-off of one lake dataset, from the data ledger."""

    dataset: str
    status: str
    ts: str
    ref: str = ""

    @property
    def id(self) -> str:
        return f"{self.dataset}@{self.ts}"

    @property
    def ok(self) -> bool:
        return self.status in VERIFIED_STATUSES


@dataclass(frozen=True)
class Kind:
    """One facade kind: what it reads, which datasets gate it, what it returns, and the
    date its wide frames are indexed by (``date``, the day a value was known, except for
    a realized return, which sits on its session)."""

    reader: Reader
    datasets: Callable[[Sequence[str]], tuple[str, ...]]
    fields: tuple[str, ...]
    wide_on: str = "date"


# ---------------------------------------------------------------------------
# Verification gate
# ---------------------------------------------------------------------------


def verification(
    dataset: str, events: Optional[Iterable[dict]] = None
) -> Optional[Verification]:
    """The latest sign-off of ``dataset`` in the data ledger, or ``None``."""
    from alpha_research.quant_data import tracker

    latest = None
    for e in tracker.read_events() if events is None else events:
        if e.get("kind") == "signoff" and e.get("dataset") == dataset:
            latest = e  # the ledger is append-only: the last one wins
    if latest is None:
        return None
    return Verification(
        dataset=dataset,
        status=str(latest.get("status", "")).upper(),
        ts=latest["ts"],
        ref=latest.get("ref", ""),
    )


def check_verified(
    datasets: Sequence[str], *, allow_unverified: bool = False
) -> tuple[list[Verification], list[str]]:
    """Gate a read on ``datasets``; returns (sign-offs used, unverified slugs).

    Raises :class:`UnverifiedDataError` when any dataset lacks a PASS / WARN
    sign-off and ``allow_unverified`` is false.
    """
    from alpha_research.quant_data import tracker

    events = tracker.read_events()
    used: list[Verification] = []
    bad: list[str] = []
    for slug in datasets:
        v = verification(slug, events)
        if v is not None and v.ok:
            used.append(v)
        else:
            bad.append(f"{slug} ({v.status if v else 'no sign-off'})")
    if bad and not allow_unverified:
        raise UnverifiedDataError(
            "research read refused — not signed off PASS/WARN in the data ledger: "
            + ", ".join(bad)
            + ". Verify and sign off (docs/guides/data_verification_sop.md) "
            "or pass allow_unverified=True for exploration only."
        )
    if bad:
        log.warning("allow_unverified=True: reading %s", ", ".join(bad))
    return used, bad


# ---------------------------------------------------------------------------
# Readers (lake only; long frames keyed by availability date)
# ---------------------------------------------------------------------------


def _long(df: pd.DataFrame, id_col: str, fields: Sequence[str]) -> pd.DataFrame:
    """Normalise a PIT lake frame to ``date, reference_date, id, *fields``."""
    cols = ["date", "reference_date", "id", *fields]
    if df.empty:
        return pd.DataFrame(columns=cols)
    out = df.rename(columns={id_col: "id"})
    if "reference_date" not in out.columns:
        out["reference_date"] = out["date"]
    for col in ("date", "reference_date"):
        out[col] = pd.to_datetime(out[col]).dt.normalize()
    return out[cols]


def _read_etf_bars(ids, start, end, settings) -> pd.DataFrame:
    from alpha_research.quant_data.lake import scan

    df = scan(
        kind="bars",
        universe="etf_us",
        provider="yfinance",
        start=start,
        end=end,
        filters={"symbol": list(ids)},
        settings=settings,
    )
    return _long(df, "symbol", KINDS["etf_bars"].fields)


def _read_fred(ids, start, end, settings) -> pd.DataFrame:
    from alpha_research.quant_data.lake import scan

    df = scan(
        kind="macro",
        universe="global",
        provider="fred",
        start=start,
        end=end,
        filters={"series_id": list(ids)},
        settings=settings,
    )
    return _long(df, "series_id", KINDS["fred"].fields)


def _read_futures_curve(ids, start, end, settings) -> pd.DataFrame:
    from alpha_research.quant_data.futures.curve_features import futures_curve

    parts = []
    for root in ids:
        df = futures_curve(root, start, end, settings=settings)
        if df.empty:
            continue
        df = df.rename_axis("date").reset_index()
        df["root"] = root
        parts.append(df)
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    return _long(df, "root", KINDS["futures_curve"].fields)


#: Option-feature underlyings -> built feature dataset (WP-1.2).
OPTION_FEATURE_UNDERLYINGS = {"ES": "cme_es"}


def _read_option_features(ids, start, end, settings) -> pd.DataFrame:
    from alpha_research.quant_data.options.features import read_features

    unknown = sorted(set(ids) - set(OPTION_FEATURE_UNDERLYINGS))
    if unknown:
        raise KeyError(
            f"option_features: no feature dataset for {unknown}; "
            f"have {sorted(OPTION_FEATURE_UNDERLYINGS)}"
        )
    if not ids:
        return _long(pd.DataFrame(), "underlying", KINDS["option_features"].fields)
    try:
        df = read_features("iv_cm", settings=settings)
    except FileNotFoundError:
        df = pd.DataFrame()
    if not df.empty:
        ref = pd.to_datetime(df["reference_date"])
        df = df[(ref >= start) & (ref <= end)].assign(underlying="ES")
    return _long(df, "underlying", KINDS["option_features"].fields)


def _read_events(ids, start, end, settings) -> pd.DataFrame:
    from alpha_research.quant_data.lake import scan

    df = scan(
        kind="events",
        universe="us_macro",
        provider="official",
        start=start,
        end=end,
        filters={"event": list(ids)},
        settings=settings,
    )
    return _long(df, "event", KINDS["events"].fields)


#: Weekdays before a scheduled release on which the ``macro_calendar`` kind dates it (G69).
SCHEDULE_LEAD_WEEKDAYS = 5
#: How far past ``end`` the macro calendar scans release dates: a release held after the
#: clock but dated before it (by the lead above) is known at the clock.
MACRO_CALENDAR_SCAN_DAYS = 14


def _read_macro_calendar(ids, start, end, settings) -> pd.DataFrame:
    """Scheduled macro releases per event kind, dated ahead of the release (G69).

    One row per **scheduled** release of ``ids`` (``FOMC``, ``CPI``, ``NFP``) in the lake's
    ``us_macro`` calendar; unscheduled FOMC actions are left out, as they are known only when
    they happen. The lake stamps every row with the release instant, which is when the
    *outcome* is known. The *date* of a scheduled release is known well before it: the
    Federal Reserve posts each year's FOMC meetings, and the BLS each year's CPI and
    Employment Situation dates, ahead of the year. The lake keeps no publication date, so
    this kind dates each release ``SCHEDULE_LEAD_WEEKDAYS`` weekdays before it (``date``),
    keeps the release day in ``reference_date`` and carries it as ``event_day`` (days since
    1970-01-01). The calendars' own record in 2000-2025: the releases re-dated after the
    October 2013 shutdown were announced three or more weekdays ahead (payrolls of 22
    October on 17 October), so a signal that reads a release at most two sessions ahead
    never reads one that had no date yet. Release days are scanned to ``end`` plus
    :data:`MACRO_CALENDAR_SCAN_DAYS`; :func:`load` then cuts every row dated after the clock.
    """
    from alpha_research.quant_data.lake import scan

    fields = KINDS["macro_calendar"].fields
    df = scan(
        kind="events",
        universe="us_macro",
        provider="official",
        start=start,
        end=pd.Timestamp(end) + pd.Timedelta(days=MACRO_CALENDAR_SCAN_DAYS),
        filters={"event": list(ids)},
        settings=settings,
    )
    if df.empty:
        return _long(df, "event", fields)
    df = df[df["scheduled"].astype(bool)].copy()
    held = pd.to_datetime(df["reference_date"]).dt.normalize()
    df["reference_date"] = held
    df["date"] = held.map(lambda d: d - pd.offsets.BDay(SCHEDULE_LEAD_WEEKDAYS))
    df["event_day"] = (held - pd.Timestamp("1970-01-01")).dt.days.astype(float)
    return _long(df, "event", fields)


#: Amounts the ``treasury_auctions`` kind sums per (availability date, tenor).
AUCTION_AMOUNTS = ("offering_amt", "total_accepted", "soma_accepted", "public_accepted")


def _read_treasury_auctions(ids, start, end, settings) -> pd.DataFrame:
    """Auction amounts per tenor, keyed by the results date (one row per day).

    ``public_accepted`` = total accepted minus the Fed's (SOMA) take-up, null before
    2008 when SOMA is not reported. Two auctions of one tenor on one day (CMBs) sum.
    """
    from alpha_research.quant_data.lake import scan

    fields = KINDS["treasury_auctions"].fields
    df = scan(
        kind="auctions",
        universe="us_treasury",
        provider="official",
        start=start,
        end=end,
        filters={"tenor": list(ids)},
        pit_anchor="total_accepted",
        settings=settings,
    )
    if df.empty:
        return _long(df, "tenor", fields)
    df = df.assign(
        public_accepted=df["total_accepted"] - df["soma_accepted"], n_auctions=1.0
    )
    agg = {c: (c, lambda s: s.sum(min_count=1)) for c in AUCTION_AMOUNTS}
    out = (
        df.groupby(["date", "tenor"])
        .agg(
            reference_date=("reference_date", "max"),
            n_auctions=("n_auctions", "sum"),
            **agg,
        )
        .reset_index()
    )
    return _long(out, "tenor", fields)


#: How far past ``end`` the announced calendar scans auction dates: an auction announced by
#: the clock but held after it is known at the clock (Treasury announces 2-7 sessions ahead).
CALENDAR_LEAD_DAYS = 31


def _read_treasury_auction_calendar(ids, start, end, settings) -> pd.DataFrame:
    """Announced coupon auctions per tenor, keyed by the **announcement** date (G65).

    One row per auction of a nominal note or bond, or a TIPS (FRNs and cash-management
    bills are left out; bills have no tenor id here). ``date`` is the day the offering
    amount was announced (``offering_amt_available_at``, end of day), so a row exists only
    once the auction is known; ``auction_day`` is the auction date as days since
    1970-01-01. The results of the auction arrive later and are not in this kind (see
    ``treasury_auctions``). Auction dates are scanned to ``end`` plus
    :data:`CALENDAR_LEAD_DAYS`; :func:`load` then cuts every row announced after the clock.
    """
    from alpha_research.quant_data.lake import scan

    df = scan(
        kind="auctions",
        universe="us_treasury",
        provider="official",
        start=start,
        end=pd.Timestamp(end) + pd.Timedelta(days=CALENDAR_LEAD_DAYS),
        columns=["tenor", "frn", "cmb", "offering_amt"],
        filters={"tenor": list(ids), "frn": False, "cmb": False},
        pit_anchor="offering_amt",
        settings=settings,
    )
    fields = KINDS["treasury_auction_calendar"].fields
    if df.empty:
        return _long(df, "tenor", fields)
    held = pd.to_datetime(df["reference_date"]).dt.normalize()
    df = df.assign(
        auction_day=(held - pd.Timestamp("1970-01-01")).dt.days.astype(float)
    )
    return _long(df, "tenor", fields)


def _read_news(ids, start, end, settings) -> pd.DataFrame:
    from alpha_research.quant_data.lake import scan

    df = scan(
        kind="news",
        universe="gkg_finance",
        provider="gdelt",
        start=start,
        end=end,
        settings=settings,
    )
    if not df.empty:  # an article with two topics is one row per topic here
        df = df.assign(topic=df["topics"].str.split(";")).explode("topic")
        df = df[df["topic"].isin(ids)]
    return _long(df, "topic", KINDS["news"].fields)


def _read_futures_range_vol(ids, start, end, settings) -> pd.DataFrame:
    from alpha_research.quant_data.futures.range_features import read_features

    try:
        df = read_features(settings=settings)
    except FileNotFoundError:
        df = pd.DataFrame()
    if not df.empty:
        ref = pd.to_datetime(df["reference_date"])
        df = df[(ref >= start) & (ref <= end) & df["root"].isin(ids)]
    return _long(df, "root", KINDS["futures_range_vol"].fields)


def _read_futures_returns(ids, start, end, settings) -> pd.DataFrame:
    """Daily held-contract returns per root (UP-6 F4): CME continuous, EIA before it.

    ``reference_date`` is the session the return was earned in, ``date`` the day its settle
    was published (Sunday for a Friday), so the clock cuts by what was known.
    """
    from alpha_research.quant_data.futures.returns import futures_returns

    parts = []
    for root in ids:
        df = futures_returns(root, start, end, settings=settings)
        if not df.empty:
            df = df.rename_axis("reference_date").reset_index()
            parts.append(df.rename(columns={"available": "date"}).assign(root=root))
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    return _long(df, "root", KINDS["futures_returns"].fields)


def _chain_inputs(ids: Sequence[str]) -> list[str]:
    """The daily chain that holds each root (``cme``, ``cme_ext`` or ``cme_fx``, from its spec)."""
    from alpha_research.quant_data.futures.spec import get_spec

    out: list[str] = []
    for i in ids:
        chain = get_spec(i.upper()).chain_dataset
        if chain not in out:
            out.append(chain)
    return out


def _futures_returns_inputs(ids: Sequence[str]) -> tuple[str, ...]:
    """The chain that holds each root gates it; EIA history gates the roots that
    splice it."""
    from alpha_research.quant_data.futures.returns import EIA_ONLY, EIA_SPLICE

    ids = [i.upper() for i in ids]
    out = _chain_inputs([i for i in ids if i not in EIA_ONLY])
    if any(i in EIA_SPLICE + EIA_ONLY for i in ids):
        out.append("eia/futures_chain/nymex_energy_nearby/1d")
    return tuple(out)


def _option_feature_inputs(ids: Sequence[str]) -> tuple[str, ...]:
    """The signed-off inputs of the IV build (its manifest ``inputs``)."""
    from alpha_research.quant_data.options.spec import get_parent, parents_on

    if not ids:
        return ()
    chains = [
        f"databento/options_chain/{get_parent(p).universe}/1d" for p in parents_on("ES")
    ]
    return ("databento/futures_chain/cme/1d", "fred/macro/global/native", *chains)


#: First session on which the nearest VX contract in the lake (January 2013) is the front month. Our files
#: start on 2012-04-23 but hold no 2012 contract, so before this day "VX1" would be a far contract.
VX_RANKS_FROM = pd.Timestamp("2012-12-19")
VX_RANKS = tuple(f"VX{n}" for n in range(1, 10))
#: VVIX closes before this day do not fit their neighbours (VOLIDX-KI-1).
VVIX_FROM = pd.Timestamp("2006-11-14")
#: Yahoo's split adjustment rounds UVXY's volume away before this day (ETP-KI-2).
UVXY_VOLUME_FROM = pd.Timestamp("2015-05-20")
#: Products the owner left out of the sign-off of ``yfinance/bars/vix_etp/1d`` (2026-12-13, ETP-KI-1).
VIX_ETP_EXCLUDED = ("VXZ",)


def _next_cfe_session(days: pd.Series) -> pd.DatetimeIndex:
    """The first Cboe Futures Exchange session after each day: when a Cboe daily file may be used."""
    from alpha_research.quant_data.vix_term import cfe_sessions

    sessions = cfe_sessions(days.min(), days.max() + pd.Timedelta(days=10))
    return sessions[sessions.searchsorted(pd.DatetimeIndex(days), side="right")]


def _read_vix_futures(ids, start, end, settings) -> pd.DataFrame:
    """Settles of the n-th monthly VIX futures contract (``VX1`` is the front), usable from the next session (G130).

    ``settle`` is the price of whichever contract holds the place that day, so its change over a roll is not a
    return: compare settles only where ``expiry_day`` (days since 1970-01-01) is the same. On its expiry day a
    contract has already left the count. Weekly contracts are left out, a day without a settle has no row, and
    there are no rows before :data:`VX_RANKS_FROM`.
    """
    from alpha_research.quant_data.pipelines.ingest_cboe import load_vx

    fields = KINDS["vix_futures"].fields
    unknown = sorted(set(ids) - set(VX_RANKS))
    if unknown:
        raise KeyError(f"vix_futures: unknown ids {unknown}; have {list(VX_RANKS)}")
    vx = load_vx(settings)
    if vx.empty or not ids:
        return _long(pd.DataFrame(), "id", fields)
    vx = vx[(vx["duration_type"] == "M") & (vx["expiry"] > vx["trade_date"])]
    expiries = pd.DatetimeIndex(sorted(vx["expiry"].unique()))
    # the place counts every listed expiry after the session, also one without a settle that day
    place = expiries.get_indexer(vx["expiry"]) - expiries.searchsorted(
        vx["trade_date"], side="right"
    )
    vx = vx.assign(id=[f"VX{n + 1}" for n in place])
    first = max(pd.Timestamp(start), VX_RANKS_FROM)
    vx = vx[vx["trade_date"].between(first, end) & vx["id"].isin(ids)]
    vx = vx[vx["settle"].notna()]
    if vx.empty:
        return _long(pd.DataFrame(), "id", fields)
    vx = vx.assign(
        date=_next_cfe_session(vx["trade_date"]),
        reference_date=vx["trade_date"],
        expiry_day=(vx["expiry"] - pd.Timestamp("1970-01-01")).dt.days.astype(float),
        volume=vx["total_volume"],
    )
    return _long(vx, "id", fields)


def _read_vol_indices(ids, start, end, settings) -> pd.DataFrame:
    """Closes of Cboe's VIX, VIX9D, VVIX and SKEW, usable from the next session; VVIX from :data:`VVIX_FROM`."""
    from alpha_research.quant_data.pipelines.ingest_cboe import load_cboe_index

    fields = KINDS["vol_indices"].fields
    df = load_cboe_index(ids, settings=settings)
    if not df.empty:
        day = df["session_date"]
        early = (df["symbol"] == "VVIX") & (day < VVIX_FROM)
        df = df[day.between(start, end) & ~early & df["close"].notna()]
    if df.empty:
        return _long(pd.DataFrame(), "symbol", fields)
    df = df.assign(
        date=_next_cfe_session(df["session_date"]), reference_date=df["session_date"]
    )
    return _long(df, "symbol", fields)


def _vix_etp_inputs(ids: Sequence[str]) -> tuple[str, ...]:
    """The gate of ``vix_etp_bars``: refuses an excluded product, also with ``allow_unverified=True``."""
    refused = sorted({i for i in ids if i.upper() in VIX_ETP_EXCLUDED})
    if refused:
        raise UnverifiedDataError(
            f"vix_etp_bars: {refused} is excluded from the owner's sign-off (ETP-KI-1: it did not trade on 168 "
            "sessions of 2018, so those closes are old prices). VIXM tracks the same index."
        )
    return ("yfinance/bars/vix_etp/1d",)


def _read_vix_etp_bars(ids, start, end, settings) -> pd.DataFrame:
    """Daily bars of VIXY, VIXM, VXX, SVXY and UVXY, as ``etf_bars``; UVXY volume is empty before 2015-05-20."""
    from alpha_research.quant_data.lake import scan

    fields = KINDS["vix_etp_bars"].fields
    df = scan(
        kind="bars",
        universe="vix_etp",
        provider="yfinance",
        start=start,
        end=end,
        filters={"symbol": list(ids)},
        settings=settings,
    )
    out = _long(df, "symbol", fields)
    if not out.empty:
        lost = (out["id"] == "UVXY") & (out["reference_date"] < UVXY_VOLUME_FROM)
        out["volume"] = out["volume"].astype(float).mask(lost)
    return out


#: Table of the Ken French files each series is read from. The market comes from the 3-factor files only (owner
#: sign-off of 2026-12-13; the 5-factor monthly file prints another one, FF-KI-2), and so do SMB and HML.
FRENCH_SOURCE = {
    "Mkt-RF": "ff3",
    "SMB": "ff3",
    "HML": "ff3",
    "RF": "ff3",
    "RMW": "ff5",
    "CMA": "ff5",
    "Mom": "mom",
}
#: A month's French returns count as known at the end of the second month after it. The library publishes weeks
#: after the month: the one release in the lake printed October 2026 on 2026-12-08. An assumption, not a record.
FRENCH_LAG_MONTHS = 2


def _read_french(freq: str, ids, start, end, settings) -> pd.DataFrame:
    """Ken French US factor returns (``daily`` or ``monthly``), decimal, dated when the library had published them.

    ``reference_date`` is the day, or the month's last day, the return belongs to: align returns of a book on it,
    never on ``date``. The library rebuilds its whole history at each release, so old values are today's version.
    The daily ``RF`` is rebuilt from the monthly file (FF-KI-1).
    """
    from alpha_research.quant_data.pipelines.ingest_ken_french import (
        load_daily_rf,
        load_french,
    )

    unknown = sorted(set(ids) - set(FRENCH_SOURCE))
    if unknown:
        raise KeyError(f"french: unknown ids {unknown}; have {list(FRENCH_SOURCE)}")
    parts = []
    for source in dict.fromkeys(FRENCH_SOURCE[i] for i in ids):
        table = load_french(f"{source}_{freq}", settings=settings)
        if table.empty:
            continue
        if source == "ff3" and freq == "daily" and "RF" in ids:
            rate = load_daily_rf(settings=settings)
            rate = rate.rename("value").rename_axis("date").reset_index()
            table = pd.concat(
                [table[table["series"] != "RF"], rate.assign(series="RF")]
            )
        wanted = [i for i in ids if FRENCH_SOURCE[i] == source]
        parts.append(table[table["series"].isin(wanted)])
    if not parts:
        return _long(pd.DataFrame(), "series", KINDS["french_monthly"].fields)
    df = pd.concat(parts, ignore_index=True)
    df = df[df["date"].between(start, end) & df["value"].notna()]
    known = df["date"] + pd.offsets.MonthEnd(0) + pd.offsets.MonthEnd(FRENCH_LAG_MONTHS)
    df = df.assign(reference_date=df["date"], date=known)
    return _long(df, "series", KINDS["french_monthly"].fields)


def _read_french_daily(ids, start, end, settings) -> pd.DataFrame:
    return _read_french("daily", ids, start, end, settings)


def _read_french_monthly(ids, start, end, settings) -> pd.DataFrame:
    return _read_french("monthly", ids, start, end, settings)


KINDS: Dict[str, Kind] = {
    "etf_bars": Kind(
        reader=_read_etf_bars,
        datasets=lambda ids: ("yfinance/bars/etf_us/1d",),
        fields=("open", "high", "low", "close", "volume", "ret_total", "tr_index"),
    ),
    "fred": Kind(
        reader=_read_fred,
        datasets=lambda ids: ("fred/macro/global/native",),
        fields=("value",),
    ),
    "futures_curve": Kind(
        reader=_read_futures_curve,
        datasets=lambda ids: tuple(_chain_inputs(ids)),
        fields=("carry", "slope", "curvature", "roll_yield"),
    ),
    "futures_returns": Kind(
        reader=_read_futures_returns,
        datasets=_futures_returns_inputs,
        fields=("ret",),
        wide_on="reference_date",
    ),
    "events": Kind(
        reader=_read_events,
        datasets=lambda ids: ("official/events/us_macro/native",),
        fields=("event_at", "scheduled", "time_exact", "has_sep"),
    ),
    "macro_calendar": Kind(
        reader=_read_macro_calendar,
        datasets=lambda ids: ("official/events/us_macro/native",),
        fields=("event_day",),
    ),
    "treasury_auctions": Kind(
        reader=_read_treasury_auctions,
        datasets=lambda ids: ("official/auctions/us_treasury/native",),
        fields=(*AUCTION_AMOUNTS, "n_auctions"),
    ),
    "treasury_auction_calendar": Kind(
        reader=_read_treasury_auction_calendar,
        datasets=lambda ids: ("official/auctions/us_treasury/native",),
        fields=("auction_day", "offering_amt"),
    ),
    "vix_futures": Kind(
        reader=_read_vix_futures,
        datasets=lambda ids: ("cboe/futures_chain/vx/1d",),
        fields=("settle", "expiry_day", "volume", "open_interest"),
    ),
    "vol_indices": Kind(
        reader=_read_vol_indices,
        datasets=lambda ids: ("cboe/bars/vol_indices/1d",),
        fields=("close",),
    ),
    "vix_etp_bars": Kind(
        reader=_read_vix_etp_bars,
        datasets=_vix_etp_inputs,
        fields=("open", "high", "low", "close", "volume", "ret_total", "tr_index"),
    ),
    "french_daily": Kind(
        reader=_read_french_daily,
        datasets=lambda ids: ("ken_french/factors/us/native",),
        fields=("value",),
    ),
    "french_monthly": Kind(
        reader=_read_french_monthly,
        datasets=lambda ids: ("ken_french/factors/us/native",),
        fields=("value",),
    ),
    "news": Kind(
        reader=_read_news,
        datasets=lambda ids: ("gdelt/news/gkg_finance/native",),
        fields=("published_at", "source", "url", "title", "tone"),
    ),
    "futures_range_vol": Kind(
        reader=_read_futures_range_vol,
        datasets=lambda ids: (
            "databento/bars/cme_futures/1m",
            "databento/futures_chain/cme/1d",
        ),
        fields=(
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
    ),
    "option_features": Kind(
        reader=_read_option_features,
        datasets=_option_feature_inputs,
        fields=(
            "atm_iv_30",
            "atm_iv_60",
            "atm_iv_90",
            "iv_25c_30",
            "iv_25p_30",
            "rr25_30",
            "bf25_30",
            "skew_30",
            "term_slope",
            "rv_21",
            "vrp",
        ),
    ),
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _ts(
    value: str | _date | pd.Timestamp | None, default: pd.Timestamp
) -> pd.Timestamp:
    return default if value is None else pd.Timestamp(value).normalize()


def load(
    kind: str,
    ids: Sequence[str],
    start: str | _date | pd.Timestamp = "1990-01-01",
    end: str | _date | pd.Timestamp | None = None,
    research_clock: str | _date | pd.Timestamp | None = None,
    *,
    allow_unverified: bool = False,
    settings: QuantDataSettings | None = None,
) -> pd.DataFrame:
    """Read ``ids`` of one ``kind`` from the lake, PIT and cut at the clock.

    Returns a long frame ``date, reference_date, id, *fields`` sorted by
    ``date, id``. ``date`` is the availability date; ``start``/``end`` bound
    ``reference_date``; rows with ``date > research_clock`` are dropped
    (``research_clock`` defaults to ``end``, then today).

    ``attrs``: ``kind``, ``research_clock``, ``verification`` (sign-off ids
    used), ``unverified`` (datasets read under ``allow_unverified``) and
    ``missing`` (requested ids with no rows).
    """
    if kind not in KINDS:
        raise KeyError(f"unknown research kind {kind!r}; have {sorted(KINDS)}")
    spec = KINDS[kind]
    ids = list(dict.fromkeys(ids))
    today = pd.Timestamp.today().normalize()
    end_ts = _ts(end, _ts(research_clock, today))
    clock = _ts(research_clock, end_ts)
    used, bad = check_verified(spec.datasets(ids), allow_unverified=allow_unverified)

    settings = settings or QuantDataSettings.from_env()
    frame = spec.reader(ids, _ts(start, pd.Timestamp("1990-01-01")), end_ts, settings)
    frame = frame[frame["date"] <= clock]
    frame = frame.sort_values(["date", "id", "reference_date"]).reset_index(drop=True)

    missing = sorted(set(ids) - set(frame["id"].unique()))
    if missing:
        log.warning("%s: no lake rows for %s", kind, missing)
    frame.attrs.update(
        kind=kind,
        research_clock=str(clock.date()),
        verification=[v.id for v in used],
        unverified=bad,
        missing=missing,
    )
    return frame


def etf_inception(
    ids: Sequence[str], settings: QuantDataSettings | None = None
) -> Dict[str, Optional[pd.Timestamp]]:
    """First lake session per ETF, from the Parquet footers (no row data read).

    The ETF ingest fetches each symbol's full history, so this is the confirmed
    inception: it lets QC tell a late listing from a truncated history.
    """
    from alpha_research.quant_data import lake

    found = lake.datasets(
        kind="bars", universe="etf_us", provider="yfinance", settings=settings
    )
    out: Dict[str, Optional[pd.Timestamp]] = {}
    for sym in ids:
        first = None
        if found:
            for path in (found[0].root / f"symbol={sym}").glob("*.parquet"):
                _, lo, _ = lake._footer_summary(path, "session_date")
                if lo is not None and (first is None or pd.Timestamp(lo) < first):
                    first = pd.Timestamp(lo).normalize()
        out[sym] = first
    return out


def wide(frame: pd.DataFrame, field: str) -> pd.DataFrame:
    """One field of a :func:`load` frame as ``DatetimeIndex (availability) x id``;
    ``futures_returns`` by session (:attr:`Kind.wide_on`).

    Two reference sessions can become known on the same day (a publication
    backlog after a holiday); the later session wins, as it is the newer
    information.
    """
    if frame.attrs.get("kind") == "french_daily":
        raise ValueError(
            "french_daily: a month's days become known together, so a pivot on `date` would keep one day a month. "
            "Pivot the long frame on `reference_date` instead."
        )
    kind = KINDS.get(frame.attrs.get("kind"))
    on = kind.wide_on if kind else "date"
    if frame.empty:
        out = pd.DataFrame(dtype=float)
    else:
        last = frame.drop_duplicates([on, "id"], keep="last")
        out = last.pivot(index=on, columns="id", values=field).sort_index()
        out.index = pd.DatetimeIndex(out.index)
        out.columns.name = None
        out = out.astype(float)
    out.index.name = None
    out.attrs.update(frame.attrs)
    return out


def load_wide(
    kind: str,
    ids: Sequence[str],
    start: str | _date | pd.Timestamp = "1990-01-01",
    end: str | _date | pd.Timestamp | None = None,
    research_clock: str | _date | pd.Timestamp | None = None,
    *,
    fields: Optional[Sequence[str]] = None,
    allow_unverified: bool = False,
    settings: QuantDataSettings | None = None,
) -> Dict[str, pd.DataFrame]:
    """:func:`load`, pivoted to one wide frame per field (each stamped)."""
    frame = load(
        kind,
        ids,
        start,
        end,
        research_clock,
        allow_unverified=allow_unverified,
        settings=settings,
    )
    return {f: wide(frame, f) for f in (fields or KINDS[kind].fields)}


__all__ = [
    "KINDS",
    "UnverifiedDataError",
    "Verification",
    "check_verified",
    "etf_inception",
    "load",
    "load_wide",
    "verification",
    "wide",
]
