# flake8: noqa: E402
"""G249 (2026-12-22, spark of the research lead's plan): which premia are thinning? Descriptive, no counted look.

Reads only the lake and the saved stages; computes the panels; writes results to data/ (git-ignored) and prints the public numbers.
Units: monthly returns are in decimal in the Ken French files (0.01 = 1%); everything printed is % per year unless it says otherwise.
Returns of the stock factors are before trading costs and before short fees.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DATA = HERE / "data"
from core.paths import shared_root  # noqa: E402
from knowledge.shared.eda import (  # noqa: E402  (its readers refuse dates before 1993)
    explore_nb as nb,
)

SHARED = Path(shared_root())  # the folder that holds data/ and data_lake/
LAKE = Path(os.environ.get("DATA_LAKE_ROOT", SHARED / "data_lake"))
END = "2025-09-30"  # descriptive data stop
RECENT = ("2017-01", "2025-09")  # window (d)
CRISES = [
    ("2007-06", "2010-12"),
    ("2020-02", "2020-04"),
]  # rule of the plan, monthly resolution

# first paper per premium: sample as the paper states it (verified on the paper's page, see README), publication month
# name: (series, ken french table, paper, sample start, sample end, publication)
PAPERS = {
    "SMB": (
        "ff3_monthly",
        "Banz (1981), Journal of Financial Economics",
        "1936-01",
        "1975-12",
        "1981-03",
    ),
    "HML": (
        "ff3_monthly",
        "Fama and French (1992), Journal of Finance",
        "1963-07",
        "1990-12",
        "1992-06",
    ),
    "Mom": (
        "mom_monthly",
        "Jegadeesh and Titman (1993), Journal of Finance",
        "1965-01",
        "1989-12",
        "1993-03",
    ),
    "RMW": (
        "ff5_monthly",
        "Novy-Marx (2013), Journal of Financial Economics",
        "1963-07",
        "2010-12",
        "2013-04",
    ),
    "CMA": (
        "ff5_monthly",
        "Cooper, Gulen and Schill (2008), Journal of Finance",
        "1968-07",
        "2003-12",
        "2008-08",
    ),
}
MIN_N = 24  # months: a window shorter than this is starred
NEAR_ZERO = 0.5  # % per year: a t value of a mean this small is starred


def kf(
    series: list[str], table: str, start: str = "1926-01", end: str = END
) -> pd.DataFrame:
    """Monthly Ken French series, decimals, indexed by month. Mkt-RF and RF before 1993 are reserved and are never read."""
    assert (
        not (set(series) & {"Mkt-RF", "RF"}) or start >= "1993-01"
    ), "RES-001/002: Mkt-RF, RF before 1993"
    root = LAKE / "clean/ken_french/factors/us/native" / f"table={table}"
    names = ",".join(f"'{s}'" for s in series)
    lo = pd.Period(
        start, "M"
    ).start_time.date()  # the filter is in the query: earlier rows are never loaded
    hi = pd.Period(end[:7], "M").end_time.date()
    q = (
        f"select date, series, value from read_parquet('{root}/*.parquet') "
        f"where series in ({names}) and date >= '{lo}' and date <= '{hi}'"
    )
    df = duckdb.connect().execute(q).df()
    df["m"] = pd.to_datetime(df["date"]).dt.to_period("M")
    return (
        df.pivot(index="m", columns="series", values="value").sort_index().loc[start:]
    )


def factors() -> pd.DataFrame:
    f3 = kf(["SMB", "HML"], "ff3_monthly")
    f5 = kf(["RMW", "CMA"], "ff5_monthly")
    mo = kf(["Mom"], "mom_monthly")
    return pd.concat([f3, mo, f5], axis=1)[["SMB", "HML", "Mom", "RMW", "CMA"]]


def stats(x: pd.Series) -> dict:
    """Mean and volatility in % per year, Sharpe (the factors are long-short: no cash), t of the mean, months."""
    x = x.dropna()
    n = len(x)
    if n < 3:
        return dict(n=n, mean=np.nan, vol=np.nan, sharpe=np.nan, t=np.nan, se=np.nan)
    mu, sd = x.mean(), x.std(ddof=1)
    se = sd / np.sqrt(n)
    return dict(
        n=n,
        mean=100 * 12 * mu,
        vol=100 * np.sqrt(12) * sd,
        sharpe=np.sqrt(12) * mu / sd,
        t=mu / se,
        se=100 * 12 * se,
    )


def nw_se(x: pd.Series, lags: int = 12) -> float:
    """Standard error of the mean, % per year, when a month may be related to the ``lags`` months before it (Newey-West)."""
    e = (x - x.mean()).to_numpy()
    n = len(e)
    v = e @ e / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return 1200 * np.sqrt(v / n)


def windows(name: str) -> dict[str, tuple[str, str]]:
    _, _, s0, s1, pub = PAPERS[name]
    nxt = lambda p: str(pd.Period(p, "M") + 1)  # noqa: E731
    return {
        "a": (s0, s1),
        "b": (nxt(s1), pub),
        "c": (nxt(pub), "2016-12"),
        "d": RECENT,
    }


def crisis_free(x: pd.Series) -> pd.Series:
    keep = pd.Series(True, index=x.index)
    for a, b in CRISES:
        keep &= ~((x.index >= pd.Period(a, "M")) & (x.index <= pd.Period(b, "M")))
    return x[keep]


def best_year(x: pd.Series) -> tuple[pd.Series, str]:
    """The window without its best 12 consecutive months (its largest episode)."""
    r = x.rolling(12).sum()
    end = r.idxmax()
    start = end - 11
    return x[(x.index < start) | (x.index > end)], f"{start}..{end}"


def table(fac: pd.DataFrame) -> list[dict]:
    rows = []
    for name in PAPERS:
        x = fac[name].dropna()
        w = windows(name)
        row = dict(
            premium=name,
            paper=PAPERS[name][1],
            sample=f"{PAPERS[name][2]}..{PAPERS[name][3]}",
            published=PAPERS[name][4],
        )
        for k, (a, b) in w.items():
            s = stats(x.loc[a:b])
            s["window"] = f"{a}..{b}"
            s["star_n"] = s["n"] < MIN_N
            s["star_t"] = abs(s["mean"]) < NEAR_ZERO if s["n"] >= 3 else True
            row[k] = s
        da, dd = row["a"], row["d"]
        diff = dd["mean"] - da["mean"]
        se = float(np.hypot(da["se"], dd["se"]))
        xa = x.loc[w["a"][0] : w["a"][1]]
        xa2, ep = best_year(xa)
        xd2 = crisis_free(x.loc[w["d"][0] : w["d"][1]])
        d2 = 100 * 12 * xd2.mean() - 100 * 12 * xa2.mean()
        se2 = float(np.hypot(stats(xa2)["se"], stats(xd2)["se"]))
        row["change"] = dict(
            diff=diff,
            se=se,
            t=diff / se,
            without=dict(
                diff=d2,
                se=se2,
                t=d2 / se2,
                dropped_a=ep,
                dropped_d=[f"{a}..{b}" for a, b in CRISES],
            ),
        )
        rows.append(row)
    return rows


def change_related(fac: pd.DataFrame, lags: int = 12) -> dict:
    """t of the change (d) minus (a) again, with standard errors that let the months of a year be related."""
    out = {}
    for name in PAPERS:
        x, w = fac[name].dropna(), windows(name)
        a, d = x.loc[w["a"][0] : w["a"][1]], x.loc[w["d"][0] : w["d"][1]]
        gap = 1200 * (d.mean() - a.mean())
        out[name] = gap / np.hypot(nw_se(a, lags), nw_se(d, lags))
    return out


def rolling(fac: pd.DataFrame, years: int = 5) -> pd.DataFrame:
    """Rolling mean in % per year with a band of two standard errors (normal formula, months independent)."""
    n = 12 * years
    out = {}
    for c in fac:
        x = fac[c].dropna()
        mu = x.rolling(n).mean() * 1200
        se = x.rolling(n).std(ddof=1) / np.sqrt(n) * 1200
        out[c] = pd.DataFrame({"mean": mu, "lo": mu - 2 * se, "hi": mu + 2 * se})
    return pd.concat(out, axis=1)


def lose_chance(sharpe: float, years: int = 5) -> float:
    """Chance that a premium with this annual Sharpe shows a negative mean over `years` (normal formula)."""
    from math import erf, sqrt

    z = -sharpe * sqrt(years)
    return 0.5 * (1 + erf(z / sqrt(2)))


# ---------------------------------------------------------------- panels 3 and 4: price, quantity, correlation

ERAS = [
    ("1993-01", "2000-12"),
    ("2001-01", "2009-12"),
    ("2010-01", "2016-12"),
    RECENT,
]  # no first paper opened: calendar
MODULE_ERAS = [
    ("2006-08", "2011-12"),
    ("2012-01", "2016-12"),
    ("2017-01", "2021-12"),
]  # the saved modules end 2021-12
CORR_WINDOWS = {
    "2007-2015": ("2007-01", "2015-12"),
    "2016-2025-09": ("2016-01", "2025-09"),
}
CORR_OUT = [
    ("2008-06", "2009-02"),
    ("2020-02", "2020-04"),
]  # months: the plan's two episodes at monthly resolution
BARS = LAKE / "clean/yfinance/bars/etf_us/1d"
CFTC = LAKE / "clean/official/positions/cftc_cot/native"


def bars_monthly(sym: str) -> pd.Series:
    """Monthly total return of an ETF in decimals, from its daily ret_total (one vendor: yfinance)."""
    d = pd.read_parquet(
        BARS / f"symbol={sym}/part-000.parquet", columns=["session_date", "ret_total"]
    )
    d = d.set_index(pd.to_datetime(d["session_date"]))["ret_total"].loc[:END].dropna()
    return (1 + d).groupby(d.index.to_period("M")).prod() - 1


def excess(sym: str) -> pd.Series:
    rf = kf(["RF"], "ff3_monthly", start="1993-01")["RF"]
    r = bars_monthly(sym)
    return (r - rf.reindex(r.index)).dropna()


def vol_gap() -> pd.Series:
    """VIX at the first session of each month minus the next 21 sessions' SPY volatility, both in volatility points (% a year)."""
    d = pd.read_parquet(
        BARS / "symbol=SPY/part-000.parquet", columns=["session_date", "ret_total"]
    )
    spy = d.set_index(pd.to_datetime(d["session_date"]))["ret_total"].dropna()
    vix = pd.read_parquet(
        LAKE / "clean/fred/macro/global/native/series_id=VIXCLS",
        columns=["date", "value"],
    )
    vix = vix.set_index(pd.to_datetime(vix["date"]))["value"].dropna()
    rv = (
        spy.rolling(21).std(ddof=1).shift(-21) * np.sqrt(252) * 100
    )  # sessions t+1..t+21
    first = spy.index.to_series().groupby(spy.index.to_period("M")).first()
    gap = {}
    for m, day in first.items():
        if (
            m < pd.Period("1993-02", "M")
            or day not in vix.index
            or pd.isna(rv.get(day))
        ):
            continue
        pos = spy.index.get_loc(day)
        if pos + 21 >= len(spy) or spy.index[pos + 21] > pd.Timestamp(END):
            continue
        gap[m] = vix[day] - rv[day]
    return pd.Series(gap, name="vol_gap")


