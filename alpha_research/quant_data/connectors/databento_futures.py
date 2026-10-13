"""Databento CME futures connector — daily term-structure chain (GLBX.MDP3).

Pulls the first N listed outright contracts per root via continuous symbology
(``CL.c.0`` .. ``CL.c.{N-1}``; calendar-ranked, outrights only — no spreads) and
returns one row per (session_date, contract) with settlement, open interest and
cleared volume.

Point-in-time notes (verified against live data, 2026-09):
  * Settlement is the canonical daily price. ``ohlcv-1d`` on GLBX is cut on the
    UTC date, so its "close" includes evening-session trades up to 19:00/20:00 ET —
    later than the ETF close. It is deliberately not used for prices.
  * CME publishes a preliminary settlement shortly after the settlement window
    (CL: ~14:30 ET) and the final one hours later (~19:00 ET). ``settle_final``
    is bit 0 of ``stat_flags``.
  * Open interest / cleared volume for session *t* publish the next UTC day
    (Friday's on Sunday/Monday). Every value carries an ``*_available_at``
    timestamp (Databento ``ts_recv``) so callers can lag correctly.
  * Rank is recomputed per session from expirations, because a record received
    on a roll day is labelled with the continuous symbol valid at receipt time,
    not at ``ts_ref``. We therefore request depth+1 symbols and trim to ``depth``
    so the far end of the curve is complete on roll days.
  * Sessions without a settlement (exchange holidays such as Labor Day, which
    still publish OI) are dropped. The latest session in a pull may carry only a
    preliminary settle (``settle_final`` False) until the final one publishes.
  * The expiring contract's final settle on expiry day can arrive after it has
    left the continuous set; that row keeps the preliminary (actual) settle.

Record hygiene (docs/guides/data_verification_sop.md, P0) — nothing is dropped
silently; every excluded or suspicious record is returned as an anomaly row:
  * ``prior_settle_carry``: a settle received before 12:00 ET on its session date —
    the previous settle re-published under the new date (evening before or the
    same morning). Excluded (info).
  * ``ts_ref_regression``: a settle whose session date is earlier than one already
    received for the instrument AND that contradicts the final already received
    for that session. Seen in live data: CLK0's final −37.63 received 2020-04-20
    17:43 ET carries ts_ref 2020-04-17, whose final was 18.27. Excluded.
  * ``late_revision``: any other backwards session date (late OI / volume, a late
    settle that agrees or fills a gap). Kept — it is the latest value (info).
  * ``delete_applied``: ``update_action == 2`` retracts the earlier value of the
    same (instrument, stat_type, session); it is applied, not ignored.
  * ``final_conflict``: several *different* final settles for one session. The
    latest is kept (corrections are legitimate) but ``settle_conflict`` is set so
    verification fails it until reviewed.
  * ``sentinel``: UNDEF price/quantity values are converted to NaN.
  * Ranks come from the definitions universe (all listed outrights alive on the
    session), so a contract with a missing settle stays as a NaN row instead of
    shifting every later contract up one rank.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Optional

import numpy as np
import pandas as pd

DATASET = "GLBX.MDP3"

# StatType codes (databento_dbn.StatType)
STAT_SETTLEMENT_PRICE = 3
STAT_CLEARED_VOLUME = 6
STAT_OPEN_INTEREST = 9
KEPT_STAT_TYPES = (STAT_SETTLEMENT_PRICE, STAT_CLEARED_VOLUME, STAT_OPEN_INTEREST)
STAT_FLAG_FINAL = 1  # stat_flags bit 0: final (vs preliminary) settlement
STAT_FLAG_ACTUAL = 2  # stat_flags bit 1: actual (vs theoretical) settlement
STAT_FLAG_TRADING_TICK = (
    4  # stat_flags bit 2: settled at the trading tick (0 = clearing tick)
)
UPDATE_ACTION_NEW = 1
UPDATE_ACTION_DELETE = 2
UNDEF_QUANTITY = np.iinfo(np.int64).max  # dbn UNDEF_STAT_QUANTITY (v3)
SETTLE_TZ = "America/New_York"
SETTLE_EARLIEST = pd.Timedelta(
    hours=12
)  # no covered CME product settles before 12:00 ET
UNDEF_PRICE_FLOAT = np.iinfo(np.int64).max / 1e9  # UNDEF_PRICE if not already NaN

ANOMALY_COLUMNS: tuple[str, ...] = (
    "kind",
    "instrument_id",
    "stat_type",
    "session_date",
    "ts_recv",
    "price",
    "quantity",
    "detail",
)

# Default term-structure depth per root (number of listed months).
DEFAULT_ROOTS: dict[str, int] = {
    "CL": 6,
    "NG": 6,
    "GC": 4,
    "SI": 4,
    "HG": 4,
    "ZC": 4,
    "ZS": 4,
    "ZW": 4,
    "ZN": 2,
    "ES": 2,
    "ZQ": 12,
    "SR3": 12,
}

CHAIN_COLUMNS: tuple[str, ...] = (
    "session_date",
    "root",
    "rank",
    "raw_symbol",
    "instrument_id",
    "expiration",
    "settle",
    "settle_final",
    "settle_conflict",
    "settle_theoretical",
    "settle_legacy",
    "settle_available_at",
    "open_interest",
    "open_interest_available_at",
    "cleared_volume",
    "cleared_volume_available_at",
)


@dataclass(frozen=True)
class DatabentoConfig:
    api_key: str
    dataset: str = DATASET

    @classmethod
    def from_env(cls) -> "DatabentoConfig":
        key = os.getenv("DATABENTO_API_KEY", "")
        if not key:
            try:
                from dotenv import load_dotenv

                load_dotenv(Path(__file__).resolve().parents[3] / ".env")
                key = os.getenv("DATABENTO_API_KEY", "")
            except ImportError:
                pass
        if not key:
            raise ValueError("DATABENTO_API_KEY is not set (env or repo .env)")
        return cls(api_key=key)


def continuous_symbols(roots: Mapping[str, int], extra: int = 1) -> list[str]:
    """``{root}.c.0`` .. ``{root}.c.{depth-1+extra}`` (``extra`` pads the far end for roll days)."""
    return [
        f"{root}.c.{i}" for root, depth in roots.items() for i in range(depth + extra)
    ]


def normalize_definitions(defs: pd.DataFrame) -> pd.DataFrame:
    """instrument_id -> (root, raw_symbol, expiration, activation), outright futures only."""
    cols = ["instrument_id", "root", "raw_symbol", "expiration", "activation"]
    if defs.empty:
        return pd.DataFrame(columns=cols)
    d = identities(defs)
    d = d[d["instrument_class"] == "F"]
    out = d[
        ["instrument_id", "asset", "raw_symbol", "expiration", "activation"]
    ].rename(columns={"asset": "root"})
    return out.reset_index(drop=True)


IDENTITY_EXPIRY_GAP = pd.Timedelta(days=30)


def identity_versions(defs: pd.DataFrame) -> pd.DataFrame:
    """Every distinct definition *version*, each tagged with its identity ``_ident``.

    A version is (instrument_id, raw_symbol, expiration, class, strike) with
    ``first_seen`` = its earliest receipt (re-sends — e.g. month-start snapshots of
    contracts that already expired — never create a new version).

    Versions of one id are ordered by ``first_seen``. A version continues the
    previous identity only if it is the same contract: same class and strike,
    expiration within 30 days (CME revises expirations: GCX1 18:30 → 17:30 UTC in
    2021; SDA and E2DF5 moved a day; ES options renamed "EZH1 C0670" -> "ESH1 C0670"
    in 2010) AND it appeared before that contract expired. Otherwise the id was
    recycled to a new contract (E1D.OPT: id 42993174 = E1DN6 P6940 until 2026-07-02,
    E1DV6 P7475 from 2026-08-21; id 42382116 = E1DJ4 C6800 until 2024-04-04, then
    E1DK4 C4555). Contract listing ``activation`` is NOT used to order identities:
    it dates the whole expiry series, not the moment a strike received this id.
    """
    cols = [
        "instrument_id",
        "raw_symbol",
        "expiration",
        "activation",
        "instrument_class",
        "first_seen",
        "_ident",
    ]
    if defs.empty:
        return pd.DataFrame(columns=cols)
    d = defs.reset_index()
    if "ts_recv" not in d.columns:
        d = d.assign(ts_recv=pd.NaT)
    for c in ("activation", "strike_price"):
        if c not in d.columns:
            d = d.assign(**{c: pd.NaT if c == "activation" else np.nan})
    d["expiration"] = pd.to_datetime(d["expiration"], utc=True)
    d["activation"] = pd.to_datetime(d["activation"], utc=True)
    d["ts_recv"] = pd.to_datetime(d["ts_recv"], utc=True)
    # no receipt time (hand-built frames): fall back to the listing time
    d["first_seen"] = (
        d["ts_recv"]
        .fillna(d["activation"])
        .fillna(pd.Timestamp("1970-01-01", tz="UTC"))
    )
    vkey = [
        "instrument_id",
        "raw_symbol",
        "expiration",
        "instrument_class",
        "strike_price",
    ]
    d = d.sort_values("first_seen", kind="mergesort")
    first_seen = d.groupby(vkey, dropna=False)["first_seen"].transform("min")
    d = d.drop_duplicates(vkey, keep="last").assign(first_seen=first_seen)
    d = d.sort_values(["instrument_id", "first_seen"], kind="mergesort").reset_index(
        drop=True
    )

    prev = d.groupby("instrument_id")[
        ["instrument_class", "strike_price", "expiration"]
    ].shift()
    same_terms = (d["instrument_class"] == prev["instrument_class"]) & (
        (d["strike_price"] == prev["strike_price"])
        | (d["strike_price"].isna() & prev["strike_price"].isna())
    )
    close_expiry = (d["expiration"] - prev["expiration"]).abs() <= IDENTITY_EXPIRY_GAP
    while_alive = d["first_seen"] <= prev["expiration"]
    new_ident = ~(same_terms & close_expiry & while_alive)
    d["_ident"] = new_ident.groupby(d["instrument_id"]).cumsum()
    d["activation"] = d.groupby(["instrument_id", "_ident"])["activation"].transform(
        "min"
    )
    return d.drop(columns=[c for c in ("ts_recv", "index") if c in d.columns])


def identities(defs: pd.DataFrame) -> pd.DataFrame:
    """One row per identity (the contract universe): latest version's terms and
    symbol, earliest activation and first receipt. See ``identity_versions``."""
    v = identity_versions(defs)
    if v.empty:
        return v.drop(columns="_ident")
    g = v.groupby(["instrument_id", "_ident"])
    first_seen = g["first_seen"].transform("min")
    latest = v.assign(first_seen=first_seen).drop_duplicates(
        ["instrument_id", "_ident"], keep="last"
    )
    return latest.drop(columns="_ident").reset_index(drop=True)


def attach_identity(
    daily: pd.DataFrame, defs_or_versions: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Attach to each (instrument_id, session_date) row the contract that held the id.

    Point in time: only versions first received on or before the session day count,
    and the contract must not have expired before the session (expiration as known
    then). If two contracts qualify — an id recycled on the old holder's expiry day —
    the older one keeps that session. Within one contract the latest-known version
    supplies the terms (expiration revisions are not applied retroactively); the
    symbol is the contract's latest name (renames are cosmetic). Rows with no holder
    are dropped as ``unmapped_instrument``.
    """
    empty = pd.DataFrame(columns=list(ANOMALY_COLUMNS))
    if daily.empty:
        return daily, empty
    v = (
        defs_or_versions
        if "_ident" in defs_or_versions.columns
        else identity_versions(defs_or_versions)
    )
    name = v.drop_duplicates(["instrument_id", "_ident"], keep="last").set_index(
        ["instrument_id", "_ident"]
    )["raw_symbol"]
    ident_first = (
        v.groupby(["instrument_id", "_ident"])["first_seen"]
        .min()
        .rename("_ident_first")
    )
    m = (
        daily.reset_index(drop=True)
        .reset_index(names="_row")
        .merge(v, on="instrument_id", how="left")
        .join(ident_first, on=["instrument_id", "_ident"])
    )
    seen_day = m["first_seen"].dt.tz_localize(None).dt.normalize()
    exp_day = m["expiration"].dt.tz_localize(None).dt.normalize()
    known = m["expiration"].notna() & (seen_day <= m["session_date"])
    # latest known version of each contract as of the session
    m = m[known].sort_values(["_row", "_ident", "first_seen"], kind="mergesort")
    m = m.drop_duplicates(["_row", "_ident"], keep="last")
    m = m[exp_day.loc[m.index] >= m["session_date"]]
    # recycled on the old holder's expiry day: the older contract keeps the session
    m = m.sort_values(["_row", "_ident_first"], kind="mergesort").drop_duplicates(
        "_row", keep="first"
    )
    m["raw_symbol"] = name.reindex(
        pd.MultiIndex.from_frame(m[["instrument_id", "_ident"]])
    ).to_numpy()
    unmapped = sorted(set(range(len(daily))) - set(m["_row"]))
    anom = empty
    if unmapped:
        bad = daily.reset_index(drop=True).loc[unmapped]
        a = bad.assign(
            stat_type=np.nan,
            ts_recv=bad.get("settle_available_at"),
            price=bad.get("settle"),
            quantity=np.nan,
        )
        anom = _anomalies(
            a, "unmapped_instrument", "no contract held this id on the session; dropped"
        )
    ok = (
        m.sort_values("_row")
        .drop(columns=["_row", "first_seen", "_ident", "_ident_first"])
        .reset_index(drop=True)
    )
    return ok, anom


