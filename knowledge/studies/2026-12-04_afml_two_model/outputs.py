# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (owner decisions DX69, DX79, DX85; lead 2026-12-06).
"""G55's outputs in the shared results-page schema ``ml_deliverable/1`` (G51, docs/guides/ml_deliverable_builder.md).

No page code here: the shared builder draws the page. This module turns the study's own arrays into the
builder's files, one run folder per label (``l_cash``, ``l_drift``):

- model one's out-of-sample events per model type (``oos_m1_<model>``, with each ETF's past class shares as the
  base-rate reference) and model two's signals (``oos_m2_<model>``);
- the plan's step-5 position rule (direction sign(P(+1) - P(-1)); bet size 2 Phi(z) - 1; the mean over the signals
  still in play; equal risk with a 5% floor; the main book trades at the week's last close), each book's unscaled
  daily series, its weights and per-asset contributions (contributions + rf = total);
- per-asset returns, the assets table, SPY's key events (DX69) from the run's own SPY series;
- importance with its 95% interval, the B5 noise band (median and 95% quantile of the shuffled-label values) and
  the controls' "below detection power" marks; the controls' reference values; the derivation panel;
- the Lo (2008) split of each book's mean excess return into static tilt and timing (``extra_stats``, and by
  class in ``extra_tables``).

Nothing here fits a model on real data or reads a result. ``smoke`` proves the writer on made-up data (the real
model-one code on ``controls_items.made_up_built``; model two's q is made up) and writes only to the folder it is
given. ``selftest`` checks the position rule against ``controls_items.timing_sharpe`` and the base-rate reference
against DX82's predictor (``diag_negative.base_rate``).

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/outputs.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/outputs.py smoke <folder>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import diag_negative as diag
import features_e
import model_two
import negative_dx82
import numpy as np
import pandas as pd
import panel
import walk
from scipy.stats import norm

from alpha_research.backtests.reporting.ml_deliverable.events import make_events
from alpha_research.backtests.reporting.ml_deliverable.schema import SCHEMA

CLASSES = (-1, 0, 1)
SLIP_BPS = 5.0  # plan s.5 (G52 s.16): slippage on each trade, of the traded value
BORROW = 0.005  # plan s.5: borrow fee a year on the short weight
RUNS = {"cash": "l_cash", "drift": "l_drift"}
LABEL_NAMES = {
    "cash": "L-cash：持有期内超过现金的累计收益先碰哪道障碍",
    "drift": "L-drift：超过该 ETF 自身漂移线的部分先碰哪道障碍（纯择时）",
}
MODELS = {"logistic": "逻辑回归", "hgb": "HGB"}
FAMILY_NAMES = {
    "A": "A 动量与趋势",
    "B": "B 套息与价值",
    "C": "C 横截面排名",
    "D": "D 结构突变与熵",
    "E": "E 市场层面",
    "F": "F 资产类别",
    "H": "H ETF 效应",
    "I": "I 周期",
    "J": "J 季节",
}
FIELDS = ("direction", "q", "size", "target_weight", "sigma")
LO_NOTE = "平均超额收益 = 静态倾斜（平均权重 × 平均超额收益）+ 择时（权重与次日超额收益的协方差），未扣成本。"
# DX85: G55's own plain-words line for the two model panels (the other panels take the guide's entries for now)
INTUITION = {
    "auc": "随机抽一个后来涨了的样本和一个后来跌了的样本，模型给前者打分更高的概率，0.5 等于抛硬币。"
    "主读数在同一只 ETF、同一测试年内比较（DX82），负对照线是 0.49 到 0.51（打乱标签 60 次）。"
    "“只知道各 ETF 过去类别份额”一行在这个读法下按构造是 0.5（份额一年内不变），查的是统计量本身而不是模型；"
    "shuffled_full 是完整模型在打乱标签上的值，只作参照，不设线。",
    "importance": "把一组特征打乱，看模型在没见过的数据上成绩掉多少；掉得多，说明模型真的在用它。"
    "只读样本外：一列纯噪声，HGB 在样本内 20 次全被读成有用，样本外 0 次（见下面的 B2 表）。"
    "黑色竖线是标签打乱 20 次时同一组掉分的 95% 分位（B5 噪声带），柱子要高过它才算比噪声大。",
}
NOISE_SHAPES = {"date": "随日期变化（同一天各 ETF 相同）", "etf": "随 ETF 变化（同一只 ETF 各天相同）"}


def iso(index) -> np.ndarray:
    return pd.DatetimeIndex(index).strftime("%Y-%m-%d").to_numpy()


def dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


# --- the position rule (plan s.5, s.6) ---


def side(p: np.ndarray) -> np.ndarray:
    """Model one's direction (plan s.6): sign(P(+1) - P(-1)), 0 on a tie; ``p`` is events x 3 in class order."""
    return np.sign(p[:, 2] - p[:, 0])


