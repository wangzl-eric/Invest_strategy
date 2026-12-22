"""G244: the calculations of the currency-carry exploration (IDEA-067). Plan: exploration_plan.md (pushed before any data).

2026-12-22, researcher session rf-team-g160-bond-state (Claude). Description only: no return sorted by the gap, except the
two places the plan names (link c on the worst share days; the split of each currency's own return). Everything written
goes to ``data/`` (git-ignored): it holds numbers derived from CME settles.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_currency-carry/currency_carry.py [a|all]
"""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data.api import get_data
from alpha_research.quant_data.futures.curve_features import futures_curve
from alpha_research.quant_data.futures.returns import futures_returns
from alpha_research.quant_data.lake import scan
from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
START, END, TRAIN_END = "2010-06-01", "2025-09-30", "2021-12-31"
ROOTS = ["6A", "6B", "6C", "6E", "6J", "6M", "6N", "6S"]
NAMES = {
    "6A": "澳元",
    "6B": "英镑",
    "6C": "加元",
    "6E": "欧元",
    "6J": "日元",
    "6M": "墨西哥比索",
    "6N": "新西兰元",
    "6S": "瑞士法郎",
}
#: OECD 3-month rate per currency (Germany for the euro); none here for the peso and the New Zealand dollar
OECD = {"6A": "AU", "6B": "GB", "6C": "CA", "6E": "DE", "6J": "JP", "6S": "CH"}
PAY_LINE = 0.02  # link (a): at least this gap a year ...
PAY_SHARE = 0.5  # ... in at least this share of the month-ends to TRAIN_END
STALE = 5  # sessions a month-end may look back for a currency's last settle


@lru_cache(maxsize=None)
def gaps() -> pd.DataFrame:
    """Daily ``carry`` of each root by session: positive when the currency's rate is above the dollar's."""
    out = {}
    for r in ROOTS:
        # futures_curve is keyed by the day a settle can be known (a Friday's carries the Sunday's date); this page
        # describes sessions, so key by reference_date (the few sessions that stand twice keep their last row)
        x = futures_curve(r, START, END).set_index("reference_date")["carry"]
        out[r] = x[~x.index.duplicated(keep="last")]
    g = pd.DataFrame(out).sort_index().loc[START:END]
    g.index.name = "date"
    return g


@lru_cache(maxsize=None)
def returns() -> pd.DataFrame:
    """Daily held-contract return of each root by session (dollars per unit of the currency)."""
    out = {r: futures_returns(r, START, END)["ret"] for r in ROOTS}
    return pd.DataFrame(out).sort_index().loc[START:END]


def fred(*ids: str, start: str = "2009-06-01") -> pd.DataFrame:
    """Values by reference date, as stored (a comparison of measurements, never a signal)."""
    df = scan(
        kind="macro",
        universe="global",
        provider="fred",
        start=start,
        end=END,
        filters={"series_id": list(ids)},
    )
    df["reference_date"] = pd.to_datetime(
        df["reference_date"]
    )  # ``date`` is when it could be known
    return df.pivot_table(
        index="reference_date", columns="series_id", values="value"
    ).sort_index()


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = index.to_series()
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).last())


def month_end_gaps() -> pd.DataFrame:
    """The gap at each month's last session; a currency with no settle that day keeps its last one, at most
    STALE sessions back (``filled_month_ends`` lists them)."""
    g = gaps()
    return g.ffill(limit=STALE).loc[month_ends(g.index)]


def filled_month_ends() -> list:
    g = gaps()
    days = month_ends(g.index)
    used = month_end_gaps().notna() & g.loc[days].isna()
    return [
        {"date": str(d.date()), "root": r}
        for d in days
        for r in ROOTS
        if used.loc[d, r]
    ]


