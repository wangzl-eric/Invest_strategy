"""Verify the pysystemtrade futures CSVs in the lake (G106). Prints PASS / WARN / FAIL per check.

  L0  the clean tables come from a successful ingest; every raw copy still has its sha256; rows match the manifest.
  L1  one row per instrument and timestamp; prices finite where present; contracts are yyyymmdd, month 01-12.
  L2  every adjusted instrument has multiple prices, and the adjusted timestamps are found in the multiple prices
      (median instrument >= 99% PASS, >= 95% WARN, else FAIL).
  L3  multiple-prices PRICE at or below zero: WARN with the instruments (crude oil settled below zero on
      2020-04-20, so this is never a FAIL).
  L6  Panama identity (the stitch rule in sysobjects/adjusted_prices.py): on rows without a roll the adjusted price
      moves exactly as PRICE (to 1e-6 of the price level). An instrument agrees when >= 99% of its comparable
      rows do. PASS when every instrument agrees, FAIL when fewer than 80% do (a systematic parse error), else WARN.
  L6  roll calendar: each PRICE_CONTRACT switch in the multiple prices has a roll-calendar row with the same
      current and next contract within 7 days (all switches >= 95% PASS, >= 50% WARN, else FAIL).
  L5  our own CME settles: US10 (10-year note) PRICE against our ZN settle for the same contract and session, on
      the overlap from 2010-06 (our history starts there): median |difference| <= 1 tick and 95th percentile
      <= 4 ticks over >= 250 sessions PASS; median > 4 ticks FAIL; else WARN. Other codes use an ASSUMED
      code -> root map and can only WARN. Our settles are read through the point-in-time chain view
      (``load_chain``); the session each settle describes is its ``reference_date``.
  L5  returns over horizons (added 2026-12-12 at the lead's request, before these numbers were computed): the
      same contract's daily returns in both sources over the same pairs of sessions (roll days left out), compounded
      to weeks and months; correlation and annualised tracking error per horizon. A snapshot taken at another time
      of day than the settle blurs daily returns but hardly monthly ones, so monthly correlation >= 0.99 over >= 60
      months PASS, else WARN: the gap is then more than snapshot timing. Never FAIL (a diagnostic). Each horizon
      also shows the correlation a timing-only gap would give, 1 - (1 - daily corr) / h, h the mean number of
      daily returns in one period: a gap that does not build up shrinks with the horizon, one that builds up does not.

Thresholds were fixed on 2026-12-12, before any file was seen; changing one is a new decision, not a fix.

Usage:
  python -m alpha_research.quant_data.verify_pysystemtrade [--no-settles] [--out DIR] [--no-record]
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data.pipelines.ingest_pysystemtrade import (
    PST_ID,
    load_pysystemtrade,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import (
    FAIL,
    PASS,
    SKIP,
    WARN,
    Checks,
    band,
    cap,
    finish,
    lineage,
    rows_match,
)

MONTH_CODES = "FGHJKMNQUVXZ"
REL_TOL = 1e-6
ROLL_WINDOW_DAYS = 7
MIN_OVERLAP = 250
MIN_HORIZON_MONTHS = 60
HORIZONS = (
    ("daily", None, 252),
    ("weekly", "W-FRI", 52),
    ("monthly", pd.offsets.MonthEnd(), 12),
)
#: pysystemtrade code -> our root. US10 is the 10-year Treasury note future, our ZN (the G106 brief names it).
CONFIRMED_ROOTS = {"US10": "ZN"}
#: ASSUMED from the instrument names, not checked against pysystemtrade's instrument config: can only WARN.
ASSUMED_ROOTS = {
    "US5": "ZF",
    "US2": "ZT",
    "GOLD": "GC",
    "CRUDE_W": "CL",
    "CORN": "ZC",
    "SP500": "ES",
}


def contract_label(root: str, yyyymmdd: str) -> str:
    """``("ZN", "20100900")`` -> ``"ZNU2010"``, the label :func:`futures.continuous.label_contracts` uses."""
    return f"{root}{MONTH_CODES[int(yyyymmdd[4:6]) - 1]}{yyyymmdd[:4]}"


def panama_identity(adjusted: pd.DataFrame, multiple: pd.DataFrame) -> pd.DataFrame:
    """Per instrument: rows without a roll on which the adjusted price moves as PRICE does."""
    rows = []
    for inst, adj in adjusted.groupby("instrument"):
        mult = multiple[multiple["instrument"] == inst]
        j = (
            adj[["ts", "price"]]
            .rename(columns={"price": "adjusted"})
            .merge(mult[["ts", "price", "price_contract"]], on="ts", how="inner")
            .sort_values("ts")
        )
        prev = j.shift(1)
        same = j["price_contract"].notna() & j["price_contract"].eq(
            prev["price_contract"]
        )
        d_adj = j["adjusted"] - prev["adjusted"]
        d_px = j["price"] - prev["price"]
        usable = same & d_adj.notna() & d_px.notna()
        # float error grows with the larger of the two levels (Panama adds every later roll gap to the past)
        level = pd.concat([j["price"].abs(), j["adjusted"].abs()], axis=1).max(axis=1)
        agree = usable & ((d_adj - d_px).abs() <= REL_TOL * level + 1e-12)
        n = int(usable.sum())
        rows.append(
            {
                "instrument": inst,
                "comparable": n,
                "agree": int(agree.sum()),
                "share": float(agree.sum() / n) if n else np.nan,
            }
        )
    return pd.DataFrame(rows, columns=["instrument", "comparable", "agree", "share"])


def roll_calendar_agreement(
    multiple: pd.DataFrame, rolls: pd.DataFrame
) -> dict[str, Any]:
    """Share of PRICE_CONTRACT switches that have a matching roll-calendar row within the window."""
    switches = found = 0
    missing: list[str] = []
    for inst, mult in multiple.groupby("instrument"):
        cal = rolls[rolls["instrument"] == inst]
        if cal.empty:
            continue
        m = mult.dropna(subset=["price_contract"]).sort_values("ts")
        prev = m["price_contract"].shift(1)
        sw = m[prev.notna() & (m["price_contract"] != prev)].assign(from_contract=prev)
        for row in sw.itertuples():
            switches += 1
            near = cal[
                (cal["current_contract"] == row.from_contract)
                & (cal["next_contract"] == row.price_contract)
                & ((cal["ts"] - row.ts).abs() <= pd.Timedelta(days=ROLL_WINDOW_DAYS))
            ]
            if len(near):
                found += 1
            elif len(missing) < 10:
                missing.append(
                    f"{inst} {row.ts.date()} {row.from_contract}->{row.price_contract}"
                )
    return {
        "switches": switches,
        "matched": found,
        "share": found / switches if switches else None,
        "first_unmatched": missing,
    }


def compare_to_settles(
    multiple_one: pd.DataFrame, settles: pd.DataFrame, root: str, tick: float
) -> dict[str, Any]:
    """PRICE of one pysystemtrade instrument against our settle of the same contract on the same session."""
    j = _joined(multiple_one, settles, root)
    if j.empty:
        return {"sessions": 0}
    ticks = (j["price"] - j["settle"]).abs() / tick
    return {
        "sessions": int(len(j)),
        "first": str(j["session_date"].min().date()),
        "last": str(j["session_date"].max().date()),
        "median_ticks": float(ticks.median()),
        "p95_ticks": float(ticks.quantile(0.95)),
        "share_within_1_tick": float((ticks <= 1 + 1e-9).mean()),
    }


def _joined(
    multiple_one: pd.DataFrame, settles: pd.DataFrame, root: str
) -> pd.DataFrame:
    """The last PRICE row of each date (the daily rule) beside our settle of the same contract and session."""
    m = (
        multiple_one.dropna(subset=["price", "price_contract"])
        .sort_values("ts")
        .groupby("session_date", as_index=False)
        .tail(1)
    )
    m = m.assign(contract=[contract_label(root, c) for c in m["price_contract"]])
    j = m.merge(settles, on=["session_date", "contract"], how="inner")
    return (
        j.dropna(subset=["settle"]).sort_values("session_date").reset_index(drop=True)
    )


def same_contract_returns(
    multiple_one: pd.DataFrame, settles: pd.DataFrame, root: str
) -> pd.DataFrame:
    """Daily returns of the contract pysystemtrade holds, in both sources, each over the same two sessions.

    The join comes first, so both returns span the same sessions; a day whose contract differs from the previous
    joined day (a roll), or follows a price at or below zero, is left out of both.
    """
    j = _joined(multiple_one, settles, root)
    keep = (
        j["contract"].eq(j["contract"].shift())
        & (j["price"].shift() > 0)
        & (j["settle"].shift() > 0)
    ).to_numpy()
    pst_ret = j["price"].pct_change(fill_method=None).to_numpy()
    our_ret = j["settle"].pct_change(fill_method=None).to_numpy()
    index = pd.DatetimeIndex(j["session_date"].to_numpy()[keep])
    return pd.DataFrame({"pst": pst_ret[keep], "ours": our_ret[keep]}, index=index)


def horizon_agreement(daily: pd.DataFrame) -> dict[str, Any]:
    """Correlation and annualised tracking error per horizon, both series compounded over the same sessions."""
    out: dict[str, Any] = {}
    for name, rule, per_year in HORIZONS:
        if rule is None:
            r = daily
        else:
            grown = (1 + daily).resample(rule)
            r = (grown.prod() - 1)[grown.count()["pst"] > 0]
        enough = len(r) > 2
        out[name] = {
            "periods": int(len(r)),
            "corr": float(r["pst"].corr(r["ours"])) if enough else None,
            "tracking_error_a_year": float(
                (r["pst"] - r["ours"]).std() * np.sqrt(per_year)
            )
            if enough
            else None,
        }
    daily_corr = out["daily"]["corr"]
    for name, _, _ in HORIZONS[1:]:
        periods = out[name]["periods"]
        if daily_corr is not None and periods:
            h = out["daily"]["periods"] / periods
            out[name]["timing_only_reference"] = float(1 - (1 - daily_corr) / h)
    return out


def grade_horizons(result: dict[str, Any]) -> str:
    monthly = result.get("monthly", {})
    if monthly.get("periods", 0) < MIN_HORIZON_MONTHS or monthly.get("corr") is None:
        return SKIP
    return PASS if monthly["corr"] >= 0.99 else WARN


def grade_settles(result: dict[str, Any]) -> str:
    if result.get("sessions", 0) < MIN_OVERLAP:
        return WARN
    if result["median_ticks"] > 4:
        return FAIL
    if result["median_ticks"] <= 1 and result["p95_ticks"] <= 4:
        return PASS
    return WARN


def our_settles(
    root: str, start: pd.Timestamp, end: pd.Timestamp, settings: QuantDataSettings
) -> pd.DataFrame:
    """Our settles of ``root`` keyed by the session they describe, read through the point-in-time chain view."""
    from alpha_research.quant_data.futures.continuous import label_contracts, load_chain

    prices, _ = load_chain(root, start, end, settings=settings)
    if prices.empty:
        return pd.DataFrame(columns=["session_date", "contract", "settle"])
    labelled = label_contracts(prices)
    return labelled.rename(columns={"reference_date": "session_date"})[
        ["session_date", "contract", "settle"]
    ]


def _settle_checks(
    checks: Checks, multiple: pd.DataFrame, settings: QuantDataSettings
) -> None:
    from alpha_research.quant_data.futures.spec import get_spec

    for code, root, confirmed in [
        *((c, r, True) for c, r in CONFIRMED_ROOTS.items()),
        *((c, r, False) for c, r in ASSUMED_ROOTS.items()),
    ]:
        name = f"settles_{code}_vs_{root}"
        one = multiple[multiple["instrument"] == code]
        if one.empty:
            if confirmed:
                checks.add("L5", name, SKIP, f"no {code} multiple prices in the drop")
            continue
        try:
            spec = get_spec(root)
            settles = our_settles(
                root, one["session_date"].min(), one["session_date"].max(), settings
            )
        except (
            Exception
        ) as exc:  # our chain missing or unreadable: the check cannot run
            checks.add("L5", name, SKIP, f"our {root} chain not readable: {exc}")
            continue
        if settles.empty:
            checks.add("L5", name, SKIP, f"our {root} chain is not in this lake")
            continue
        result = compare_to_settles(one, settles, root, spec.tick_size)
        status = grade_settles(result)
        result["mapping"] = "confirmed" if confirmed else "ASSUMED"
        checks.add("L5", name, status if confirmed else cap(status), result)
        horizons = horizon_agreement(same_contract_returns(one, settles, root))
        horizons["mapping"] = result["mapping"]
        checks.add(
            "L5", f"returns_{code}_vs_{root}", cap(grade_horizons(horizons)), horizons
        )


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    settles: bool = True,
) -> Checks:
    settings = settings or QuantDataSettings.from_env()
    checks = Checks(PST_ID.slug(), today or date.today().isoformat())
    manifest = lineage(checks, ds=PST_ID, settings=settings)
    if manifest is None:
        return checks
    frames = {}
    for table in ("adjusted", "multiple", "roll_calendar", "fx"):
        frame = load_pysystemtrade(table, settings=settings)
        if table in manifest.get("outputs", {}):
            rows_match(checks, manifest, table, len(frame))
        frames[table] = frame

    # L1 keys, numbers, contracts
    dup = {
        t: int(f.duplicated(["instrument", "ts"]).sum())
        for t, f in frames.items()
        if len(f)
    }
    checks.add("L1", "unique_instrument_ts", FAIL if any(dup.values()) else PASS, dup)
    inf = {
        t: int(np.isinf(f[c]).sum())
        for t, f in frames.items()
        for c in ("price", "carry", "forward")
        if c in f
    }
    checks.add("L1", "prices_finite", FAIL if any(inf.values()) else PASS, inf)
    bad_contracts = 0
    for f in frames.values():
        for col in set(f.columns) & {
            "price_contract",
            "carry_contract",
            "forward_contract",
            "current_contract",
            "next_contract",
        }:
            txt = f[col].dropna().astype(str)
            bad_contracts += int(
                (~txt.str.fullmatch(r"\d{4}(0[1-9]|1[0-2])\d{2}")).sum()
            )
    checks.add(
        "L1",
        "contracts_yyyymmdd",
        FAIL if bad_contracts else PASS,
        {"bad": bad_contracts},
    )

    adjusted, multiple, rolls = (
        frames["adjusted"],
        frames["multiple"],
        frames["roll_calendar"],
    )
    if adjusted.empty or multiple.empty:
        checks.add(
            "L2",
            "adjusted_and_multiple",
            FAIL,
            "both tables are needed for the identity checks",
        )
        return checks

    # L2 coverage and timestamp agreement
    lonely = sorted(set(adjusted["instrument"]) - set(multiple["instrument"]))
    checks.add(
        "L2",
        "adjusted_have_multiple",
        WARN if lonely else PASS,
        {
            "instruments": int(adjusted["instrument"].nunique()),
            "without_multiple": lonely[:20],
        },
    )
    found = []
    for inst, adj in adjusted.groupby("instrument"):
        mts = multiple.loc[multiple["instrument"] == inst, "ts"]
        if len(mts):
            found.append(float(adj["ts"].isin(mts).mean()))
    median_found = float(np.median(found)) if found else None
    checks.add(
        "L2",
        "adjusted_ts_in_multiple",
        band(median_found, pass_at=0.99, warn_at=0.95),
        {"median_share": median_found, "lowest_share": min(found) if found else None},
    )

    # L3 non-positive prices
    nonpos = multiple[multiple["price"] <= 0]
    checks.add(
        "L3",
        "price_not_positive",
        WARN if len(nonpos) else PASS,
        {
            "rows": int(len(nonpos)),
            "instruments": sorted(nonpos["instrument"].unique().tolist())[:20],
        },
    )

    # L6 Panama identity
    ident = panama_identity(adjusted, multiple)
    scored = ident.dropna(subset=["share"])
    agree = scored["share"] >= 0.99
    share_agree = float(agree.mean()) if len(scored) else None
    status = (
        SKIP
        if share_agree is None
        else PASS
        if agree.all()
        else FAIL
        if share_agree < 0.8
        else WARN
    )
    checks.add(
        "L6",
        "panama_identity",
        status,
        {
            "instruments": int(len(scored)),
            "agreeing": int(agree.sum()),
            "rows_compared": int(scored["comparable"].sum()),
            "worst": scored.nsmallest(5, "share")[["instrument", "share"]].to_dict(
                "records"
            ),
        },
    )

    # L6 roll calendar
    if rolls.empty:
        checks.add(
            "L6", "roll_calendar_agreement", SKIP, "no roll calendars in the drop"
        )
    else:
        res = roll_calendar_agreement(multiple, rolls)
        checks.add(
            "L6",
            "roll_calendar_agreement",
            band(res["share"], pass_at=0.95, warn_at=0.5),
            res,
        )

    # L5 our own settles
    if settles:
        _settle_checks(checks, multiple, settings)
    return checks


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify the pysystemtrade futures CSVs in the lake (G106)"
    )
    ap.add_argument(
        "--no-settles",
        action="store_true",
        help="skip the comparison with our CME settles",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report folder (default data/verification/<slug>/<date>)",
    )
    ap.add_argument(
        "--no-record", action="store_true", help="do not write a data-tracker event"
    )
    args = ap.parse_args(argv)
    checks = verify(settles=not args.no_settles)
    return finish(checks, out=args.out, record=not args.no_record)


if __name__ == "__main__":
    raise SystemExit(main())
