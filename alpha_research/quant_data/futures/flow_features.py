"""Daily buying / selling pressure features from CME 1-minute bars (G135).

One table per root, one row per CME trade date, on the **front contract by volume**.
Everything on row *t* uses bars of trade date *t* or earlier, so the table is
truncation-invariant. No quotes and no trade side exist in the bars: who was buying is
*estimated* from prices (bulk volume classification), never observed.

**Trade date.** The bars' ``trade_date``: Chicago time + 7 hours, holiday Globex sessions
carried to the next session. Trade date *t* opens at 18:00 New York time the evening
before and closes at 17:00 New York time on *t* (grains stop at 14:20). Trade dates after
the last settled session are dropped (BARS-KI-1).

**When a row is known.** ``last_bar_end`` is the end of the last minute used: normally 17:00
New York (17:15 or 17:30 before late 2015), never after 18:00 of *t*. That is after the 16:00
cash close, so row *t* can not be traded at that close; use it from the 18:00 reopening on,
or at the next session's open.

**Front contract and roll rule.** The contract of *t* is the one with the largest volume on
*t* itself, among contracts that do not expire before the contract of the previous row (the
roll only goes forward). It is known when the row is known. The previous day's volume would
leave the dying contract in place on every roll day (GC 2016-11-29: 8% of the volume).

**Coverage.** The bars hold the three nearest expiries only (FUT-KI-4, RANGE-KI-1), so on some
sessions the contract the market really trades has no bars. ``front_ok`` is False when

* the front contract is not in a delivery month that ever leads its market
  (:data:`MAIN_MONTHS`: gold's October only looks like the front while December is missing), or
* the settle chain's volume leader of the previous session (``leader``) has no bars on *t*, or
* the front contract is past its roll deadline (``contracts.yaml``) and the next main
  contract has no bars on *t*, so the day volume moves over can not be seen.

``partial_day`` is True when the vendor marks the date as degraded and the row has under
:data:`PARTIAL_BELOW` of the median minutes of the previous :data:`LOOKBACK` rows (CL
2020-02-28: a third of its minutes). The mark comes from the vendor's later audit.

Rows with either mark keep their contract, prices, volume and bar counts, and every feature
is NaN: a thin neighbour contract or half a day is never used as a stand-in. Sessions with no
bars at all (vendor gaps) have no row; they are listed in the build manifest.

Two windows are used, on purpose:

* **whole trade date** (about 23 hours), for what traded: ``signed_volume``, ``ofi``,
  ``vpin``, ``down_up_volume``;
* **day session** (:data:`range_features.DAY_OPEN` to the settlement time in
  ``contracts.yaml``; for ES 09:30 to 16:00 New York), for when it traded: ``vwap_gap``,
  ``last_hour_return``, ``last_hour_volume_share``, ``overnight_return``, ``day_return``,
  ``realized_vol``, ``realized_vol_ratio``.

Definitions (``V`` volume of a minute, ``dP`` its close minus the previous traded minute's
close of the same trade date; the first minute uses close minus open):

* ``signed_volume`` = sum of ``V * (2 * Phi(dP / s) - 1)``, ``s`` the standard deviation of
  the day's ``dP`` (bulk volume classification; Easley, Lopez de Prado & O'Hara 2012,
  AFML ch. 19). Contracts; positive = more classified as buying.
* ``ofi`` = ``signed_volume / volume``, in [-1, 1].
* ``vpin`` = mean of ``|buy - sell| / bucket`` over the last :data:`VPIN_WINDOW` complete
  volume buckets up to the end of *t*. A bucket on *t* is 1/:data:`BUCKETS_PER_DAY` of the
  mean front volume of the previous :data:`LOOKBACK` covered trade dates; a minute that
  crosses a bucket edge is split pro rata; the incomplete last bucket of a day is dropped.
* ``down_up_volume`` = volume of minutes with ``dP < 0`` over volume with ``dP > 0``.
* ``vwap_gap`` = (VWAP - ``day_close``) / ``day_close``, day session only, VWAP of ``(high + low + close) / 3``. Positive:
  the day closed below the average price paid.
* ``last_hour_return`` = log return of the 60 minutes before settlement, from the last trade
  before them; ``last_hour_volume_share`` = their share of day-session volume.
  NaN when nothing traded in that hour (early closes).
* ``overnight_return`` = log(day open / previous day-session close), same contract, NaN if it
  did not trade in the day session of the previous exchange session; ``day_return`` = log(day close / day open).
* ``realized_vol`` = sqrt(252 * sum of squared 5-minute log returns);
  ``realized_vol_ratio`` = it over its mean on the previous :data:`LOOKBACK` covered dates.

Build (writes ``{lake}/features/futures/flow_daily/cme/1d/root=<ROOT>/``, a manifest with
sha256 per file, and one tracker event)::

    python -m alpha_research.quant_data.futures.flow_features build [--roots ES,ZN]

Signed off WARN by the owner on 2026-12-14 (DX139) for the 12 roots outside :data:`THIN_ROOTS`;
ZQ, SR3 and SDA are not signed off.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
import pandas as pd
from scipy.special import ndtr

from alpha_research.quant_data import lake, tracker
from alpha_research.quant_data.futures import range_features as rf
from alpha_research.quant_data.futures.continuous import label_contracts
from alpha_research.quant_data.futures.spec import MONTH_CODES, get_spec
from alpha_research.quant_data.options.spec import session_close
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

log = logging.getLogger(__name__)

UNIVERSE = "cme"
SLUG = f"features/futures/flow_daily/{UNIVERSE}/1d"
ROOTS = rf.ROOTS

#: Too thin to use: trading sits in expiries the bars do not hold (ZQ, SR3) or hardly exists
#: (SDA). Built for completeness; :func:`read_table` refuses them.
THIN_ROOTS = ("ZQ", "SR3", "SDA")

#: Trade dates (covered ones) behind the bucket size and the realized-vol level.
LOOKBACK = 20
MIN_LOOKBACK = 15
BUCKETS_PER_DAY = 50
VPIN_WINDOW = 50
#: Fewer traded minutes than this: the row's features are NaN.
MIN_BARS = 60
PARTIAL_BELOW = 0.9
LAST_HOUR = pd.Timedelta(minutes=60)
#: Delivery months that lead their market. Checked against the settle chain 2026-12-14: no
#: other month leads while the next main month is listed (GC: December above October on
#: 1,034 of 1,034 sessions listing both). Roots not named here: every month.
MAIN_MONTHS = {
    "GC": "GJMQZ",
    "SI": "HKNUZ",
    "HG": "HKNUZ",
    "ZC": "HKNUZ",
    "ZW": "HKNUZ",
    "ZS": "FHKNX",
    "ES": "HMUZ",
    "NQ": "HMUZ",
    "RTY": "HMUZ",
    "ZN": "HMUZ",
}
NY = "America/New_York"

KEYS = ["trade_date", "contract"]
PLAIN_COLUMNS = [
    "date",
    "root",
    "contract",
    "rolled",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "n_bars",
    "n_day_bars",
    "day_open",
    "day_close",
    "volume_share",
    "leader",
    "front_ok",
    "vendor_degraded",
    "partial_day",
    "last_bar_end",
]
FLOW_FEATURES = ["signed_volume", "ofi", "vpin", "down_up_volume"]
CLOCK_FEATURES = [
    "vwap_gap",
    "last_hour_return",
    "last_hour_volume_share",
    "overnight_return",
    "day_return",
    "realized_vol",
    "realized_vol_ratio",
]
FEATURES = [*FLOW_FEATURES, *CLOCK_FEATURES]
COLUMNS = [*PLAIN_COLUMNS, *FEATURES, "vpin_bucket", "n_buckets"]


# ---------------------------------------------------------------------------
# Front contract
# ---------------------------------------------------------------------------


def contract_days(bars: pd.DataFrame) -> pd.DataFrame:
    """Volume per (trade date, contract) with the contract's expiry date."""
    out = bars.groupby(KEYS, sort=True).agg(
        volume=("volume", "sum"), expiration=("expiration", "last")
    )
    out = out.reset_index()
    expiry = pd.to_datetime(out["expiration"], utc=True).dt.tz_convert(NY)
    out["expiry"] = rf._session_dates(expiry.dt.tz_localize(None))
    return out.drop(columns="expiration")