def link_a() -> dict:
    """Gap between the three highest and the three lowest currencies at each month-end, and what the book's gap is
    against its ex-ante volatility (no realised return of the book is formed)."""
    m = month_end_gaps()
    ret = returns()
    rows = []
    for day, row in m.iterrows():
        have = row.dropna()
        if len(have) < 6:
            continue
        order = have.sort_values()
        rec = {
            "date": day,
            "n": len(have),
            "gap": order.iloc[-3:].mean() - order.iloc[:3].mean(),
            "top": " ".join(order.index[-3:][::-1]),
            "bottom": " ".join(order.index[:3]),
            "book_gap": np.nan,
            "book_vol": np.nan,
        }
        hist = ret.loc[:day, have.index].tail(252)
        if len(hist) == 252 and hist.count().min() >= 200:
            sigma = hist.std() * np.sqrt(252)
            x = (have.rank() - (len(have) + 1) / 2) / sigma
            w = x - x.mean()
            rec["book_gap"] = float((w * have).sum())
            rec["book_vol"] = float(np.sqrt(w @ (hist.cov() * 252) @ w))
        rows.append(rec)
    t = pd.DataFrame(rows).set_index("date")
    t["ratio"] = t.book_gap / t.book_vol
    t.to_csv(DATA / "link_a_monthly.csv")
    train = t.loc[:TRAIN_END]
    later = t[t.index > TRAIN_END]

    def span(x: pd.DataFrame) -> dict:
        return {
            "months": int(len(x)),
            "first": str(x.index.min().date()),
            "last": str(x.index.max().date()),
            "share_at_least_2pct": float((x.gap >= PAY_LINE).mean()),
            "median_gap": float(x.gap.median()),
            "min_gap": float(x.gap.min()),
            "max_gap": float(x.gap.max()),
            "median_ratio": float(x.ratio.median()),
            "months_with_all_eight": int((x.n == 8).sum()),
        }

    by_year = {}
    for year, x in t.groupby(t.index.year):
        top = x.top.str.split().explode().value_counts()
        bottom = x.bottom.str.split().explode().value_counts()
        by_year[int(year)] = {
            "median_gap": float(x.gap.median()),
            "months_at_least_2pct": int((x.gap >= PAY_LINE).sum()),
            "months": int(len(x)),
            "top": [f"{k}:{v}" for k, v in top.head(3).items()],
            "bottom": [f"{k}:{v}" for k, v in bottom.head(3).items()],
        }
    out = {"train": span(train), "later": span(later), "by_year": by_year}
    out["holds"] = bool(out["train"]["share_at_least_2pct"] >= PAY_SHARE)
    return out


def check_rates() -> dict:
    """Panel 1: the gap from the futures against the OECD 3-month rate less the US bill, month by month."""
    m = month_end_gaps()
    m.index = m.index.to_period("M")
    raw = fred("DTB3", *[f"IR3TIB01{c}M156N" for c in OECD.values()])
    month = raw.groupby(raw.index.to_period("M")).mean() / 100
    out, series = {}, {}
    for root, c in OECD.items():
        other = month[f"IR3TIB01{c}M156N"] - month["DTB3"]
        both = (
            pd.concat([m[root], other], axis=1, keys=["futures", "rates"])
            .loc["2010-06":"2025-09"]
            .dropna()
        )
        series[root] = other.loc["2010-06":"2025-09"]
        diff = both.futures - both.rates
        out[root] = {
            "months": int(len(both)),
            "first": str(both.index.min()),
            "correlation": float(both.futures.corr(both.rates)),
            "mean_difference": float(diff.mean()),
            "mean_abs_difference": float(diff.abs().mean()),
            "largest_month": str(diff.abs().idxmax()),
            "largest_difference": float(diff[diff.abs().idxmax()]),
            "mean_difference_by_year": {
                str(k): float(v)
                for k, v in diff.groupby(diff.index.year).mean().items()
            },
        }
    pd.DataFrame(series).to_csv(DATA / "oecd_minus_bill.csv")
    return out


#: CFTC contract codes of the eight currency futures (traders in financial futures)
CFTC = {
    "6A": "232741",
    "6B": "096742",
    "6C": "090741",
    "6E": "099741",
    "6J": "097741",
    "6M": "095741",
    "6N": "112741",
    "6S": "092741",
}
HOLDERS = {"lev": "lev_money", "dealer": "dealer", "am": "asset_mgr"}
#: the Fed's rate moves in the window, first to last change (checked against DFF in macro())
FED = [
    ("2015-12", "2018-12", "加息"),
    ("2019-07", "2020-03", "降息"),
    ("2022-03", "2023-07", "加息"),
    ("2024-09", "2025-09", "降息"),
]
SQUEEZES = {
    "2015-08": ("2015-08-03", "2015-09-04"),
    "2020-03": ("2020-02-19", "2020-04-09"),
    "2024-07": ("2024-07-01", "2024-08-16"),
}