def bet_size(q: np.ndarray) -> np.ndarray:
    """AFML snippet 10.1 (plan s.5): z = (q - 0.5) / sqrt(q (1 - q)), m = 2 Phi(z) - 1 when q > 0.5, else 0."""
    q = np.clip(np.asarray(q, float), 1e-9, 1 - 1e-9)
    return np.where(q > 0.5, 2 * norm.cdf((q - 0.5) / np.sqrt(q * (1 - q))) - 1, 0.0)


def in_play(ev: pd.DataFrame, value: np.ndarray, shape: tuple) -> np.ndarray:
    """AFML 10.4 (plan s.5): at each close and ETF, the mean of ``value`` over the signals still in play, born at
    or before that close with the barrier not yet touched (positions p0 <= p < p1); NaN where none.
    """
    total, count = np.zeros(shape), np.zeros(shape)
    for p0, p1, c, v in zip(ev["p0"], ev["p1"], ev["col"], value):
        total[p0:p1, c] += v
        count[p0:p1, c] += 1
    with np.errstate(invalid="ignore"):
        return np.where(count > 0, total / np.maximum(count, 1), np.nan)


def equal_risk(a: np.ndarray, sigma: np.ndarray, eligible: np.ndarray) -> np.ndarray:
    """Plan s.5: w = (a / s) / sum_j (1 / s_j) over the day's eligible ETFs, s = max(annual sigma, 5%); |a| <= 1
    keeps the total gross at or below 1, no leverage."""
    s = np.maximum(sigma * np.sqrt(base.YEAR), items.VOL_FLOOR)
    with np.errstate(invalid="ignore", divide="ignore"):
        inverse = np.where(eligible, 1 / s, 0.0)
    return np.nan_to_num(
        np.nan_to_num(a)
        * inverse
        / np.maximum(inverse.sum(axis=1, keepdims=True), 1e-12)
    )


def weekly(w: np.ndarray, cal: pd.DatetimeIndex) -> np.ndarray:
    """The main book (plan s.5) trades only at the week's last close, to that day's target, and holds it."""
    week = cal.to_period("W")
    last = np.append(week[1:] != week[:-1], True)
    return (
        pd.DataFrame(np.where(last[:, None], w, np.nan)).ffill().fillna(0.0).to_numpy()
    )


def account(
    held: np.ndarray, ret: np.ndarray, rf: np.ndarray, start: int, commission=None
) -> dict:
    """A book's unscaled daily series from position ``start``: weights set at close p are held over day p + 1.
    An asset's contribution = w (r - rf) - slippage on the trade at close p - borrow on its short weight (and the
    caller's commission, NAV fractions); total = rf + the contributions (freed cash and short proceeds earn the
    T-bill rate). The book is flat before ``start``."""
    h, x, f = held[start:-1], ret[start + 1 :], rf[start + 1 :]
    assert not (np.isnan(x) & (h != 0)).any(), "a held weight on a day without a return"
    trade = np.abs(np.diff(h, axis=0, prepend=np.zeros((1, h.shape[1]))))
    cost = trade * SLIP_BPS / 1e4 + np.maximum(-h, 0.0) * BORROW / base.YEAR
    if commission is not None:
        cost = cost + commission
    contrib = h * (np.nan_to_num(x) - f[:, None]) - cost
    return {
        "held": h,
        "contrib": contrib,
        "total": f + contrib.sum(axis=1),
        "gross": np.abs(h).sum(axis=1),
        "net": h.sum(axis=1),
        "cost": cost.sum(axis=1),
    }


def lo_split(h: np.ndarray, x: np.ndarray) -> tuple:
    """Lo (2008), per asset and a year: static tilt mean(w) mean(x) and timing cov(w, x) (population), x = r - rf
    of the day after the weight was set. Together they are the book's mean excess return before costs.
    """
    x = np.nan_to_num(x)
    static = h.mean(axis=0) * x.mean(axis=0) * base.YEAR
    timing = ((h - h.mean(axis=0)) * (x - x.mean(axis=0))).mean(axis=0) * base.YEAR
    return static, timing


# --- the builder's tables ---


