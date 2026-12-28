"""IDEA-118 stage 1: what can be said about the parts without any return of theirs (eda_plan.md section 2).

Written 2026-12-28 (goal G315), committed before it ran; released by the lead the same day. Prices are used to make
scores, volatilities and covariances. No score is set beside a return that comes after it, and no return of a part or
of the book is computed.

    python knowledge/studies/2026-12-28_eda_four-commodity-premia/stage1.py

``tables/stage1.json`` (pysystemtrade and CFTC) may be public. What the CME files give goes to ``data/stage1_cme.json``.
"""

from __future__ import annotations

import json
from importlib import import_module
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_HERE = f"knowledge.studies.{HERE.name}"
B, FR = import_module(f"{_HERE}.book"), import_module(f"{_HERE}.first_rows")
ROOTS = FR.ROOTS
#: the code before 1996 (hogs), 1998 (corn, soybeans, wheat) and 2006 (gasoline)
OLD_CODES = {"ZC": "002601", "ZS": "005601", "ZW": "001601", "HE": "054641", "RB": "111652"}  # fmt: skip
#: smaller contracts that are confirmed (plan, *Whole contracts*)
SMALLER = {**dict.fromkeys(["CL", "NG", "GC", "HG", "ZC", "ZS", "ZW", "ZM", "ZL"], 10), "SI": 5}  # fmt: skip
CAPITALS = (100_000, 300_000, 1_000_000)
WEEKS = 52
#: month-ends at which a position of the first test is decided: it is held in 1995-02 to 2010-05
FIRST = ("1995-01", "2010-04")
SECOND = ("2010-06", "2021-12")
NAMES = ("trend", "curve", "hedgers", "skew")
LEFT = ("trend", "curve", "hedgers")  # skew left on 2026-12-28 (first_rows.py)


# ------------------------------------------------------------------------------- readers
def sizes() -> tuple[dict, dict]:
    from alpha_research.quant_data.futures.spec import get_spec

    full = {r: float(get_spec(r).multiplier) for r in ROOTS}
    return full, {r: m / SMALLER.get(r, 1) for r, m in full.items()}


def read_commercials() -> pd.DataFrame:
    """Weekly lean of the old report's commercials, 1993 to 2021, old and new code joined."""
    from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot

    raw = load_cot("legacy")
    raw["day"] = pd.to_datetime(raw["report_date"])
    raw = raw[(raw["day"] >= "1993-01-01") & (raw["day"] <= FR.END)]
    cols = FR.EARLIER.LEGACY
    out = {}
    for r in ROOTS:
        codes = [FR.EARLIER.CODE[r], OLD_CODES.get(r)]
        x = raw[raw["cftc_contract_market_code"].isin(codes)]
        y = pd.DataFrame({"day": x["day"]})
        for k, c in (("open_interest", "oi"), ("short", "c_s"), ("long", "c_l")):
            y[k] = pd.to_numeric(x[cols[c]], errors="coerce").to_numpy()
        out[r] = B.join_codes(y)
    return pd.DataFrame(out).sort_index()


def read_first() -> dict:
    """Month-end returns and roll yields and weekly returns from pysystemtrade, 1993-01 to 2010-05."""
    import duckdb

    pr = import_module(
        "knowledge.studies.2026-12-19_eda_commodity-trend-carry.signoff_reread"
    )
    pst = pr.pst
    ours = {r: k for k, r in pst.CME.items() if r in ROOTS}
    d = pr.load([ours[r] for r in ROOTS])

    def named(x):
        y = x.rename(columns=pst.CME)[ROOTS]
        return y.set_axis(pd.DatetimeIndex(y.index).to_period("M"))

    names = ", ".join(repr(v) for v in ours.values())
    q = (
        "select a.instrument, a.session_date as day, a.price as level, b.price as price from "
        f"read_parquet('{pst.lake()}/table=adjusted/**/*.parquet', hive_partitioning=1) a join "
        f"read_parquet('{pst.lake()}/table=multiple/**/*.parquet', hive_partitioning=1) b using (instrument, ts) "
        f"where a.session_date between '{pr.START}' and '{pr.END}' and a.instrument in ({names}) "
        "and a.price is not null and not isnan(a.price) and b.price > 0 "
        "qualify row_number() over (partition by a.instrument, date_trunc('week', a.session_date) "
        "order by ts desc) = 1 order by day"
    )
    w = duckdb.sql(q).df()
    w["day"] = pd.to_datetime(w["day"])
    w["week"] = w["day"].dt.to_period("W-SUN").dt.end_time.dt.normalize()
    week = {
        pst.CME[k]: (g["level"].diff() / g["price"].shift(1)).set_axis(g["week"])
        for k, g in w.groupby("instrument")
    }
    return {
        "ret": named(d.ret),
        "yield": named(d.carry),
        "weekly": pd.DataFrame(week)[ROOTS].sort_index(),
    }