def cot() -> pd.DataFrame:
    """Net position over open interest per holder, currency and as-of Tuesday."""
    d = load_cot("financial")
    d["code"] = d.cftc_contract_market_code.astype(str).str.strip().str.zfill(6)
    d = d[d.code.isin(CFTC.values())].copy()
    d["root"] = d.code.map({v: k for k, v in CFTC.items()})
    d["date"] = pd.to_datetime(d.report_date)
    d = d[(d.date >= "2010-06-08") & (d.date <= END)]
    for key, col in HOLDERS.items():
        d[key] = (
            d[f"{col}_positions_long_all"] - d[f"{col}_positions_short_all"]
        ) / d.open_interest_all
    return d[["date", "root", *HOLDERS]].sort_values(["date", "root"])


def link_b() -> dict:
    """Weekly rank correlation across currencies between the gap and each holder's net position, same Tuesday."""
    pos = cot()
    g = gaps()
    weeks, no_peso = [], []
    for day, x in pos.groupby("date"):
        row = g.loc[:day].iloc[-1]
        x = x.set_index("root")
        x["gap"] = row.reindex(x.index)
        x = x.dropna(subset=["gap"])
        if len(x) < 6:
            continue
        rec = {"date": day, "n": len(x)}
        for key in HOLDERS:
            rec[key] = x.gap.rank().corr(x[key].rank())
        weeks.append(rec)
        y = x.drop(
            index="6M", errors="ignore"
        )  # the peso alone can carry a sign: the same weeks without it
        no_peso.append(
            {"date": day, **{k: y.gap.rank().corr(y[k].rank()) for k in HOLDERS}}
        )
    w = pd.DataFrame(weeks).set_index("date")
    w.to_csv(DATA / "cot_rank_corr.csv")
    pos.assign(gap=[g.loc[:d].iloc[-1][r] for d, r in zip(pos.date, pos.root)]).to_csv(
        DATA / "cot.csv", index=False
    )

    def part(x: pd.DataFrame) -> dict:
        return {
            k: {
                "median": float(x[k].median()),
                "share_above_0": float((x[k] > 0).mean()),
            }
            for k in HOLDERS
        }

    by_root = pos.groupby("root")[list(HOLDERS)]
    out = {
        "weeks": int(len(w)),
        "first": str(w.index.min().date()),
        "last": str(w.index.max().date()),
        "all": part(w),
        "without_peso": part(pd.DataFrame(no_peso).set_index("date")),
        "train": part(w.loc[:TRAIN_END]),
        "later": part(w[w.index > TRAIN_END]),
        "by_year": {
            str(y): {k: float(v[k].median()) for k in HOLDERS}
            for y, v in w.groupby(w.index.year)
        },
        "mean_net": by_root.mean().to_dict("index"),
        "mean_net_later": pos[pos.date > TRAIN_END]
        .groupby("root")[list(HOLDERS)]
        .mean()
        .to_dict("index"),
        "share_weeks_lev_long": (
            pos.assign(v=pos.lev > 0).groupby("root").v.mean()
        ).to_dict(),
    }
    out["holds"] = bool(
        out["all"]["lev"]["median"] > 0 and out["all"]["dealer"]["median"] < 0
    )
    return out


def distribution() -> dict:
    ret = returns()
    daily = ret.dropna(how="all")
    monthly = (1 + daily).groupby(daily.index.to_period("M")).prod(min_count=1) - 1
    out = {"currencies": {}}
    for r in ROOTS:
        d, m = daily[r].dropna(), monthly[r].dropna()
        out["currencies"][r] = {
            "days": int(len(d)),
            "vol": float(d.std() * np.sqrt(252)),
            "skew_daily": float(d.skew()),
            "kurt_daily": float(d.kurt()),
            "skew_monthly": float(m.skew()),
            "kurt_monthly": float(m.kurt()),
            "beyond_4_sigma": int((np.abs((d - d.mean()) / d.std()) > 4).sum()),
        }
    stacked = daily.stack().rename("ret").reset_index()
    stacked.columns = ["date", "root", "ret"]
    stacked["sigmas"] = stacked.ret / stacked.root.map(daily.std())
    for name, part in (
        ("worst", stacked.nsmallest(8, "ret")),
        ("best", stacked.nlargest(8, "ret")),
    ):
        out[name] = [
            {
                "date": str(x.date.date()),
                "root": x.root,
                "ret": float(x.ret),
                "sigmas": float(x.sigmas),
            }
            for x in part.itertuples()
        ]
    for name, part in (
        ("worst_sigmas", stacked.nsmallest(8, "sigmas")),
        ("best_sigmas", stacked.nlargest(8, "sigmas")),
    ):
        out[name] = [
            {
                "date": str(x.date.date()),
                "root": x.root,
                "ret": float(x.ret),
                "sigmas": float(x.sigmas),
            }
            for x in part.itertuples()
        ]
    daily.to_csv(DATA / "returns_daily.csv")
    monthly.to_csv(DATA / "returns_monthly.csv")
    return out


