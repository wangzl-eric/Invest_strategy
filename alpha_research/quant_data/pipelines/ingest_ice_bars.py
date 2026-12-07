"""Clean layer of the Databento ICE daily bars (DATA-4, goal G77).

Raw input (bought 2026-12-07 on the owner's word, pulled by ``scripts/pull_ice_bars.py``): ``ohlcv-1d`` and
``definition`` of continuous ranks on three ICE venues, 2018-12-23 to 2026-12-06, under
``{lake}/raw/databento/futures_bars/ice/1d/``, one pull manifest ``_manifest_<UTC stamp>.json`` per pull. Two
pulls so far, both read:

  calendar ranks c.0-c.2 (12 roots)   IFUS.IMPACT MFS, MME, SB, KC, CC, CT · IFLL.IMPACT Z, R, I, SO3 · IFEU.IMPACT G, C
  volume ranks   v.0-v.1 (9 roots)    the same without I, G and C (their calendar ranks already pair two traded months)

A bar is keyed by (date, root, roll, rank), ``roll`` ``c`` (calendar) or ``v`` (volume). The same contract on
the same date can sit in both families (e.g. CC.c.1 and CC.v.0); both rows are kept, and the two must agree
field by field (``pull_disagreement`` otherwise).

What the clean layer is (each rule names an anomaly kind; nothing is dropped without a row in
``_anomalies.parquet``):

* ``off_market_trades`` — each venue has a second publisher for off-market trades (blocks, EFPs; Databento
  publishers 84, 98 and 100, venue ``XOFF``). Their bars are not exchange price formation (4,508 of the IFUS
  ones have a zero close), so only the exchange publisher (57, 97, 99) is kept. Dropped, logged.
* ``weekend_bar`` — a bar dated Saturday or Sunday (UTC). ICE opens some markets on Sunday evening; those
  trades belong to Monday's trade date but the ``ohlcv-1d`` bar is cut on the UTC day. Dropped, logged.
* ``zero_price_field`` — an exchange bar with an open, high, low or close of 0 or less. The field is set to
  NaN, the bar is kept and logged.
* ``ohlc_inconsistent`` — low above the open or close, or high below them. Kept, flagged, logged.
* ``unmapped_instrument`` — no definition for the bar's instrument id. Dropped, logged.
* ``expiration_revised`` — the instrument's definition changed its expiration during the window; the bar
  carries the definition valid on its date (point in time). Kept, flagged, logged.
* ``rank_order`` — on a date the calendar ranks of a root are not in strictly increasing expiration order, or
  one instrument fills two ranks of one family. Kept, flagged, logged.
* ``pull_disagreement`` — the same contract on the same date carries different prices or volume in two rows
  (two pulls). Both kept, flagged, logged; verification fails on any.
* ``after_expiry`` — a bar dated after its contract's expiration. Kept, flagged, logged.
* ``price_scale`` and ``price_jump`` are read once per contract and date (the union of both families), then
  applied to every row of that bar.
* ``price_scale`` — a bar whose close is a tenth (0.08 to 0.12) or ten times (8 to 12) the median close of
  the same instrument's three bars before and three after: a vendor scale error (seen 2021-08-13 on MFS and
  MME, 2024-08-09 on I, every price of the bar a tenth). Prices set to NaN, bar kept, logged; never rescaled.
* ``price_jump`` — the same instrument's close moves by more than 25% (log) from its previous bar. Kept,
  flagged, logged (information; a real move or a bad print).

Ranks and delivery cycles: Databento's ``c.N`` ranks every listed contract by expiration, including serial
months that hardly trade (ICE cocoa lists an April contract that expires on 3 March, before the March
contract). So ``c.0`` is often a dead contract. Each bar carries its ``month_code`` and ``traded_cycle``:
True when the month holds at least 1% of the root's exchange volume over the window (``CYCLE_SHARE``), a rule
read from the data (each contract and date counted once) and recorded per root in the manifest. Carry is read
only from ``traded_cycle`` contracts. One rule for all twelve roots: a ``carry_ready`` day has two distinct
traded-cycle contracts with a close on the date, from every rank pulled (calendar for all twelve, volume for
the nine). The volume ranks fix what the calendar ranks miss: Databento's ``v.N`` ranks by the previous day's
volume, so v.0 and v.1 are the two most traded contracts.

What the close is: the last trade of the UTC day on the exchange, **not a settlement price**. It is fit for
carry read from two traded-cycle contracts on the same date (both are last trades of the same day), with the caveat that a
thin front rank may have last traded hours before the next rank. It is not fit for daily returns against a
settle-based series, or for anything that needs the official settle.

Output:
    {lake}/clean/databento/futures_bars/ice/1d/root=<ROOT>/part-000.parquet
    {lake}/clean/databento/futures_bars/ice/1d/_anomalies.parquet
    {lake}/clean/databento/futures_bars/ice/1d/_ingest_manifest.json      (L0: hashes, records, coverage)
    {lake}/raw/databento/futures_bars/ice/1d/_manifests/ice_clean_<UTC stamp>.json   (a copy per run)

Usage:
    PYTHONPATH=. python -m alpha_research.quant_data.pipelines.ingest_ice_bars
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

import numpy as np
import pandas as pd

from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import (
    DatasetFrequency,
    DatasetId,
    DatasetLayer,
    MarketDataKind,
)
from alpha_research.quant_data.tracker import record_ingest

log = logging.getLogger(__name__)

ICE_ID = DatasetId(
    "databento", MarketDataKind.FUTURES_BARS, "ice", DatasetFrequency.DAY
)
ROOTS = {
    "IFUS.IMPACT": ["MFS", "MME", "SB", "KC", "CC", "CT"],
    "IFLL.IMPACT": ["Z", "R", "I", "SO3"],
    "IFEU.IMPACT": ["G", "C"],
}
EXCHANGE_PUBLISHERS = {57: "IFEU", 97: "IFUS", 99: "IFLL"}
OFF_MARKET_PUBLISHERS = {84: "IFEU", 98: "IFUS", 100: "IFLL"}
PRICE_JUMP = 0.25
SCALE_BANDS = ((0.08, 0.12), (8.0, 12.0))
CYCLE_SHARE = 0.01
PRICES = ["open", "high", "low", "close"]
COLUMNS = [
    "date",
    "root",
    "roll",
    "rank",
    "symbol",
    "venue",
    "publisher_id",
    "instrument_id",
    "raw_symbol",
    "expiration",
    "currency",
    "unit_of_measure_qty",
    "min_price_increment",
    "month_code",
    "traded_cycle",
    *PRICES,
    "volume",
    "flags",
]
KINDS = (
    "off_market_trades",
    "weekend_bar",
    "zero_price_field",
    "ohlc_inconsistent",
    "unmapped_instrument",
    "expiration_revised",
    "rank_order",
    "after_expiry",
    "price_scale",
    "price_jump",
    "pull_disagreement",
)
DROPPED = ("off_market_trades", "weekend_bar", "unmapped_instrument")
BAR_FIELDS = [*PRICES, "volume"]


# ----------------------------------------------------------------- reading raw


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pull_manifests(raw: Path) -> list[Path]:
    """Every pull manifest under the raw folder, oldest first; each pull's files are read."""
    found = sorted(raw.glob("_manifest_*.json"))
    if not found:
        raise FileNotFoundError(f"no pull manifest _manifest_*.json under {raw}")
    return found