def read_second() -> dict:
    """The same from CME settles, 2010-06 to 2021-12, with the held contract's month-end settle."""
    from alpha_research.quant_data.futures import continuous as c
    from alpha_research.quant_data.futures.curve_features import curve_features
    from alpha_research.quant_data.futures.spec import get_spec

    daily = FR.read_daily()
    carry, price = {}, {}
    for r in ROOTS:
        prices, liquidity = c.load_chain(r, FR.START, FR.END)
        s = c.build_continuous(prices, liquidity, get_spec(r)).series
        p = s["unadjusted"].set_axis(pd.to_datetime(s["reference_date"])).dropna()
        price[r] = p[p.index <= FR.END].groupby(lambda x: x.to_period("M")).last()
        y = curve_features(prices, liquidity, get_spec(r))["carry"].dropna()
        carry[r] = y[y.index <= FR.END].groupby(lambda x: x.to_period("M")).last()

    def compound(key):
        return np.expm1(np.log1p(daily).groupby(key).sum(min_count=1))

    return {
        "ret": compound(daily.index.to_period("M")),
        "yield": pd.DataFrame(carry).sort_index(),
        "weekly": compound(daily.index.to_period("W-SUN").end_time.normalize()),
        "price": pd.DataFrame(price).sort_index(),
    }


# --------------------------------------------------------------------------------- rows
def scores(d: dict, leans: pd.DataFrame) -> dict:
    """The four scores and the volatility, one row a month-end."""
    months = d["ret"].index
    ends = [m.end_time.normalize() for m in months]
    k = B.skew_score(d["weekly"])
    rows = [k[k.index <= t].iloc[-1] if (k.index <= t).any() else k.iloc[0] * np.nan for t in ends]  # fmt: skip
    return {
        "trend": B.trend_score(d["ret"]),
        "curve": B.curve_score(d["yield"].reindex(months)),
        "hedgers": B.hedger_score(leans, ends),
        "skew": pd.DataFrame(rows).set_axis(months),
        "volatility": B.volatility(d["ret"]),
    }


def rows(s: dict, span: tuple) -> dict:
    """Coverage, the orders beside each other, the fixed lists; no return in any of them."""
    s = {k: v.loc[span[0] : span[1]] for k, v in s.items()}
    have = {k: s[k].notna() & s["volatility"].notna() for k in NAMES}

    def together(names):
        n = sum(have[k].astype(int) for k in names).eq(len(names)).sum(axis=1)
        return {
            "share of months with 12 markets": float((n >= B.MIN_MARKETS).mean()),
            "fewest": int(n.min()),
            "median": float(n.median()),
        }

    pairs = {
        f"{a} and {b}": B.rank_agreement(s[a], s[b])
        for a, b in combinations((*NAMES, "volatility"), 2)
    }
    return {
        "months": len(s["trend"]),
        "markets with a score, by part": {
            k: {
                r: float(v) for r, v in have[k].mean().items()
            }  # share of months, by market
            for k in NAMES
        },
        "the parts that are left": together(LEFT),
        "all four": together(NAMES),
        "rank correlation": {k: float(v.mean()) for k, v in pairs.items()},
        "rank correlation by year": {
            k: v.groupby(v.index.year).mean().to_dict() for k, v in pairs.items()
        },
        "fixed share": {k: B.fixed_share(s[k].where(have[k])) for k in NAMES},
        "share of trend scores above zero": float(
            (s["trend"] > 0).sum().sum() / s["trend"].notna().sum().sum()
        ),
    }


