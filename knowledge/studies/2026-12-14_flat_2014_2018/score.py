# 2026-12-14: created by researcher base-book-components. Plan: plan.md (committed first).
"""Every number of the page, from ``results/daily.csv.gz``, ``months.csv.gz`` and ``run.json`` only.

    PYTHONPATH=. python <this folder>/score.py          # results/score.json
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
PERIODS = {
    "p1": ("2005-09-01", "2013-12-31"),
    "p2": ("2014-01-01", "2018-12-31"),
    "p3": ("2019-01-01", "2021-12-31"),
    "all": ("2005-09-01", "2021-12-31"),
}
LADDER = ["60/40", "equal", "rp1", "core", "shrunk", "timed", "trend"]
SHORT, LINE, PATHS, BLOCK, SEED = 3, 0.25, 2000, 3, 20261214
TD = 252


def a_year(x: pd.Series | pd.DataFrame, mask=None):
    """Mean a year in points."""
    return (x if mask is None else x[mask]).mean() * TD * 100


def stats(r: pd.Series, rf: pd.Series) -> dict:
    ex, level = r - rf, (1 + r).cumprod()
    month = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    return {
        "excess": float(ex.mean() * TD * 100),
        "vol": float(ex.std() * np.sqrt(TD) * 100),
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(TD)),
        "max_dd": float((level / np.maximum(level.cummax(), 1) - 1).min() * 100),
        "total": float((level.iloc[-1] - 1) * 100),
        "worst_month": float(month.min() * 100),
    }


def blocks(months: int, paths: int = PATHS, seed: int = SEED) -> np.ndarray:
    rng = np.random.default_rng(seed)
    at = rng.integers(0, months, (paths, int(np.ceil(months / BLOCK))))
    return ((at[:, :, None] + np.arange(BLOCK)) % months).reshape(paths, -1)[:, :months]


def monthly(x: pd.DataFrame) -> pd.DataFrame:
    """Sum of daily values in each month, in points (additive, as the split)."""
    return x.groupby(x.index.to_period("M")).sum() * 100


def slope(y: np.ndarray, x: np.ndarray) -> tuple[float, float, float]:
    """(beta, its 95% interval from three-month blocks, months in pairs)."""
    b = np.polyfit(x, y, 1)[0]
    pick = blocks(len(x))
    xx, yy = x[pick], y[pick]
    xd = xx - xx.mean(1, keepdims=True)
    bb = (xd * yy).sum(1) / (xd**2).sum(1)
    return (float(b), *(float(v) for v in np.percentile(bb, [2.5, 97.5])))


def worst_stretch(m: np.ndarray, width: int = 60) -> dict:
    """How often a book with these months shows a five-year Sharpe this low, here and anywhere."""

    def sharpe(x):  # path x month -> rolling Sharpe
        c = np.cumsum(np.pad(x, ((0, 0), (1, 0))), 1)
        c2 = np.cumsum(np.pad(x**2, ((0, 0), (1, 0))), 1)
        mean = (c[:, width:] - c[:, :-width]) / width
        var = (c2[:, width:] - c2[:, :-width]) / width - mean**2
        return mean / np.sqrt(var) * np.sqrt(12)

    own = sharpe(m[None])[0]
    drawn = sharpe(m[blocks(len(m))])
    return {"series": own.tolist(), "drawn": drawn}


def main() -> None:
    f = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    m = pd.read_csv(OUT / "months.csv.gz", index_col="date", parse_dates=True)
    run = json.loads((OUT / "run.json").read_text())
    if f.index.max() > pd.Timestamp(run["clock"]):
        raise SystemExit("a row after the training period")
    rf, sleeves = f["cash"], run["sleeves"]
    cls = {t: s for s, ts in sleeves.items() for t in ts}
    mask = {p: (f.index >= a) & (f.index <= b) for p, (a, b) in PERIODS.items()}
    other = mask["all"] & ~mask["p2"]
    mask["other"] = other
    books = LADDER + ["class20", "SPY"]
    res: dict = {"made_on": run["made_on"], "periods": PERIODS, "line": LINE}

    # 1. curves and the ladder
    res["books"] = {
        p: {b: stats(f.loc[k, b], rf[k]) for b in books}
        for p, k in mask.items()
        if p != "other"
    }
    step = pd.DataFrame(
        {b: f[b] - (f[a] if a else rf) for a, b in zip([None, *LADDER], LADDER)}
    )
    res["ladder"] = {p: a_year(step, k).to_dict() for p, k in mask.items()}
    ms = monthly(step)
    res["ladder_se"] = {
        p: {b: float(ms[b][a:z].std() * 12 / np.sqrt(len(ms[b][a:z]))) for b in LADDER}
        for p, (a, z) in PERIODS.items()
    }
    res["cost"] = {
        p: {b: float(a_year(f["free|" + b] - f[b], k)) for b in LADDER}
        for p, k in mask.items()
    }

    # 2. asset classes and ETFs
    def parts(book):
        cols = {c.split("|")[2]: f[c] for c in f if c.startswith(f"part|{book}|")}
        x = pd.DataFrame(cols).reindex(
            columns=[*cls, "cash_etf", "borrow"], fill_value=0.0
        )
        x["cost"] = f[book] - f["free|" + book]
        return x

    def to_class(x):
        g = x.rename(columns=cls).T.groupby(level=0).sum().T
        return g[[*sleeves, "cash_etf", "borrow", "cost"]]

    res["class"], res["etf"], res["class_year"], res["class_se"] = {}, {}, {}, {}
    for b in ("trend", "shrunk", "core", "equal"):
        x = parts(b)
        g = to_class(x)
        res["class"][b] = {p: a_year(g, k).to_dict() for p, k in mask.items()}
        res["etf"][b] = {p: a_year(x, k).to_dict() for p, k in mask.items()}
        year = g.groupby(g.index.year).sum() * 100
        year["total"] = year.sum(axis=1)
        res["class_year"][b] = {str(y): r.to_dict() for y, r in year.iterrows()}
    active = to_class(parts("timed")) - to_class(parts("shrunk"))
    res["timing_class"] = {p: a_year(active, k).to_dict() for p, k in mask.items()}
    res["year_books"] = {
        str(y): {b: float(((1 + g[b]).prod() - 1) * 100) for b in books}
        for y, g in f.groupby(f.index.year)
    }

    # 3. what each ETF itself earned over cash
    own = f[[f"etf|{t}" for t in cls]].rename(columns=lambda c: c[4:])
    res["etf_own"] = {
        p: {
            t: {
                "excess": float(a_year(own.loc[k, t] - rf[k])),
                "vol": float(own.loc[k, t].std() * np.sqrt(TD) * 100),
                "days": int(own.loc[k, t].notna().sum()),
            }
            for t in cls
        }
        for p, k in mask.items()
    }

    # 4. weights, risk shares, score
    pm = {p: (m.index >= a) & (m.index <= z) for p, (a, z) in PERIODS.items()}
    names = list(cls)

    def w(kind):
        return m[[f"{kind}|{t}" for t in names]].set_axis(names, axis=1)

    core, timed, score = w("core"), w("timed"), w("score")
    res["weight"] = {
        b: {p: (x[k].mean() * 100).to_dict() for p, k in pm.items()}
        for b, x in (("core", core), ("trend", timed))
    }
    res["risk"] = {
        b: {
            p: {s: float(m.loc[k, f"risk|{b}|{s}"].mean() * 100) for s in sleeves}
            for p, k in pm.items()
        }
        for b in ("core", "trend")
    }
    res["score"] = {
        p: {
            t: {
                "mean": float(score.loc[k, t].mean()),
                "out": float((score.loc[k, t].dropna() == 0).mean()),
            }
            for t in names
        }
        for p, k in pm.items()
    }
    res["score_class"] = {
        p: {
            s: float(timed.loc[k, ts].sum().sum() / core.loc[k, ts].sum().sum())
            for s, ts in sleeves.items()
        }
        for p, k in pm.items()
    }
    gross = core.sum(axis=1)
    res["scaling"] = {
        p: {
            "core_gross": float(gross[k].mean()),
            "trend_gross": float(timed.sum(axis=1)[k].mean()),
            "at_gross_cap": float((m.loc[k, "scale"] >= 1.5 - 1e-9).mean()),
            "cut_by_25pct_cap": float(m.loc[k, "cut_by_cap"].mean()),
            "cash": float((1 - timed.sum(axis=1)[k]).mean()),
        }
        for p, k in pm.items()
    }

    # 5. flips and spells
    sp = pd.DataFrame(run["spells"])
    sp["mid"] = (
        pd.to_datetime(sp["from"])
        + (pd.to_datetime(sp["to"]) - pd.to_datetime(sp["from"])) / 2
    )
    sp["class"] = sp["etf"].map(cls)
    years = {p: float(k.sum() / TD) for p, k in mask.items()}
    res["years"] = years
    res["spells"] = {}
    for p, (a, z) in PERIODS.items():
        q = sp[(sp["mid"] >= a) & (sp["mid"] <= z)]
        months = float(core.loc[pm[p]].gt(0).sum().sum()) / 12  # ETF-years
        out = {}
        for name, r in (
            ("whipsaw", q[(q["months"] <= SHORT) & ~q["open"]]),
            ("longer", q[(q["months"] > SHORT) | q["open"]]),
        ):
            out[name] = {
                "n": len(r),
                "a_year": len(r) / years[p],
                "timing_a_year": float(r["timing"].sum() / years[p]),
                "gain": int((r["timing"] > 0).sum()),
                "in": float(r.loc[r["in"], "timing"].sum() / years[p]),
                "out": float(r.loc[~r["in"], "timing"].sum() / years[p]),
            }
        starts = sp[
            (pd.to_datetime(sp["from"]) >= a) & (pd.to_datetime(sp["from"]) <= z)
        ]
        first = sp.groupby("etf")["from"].transform("min")
        starts = starts[starts["from"] != first.reindex(starts.index)]
        out["flips"] = len(starts)
        out["flips_per_etf_year"] = len(starts) / months
        out["flips_class"] = {s: int((starts["class"] == s).sum()) for s in sleeves}
        res["spells"][p] = out

    # 6. is the stretch unusual?
    res["unusual"] = {}
    me = monthly(f[books].sub(rf, axis=0))
    first = me.index.get_loc(pd.Period("2014-01"))
    for b in ("trend", "core", "60/40"):
        q = worst_stretch(me[b].to_numpy())
        seen = q["series"][first]
        res["unusual"][b] = {
            "ends": [str(x) for x in me.index[59:]],
            "series": q["series"],
            "sharpe_2014_2018": seen,
            "lowest_five_years": min(q["series"]),
            "lowest_starts": str(me.index[int(np.argmin(q["series"]))]),
            "fixed_window": float((q["drawn"][:, 0] <= seen).mean()),
            "anywhere": float((q["drawn"].min(1) <= seen).mean()),
        }
    gap = worst_stretch((me["trend"] - me["SPY"]).to_numpy())
    res["unusual"]["trend minus SPY"] = {"sharpe_2014_2018": gap["series"][first]}

    # 7. the four claims
    ex = f["trend"] - rf
    short = float(a_year(ex, other) - a_year(ex, mask["p2"]))
    res["shortfall"] = {
        "other": float(a_year(ex, other)),
        "p2": float(a_year(ex, mask["p2"])),
        "gap": short,
        "by_class": {
            s: res["class"]["trend"]["other"][s] - res["class"]["trend"]["p2"][s]
            for s in res["class"]["trend"]["p2"]
        },
        "by_step": {
            s: res["ladder"]["other"][s] - res["ladder"]["p2"][s] for s in LADDER
        },
    }
    g = to_class(parts("trend"))
    gm, ends = monthly(g), f.groupby(f.index.to_period("M")).last()
    usd = np.log(ends["fred|DTWEXBGS"]).diff() * 100
    y10 = ends["fred|DGS10"].diff()
    macro = {}
    # added after the split was read, so it is described and never counted as a claim
    real = (ends["fred|DGS10"] - ends["fred|T10YIE"]).diff()
    for name, x in (("dollar", usd), ("y10", y10), ("real", real)):
        ok = x.dropna().index
        ok = ok[ok >= pd.Period("2006-02")]
        p2 = (ok >= pd.Period("2014-01")) & (ok <= pd.Period("2018-12"))
        row = {
            "drift_p2": float(x[ok][p2].mean() * 12),
            "drift_other": float(x[ok][~p2].mean() * 12),
            "change": {
                p: float(x[a[:7] : z[:7]].sum()) for p, (a, z) in PERIODS.items()
            },
            "beta": {},
        }
        for s in [*sleeves, "book"]:
            y = (gm[s] if s != "book" else me["trend"]).reindex(ok)
            b = slope(y.to_numpy(), x[ok].to_numpy())
            row["beta"][s] = {
                "beta": b,
                "explains": -b[0] * (row["drift_p2"] - row["drift_other"]),
            }
        if name == "real":  # the funds themselves, percent a month for one point
            own_m = monthly(own.sub(rf, axis=0)).reindex(ok)
            row["funds"] = {
                t: slope(own_m[t].to_numpy(), x[ok].to_numpy())
                for t in ("GLD", "TIP", "IEF")
            }
        macro[name] = row
    res["macro"] = macro
    # error of each gap, and the same split for other windows (the owner's window was picked by eye)
    inside = (gm.index >= pd.Period("2014-01")) & (gm.index <= pd.Period("2018-12"))

    def error(x):
        one, two = x[inside], x[~inside]
        return float(12 * np.sqrt(one.var() / len(one) + two.var() / len(two)))

    res["shortfall"]["error"] = {s: error(gm[s]) for s in sleeves}
    res["shortfall"]["error"]["book"] = error(me["trend"])
    res["windows"] = {}
    for a, z in (
        ("2014-01", "2018-12"),
        ("2013-01", "2016-12"),
        ("2012-03", "2017-02"),
        ("2013-01", "2018-12"),
        ("2014-01", "2016-12"),
    ):
        k = (f.index >= f"{a}-01") & (f.index.to_period("M") <= pd.Period(z))
        rest = ~k
        res["windows"][f"{a} {z}"] = {
            "book": float(a_year(ex, k)),
            "rest": float(a_year(ex, rest)),
            "60/40": float(a_year(f["60/40"] - rf, k)),
            "SPY": float(a_year(f["SPY"] - rf, k)),
            "gap": {s: float(a_year(g[s], rest) - a_year(g[s], k)) for s in g},
        }
    hikes = (f.index >= "2015-12-01") & mask["p2"]
    before = mask["p2"] & ~hikes
    res["hikes"] = {
        "fed_funds": [
            float(f["fred|DFF"][x]) for x in ("2013-12-31", "2015-11-30", "2018-12-31")
        ],
        "y10": [
            float(f["fred|DGS10"][x])
            for x in ("2013-12-31", "2015-11-30", "2018-12-31")
        ],
        "rates_before": float(a_year(g["rates"], before)),
        "rates_hikes": float(a_year(g["rates"], hikes)),
        "core_rates_before": float(a_year(to_class(parts("core"))["rates"], before)),
        "core_rates_hikes": float(a_year(to_class(parts("core"))["rates"], hikes)),
        "book_before": float(a_year(ex, before)),
        "book_hikes": float(a_year(ex, hikes)),
    }
    by = res["shortfall"]["by_class"]
    wh = {p: res["spells"][p]["whipsaw"]["timing_a_year"] for p in ("p1", "p2", "p3")}
    wh_other = (wh["p1"] * years["p1"] + wh["p3"] * years["p3"]) / years["other"]
    d = macro["dollar"]["beta"]["book"]
    res["claims"] = {
        "commodity": {
            "share": by["commodity"] / short,
            "ok": by["commodity"] / short >= LINE,
        },
        "dollar": {
            "share": d["explains"] / short,
            "ok": bool(
                d["beta"][1] * d["beta"][2] > 0 and d["explains"] / short >= LINE
            ),
        },
        "hikes": {
            "share": by["rates"] / short,
            "ok": bool(
                by["rates"] / short >= LINE
                and res["hikes"]["rates_hikes"] < res["hikes"]["rates_before"]
            ),
        },
        "whipsaw": {
            "share": res["shortfall"]["by_step"]["timed"] / short,
            "p2": wh["p2"],
            "other": wh_other,
            "ok": bool(
                res["shortfall"]["by_step"]["timed"] / short >= LINE
                and wh["p2"] < wh_other
            ),
        },
    }
    (OUT / "score.json").write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()