def past_shares(ev: pd.DataFrame, cal: pd.DatetimeIndex) -> np.ndarray:
    """The page's base-rate reference, as in DX82's check (``diag_negative.base_rate``): each ETF's class shares
    over the labels the walk-forward trains on in the event's test year (ended before the year start less the
    embargo), the shares over all ETFs where it has none. Fixed within the year, so the AUC within ETF x test
    year reads 0.5 by construction. Shares as of t0 would be biased far below 0.5 under that statistic (0.22 on
    made-up random walks): a running mean of a stratum's own labels moves against the rest of the stratum.
    """
    y, col = ev["y"].to_numpy(), ev["col"].to_numpy()
    year = ev["t0"].dt.year.to_numpy()
    out = np.full((len(ev), len(CLASSES)), np.nan)
    for target in np.unique(year):
        train = (ev["p1"] < walk.year_start(cal, target) - walk.EMBARGO).to_numpy()
        if not train.any():
            continue
        onehot = pd.DataFrame({c: y[train] == c for c in CLASSES}, dtype=float)
        share = onehot.groupby(col[train]).mean()
        test = year == target
        out[test] = share.reindex(col[test]).fillna(onehot.mean()).to_numpy()
    return out


def oos_m1(ev: pd.DataFrame, p: np.ndarray, cal: pd.DatetimeIndex) -> pd.DataFrame:
    """Model one's out-of-sample events: t0, ETF, class, uniqueness weight, test year, the three probabilities."""
    have = ~np.isnan(p).any(axis=1)
    e, base_rate = ev[have], past_shares(ev, cal)[have]
    assert not np.isnan(
        base_rate
    ).any(), "an out-of-sample event without a finished past label"
    out = pd.DataFrame(
        {
            "date": iso(e["t0"]),
            "asset": e["ticker"].to_numpy(),
            "y": e["y"].to_numpy(int),
            "weight": e["uniq"].to_numpy(float),
            "test_year": e["t0"].dt.year.to_numpy(),
        }
    )
    for j, c in enumerate(CLASSES):
        out[f"p__{c}"] = p[have, j]
    for j, c in enumerate(CLASSES):
        out[f"ref_base__{c}"] = base_rate[:, j]
    return out


def oos_m2(s: pd.DataFrame, q: np.ndarray) -> pd.DataFrame:
    """Model two's signals: t0, ETF, meta label, q, the return-attribution weight (plan s.4), test year."""
    return pd.DataFrame(
        {
            "date": iso(s["t0"]),
            "asset": s["ticker"].to_numpy(),
            "y": s["meta"].to_numpy(int),
            "q": np.asarray(q, float),
            "weight": s["w"].to_numpy(float),
            "test_year": s["t0"].dt.year.to_numpy(),
        }
    )


def long_rows(dates, tickers, keep: np.ndarray, columns: dict) -> pd.DataFrame:
    """Long rows (date, asset, *columns) of dates x assets arrays where ``keep``."""
    i, j = np.nonzero(keep)
    out = {"date": np.asarray(dates)[i], "asset": np.asarray(tickers)[j]}
    out |= {name: np.asarray(a)[i, j] for name, a in columns.items()}
    return pd.DataFrame(out)


def importance_table(
    read: pd.DataFrame, noise: pd.DataFrame, below: set, notes=None
) -> pd.DataFrame:
    """``read``: model, group, value, lo, hi (out of sample); ``noise``: model, group, draw, value (B5, the same
    groups on shuffled labels). The band is the shuffled values' median and 95% quantile, as in
    ``negative_dx82.b5_summary``; ``below``: the groups the controls marked below detection power.
    """
    band = (
        noise.groupby(["model", "group"])["value"]
        .agg(noise_median="median", noise_p95=lambda v: float(np.quantile(v, 0.95)))
        .reset_index()
    )
    t = read.merge(band, on=["model", "group"], how="left", validate="one_to_one")
    parts = t["group"].str.split(":", n=1, expand=True)
    t["level"] = parts[0]
    t["name"] = np.where(
        parts[0] == "family", parts[1].map(FAMILY_NAMES).fillna(parts[1]), parts[1]
    )
    t["below_power"] = t["group"].isin(below)
    t["note"] = t["group"].map(notes or {}).fillna("")
    cols = [
        "model",
        "level",
        "name",
        "value",
        "lo",
        "hi",
        "noise_median",
        "noise_p95",
        "below_power",
        "note",
    ]
    return t[cols]


def b2_table(label: str) -> dict:
    """Step 8 B2 as recorded (data/controls_planted_insample_summary.csv): how often one column of pure noise reads
    as useful (95% lower bound above 0), in sample and out of sample, 20 draws; an ``extra_tables`` entry.
    """
    r = pd.read_csv(base.HERE / "data" / "controls_planted_insample_summary.csv")
    r = r[r["label"] == label]
    frame = pd.DataFrame(
        {
            "噪声列": r["kind"].map(NOISE_SHAPES),
            "模型": r["model"].map(MODELS),
            "样本内读成有用": [f"{a}/{n}" for a, n in zip(r["in_lo_above_0"], r["draws"])],
            "样本外读成有用": [f"{a}/{n}" for a, n in zip(r["out_lo_above_0"], r["draws"])],
            "样本内平均掉分": r["in_mean"].map("{:.4f}".format),
            "样本外平均掉分": r["out_mean"].map("{:.4f}".format),
        }
    )
    return {
        "file": "b2_insample.csv",
        "frame": frame,
        "title": "B2：一列纯噪声被读成“有用”的次数（95% 下限在 0 之上），样本内与样本外",
        "note": "样本内的重要性会把纯噪声读成有用，所以本页只读样本外的重要性（计划第 8 步 B2）。",
    }