def stats_plain(x: pd.Series) -> dict:
    """For a series that is a price in its own unit (volatility points): mean, standard deviation, standard error, t, months."""
    x = x.dropna()
    n = len(x)
    sd = x.std(ddof=1)
    return dict(
        n=n, mean=x.mean(), sd=sd, se=sd / np.sqrt(n), t=x.mean() / (sd / np.sqrt(n))
    )


def era_stats(x: pd.Series, eras, plain: bool = False) -> list[dict]:
    out = []
    for a, b in eras:
        s = (stats_plain if plain else stats)(x.loc[a:b])
        s["window"] = f"{a}..{b}"
        out.append(s)
    return out


STILL_ERAS = [
    ("2002-08", "2009-12"),
    ("2010-01", "2016-12"),
    RECENT,
    ("2017-01", "2021-12"),
    ("2023-01", "2025-09"),
]


def still(eras=STILL_ERAS, fund: str = "IEF", series: str = "DGS10") -> list[dict]:
    """A Treasury fund's return over cash in two parts: its pay when the yield stood still, and what the yield's own move did.

    Least squares of the month's return on the same month's change of the yield; the constant is the pay at no change. It
    describes the month itself and forecasts nothing. The fund's first month (one session) is left out.
    """
    r = excess(fund).iloc[1:]
    y = nb.monthly(nb.fred(series, end=END))
    move = y.diff()
    out = []
    for a, b in eras:
        e = r.loc[a:b]
        x = move.reindex(e.index)
        sxx = ((x - x.mean()) ** 2).sum()
        slope = ((x - x.mean()) * (e - e.mean())).sum() / sxx
        pay = e.mean() - slope * x.mean()
        s = np.sqrt(((e - pay - slope * x) ** 2).sum() / (len(e) - 2))
        out.append(
            dict(
                window=f"{a}..{b}",
                n=len(e),
                slope=100 * slope,  # % for one point of yield
                still=1200 * pay,
                still_se=1200 * s * np.sqrt(1 / len(e) + x.mean() ** 2 / sxx),
                moves=1200 * slope * x.mean(),
                total=1200 * e.mean(),
                yield_start=y[e.index[0] - 1],
                yield_end=y[e.index[-1]],
            )
        )
    return out


