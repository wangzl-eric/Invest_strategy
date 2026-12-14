"""Verify the daily futures flow table (G135, ``features/futures/flow_daily/cme/1d``).

    python -m alpha_research.quant_data.verify_futures_flow

Checks and their lines (written 2026-12-14 after a trial build, before the first run of this
file; a line is never moved to turn a check green):

* L0  the build and the bars manifest are ``success``, every file has its recorded sha256.
* L1  columns, one row per date and root, dates ascending, nothing after the last settled
  session (BARS-KI-1), value ranges that hold by definition.
* L2  exchange sessions without a row (FAIL if the raw vendor file holds bars for one, WARN
  otherwise: the gap is the vendor's); minutes per day against the neighbouring days; share of rows with features per
  root (PASS >= 98%, WARN >= 75%, FAIL below); four rolls a year for ES and ZN.
* L3  VA-007: on the four once-doubled days the front volume over cleared volume is below 1.5.
* L4  no row ends after 18:00 New York of its date; truncation: ES and GC rebuilt from data
  that stop in 2015 give the same rows to the last digit.
* L5  day-session close against the exchange settle: median gap <= 10 bp per root (the settle
  is an average around the close; ES settled 15 minutes later before 2020-10).
* L6  six days recomputed from the **raw vendor files** by plain loops that share no code with
  the builder (:func:`hand_day`), every feature equal to 1e-9.

Changed after the dry run of 2026-12-14, before any recorded run: the first line of L2 asked
for the vendor's degraded mark and now asks the raw files, because three real vendor gaps
carry no mark; :func:`hand_day` keeps the forward-only roll and the blanked days.

ZQ, SR3 and SDA are judged apart: their trading sits in contracts the bars do not hold, or
barely exists, so ``read_table`` refuses them. They would FAIL the coverage line.

No check reads a feature against a return. Reports carry aggregates and a few single values.
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional, Sequence
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_research.quant_data.futures import flow_features as ff
from alpha_research.quant_data.paths import DataLakeConfig
from alpha_research.quant_data.pipelines.ingest_futures_bars import sessions_by_root
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import FAIL, PASS, WARN, Checks, band, finish

VA_007 = ("2011-05-09", "2011-11-28", "2013-05-07", "2013-06-04")
LAST_COMPLETE = pd.Timestamp("2026-10-23")
DOUBLED = 1.5
TRUNCATE_AT = pd.Timestamp("2015-06-30")
NY, CHICAGO, UTC = (
    ZoneInfo("America/New_York"),
    ZoneInfo("America/Chicago"),
    ZoneInfo("UTC"),
)

#: Hand-checked days: root, date, day session in New York time, the weekdays of the preceding
#: weeks that were no session of their own (their bars belong to the next one), and the days
#: the builder blanks: part of the day missing at the vendor (CL), or past the April gold
#: deadline while June has no bars (GC 2013-03-26).
HAND_DAYS = (
    ("ES", "2020-03-12", (9, 30), (16, 0), ("2020-01-20", "2020-02-17"), ()),
    ("ES", "2011-08-08", (9, 30), (16, 0), ("2011-05-30", "2011-07-04"), ()),
    ("ZN", "2023-03-13", (8, 20), (15, 0), ("2023-01-16", "2023-02-20"), ()),
    (
        "GC",
        "2013-04-15",
        (8, 20),
        (13, 30),
        ("2013-02-18", "2013-03-29"),
        ("2013-03-26",),
    ),
    (
        "CL",
        "2020-03-09",
        (9, 0),
        (14, 30),
        ("2020-01-20", "2020-02-17"),
        ("2020-02-27", "2020-02-28"),
    ),
    ("ZC", "2023-06-30", (9, 30), (14, 15), ("2023-05-29", "2023-06-19"), ()),
)


# ---------------------------------------------------------------------------
# L6: one day by hand, from the raw vendor files
# ---------------------------------------------------------------------------


def read_raw(raw_job: Path, root: str, day: date) -> list[tuple]:
    """Raw bars of ``root`` for the day's month and the two before it, as plain tuples."""
    import databento as db

    months = {(day.year * 12 + day.month - 1 - k) for k in range(3)}
    rows: list[tuple] = []
    for m in sorted(months):
        stamp = f"{m // 12}{m % 12 + 1:02d}"
        (path,) = raw_job.glob(f"glbx-mdp3-{stamp}*.ohlcv-1m.dbn.zst")
        frame = db.DBNStore.from_file(path).to_df()
        frame = frame[frame["symbol"].str.startswith(f"{root}.c.")]
        rows += list(
            zip(
                frame.index.to_pydatetime(),
                frame["instrument_id"],
                frame["open"],
                frame["high"],
                frame["low"],
                frame["close"],
                frame["volume"],
            )
        )
    return rows