def front_contracts(days: pd.DataFrame) -> pd.DataFrame:
    """The front contract per trade date: largest volume that day, rolling forward only.

    ``days`` is :func:`contract_days`. Rows: ``trade_date, contract, expiry, rolled``.
    """
    rows, held, held_expiry = [], None, pd.Timestamp.min
    for day, known in days.groupby("trade_date"):
        forward = known[known["expiry"] >= held_expiry]
        if len(forward):  # else: only earlier expiries traded, keep the contract
            best = forward.sort_values(["volume", "expiry"]).iloc[-1]
            rolled = held is not None and best["contract"] != held
            held, held_expiry = best["contract"], best["expiry"]
        else:
            rolled = False
        rows.append((day, held, held_expiry, rolled))
    return pd.DataFrame(rows, columns=[*KEYS, "expiry", "rolled"])


def chain_leaders(chain: pd.DataFrame) -> pd.DataFrame:
    """The contract with the largest cleared volume per settled session."""
    known = chain.dropna(subset=["cleared_volume"])
    known = known.sort_values(["session_date", "cleared_volume"])
    last = known.drop_duplicates("session_date", keep="last")
    return pd.DataFrame(
        {
            "session_date": rf._session_dates(last["session_date"]).to_numpy(),
            "leader": last["contract"].to_numpy(),
        }
    )