def spy_close(daily: pd.DataFrame) -> pd.Series:
    """The run's SPY series as a total-return index on its closes (the close before the first return first)."""
    closes = [daily["position_date"].iloc[0], *daily["date"]]
    value = np.concatenate([[1.0], np.cumprod(1 + daily["spy__total"].to_numpy(float))])
    return pd.Series(value, index=pd.DatetimeIndex(closes))


def write_run(folder: Path, market: dict, run: dict) -> pd.DataFrame:
    """One run folder (a label). ``market``: cal, tickers, assets, ret, rf, eligible, spy (ticker), start.
    ``run``: run_id, title, label, books [{id, name, reference, held, fields}], m1 / m2 {model: frame},
    references, importance, below [{what, where}], derivation, case_books, notes_lo. Returns the daily frame.
    """
    folder.mkdir(parents=True, exist_ok=True)
    cal, tickers, start = market["cal"], market["tickers"], market["start"]
    ret, rf, eligible = market["ret"], market["rf"], market["eligible"]
    pos, dates = iso(cal[start:-1]), iso(cal[start + 1 :])
    x = ret[start + 1 :] - rf[start + 1 :, None]
    daily = {"date": dates, "position_date": pos, "rf": rf[start + 1 :]}
    lo, by_class = [], []
    cls = market["assets"].set_index("asset").loc[tickers, "class"].to_numpy()
    for b in run["books"]:
        acc = account(b["held"], ret, rf, start)
        for key in ("total", "gross", "net", "cost"):
            daily[f"{b['id']}__{key}"] = acc[key]
        h = acc["held"]
        fields = {f: v[start:-1] for f, v in b["fields"].items()}
        long_rows(pos, tickers, h != 0, {"weight": h, **fields}).to_parquet(
            folder / f"weights_{b['id']}.parquet", index=False
        )
        long_rows(
            dates, tickers, acc["contrib"] != 0, {"contribution": acc["contrib"]}
        ).to_parquet(folder / f"contrib_{b['id']}.parquet", index=False)
        static, timing = lo_split(h, x)
        lo.append({"book": b["id"], "static": static.sum(), "timing": timing.sum()})
        for c in dict.fromkeys(cls):
            by_class.append(
                {
                    "组合": b["name"],
                    "资产类别": c,
                    "倾斜（年化）": f"{static[cls == c].sum():.2%}",
                    "择时（年化）": f"{timing[cls == c].sum():.2%}",
                }
            )
    spy = ret[:, tickers.index(market["spy"])]
    with np.errstate(invalid="ignore"):
        ew = np.nanmean(np.where(eligible[:-1], ret[1:], np.nan), axis=1)
    daily |= {"spy__total": spy[start + 1 :], "spy__gross": 1.0, "spy__net": 1.0}
    daily |= {
        "equal_weight__total": ew[start:],
        "equal_weight__gross": 1.0,
        "equal_weight__net": 1.0,
    }
    daily["n_eligible"] = eligible[start:-1].sum(axis=1)
    daily = pd.DataFrame(daily)
    daily.to_csv(folder / "daily.csv.gz", index=False, float_format="%.12g")
    market["assets"].to_csv(folder / "assets.csv", index=False)
    have = ~np.isnan(ret[start + 1 :])
    long_rows(dates, tickers, have, {"ret": ret[start + 1 :]}).to_parquet(
        folder / "asset_returns.parquet", index=False
    )
    for m, frame in run["m1"].items():
        frame.to_parquet(folder / f"oos_m1_{m}.parquet", index=False)
    for m, frame in run["m2"].items():
        frame.to_parquet(folder / f"oos_m2_{m}.parquet", index=False)
    run["references"].to_csv(folder / "references.csv", index=False)
    run["importance"].to_csv(folder / "importance.csv", index=False)
    pd.DataFrame(lo).to_csv(folder / "lo_split.csv", index=False, float_format="%.10g")
    tables = [
        {
            "file": "lo_by_class.csv",
            "frame": pd.DataFrame(by_class),
            "title": "Lo (2008) 分解，按资产类别",
            "note": LO_NOTE,
        },
        *run.get("tables", []),
    ]
    for t in tables:
        t["frame"].to_csv(folder / t["file"], index=False)
    (folder / "derivation.json").write_text(dump(run["derivation"]), encoding="utf-8")
    meta = {
        "run_id": run["run_id"],
        "title": run["title"],
        "label": run["label"],
        "model": "模型一（三分类）与模型二（下注大小）：" + "、".join(MODELS.values()),
        "window": {"start": pos[0], "end": dates[-1]},
        "books": [{k: b[k] for k in ("id", "name", "reference")} for b in run["books"]],
        "benchmarks": [
            {"id": "spy", "name": "SPY"},
            {"id": "equal_weight", "name": "等权持有（当天合格的 ETF）"},
        ],
        "heat_scale": "slot",
        "position_fields": list(FIELDS),
        "case_books": run["case_books"],
        "sample_every": 5,
        "below_detection_power": run["below"],
        "models": [{"id": k, "name": v} for k, v in MODELS.items()],
        "classes": list(CLASSES),
        "bet_probability": "m2",
        "f1_threshold": 0.5,
        "extra_stats": {
            "file": "lo_split.csv",
            "columns": {
                "static": {"label": "倾斜（Lo 2008，年化，未扣成本）", "format": "pct2"},
                "timing": {"label": "择时（Lo 2008，年化，未扣成本）", "format": "pct2"},
            },
        },
        "extra_tables": [{k: t[k] for k in ("file", "title", "note")} for t in tables],
    }
    (folder / "run.json").write_text(dump(meta), encoding="utf-8")
    return daily


