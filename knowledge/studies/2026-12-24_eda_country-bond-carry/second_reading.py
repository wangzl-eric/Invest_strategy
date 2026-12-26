"""IDEA-098: second reading of the one look (ledger 112), from the raw parquet files with separate code. Not a new look.

2026-12-24, goal G288, second reader. Part 1 recomputes every line section 4a declares and stops if one differs from p7_detail.json.
Part 2 (post hoc) splits the months already counted: how much of the rank correlation is the carry itself, how much a fixed average
place, how much came in years of rising yields. Same rule, same months, nothing after 2021-12, nothing written to the ledger.

    PYTHONPATH=. python knowledge/studies/2026-12-24_eda_country-bond-carry/second_reading.py     # writes second_reading.json
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from core.paths import shared_path

HERE = Path(__file__).resolve().parent
OUT = HERE / "second_reading.json"
LAKE = Path(shared_path("data_lake/clean/fred/macro/global/native"))
SEVEN = ["AU", "CA", "DE", "FR", "GB", "SE", "US"]
STOCKS = ["AU", "CA", "CH", "DE", "FR", "GB", "JP", "SE"]
MONTHS = pd.period_range("1986-12", "2021-12", freq="M")


def raw(series: str, daily: bool = False, start: str = "1980-01-01") -> pd.Series:
    d = pd.read_parquet(LAKE / f"series_id={series}" / "part-000.parquet")
    x = pd.Series(d["value"].to_numpy(float), pd.DatetimeIndex(d["date"])).dropna()
    x = x[(x.index >= start) & (x.index <= "2021-12-31")]
    month = x.index.to_period("M")
    return x.groupby(month).mean() if daily else x.set_axis(month)


def load() -> tuple:
    y = {c: raw(f"IRLTLT01{c}M156N") for c in SEVEN if c != "US"}
    s = {c: raw(f"IR3TIB01{c}M156N") for c in SEVEN if c != "US"}
    y["US"] = raw("DGS10", True, "1993-01-01")
    bill = raw("DTB3", True, "1993-01-01") / 100
    s["US"] = 100 * 365 * bill / (360 - 91 * bill)
    px = pd.DataFrame({c: raw(f"SPASTT01{c}M661N") for c in STOCKS})
    stock = 100 * px.pct_change(fill_method=None).mean(axis=1)
    y, s = (pd.DataFrame(v).reindex(MONTHS) for v in (y, s))
    return y, y - s, stock


def duration(y: float) -> float:
    return (1 - (1 + y / 200) ** -20) / (y / 100)


def nw(x, lags: int = 1) -> float:
    """t-value of a mean, Bartlett weights."""
    x = np.asarray(x, float)
    u, n = x - x.mean(), len(x)
    v = u @ u / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (u[k:] @ u[:-k]) / n
    return float(x.mean() / math.sqrt(v / n))


def run(y: pd.DataFrame, slope: pd.DataFrame, cols: list, least: int) -> pd.DataFrame:
    """One row per month of return: ranks by the slope two months before, enters at last month's average yield."""
    out = []
    for m, e, r in zip(MONTHS[:-2], MONTHS[1:-1], MONTHS[2:]):
        d = pd.DataFrame(
            [
                (c, slope.at[m, c], slope.at[e, c] / 12 / duration(y.at[e, c]), y.at[e, c] - y.at[r, c])
                for c in cols
            ],
            columns=["c", "score", "carry", "yield"],
        ).set_index("c").dropna()  # fmt: skip
        if len(d) < least:
            continue
        q = d["carry"] + d["yield"]
        order = d["score"].sort_values(kind="stable").index
        w = pd.Series(0.0, d.index)
        w[order[-2:]] += 0.5
        w[order[:2]] -= 0.5
        rk = d["score"].rank() - (len(d) + 1) / 2
        scale = math.sqrt((rk**2).sum() * ((q - q.mean()) ** 2).sum())
        part = (w * (q - q.mean()))[w != 0]
        row = {"month": r, "ic": rk.corr(q.rank()), "ic_yield": rk.corr(d["yield"].rank()),
               "total": w @ q, "carry": w @ d["carry"], "yield": w @ d["yield"],
               "lin": rk @ q / scale, "lin_carry": rk @ d["carry"] / scale, "lin_yield": rk @ d["yield"] / scale,
               "top": order[-1], "us": "US" in d.index, "level": d["yield"].mean(), "loser": part.idxmin()}  # fmt: skip
        row.update({f"w_{c}": w[c] for c in d.index})
        row.update({f"q_{c}": q[c] - q.mean() for c in d.index})
        out.append(row)
    return pd.DataFrame(out).set_index("month")