def next_main(contract: str, months: str) -> str:
    """The next contract of the main cycle after ``contract`` (``GCQ2025`` → ``GCZ2025``)."""
    root, code, year = contract[:-5], contract[-5], int(contract[-4:])
    later = [m for m in sorted(months) if m > code]  # month codes sort by month
    return f"{root}{later[0]}{year}" if later else f"{root}{min(months)}{year + 1}"


def front_coverage(
    front: pd.DataFrame, days: pd.DataFrame, chain: pd.DataFrame, root: str
) -> pd.DataFrame:
    """Add ``leader`` (the chain's, known before *t*) and ``front_ok`` (module docstring)."""
    out = front.assign(trade_date=rf._session_dates(front["trade_date"]))
    out = pd.merge_asof(
        out.sort_values("trade_date"),
        chain_leaders(chain).sort_values("session_date"),
        left_on="trade_date",
        right_on="session_date",
        allow_exact_matches=False,
    ).drop(columns="session_date")
    traded = set(zip(days["trade_date"], days["contract"]))
    months, spec = MAIN_MONTHS.get(root), get_spec(root)
    deadlines = {
        c: spec.roll_deadline(int(c[-4:]), MONTH_CODES.index(c[-5]) + 1, last_trade=e)
        for c, e in set(zip(out["contract"], out["expiry"]))
    }

    def ok(day: pd.Timestamp, contract: str, leader: object) -> bool:
        if isinstance(leader, str) and (day, leader) not in traded:
            return False
        if months is None:
            return True
        if contract[-5] not in months:
            return False
        seen = (day, next_main(contract, months)) in traded
        return seen or day < deadlines[contract]

    columns = ["trade_date", "contract", "leader"]
    out["front_ok"] = [ok(*row) for row in zip(*(out[c] for c in columns))]
    return out


# ---------------------------------------------------------------------------
# One trade date at a time
# ---------------------------------------------------------------------------


def classify(bars: pd.DataFrame) -> pd.DataFrame:
    """Add ``dp`` and the bulk-classified ``buy`` volume to sorted front bars."""
    out = bars.copy()
    by_day = out.groupby("trade_date", sort=False)
    change = by_day["close"].diff()
    out["dp"] = change.fillna(out["close"] - out["open"])
    sigma = out.groupby("trade_date", sort=False)["dp"].transform("std")
    share = ndtr(out["dp"] / sigma.where(sigma > 0))
    out["buy"] = out["volume"].astype(float) * share
    return out