def write_deliverable(
    folder: Path, runs: list, title: str, notes: list, spy: pd.Series, intuition=None
) -> None:
    """deliverable.json and events.json (DX69: SPY's falls of 15% or more, from the run's SPY series alone)."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "events.json").write_text(dump(make_events(spy)), encoding="utf-8")
    config = {
        "schema": SCHEMA,
        "kind": "ml",
        "title": title,
        "runs": runs,
        "notes": notes,
    }
    if intuition:
        config["intuition"] = intuition
    (folder / "deliverable.json").write_text(dump(config), encoding="utf-8")


def derivation(ex: dict) -> dict:
    """The derivation panel: the rule's steps and one worked example (``ex`` from ``example``)."""
    return {
        "timing": "t 日的目标只用 t 日收盘及以前的数据；主组合只在每周最后一个交易日收盘成交到当天的目标，"
        "从下一个交易日起持有，两次成交之间权重不变。",
        "steps": [
            {
                "name": "模型一给方向",
                "latex": r"d = \mathrm{sign}\left(P(+1) - P(-1)\right)",
                "numbers": f"例：P(+1) = {ex['p_up']:.3f}，P(−1) = {ex['p_down']:.3f}，d = {ex['d']:+.0f}",
                "plain": "涨的概率比跌的大就做多，反之做空，相等不下注。",
            },
            {
                "name": "模型二定下注大小",
                "latex": r"z = \frac{q - 0.5}{\sqrt{q(1-q)}},\quad m = \max\left(2\Phi(z) - 1,\ 0\right)",
                "numbers": f"例：q = {ex['q']:.3f}，z = {ex['z']:.3f}，m = {ex['m']:.3f}",
                "plain": "模型二越有把握方向是对的，下注越大；不到五成把握就不下。它只定大小，从不翻方向。",
            },
            {
                "name": "在场信号取平均",
                "latex": r"a_{i,t} = \frac{1}{|A_{i,t}|} \sum_{s \in A_{i,t}} d_s m_s",
                "numbers": f"例：在场 {ex['n']} 个信号，a = {ex['a']:+.3f}",
                "plain": "每天都出一个新信号，持有期内还没碰障碍的信号都算在场；仓位跟着它们的平均走，不跟最新一个。",
            },
            {
                "name": "等风险缩放",
                "latex": r"w_{i,t} = \frac{a_{i,t} / \tilde\sigma_{i,t}}{\sum_j 1/\tilde\sigma_{j,t}},"
                r"\quad \tilde\sigma = \max(\sigma, 5\%)",
                "numbers": f"例：σ = {ex['sigma']:.1%}，σ̃ = {ex['sigma_f']:.1%}，"
                f"当天 {ex['n_elig']} 只合格 ETF 的 Σ1/σ̃ = {ex['inv_sum']:.1f}",
                "plain": "波动大的 ETF 给小仓位，各只承担的风险大致相同；总敞口不超过 1，不加杠杆。",
            },
        ],
        "example": {
            "asset": ex["asset"],
            "date": ex["date"],
            "rows": [
                ["最新信号 P(+1)", f"{ex['p_up']:.3f}"],
                ["最新信号 P(−1)", f"{ex['p_down']:.3f}"],
                ["方向 d", f"{ex['d']:+.0f}"],
                ["模型二 q", f"{ex['q']:.3f}"],
                ["下注大小 m", f"{ex['m']:.3f}"],
                ["在场信号数", str(ex["n"])],
                ["平均 a", f"{ex['a']:+.3f}"],
                ["年化波动 σ / σ̃", f"{ex['sigma']:.1%} / {ex['sigma_f']:.1%}"],
                ["目标权重", f"{ex['w']:+.2%} NAV"],
            ],
        },
        "exposure": ex["exposure"],
    }


