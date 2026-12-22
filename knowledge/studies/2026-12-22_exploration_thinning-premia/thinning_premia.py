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
LAKE = Path(os.environ.get("DATA_LAKE_ROOT", REPO / "data_lake"))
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


if __name__ == "__main__":
    main()