def spy() -> pd.Series:
    x = get_data("SPY", "2010-05-01", END).set_index("date").sort_index()
    return x["close"].pct_change().dropna().loc[START:END]


def link_c(q: float = 0.05) -> dict:
    """Same-day moves on the worst days for SPY (share ``q``, 5% on the page): top three against bottom three by the gap of the previous
    month-end (the one place the two groups are compared), and each currency alone."""
    stock = spy()
    ret = returns().reindex(stock.index)
    m = month_end_gaps()
    cut = stock.quantile(q)
    days = stock[stock <= cut].index
    rows = []
    for d in days:
        before = m[m.index.to_period("M") < d.to_period("M")]
        if before.empty:
            continue
        order = before.iloc[-1].dropna().sort_values()
        rows.append(
            {
                "date": d,
                "spy": stock[d],
                "top": ret.loc[d, order.index[-3:]].mean(),
                "bottom": ret.loc[d, order.index[:3]].mean(),
            }
        )
    t = pd.DataFrame(rows).set_index("date").dropna()
    t.to_csv(DATA / "worst_days.csv")
    mid = stock.index[len(stock.index) // 2]

    def part(x: pd.DataFrame) -> dict:
        return {
            "days": int(len(x)),
            "spy": float(x.spy.mean()),
            "top": float(x.top.mean()),
            "bottom": float(x.bottom.mean()),
            "share_top_below": float((x.top < x.bottom).mean()),
        }

    vol = stock.rolling(21).std().shift(1)
    stress = vol > vol.quantile(0.8)
    calm = vol.notna() & ~stress
    per = {
        r: {
            "mean_worst_days": float(ret.loc[days, r].mean()),
            "share_up_worst_days": float((ret.loc[days, r].dropna() > 0).mean()),
            "corr_all": float(ret[r].corr(stock)),
            "corr_calm": float(ret.loc[calm, r].corr(stock[calm])),
            "corr_stress": float(ret.loc[stress, r].corr(stock[stress])),
        }
        for r in ROOTS
    }
    out = {
        "cut": float(cut),
        "middle_date": str(mid.date()),
        "all": part(t),
        "first_half": part(t[t.index < mid]),
        "second_half": part(t[t.index >= mid]),
        "per_currency": per,
    }
    out["holds"] = bool(
        all(out[h]["top"] < out[h]["bottom"] for h in ("first_half", "second_half"))
    )
    return out


def squeezes() -> dict:
    ret, stock = returns(), spy()
    out, frames = {}, []
    for key, (a, b) in SQUEEZES.items():
        x = ret.loc[a:b].dropna(how="all")
        x = x.assign(SPY=stock.reindex(x.index))
        x.iloc[0] = 0.0
        level = (1 + x.fillna(0.0)).cumprod() * 100
        frames.append(level.assign(window=key))
        out[key] = {
            "first": str(x.index[0].date()),
            "last": str(x.index[-1].date()),
        }
        out[key] |= {
            c: {
                "end": float(level[c].iloc[-1] - 100),
                "low": float(level[c].min() - 100),
                "high": float(level[c].max() - 100),
            }
            for c in [*ROOTS, "SPY"]
        }
    pd.concat(frames).to_csv(DATA / "squeezes.csv")
    return out


def split() -> dict:
    """Each currency alone: gap received, exchange-rate move (the rest, curve changes included), total; % a year."""
    ret, g = returns(), gaps()
    out = {}
    for name, (a, b) in {
        "train": (START, TRAIN_END),
        "later": ("2022-01-01", END),
    }.items():
        rows = {}
        for r in ROOTS:
            x = ret[r].loc[a:b].dropna()
            carry = (
                g[r].reindex(x.index.union(g.index)).ffill().shift(1).reindex(x.index)
            )
            gap_days = x.index.to_series().diff().dt.days.fillna(1)
            years = (x.index[-1] - x.index[0]).days / 365.25
            total = float(np.log1p(x).sum() / years)
            received = float((carry * gap_days / 365).sum() / years)
            rows[r] = {"received": received, "move": total - received, "total": total}
        out[name] = rows
    return out


def persistence() -> dict:
    m = month_end_gaps()
    m.index = m.index.to_period("M")
    ranks = m.rank(axis=1)
    daily = returns()
    monthly = (1 + daily).groupby(daily.index.to_period("M")).prod(min_count=1) - 1
    mom = (1 + monthly).rolling(11).apply(np.prod, raw=True).shift(
        1
    ) - 1  # months t-11 .. t-1
    out = {"rank_autocorrelation": {}}
    for k in (1, 3, 6, 12):
        out["rank_autocorrelation"][str(k)] = float(
            ranks.corrwith(ranks.shift(k), axis=1).mean()
        )
    with_mom = ranks.corrwith(mom.rank(axis=1).where(mom.notna()), axis=1).dropna()
    with_mom.to_csv(DATA / "rank_vs_momentum.csv")
    out["momentum_rank_correlation"] = float(with_mom.mean())
    out["momentum_months"] = int(len(with_mom))
    out["momentum_share_positive"] = float((with_mom > 0).mean())
    top = ranks >= 6
    out["share_top3"] = top.mean().to_dict()
    out["share_bottom3"] = (ranks <= 3).mean().to_dict()
    changes = (top.astype(int).diff() == 1).sum().sum()
    out["new_in_top3_per_year"] = float(changes / (len(ranks) / 12))
    ranks.to_csv(DATA / "ranks.csv")
    return out


def macro() -> dict:
    raw = fred("DGS2", "DFF", "CPIAUCSL")
    month = raw.groupby(raw.index.to_period("M")).mean()
    month["inflation"] = month.CPIAUCSL.pct_change(12) * 100
    gap = pd.read_csv(DATA / "link_a_monthly.csv", index_col=0, parse_dates=True).gap
    month["gap"] = pd.Series(gap.values * 100, index=gap.index.to_period("M"))
    month = month.loc["2010-06":"2025-09"]
    month[["DGS2", "DFF", "inflation", "gap"]].to_csv(DATA / "macro.csv")
    phases = []
    for a, b, kind in FED:
        x = month.loc[a:b]
        moved = float(x.DFF.iloc[-1] - x.DFF.iloc[0])
        assert (moved > 0) == (kind == "加息"), (a, b, moved)
        phases.append(
            {
                "from": a,
                "to": b,
                "kind": kind,
                "dff_change": moved,
                "median_gap": float(x.gap.median()),
            }
        )
    flat = month.drop(
        month.index[
            [
                any(pd.Period(a, "M") <= p <= pd.Period(b, "M") for a, b, _ in FED)
                for p in month.index
            ]
        ]
    )
    return {
        "phases": phases,
        "median_gap_outside": float(flat.gap.median()),
        "corr_gap_dgs2": float(month.gap.corr(month.DGS2)),
        "corr_gap_dgs2_changes": float(month.gap.diff().corr(month.DGS2.diff())),
        "corr_gap_inflation": float(month.gap.corr(month.inflation)),
        "recession_median_gap": float(month.loc["2020-02":"2020-04"].gap.median()),
    }


def run(stage: str) -> dict:
    DATA.mkdir(exist_ok=True)
    path = DATA / "results.json"
    res = json.loads(path.read_text()) if path.exists() else {}
    month_end_gaps().to_csv(DATA / "gap_month_end.csv")
    res.pop("missing_month_ends", None)
    res["filled_month_ends"] = filled_month_ends()
    res["link_a"] = link_a()
    res["rates_check"] = check_rates()
    if stage == "all":
        for key, fn in (
            ("link_b", link_b),
            ("distribution", distribution),
            ("link_c", link_c),
            ("squeezes", squeezes),
            ("split", split),
            ("persistence", persistence),
            ("macro", macro),
        ):
            res[key] = fn()
    path.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    return res


if __name__ == "__main__":
    out = run(sys.argv[1] if len(sys.argv) > 1 else "a")
    print(
        json.dumps(
            {k: v for k, v in out.items() if k not in ("link_a", "distribution")},
            indent=None,
            ensure_ascii=False,
            default=float,
        )[:200]
    )