def example(ev, p, q_of, a, w, sigma, eligible, cal, tickers, pos) -> dict:
    """The worked example at close ``pos``: the ETF with the largest target there, its newest signal's numbers."""
    c = int(np.argmax(np.abs(w[pos])))
    rows = ev[
        (ev["col"] == c) & (ev["p0"] <= pos) & (ev["p1"] > pos) & ~np.isnan(p[:, 0])
    ]
    newest = rows.index[rows["p0"] == pos][0]
    q = q_of.get(newest, 0.5)
    s = sigma[pos, c] * np.sqrt(base.YEAR)
    s_f = np.maximum(sigma[pos] * np.sqrt(base.YEAR), items.VOL_FLOOR)
    return {
        "asset": tickers[c],
        "date": iso(cal[pos : pos + 1])[0],
        "p_up": p[newest, 2],
        "p_down": p[newest, 0],
        "d": side(p[newest : newest + 1])[0],
        "q": q,
        "z": (q - 0.5) / np.sqrt(q * (1 - q)),
        "m": float(bet_size([q])[0]),
        "n": len(rows),
        "a": a[pos, c],
        "sigma": s,
        "sigma_f": max(s, items.VOL_FLOOR),
        "n_elig": int(eligible[pos].sum()),
        "inv_sum": float((1 / s_f[eligible[pos]]).sum()),
        "w": w[pos, c],
    }


# --- checks and the smoke run (made-up data only) ---


def selftest() -> None:
    """The rule against controls_items.timing_sharpe; bet size; in-play means; the accounting identity."""
    built = items.made_up_built(n=900, k=8)
    data = built["data"]
    ev = base.events(data, "cash", built["classes"])
    rng = np.random.default_rng(0)
    ev["side"] = rng.choice([-1.0, 0.0, 1.0], len(ev))
    cal = data["tr"].index
    a = np.nan_to_num(in_play(ev, ev["side"].to_numpy(), data["tr"].shape))
    held = weekly(
        equal_risk(a, data["sigma"].to_numpy(), data["eligible"].to_numpy()), cal
    )
    start = int(ev["p0"].min())
    r = np.nan_to_num(data["excess"].to_numpy())[start + 1 :]
    h = held[start:-1]
    daily = ((h - h.mean(axis=0)) * (r - r.mean(axis=0))).sum(axis=1)
    mine = daily.mean() / daily.std() * np.sqrt(base.YEAR)
    assert abs(mine - items.timing_sharpe(built, ev)) < 1e-12, (
        mine,
        items.timing_sharpe(built, ev),
    )
    assert np.abs(held).sum(axis=1).max() <= 1 + 1e-12
    assert bet_size([0.5])[0] == 0 and bet_size([0.3])[0] == 0
    assert abs(bet_size([0.6])[0] - (2 * norm.cdf(0.1 / np.sqrt(0.24)) - 1)) < 1e-15
    toy = pd.DataFrame({"p0": [0, 1], "p1": [3, 2], "col": [0, 0]})
    got = in_play(toy, np.array([1.0, -0.5]), (4, 1))[:, 0]
    assert np.allclose(got[:3], [1.0, 0.25, 1.0]) and np.isnan(got[3])
    ret = data["tr"].pct_change(fill_method=None).to_numpy()
    rf = np.full(len(cal), 0.0001)
    acc = account(held, ret, rf, start)
    assert np.allclose(
        acc["contrib"].sum(axis=1) + rf[start + 1 :], acc["total"], atol=1e-15
    )
    flat = account(np.zeros_like(held), ret, rf, start)
    assert np.allclose(flat["total"], rf[start + 1 :])
    static, timing = lo_split(h, ret[start + 1 :] - rf[start + 1 :, None])
    gross_mean = (
        (h * np.nan_to_num(ret[start + 1 :] - rf[start + 1 :, None])).sum(axis=1).mean()
    )
    assert abs(static.sum() + timing.sum() - gross_mean * base.YEAR) < 1e-12
    # the base-rate reference is DX82's predictor: same +1 share among +1 and -1, and 0.5 within ETF x year
    first = cal[-1].year - 1
    shares = past_shares(ev, cal)
    test = (ev["t0"].dt.year >= first).to_numpy()
    up = shares[:, 2] / (shares[:, 2] + shares[:, 0])
    assert np.allclose(up[test], diag.base_rate(ev, cal, first)[test], atol=1e-12)
    auc = negative_dx82.within_etf_year_auc(
        ev["col"].to_numpy()[test],
        ev["t0"].dt.year.to_numpy()[test],
        ev["y"].to_numpy()[test],
        (shares[:, 2] - shares[:, 0])[test],
        ev["uniq"].to_numpy()[test],
    )[0]
    assert abs(auc - 0.5) < 1e-12, auc
    print("outputs selftest ok")


