# 2026-12-15: created by researcher base-book-components (lead goal G136). Plan: plan.md, sections 6 and 7.
"""Short tables after looks 1 to 4: size or sign (d), a stop on day three of a stock fall (b), and two checks of what the
features are made of: the same feature built from the price alone, and the features around the first day of a fall.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/tables.py      # after looks.py

Writes ``results/tables.json``. The price copy and the picture around a fall were added after looks 1 to 4 were read; they
explain a result and decide nothing.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g136_looks", HERE / "looks.py")
lk = importlib.util.module_from_spec(spec)
sys.modules["g136_looks"] = lk
spec.loader.exec_module(lk)
fl = lk.fl
OUT = HERE / "results"
OWN = ["last day", "day before", "days 3 to 5", "volatility jump", "below 63-day high"]
AREAS, ROUND_TRIP = [0.56, 0.60, 0.65, 0.70, 0.75, 0.80, 1.0], 0.10
EXAMPLES = ["2011-08-05", "2017-06-15", "2018-02-05", "2020-02-28"]


# ------------------------------------------------------------------------------------------------ (d) size or sign
def ranks(x: np.ndarray) -> np.ndarray:
    return rankdata(x) - (len(x) + 1) / 2


def left_of(a: np.ndarray, known: np.ndarray) -> np.ndarray:
    """What is left of ``a`` once the columns of ``known`` are taken out by least squares."""
    return a - known @ np.linalg.lstsq(known, a, rcond=None)[0]


def partial(x: np.ndarray, y: np.ndarray, known: np.ndarray) -> float:
    """Rank correlation of x and y once ``known`` (case x column) is taken out of both."""
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(known).all(axis=1)
    if ok.sum() < 30:
        return np.nan
    z = np.column_stack([ranks(k) for k in known[ok].T])
    a, b = left_of(ranks(x[ok]), z), left_of(ranks(y[ok]), z)
    return float(a @ b / np.sqrt((a @ a) * (b @ b)))


def over_groups(one) -> float:
    """Mean over the funds of a group, then over the groups. ``one``: fund -> number."""
    return float(
        np.mean([np.mean([one(c) for c in names]) for names in fl.GROUPS.values()])
    )


def size_or_sign(s, step: int = 20) -> dict:
    """On every session: does a feature go with the direction of the next ten sessions, or with how much they move?"""
    pct = fl.traded_return(s.opens[fl.MAPPED], s.ctx.rf, fl.HOLD).loc[s.window]
    r2 = s.r[fl.MAPPED] ** 2
    size = np.sqrt(r2.rolling(fl.HOLD).mean()).shift(-(fl.HOLD + 1)).loc[s.window]
    past = {
        c: np.column_stack(
            [s.now[c].loc[s.window], np.sqrt(r2[c].rolling(5).mean()).loc[s.window]]
        )
        for c in fl.MAPPED
    }
    res = {}
    for j, f in enumerate(fl.FEATURES):

        def three(k, j=j):
            x = {c: np.roll(s.by_fund[c][:, j], k) for c in fl.MAPPED}
            return [
                over_groups(lambda c: fl.rank_corr(x[c], pct[c].to_numpy())),
                over_groups(lambda c: fl.rank_corr(x[c], size[c].to_numpy())),
                over_groups(lambda c: partial(x[c], size[c].to_numpy(), past[c])),
            ]

        own = np.array(three(0))
        worlds = np.array([three(int(k)) for k in fl.shifts(len(s.window), step)])
        luck = (np.abs(worlds) >= np.abs(own)).mean(axis=0)
        line = np.quantile(np.abs(worlds), 0.95, axis=0)
        res[f] = {
            n: {"corr": own[i], "line_95": line[i], "luck": luck[i]}
            for i, n in enumerate(("sign", "size", "size_left"))
        }
    known = over_groups(lambda c: fl.rank_corr(past[c][:, 0], size[c].to_numpy()))
    lk.record(
        "table (d), size or sign",
        "six features against the next ten sessions on every day: direction, size, size after own past volatility",
        f"{len(s.window)} sessions, 9 funds in 4 groups",
        {
            f: [round(v[k]["corr"], 3) for k in ("sign", "size", "size_left")]
            for f, v in res.items()
        },
    )
    return {
        "features": res,
        "own_63_day_volatility_with_size": known,
        "worlds": len(worlds),
    }


# ------------------------------------------------------------------------------------------------ (b) the stop
def auc_in_years(score: np.ndarray, bad: np.ndarray, year: np.ndarray) -> float:
    """Share of (bad, good) pairs of the same year that the score puts in the right order."""
    won = pairs = 0.0
    for y in np.unique(year):
        a, b = score[(year == y) & bad], score[(year == y) & ~bad]
        if len(a) and len(b):
            rank = rankdata(np.r_[a, b])[: len(a)].sum() - len(a) * (len(a) + 1) / 2
            won, pairs = won + rank, pairs + len(a) * len(b)
    return float(won / pairs)


def fitted(
    x: np.ndarray, bad: np.ndarray, at: np.ndarray, days: pd.DatetimeIndex
) -> tuple[float, float]:
    """(AUC on the years it was fitted on, AUC on the year left out) of a logistic regression."""
    from sklearn.linear_model import LogisticRegression

    year = days[at].year.to_numpy()

    def fit(keep):
        m, sd = x[keep].mean(axis=0), x[keep].std(axis=0)
        model = LogisticRegression(C=1.0).fit((x[keep] - m) / sd, bad[keep])
        return lambda z: model.decision_function((z - m) / sd)

    inside = auc_in_years(fit(np.ones(len(x), bool))(x), bad, year)
    out = np.empty(len(x))
    for y in np.unique(year):
        rows = np.flatnonzero(days.year == y)
        away = (at < rows[0] - fl.PURGE) | (at > rows[-1] + fl.PURGE)
        out[year == y] = fit(away)(x[year == y])
    return inside, auc_in_years(out, bad, year)


def own_terms(s, c) -> np.ndarray:
    """The fund's own last five returns in three pieces, in normal daily deviations; volatility jump; distance from the high."""
    u, high = (
        s.r / s.normal.reindex(columns=s.r.columns),
        s.close / s.close.rolling(63).max() - 1,
    )
    cols = [u, u.shift(1), u.shift(2).rolling(3).sum(), s.jump, high]
    at = s.window[c.at]
    return np.column_stack([[x.at[d, f] for d, f in zip(at, c.fund)] for x in cols])