def part1(a: pd.DataFrame, drop: dict, stock: pd.Series) -> float:
    """Every declared line against the record. Returns the largest difference."""
    rec = json.loads((HERE / "p7_detail.json").read_text())
    yr = a.index.year
    pairs = [(a, rec["all_seven"]), (a[~yr.isin([2011, 2012])], rec["without_2011_12"])]
    pairs += [(drop[c], rec["without"][c]) for c in SEVEN]
    for k, v in rec["by_decade"].items():
        lo, hi = map(int, k.split("-"))
        pairs.append((a[(yr >= lo) & (yr <= hi)], v))
    p = rec["by_us_place"]
    pairs += [(a[a.top == "US"], p["us_steepest"]), (a[a.us & (a.top != "US")], p["us_present_not_steepest"]), (a[~a.us], p["before_the_us"])]  # fmt: skip
    diff = []
    for f, v in pairs:
        diff += [f.ic.mean() - v["ic"], nw(f.ic) - v["t"], len(f) - v["n"], 12 * f.total.mean() - v["money_year"]]  # fmt: skip
    diff += [a.ic_yield.mean() - rec["score_on_yield_change_alone"]["ic"]]
    for f, m in ((a, rec["money"]), (drop["US"], rec["money_without_us"])):
        vol = f.total.std() * math.sqrt(12)
        diff += [12 * f.carry.mean() - m["carry_year"], 12 * f["yield"].mean() - m["yield_year"], vol - m["vol_year"], 12 * f.total.mean() / vol - m["sharpe"]]  # fmt: skip
    path = a.total.cumsum()
    st = stock.reindex(a.index)
    m = rec["money"]
    diff += [(path - path.cummax().clip(lower=0)).min() - m["largest_fall"]]
    diff += [a.total[st <= st.quantile(0.1)].mean() - m["mean_month_in_worst_tenth_of_stocks"]]  # fmt: skip
    worst = a.nsmallest(5, "total")
    same = [(str(i), r.loser) for i, r in worst.iterrows()] == [(v["month"], v["country"]) for v in m["five_worst"]]  # fmt: skip
    big = max(abs(x) for x in diff)
    if big > 1e-4 or not same:
        raise SystemExit(f"differs from the record: {big}, worst months equal: {same}")
    return big


def part2(a: pd.DataFrame, six: pd.DataFrame) -> dict:
    n, yr = len(a), a.index.year

    def year(x):
        return {"mean": 12 * x.mean(), "error": 12 * abs(x.mean() / nw(x, 3)), "t": nw(x, 3)}  # fmt: skip

    fixed = {}
    for c in SEVEN:
        w, q = a[f"w_{c}"].dropna(), a[f"q_{c}"].dropna()
        fixed[c] = {"all": 12 * (w * q).sum() / n, "fixed": 12 * w.mean() * q.sum() / n}
    up = -a.level.groupby(yr).sum()
    rising = yr.isin(up[up > 0].index)
    both = a.us & (a.w_US > 0) & (a.w_AU < 0)

    def group(f):
        return {"months": len(f), "ic": f.ic.mean(), "t": nw(f.ic), "money": 12 * f.total.mean(), "carry": 12 * f.carry.mean(), "yield": 12 * f["yield"].mean()}  # fmt: skip

    return {
        "rank_against_return_split": {k: {"total": f.lin.mean(), "carry": f.lin_carry.mean(), "yield": f.lin_yield.mean(), "t_yield": nw(f.lin_yield)} for k, f in (("seven", a), ("without_us", six))},
        "money_year": {k: year(a[k]) for k in ("total", "carry", "yield")},
        "money_t_against_full_give_back": nw(a.total, 3),
        "t_of_rank_correlation_by_lags": {k: nw(a.ic, k) for k in (1, 3, 6, 12, 24)},
        "last_nine_years": year(a.total[yr >= 2013]),
        "by_country": fixed,
        "fixed_place": sum(v["fixed"] for v in fixed.values()),
        "changing_place": sum(v["all"] - v["fixed"] for v in fixed.values()),
        "us_long_au_short": {"months": int(both.sum()), "of_months_with_us": int(a.us.sum()), "share_of_gain": a.total[both].sum() / a.total[a.us].sum(), "ic": a.ic[both].mean(), "ic_other_us_months": a.ic[a.us & ~both].mean()},
        "years_yields_rose": {"years": [int(k) for k in up[up > 0].index], **group(a[rising])},
        "years_yields_fell": {"count": int((up <= 0).sum()), **group(a[~rising])},
        "months_yields_rose": group(a[a.level < 0]),
        "months_yields_fell": group(a[a.level >= 0]),
    }  # fmt: skip


def tidy(x):
    if isinstance(x, dict):
        return {str(k): tidy(v) for k, v in x.items()}
    return round(float(x), 4) if isinstance(x, (float, np.floating)) else x


def main() -> None:
    y, slope, stock = load()
    a = run(y, slope, SEVEN, 6)
    drop = {c: run(y, slope, [k for k in SEVEN if k != c], 5) for c in SEVEN}
    big = part1(a, drop, stock)
    out = {"largest_difference_from_the_record": float(f"{big:.1e}"), **tidy(part2(a, drop["US"]))}  # fmt: skip
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
