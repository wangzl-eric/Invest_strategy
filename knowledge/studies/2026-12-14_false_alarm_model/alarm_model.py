# 2026-12-14: written by researcher etf-pairs-rv (goal G131/G134) on plan.md, committed before it.
"""IDEA-094: a linear model that tells a false VIX-curve alarm from a real one, and what it does to the trade.

    python alarm_model.py          # data/model.json, and the runs in sandbox_log.jsonl

Training years only, no look and no trial. Written and tested on made-up data before any label was read."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SIBLING = HERE.parent / "2026-12-13_eda_liquidity_gate"
for p in (str(SIBLING), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import liq_sandbox as sb  # noqa: E402
import sandbox_log  # noqa: E402

LOG = HERE / "sandbox_log.jsonl"
WINDOW, K, HOLD, WAIT, LOW, TREND = 21, 5, 20, 10, 21, 10
LINE, LATER = 0.10 * np.sqrt(WINDOW / 252), 0.10 * np.sqrt((WINDOW - K) / 252)
DEEP, RIDGE = 1.10, 1.0
DRAWS, SHUFFLES, WORLDS, SEED = 2000, 1000, 500, 94
ONE = ["depth", "trend", "breadth"]
TWO = ["ratio_change", "breadth_change", "new_low"]
SOLD, INTO = sb.SOLD["credit"], "IEF"


# --------------------------------------------------------------------------------- alarms, features, labels
def alarms(ratio: np.ndarray, at: float = 1.0) -> list[int]:
    """Rows of the closes at ``at`` or above, at least 21 sessions after the alarm before."""
    res: list[int] = []
    for i in np.flatnonzero(ratio >= at):
        if not res or i - res[-1] >= WINDOW:
            res.append(int(i))
    return res


def worst(value: np.ndarray, i: int, n: int) -> float:
    """Worst close of the ``n`` sessions after row ``i``, against that row's close."""
    return float(value[i + 1 : i + 1 + n].min() / value[i] - 1)


def table(s: SimpleNamespace, rows: list[int]) -> pd.DataFrame:
    """Features of both stages and both labels for the alarms in ``rows``. ``s``: ratio, its change over ten sessions
    (``trend``, read from before the window), breadth, value, days."""
    res = []
    for i in rows:
        if np.isnan(s.trend[i]) or i + WINDOW >= len(s.ratio):
            continue
        lows = [
            s.value[j] <= s.value[max(0, j - LOW + 1) : j + 1].min()
            for j in range(i + 1, i + K + 1)
        ]
        fall, later = worst(s.value, i, WINDOW), worst(s.value, i + K, WINDOW - K)
        res.append(
            {
                "row": i,
                "year": s.days[i].year,
                "depth": s.ratio[i] - 1,
                "trend": s.trend[i],
                "breadth": s.breadth[i],
                "ratio_change": s.ratio[i + K] - s.ratio[i],
                "breadth_change": s.breadth[i + K] - s.breadth[i],
                "new_low": float(any(lows)),
                "deepest": s.ratio[i : i + K + 1].max(),
                "fall": fall,
                "later": later,
                "real": fall <= -LINE,
                "still": later <= -LATER,
            }
        )
    d = pd.DataFrame(res)
    d["episode"] = (d["row"].diff() > sb.APART).cumsum()
    return d


# --------------------------------------------------------------------------------- the model
def logit(p: float) -> float:
    return float(np.log(p / (1 - p)))


def fit(x: np.ndarray, y: np.ndarray) -> SimpleNamespace:
    """Logistic regression on standardized inputs with a ridge of C = 1 on the slopes (scikit-learn's objective)."""
    mean, sd = x.mean(0), x.std(0)
    sd = np.where(sd > 0, sd, 1.0)
    z = np.column_stack([np.ones(len(x)), (x - mean) / sd])
    base = min(max(y.mean(), 0.5 / len(y)), 1 - 0.5 / len(y))
    b = np.zeros(z.shape[1])
    b[0] = logit(base)
    ridge = np.diag([0.0] + [1 / RIDGE] * x.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-z @ b))
        step = np.linalg.solve(
            (z * (p * (1 - p) + 1e-9)[:, None]).T @ z + ridge, z.T @ (y - p) - ridge @ b
        )
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return SimpleNamespace(mean=mean, sd=sd, b=b, base=logit(base))