def what_it_takes(pct: np.ndarray, cost: float = ROUND_TRIP) -> dict:
    """What a stop saves per fall day, in percent, if its reading orders ``AREAS`` of the pairs rightly.

    Arithmetic, not a model: the readings of the days that go on to lose and of the others are two equal bell curves, the
    stop sells above the line that pays best, and a sale costs ``cost`` for the round trip.
    """
    lost = float((pct < 0).mean())
    loss, gain = -pct[pct < 0].mean(), pct[pct >= 0].mean()
    line = np.linspace(-4, 5, 1801)
    res = {}
    for a in AREAS:
        if a == 1:
            right, wrong = np.ones(1), np.zeros(1)
        else:
            right = norm.cdf(np.sqrt(2) * norm.ppf(a) - line)
            wrong = norm.sf(line)
        pays = right * lost * (loss - cost) - wrong * (1 - lost) * (gain + cost)
        i = int(pays.argmax())
        res[f"{a:.2f}"] = {
            "pays": float(max(pays[i], 0)),
            "sold": float(right[i] * lost + wrong[i] * (1 - lost)),
        }
    return {
        "lost": lost,
        "loss": float(loss),
        "gain": float(gain),
        "sell_all": float(-pct.mean() - cost),
        "right_to_wrong": float((1 - lost) * (gain + cost) / (lost * (loss - cost))),
        "areas": res,
    }