def one_year(fac: pd.DataFrame, since: str = "2017-01", months: int = 12) -> dict:
    """How much of a factor's mean since a date is one year: its worst and best run of months, and the mean without them."""
    out = {}
    for name in fac:
        d = fac[name].dropna().loc[since:]
        run = d.rolling(months).sum()
        i, j = (
            run.to_numpy()[months - 1 :].argmin(),
            run.to_numpy()[months - 1 :].argmax(),
        )
        worst, best = d.index[i : i + months], d.index[j : j + months]
        out[name] = dict(
            mean=1200 * d.mean(),
            worst_end=str(worst[-1]),
            worst_sum=100 * d[worst].sum(),
            best_end=str(best[-1]),
            best_sum=100 * d[best].sum(),
            without_worst=1200 * d.drop(worst).mean(),
            without_both=1200 * d.drop(worst.union(best)).mean(),
        )
    return out


def modules() -> pd.DataFrame:
    f = (
        REPO
        / "knowledge/studies/2026-12-16_eda_signal-decomposition/results/daily.csv.gz"
    )
    return pd.read_csv(f, index_col=0, parse_dates=True)[
        ["EQ", "TERM", "TIPS", "CREDIT", "COMMOD", "GOLD"]
    ]


def module_monthly() -> pd.DataFrame:
    d = modules()
    return (1 + d).groupby(
        d.index.to_period("M")
    ).prod() - 1  # daily excess returns of cash, compounded to months