def score(m: SimpleNamespace, x: np.ndarray) -> np.ndarray:
    """Log-odds of a real alarm minus the log-odds of the fitting years' average alarm. At 0 or above: act."""
    return m.b[0] + ((x - m.mean) / m.sd) @ m.b[1:] - m.base


def chance(m: SimpleNamespace, x: np.ndarray) -> np.ndarray:
    """The model's probability that an alarm is real."""
    return 1 / (1 + np.exp(-(score(m, x) + m.base)))


def left_out(x: np.ndarray, y: np.ndarray, years: np.ndarray) -> np.ndarray:
    """Scores of every alarm from a model fitted on the other calendar years."""
    res = np.zeros(len(y))
    for year in np.unique(years):
        t = years == year
        if y[~t].any() and not y[~t].all():
            res[t] = score(fit(x[~t], y[~t]), x[t])
    return res


def auc(s: np.ndarray, y: np.ndarray) -> float:
    """Chance that a real alarm scores above a false one, ties half."""
    y = y.astype(bool)
    if y.all() or not y.any():
        return float("nan")
    d = s[y][:, None] - s[~y][None, :]
    return float((d > 0).mean() + 0.5 * (d == 0).mean())


def by_episode(d: pd.DataFrame, scores: dict[str, np.ndarray], y: np.ndarray) -> dict:
    """90% interval of each AUC, and of the gap to the first, from drawing whole episodes again."""
    rng = np.random.default_rng(SEED)
    groups = [
        np.flatnonzero(d["episode"].to_numpy() == e) for e in d["episode"].unique()
    ]
    got = []
    while len(got) < DRAWS:
        take = np.concatenate(
            [groups[g] for g in rng.integers(len(groups), size=len(groups))]
        )
        if y[take].any() and not y[take].all():
            got.append([auc(s[take], y[take]) for s in scores.values()])
    q = np.quantile(np.array(got), [0.05, 0.95], axis=0)
    return {k: [float(q[0, i]), float(q[1, i])] for i, k in enumerate(scores)}


def judged(
    d: pd.DataFrame, names: list[str], label: str, deep: np.ndarray, plain: np.ndarray
) -> dict:
    """One stage on its own label, in sample beside out of sample, with the two thresholds and the shuffles."""
    x, y, years = (
        d[names].to_numpy(float),
        d[label].to_numpy(bool),
        d["year"].to_numpy(),
    )
    m = fit(x, y)
    scores = {
        "in_sample": score(m, x),
        "out_of_sample": left_out(x, y, years),
        "at_1.10": np.asarray(deep, float),
        "depth_alone": plain,
    }
    rng = np.random.default_rng(SEED)
    fits = [fit(x[years != t], y[years != t]).b[1:] for t in np.unique(years)]
    shuffled, inside = [], []
    for _ in range(SHUFFLES):
        q = rng.permutation(y)
        shuffled.append(auc(left_out(x, q, years), q))
        inside.append(auc(score(fit(x, q), x), q))
    value = {k: auc(s, y) for k, s in scores.items()}
    out = value["out_of_sample"]
    line = float(np.quantile(shuffled, 0.95))
    act = {
        k: (s >= 0 if k != "at_1.10" else s > 0)
        for k, s in scores.items()
        if k != "depth_alone"
    }
    return {
        "n": len(y),
        "real": int(y.sum()),
        "auc": value,
        "interval": by_episode(d, scores, y),
        "shuffled": {
            "mean": float(np.mean(shuffled)),
            "line_95": line,
            "as_high": float((1 + np.sum(np.array(shuffled) >= out)) / (1 + SHUFFLES)),
            "in_sample_mean": float(np.mean(inside)),
        },
        "caught": {k: int((a & y).sum()) for k, a in act.items()},
        "false_acts": {k: int((a & ~y).sum()) for k, a in act.items()},
        "slopes": {
            c: {
                "in_sample": float(m.b[1 + i]),
                "lowest": float(min(f[i] for f in fits)),
                "highest": float(max(f[i] for f in fits)),
            }
            for i, c in enumerate(names)
        },
        "works": bool(
            out > line and out > value["at_1.10"] and out > value["depth_alone"]
        ),
        "scores": {k: [round(float(v), 4) for v in s] for k, s in scores.items()},
    }