def whole_day(bars: pd.DataFrame) -> pd.DataFrame:
    """Prices, counts and flow sums over the whole trade date, from classified bars."""
    vol = bars["volume"].astype(float)
    frame = bars.assign(
        volume=vol,
        down=vol.where(bars["dp"] < 0, 0.0),
        up=vol.where(bars["dp"] > 0, 0.0),
    )
    out = frame.groupby("trade_date", sort=True).agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
        n_bars=("close", "size"),
        buy=("buy", lambda s: s.sum(min_count=1)),
        down=("down", "sum"),
        up=("up", "sum"),
        last_ts=("ts", "last"),
    )
    out["signed_volume"] = 2.0 * out["buy"] - out["volume"]
    out["ofi"] = out["signed_volume"] / out["volume"]
    out["down_up_volume"] = out["down"] / out["up"].where(out["up"] > 0)
    out["last_bar_end"] = out["last_ts"] + pd.Timedelta(minutes=1)
    return out.drop(columns=["buy", "down", "up", "last_ts"])


def bucket_imbalances(volume: np.ndarray, buy: np.ndarray, size: float) -> np.ndarray:
    """``|buy - sell| / size`` of each complete bucket of one trade date."""
    total = np.concatenate([[0.0], np.cumsum(volume, dtype=float)])
    bought = np.concatenate([[0.0], np.cumsum(buy, dtype=float)])
    n = int(np.floor(total[-1] / size + 1e-9))
    edges = np.interp(size * np.arange(n + 1), total, bought)
    return np.abs(2.0 * np.diff(edges) - size) / size


def vpin(bars: pd.DataFrame, days: pd.DataFrame) -> pd.DataFrame:
    """``vpin, vpin_bucket, n_buckets`` per covered trade date.

    ``days`` is indexed by covered trade date and carries the front ``volume``; dates
    outside it contribute neither buckets nor volume.
    """
    past = days["volume"].shift().rolling(LOOKBACK, min_periods=MIN_LOOKBACK).mean()
    size = past / BUCKETS_PER_DAY
    groups = bars.groupby("trade_date", sort=False).indices
    volume, buy = bars["volume"].to_numpy(float), bars["buy"].to_numpy(float)
    window = np.empty(0)
    rows = []
    for day, bucket in size.items():
        value, count = np.nan, np.nan
        idx = groups.get(day)
        if bucket > 0 and idx is not None and np.isfinite(buy[idx]).all():
            new = bucket_imbalances(volume[idx], buy[idx], float(bucket))
            window = np.concatenate([window, new])[-VPIN_WINDOW:]
            count = float(len(new))
            if len(window) == VPIN_WINDOW:
                value = float(window.mean())
        rows.append((value, bucket, count))
    return pd.DataFrame(
        rows, index=days.index, columns=["vpin", "vpin_bucket", "n_buckets"]
    )


def day_session(bars: pd.DataFrame, root: str) -> pd.DataFrame:
    """VWAP gap and last-hour features of the day session, per trade date."""
    sessions = pd.Series(bars["trade_date"].unique())
    start = pd.Series(
        rf._local_instant(sessions, rf.DAY_OPEN[root]).to_numpy(), index=sessions
    )
    end = pd.Series(session_close(sessions, root).to_numpy(), index=sessions)
    frame = bars.assign(
        start=pd.to_datetime(bars["trade_date"].map(start), utc=True),
        end=pd.to_datetime(bars["trade_date"].map(end), utc=True),
    )
    frame = frame[(frame["ts"] >= frame["start"]) & (frame["ts"] < frame["end"])]
    vol = frame["volume"].astype(float)
    typical = (frame["high"] + frame["low"] + frame["close"]) / 3.0
    late = frame["ts"] >= frame["end"] - LAST_HOUR
    frame = frame.assign(
        vol=vol,
        paid=typical * vol,
        late_vol=vol.where(late, 0.0),
        late=late,
        early_close=frame["close"].where(~late),
    )
    g = frame.groupby("trade_date", sort=True)
    out = g.agg(
        vol=("vol", "sum"),
        paid=("paid", "sum"),
        late_vol=("late_vol", "sum"),
        late=("late", "any"),
        before=("early_close", "last"),  # last trade before the final hour
        close=("close", "last"),
    )
    close = out["close"].where(out["close"] > 0)
    out["vwap_gap"] = (out["paid"] / out["vol"] - close) / close
    ratio = (close / out["before"].where(out["before"] > 0)).where(out["late"])
    out["last_hour_return"] = np.log(ratio)
    out["last_hour_volume_share"] = (out["late_vol"] / out["vol"]).where(out["late"])
    return out[["vwap_gap", "last_hour_return", "last_hour_volume_share"]]