def cftc(table: str, code: str, cols: dict[str, str]) -> pd.DataFrame:
    """Weekly positions of one contract (Tuesday), as % of open interest; the code is stable across the name changes."""
    sel = ", ".join(f"{v} as {k}" for k, v in cols.items())
    q = (
        f"select report_date as d, open_interest_all as oi, {sel} from read_parquet('{CFTC}/table={table}/**/*.parquet') "
        f"where cftc_contract_market_code = '{code}' and report_date <= '{END}' order by 1"
    )
    df = duckdb.connect().execute(q).df()
    df["d"] = pd.to_datetime(df["d"])
    return df.set_index("d")


def quantity_by_year() -> dict:
    fin = {
        "lev_long": "lev_money_positions_long_all",
        "lev_short": "lev_money_positions_short_all",
        "am_long": "asset_mgr_positions_long_all",
        "am_short": "asset_mgr_positions_short_all",
    }
    dis = {
        "mm_long": "m_money_positions_long_all",
        "mm_short": "m_money_positions_short_all",
    }
    out = {}
    for name, table, code, cols in [
        ("VIX futures", "financial", "1170E1", fin),
        ("10-year note futures", "financial", "043602", fin),
        ("gold futures", "disaggregated", "088691", dis),
        ("crude oil futures (NYMEX)", "disaggregated", "067651", dis),
        ("copper futures", "disaggregated", "085692", dis),
    ]:
        df = cftc(table, code, cols)
        res = pd.DataFrame({"open_interest_contracts": df["oi"]})
        for c in cols:
            res[f"{c}_pct_oi"] = 100 * df[c] / df["oi"]
        out[name] = res.groupby(res.index.year).mean()
    return out