def spread_by_luck(falls: float, lost: float) -> float:
    """Standard deviation of the share of rightly ordered pairs when the reading knows nothing, one case a fall."""
    bad = falls * lost
    return float(np.sqrt((falls + 1) / (12 * bad * (falls - bad))))


def area_seen(falls: float, lost: float) -> float:
    """The smallest share of rightly ordered pairs that ``falls`` falls tell from a coin four times in five
    (one-sided 5%)."""
    return 0.5 + float(norm.ppf(0.95) + norm.ppf(0.80)) * spread_by_luck(falls, lost)


def new_years(falls: float, lost: float) -> dict:
    """Chance that one run on the years from 2022 shows a stop that puts 56% or 65% of the pairs in the right order.

    Nothing after 2021 is read: ``falls`` is what the rate of the years before leads one to expect. One-sided at 0.067/4,
    the level of IDEA-094's read; one chance in ten for the 65% is a judgement.
    """
    z = norm.ppf(1 - 0.067 / 4)
    passes = {
        f"{a:.2f}": float(norm.sf(z - (a - 0.5) / spread_by_luck(falls, lost)))
        for a in (0.56, 0.65)
    }
    return {
        "falls": falls,
        "passes": passes,
        "weighted": 0.1 * passes["0.65"] + 0.9 * passes["0.56"],
    }


def falls_of_spy(s, lost: float) -> dict:
    """SPY's fall days and separate falls since 1993, by the rule of the looks. A count: no return after a fall is read."""
    from alpha_research.quant_data import research

    bars = research.load(
        "etf_bars", ["SPY"], "1993-01-01", research_clock=str(s.bench.CLOCK.date())
    )
    on, depth, _ = (
        x["SPY"] for x in fl.fall_days(research.wide(bars, "tr_index")[["SPY"]])
    )
    count = {}
    for a, b in ((1993, 2010), (2011, 2021), (1993, 2021)):
        x = on.loc[str(a) : str(b)].to_numpy()
        count[f"{a}-{b}"] = [int(x.sum()), fl.separate(np.flatnonzero(x))]
    lk.record(
        "count, SPY fall days since 1993",
        "the same fall-day rule on the whole ETF history (for card IDEA-095; a count, no return after a fall is read)",
        "SPY 1993-2021",
        count,
    )
    res = {
        k: {"days": d, "falls": n, "area_seen": area_seen(n, lost)}
        for k, (d, n) in count.items()
    }
    years = (depth.index[-1] - depth.first_valid_index()).days / 365.25
    later = new_years(round(count["1993-2021"][1] / years * 3.75), lost)
    lk.record(
        "expected, what one run from 2022 on can show",
        "separate falls of SPY expected from 2022 to September 2025 at the rate since 1993, and the chance that a share of"
        " rightly ordered pairs passes (for card IDEA-095; nothing after 2021 is read)",
        "SPY 1993-2021",
        {
            "falls": later["falls"],
            **{k: round(v, 3) for k, v in later["passes"].items()},
            "weighted": round(later["weighted"], 3),
        },
    )
    return {**res, "new_years": later}


