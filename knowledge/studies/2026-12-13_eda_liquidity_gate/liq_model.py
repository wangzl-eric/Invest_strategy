# 2026-12-13: written by researcher etf-pairs-rv (goal G131) on plan §5.6 and §5.7, before the model saw any label.
"""The tree model and its controls (stage B). Real squeezes are never paired with real inputs in this file's runs.

    OMP_NUM_THREADS=1 PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/liq_model.py controls
    OMP_NUM_THREADS=1 PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/liq_model.py lessons   # post hoc
    OMP_NUM_THREADS=1 PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/liq_model.py fairness  # post hoc

Choices the plan left open, fixed here before the run:

* blocks end on 1 June 2010, 2012, … 2020; a model's alarm state runs on from block to block;
* AUC is read inside each scored block that holds a squeeze day and averaged over those blocks, because every block is
  scored by another model and raw scores of two models are not comparable;
* made-up squeezes keep the shapes of the real ones (number of days, rows in time) and lie at least 64 sessions apart;
* luck inside a world is judged on 500 random shifts;
* inputs are rounded to a fixed grid (percentiles to 0.01), so that the trees' bins are the grid and a fit takes
  milliseconds instead of half a second. No label was used to choose it.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import liq_rules as sq  # noqa: E402

EDGES = [pd.Timestamp(f"{y}-06-01") for y in range(2010, 2021, 2)]
SETTING = ["reserves", "size", "yield_jump", "stock_bond"]
INPUTS = sq.INDICATORS + SETTING
CONFIGS = [
    (1, 50),
    (1, 150),
    (2, 50),
    (2, 150),
]  # depth, trees; from simple to less simple
PURGE, EMBARGO = sq.H, 21
WORLDS, SHIFTS = 100, 500
SEED = 931
GRID = {"reserves": 0.02, "size": 0.05, "yield_jump": 0.1, "stock_bond": 0.02}


# --------------------------------------------------------------------------------- inputs
def setting(
    fred: pd.DataFrame, ex: pd.DataFrame, weights: pd.DataFrame
) -> pd.DataFrame:
    """The four inputs without a fixed direction."""
    y = fred["DGS10"]
    move = y.diff().rolling(sq.MOVE, min_periods=sq.MIN_MOVE).std() * np.sqrt(21)
    return pd.DataFrame(
        {
            "reserves": np.log(fred["WRESBAL"]).diff(63),
            "size": weights.abs().sum(axis=1, min_count=1),
            "yield_jump": y.diff(21) / move,
            "stock_bond": ex["SPY"].rolling(63, min_periods=63).corr(ex["IEF"]),
        }
    )


def on_grid(x: pd.DataFrame) -> pd.DataFrame:
    step = pd.Series({c: GRID.get(c, 0.01) for c in x})
    return (x / step).round() * step


def blocks(days: pd.DatetimeIndex) -> np.ndarray:
    """Number of the two-year block of each session, 0 to 6."""
    return np.searchsorted(
        np.array(EDGES, dtype="datetime64[ns]"),
        days.to_numpy("datetime64[ns]"),
        side="right",
    )


def train_rows(
    block: np.ndarray, scored: Sequence[int], among: Sequence[int]
) -> np.ndarray:
    """Rows of ``among`` that may train a model for ``scored``: without the ten sessions before a scored block, whose
    labels reach into it, and the 21 after it."""
    ok = np.isin(block, list(among))
    for b in scored:
        rows = np.flatnonzero(block == b)
        ok[rows[0] - PURGE if rows[0] >= PURGE else 0 : rows[-1] + 1 + EMBARGO] = False
    return ok


# --------------------------------------------------------------------------------- fitting
def sample_weights(y: np.ndarray, squeeze: np.ndarray) -> np.ndarray:
    """Each squeeze weighs the same, all squeezes together as much as all other days."""
    w = np.zeros(len(y))
    ids = np.unique(squeeze[y])
    for k in ids:
        rows = y & (squeeze == k)
        w[rows] = 1 / (len(ids) * rows.sum())
    w[~y] = 1 / max((~y).sum(), 1)
    return w * len(y) / 2


def trees(depth: int, n: int) -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        learning_rate=0.05,
        max_depth=depth,
        max_iter=n,
        min_samples_leaf=100,
        l2_regularization=1.0,
        monotonic_cst=[1] * len(sq.INDICATORS) + [0] * len(SETTING),
        early_stopping=False,
        random_state=0,
    )


def fit_scores(make, x, y, w, train, test) -> np.ndarray:
    if not y[train].any():
        return np.full(test.sum(), 0.5)
    m = make().fit(x[train], y[train], sample_weight=w[train])
    return m.predict_proba(x[test])[:, 1]


def log_loss(y, p, w) -> float:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(w * np.where(y, np.log(p), np.log(1 - p))).sum() / w.sum())


@dataclass
class OutOfFold:
    score: np.ndarray
    line: np.ndarray  # alarm line of each row's model
    middle: np.ndarray  # its median
    chosen: list


def nested(
    x: np.ndarray,
    y: np.ndarray,
    squeeze: np.ndarray,
    block: np.ndarray,
    budget: np.ndarray,
    makers: list,
) -> OutOfFold:
    """Out-of-fold scores of seven blocks. ``budget``: rows on which the five-sign average is at 0.80 or above."""
    n, all_blocks = len(y), list(range(int(block.max()) + 1))
    score, line, middle, chosen = (
        np.full(n, np.nan),
        np.full(n, np.inf),
        np.full(n, np.nan),
        [],
    )
    for b in all_blocks:
        rest = [k for k in all_blocks if k != b]
        outer = train_rows(block, [b], rest)
        tables, losses = [], []
        for make in makers:
            inner = np.full(n, np.nan)
            for c in rest:
                fit = train_rows(block, [b, c], [k for k in rest if k != c])
                test = outer & (block == c)
                inner[test] = fit_scores(
                    make, x, y, sample_weights_on(y, squeeze, fit), fit, test
                )
            use = ~np.isnan(inner)
            tables.append(inner)
            losses.append(
                log_loss(y[use], inner[use], sample_weights_on(y, squeeze, use)[use])
            )
        best = int(np.flatnonzero(np.array(losses) <= min(losses) + 1e-9)[0])
        test = block == b
        score[test] = fit_scores(
            makers[best], x, y, sample_weights_on(y, squeeze, outer), outer, test
        )
        use = ~np.isnan(tables[best])
        share = float(budget[use].mean())
        line[test] = np.quantile(tables[best][use], 1 - share) if share > 0 else np.inf
        middle[test] = np.median(tables[best][use])
        chosen.append(best)
    return OutOfFold(score, line, middle, chosen)


def sample_weights_on(
    y: np.ndarray, squeeze: np.ndarray, rows: np.ndarray
) -> np.ndarray:
    w = np.zeros(len(y))
    w[rows] = sample_weights(y[rows], squeeze[rows])
    return w


def gate(o: OutOfFold) -> np.ndarray:
    i = range(len(o.score))
    return sq.switch(
        pd.Series(o.score > o.line, index=i), pd.Series(o.score < o.middle, index=i)
    ).to_numpy()


def auc_inside(score: np.ndarray, y: np.ndarray, block: np.ndarray) -> float:
    """Mean AUC over the scored blocks that hold a squeeze day and an ordinary one."""
    got = [
        roc_auc_score(y[r], score[r])
        for r in (block == b for b in np.unique(block))
        if y[r].any() and not y[r].all()
    ]
    return float(np.mean(got)) if got else float("nan")


# --------------------------------------------------------------------------------- made-up worlds
@dataclass(frozen=True)
class Shape:
    """A real squeeze without its date: the offsets of its squeeze days and of the rows in time."""

    days: tuple
    in_time: tuple
    span: int


def shapes_of(falls: Sequence[sq.Fall], y: np.ndarray) -> list[Shape]:
    out = []
    for f in falls:
        d = np.flatnonzero(y[f.first : f.last + 1])
        out.append(
            Shape(
                tuple(d),
                tuple(np.asarray(f.in_time) - f.first),
                max(f.low, f.last) - f.first,
            )
        )
    return out


def place(shapes: Sequence[Shape], starts: Sequence[int], n: int):
    """Labels, squeeze numbers and falls of made-up squeezes that begin on ``starts``."""
    y, squeeze, falls = np.zeros(n, bool), np.full(n, -1), []
    for k, (s, a) in enumerate(zip(shapes, starts)):
        rows = (a + np.array(s.days)) % n
        y[rows], squeeze[rows] = True, k
        falls.append(
            sq.Fall(
                int(a),
                int(a + s.days[-1]),
                int(a + s.span),
                0.05,
                (a + np.array(s.in_time)) % n,
            )
        )
    return y, squeeze, falls


def noise_inputs(x: np.ndarray, rng) -> np.ndarray:
    """Unrelated series with the same lag-one autocorrelation and the same values, in another order."""
    out = np.empty_like(x)
    for j in range(x.shape[1]):
        a = x[:, j]
        phi = float(np.clip(np.corrcoef(a[1:], a[:-1])[0, 1], 0, 0.999))
        e = rng.standard_normal(len(a) + 500)
        z = np.empty(len(e))
        z[0] = e[0]
        for t in range(1, len(e)):
            z[t] = phi * z[t - 1] + np.sqrt(1 - phi**2) * e[t]
        out[:, j] = np.sort(a)[np.argsort(np.argsort(z[500:]))]
    return out


def apart(starts: Sequence[int], least: int = 64) -> bool:
    s = np.sort(starts)
    return len(s) < 2 or int(np.diff(s).min()) >= least


def planted_starts(data: dict, rng) -> list[int]:
    """Start rows of the planted test: 60% drawn from the ripe days, drawn again until all are 64 sessions apart."""
    shapes = data["shapes"]
    room = len(data["y"]) - max(s.span for s in shapes) - 1
    ripe = np.flatnonzero(data["ripe"][:room])
    while True:
        starts = [
            int(rng.choice(ripe)) if rng.random() < 0.6 else int(rng.integers(0, room))
            for _ in shapes
        ]
        if apart(starts):
            return starts


def world(kind: str, seed: int, data: dict, which: str = "trees") -> dict:
    """One made-up world through the whole pipeline."""
    rng = np.random.default_rng(
        [SEED, {"noise": 1, "moved": 2, "planted": 3}[kind], seed]
    )
    x, y, squeeze, falls = data["x"], data["y"], data["squeeze"], data["falls"]
    n, shapes = len(y), data["shapes"]
    if kind == "noise":
        x = noise_inputs(x, rng)
    elif kind == "moved":
        k = int(rng.integers(sq.VOL, n - sq.VOL + 1))
        starts = [(f.first + k) % n for f in falls]
        y, squeeze, falls = place(shapes, starts, n)
    else:
        y, squeeze, falls = place(shapes, planted_starts(data, rng), n)
    if which == "trees":
        makers = [lambda d=d, m=m: trees(d, m) for d, m in CONFIGS]
        z = x
    else:
        makers = [lambda: LogisticRegression(C=1.0, max_iter=2000)]
        z = data["five"] if kind != "noise" else noise_inputs(data["five"], rng)
    o = nested(z, y, squeeze, data["block"], data["budget"], makers)
    out = gate(o)
    hit = int(sq.caught(out, falls).sum())
    rest = sq.shifted_counts(out, falls, runs=SHIFTS, seed=seed)
    whole = np.ones(n, bool)
    inside = fit_scores(
        makers[o.chosen[0]], z, y, sample_weights_on(y, squeeze, whole), whole, whole
    )
    return {
        "kind": kind,
        "model": which,
        "auc_out": auc_inside(o.score, y, data["block"]),
        "auc_in": auc_inside(inside, y, data["block"]),
        "caught": hit,
        "p": float((rest >= hit).mean()) if hit else 1.0,
        "alarms": int(len(sq.spells(pd.Series(out)))),
        "share_out": float(out.mean()),
    }


# --------------------------------------------------------------------------------- the real inputs, and the runs
def assemble(ctx) -> dict:
    """Inputs of the seen years, and the shapes of the squeezes. Their dates are used by the noise world only."""
    import checks as ck

    w = sq.mix_weights(ctx.bars.ex[sq.UNIVERSE], sq.SLEEVES)
    s = setting(ctx.fred, ctx.bars.ex, w)
    lab = ctx.lab["d1"]
    days = ctx.win.intersection(lab.index)
    x = pd.concat([ctx.pct[sq.INDICATORS], s], axis=1).reindex(days)[INPUTS]
    y = lab.reindex(days).to_numpy(bool)
    falls = ck.falls(ctx)
    squeeze = np.full(len(y), -1)
    for k, f in enumerate(falls):
        squeeze[f.first : f.last + 1] = k
    squeeze[~y] = -1
    return {
        "days": days,
        "x": on_grid(x).to_numpy(float),
        "raw": x.to_numpy(float),
        "five": ctx.five.reindex(days).to_numpy(float),
        "y": y,
        "squeeze": squeeze,
        "falls": falls,
        "shapes": shapes_of(falls, y),
        "block": blocks(days),
        "budget": (ctx.average.reindex(days) >= sq.OUT_AT).to_numpy(),
        "ripe": (
            (ctx.pct["vix_curve"].reindex(days) >= 0.90)
            & (ctx.pct["dollar"].reindex(days) >= 0.80)
        ).to_numpy(),
    }


def leak_checks(ctx, data: dict, dates: int = 20) -> dict:
    """Inputs recomputed with the data cut at random dates, and training labels that reach into a scored block."""
    rng = np.random.default_rng(SEED)
    days = data["days"]
    worst = 0.0
    for i in np.sort(rng.choice(len(days), dates, replace=False)):
        d = days[i]
        panel = {k: v.loc[:d] for k, v in ctx.bars.panel.items()}
        ex, fred = ctx.bars.ex.loc[:d], ctx.fred.loc[:d]
        pct, _, _ = sq.readings(*sq.indicators(panel, ex, fred))
        s = setting(fred, ex, sq.mix_weights(ex[sq.UNIVERSE], sq.SLEEVES))
        row = pd.concat([pct.loc[d, sq.INDICATORS], s.loc[d, SETTING]]).to_numpy(float)
        worst = max(worst, float(np.abs(row - data["raw"][i]).max()))
    reach = 0
    block = data["block"]
    for b in range(int(block.max()) + 1):
        rest = [k for k in range(int(block.max()) + 1) if k != b]
        rows = np.flatnonzero(train_rows(block, [b], rest))
        for h in range(1, sq.H + 1):
            later = rows + h
            reach += int((block[later[later < len(block)]] == b).sum())
    return {
        "dates": dates,
        "largest_difference": worst,
        "labels_into_a_scored_block": reach,
    }


def run_controls(data: dict, workers: int = 8, worlds: int = WORLDS) -> pd.DataFrame:
    from joblib import Parallel, delayed

    jobs = [
        (k, s, m)
        for m in ("trees", "linear")
        for k in ("noise", "moved", "planted")
        for s in range(worlds)
    ]
    rows = Parallel(n_jobs=workers, verbose=1)(
        delayed(world)(k, s, data, m) for k, s, m in jobs
    )
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------- post hoc: why the planted test failed
LESSONS = (4, 8, 16, 24)


def scatter(count: int, data: dict, rng) -> list[int]:
    """Start rows of ``count`` planted squeezes, one after the other, at least 64 sessions apart; 60% on a ripe day."""
    room = len(data["y"]) - max(s.span for s in data["shapes"]) - 1
    free = np.ones(room, bool)
    starts: list[int] = []
    for _ in range(count):
        ripe = np.flatnonzero(data["ripe"][:room] & free)
        pool = ripe if rng.random() < 0.6 and len(ripe) else np.flatnonzero(free)
        s = int(rng.choice(pool))
        starts.append(s)
        free[max(0, s - 63) : s + 64] = False
    return starts


def told_gate(data: dict) -> np.ndarray:
    """A gate that was told the planted pattern: out on a ripe day, back when the two readings average under 0.50."""
    two = data["x"][:, :2].mean(axis=1)  # the VIX curve's and the dollar's reading
    return sq.switch(pd.Series(data["ripe"]), pd.Series(two < sq.BACK_AT)).to_numpy()


def fairness(data: dict, worlds: int = WORLDS) -> dict:
    """Could the planted test be passed at all? The gate that was told the pattern, on the control's own worlds, and the
    share of planted squeezes that really begin on a ripe day (worlds with squeezes too close together are redrawn, and
    ripe days cluster). No model is fitted."""
    told, n = told_gate(data), len(data["y"])
    wins, share = 0, []
    for seed in range(worlds):
        starts = planted_starts(data, np.random.default_rng([SEED, 3, seed]))
        falls = place(data["shapes"], starts, n)[2]
        hit = int(sq.caught(told, falls).sum())
        rest = sq.shifted_counts(told, falls, runs=SHIFTS, seed=seed)
        wins += bool(hit and (rest >= hit).mean() <= 0.10)
        share.append(data["ripe"][starts].mean())
    lessons = {
        c: np.mean(
            [
                data["ripe"][scatter(c, data, np.random.default_rng([SEED, 4, c, s]))].mean()
                for s in range(worlds)
            ]
        )
        for c in LESSONS
    }  # fmt: skip
    return {
        "worlds": worlds,
        "ripe_sessions": int(data["ripe"].sum()),
        "told_gate_beats_luck_on_the_control_worlds": wins,
        "share_that_begin_on_a_ripe_day": {
            "planned": 0.6,
            "control": round(float(np.mean(share)), 2),
            "diagnostic": {str(c): round(float(v), 2) for c, v in lessons.items()},
        },
    }


def lesson(count: int, seed: int, data: dict) -> list[dict]:
    """The planted test with more squeezes to learn from. Three gates: one that was told the pattern, the trees, and
    the linear partner. No retuning: the models are those of plan §5.6."""
    rng = np.random.default_rng([SEED, 4, count, seed])
    n, shapes = len(data["y"]), [
        data["shapes"][i % len(data["shapes"])] for i in range(count)
    ]
    y, squeeze, falls = place(shapes, scatter(count, data, rng), n)
    gates = {"told": told_gate(data)}
    for which, z, makers in (
        ("trees", data["x"], [lambda d=d, m=m: trees(d, m) for d, m in CONFIGS]),
        ("linear", data["five"], [lambda: LogisticRegression(C=1.0, max_iter=2000)]),
    ):
        gates[which] = gate(
            nested(z, y, squeeze, data["block"], data["budget"], makers)
        )
    rows = []
    for k, out in gates.items():
        hit = int(sq.caught(out, falls).sum())
        rest = sq.shifted_counts(out, falls, runs=SHIFTS, seed=seed)
        rows.append(
            {
                "squeezes": count,
                "gate": k,
                "caught": hit / count,
                "p": float((rest >= hit).mean()) if hit else 1.0,
            }
        )
    return rows


def run_lessons(data: dict, workers: int = 8, worlds: int = WORLDS) -> dict:
    from joblib import Parallel, delayed

    rows = Parallel(n_jobs=workers, verbose=1)(
        delayed(lesson)(c, s, data) for c in LESSONS for s in range(worlds)
    )
    t = pd.DataFrame([r for part in rows for r in part])
    t["better"] = t["p"] <= 0.10
    g = t.groupby(["gate", "squeezes"])
    return {
        "worlds": worlds,
        "better_than_luck": {
            k: {int(c): int(v) for c, v in s.droplevel(0).items()}
            for k, s in g["better"].sum().groupby(level=0)
        },
        "share_caught": {
            k: {int(c): round(float(v), 2) for c, v in s.droplevel(0).items()}
            for k, s in g["caught"].mean().groupby(level=0)
        },
    }


def summary(t: pd.DataFrame) -> dict:
    out = {}
    for (m, k), g in t.groupby(["model", "kind"]):
        out[f"{m}_{k}"] = {
            "worlds": len(g),
            "auc_out_mean": round(float(g["auc_out"].mean()), 3),
            "auc_out_se": round(float(g["auc_out"].std() / np.sqrt(len(g))), 3),
            "auc_out_5_95": [
                round(float(v), 2) for v in g["auc_out"].quantile([0.05, 0.95])
            ],
            "auc_in_mean": round(float(g["auc_in"].mean()), 3),
            "better_than_luck": int((g["p"] <= 0.10).sum()),
            "caught_mean": round(float(g["caught"].mean()), 2),
            "alarms_mean": round(float(g["alarms"].mean()), 1),
            "share_out_mean": round(float(g["share_out"].mean()), 3),
        }
    return out


def verdicts(s: dict, leaks: dict) -> dict:
    """The lines of plan §5.7."""
    t = {
        "leaks": leaks["largest_difference"] < 1e-9
        and leaks["labels_into_a_scored_block"] == 0,
        "noise": 0.45 <= s["trees_noise"]["auc_out_mean"] <= 0.55,
        "moved_auc": 0.45 <= s["trees_moved"]["auc_out_mean"] <= 0.55,
        "moved_hits": s["trees_moved"]["better_than_luck"] <= 15,
        "planted": s["trees_planted"]["better_than_luck"] >= 50,
    }
    return {**t, "all": all(t.values())}


def main() -> None:
    import checks as ck

    ctx = ck.build_context()
    data = assemble(ctx)
    blank = int(np.isnan(data["x"]).sum())
    if blank:
        raise SystemExit(f"{blank} blank inputs")
    extra = {"lessons": run_lessons, "fairness": fairness}
    if sys.argv[1:] and sys.argv[1] in extra:
        got = extra[sys.argv[1]](data)
        (HERE / "data" / f"controls_{sys.argv[1]}.json").write_text(
            json.dumps(got, indent=1) + "\n"
        )
        print(json.dumps(got, indent=1))
        return
    leaks = leak_checks(ctx, data)
    print("leaks", leaks, flush=True)
    t = run_controls(data)
    s = summary(t)
    (HERE / "data").mkdir(exist_ok=True)
    t.round(4).to_csv(HERE / "data" / "controls_worlds.csv", index=False)
    import sklearn

    out = {
        "leaks": leaks,
        "summary": s,
        "verdicts": verdicts(s, leaks),
        "rows": int(len(data["y"])),
        "squeeze_days": int(data["y"].sum()),
        "squeezes": len(data["falls"]),
        "squeezes_by_block": [
            int(
                len(
                    {
                        data["squeeze"][i]
                        for i in np.flatnonzero((data["block"] == b) & data["y"])
                    }
                )
            )
            for b in range(7)
        ],
        "ripe_sessions": int(data["ripe"].sum()),
        "sklearn": sklearn.__version__,
    }
    (HERE / "data" / "controls.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