def panel3(fac_gap: pd.Series) -> dict:
    qty = quantity_by_year()
    gap_year = fac_gap.groupby(fac_gap.index.year).mean()
    mod = module_monthly()
    mod_year = 100 * mod.groupby(mod.index.year).apply(lambda g: (1 + g).prod() - 1)
    spy = 100 * excess("SPY")
    spy_year = spy.groupby(spy.index.year).sum()
    return dict(
        vol_gap_by_year_points=gap_year.round(2).to_dict(),
        module_return_by_year_pct={
            k: v.round(2).to_dict() for k, v in mod_year.items()
        },
        quantity_by_year={k: v.round(2).to_dict() for k, v in qty.items()},
        spy_excess_sum_by_year_pct=spy_year.round(2).to_dict(),
    )


def corr_panel(fac: pd.DataFrame, gap: pd.Series) -> dict:
    """Pairwise correlation of monthly premia (decimals; the gap in volatility points), two periods, with and without the crises."""
    x = pd.concat(
        [
            fac,
            excess("SPY").rename("SPY"),
            excess("IEF").rename("IEF"),
            gap.rename("vol_gap"),
        ],
        axis=1,
    )
    out = {}
    for name, (a, b) in CORR_WINDOWS.items():
        w = x.loc[a:b]
        for tag, d in (
            ("all months", w),
            (
                "without 2008-06..2009-02 and 2020-02..04",
                w.drop(
                    w.index[
                        [
                            any(
                                pd.Period(p, "M") <= m <= pd.Period(q, "M")
                                for p, q in CORR_OUT
                            )
                            for m in w.index
                        ]
                    ]
                ),
            ),
        ):
            c = d.corr()
            iu = np.triu_indices(len(c), 1)
            out[f"{name} | {tag}"] = dict(
                corr=c.round(2).to_dict(),
                mean_pairwise=float(np.nanmean(c.values[iu])),
                months=int(d.dropna(how="all").shape[0]),
            )
    return out


# ---------------------------------------------------------------- panel 5: our recorded books after costs