def hand_day(
    rows: Sequence[tuple],
    day: date,
    opens: tuple[int, int],
    settles: tuple[int, int],
    holidays: Sequence[date] = (),
    blanked: Sequence[date] = (),
) -> dict[str, float]:
    """Every feature of one day by plain loops over raw bars (no pandas, no shared code)."""
    sessions: dict[date, dict[int, list[tuple]]] = {}
    for ts, contract, o, h, lo, c, v in rows:
        trade = (
            ts.astimezone(CHICAGO).replace(tzinfo=None) + timedelta(hours=7)
        ).date()
        while trade.weekday() >= 5 or trade in holidays:
            trade += timedelta(days=1)
        bar = (ts, float(o), float(h), float(lo), float(c), float(v))
        sessions.setdefault(trade, {}).setdefault(contract, []).append(bar)
    dates = sorted(d for d in sessions if d <= day)[1:]  # the first can be cut

    facts = []
    held, left = None, set()  # a contract once left is never held again
    for d in dates:
        open_to_hold = [k for k in sessions[d] if k not in left]
        front = max(open_to_hold, key=lambda k: sum(b[5] for b in sessions[d][k]))
        if held not in (None, front):
            left.add(held)
        held = front
        if d in blanked:
            continue
        bars = sorted(sessions[d][front])
        start = datetime(d.year, d.month, d.day, *opens, tzinfo=NY).astimezone(UTC)
        end = datetime(d.year, d.month, d.day, *settles, tzinfo=NY).astimezone(UTC)
        inside = [b for b in bars if start <= b[0] < end]
        facts.append((d, front, bars, inside, start, end))

    def realized(inside: list[tuple], start: datetime) -> float:
        last: dict[int, float] = {}
        for b in inside:
            last[int((b[0] - start).total_seconds() // 300)] = b[4]
        total, before = 0.0, inside[0][1]
        for k in sorted(last):
            total += math.log(last[k] / before) ** 2
            before = last[k]
        return math.sqrt(252 * total)

    def classified(bars: list[tuple]) -> list[tuple[float, float, float]]:
        changes = [bars[0][4] - bars[0][1]]
        changes += [b[4] - a[4] for a, b in zip(bars[:-1], bars[1:])]
        mean = sum(changes) / len(changes)
        sd = math.sqrt(sum((x - mean) ** 2 for x in changes) / (len(changes) - 1))
        phi = [0.5 * (1 + math.erf(x / sd / math.sqrt(2))) for x in changes]
        return [(x, b[5], b[5] * p) for x, b, p in zip(changes, bars, phi)]

    volumes = [sum(b[5] for b in f[2]) for f in facts]
    imbalances: list[float] = []
    for i in range(len(facts) - 2, len(facts)):  # today and the day before are enough
        size = sum(volumes[i - 20 : i]) / 20 / 50
        filled, bought = 0.0, 0.0
        for _, volume, buy in classified(facts[i][2]):
            left = volume
            while filled + left >= size * (1 - 1e-12):
                part = size - filled
                bought += buy * part / volume
                imbalances.append(abs(2 * bought - size) / size)
                left -= part
                filled, bought = 0.0, 0.0
            filled += left
            bought += buy * left / volume

    d, front, bars, inside, start, end = facts[-1]
    flow = classified(bars)
    total = sum(v for _, v, _ in flow)
    signed = sum(2 * b - v for _, v, b in flow)
    yesterday = [b for b in sorted(sessions[dates[-2]][front])]
    _, _, _, _, start0, end0 = facts[-2]
    closes0 = [b[4] for b in yesterday if start0 <= b[0] < end0]
    cut = end - timedelta(minutes=60)
    early = [b for b in inside if b[0] < cut]
    late = [b for b in inside if b[0] >= cut]
    day_volume = sum(b[5] for b in inside)
    vwap = sum((b[2] + b[3] + b[4]) / 3 * b[5] for b in inside) / day_volume
    close = inside[-1][4]
    vols = [realized(f[3], f[4]) for f in facts[-21:]]
    return {
        "open": bars[0][1],
        "high": max(b[2] for b in bars),
        "low": min(b[3] for b in bars),
        "close": bars[-1][4],
        "volume": total,
        "n_bars": float(len(bars)),
        "signed_volume": signed,
        "ofi": signed / total,
        "vpin": sum(imbalances[-50:]) / 50,
        "down_up_volume": sum(v for x, v, _ in flow if x < 0)
        / sum(v for x, v, _ in flow if x > 0),
        "vwap_gap": (vwap - close) / close,
        "last_hour_return": math.log(close / early[-1][4]),
        "last_hour_volume_share": sum(b[5] for b in late) / day_volume,
        "overnight_return": math.log(inside[0][1] / closes0[-1]),
        "day_return": math.log(close / inside[0][1]),
        "realized_vol": vols[-1],
        "realized_vol_ratio": vols[-1] / (sum(vols[:-1]) / 20),
    }


def check_by_hand(checks: Checks, table: pd.DataFrame, raw_job: Path) -> None:
    for root, day, opens, settles, holidays, partial in HAND_DAYS:
        d = date.fromisoformat(day)
        hand = hand_day(
            read_raw(raw_job, root, d),
            d,
            opens,
            settles,
            [date.fromisoformat(h) for h in holidays],
            [date.fromisoformat(h) for h in partial],
        )
        row = table[(table["root"] == root) & (table["date"] == pd.Timestamp(day))]
        code = row.iloc[0]
        gaps = {k: abs(v - code[k]) / max(abs(v), 1e-12) for k, v in hand.items()}
        worst = max(gaps, key=lambda k: gaps[k] if gaps[k] == gaps[k] else math.inf)
        detail = {
            "values_compared": len(hand),
            "largest_relative_gap": gaps[worst],
            "in": worst,
            "hand": {k: round(v, 8) for k, v in hand.items()},
        }
        checks.add(
            "L6", f"by_hand_{root}_{day}", PASS if gaps[worst] <= 1e-9 else FAIL, detail
        )


# ---------------------------------------------------------------------------
# L0 to L5
# ---------------------------------------------------------------------------


def check_files(checks: Checks, settings: QuantDataSettings) -> dict[str, Any]:
    base = ff.table_root(settings)
    build = json.loads((base / "_build_manifest.json").read_text())
    source = ff._bars_manifest(settings)
    same = build["inputs"]["databento/bars/cme_futures/1m"]["jobs"] == source["jobs"]
    checks.add(
        "L0",
        "source_bars",
        PASS if source["status"] == "success" and same else FAIL,
        {"rows": source["outputs"]["rows"], "jobs": source["jobs"]},
    )
    changed = [
        r
        for r, x in build["roots"].items()
        if ff.sha256(base / f"root={r}" / "part-000.parquet") != x["sha256"]
    ]
    checks.add(
        "L0",
        "sha256",
        FAIL if changed or set(build["roots"]) != set(ff.ROOTS) else PASS,
        {"files": len(build["roots"]), "changed": changed, "rows": build["rows"]},
    )
    return build


def check_structure(checks: Checks, table: pd.DataFrame) -> None:
    ok = list(table.columns) == ff.COLUMNS
    checks.add("L1", "columns", PASS if ok else FAIL, {"columns": len(table.columns)})
    doubles = int(table.duplicated(["date", "root"]).sum())
    ordered = all(g["date"].is_monotonic_increasing for _, g in table.groupby("root"))
    checks.add(
        "L1",
        "one_row_per_date_and_root",
        PASS if ordered and not doubles else FAIL,
        {"rows": len(table), "duplicates": doubles},
    )
    last = table["date"].max()
    checks.add(
        "L1",
        "partial_last_date_dropped",
        PASS if last == LAST_COMPLETE else FAIL,
        {"last_date": last.date()},
    )

    def outside(column: str, low: float, high: float) -> int:
        x = table[column].dropna()
        return int(((x < low - 1e-9) | (x > high + 1e-9)).sum())

    bad = {
        "ofi": outside("ofi", -1, 1),
        "vpin": outside("vpin", 0, 1),
        "last_hour_volume_share": outside("last_hour_volume_share", 0, 1),
        "volume_share": outside("volume_share", 0, 1),
        "realized_vol": outside("realized_vol", 0, math.inf),
        "down_up_volume": outside("down_up_volume", 0, math.inf),
        "high_below_open_or_close": int(
            (table["high"] < table[["open", "close"]].max(axis=1)).sum()
        ),
        "low_above_open_or_close": int(
            (table["low"] > table[["open", "close"]].min(axis=1)).sum()
        ),
        "features_on_blanked_rows": int(
            table.loc[~table["front_ok"], ff.FEATURES].notna().sum().sum()
        ),
    }
    checks.add("L1", "value_ranges", FAIL if any(bad.values()) else PASS, bad)


def raw_bars_on(raw_job: Path, day: str, roots: Sequence[str]) -> int:
    """Bars of ``roots`` in the raw vendor file whose trade date is ``day``."""
    import databento as db

    (path,) = raw_job.glob(f"glbx-mdp3-{day[:7].replace('-', '')}*.ohlcv-1m.dbn.zst")
    frame = db.DBNStore.from_file(path).to_df()
    trade = frame.index.tz_convert(str(CHICAGO)).tz_localize(None) + pd.Timedelta("7h")
    wanted = frame["symbol"].str.split(".").str[0].isin(roots)
    return int((wanted & (trade.normalize() == pd.Timestamp(day))).sum())


def check_sessions(
    checks: Checks,
    table: pd.DataFrame,
    build: dict,
    settings: QuantDataSettings,
    raw_job: Path,
) -> None:
    degraded = {
        x["date"] for x in ff._bars_manifest(settings)["condition"]["not_available"]
    }
    missing = {
        r: x["sessions_without_bars"]
        for r, x in build["roots"].items()
        if r not in ff.THIN_ROOTS
    }
    every = sorted({d for days in missing.values() for d in days})
    lost = {
        d: n
        for d in every
        if (n := raw_bars_on(raw_job, d, [r for r in missing if d in missing[r]]))
    }
    checks.add(
        "L2",
        "sessions_without_a_row",
        FAIL if lost else WARN if every else PASS,
        {
            "dates": {d: [r for r in missing if d in missing[r]] for d in every},
            "bars_in_the_raw_files": lost,
            "without_a_vendor_mark": [d for d in every if d not in degraded],
        },
    )
    config = DataLakeConfig(root=settings.data_lake_root)
    request = ff._bars_manifest(settings)["request"]
    known = sessions_by_root(config, request["start"], request["end"])
    found = {}
    for root, g in table.groupby("root"):
        extra = [str(d.date()) for d in g["date"] if d not in known[root]]
        if extra:
            found[root] = extra
    checks.add("L2", "rows_on_no_session", FAIL if found else PASS, found)

    import exchange_calendars as xc

    nyse = xc.get_calendar("XNYS", start="2010-01-01", end="2027-01-29")
    full = set(nyse.sessions) - set(nyse.early_closes)
    holiday_side = {d + pd.Timedelta(days=k) for d in _holidays(nyse) for k in (-1, 1)}
    short = {}
    for root, g in table[table["ofi"].notna()].groupby("root"):
        if root in ff.THIN_ROOTS:
            continue
        n = g.set_index("date")["n_bars"].astype(float)
        usual = n.rolling(41, center=True, min_periods=10).median()
        low = n[n < 0.7 * usual]
        normal = [d for d in low.index if d in full and d not in holiday_side]
        short[root] = {
            "under_70pct": len(low),
            "on_a_normal_day": [str(d.date()) for d in normal],
        }
    odd = sorted({d for x in short.values() for d in x["on_a_normal_day"]})
    checks.add(
        "L2",
        "short_days",
        WARN if odd else PASS,
        {"on_a_normal_day": odd, "per_root": short},
    )

    flagged = table[table["vendor_degraded"] & ~table["root"].isin(ff.THIN_ROOTS)]
    usual = table.groupby("root")["n_bars"].transform(
        lambda s: s.astype(float).rolling(41, center=True, min_periods=10).median()
    )
    thin = flagged[flagged["n_bars"] < 0.9 * usual.loc[flagged.index]]
    thin = thin[~thin["partial_day"]]
    blank = flagged[flagged["partial_day"]]
    checks.add(
        "L2",
        "vendor_degraded_rows",
        WARN if len(flagged) else PASS,
        {
            "rows": len(flagged),
            "dates": int(flagged["date"].nunique()),
            "blanked_as_partial": {
                str(d.date()): sorted(g["root"]) for d, g in blank.groupby("date")
            },
            "under_90pct_of_the_neighbours_but_kept": {
                str(d.date()): sorted(g["root"]) for d, g in thin.groupby("date")
            },
        },
    )


def _holidays(calendar: Any) -> pd.DatetimeIndex:
    sessions = pd.DatetimeIndex(calendar.sessions).tz_localize(None)
    weekdays = pd.bdate_range(sessions.min(), sessions.max())
    return weekdays.difference(sessions)


def check_coverage(checks: Checks, table: pd.DataFrame) -> None:
    for root, g in table.groupby("root"):
        share = float((g["ofi"].notna() & g["day_return"].notna()).mean())
        blank = g.loc[~g["front_ok"], "date"].dt.month.value_counts()
        detail = {
            "rows": len(g),
            "with_features": round(share, 4),
            "front_not_in_bars": int((~g["front_ok"]).sum()),
            "partial_days": int(g["partial_day"].sum()),
            "by_month": {int(k): int(v) for k, v in blank.sort_index().items()},
            "median_minutes_per_day": float(g["n_bars"].median()),
        }
        if root in ff.THIN_ROOTS:
            detail["read_table"] = "refused"
            status = WARN
        else:
            status = band(share, pass_at=0.98, warn_at=0.75)
        checks.add("L2", f"coverage_{root}", status, detail)
    for root in ("ES", "ZN"):
        g = table[(table["root"] == root) & table["rolled"]]
        per_year = g["date"].dt.year.value_counts().sort_index()
        whole = per_year[(per_year.index > 2010) & (per_year.index < 2026)]
        checks.add(
            "L2",
            f"rolls_{root}",
            PASS if (whole == 4).all() else FAIL,
            {"rolls": len(g), "per_whole_year": sorted(whole.unique())},
        )


def check_against_chain(
    checks: Checks, table: pd.DataFrame, settings: QuantDataSettings
) -> None:
    import pyarrow.dataset as pads

    path = settings.data_lake_root / "clean/databento/futures_chain/cme/1d"
    chain = pads.dataset(path, format="parquet", partitioning="hive")
    columns = [
        "session_date",
        "raw_symbol",
        "expiration",
        "settle",
        "cleared_volume",
        "root",
    ]
    frame = ff.label_contracts(chain.to_table(columns=columns).to_pandas())
    frame["date"] = frame["session_date"].astype("datetime64[ns]")
    both = table.merge(
        frame[["date", "contract", "settle", "cleared_volume"]],
        on=["date", "contract"],
        how="left",
    )
    both = both[both["front_ok"] & ~both["root"].isin(ff.THIN_ROOTS)]
    both["ratio"] = both["volume"] / both["cleared_volume"].where(
        both["cleared_volume"] > 0
    )
    four = both[both["date"].isin(pd.to_datetime(list(VA_007)))]
    worst = four.groupby(four["date"].dt.date)["ratio"].agg(["max", "median", "count"])
    checks.add(
        "L3",
        "va_007_days_not_doubled",
        PASS if len(worst) == 4 and (worst["max"] < DOUBLED).all() else FAIL,
        {
            str(d): {k: round(float(v), 3) for k, v in r.items()}
            for d, r in worst.iterrows()
        },
    )
    above = both[both["ratio"] > DOUBLED]
    checks.add(
        "L3",
        "volume_against_cleared",
        WARN if len(above) else PASS,
        {
            "median": round(float(both["ratio"].median()), 4),
            "rows_above_1.5": len(above),
            "which": [
                f"{r} {d.date()} {x:.2f}"
                for r, d, x in zip(above["root"], above["date"], above["ratio"])
            ][:20],
        },
    )
    gap = 1e4 * (both["day_close"] / both["settle"] - 1).abs()
    per_root = gap.groupby(both["root"]).median()
    checks.add(
        "L5",
        "day_close_against_settle_bp",
        PASS if (per_root <= 10).all() else FAIL,
        {
            "median": {r: round(float(x), 2) for r, x in per_root.items()},
            "p99": {
                r: round(float(x), 1)
                for r, x in gap.groupby(both["root"]).quantile(0.99).items()
            },
        },
    )


def check_clock(checks: Checks, table: pd.DataFrame) -> None:
    end = table["last_bar_end"].dt.tz_convert(str(NY)).dt.tz_localize(None)
    after = end - table["date"]
    late = int((after > pd.Timedelta(hours=18)).sum())
    real = table["n_bars"] >= ff.MIN_BARS
    recent = real & (table["date"] >= "2016-01-01")
    checks.add(
        "L4",
        "row_complete_by_18_00_new_york",
        FAIL if late else PASS,
        {
            "later_than_18:00": late,
            "latest": str(after.max()),
            "share_ending_by_17:01_since_2016": round(
                float((after[recent] <= pd.Timedelta(hours=17, minutes=1)).mean()), 4
            ),
            "share_ending_after_16:00": round(
                float((after[real] > pd.Timedelta(hours=16)).mean()), 4
            ),
        },
    )


def check_truncation(
    checks: Checks, table: pd.DataFrame, settings: QuantDataSettings
) -> None:
    degraded = [
        x["date"] for x in ff._bars_manifest(settings)["condition"]["not_available"]
    ]
    different = {}
    for root in ("ES", "GC"):
        bars, chain = ff.load_bars(root, settings=settings), ff.load_chain(
            root, settings=settings
        )
        short = ff.root_features(
            bars[bars["trade_date"] <= TRUNCATE_AT],
            chain[chain["session_date"] <= TRUNCATE_AT],
            root,
            degraded=degraded,
            sessions=ff.exchange_sessions(root, settings=settings),
        )
        full = table[(table["root"] == root) & (table["date"] <= TRUNCATE_AT)]
        full = full.reset_index(drop=True)
        columns = [*ff.FEATURES, "contract", "front_ok", "n_bars", "volume"]
        different[root] = {
            "rows": len(short),
            "columns_that_differ": [
                c
                for c in columns
                if not short[c].equals(full[c].astype(short[c].dtype))
            ],
        }
    bad = any(x["columns_that_differ"] for x in different.values())
    checks.add("L4", "no_look_ahead_truncation", FAIL if bad else PASS, different)


def run(
    settings: Optional[QuantDataSettings] = None,
    *,
    out: Optional[Path] = None,
    record: bool = True,
    run_date: Optional[str] = None,
) -> int:
    s = settings or QuantDataSettings.from_env()
    table = ff.read_table(settings=s, allow_thin=True, roots=ff.ROOTS)
    checks = Checks(ff.SLUG, run_date or date.today().isoformat())
    build = check_files(checks, s)
    check_structure(checks, table)
    job = ff._bars_manifest(s)["jobs"]["ohlcv-1m"]
    raw = s.data_lake_root / "raw/databento/bars/cme_futures/1m" / job
    check_sessions(checks, table, build, s, raw)
    check_coverage(checks, table)
    check_against_chain(checks, table, s)
    check_clock(checks, table)
    check_truncation(checks, table, s)
    check_by_hand(checks, table, raw)
    return finish(checks, out=out, record=record)


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m alpha_research.quant_data.verify_futures_flow"
    )
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--no-record", action="store_true", help="write no tracker event")
    args = p.parse_args(argv)
    return run(out=args.out, record=not args.no_record)


if __name__ == "__main__":
    raise SystemExit(main())