def the_stop(s, step: int = 25) -> dict:
    """On the stock funds' fall days: will the next ten sessions lose money?"""
    c = lk.fall_cases(s)
    c = c.pick(c.group == "stocks")
    own, flow = own_terms(s, c), fl.values(s.by_fund, c)
    ok = np.isfinite(own).all(axis=1) & np.isfinite(flow).all(axis=1)
    c, own, flow = c.pick(ok), own[ok], flow[ok]
    sets = {"own": own, "flow": flow, "both": np.column_stack([own, flow])}
    pct = 100 * fl.traded_return(s.opens[fl.MAPPED], s.ctx.rf, fl.HOLD).loc[s.window]
    res = {
        k: dict(zip(("in_sample", "year_left_out"), fitted(x, c.pct < 0, c.at, c.days)))
        for k, x in sets.items()
    }
    worlds = {k: [] for k in sets}
    for k in fl.shifts(
        len(c.days), step
    ):  # the same days and terms, with what followed ``k`` sessions later
        at = (c.at + int(k)) % len(c.days)
        later = np.array([pct[f].iat[i] for i, f in zip(at, c.fund)])
        known = np.isfinite(later)
        for name, x in sets.items():
            worlds[name].append(fitted(x[known], later[known] < 0, c.at[known], c.days))
    for name, v in worlds.items():
        w = np.array(v)
        res[name]["in_sample_by_luck"] = np.quantile(w[:, 0], [0.025, 0.5, 0.975])
        res[name]["year_left_out_by_luck"] = np.quantile(w[:, 1], [0.025, 0.5, 0.975])
        res[name]["as_good_by_luck"] = float(
            (w[:, 1] >= res[name]["year_left_out"]).mean()
        )
    lk.record(
        "table (b), a stop on day three",
        "logistic regression on own terms, flow features, both; a year left out",
        f"{len(c.at)} fall days of five stock funds, label: the next ten sessions lose",
        {
            k: [round(v["in_sample"], 3), round(v["year_left_out"], 3)]
            for k, v in res.items()
        },
    )
    bar = {
        "all": what_it_takes(c.pct),
        "no_2020": what_it_takes(c.pct[c.days[c.at].year != 2020]),
    }
    lk.record(
        "table (b), how good a stop has to be",
        "arithmetic on the same days: what a stop saves per fall day at a given share of rightly ordered pairs, 0.10% a round"
        " trip (added after the bench was read)",
        f"{len(c.at)} fall days of five stock funds",
        {
            k: {a: round(y["pays"], 3) for a, y in v["areas"].items()}
            for k, v in bar.items()
        },
    )
    falls = sum(fl.separate(c.at[c.fund == f]) for f in np.unique(c.fund))
    return {
        "bar": bar,
        "cases": len(c.at),
        "falls": falls,
        "lost_share": float((c.pct < 0).mean()),
        "sets": res,
        "worlds": len(w),
    }


# ------------------------------------------------------------------------------------------------ what they are made of
def price_copy(s) -> dict[str, np.ndarray]:
    """``sell5`` and ``flight5`` with the future's own return in place of estimated selling; all else the same."""
    z = {}
    days = s.close.index[s.close.index >= s.tables["ES"]["date"].min()]
    for r, t in s.tables.items():
        t = t.set_index("date").sort_index()
        t = t.reindex(t.index.union(days))
        fell = (
            -(t["day_return"] + t["overnight_return"])
            .rolling(fl.ROWS, min_periods=fl.VALID)
            .mean()
        )
        z[r] = fl.against_own_past(fell.to_frame("x"))["x"]
    flight = (z["ES"] - z["ZN"].reindex(z["ES"].index)) / np.sqrt(2)
    out = {}
    for g, names in fl.GROUPS.items():
        side = -1.0 if g == "treasuries" else 1.0
        x = pd.DataFrame({"sell5": z[fl.ROOT[g]], "flight5": side * flight})
        x = fl.known_at(x, days).reindex(s.window).to_numpy()
        out |= {c: x for c in names}
    out["credit"] = out["SPY"]
    return out


def against_copy(s, c, feature: str, x: dict, copy: dict, step: int = 5) -> dict:
    """The feature, its price copy, and the feature once the copy is taken out: mean over groups, with shifted dates."""
    j, i = fl.FEATURES.index(feature), ["sell5", "flight5"].index(feature)
    groups = list(dict.fromkeys(c.group))

    def three(k):
        a, b = fl.values(x, c, k)[:, j], fl.values(copy, c, k)[:, i]
        got = []
        for g in groups:
            m = c.group == g
            got.append(
                [
                    fl.rank_corr(a[m], c.y[m]),
                    fl.rank_corr(b[m], c.y[m]),
                    partial(a[m], c.y[m], b[m][:, None]),
                ]
            )
        return np.mean(got, axis=0)

    own = three(0)
    worlds = np.array([three(int(k)) for k in fl.shifts(len(c.days), step)])
    a, b = fl.values(x, c)[:, j], fl.values(copy, c)[:, i]
    same = np.mean([fl.rank_corr(a[c.group == g], b[c.group == g]) for g in groups])
    return {
        "feature": feature,
        "corr": dict(zip(("flow", "price", "flow_left"), own)),
        "alone": dict(
            zip(
                ("flow", "price", "flow_left"),
                (np.abs(worlds) >= np.abs(own)).mean(axis=0),
            )
        ),
        "flow_with_price": float(same),
    }