RUNS = SHARED / "data/signal_runs"
BOOKS = {  # saved screen runs (nothing re-run): signal folder -> card
    "auction_cycle_ts_idea074_rs3": "IDEA-074 auction cycle",
    "duration_carry_ts_idea049": "IDEA-049 duration carry (time series)",
    "duration_carry_xs_idea049": "IDEA-049 duration carry (cross-section)",
    "rebalance_flow_6040_idea006": "IDEA-006 rebalancing",
    "seasonality_xs_idea056": "IDEA-056 seasonality",
    "bab_equity_xs_idea008": "IDEA-008 low beta",
    "lt_reversal_country_idea062": "IDEA-062 long-term reversal",
    "tsmom_12_1_track_a": "trend book: 12-1 time-series momentum",
    "ewmac_multi_track_a": "trend book: multi-speed EWMA crossover",
    "breakout_multi_track_a": "trend book: multi-speed breakout",
    "commodity_carry_xs_idea053": "IDEA-053 commodity carry",
    "policy_path_zq_idea050": "IDEA-050 policy path",
}
LOCAL = {
    "commodity_carry_xs_idea053",
    "policy_path_zq_idea050",
}  # CME-derived: page and data/ only, never a committed file
BOOK_ERAS = [("1990-01", "2009-12"), ("2010-01", "2016-12"), RECENT]


def book_returns(name: str) -> pd.DataFrame:
    run = sorted(RUNS.glob(f"{name}/*/stages/05_portfolio/portfolio_signal.parquet"))[0]
    d = pd.read_parquet(run)[["gross", "net"]]
    d.index = pd.to_datetime(d.index)
    return d.loc[:END]


def book_stats(x: pd.Series) -> dict:
    """Daily returns of the book per unit of gross exposure, as saved: mean in % per year, volatility in % per year, Sharpe, t."""
    x = x.dropna()
    n = len(x)
    if n < 60:
        return dict(n=n)
    mu, sd = x.mean(), x.std(ddof=1)
    return dict(
        n=n,
        mean=100 * 252 * mu,
        vol=100 * np.sqrt(252) * sd,
        sharpe=np.sqrt(252) * mu / sd,
        t=mu / (sd / np.sqrt(n)),
    )