def check_raw_files(raw: Path, pull: dict) -> list[dict]:
    """L0 on the raw side: every file of the pull manifest present, size and sha256 recomputed."""
    out = []
    for job in pull["jobs"]:
        schema = job["request"]["schema"]
        for f in job["files"]:
            hits = glob.glob(
                str(raw / schema / job["job_id"] / "**" / f["file"]), recursive=True
            )
            path = Path(hits[0]) if hits else None
            sha = _sha256(path) if path else ""
            out.append(
                {
                    "job_id": job["job_id"],
                    "dataset": job["request"]["dataset"],
                    "schema": schema,
                    "file": f["file"],
                    "present": bool(path),
                    "size": path.stat().st_size if path else None,
                    "size_expected": f["size"],
                    "sha256": sha,
                    "sha256_pull": f["sha256"],
                    "sha256_vendor": f.get("vendor_sha256", ""),
                    "ok": bool(path)
                    and sha == f["sha256"]
                    and (not f.get("vendor_sha256") or sha == f["vendor_sha256"])
                    and path.stat().st_size == f["size"],
                    "path": str(path.relative_to(raw)) if path else "",
                }
            )
    return out


def read_dbn(paths: Iterable[Path]) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Records of the DBN files with their continuous symbol; record count per ``<job_id>/<file>``.

    The vendor names a job's file after venue, window and schema only, so two jobs share file names.
    """
    import databento as db

    frames, counts = [], {}
    for p in paths:
        df = db.DBNStore.from_file(str(p)).to_df(map_symbols=True).reset_index()
        counts[f"{p.parent.name}/{p.name}"] = int(len(df))
        frames.append(df)
    return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()), counts


def raw_paths(raw: Path, schema: str) -> list[Path]:
    return sorted(
        Path(p)
        for p in glob.glob(str(raw / schema / "**" / "*.dbn.zst"), recursive=True)
    )


# ----------------------------------------------------------------- cleaning (pure; golden-tested)


def split_symbol(symbol: pd.Series) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """``CC.v.1`` -> root ``CC``, roll ``v``, rank 1."""
    parts = symbol.astype(str).str.rsplit(".", n=2)
    roll = parts.str[1]
    if not roll.isin(["c", "v"]).all():
        raise ValueError(
            f"continuous rolls with no rule: {sorted(set(roll) - {'c', 'v'})}"
        )
    return parts.str[0], roll, parts.str[2].astype(int)


def definitions_asof(defs: pd.DataFrame) -> pd.DataFrame:
    """One row per (instrument_id, definition change): the fields a bar needs, with ``valid_from``."""
    d = defs.copy()
    d["valid_from"] = (
        pd.to_datetime(d["ts_event"], utc=True).dt.tz_localize(None).dt.normalize()
    )
    d["expiration"] = pd.to_datetime(d["expiration"], utc=True).dt.tz_localize(None)
    keep = [
        "instrument_id",
        "valid_from",
        "raw_symbol",
        "expiration",
        "currency",
        "unit_of_measure_qty",
        "min_price_increment",
    ]
    d = d[[c for c in keep if c in d.columns]]
    d = d.sort_values(["instrument_id", "valid_from"])
    # keep a row only when a field changes (the vendor repeats each definition daily)
    fields = [c for c in keep if c not in ("instrument_id", "valid_from")]
    changed = d.groupby("instrument_id")[fields].shift().ne(d[fields]).any(axis=1)
    return d[changed].reset_index(drop=True)


def _log(rows: pd.DataFrame, kind: str, note: str = "") -> pd.DataFrame:
    if rows.empty:
        return pd.DataFrame()
    out = rows.copy()
    out["kind"] = kind
    out["note"] = note
    return out


def clean_bars(
    bars: pd.DataFrame, defs: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Exchange bars keyed by (date, root, roll, rank) with their point-in-time definition, and the anomaly log."""
    logs = []
    b = bars.copy()
    b["date"] = (
        pd.to_datetime(b["ts_event"], utc=True).dt.tz_localize(None).dt.normalize()
    )
    b["root"], b["roll"], b["rank"] = split_symbol(b["symbol"])
    b["publisher_id"] = b["publisher_id"].astype(int)
    b["venue"] = b["publisher_id"].map({**EXCHANGE_PUBLISHERS, **OFF_MARKET_PUBLISHERS})
    unknown = b[b["venue"].isna()]
    if not unknown.empty:
        raise ValueError(
            f"publisher ids with no rule: {sorted(unknown['publisher_id'].unique().tolist())}"
        )

    off = b["publisher_id"].isin(list(OFF_MARKET_PUBLISHERS))
    logs.append(
        _log(
            b[off],
            "off_market_trades",
            "venue XOFF: blocks and EFPs, not exchange trades",
        )
    )
    b = b[~off]

    weekend = b["date"].dt.day_of_week >= 5
    logs.append(
        _log(
            b[weekend],
            "weekend_bar",
            "UTC weekend bar (Sunday-evening open belongs to Monday)",
        )
    )
    b = b[~weekend].copy()

    flags = pd.Series([[] for _ in range(len(b))], index=b.index, dtype=object)

    def flag(mask: pd.Series, name: str) -> None:
        for i in b.index[mask]:
            flags[i].append(name)

    zero = (b[PRICES] <= 0).any(axis=1)
    logs.append(
        _log(
            b[zero],
            "zero_price_field",
            "field(s) of 0 or less set to NaN: " + ",".join(PRICES),
        )
    )
    flag(zero, "zero_price_field")
    for c in PRICES:
        b[c] = b[c].where(b[c] > 0)

    lo, hi = b[["open", "close"]].min(axis=1), b[["open", "close"]].max(axis=1)
    bad = (b["low"] > lo + 1e-12) | (b["high"] < hi - 1e-12)
    logs.append(_log(b[bad], "ohlc_inconsistent"))
    flag(bad, "ohlc_inconsistent")

    d = definitions_asof(defs)
    b = b.sort_values("date")
    merged = pd.merge_asof(
        b.reset_index(),
        d.sort_values("valid_from"),
        left_on="date",
        right_on="valid_from",
        by="instrument_id",
        direction="backward",
    ).set_index("index")
    # a bar before the instrument's first definition takes the first one
    first = d.drop_duplicates("instrument_id", keep="first").set_index("instrument_id")
    miss = merged["raw_symbol"].isna() & merged["instrument_id"].isin(first.index)
    for c in [
        "raw_symbol",
        "expiration",
        "currency",
        "unit_of_measure_qty",
        "min_price_increment",
    ]:
        if c in merged:
            merged.loc[miss, c] = merged.loc[miss, "instrument_id"].map(first[c])
    unmapped = merged["raw_symbol"].isna()
    logs.append(_log(merged[unmapped], "unmapped_instrument"))
    merged = merged[~unmapped]
    flags = flags.reindex(merged.index)

    n_exp = d.groupby("instrument_id")["expiration"].nunique()
    revised_ids = n_exp[n_exp > 1].index
    final_exp = d.drop_duplicates("instrument_id", keep="last").set_index(
        "instrument_id"
    )["expiration"]
    rev = merged["instrument_id"].isin(revised_ids) & (
        merged["expiration"] != merged["instrument_id"].map(final_exp)
    )
    logs.append(
        _log(
            merged[rev],
            "expiration_revised",
            "bar keeps the definition valid on its date",
        )
    )
    for i in merged.index[rev]:
        flags[i].append("expiration_revised")

    g = merged.sort_values(["root", "roll", "date", "rank"]).groupby(
        ["root", "roll", "date"]
    )
    order_bad = g["expiration"].transform(
        lambda s: not s.is_monotonic_increasing or s.duplicated().any()
    )
    order_bad = order_bad & (merged["roll"] == "c").reindex(order_bad.index)
    dup_inst = g["instrument_id"].transform(lambda s: s.duplicated(keep=False).any())
    ro = (order_bad | dup_inst).reindex(merged.index).fillna(False).astype(bool)
    logs.append(_log(merged[ro], "rank_order"))
    for i in merged.index[ro]:
        flags[i].append("rank_order")

    after = merged["date"] > merged["expiration"].dt.normalize()
    logs.append(_log(merged[after], "after_expiry"))
    for i in merged.index[after]:
        flags[i].append("after_expiry")

    bar = pd.MultiIndex.from_frame(merged[["instrument_id", "date"]])
    fields = merged[BAR_FIELDS].astype(float).fillna(-1.0)
    differ = (
        fields.groupby([merged["instrument_id"], merged["date"]]).transform("nunique")
        > 1
    ).any(axis=1)
    logs.append(
        _log(
            merged[differ],
            "pull_disagreement",
            "same contract and date, different fields in two rows",
        )
    )
    for i in merged.index[differ]:
        flags[i].append("pull_disagreement")

    # one series per contract: each (contract, date) once, whichever family it came in
    s = merged.drop_duplicates(["instrument_id", "date"]).sort_values(
        ["instrument_id", "date"]
    )
    near = s.groupby("instrument_id")["close"].transform(
        lambda x: pd.concat([x.shift(k) for k in (-3, -2, -1, 1, 2, 3)], axis=1).median(
            axis=1
        )
    )
    ratio = s["close"] / near
    scale_bar = pd.Series(False, index=s.index)
    for lo_, hi_ in SCALE_BANDS:
        scale_bar |= ratio.between(lo_, hi_)
    scaled = pd.MultiIndex.from_frame(s.loc[scale_bar, ["instrument_id", "date"]])
    scale = pd.Series(bar.isin(scaled), index=merged.index)
    logs.append(
        _log(
            merged[scale],
            "price_scale",
            "prices set to NaN; a tenth or ten times the neighbours",
        )
    )
    for i in merged.index[scale]:
        flags[i].append("price_scale")
    merged.loc[scale, PRICES] = np.nan
    s = merged.drop_duplicates(["instrument_id", "date"]).sort_values(
        ["instrument_id", "date"]
    )
    jump_bar = np.log(s["close"]).groupby(s["instrument_id"]).diff().abs() > PRICE_JUMP
    jumped = pd.MultiIndex.from_frame(s.loc[jump_bar, ["instrument_id", "date"]])
    jump = pd.Series(bar.isin(jumped), index=merged.index)
    logs.append(
        _log(merged[jump], "price_jump", f"|log change of close| > {PRICE_JUMP}")
    )
    for i in merged.index[jump]:
        flags[i].append("price_jump")

    merged["month_code"] = (
        merged["raw_symbol"].astype(str).str.extract(r"FM([FGHJKMNQUVXZ])\d{4}")[0]
    )
    cyc = cycles(merged)
    merged["traded_cycle"] = [
        bool(mc in cyc.get(r, ()))
        for r, mc in zip(merged["root"], merged["month_code"])
    ]
    merged["flags"] = flags.map(lambda x: ";".join(sorted(set(x))))
    clean = merged.sort_values(["root", "date", "roll", "rank"])[COLUMNS].reset_index(
        drop=True
    )
    keys = clean.duplicated(["date", "root", "roll", "rank"])
    if keys.any():
        raise ValueError(
            f"{int(keys.sum())} duplicate (date, root, roll, rank) keys after cleaning"
        )
    anomalies = (
        pd.concat([x for x in logs if not x.empty], ignore_index=True)
        if any(not x.empty for x in logs)
        else pd.DataFrame(columns=["kind"])
    )
    keep = [
        c
        for c in [
            "kind",
            "note",
            "date",
            "root",
            "roll",
            "rank",
            "symbol",
            "publisher_id",
            "instrument_id",
            "raw_symbol",
            "expiration",
            *PRICES,
            "volume",
        ]
        if c in anomalies.columns
    ]
    return clean, anomalies[keep].reset_index(drop=True)