def _anomalies(frame: pd.DataFrame, kind: str, detail: str) -> pd.DataFrame:
    a = frame.reindex(
        columns=[c for c in ANOMALY_COLUMNS if c not in ("kind", "detail")]
    )
    return a.assign(kind=kind, detail=detail)[list(ANOMALY_COLUMNS)]


def clean_statistics(stats: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Record hygiene before any value is selected.

    Returns ``(valid_adds, anomalies)``: the add records that survive sentinel
    conversion, ts_ref-regression exclusion and delete application, plus one
    anomaly row per excluded / modified record.
    """
    empty_anom = pd.DataFrame(columns=list(ANOMALY_COLUMNS))
    if stats.empty:
        return stats, empty_anom
    s = stats.reset_index()
    s = s[s["stat_type"].isin(KEPT_STAT_TYPES)].copy()
    anomalies = []

    s["session_date"] = (
        pd.to_datetime(s["ts_ref"], utc=True).dt.tz_localize(None).dt.normalize()
    )

    s["quantity"] = s["quantity"].astype("float64")
    bad_q = s["quantity"] >= float(UNDEF_QUANTITY) - 1
    bad_p = s["price"] >= UNDEF_PRICE_FLOAT - 1
    sentinel_hit = (
        bad_q & s["stat_type"].isin([STAT_OPEN_INTEREST, STAT_CLEARED_VOLUME])
    ) | (bad_p & (s["stat_type"] == STAT_SETTLEMENT_PRICE))
    if sentinel_hit.any():
        anomalies.append(
            _anomalies(s[sentinel_hit], "sentinel", "UNDEF value converted to NaN")
        )
    s.loc[bad_q, "quantity"] = np.nan
    s.loc[bad_p, "price"] = np.nan

    # CME trade dates are Monday–Friday (the Sunday-evening open belongs to Monday).
    # A weekend ts_ref is a re-send, never a session: GC 2011-08-07 and CL 2014-02-23
    # (Sundays; Friday's settles re-sent plus a spurious CLJ4 102.21 vs 102.20), ES
    # options 2023-07-15 and 2024-12-07 (Saturdays). VA-006.
    weekend = s["session_date"].notna() & (s["session_date"].dt.dayofweek >= 5)
    if weekend.any():
        anomalies.append(
            _anomalies(
                s[weekend], "weekend_session", "trade date on a weekend; excluded"
            )
        )
        s = s[~weekend]

    # A settle for session D is struck during D's US hours, so a settle record
    # received before D 00:00 UTC (the evening that opens trade date D) is the
    # prior session's settle carried forward under the new date — not D's settle.
    # Seen in live data (E1D options): flags=1 at ~23:00 UTC the evening before.
    # Also seen the same morning: CLH7 2016-12-05 got "final actual" 53.52 (Friday's
    # settle) at Sun 23:42 and Mon 10:07 ET before the real 53.76 at 19:05 ET; ZQQ6
    # 2016-08-02 got 99.6075 at 08:38 ET before 99.6000. A settle received before
    # 12:00 ET on its session date is a carry only if a later settle for the same
    # (instrument, session) follows: expiring equity-index futures legitimately
    # final-settle in the morning (SOQ — ESU9 3013.61 at 09:49 ET, 2019-09-20) and
    # nothing follows them.
    is_settle = s["stat_type"] == STAT_SETTLEMENT_PRICE
    recv_et = s["ts_recv"].dt.tz_convert(SETTLE_TZ).dt.tz_localize(None)
    last_recv = (
        s["ts_recv"]
        .where(is_settle)
        .groupby([s["instrument_id"], s["session_date"]])
        .transform("max")
    )
    before_session = recv_et < s["session_date"] - pd.Timedelta(
        hours=5
    )  # evening before (≈ 00:00 UTC)
    superseded_morning = (recv_et < s["session_date"] + SETTLE_EARLIEST) & (
        s["ts_recv"] < last_recv
    )
    carry = is_settle & (before_session | superseded_morning)
    if carry.any():
        anomalies.append(
            _anomalies(
                s[carry],
                "prior_settle_carry",
                "settle received before its session began; excluded (info)",
            )
        )
        s = s[~carry]

    # Legacy (FIX/FAST, until ~2015-11) OI / volume records carry no ts_ref; they
    # are published the next morning (02:10 / 07:53 / 09:32 ET in 2013 data). Their
    # session is the latest session whose settle for the same instrument was
    # received before them (so Monday-morning records map to Friday).
    no_ref = s["session_date"].isna()
    infer = no_ref & s["stat_type"].isin([STAT_OPEN_INTEREST, STAT_CLEARED_VOLUME])
    if infer.any():
        settles = s.loc[
            (s["stat_type"] == STAT_SETTLEMENT_PRICE) & s["session_date"].notna(),
            ["instrument_id", "ts_recv", "session_date"],
        ].sort_values("ts_recv")
        left = (
            s.loc[infer, ["instrument_id", "ts_recv"]]
            .reset_index()
            .sort_values("ts_recv")
        )
        # merge_asof rejects uint32 "by" keys (DBN's instrument_id dtype)
        settles["instrument_id"] = settles["instrument_id"].astype("int64")
        left["instrument_id"] = left["instrument_id"].astype("int64")
        got = pd.merge_asof(
            left,
            settles.rename(columns={"session_date": "inferred"}),
            on="ts_recv",
            by="instrument_id",
            direction="backward",
            allow_exact_matches=False,
        ).set_index("index")["inferred"]
        s.loc[got.index, "session_date"] = got
        inferred = infer & s["session_date"].notna()
        if inferred.any():
            anomalies.append(
                _anomalies(
                    s[inferred],
                    "inferred_session",
                    "no ts_ref (legacy feed); session = latest settle session received before (info)",
                )
            )
    no_ref = s["session_date"].isna()
    if no_ref.any():
        anomalies.append(
            _anomalies(
                s[no_ref],
                "missing_ts_ref",
                "ts_ref undefined and not inferable; dropped",
            )
        )
        s = s[~no_ref]

    # ts_ref going backwards within (instrument, stat_type) in receipt order.
    s = s.sort_values(["instrument_id", "stat_type", "ts_recv"], kind="mergesort")
    prior_max = s.groupby(["instrument_id", "stat_type"])["session_date"].transform(
        lambda x: x.cummax().shift()
    )
    regressive = s["session_date"] < prior_max
    # For settles, compare with the final *actual* settle already received for that session.
    flags = s["stat_flags"].astype(int)
    is_final_settle = (
        (s["stat_type"] == STAT_SETTLEMENT_PRICE)
        & (flags & STAT_FLAG_FINAL).astype(bool)
        & (flags & STAT_FLAG_ACTUAL).astype(bool)
    )
    final_px = s["price"].where(is_final_settle)
    by_time = s.sort_values("ts_recv", kind="mergesort")
    clearing_tick = (flags & STAT_FLAG_TRADING_TICK) == 0
    prev_final = (
        final_px.loc[by_time.index]
        .groupby(
            [
                by_time["instrument_id"],
                by_time["session_date"],
                clearing_tick.loc[by_time.index],
            ]
        )
        .transform(lambda x: x.ffill().shift())
        .reindex(s.index)
    )
    contradicts = (
        (s["stat_type"] == STAT_SETTLEMENT_PRICE)
        & prev_final.notna()
        & (s["price"] != prev_final)
    )
    excluded = regressive & contradicts
    late = regressive & ~contradicts
    if excluded.any():
        # e.g. CLK0 final −37.63 received 2020-04-20 labelled 2020-04-17, whose final was 18.27
        anomalies.append(
            _anomalies(
                s[excluded],
                "ts_ref_regression",
                "earlier session date than already received AND contradicts that session's final; excluded",
            )
        )
        s = s[~excluded]
    if late.any():
        # e.g. cleared volume for 2026-06-18 re-published 2026-06-22 after the Juneteenth holiday
        anomalies.append(
            _anomalies(
                s[late.reindex(s.index)],
                "late_revision",
                "late value for an earlier session; kept (info)",
            )
        )

    # Apply deletes: only adds received after the last delete of the same key survive.
    key = ["instrument_id", "stat_type", "session_date"]
    is_del = s["update_action"] == UPDATE_ACTION_DELETE
    if is_del.any():
        anomalies.append(
            _anomalies(s[is_del], "delete_applied", "earlier value(s) retracted")
        )
        last_del = s[is_del].groupby(key)["ts_recv"].max().rename("last_delete")
        s = s.merge(last_del, left_on=key, right_index=True, how="left")
        s = s[~is_del.reindex(s.index, fill_value=False).to_numpy()]
        s = s[s["last_delete"].isna() | (s["ts_recv"] > s["last_delete"])].drop(
            columns="last_delete"
        )
    s = s[s["update_action"] == UPDATE_ACTION_NEW]

    anomalies = [a for a in anomalies if len(a)]
    anom = pd.concat(anomalies, ignore_index=True) if anomalies else empty_anom
    return s, anom


def _last_per_session(s: pd.DataFrame, value_col: str, name: str) -> pd.DataFrame:
    s = (
        s.sort_values("ts_recv")
        .groupby(["instrument_id", "session_date"], as_index=False)
        .last()
    )
    return s[["instrument_id", "session_date", value_col, "ts_recv"]].rename(
        columns={value_col: name, "ts_recv": f"{name}_available_at"}
    )


def normalize_statistics_with_anomalies(
    stats: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Collapse the intraday statistics stream to one row per (contract, session).

    Settlement priority (stat_flags bit1 = actual, bit0 = final): final-actual >
    preliminary-actual > final-theoretical > preliminary-theoretical, latest
    receipt within a tier. Theoretical (bit1=0) records seen in live data are
    placeholders — published at listing (E1DN6 C4550: 0.00 at 13:04 UTC, 32 s
    after activation) or for strikes added intraday — not the EOD settle. When
    only a theoretical settle exists the row keeps ``settle_theoretical = True``
    but ``settle`` is NaN (anomaly ``theoretical_only``).
    ``settle_conflict`` marks sessions with several different final-actual settles.
    OI / cleared volume: the latest valid record for the session.
    """
    cols = [
        "instrument_id",
        "session_date",
        "settle",
        "settle_final",
        "settle_conflict",
        "settle_theoretical",
        "settle_legacy",
        "settle_available_at",
    ]
    s, anom = clean_statistics(stats)
    if s.empty:
        return pd.DataFrame(columns=cols), anom

    st = s[s["stat_type"] == STAT_SETTLEMENT_PRICE].copy()
    flags = st["stat_flags"].astype(int)
    key = ["instrument_id", "session_date"]
    st["settle_final"] = (flags & STAT_FLAG_FINAL).astype(bool)
    st["settle_actual"] = (flags & STAT_FLAG_ACTUAL).astype(bool)
    st["clearing_tick"] = (flags & STAT_FLAG_TRADING_TICK) == 0
    # Legacy flag semantics (FIX/FAST feed, until ~2015-11): bits 0/1 unused — the
    # day's records are flags 4/0 (trading-/clearing-tick) plus a Sunday re-send
    # flagged 1. A session is legacy when no record is "actual" and at least one
    # record is neither final nor actual. Its latest clearing-tick record is used.
    has_actual = st.groupby(key)["settle_actual"].transform("any")
    has_unflagged = (
        (~st["settle_final"] & ~st["settle_actual"])
        .groupby([st[k] for k in key])
        .transform("any")
    )
    st["legacy"] = ~has_actual & has_unflagged

    # Conflicting final-actual settles: resolve by corroboration with the session's
    # latest preliminary-actual settle at the same tick type. Both known event days
    # resolve this way — ES options 2016-08-22: bogus 0.05 finals at 19:19 ET, real
    # final re-sent 23:35 ET (latest is right); 2024-02-01: real final 25.75 at
    # 19:03 ET, bogus 0.02 "final" next morning 08:47 ET (latest is WRONG). Only
    # uncorroborated conflicts keep latest-wins and stay flagged for review.
    tick_key = key + ["clearing_tick"]
    finals = st[st["settle_final"] & st["settle_actual"] & st["price"].notna()]
    prelim = (
        st[~st["settle_final"] & st["settle_actual"] & st["price"].notna()]
        .sort_values("ts_recv", kind="mergesort")
        .groupby(tick_key)["price"]
        .last()
        .rename("prelim_px")
    )
    fin = finals.join(prelim, on=tick_key)
    groups = [fin[k] for k in tick_key]
    in_conflict = fin.groupby(groups)["price"].transform("nunique") > 1
    agrees = fin["price"] == fin["prelim_px"]
    corroborated = agrees.groupby(groups).transform("any")
    rejected = in_conflict & corroborated & ~agrees
    unresolved = in_conflict & ~corroborated
    if rejected.any():
        resolved = _anomalies(
            finals.loc[rejected[rejected].index],
            "final_conflict_resolved",
            "final contradicting the session's preliminary settle; excluded",
        )
        anom = (
            resolved if anom.empty else pd.concat([anom, resolved], ignore_index=True)
        )
        st = st.drop(index=rejected[rejected].index)
    conflict_keys = (
        finals.loc[unresolved[unresolved].index].set_index(key).index.unique()
    )
    if len(conflict_keys):
        conflicts = _anomalies(
            finals.loc[unresolved[unresolved].index],
            "final_conflict",
            "several different final settles, none corroborated by a preliminary; latest kept",
        )
        anom = (
            conflicts if anom.empty else pd.concat([anom, conflicts], ignore_index=True)
        )
    # Priority: tier (MDP3: actual > theoretical, then final > preliminary; legacy:
    # one tier), then clearing tick over trading tick (the clearing-tick value is the
    # official, finer settlement — ES 2020-03-02: 3065.10 vs 3065.00), then latest.
    st["tier"] = np.where(
        st["legacy"],
        0,
        st["settle_actual"].astype(int) * 2 + st["settle_final"].astype(int),
    )
    # Legacy days also carry stand-alone flags-0 records rounded to the trading tick
    # (ESM0 2010-06-10: 16:24 and 20:32 ET = 1083.75) next to flags-4/flags-0 pairs
    # sent at the same instant (1083.75 / 1083.80). Only the flags-0 half of a pair is
    # the clearing-tick value, so it outranks stand-alone records — keeping the
    # convention identical to the MDP3 era (clearing tick) across the whole history.
    trading_at = st.loc[~st["clearing_tick"]].set_index(key + ["ts_recv"]).index
    st["paired_clearing"] = (
        st["legacy"]
        & st["clearing_tick"]
        & st.set_index(key + ["ts_recv"]).index.isin(trading_at)
    )
    st = st.sort_values(
        ["tier", "paired_clearing", "clearing_tick", "ts_recv"], kind="mergesort"
    )
    settle = (
        st.groupby(key, as_index=False)
        .last()[key + ["price", "settle_final", "settle_actual", "legacy", "ts_recv"]]
        .rename(
            columns={
                "price": "settle",
                "ts_recv": "settle_available_at",
                "legacy": "settle_legacy",
            }
        )
    )
    keys = settle.set_index(key).index
    settle["settle_conflict"] = keys.isin(conflict_keys)
    settle["settle_theoretical"] = (
        ~settle.pop("settle_actual").astype(bool) & ~settle["settle_legacy"]
    )
    settle["settle_final"] = (
        settle["settle_final"].astype("boolean").mask(settle["settle_legacy"])
    )
    # A theoretical-only settle is never used as a price: in live data (E1D options,
    # Jun–Aug 2026) all 1,676 such rows were 0.00 placeholders with no OI/volume,
    # vs a median 97-point move to the next session's actual settle.
    theo = settle["settle_theoretical"] & settle["settle"].notna()
    if theo.any():
        t = settle[theo].assign(
            stat_type=STAT_SETTLEMENT_PRICE,
            ts_recv=settle.loc[theo, "settle_available_at"],
            price=settle.loc[theo, "settle"],
            quantity=np.nan,
        )
        placeholder = _anomalies(
            t, "theoretical_only", "only a theoretical settle exists; settle set to NaN"
        )
        anom = (
            placeholder
            if anom.empty
            else pd.concat([anom, placeholder], ignore_index=True)
        )
        settle.loc[theo, "settle"] = np.nan

    oi = _last_per_session(
        s[s["stat_type"] == STAT_OPEN_INTEREST], "quantity", "open_interest"
    )
    vol = _last_per_session(
        s[s["stat_type"] == STAT_CLEARED_VOLUME], "quantity", "cleared_volume"
    )

    out = settle.merge(oi, on=["instrument_id", "session_date"], how="outer")
    out = out.merge(vol, on=["instrument_id", "session_date"], how="outer")
    return out, anom


def normalize_statistics(stats: pd.DataFrame) -> pd.DataFrame:
    return normalize_statistics_with_anomalies(stats)[0]


def build_chain_with_anomalies(
    stats: pd.DataFrame,
    defs: pd.DataFrame,
    roots: Optional[Mapping[str, int]] = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Daily chain plus the anomaly log (see module docstring).

    Ranks are assigned over the definitions universe: every outright of the root
    that is listed (activation) and not expired on the session. Sessions are the
    dates on which the root has at least one settle (drops exchange holidays).
    If ``roots`` is given, ranks are trimmed to ``rank < depth`` per root.
    """
    daily, anom = normalize_statistics_with_anomalies(stats)
    meta = normalize_definitions(defs)
    if daily.empty or meta.empty:
        return pd.DataFrame(columns=list(CHAIN_COLUMNS)), anom

    ident = identities(defs)
    attached, id_anom = attach_identity(daily, ident)
    if len(id_anom):
        anom = id_anom if anom.empty else pd.concat([anom, id_anom], ignore_index=True)
    # Only rows whose valid identity is an outright of a tracked root survive.
    daily = attached[attached["instrument_class"] == "F"][
        list(daily.columns) + ["raw_symbol"]
    ]
    with_root = daily.merge(
        meta[["instrument_id", "raw_symbol", "root"]],
        on=["instrument_id", "raw_symbol"],
        how="inner",
    )
    sessions = with_root.loc[
        with_root["settle"].notna(), ["root", "session_date"]
    ].drop_duplicates()
    grid = sessions.merge(meta, on="root", how="inner")
    exp_day = grid["expiration"].dt.tz_localize(None).dt.normalize()
    act_day = grid["activation"].dt.tz_localize(None).dt.normalize()
    listed = act_day.isna() | (act_day <= grid["session_date"])
    grid = grid[(exp_day >= grid["session_date"]) & listed].copy()
    grid["rank"] = (
        grid.groupby(["root", "session_date"])["expiration"]
        .rank(method="first")
        .astype(int)
        - 1
    )
    if roots is not None:
        depth = grid["root"].map(roots)
        grid = grid[depth.notna() & (grid["rank"] < depth)]

    chain = grid.merge(
        daily, on=["instrument_id", "raw_symbol", "session_date"], how="left"
    )
    for c in ("open_interest", "cleared_volume"):
        chain[c] = chain[c].astype("Int64")
    chain["settle_final"] = chain["settle_final"].astype("boolean")
    chain["settle_conflict"] = chain["settle_conflict"].astype("boolean")
    chain["settle_theoretical"] = chain["settle_theoretical"].astype("boolean")
    chain["settle_legacy"] = chain["settle_legacy"].astype("boolean")
    chain = chain.sort_values(["root", "session_date", "rank"]).reset_index(drop=True)
    return chain[list(CHAIN_COLUMNS)], anom


def build_chain(
    stats: pd.DataFrame,
    defs: pd.DataFrame,
    roots: Optional[Mapping[str, int]] = None,
) -> pd.DataFrame:
    return build_chain_with_anomalies(stats, defs, roots)[0]


class DatabentoFuturesConnector:
    provider = "databento"

    def __init__(self, cfg: Optional[DatabentoConfig] = None, client: Any = None):
        self.cfg = cfg or (None if client is not None else DatabentoConfig.from_env())
        if client is None:
            import databento as db

            client = db.Historical(self.cfg.api_key)
        self.client = client

    @property
    def dataset(self) -> str:
        return self.cfg.dataset if self.cfg else DATASET

    def _get(
        self, symbols: list[str], schema: str, start: str, end: str
    ) -> pd.DataFrame:
        store = self.client.timeseries.get_range(
            dataset=self.dataset,
            symbols=symbols,
            stype_in="continuous",
            schema=schema,
            start=start,
            end=end,
        )
        return store.to_df()

    def estimate_cost(
        self, roots: Mapping[str, int], start: str, end: str
    ) -> dict[str, float]:
        symbols = continuous_symbols(roots)
        return {
            schema: self.client.metadata.get_cost(
                dataset=self.dataset,
                symbols=symbols,
                stype_in="continuous",
                schema=schema,
                start=start,
                end=end,
            )
            for schema in ("statistics", "definition")
        }

    def fetch_chain(
        self,
        start: str,
        end: str,
        roots: Mapping[str, int] = DEFAULT_ROOTS,
    ) -> pd.DataFrame:
        """Daily futures chain for ``roots`` over [start, end) (UTC dates).

        Streams via ``timeseries.get_range`` — fine for weeks/months. For
        multi-year backfills use :meth:`submit_backfill` + :func:`chain_from_files`.
        """
        symbols = continuous_symbols(roots)
        stats = self._get(symbols, "statistics", start, end)
        defs = self._get(symbols, "definition", start, end)
        return build_chain(stats, defs, roots)

    def submit_backfill(
        self,
        start: str,
        end: str,
        roots: Mapping[str, int] = DEFAULT_ROOTS,
        split_duration: str = "month",
    ) -> dict[str, str]:
        """Submit batch jobs (statistics + definition); returns {schema: job_id}.

        Download later with ``client.batch.download(job_id, output_dir=...)``.
        """
        symbols = continuous_symbols(roots)
        jobs = {}
        for schema in ("statistics", "definition"):
            job = self.client.batch.submit_job(
                dataset=self.dataset,
                symbols=symbols,
                stype_in="continuous",
                schema=schema,
                start=start,
                end=end,
                split_duration=split_duration,
            )
            jobs[schema] = job["id"]
        return jobs


STAT_COLUMNS = [
    "instrument_id",
    "ts_ref",
    "stat_type",
    "price",
    "quantity",
    "stat_flags",
    "update_action",
]
DEF_COLUMNS = [
    "instrument_id",
    "instrument_class",
    "asset",
    "raw_symbol",
    "expiration",
    "activation",
]


def reduce_frame(
    df: pd.DataFrame, schema: str, instrument_classes=("F",)
) -> pd.DataFrame:
    """Keep only what the chain needs (index = ts_recv is preserved)."""
    if df.empty:
        return df
    if schema == "statistics":
        return df.loc[df["stat_type"].isin(KEPT_STAT_TYPES), STAT_COLUMNS]
    if schema == "definition":
        cols = [c for c in DEF_COLUMNS if c in df.columns]
        return df.loc[df["instrument_class"].isin(instrument_classes), cols]
    raise ValueError(f"unsupported schema {schema}")


def read_dbn_files(
    paths: list[Path],
    schema: str,
    record_counts: Optional[dict[str, int]] = None,
) -> pd.DataFrame:
    """Read downloaded ``.dbn.zst`` batch files, reduced to the needed rows/columns.

    ``record_counts`` (if given) is filled with the raw record count per file
    name, for the ingest manifest (SOP L0.3).
    """
    import databento as db

    frames = []
    for p in sorted(paths):
        df = db.DBNStore.from_file(p).to_df()
        if record_counts is not None:
            record_counts[Path(p).name] = len(df)
        if df.empty:
            continue
        frames.append(reduce_frame(df, schema))
    return pd.concat(frames) if frames else pd.DataFrame()


def chain_from_files(
    stats_paths: list[Path],
    defs_paths: list[Path],
    roots: Mapping[str, int] = DEFAULT_ROOTS,
    record_counts: Optional[dict[str, int]] = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build (chain, anomalies) from batch files. All months are concatenated
    before collapsing, because a session's OI/final settle can land in the next
    file and the ts_ref-regression check needs the full receipt order."""
    return build_chain_with_anomalies(
        read_dbn_files(stats_paths, "statistics", record_counts),
        read_dbn_files(defs_paths, "definition", record_counts),
        roots,
    )