def panel5() -> dict:
    out = {}
    for name, card in BOOKS.items():
        r = book_returns(name)
        rows = []
        mid = r.index[len(r) // 2]
        spans = [(a, b) for a, b in BOOK_ERAS] + [
            (str(r.index[0].to_period("M")), str(mid.to_period("M"))),
            (
                str((mid + pd.Timedelta(days=1)).to_period("M")),
                str(r.index[-1].to_period("M")),
            ),
        ]
        labels = [
            "up to 2009-12",
            "2010-2016",
            "2017-01 to 2025-09",
            "first half of the record",
            "second half of the record",
        ]
        for lab, (a, b) in zip(labels, spans):
            w = r.loc[a:b]
            g, nn = book_stats(w["gross"]), book_stats(w["net"])
            rows.append(
                dict(
                    window=lab,
                    span=f"{a}..{b}",
                    gross=g,
                    net=nn,
                    cost_pct_per_year=(g.get("mean", np.nan) - nn.get("mean", np.nan)),
                )
            )
        out[name] = dict(
            card=card,
            local=name in LOCAL,
            record=f"{r.index[0].date()}..{r.index[-1].date()}",
            rows=rows,
        )
    return out


# ---------------------------------------------------------------- the second method on the key numbers


def second_method(fac: pd.DataFrame) -> dict:
    """Change (a) to (d) as the slope of a regression on a window dummy (numpy least squares), the Welch standard error from
    the two samples, and the five-year rolling mean as a convolution: each must equal the first method.
    """
    res = {}
    for name in PAPERS:
        w = windows(name)
        x = fac[name].dropna()
        ya, yd = (
            x.loc[w["a"][0] : w["a"][1]].values,
            x.loc[w["d"][0] : w["d"][1]].values,
        )
        y = np.concatenate([ya, yd])
        X = np.column_stack(
            [np.ones(len(y)), np.r_[np.zeros(len(ya)), np.ones(len(yd))]]
        )
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        welch = 1200 * np.sqrt(ya.var(ddof=1) / len(ya) + yd.var(ddof=1) / len(yd))
        first = table(fac)[list(PAPERS).index(name)]["change"]
        roll = 1200 * np.convolve(x.values, np.ones(60) / 60, mode="valid")
        r1 = rolling(fac)[(name, "mean")].dropna().values
        res[name] = dict(
            slope=1200 * beta[1],
            first=first["diff"],
            welch_se=welch,
            first_se=first["se"],
            rolling_gap=float(np.abs(roll - r1).max()),
        )
        assert (
            abs(res[name]["slope"] - first["diff"]) < 1e-8
            and abs(welch - first["se"]) < 1e-8
            and res[name]["rolling_gap"] < 1e-8
        )
    return res


def combine(
    p1: dict,
    p3: dict,
    p4: dict,
    p5: dict,
    sm: dict,
    parts: list,
    year: dict,
    related: dict,
) -> dict:
    """The numbers the page and its checker use, flat keys without dots."""
    p1, p3, p4, p5, sm = (
        json.loads(json.dumps(x, default=float)) for x in (p1, p3, p4, p5, sm)
    )  # string keys, as saved
    out = dict(
        made=str(pd.Timestamp.today().date()),
        unit_check=p1["unit_check_mkt_rf_2020_03"],
        lose5=p1["lose_chance_sharpe_0_4_five_years"],
    )
    out["premia"] = {r["premium"]: r for r in p1["table"]}
    out["gap"] = {str(i): e for i, e in enumerate(p3["assets"]["vol_gap_points"])}
    out["spy"] = {str(i): e for i, e in enumerate(p3["assets"]["SPY_excess"])}
    out["ief"] = {str(i): e for i, e in enumerate(p3["assets"]["IEF_excess"])}
    out["modules"] = {
        k: {str(i): e for i, e in enumerate(v)}
        for k, v in p3["assets"]["modules"].items()
    }
    q = p3["quantity_by_year"]
    out["qty"] = dict(
        vix_oi_2006=q["VIX futures"]["open_interest_contracts"]["2006"],
        vix_oi_2017=q["VIX futures"]["open_interest_contracts"]["2017"],
        vix_oi_2018=q["VIX futures"]["open_interest_contracts"]["2018"],
        vix_oi_2025=q["VIX futures"]["open_interest_contracts"]["2025"],
        vix_levshort_2006=q["VIX futures"]["lev_short_pct_oi"]["2006"],
        vix_levshort_2025=q["VIX futures"]["lev_short_pct_oi"]["2025"],
        tn_amlong_2006=q["10-year note futures"]["am_long_pct_oi"]["2006"],
        tn_amlong_2025=q["10-year note futures"]["am_long_pct_oi"]["2025"],
        tn_levshort_2006=q["10-year note futures"]["lev_short_pct_oi"]["2006"],
        tn_levshort_2025=q["10-year note futures"]["lev_short_pct_oi"]["2025"],
    )
    out["corr"] = {
        k: dict(months=v["months"], mean_pairwise=v["mean_pairwise"])
        for k, v in p4.items()
    }
    out["ief_still"] = {str(i): e for i, e in enumerate(parts)}
    out["one_year"] = year
    out["change_related"] = related
    out["books"] = p5
    halves = {
        k: {r["window"]: r["net"].get("sharpe") for r in v["rows"]}
        for k, v in p5.items()
    }
    early, late = "up to 2009-12", "2017-01 to 2025-09"
    both = [
        k
        for k, h in halves.items()
        if h[early] is not None
        and h[late] is not None
        and h[early] == h[early]
        and h[late] == h[late]
    ]
    low = [k for k in both if halves[k][late] < halves[k][early]]
    fell = [
        k
        for k, h in halves.items()
        if h["second half of the record"] < h["first half of the record"]
    ]
    out["books_summary"] = dict(
        n_books=len(p5),
        n_fell=len(fell),
        n_late_below_early=len(low),
        n_with_both=len(both),
        fell=fell,
        auction_first=halves["auction_cycle_ts_idea074_rs3"][
            "first half of the record"
        ],
        auction_second=halves["auction_cycle_ts_idea074_rs3"][
            "second half of the record"
        ],
        rebalance_first=halves["rebalance_flow_6040_idea006"][
            "first half of the record"
        ],
        rebalance_second=halves["rebalance_flow_6040_idea006"][
            "second half of the record"
        ],
    )
    out["second"] = sm
    return out


def main():
    DATA.mkdir(exist_ok=True)
    fac = factors()
    assert fac.index.max() <= pd.Period("2025-09", "M")
    # the unit check: monthly decimals (a 1993+ Mkt-RF read for the check only, 2020-03 should be near -0.134)
    chk = kf(["Mkt-RF"], "ff3_monthly", start="2020-03", end="2020-03")
    unit = float(chk["Mkt-RF"].iloc[0])
    t = table(fac)
    roll = rolling(fac)
    res = dict(
        unit_check_mkt_rf_2020_03=unit,
        table=t,
        lose_chance_sharpe_0_4_five_years=lose_chance(0.4),
    )
    (DATA / "panel1.json").write_text(json.dumps(res, indent=1, default=float))
    res_p1 = res
    fac.to_csv(DATA / "factors_monthly.csv")
    roll.to_csv(DATA / "rolling_5y.csv")
    print(f"unit check Mkt-RF 2020-03: {unit}")
    for r in t:
        print(
            r["premium"],
            {
                k: (round(r[k]["mean"], 2), r[k]["n"], round(r[k]["t"], 2))
                for k in "abcd"
            },
            "change",
            round(r["change"]["diff"], 2),
            "se",
            round(r["change"]["se"], 2),
        )
    print("chance a Sharpe-0.4 premium loses over 5 years:", round(lose_chance(0.4), 3))
    gap = vol_gap()
    gap.to_csv(DATA / "vol_gap_monthly.csv")
    p3 = panel3(gap)
    p3["assets"] = dict(
        vol_gap_points=era_stats(gap, ERAS, plain=True),
        SPY_excess=era_stats(excess("SPY"), ERAS),
        IEF_excess=era_stats(excess("IEF"), [e for e in ERAS if e[1] >= "2002-08"]),
        modules={
            c: era_stats(module_monthly()[c], MODULE_ERAS) for c in module_monthly()
        },
    )
    (DATA / "panel3.json").write_text(json.dumps(p3, indent=1, default=float))
    p5 = panel5()
    (DATA / "panel5_local.json").write_text(
        json.dumps(p5, indent=1, default=float)
    )  # holds the CME-derived books too: page only
    (DATA / "panel5.json").write_text(
        json.dumps(
            {k: v for k, v in p5.items() if not v["local"]}, indent=1, default=float
        )
    )
    for k, v in p5.items():
        print(
            k,
            v["record"],
            [
                (
                    r["window"][:4],
                    round(r["gross"].get("sharpe", np.nan), 2),
                    round(r["net"].get("sharpe", np.nan), 2),
                )
                for r in v["rows"]
            ],
        )
    ief_year = 100 * excess("IEF").groupby(excess("IEF").index.year).sum()
    ief_year.to_csv(DATA / "ief_year.csv")
    sm = second_method(fac)
    (DATA / "second_method.json").write_text(json.dumps(sm, indent=1, default=float))
    (DATA / "results.json").write_text(
        json.dumps(
            combine(
                res_p1,
                p3,
                corr_panel(fac, gap),
                p5,
                sm,
                still(),
                one_year(fac),
                change_related(fac),
            ),
            indent=1,
            default=float,
        )
    )
    print("second method agrees:", {k: round(v["slope"], 3) for k, v in sm.items()})
    p4 = corr_panel(fac, gap)
    (DATA / "panel4.json").write_text(json.dumps(p4, indent=1, default=float))
    print(
        "vol gap eras",
        [
            (e["window"], round(e["mean"], 2), round(e["t"], 1), e["n"])
            for e in p3["assets"]["vol_gap_points"]
        ],
    )
    print(
        "corr mean pairwise", {k: round(v["mean_pairwise"], 2) for k, v in p4.items()}
    )


if __name__ == "__main__":
    main()