def commercials_short(s: pd.DataFrame, span: tuple) -> dict:
    x = s.loc[span[0] : span[1]]
    return {
        "share of market-months above zero": float(
            (x > 0).sum().sum() / x.notna().sum().sum()
        ),
        "market-months": int(x.notna().sum().sum()),
        "by market": {r: float((x[r] > 0).sum() / x[r].notna().sum()) for r in x if x[r].notna().any()},  # fmt: skip
        "mean lean by market": {
            r: float(v) for r, v in x.mean().items() if np.isfinite(v)
        },
    }


def audit(d: dict, leans: pd.DataFrame) -> dict:
    ret = d["ret"].iloc[1:]
    gap = pd.Series(leans.index[1:] - leans.index[:-1]).dt.days
    return {
        "months without a return": {r: int(n) for r, n in ret.isna().sum().items() if n},
        "months with a return of exactly zero": {r: int(n) for r, n in (ret == 0).sum().items() if n},
        "months without a roll yield": {r: int(n) for r, n in d["yield"].isna().sum().items() if n},
        "weeks without a report, by market": {r: int(n) for r, n in leans.isna().sum().items() if n},
        "longest gap between counting days": int(gap.max()),
    }  # fmt: skip


def whole_contracts(d: dict, s: dict) -> dict:
    """Share of positions that round to zero, and how far the rounded book is from the exact one."""
    full, small = sizes()
    sig = s["volatility"]
    parts = [B.weights(s[k], sig, k != "trend") for k in LEFT]
    weekly = d["weekly"]
    found = []
    for m in d["ret"].loc[SECOND[0] : SECOND[1]].index:
        if any(p.loc[m].isna().all() for p in parts):
            continue
        cov = weekly[weekly.index <= m.end_time].iloc[-WEEKS:].cov(min_periods=46) * 52
        target = B.to_risk(
            sum(
                B.to_risk(p.loc[m], cov).reindex(ROOTS).fillna(0.0) for p in parts
            ),  # equal risk
            cov,
        )
        for kind, size in (("full", full), ("smaller", small)):
            for capital in CAPITALS:
                got = B.whole(target, d["price"].loc[m], size, capital)
                gap = got - target
                miss = np.sqrt(max(float(gap @ cov.loc[gap.index, gap.index] @ gap), 0))
                for r in target.index:
                    found.append((m, kind, capital, r, got[r] == 0, miss / B.RISK))
    f = pd.DataFrame(found, columns=["month", "kind", "capital", "root", "zero", "miss"])  # fmt: skip

    def read(x):
        g = x.groupby(["kind", "capital"])
        once = x.drop_duplicates(["month", "kind", "capital"]).groupby(["kind", "capital"])  # fmt: skip
        return {
            f"{k}, {c}": {
                "round to zero": float(v),
                "distance from the exact book": float(once["miss"].mean()[(k, c)]),
            }
            for (k, c), v in g["zero"].mean().items()
        }

    x = f[f["month"] >= pd.Period("2021-01")]
    by = x[(x["kind"] == "smaller")].groupby(["capital", "root"])["zero"].mean()
    return {
        "months": int(f["month"].nunique()),
        "all months": read(f),
        "2021": read(x),
        "2021, smaller, by market": {str(c): by[c].to_dict() for c in CAPITALS},
    }


def main() -> None:
    leans = read_commercials()
    first, second = read_first(), read_second()
    if first["ret"].index.max() > pd.Period("2010-05") or second["ret"].index.max() > pd.Period("2021-12"):  # fmt: skip
        raise ValueError("a month past its limit came through")
    a, b = scores(first, leans), scores(second, leans)
    calendar = json.loads((HERE / "tables/joint_fall_months.json").read_text())
    public = {
        "joint falls in the first test": calendar["in the first test"],
        "first test": rows(a, FIRST),
        "commercials net short": commercials_short(a["hedgers"], ("1994-01", "2010-05")),
        "inputs": audit(first, leans.loc[:"2010-05-31"]),
    }  # fmt: skip
    private = {
        "second test": rows(b, ("2011-05", "2021-11")),
        "whole contracts": whole_contracts(second, b),
        "inputs": audit(second, leans.loc["2010-06-01":]),
    }
    for name, x in (
        ("tables/stage1.json", public),
        ("data/stage1_cme.json", private),
    ):
        (HERE / name).write_text(json.dumps(x, indent=1) + "\n")
        print("written", name)


if __name__ == "__main__":
    main()
