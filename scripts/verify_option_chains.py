"""Verify Databento CME option-on-futures chains (SOP P3) and write a report.

Runs month by month over the option parents in the lake that match ``--parents``
(default ``cme_e*``: the E-mini S&P family, checked against the ES futures chain).
Other families pass their own futures chain, tick and exercise style, e.g. OZB (options
on the 30-year T-bond future, American style, premium tick 1/64):

    PYTHONPATH=. python scripts/verify_option_chains.py --parents cme_ozb \
        --futures data_lake/clean/databento/futures_chain/cme_ext/1d/root=ZB/part-000.parquet \
        --tick 0.015625 --american OZB \
        --out data/verification/databento/options_chain/cme_ozb/<date>

Checks
  L1  keys: duplicate (session, raw_symbol); option_type in {C, P}; strike > 0;
      settle >= 0; unresolved settle_conflict
  L2  sessions: settles on weekends, or on weekdays that are neither CME sessions
      (exchange_calendars CMES) nor days the signed-off ES futures settled (the
      calendar misses Good Fridays / 2018-12-05; the futures miss vendor-degraded
      days); settles after the option expired
  L4  point in time: settle available before its session
  P3a no-arbitrage per (session, parent, expiry, type), strikes sorted:
      monotonic (calls fall / puts rise with K), slope |dV/dK| <= 1, convexity
      (butterflies >= 0); tolerance = one price tick per leg
  P3b put-call parity: C - P = DF * (F - K) regressed on near-the-money strikes per
      (session, parent, expiry) -> implied forward F and discount factor DF.
        * F vs the signed-off ES futures settle of the option's underlying (when the
          futures chain has it: ES ranks 0-1)
        * F consistency across expiries on the same underlying and session (all
          options on one future share the same F), model-free
        * implied rate -ln(DF)/T vs FRED DFF for expiries > 30 days
  P3c lower bounds vs the futures settle: C >= DF*(F-K), P >= DF*(K-F), minus
      LB_TICKS ticks; DF from a parity regression over ALL strikes (deep in-the-money
      pairs pin the slope; FRED rates are not CME's discounting — tested, worse);
      zero settles with intrinsic > 1 point counted separately
  Options expiring on the session settle against the 15:00 CT futures fixing, not
  the daily settle: they are excluded from P3b-vs-futures and P3c and counted.
  P3d cross-series: the same (session, underlying, expiry, strike, type) listed in
      two European parents must settle identically

Thresholds are fixed here, before looking at results (SOP: no widening to pass):
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import urllib.parse
import urllib.request
import warnings
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

LAKE = Path(os.getenv("VERIFY_LAKE", "data_lake/clean/databento/options_chain"))
FUT = Path("data_lake/clean/databento/futures_chain/cme/1d/root=ES/part-000.parquet")
OUT = Path(
    os.getenv(
        "VERIFY_OUT",
        str(
            Path("data/verification/databento/options_chain/cme")
            / date.today().isoformat()
        ),
    )
)

TICK = 0.25  # ES option tick; cabinet / sub-5.00 ticks are smaller, so this is lenient
ATM_BAND = 0.03  # strikes within ±3% of the rough forward enter the parity regression
MIN_PAIRS = 4  # strikes needed for a parity regression
PARITY_BP_FAIL = 5.0  # median |F_implied / F_futures - 1| above this -> FAIL
PARITY_SHARE_BP = 10.0
PARITY_SHARE_WARN = (
    0.99  # share of regressions within 10 bp of futures below this -> WARN
)
NOARB_WARN, NOARB_FAIL = 1e-3, 1e-2  # violation rate per checked pair
# Lower-bound check, revised 2026-10-01 after runs 1-2 (documented in the report):
# tolerance 2 ticks (option premium and futures settle both on a 0.25 grid; run-1
# median shortfall was exactly 0.50); DF from an all-strike regression (the ±3%
# band's DF error scaled with intrinsic value); same-day expiries excluded (settled
# vs the fixing: 939 of 1,111 residual violations in a sample). Identity errors
# (shortfalls of hundreds of points) still fail.
LB_TICKS = 2
DF_BAND = 10.0  # all strikes
AMERICAN = {"ES"}  # quarterly E-mini options: American style (parity is an inequality)


def _shown(path: str) -> str:
    """A path as written to the report: from ``data_lake/`` on, never a local prefix."""
    i = str(path).find("data_lake/")
    return str(path)[i:] if i >= 0 else str(path)


def fred(series: str) -> pd.Series:
    from dotenv import load_dotenv

    load_dotenv(".env")
    q = urllib.parse.urlencode(
        {
            "series_id": series,
            "api_key": os.environ["FRED_API_KEY"],
            "file_type": "json",
            "observation_start": "2010-01-01",
        }
    )
    obs = json.load(
        urllib.request.urlopen(
            f"https://api.stlouisfed.org/fred/series/observations?{q}", timeout=60
        )
    )
    return pd.Series(
        {
            pd.Timestamp(o["date"]): float(o["value"])
            for o in obs["observations"]
            if o["value"] != "."
        }
    )


def load_month(parents: list[str], y: str, m: str) -> pd.DataFrame:
    cols = [
        "session_date",
        "raw_symbol",
        "underlying",
        "option_type",
        "strike",
        "expiration",
        "settle",
        "settle_conflict",
        "settle_available_at",
        "open_interest",
    ]
    frames = []
    for p in parents:
        f = LAKE / p / "1d" / f"year={y}" / f"month={m}" / "part-000.parquet"
        if f.exists():
            d = pd.read_parquet(f, columns=cols)
            d["parent"] = p.removeprefix("cme_").upper()
            frames.append(d)
    return (
        pd.concat(frames, ignore_index=True)
        if frames
        else pd.DataFrame(columns=cols + ["parent"])
    )


def no_arbitrage(d: pd.DataFrame, tick: float = TICK) -> pd.DataFrame:
    """Per-pair violation flags on strike-sorted (session, parent, expiry, type) groups."""
    g = ["session_date", "parent", "expiration", "option_type"]
    d = d.sort_values(g + ["strike"])
    k, v = d["strike"], d["settle"]
    same = (d[g].shift(1) == d[g]).all(axis=1)
    dk, dv = k.diff(), v.diff()
    slope = dv / dk
    sign = np.where(d["option_type"] == "C", 1.0, -1.0)  # calls should fall, puts rise
    mono = same & (sign * dv > tick)
    slope_bad = same & (slope.abs() > 1 + 2 * tick / dk)
    prev_slope = slope.where(same).shift(1)
    same2 = same & same.shift(1, fill_value=False)
    convex = same2 & ((slope - prev_slope) < -(2 * tick / dk + 2 * tick / dk.shift(1)))
    return pd.DataFrame(
        {
            "parent": d["parent"],
            "session_date": d["session_date"],
            "raw_symbol": d["raw_symbol"],
            "pairs": same,
            "mono": mono,
            "slope": slope_bad,
            "convex": convex,
        },
        index=d.index,
    )


def parity(d: pd.DataFrame, band: float = ATM_BAND) -> pd.DataFrame:
    """Implied forward and discount factor per (session, parent, underlying, expiry)."""
    g = ["session_date", "parent", "underlying", "expiration"]
    d = d[
        ~d.duplicated(g + ["strike", "option_type"], keep=False)
    ]  # collisions are counted in L1
    c = d[d.option_type == "C"].set_index(g + ["strike"])["settle"]
    p = d[d.option_type == "P"].set_index(g + ["strike"])["settle"]
    x = pd.concat({"c": c, "p": p}, axis=1, join="inner")
    x = x[(x.c > 0) & (x.p > 0)].reset_index()
    if x.empty:
        return pd.DataFrame()
    x["y"] = x.c - x.p
    x["rough"] = x.groupby(g)["y"].transform(lambda s: s.abs().idxmin())
    x["k0"] = (
        x.loc[x["rough"].to_numpy(), "strike"].to_numpy()
        + x.loc[x["rough"].to_numpy(), "y"].to_numpy()
    )
    x = x[(x.strike / x.k0 - 1).abs() <= band]
    s = (
        x.assign(xy=x.strike * x.y, xx=x.strike**2)
        .groupby(g)
        .agg(
            n=("y", "size"),
            sx=("strike", "sum"),
            sy=("y", "sum"),
            sxy=("xy", "sum"),
            sxx=("xx", "sum"),
        )
    )
    s = s[s.n >= MIN_PAIRS]
    b = (s.n * s.sxy - s.sx * s.sy) / (s.n * s.sxx - s.sx**2)
    a = (s.sy - b * s.sx) / s.n
    out = pd.DataFrame({"n": s.n, "df": -b, "fwd": a / -b}).reset_index()
    return out[out.df > 0]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--parents",
        default="cme_e*",
        help="glob of option parents under the lake (default: the E-mini family)",
    )
    ap.add_argument(
        "--futures", default=str(FUT), help="futures chain of the underlying root"
    )
    ap.add_argument("--tick", type=float, default=TICK, help="option premium tick")
    ap.add_argument(
        "--american",
        default=",".join(sorted(AMERICAN)),
        help="comma list of American-style parents (parity is an inequality)",
    )
    ap.add_argument("--out", default=str(OUT), help="report directory")
    args = ap.parse_args(argv)
    tick, out = args.tick, Path(args.out)
    american = {x.strip().upper() for x in args.american.split(",") if x.strip()}
    parents = sorted(p.name for p in LAKE.glob(args.parents) if p.is_dir())
    if not parents:
        raise SystemExit(f"no option parents match {args.parents!r} under {LAKE}")
    months = sorted(
        {
            (f.parent.parent.name[5:], f.parent.name[6:])
            for p in parents
            for f in (LAKE / p / "1d").glob("year=*/month=*/part-000.parquet")
        }
    )
    fut = pd.read_parquet(
        Path(args.futures), columns=["session_date", "raw_symbol", "settle"]
    ).dropna()
    fut_px = fut.set_index(["session_date", "raw_symbol"])["settle"]
    dff = fred("DFF") / 100
    import exchange_calendars as xc

    cmes = set(
        xc.get_calendar("CMES")
        .sessions_in_range("2010-06-01", "2026-12-31")
        .tz_localize(None)
    )
    sessions = cmes | set(fut.session_date)  # either source says the market was open

    per = {
        p.removeprefix("cme_").upper(): {
            "rows": 0,
            "dup_keys": 0,
            "contract_collisions": 0,
            "bad_type_or_strike": 0,
            "negative": 0,
            "conflict": 0,
            "non_trading_day": 0,
            "after_expiry": 0,
            "available_before_session": 0,
            "zero_settles": 0,
            "noarb_pairs": 0,
            "mono": 0,
            "slope": 0,
            "convex": 0,
            "lower_bound_checked": 0,
            "lower_bound_viol": 0,
            "zero_settle_in_the_money": 0,
            "expiry_day_rows_excluded": 0,
        }
        for p in parents
    }
    par_all, cross_all, examples = (
        [],
        [],
        {
            "mono": [],
            "convex": [],
            "lower_bound": [],
            "cross": [],
            "non_trading_day": [],
        },
    )

    for y, m in months:
        d = load_month(parents, y, m)
        if d.empty:
            continue
        for p, x in d.groupby("parent"):
            r = per[p]
            r["rows"] += len(x)
            r["dup_keys"] += int(x.duplicated(["session_date", "raw_symbol"]).sum())
            # two instrument ids mapped onto one contract (same expiry, strike, type)
            r["contract_collisions"] += int(
                x.duplicated(
                    ["session_date", "expiration", "strike", "option_type"]
                ).sum()
            )
            r["bad_type_or_strike"] += int(
                (~x.option_type.isin(["C", "P"]) | (x.strike <= 0)).sum()
            )
            r["negative"] += int((x.settle < 0).sum())
            r["zero_settles"] += int((x.settle == 0).sum())
            r["conflict"] += int(x.settle_conflict.fillna(False).sum())
            ntd = ~x.session_date.isin(sessions) | (x.session_date.dt.dayofweek >= 5)
            r["non_trading_day"] += int(ntd.sum())
            if ntd.any():
                examples["non_trading_day"] += (
                    x[ntd][["parent", "session_date", "raw_symbol"]]
                    .astype(str)
                    .head(3)
                    .values.tolist()
                )
            r["after_expiry"] += int(
                (
                    x.session_date > x.expiration.dt.tz_localize(None).dt.normalize()
                ).sum()
            )
            r["available_before_session"] += int(
                (x.settle_available_at.dt.tz_localize(None) < x.session_date).sum()
            )

        na = no_arbitrage(d, tick)
        for p, x in na.groupby("parent"):
            r = per[p]
            r["noarb_pairs"] += int(x.pairs.sum())
            for k in ("mono", "slope", "convex"):
                r[k] += int(x[k].sum())
        for k in ("mono", "convex"):
            if len(examples[k]) < 10 and na[k].any():
                examples[k] += (
                    na[na[k]][["parent", "session_date", "raw_symbol"]]
                    .astype(str)
                    .head(3)
                    .values.tolist()
                )

        pr = parity(d)
        pr_all = parity(d, DF_BAND)  # DF for the lower bounds
        if not pr.empty:
            pr["expiring_today"] = (
                pr.expiration.dt.tz_localize(None).dt.normalize() == pr.session_date
            )
            pr["fut"] = [
                fut_px.get((s, u), np.nan)
                for s, u in zip(pr.session_date, pr.underlying)
            ]
            pr["t"] = (
                (
                    pr.expiration.dt.tz_localize(None)
                    - (pr.session_date + pd.Timedelta(hours=21))
                ).dt.total_seconds()
                / (365 * 86400)
            ).clip(lower=1e-6)
            pr["r_impl"] = -np.log(pr["df"]) / pr["t"]
            pr["dff"] = dff.reindex(pr.session_date, method="ffill").to_numpy()
            par_all.append(pr)

            # lower bounds vs the futures settle, using the regression's DF
            pa = pr_all[
                ["session_date", "parent", "underlying", "expiration", "df"]
            ].assign(
                fut=[
                    fut_px.get((s, u), np.nan)
                    for s, u in zip(pr_all.session_date, pr_all.underlying)
                ]
            )
            lb = d.merge(
                pa, on=["session_date", "parent", "underlying", "expiration"]
            ).dropna(subset=["fut"])
            same_day = (
                lb.expiration.dt.tz_localize(None).dt.normalize() == lb.session_date
            )
            for p, n in lb[same_day].groupby("parent").size().items():
                per[p]["expiry_day_rows_excluded"] += int(n)
            lb = lb[~same_day]
            intrinsic = np.where(
                lb.option_type == "C", lb.fut - lb.strike, lb.strike - lb.fut
            ).clip(min=0)
            disc = np.where(
                lb.parent.isin(american), 1.0, lb["df"]
            )  # American: immediate exercise bound
            viol = lb.settle < disc * intrinsic - LB_TICKS * tick
            zero_itm = (lb.settle == 0) & (intrinsic > 1)
            for p, x in lb.assign(v=viol, z=zero_itm).groupby("parent"):
                per[p]["lower_bound_checked"] += len(x)
                per[p]["lower_bound_viol"] += int(x.v.sum())
                per[p]["zero_settle_in_the_money"] += int(x.z.sum())
            if viol.any() and len(examples["lower_bound"]) < 10:
                examples["lower_bound"] += (
                    lb[viol][["parent", "session_date", "raw_symbol", "settle", "fut"]]
                    .astype(str)
                    .head(3)
                    .values.tolist()
                )

        eu = d[~d.parent.isin(american)]
        key = ["session_date", "underlying", "expiration", "strike", "option_type"]
        multi = eu[eu.duplicated(key, keep=False)]
        if len(multi):
            spread = (
                multi.groupby(key)
                .agg(
                    parents=("parent", lambda s: ",".join(sorted(s))),
                    lo=("settle", "min"),
                    hi=("settle", "max"),
                )
                .reset_index()
            )
            cross_all.append(spread)
        print(f"{y}-{m} rows {len(d):,}", flush=True)

    # ---- parity summary
    par = pd.concat(par_all, ignore_index=True)
    same_day_par = par[par.expiring_today].dropna(subset=["fut"])
    vs = par[~par.expiring_today].dropna(subset=["fut"]).copy()
    vs["bp"] = (vs.fwd / vs.fut - 1) * 1e4
    consist = par.groupby(["session_date", "underlying"]).fwd.agg(
        ["min", "max", "median", "size"]
    )
    consist = consist[consist["size"] >= 2]
    consist_bp = (consist["max"] - consist["min"]) / consist["median"] * 1e4
    long = par[par.t > 30 / 365].dropna(subset=["dff"])
    rate_gap_bp = (long.r_impl - long.dff) * 1e4

    parity_by_parent = {}
    for p, x in vs.groupby("parent"):
        a = x.bp.abs()
        parity_by_parent[p] = {
            "regressions": len(x),
            "median_abs_bp": round(float(a.median()), 3),
            "p99_abs_bp": round(float(a.quantile(0.99)), 2),
            f"share_within_{PARITY_SHARE_BP:g}bp": round(
                float((a <= PARITY_SHARE_BP).mean()), 5
            ),
            "max_abs_bp": round(float(a.max()), 1),
        }
    worst = vs.reindex(vs.bp.abs().sort_values(ascending=False).index).head(10)
    cross = pd.concat(cross_all, ignore_index=True) if cross_all else pd.DataFrame()
    cross_bad = cross[(cross.hi - cross.lo) > tick] if len(cross) else cross
    if len(cross_bad):
        examples["cross"] = cross_bad.head(10).astype(str).values.tolist()

    f = {
        "rows": int(sum(r["rows"] for r in per.values())),
        "per_parent": per,
        "parity_vs_futures": parity_by_parent,
        "parity_expiry_day_excluded": {
            "regressions": int(len(same_day_par)),
            "median_abs_bp_vs_settle": round(
                float(((same_day_par.fwd / same_day_par.fut - 1) * 1e4).abs().median()),
                2,
            )
            if len(same_day_par)
            else None,
            "note": "same-day expiries are excluded (E-mini: settled vs the 15:00 CT fixing, not the daily settle)",
        },
        "parity_worst": worst[
            [
                "session_date",
                "parent",
                "underlying",
                "expiration",
                "n",
                "fwd",
                "fut",
                "bp",
            ]
        ]
        .astype(str)
        .values.tolist(),
        "forward_consistency_across_expiries": {
            "session_underlyings": int(len(consist_bp)),
            "median_spread_bp": round(float(consist_bp.median()), 3),
            "p99_spread_bp": round(float(consist_bp.quantile(0.99)), 2),
            "share_within_10bp": round(float((consist_bp <= 10).mean()), 5),
        },
        "implied_rate_vs_effr": {
            "regressions_T_gt_30d": int(len(rate_gap_bp)),
            "median_gap_bp": round(float(rate_gap_bp.median()), 1),
            "p05_p95_bp": [
                round(float(rate_gap_bp.quantile(0.05)), 1),
                round(float(rate_gap_bp.quantile(0.95)), 1),
            ],
        },
        "cross_series": {
            "shared_contracts": int(len(cross)),
            "differ_by_more_than_a_tick": int(len(cross_bad)),
        },
        "examples": examples,
        "thresholds": {
            "parents": parents,
            "futures": _shown(args.futures),
            "american": sorted(american),
            "tick": tick,
            "lower_bound_tolerance": f"{LB_TICKS} ticks, all-strike DF, same-day expiries excluded (revised after runs 1-2; see header)",
            "atm_band": ATM_BAND,
            "parity_bp_fail": PARITY_BP_FAIL,
            "parity_share_warn": PARITY_SHARE_WARN,
            "noarb_warn": NOARB_WARN,
            "noarb_fail": NOARB_FAIL,
        },
    }

    status = {}
    for p, r in per.items():
        hard = (
            r["dup_keys"]
            + r["contract_collisions"]
            + r["zero_settle_in_the_money"]
            + r["bad_type_or_strike"]
            + r["negative"]
            + r["non_trading_day"]
            + r["after_expiry"]
            + r["available_before_session"]
            + r["conflict"]
        )
        rate = (r["mono"] + r["slope"] + r["convex"]) / max(r["noarb_pairs"], 1)
        lb_rate = r["lower_bound_viol"] / max(r["lower_bound_checked"], 1)
        pp = parity_by_parent.get(p)
        s = "PASS"
        if (
            hard
            or rate > NOARB_FAIL
            or lb_rate > NOARB_FAIL
            or (pp and pp["median_abs_bp"] > PARITY_BP_FAIL)
        ):
            s = "FAIL"
        elif (
            rate > NOARB_WARN
            or lb_rate > NOARB_WARN
            or (pp and pp[f"share_within_{PARITY_SHARE_BP:g}bp"] < PARITY_SHARE_WARN)
        ):
            s = "WARN"
        r["noarb_violation_rate"], r["lower_bound_violation_rate"], r["status"] = (
            round(rate, 6),
            round(lb_rate, 6),
            s,
        )
        status[p] = s
    if len(cross_bad):
        f["cross_series"]["status"] = "WARN"
    f["status"] = (
        "FAIL"
        if "FAIL" in status.values()
        else ("WARN" if "WARN" in status.values() or len(cross_bad) else "PASS")
    )

    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(f, indent=2, default=str))
    lines = [
        f"# Option chains verification ({', '.join(parents)}) — {date.today()}",
        "",
        f"**Status: {f['status']}** (rows {f['rows']:,})",
        "",
    ]
    lines += [
        f"- **{k}**: `{json.dumps(v, default=str)[:900]}`"
        for k, v in f.items()
        if k not in ("status", "rows")
    ]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                "status": f["status"],
                "by_parent": status,
                "consistency": f["forward_consistency_across_expiries"],
                "rate": f["implied_rate_vs_effr"],
                "cross": f["cross_series"],
            },
            indent=1,
            default=str,
        )
    )
    print("report ->", out)

    from alpha_research.quant_data.tracker import record_safely

    for p, r in per.items():
        pp = parity_by_parent.get(p, {})
        summary = (
            f"rows {r['rows']:,}; no-arb violation rate {r['noarb_violation_rate']:.2%}; lower-bound {r['lower_bound_violation_rate']:.2%}; "
            f"parity median {pp.get('median_abs_bp', 'n/a')} bp vs futures"
        )
        record_safely(
            "verify",
            f"databento/options_chain/cme_{p.lower()}/1d",
            summary,
            status=r["status"],
            ref=str(out / "report.json"),
        )


if __name__ == "__main__":
    sys.exit(main())