def around_a_fall(s, before: int = 10, after: int = 15) -> dict:
    """Mean of each ES feature, and of SPY, from ten sessions before the first fall day of each separate SPY fall."""
    at = np.flatnonzero(s.on["SPY"].loc[s.window].to_numpy())
    first = at[np.r_[True, np.diff(at) > fl.HOLD]]
    first = first[(first >= before + 3) & (first < len(s.window) - after)]
    steps = np.arange(-before, after + 1)
    x, spy = s.x["stocks"].to_numpy(), np.log(s.close["SPY"].loc[s.window].to_numpy())
    block = x[first[:, None] + steps]  # fall x step x feature
    mean = np.nanmean(block, axis=0)
    half = (
        1.96
        * np.nanstd(block, axis=0, ddof=1)
        / np.sqrt(np.isfinite(block).sum(axis=0))
    )
    path = 100 * (spy[first[:, None] + steps] - spy[first - fl.DAYS][:, None])
    return {
        "falls": len(first),
        "steps": steps,
        "mean": {f: mean[:, j] for j, f in enumerate(fl.FEATURES)},
        "half": {f: half[:, j] for j, f in enumerate(fl.FEATURES)},
        "spy": path.mean(axis=0),
    }


def examples(s) -> dict:
    """Raw values of the ES row of a few trade dates beside the usual one, so that each feature has a number."""
    t = s.tables["ES"]
    days = s.close.index[s.close.index >= t["date"].min()]
    raw = fl.raw_features(t, days)
    z = fl.against_own_past(raw)
    zn = fl.against_own_past(fl.raw_features(s.tables["ZN"], days))
    z["flight5"] = (z["sell5"] - zn["sell5"].reindex(z.index)) / np.sqrt(2)
    usual = raw.loc[lk.FIRST :]
    res = {"usual": {c: np.nanquantile(usual[c], [0.05, 0.5, 0.95]) for c in raw}}
    for d in EXAMPLES:
        res[d] = {
            "raw": raw.loc[d].to_dict(),
            "measured": z.loc[d, fl.FEATURES].to_dict(),
        }
    return res


def after_a_fall(s) -> dict:
    """What followed a fall day, fund by fund, beside what follows any day: the base rates a stop has to live with."""
    pct = 100 * fl.traded_return(s.opens[fl.MAPPED], s.ctx.rf, fl.HOLD).loc[s.window]
    c, res = lk.fall_cases(s), {}
    for f in fl.MAPPED:
        x, usual = c.pct[c.fund == f], pct[f].dropna()
        res[f] = {
            "cases": len(x),
            "falls": fl.separate(c.at[c.fund == f]),
            "mean": x.mean(),
            "median": np.median(x),
            "lost": 100 * (x < 0).mean(),
            "kept_falling": 100 * (c.y[c.fund == f] <= -1).mean(),
            "worst_5": np.quantile(x, 0.05),
            "any_day_mean": usual.mean(),
            "any_day_lost": 100 * (usual < 0).mean(),
        }
    return res