def companion(d: pd.DataFrame, names: list[str], target: np.ndarray) -> dict:
    """Least squares of the worst loss in units of its line on the same inputs: fit inside and for a left-out year."""
    x, years = d[names].to_numpy(float), d["year"].to_numpy()

    def guess(a, b):
        mean, sd = x[a].mean(0), x[a].std(0)
        sd = np.where(sd > 0, sd, 1.0)
        za, zb = (
            np.column_stack([np.ones(len(q)), (q - mean) / sd]) for q in (x[a], x[b])
        )
        return zb @ np.linalg.lstsq(za, target[a], rcond=None)[0]

    def rank(a):
        return float(pd.Series(a).corr(pd.Series(target), method="spearman"))

    every = np.ones(len(d), bool)
    inside, out, plain = guess(every, every), np.zeros(len(d)), np.zeros(len(d))
    for t in np.unique(years):
        out[years == t], plain[years == t] = (
            guess(years != t, years == t),
            target[years != t].mean(),
        )
    return {
        "r2_in_sample": float(
            1 - ((target - inside) ** 2).sum() / ((target - target.mean()) ** 2).sum()
        ),
        "r2_out_of_sample": float(
            1 - ((target - out) ** 2).sum() / ((target - plain) ** 2).sum()
        ),
        "rank_in_sample": rank(inside),
        "rank_out_of_sample": rank(out),
    }


# --------------------------------------------------------------------------------- the trade
def held(n: int, rows, act, stay) -> np.ndarray:
    """True at each close from which the action is on: 20 sessions after an alarm that is acted on, five if the second
    stage says leave."""
    out = np.zeros(n, bool)
    for i, a, b in zip(rows, act, stay):
        if a:
            out[i : i + (HOLD if b else K)] = True
    return out


def deep_rule(ratio: np.ndarray, rows) -> np.ndarray:
    """The one threshold: act at the first close at 1.10 within ten sessions after an alarm, for 20 sessions."""
    out, free = np.zeros(len(ratio), bool), 0
    for i in rows:
        for t in range(max(i, free), min(i + WAIT + 1, len(ratio) - HOLD - 1)):
            if ratio[t] >= DEEP:
                out[t : t + HOLD] = True
                free = t + HOLD + 1
                break
    return out


def versions(
    d: pd.DataFrame, s1: np.ndarray, s2: np.ndarray, n: int
) -> dict[str, np.ndarray]:
    """The three uses of the model, as rows on which the action is on."""
    yes = np.ones(len(d), bool)
    return {
        "stage 1": held(n, d["row"], s1 >= 0, yes),
        "stage 2": held(n, d["row"], yes, s2 >= 0),
        "both": held(n, d["row"], s1 >= 0, s2 >= 0),
    }