# ---------------------------------------------------------------------------
# One root
# ---------------------------------------------------------------------------


def degraded_dates(
    trade_dates: pd.DatetimeIndex, degraded: Sequence[str]
) -> pd.DatetimeIndex:
    """Trade dates touching a UTC date the vendor marks as degraded: the date itself, and
    the next trade date, which holds its evening (no evening session on Friday)."""
    hit = []
    for bad in pd.to_datetime(list(degraded)):
        later = trade_dates[trade_dates > bad]
        if bad in trade_dates:
            hit.append(bad)
        if bad.dayofweek != 4 and len(later):
            hit.append(later[0])
    return pd.DatetimeIndex(hit)


def expected_sessions(
    trade_dates: pd.Series, sessions: Sequence[pd.Timestamp] = ()
) -> pd.DatetimeIndex:
    """Trade dates with bars plus the exchange sessions inside their span."""
    traded = pd.DatetimeIndex(sorted(trade_dates.unique())).astype("datetime64[ns]")
    known = pd.DatetimeIndex(sorted(sessions)).astype("datetime64[ns]")
    inside = known[(known >= traded.min()) & (known <= traded.max())]
    return traded.union(inside)


def root_features(
    bars: pd.DataFrame,
    chain: pd.DataFrame,
    root: str,
    *,
    degraded: Sequence[str] = (),
    sessions: Sequence[pd.Timestamp] = (),
) -> pd.DataFrame:
    """The daily table of one root.

    ``bars``: ``trade_date, ts_event, contract, expiration``, OHLC, ``volume``.
    ``chain``: ``session_date, contract, cleared_volume`` (the settle chain).
    ``sessions``: the exchange's sessions; one without bars breaks the overnight return.
    """
    bars = bars.assign(
        trade_date=rf._session_dates(bars["trade_date"]),
        ts=pd.to_datetime(bars["ts_event"], utc=True),
    )
    bars = bars[bars["trade_date"] <= pd.Timestamp(chain["session_date"].max())]
    days = contract_days(bars)
    calendar = expected_sessions(days["trade_date"], sessions)
    front = front_coverage(front_contracts(days), days, chain, root)

    # Day-session prices on the front contract, plus the session before (overnight return).
    previous = pd.Series(calendar[:-1], index=calendar[1:])
    prior = front[KEYS].assign(trade_date=front["trade_date"].map(previous)).dropna()
    keys = pd.concat([front[KEYS], prior]).drop_duplicates()
    wanted = bars.merge(keys, on=KEYS).sort_values([*KEYS, "ts"], ignore_index=True)
    prices = rf.session_table(rf.day_session_ohlc(wanted, root), front[KEYS], calendar)
    prices = prices.set_index("trade_date")

    held = wanted.merge(front[KEYS], on=KEYS).sort_values(
        ["trade_date", "ts"], ignore_index=True
    )
    held = classify(held)
    out = front.set_index("trade_date").join(whole_day(held))
    out["n_bars"] = out["n_bars"].fillna(0).astype(int)
    out["n_day_bars"] = prices["n_minutes"].fillna(0).astype(int)
    out["day_open"], out["day_close"] = prices["open"], prices["close"]
    total = days.groupby("trade_date")["volume"].sum()
    out["volume_share"] = out["volume"] / total.reindex(out.index).astype(float)
    out["vendor_degraded"] = out.index.isin(degraded_dates(out.index, degraded))
    usual = out["n_bars"].astype(float).shift().rolling(LOOKBACK, min_periods=1)
    short = out["n_bars"] < PARTIAL_BELOW * usual.median()
    out["partial_day"] = out["vendor_degraded"] & short

    # Features. Thin or partial dates, and dates without the real front contract, are NaN.
    whole = out["front_ok"] & ~out["partial_day"]
    flow_ok = whole & (out["n_bars"] >= MIN_BARS)
    day_ok = whole & (out["n_day_bars"] >= MIN_BARS)
    covered = out.loc[flow_ok]
    out = out.join(vpin(held[held["trade_date"].isin(covered.index)], covered))
    out = out.join(day_session(held, root))

    def log_ratio(a: pd.Series, b: pd.Series) -> pd.Series:
        return np.log(a.where(a > 0).astype(float) / b.where(b > 0).astype(float))

    out["overnight_return"] = log_ratio(out["day_open"], prices["prev_close"])
    out["day_return"] = log_ratio(out["day_close"], out["day_open"])
    out["realized_vol"] = np.sqrt(
        rf.ANNUALISE * prices["var_rv5"].astype(float).clip(lower=0.0)
    )
    out[FLOW_FEATURES] = out[FLOW_FEATURES].where(flow_ok)
    clock = [c for c in CLOCK_FEATURES if c != "realized_vol_ratio"]
    out[clock] = out[clock].where(day_ok)
    vol = out["realized_vol"].dropna()
    level = vol.shift().rolling(LOOKBACK, min_periods=MIN_LOOKBACK).mean()
    out["realized_vol_ratio"] = (vol / level.where(level > 0)).reindex(out.index)

    out["root"] = root
    out["date"] = out.index
    return out.reset_index(drop=True)[COLUMNS]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def table_root(settings: Optional[QuantDataSettings] = None) -> Path:
    s = settings or QuantDataSettings.from_env()
    base = s.data_lake_root / DatasetLayer.FEATURES.value / "futures"
    return base / "flow_daily" / UNIVERSE / "1d"