def one_case(s, day: str = "2020-02-25", fund: str = "SPY") -> dict:
    """The page's worked example: one fall day from the price to the outcome, and three of the shifted worlds."""
    d, i = pd.Timestamp(day), s.window.get_loc(pd.Timestamp(day))
    c = lk.out_cases(s)
    looks = json.loads((OUT / "looks.json").read_text())["return"]
    worlds = {}
    for k in (126, 1000, 2000):
        mean = fl.read(fl.values(s.by_fund, c, k), c).mean(axis=0)
        j = int(np.argmax(np.abs(mean)))
        worlds[k] = {"feature": fl.FEATURES[j], "corr": mean[j]}
    pct = fl.traded_return(s.opens[fl.MAPPED], s.ctx.rf, fl.HOLD)
    best = abs(looks["features"][looks["best"]]["mean"])
    return {
        "date": day,
        "fund": fund,
        "three_sessions_pct": 100
        * float(s.close[fund].loc[d] / s.close[fund].shift(fl.DAYS).loc[d] - 1),
        "normal_three_pct": 100 * float(s.normal[fund].loc[d]) * np.sqrt(fl.DAYS),
        "depth": float(s.depth[fund].loc[d]),
        "row": str(s.window[i - 1].date()),
        "reading": dict(zip(fl.FEATURES, s.by_fund[fund][i])),
        "sold": str(s.window[i + 1].date()),
        "bought": str(s.window[i + 1 + fl.HOLD].date()),
        "pct": 100 * float(pct[fund].loc[d]),
        "y": float(pct[fund].loc[d] / (s.normal[fund].loc[d] * np.sqrt(fl.HOLD))),
        "worlds": worlds,
        "as_large": int(round(looks["luck"] * looks["worlds"])),
        "all_worlds": looks["worlds"],
        "ours": best,
    }


def first_to_two(s) -> dict:
    """How often at least one of the six stands at 2 or more, and the first such day of each named fall."""
    x = s.x["stocks"]
    up = (x >= lk.STANDS_OUT).any(axis=1)
    res = {"share_of_days": 100 * float(up.mean()), "falls": {}}
    started = up & ~up.shift(1, fill_value=False).rolling(
        fl.HOLD, min_periods=1
    ).max().astype(bool)
    res["separate_times"] = int(started.sum())
    for k, v in lk.named_falls(s).items():
        days = s.window[(s.window > v["high"]) & (s.window <= v["until"])]
        hit = up.loc[days]
        d = hit.index[hit.to_numpy()][0]
        res["falls"][k] = {
            "date": str(d.date()),
            "which": [f for f in fl.FEATURES if x.at[d, f] >= lk.STANDS_OUT],
            "lost": 100 * float(s.close["SPY"][d] / s.close["SPY"][v["high"]] - 1),
        }
    return res


def main() -> None:
    warnings.filterwarnings("ignore")
    s = lk.setup()
    out, credit, copy = lk.out_cases(s), lk.credit_cases(s), price_copy(s)
    es = {"credit": s.x["stocks"].to_numpy()}
    res = {
        "copy": {
            "return": against_copy(s, out, "flight5", s.by_fund, copy),
            "gate": against_copy(s, credit, "sell5", es, copy),
            "gate_flight": against_copy(s, credit, "flight5", es, copy),
        }
    }
    for k, v in res["copy"].items():
        lk.record(
            f"check, price copy ({k})",
            f"{v['feature']} built from the future's return in place of estimated selling (added after looks 1 to 4)",
            "the same cases as the look",
            {a: round(b, 3) for a, b in v["corr"].items()},
        )
    res["around"] = around_a_fall(s)
    lk.record(
        "picture, features around the first fall day",
        "mean of each ES feature from ten sessions before to 15 after (added after looks 1 to 4)",
        f"{res['around']['falls']} separate falls of SPY",
        {f: round(float(v[10]), 2) for f, v in res["around"]["mean"].items()},
    )
    res["examples"] = examples(s)
    res["after_a_fall"], res["one_case"], res["first_to_two"] = (
        after_a_fall(s),
        one_case(s),
        first_to_two(s),
    )
    res["size_or_sign"] = size_or_sign(s)
    res["stop"] = the_stop(s)
    res["spy_falls"] = falls_of_spy(s, res["stop"]["lost_share"])
    (OUT / "tables.json").write_text(json.dumps(lk.clean(res), indent=1) + "\n")


if __name__ == "__main__":
    main()