def cycles(bars: pd.DataFrame) -> Dict[str, list]:
    """Per root, the month codes holding at least ``CYCLE_SHARE`` of its exchange volume (each bar once)."""
    if {"instrument_id", "date"} <= set(bars.columns):
        bars = bars.drop_duplicates(["instrument_id", "date"])
    v = bars.groupby(["root", "month_code"])["volume"].sum()
    share = v / v.groupby(level=0).transform("sum")
    return {
        r: sorted(s[s >= CYCLE_SHARE].index.get_level_values(1))
        for r, s in share.groupby(level=0)
    }


def coverage(clean: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
    """Per root: share of its exchange trading days (any rank traded) with a usable close, per rank, and the
    carry-ready days (two distinct traded-cycle contracts with a close) from every rank and from calendar only.
    """

    def ready_days(x: pd.DataFrame) -> int:
        tc = x[x["traded_cycle"] & x["close"].notna()]
        return int((tc.groupby("date")["instrument_id"].nunique() >= 2).sum())

    out: Dict[str, Dict[str, Any]] = {}
    for root, g in clean.groupby("root"):
        days = g["date"].nunique()
        ranks = {}
        for (roll, k), gk in g[g["close"].notna()].groupby(["roll", "rank"]):
            ranks[f"{roll}.{k}"] = round(gk["date"].nunique() / days, 4)
        tc = g[g["traded_cycle"] & g["close"].notna()]
        ready = ready_days(g)
        ready_c = ready_days(g[g["roll"] == "c"])
        out[root] = {
            "days": int(days),
            "rolls": sorted(g["roll"].unique().tolist()),
            "carry_ready_days": ready,
            "carry_ready_share": round(ready / days, 4) if days else None,
            "carry_ready_share_calendar_only": round(ready_c / days, 4)
            if days
            else None,
            # calendar rank of the nearest traded-cycle contract (how often c.0 is a serial month)
            "traded_cycle_front_rank": tc[tc["roll"] == "c"]
            .groupby("date")["rank"]
            .min()
            .value_counts()
            .sort_index()
            .to_dict(),
            "first": str(g["date"].min().date()),
            "last": str(g["date"].max().date()),
            **ranks,
        }
    return out


# ----------------------------------------------------------------- the run


def ingest(
    settings: Optional[QuantDataSettings] = None, raw: Optional[Path] = None
) -> Tuple[IngestManifest, Path]:
    settings = settings or QuantDataSettings.from_env()
    lake = DataLakeConfig(settings.data_lake_root)
    raw = raw or dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ICE_ID)
    out = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ICE_ID)
    pull_paths = pull_manifests(raw)
    pulls = [json.loads(p.read_text()) for p in pull_paths]
    jobs = [j for pull in pulls for j in pull["jobs"]]
    man = IngestManifest(
        dataset=ICE_ID.slug(),
        request={
            "raw": str(raw.relative_to(lake.root)),
            "pull_manifests": [p.name for p in pull_paths],
            "pull_purposes": [pull.get("purpose", "") for pull in pulls],
            "pull_requests": [j["request"] for j in jobs],
            "owner_go": sorted({pull.get("owner_go", "") for pull in pulls}),
        },
        jobs={j["job_id"]: j["request"]["schema"] for j in jobs},
    )
    path = out / "_ingest_manifest.json"
    try:
        files = [f for pull in pulls for f in check_raw_files(raw, pull)]
        bad = [f for f in files if not f["ok"]]
        if bad:
            raise RuntimeError(
                f"L0: {len(bad)} raw files missing or failing sha256/size: {[f['file'] for f in bad]}"
            )
        bars, n_bars = read_dbn(raw_paths(raw, "ohlcv-1d"))
        defs, n_defs = read_dbn(raw_paths(raw, "definition"))
        for f in files:
            f["n_records"] = {**n_bars, **n_defs}.get(f"{f['job_id']}/{f['file']}")
            man.add_file(
                f["job_id"],
                f["file"],
                {k: f[k] for k in ("schema", "size", "sha256", "ok", "path")},
                f["n_records"],
            )
        man.record_counts = {
            "ohlcv-1d": {"records": int(len(bars)), "files": len(n_bars)},
            "definition": {"records": int(len(defs)), "files": len(n_defs)},
        }
        man.condition = _conditions(raw)
        clean, anomalies = clean_bars(bars, defs)
        accounted = len(clean) + int(anomalies["kind"].isin(DROPPED).sum())
        if accounted != len(bars):
            raise RuntimeError(
                f"records not accounted for: {len(bars)} read, {accounted} clean or dropped"
            )
        out.mkdir(parents=True, exist_ok=True)
        for root, g in clean.groupby("root"):
            d = out / f"root={root}"
            d.mkdir(parents=True, exist_ok=True)
            g.to_parquet(d / "part-000.parquet", index=False)
        anomalies.astype(
            {"publisher_id": "Int64"} if "publisher_id" in anomalies else {}
        ).to_parquet(out / "_anomalies.parquet", index=False)
        counts = anomalies["kind"].value_counts().to_dict()
        man.anomalies = {k: int(counts.get(k, 0)) for k in KINDS}
        bars_by_kind = (
            anomalies.drop_duplicates(["kind", "instrument_id", "date"])["kind"]
            .value_counts()
            .to_dict()
        )
        shared = clean.duplicated(["instrument_id", "date"], keep=False)
        man.outputs = {
            "rows": int(len(clean)),
            "roots": sorted(clean["root"].unique().tolist()),
            "sessions": [
                str(clean["date"].min().date()),
                str(clean["date"].max().date()),
            ],
            "rows_by_roll": clean["roll"].value_counts().sort_index().to_dict(),
            "anomaly_bars": {k: int(bars_by_kind.get(k, 0)) for k in KINDS},
            "pull_overlap": {
                "rows_in_both_families": int(shared.sum()),
                "bars": int(
                    clean[shared].drop_duplicates(["instrument_id", "date"]).shape[0]
                ),
                "disagreeing_rows": man.anomalies["pull_disagreement"],
            },
            "dropped": {k: man.anomalies[k] for k in DROPPED},
            "off_market_zero_close": int(
                (
                    (anomalies["kind"] == "off_market_trades")
                    & (anomalies["close"] <= 0)
                ).sum()
            ),
            "coverage": coverage(clean),
            "traded_cycle": cycles(clean),
            "close_is": "last exchange trade of the UTC day; not a settlement price",
        }
        man.status = "success"
    except (
        Exception
    ) as e:  # noqa: BLE001 — recorded in the manifest and the tracker, then raised
        man.status = "failed"
        man.error = f"{type(e).__name__}: {e}"
        man.write(path)
        record_ingest(ICE_ID.slug(), man, path)
        raise
    man.write(path)
    # history copy beside the raw pulls, as the other pipelines keep (the clean manifest is overwritten)
    stamp = man.started_at.replace(":", "").replace("-", "")[:15]
    man.write(raw / "_manifests" / f"ice_clean_{stamp}.json")
    record_ingest(ICE_ID.slug(), man, path)
    return man, path