def both_stages(d: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    years = d["year"].to_numpy()
    return tuple(
        left_out(d[c].to_numpy(float), d[y].to_numpy(bool), years)
        for c, y in ((ONE, "real"), (TWO, "still"))
    )


def pick(options: dict[str, pd.DataFrame]) -> tuple[str, float]:
    """The highest F among the versions with ten exits left once the best episode is gone."""
    f = {k: sb.without_the_best(p)[:2] for k, p in options.items()}
    able = {k: v for k, (v, left) in f.items() if left >= sb.LEFT}
    best = max(able, key=able.get) if able else ""
    return best, able.get(best, 0.0)


def luck(
    s: SimpleNamespace, m: SimpleNamespace, f: float, worlds: int = WORLDS
) -> dict:
    """Readings moved against the returns; alarms, labels, both fits and the pick are all made again in each world."""
    rng = np.random.default_rng(SEED)
    n, got, one, two, real = len(s.ratio), [], [], [], []
    for k in rng.integers(63, n - 63, size=worlds):
        w = SimpleNamespace(
            ratio=np.roll(s.ratio, k),
            trend=np.roll(s.trend, k),
            breadth=np.roll(s.breadth, k),
            value=s.value,
            days=s.days,
        )
        d = table(w, alarms(w.ratio))
        s1, s2 = both_stages(d)
        got.append(
            pick(
                {
                    k: sb.pays(o, m, SOLD, INTO)
                    for k, o in versions(d, s1, s2, n).items()
                }
            )[1]
        )
        one.append(auc(s1, d["real"].to_numpy()))
        two.append(auc(s2, d["still"].to_numpy()))
        real.append(d["real"].mean())
    got = np.array(got)
    return {
        "worlds": worlds,
        "as_high": float((got >= f).mean()),
        "median": float(np.median(got)),
        "highest_tenth": float(np.quantile(got, 0.9)),
        "share_real": float(np.mean(real)),
        "auc_1": {
            "mean": float(np.nanmean(one)),
            "line_95": float(np.nanquantile(one, 0.95)),
        },
        "auc_2": {
            "mean": float(np.nanmean(two)),
            "line_95": float(np.nanquantile(two, 0.95)),
        },
    }


def overlay(out: np.ndarray, m: SimpleNamespace, sold=SOLD, into=INTO) -> np.ndarray:
    """What the action adds to the book's return on each session, after three times the cost."""
    cols, b = [m.at[c] for c in sold], m.at[into]
    res = np.zeros(len(out))
    for x in sb.pays(out, m, sold, into).itertuples():
        days = np.arange(x.row + 1, x.end + 1)
        before = np.concatenate([[1.0], np.cumprod(1 + m.book[days])[:-1]])
        a = sb.size_of(m, x.row, cols, b)
        g = np.cumprod(1 + m.moves[days, b])
        gain = -before * m.each[days][:, cols].sum(axis=1) + a * np.diff(
            np.concatenate([[1.0], g])
        )
        gain[0] -= m.w[x.row, cols] @ m.bp[cols] + a * m.bp[b]
        gain[-1] -= m.w[x.end, cols] @ m.bp[cols] + a * g[-1] * m.bp[b]
        res[days] += gain / before
    return res


# --------------------------------------------------------------------------------- the seen years
def readings(ctx) -> tuple[SimpleNamespace, SimpleNamespace]:
    signals, m = sb.load(ctx)
    credit, dollar = ctx.five["credit"].loc[ctx.win], ctx.pct["dollar"].loc[ctx.win]
    s = SimpleNamespace(
        ratio=signals.curve,
        trend=ctx.one["vix_curve"].diff(TREND).loc[ctx.win].to_numpy(float),
        breadth=((credit + dollar) / 2).to_numpy(float),
        value=signals.value,
        days=ctx.win,
    )
    return s, m


def build() -> dict:
    import checks as ck

    ctx = ck.build_context()
    s, m = readings(ctx)
    n = len(s.ratio)
    assert str(s.days[-1].date()) <= "2021-12-31"
    d, wide = table(s, alarms(s.ratio)), table(s, alarms(s.ratio, 0.95))
    assert (len(d), int(d["real"].sum()), int(d["still"].sum()), len(wide)) == (
        53,
        13,
        13,
        81,
    )
    res = {
        "data_to": str(s.days[-1].date()),
        "line_pct": 100 * LINE,
        "later_line_pct": 100 * LATER,
    }
    for key, frame in (("main", d), ("wide", wide)):
        one = judged(
            frame, ONE, "real", frame["depth"] >= DEEP - 1, frame["depth"].to_numpy()
        )
        two = judged(
            frame, TWO, "still", frame["deepest"] >= DEEP, frame["deepest"].to_numpy()
        )
        one["companion"] = companion(frame, ONE, frame["fall"].to_numpy() / LINE)
        two["companion"] = companion(frame, TWO, frame["later"].to_numpy() / LATER)
        res[key] = {
            "stage_1": one,
            "stage_2": two,
            "episodes": int(frame["episode"].nunique()),
        }
        for st, v in (("stage 1", one), ("stage 2", two)):
            sandbox_log.write(
                f"{key} sample, {st}: logistic regression on three features",
                f"label of {v['n']} alarms, {v['real']} real",
                {
                    "auc": v["auc"],
                    "shuffled_95": v["shuffled"]["line_95"],
                    "works": v["works"],
                },
                LOG,
            )

    s1, s2 = (
        np.array(res["main"][k]["scores"]["out_of_sample"])
        for k in ("stage_1", "stage_2")
    )
    i1, i2 = (
        np.array(res["main"][k]["scores"]["in_sample"]) for k in ("stage_1", "stage_2")
    )
    yes = np.ones(len(d), bool)
    masks = {
        "every alarm": held(n, d["row"], yes, yes),
        "at 1.10": deep_rule(s.ratio, d["row"]),
    }
    masks |= {f"{k}, out of sample": v for k, v in versions(d, s1, s2, n).items()}
    masks |= {f"{k}, in sample": v for k, v in versions(d, i1, i2, n).items()}
    paid = {k: sb.pays(v, m, SOLD, INTO) for k, v in masks.items()}
    res["trade"] = {k: sb.told(p) for k, p in paid.items()}
    for k, v in res["trade"].items():
        sandbox_log.write(
            f"credit into Treasuries, 20 sessions: {k}",
            "payoff of every exit, 3x cost",
            v,
            LOG,
        )
    best, f = pick(
        {k: paid[f"{k}, out of sample"] for k in ("stage 1", "stage 2", "both")}
    )
    by_chance = luck(s, m, f)
    used = {
        "stage 1": ["stage_1"],
        "stage 2": ["stage_2"],
        "both": ["stage_1", "stage_2"],
        "": [],
    }[best]
    deep = res["trade"]["at 1.10"]["F"]
    res["pick"] = {
        "version": best, "F": f, "luck": by_chance, "F_at_1.10": deep,
        "replaces": bool(used and all(res["main"][k]["works"] for k in used) and f >= 1 and f > (deep or 0) and by_chance["as_high"] <= 0.10),
    }  # fmt: skip
    sandbox_log.write(
        f"the pick of the plan: {best}",
        f"F, and F in {WORLDS} worlds with moved readings, refitted",
        res["pick"],
        LOG,
    )

    d = d.assign(
        s1=s1,
        s2=s2,
        i1=i1,
        i2=i2,
        on=[str(s.days[i].date()) for i in d["row"]],
        paid=[float(p) for p in paid["every alarm"]["paid"]],
    )
    res["alarms"] = json.loads(d.drop(columns=["row"]).to_json(orient="records"))
    recorded = json.loads((SIBLING / "data" / "scopes.json").read_text())["rules"][
        "pair"
    ]["exits"]
    rows = [int(s.days.get_loc(pd.Timestamp(x["on"]))) for x in recorded]
    e = table(s, rows)
    assert len(e) == len(rows)
    for names, label, to in ((ONE, "real", "s1"), (TWO, "still", "s2")):
        x, y, years = (
            d[names].to_numpy(float),
            d[label].to_numpy(bool),
            d["year"].to_numpy(),
        )
        fits = [fit(x[years != t], y[years != t]) for t in e["year"]]
        inputs = e[names].to_numpy(float)[:, None, :]
        e[to] = [float(score(f, q)[0]) for f, q in zip(fits, inputs)]
        e[f"p{to[1]}"] = [float(chance(f, q)[0]) for f, q in zip(fits, inputs)]
        e[f"average{to[1]}"] = [float(1 / (1 + np.exp(-f.base))) for f in fits]
    e = e.assign(
        on=[x["on"] for x in recorded],
        kind=[x["kind"] for x in recorded],
        known=[x["known"] for x in recorded],
        paid=[x["paid"]["whole"] for x in recorded],
    )
    res["exits"] = json.loads(
        e.drop(columns=["row", "episode"]).to_json(orient="records")
    )
    sandbox_log.write(
        "the model shown on the pair's 28 exits",
        "its scores there, each from a model without that year",
        {
            "outside_ignored": int(((e["s1"] < 0) & ~e["known"]).sum()),
            "timely_kept": int(((e["s1"] >= 0) & (e["kind"] == "in time")).sum()),
        },
        LOG,
    )
    import liq_exits

    plain, times = liq_exits.lines(ctx)
    res["times"] = times
    curves = {
        "mix": m.book,
        "spy": plain["spy"].to_numpy(),
        "b6040": plain["b6040"].to_numpy(),
    }
    curves |= {
        k: m.book + overlay(masks[k], m)
        for k in (
            "every alarm",
            "at 1.10",
            "stage 1, out of sample",
            "stage 2, out of sample",
            "both, out of sample",
        )
    }
    frame = pd.DataFrame({k: np.nan_to_num(v) for k, v in curves.items()}, index=s.days)
    frame.round(7).to_csv(HERE / "data" / "curves.csv", index_label="date")
    (HERE / "data" / "model.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


def parts(d: pd.DataFrame, by: pd.Series, label: str) -> list[dict]:
    """How many alarms, and how many of them real, in each group of ``by``."""
    return [
        {"group": str(g), "alarms": len(t), "real": int(t[label].sum())}
        for g, t in d.groupby(by, observed=True)
    ]


def fall_by_sleeve(
    d: pd.DataFrame, s: SimpleNamespace, m: SimpleNamespace
) -> pd.DataFrame:
    """What each class of assets gave to the mix from an alarm to its worst close of the 21 sessions, in shares of it."""
    import liq_rules as sq

    rows = []
    for i in d["row"]:
        low = i + 1 + int(np.argmin(s.value[i + 1 : i + 1 + WINDOW]))
        part = np.nansum(m.each[i + 1 : low + 1], axis=0)
        rows.append(
            {
                k: part[[m.at[c] for c in names if c in m.at]].sum()
                for k, names in sq.SLEEVES.items()
            }
        )
    return pd.DataFrame(rows, index=d.index)


def afterwards() -> dict:
    """Added after the results were read, to read them. Nothing here changes the plan's verdict: each of the owner's two
    points by itself, the luck of the one threshold, and what a reader of the future would earn with the label.
    """
    import checks as ck

    s, m = readings(ck.build_context())
    res = json.loads((HERE / "data" / "model.json").read_text())
    d, rng, n = table(s, alarms(s.ratio)), np.random.default_rng(SEED), len(s.ratio)
    y, z = d["real"].to_numpy(), d["still"].to_numpy()
    touch = pd.cut(
        d["depth"],
        [-1, 0.03, 0.10, 9],
        right=False,
        labels=["under 0.03", "0.03 to 0.10", "0.10 or more"],
    )
    cooled = (d["ratio_change"] <= -0.05).map(
        {True: "fell by 0.05 or more", False: "did not"}
    )
    one = auc(d["depth"].to_numpy(), y)
    chance = [auc(d["depth"].to_numpy(), rng.permutation(y)) for _ in range(5000)]
    deep = sb.pays(deep_rule(s.ratio, d["row"]), m, SOLD, INTO)
    f, left = sb.without_the_best(deep)[:2]
    worlds = []
    for k in rng.integers(63, n - 63, size=WORLDS):
        r = np.roll(s.ratio, k)
        g, exits = sb.without_the_best(sb.pays(deep_rule(r, alarms(r)), m, SOLD, INTO))[
            :2
        ]
        worlds.append(g if exits >= sb.LEFT else 0.0)
    back = (d["depth"] + d["ratio_change"] < 0).map(
        {True: "under 1 again", False: "still at 1 or above"}
    )
    sleeves = fall_by_sleeve(d, s, m)
    paid = pd.Series([a["paid"] for a in res["alarms"]])
    big = paid[y].nlargest(2)
    res["afterwards"] = {
        "depth_alone": {
            "auc": one,
            "as_high_when_shuffled": float(
                (1 + np.sum(np.array(chance) >= one)) / 5001
            ),
        },
        "by_depth": parts(d, touch, "real"),
        "by_cooling": parts(d, cooled, "still"),
        "by_level": parts(d, back, "still"),
        "by_new_low": parts(
            d, d["new_low"].map({1.0: "new low", 0.0: "none"}), "still"
        ),
        "at_1.10_luck": {
            "F": f,
            "left": left,
            "worlds": WORLDS,
            "as_high": float((np.array(worlds) >= f).mean()),
        },
        "at_1.10_exits": [
            {
                "on": str(x["on"])[:10],
                "ratio": round(float(s.ratio[x["row"]]), 3),
                "paid_pct": round(100 * float(x["paid"]), 2),
            }
            for x in deep.to_dict("records")
        ],
        "knowing_the_label": {
            "exits": int(y.sum()),
            "sum_pct": round(100 * float(paid[y].sum()), 2),
            "two_best_pct": round(100 * float(big.sum()), 2),
            "false_ones_pct": round(100 * float(paid[~y].sum()), 2),
            "still_real": int(z.sum()),
        },
    }
    two = big.index
    rest = [i for i in d.index[y] if i not in two]
    res["afterwards"]["fall_by_class_pct"] = {
        k: {c: round(100 * float(v), 2) for c, v in sleeves.loc[i].mean().items()}
        for k, i in (("two biggest", two), ("other real ones", rest))
    }
    for k, v in res["afterwards"].items():
        sandbox_log.write(
            f"{k} (afterwards)",
            "the same 53 alarms",
            v if isinstance(v, dict) else {"groups": v},
            LOG,
        )
    (HERE / "data" / "model.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


if __name__ == "__main__":
    afterwards() if sys.argv[1:] == ["afterwards"] else build()