def _bars_manifest(settings: QuantDataSettings) -> dict:
    path = settings.data_lake_root / "clean/databento/bars/cme_futures/1m"
    return json.loads((path / "_ingest_manifest.json").read_text())


def load_bars(root: str, *, settings: QuantDataSettings) -> pd.DataFrame:
    columns = ["trade_date", "ts_event", "raw_symbol", "expiration"]
    bars = lake.get_futures_bars(
        [root], columns=[*columns, *rf.PRICE_COLUMNS, "volume"], settings=settings
    )
    return label_contracts(bars)


def load_chain(root: str, *, settings: QuantDataSettings) -> pd.DataFrame:
    """Cleared volume per contract and session from the signed-off settle chain."""
    import pyarrow.dataset as pads

    path = settings.data_lake_root / "clean/databento/futures_chain/cme/1d"
    chain = (
        pads.dataset(path, format="parquet", partitioning="hive")
        .to_table(
            columns=["session_date", "raw_symbol", "expiration", "cleared_volume"],
            filter=pads.field("root") == root,
        )
        .to_pandas()
    )
    return label_contracts(chain)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def exchange_sessions(root: str, *, settings: QuantDataSettings) -> list[pd.Timestamp]:
    """Sessions of ``root``: the settle chain's, plus vendor-degraded open days.

    New York Stock Exchange holidays are left out: the chain carries settles on some of them
    (Good Friday, 2018-12-05) when the product did not trade. Where it did trade, the bars
    bring the date back (:func:`expected_sessions`).
    """
    import exchange_calendars as xc

    from alpha_research.quant_data.paths import DataLakeConfig
    from alpha_research.quant_data.pipelines.ingest_futures_bars import sessions_by_root

    request = _bars_manifest(settings)["request"]
    config = DataLakeConfig(root=settings.data_lake_root)
    known = sessions_by_root(config, request["start"], request["end"])[root]
    nyse = xc.get_calendar("XNYS", start="2010-01-01")
    return sorted(set(known) & set(nyse.sessions.tz_localize(None)))