def _conditions(raw: Path) -> Dict[str, Any]:
    """Vendor condition per job: dates not marked available."""
    out: Dict[str, Any] = {}
    for p in raw.glob("*/*/**/condition.json"):
        rows = json.loads(p.read_text())
        rows = rows if isinstance(rows, list) else rows.get("condition", rows)
        bad = [
            r for r in rows if isinstance(r, dict) and r.get("condition") != "available"
        ]
        out[p.parent.name] = {
            "dates": len(rows),
            "not_available": [
                {"date": r.get("date"), "condition": r.get("condition")} for r in bad
            ],
        }
    return out


def load_ice_bars(settings: Optional[QuantDataSettings] = None) -> pd.DataFrame:
    settings = settings or QuantDataSettings.from_env()
    out = dataset_root(
        DataLakeConfig(settings.data_lake_root),
        layer=DatasetLayer.CLEAN,
        dataset_id=ICE_ID,
    )
    return pd.concat(
        [pd.read_parquet(p) for p in sorted(out.glob("root=*/part-000.parquet"))],
        ignore_index=True,
    )


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--raw", type=Path, default=None, help="raw folder (default: the lake's)"
    )
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    man, path = ingest(raw=a.raw)
    print(
        f"{man.status}: {man.outputs.get('rows'):,} rows, anomalies {man.anomalies} → {path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