def fake_calendar(cal: pd.DatetimeIndex) -> pd.DataFrame:
    """Made-up FOMC / CPI / payroll days every 28 days, as in model_two.smoke."""
    days = pd.date_range(cal[0], cal[-1], freq="28D")
    events = pd.DataFrame(
        {"id": np.resize(features_e.EVENTS, len(days)), "scheduled": True, "day": days}
    )
    return model_two.to_next(cal, events)


def smoke(out: str) -> None:
    """The whole writer on made-up data, both labels: model one's real code, a made-up q, the builder's files."""
    folder = Path(out) / "deliverable"
    built = items.made_up_built()
    data = built["data"]
    cal, tickers = data["tr"].index, list(data["tr"].columns)
    shape = data["tr"].shape
    rf = np.full(len(cal), 0.00008)
    data["rf"] = pd.Series(rf, index=cal)
    data.update(base.derive(data["tr"], data["rf"]))
    ret = data["tr"].pct_change(fill_method=None).to_numpy()
    sigma, eligible = data["sigma"].to_numpy(), data["eligible"].to_numpy()
    first = cal[-1].year - 2
    start = int(cal.searchsorted(pd.Timestamp(f"{first}-01-01")))
    calendar = fake_calendar(cal)
    names = {"a": "甲类", "b": "乙类", "c": "丙类"}
    assets = pd.DataFrame(
        {
            "asset": tickers,
            "name": [f"合成 {t}" for t in tickers],
            "class": [names[built["classes"][t]] for t in tickers],
            "class_order": ["abc".index(built["classes"][t]) for t in tickers],
        }
    )
    market = {
        "cal": cal,
        "tickers": tickers,
        "assets": assets,
        "ret": ret,
        "rf": rf,
        "eligible": eligible,
        "spy": "E12",  # the made-up series with SPY-like volatility
        "start": start,
    }
    mom = data["tr"].div(data["tr"].shift(base.YEAR)).sub(1).to_numpy()
    tsmom_target = equal_risk(np.nan_to_num(np.sign(mom)), sigma, eligible)
    sig_year = sigma * np.sqrt(base.YEAR)
    rng = np.random.default_rng(55)
    daily = None
    for label in base.LABELS:
        ev = base.events(data, label, built["classes"])
        trees, linear = panel.matrices(built, ev)
        probs = items.walk_forward({"logistic": linear, "hgb": trees}, ev, cal, first)
        books, m1, m2 = [], {}, {}
        exposure, ex = [], None
        for kind, p in probs.items():
            have = ~np.isnan(p).any(axis=1)
            d = np.where(have, side(np.nan_to_num(p)), 0.0)
            s, _, _ = model_two.frame(built, ev, p, calendar, spy="E12")
            keep = np.flatnonzero(d != 0)
            for key in ("p0", "col"):
                assert (s[key].to_numpy() == ev[key].to_numpy()[keep]).all(), key
            # made up: the real model two's walk-forward has not run; noise around 0.5, no skill
            q = np.clip(0.5 + rng.normal(0, 0.1, len(s)), 0.02, 0.98)
            m1[kind], m2[kind] = oos_m1(ev, p, cal), oos_m2(s, q)
            size = np.zeros(len(ev))
            size[keep] = bet_size(q)
            qv = np.full(len(ev), np.nan)
            qv[keep] = q
            e = ev[have]
            direction = in_play(e, d[have], shape)
            sized = in_play(e, (d * size)[have], shape)
            q_mean = in_play(ev.iloc[keep], q, shape)
            fields = {
                "direction": direction,
                "q": q_mean,
                "size": in_play(e, size[have], shape),
                "sigma": sig_year,
            }
            for book, a, name in (
                (f"m1_{kind}", direction, f"模型一，等大小（{MODELS[kind]}）"),
                (f"m1m2_{kind}", sized, f"模型一 + 模型二定大小（{MODELS[kind]}）"),
            ):
                target = equal_risk(a, sigma, eligible)
                books.append(
                    {
                        "id": book,
                        "name": name,
                        "reference": f"m1_{kind}"
                        if book.startswith("m1m2")
                        else "equal_weight",
                        "held": weekly(target, cal),
                        "fields": {**fields, "target_weight": target},
                    }
                )
            if kind == "logistic":
                t1, t2 = (
                    np.abs(equal_risk(x, sigma, eligible)).sum(axis=1)[start:-1].mean()
                    for x in (direction, sized)
                )
                exposure = [
                    {"step": "模型一方向，等风险（逐日目标）", "avg_gross": round(float(t1), 4)},
                    {"step": "加模型二下注大小（逐日目标）", "avg_gross": round(float(t2), 4)},
                    {
                        "step": "只在每周最后一个收盘成交（主组合）",
                        "avg_gross": round(
                            float(
                                np.abs(books[-1]["held"]).sum(axis=1)[start:-1].mean()
                            ),
                            4,
                        ),
                    },
                ]
                week = cal.to_period("W")
                fridays = np.flatnonzero(np.append(week[1:] != week[:-1], True))
                pos = int(fridays[np.searchsorted(fridays, (start + len(cal)) // 2)])
                target = equal_risk(sized, sigma, eligible)
                ex = example(
                    ev,
                    p,
                    dict(zip(keep, q)),
                    np.nan_to_num(sized),
                    target,
                    sigma,
                    eligible,
                    cal,
                    tickers,
                    pos,
                )
        books.append(
            {
                "id": "tsmom",
                "name": "G52 式不加门控的时序动量（合成）",
                "reference": "equal_weight",
                "held": weekly(tsmom_target, cal),
                "fields": {
                    "direction": np.sign(mom),
                    "target_weight": tsmom_target,
                    "sigma": sig_year,
                },
            }
        )
        ex["exposure"] = exposure
        # B5's groups (negative_dx82.groups); the made-up market columns sit in family E, as the real ones do
        fam = negative_dx82.model_families()
        of = {n: fam.get(n) or ("F" if n.startswith("class_") else "E") for n in trees}
        groups = [f"family:{k}" for k in sorted(set(of.values()))]
        groups += [f"feature:{n}" for n in trees]
        read = pd.DataFrame(
            [
                {"model": m, "group": g, "value": v, "lo": v - 0.004, "hi": v + 0.004}
                for m in MODELS
                for g, v in zip(groups, rng.uniform(0, 0.01, len(groups)))
            ]
        )
        noise = pd.DataFrame(
            [
                {"model": m, "group": g, "draw": k, "value": abs(rng.normal(0, 0.002))}
                for m in MODELS
                for g in groups
                for k in range(negative_dx82.REF_DRAWS)
            ]
        )
        below = {g for g in groups if g in ("family:H", "family:I")}
        refs = pd.DataFrame(
            [
                {
                    "model": m,
                    "metric": "auc_within",
                    "reference": "shuffled",
                    "value": 0.5,
                    "sd": 0.004,
                    "n_draws": 60,
                    "note": "DX82 第三版负对照（合成数字）：不含 etf_effect，线 0.49–0.51",
                }
                for m in MODELS
            ]
            + [
                {
                    "model": m,
                    "metric": "auc_within",
                    "reference": "shuffled_full",
                    "value": 0.51,
                    "sd": 0.006,
                    "n_draws": 20,
                    "note": "完整模型洗牌（合成数字）：只作参照，不设线",
                }
                for m in MODELS
            ]
        )
        run = {
            "run_id": RUNS[label],
            "title": f"{RUNS[label]}（合成数据冒烟测试）",
            "label": LABEL_NAMES[label],
            "books": books,
            "m1": m1,
            "m2": m2,
            "references": refs,
            "importance": importance_table(read, noise, below),
            "below": [
                {
                    "what": "(H) ETF 效应族",
                    "where": "第 8 步链条：种入效应两种模型检出 0/20、3/20，线 16/20",
                },
                {"what": "(I) 周期族", "where": "第 8 步链条：整组拿掉重训 0/20、1/20"},
            ],
            "derivation": derivation(ex),
            "case_books": ["m1_logistic", "m1m2_logistic"],
            "tables": [b2_table(label)],
        }
        daily = write_run(folder / RUNS[label], market, run)
    write_deliverable(
        folder,
        list(RUNS.values()),
        "G55 两个模型：结果页冒烟测试（合成数据，不是研究结果）",
        [
            "全部是合成数据（随机游走），用来检查 G55 的写出代码和共享页面；数字没有任何含义。",
            "模型一是本研究的真实代码在合成数据上的样本外概率；模型二的 q 是编造的（真实的模型二前推还没跑）。",
            "成本只含 5 个基点滑点和每年 0.50% 融券费；IBKR 分层佣金在真实运行时加。DX38 最短持有期：合成代码不适用。",
            "B2 表是第 8 步已记录的真实对照结果；重要性、B5 噪声带和打乱标签的参照值是编造的。",
        ],
        spy_close(daily),
        INTUITION,
    )
    print("smoke written:", folder)


if __name__ == "__main__":
    {"selftest": selftest, "smoke": smoke}[sys.argv[1]](*sys.argv[2:])