def build(
    roots: Sequence[str] = ROOTS,
    *,
    settings: Optional[QuantDataSettings] = None,
    record: bool = True,
) -> dict:
    """Build every root's table, write it with a manifest, record the build."""
    s = settings or QuantDataSettings.from_env()
    started = time.time()
    source = _bars_manifest(s)
    degraded = [x["date"] for x in source["condition"]["not_available"]]
    base = table_root(s)
    per_root = {}
    for root in roots:
        t0 = time.time()
        sessions = exchange_sessions(root, settings=s)
        table = root_features(
            load_bars(root, settings=s),
            load_chain(root, settings=s),
            root,
            degraded=degraded,
            sessions=sessions,
        )
        expected = expected_sessions(table["date"], sessions)
        missing = expected.difference(pd.DatetimeIndex(table["date"]))
        path = base / f"root={root}" / "part-000.parquet"
        rf._write(table, path)
        per_root[root] = {
            "rows": len(table),
            "span": [str(table["date"].min().date()), str(table["date"].max().date())],
            "sessions_without_bars": [str(d.date()) for d in missing],
            "front_missing": int((~table["front_ok"]).sum()),
            "partial_days": int(table["partial_day"].sum()),
            "with_ofi": int(table["ofi"].notna().sum()),
            "with_day_features": int(table["day_return"].notna().sum()),
            "rolls": int(table["rolled"].sum()),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
        log.info("%s: %d rows (%.1fs)", root, len(table), time.time() - t0)
    manifest = {
        "dataset": SLUG,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "code_version": rf._git_sha(),
        "inputs": {
            "databento/bars/cme_futures/1m": {
                "jobs": source["jobs"],
                "finished_at": source["finished_at"],
                "rows": source["outputs"]["rows"],
            },
            "databento/futures_chain/cme/1d": "cleared_volume, for front_ok only",
        },
        "parameters": {
            "lookback": LOOKBACK,
            "min_lookback": MIN_LOOKBACK,
            "buckets_per_day": BUCKETS_PER_DAY,
            "vpin_window": VPIN_WINDOW,
            "min_bars": MIN_BARS,
            "partial_below": PARTIAL_BELOW,
        },
        "columns": COLUMNS,
        "rows": sum(r["rows"] for r in per_root.values()),
        "roots": per_root,
        "seconds": round(time.time() - started, 1),
    }
    path = base / "_build_manifest.json"
    path.write_text(json.dumps(manifest, indent=2, default=str))
    if record:
        first = min(r["span"][0] for r in per_root.values())
        last = max(r["span"][1] for r in per_root.values())
        tracker.record_safely(
            "ingest",
            SLUG,
            f"derived table (G135) from databento/bars/cme_futures/1m: rows "
            f"{manifest['rows']:,}, {len(per_root)} roots, {first} → {last}",
            status="success",
            ref=str(path),
            details={"code_version": manifest["code_version"], "derived": True},
        )
    return manifest


def read_table(
    roots: Optional[Sequence[str]] = None,
    *,
    end: Optional[str | pd.Timestamp] = None,
    allow_thin: bool = False,
    settings: Optional[QuantDataSettings] = None,
) -> pd.DataFrame:
    """Read the built tables of ``roots`` (default: every root that is not too thin).

    ``end``: last trade date to read. Later rows are filtered at the file, so a study of the
    training period never holds one (DX136).
    """
    wanted = [r for r in ROOTS if r not in THIN_ROOTS] if roots is None else list(roots)
    thin = [r for r in wanted if r in THIN_ROOTS]
    if thin and not allow_thin:
        raise ValueError(f"{thin}: too thin to use (see THIN_ROOTS); allow_thin=True")
    base = table_root(settings)
    rows = None if end is None else [("date", "<=", pd.Timestamp(end))]
    frames = [
        pd.read_parquet(base / f"root={r}" / "part-000.parquet", filters=rows)
        for r in wanted
    ]
    return pd.concat(frames, ignore_index=True)


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m alpha_research.quant_data.futures.flow_features"
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build the daily flow tables into the lake")
    b.add_argument("--roots", default=",".join(ROOTS))
    b.add_argument("--no-record", action="store_true", help="write no tracker event")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    roots = [r.strip() for r in args.roots.split(",") if r.strip()]
    manifest = build(roots, record=not args.no_record)
    print(json.dumps(manifest, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())


__all__ = [
    "BUCKETS_PER_DAY",
    "COLUMNS",
    "FEATURES",
    "LOOKBACK",
    "ROOTS",
    "SLUG",
    "THIN_ROOTS",
    "VPIN_WINDOW",
    "bucket_imbalances",
    "build",
    "chain_leaders",
    "classify",
    "contract_days",
    "front_contracts",
    "front_coverage",
    "next_main",
    "read_table",
    "root_features",
    "vpin",
]
