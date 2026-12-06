# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (owner decisions DX69, DX79, DX85; lead 2026-12-06).
# 2026-12-06: the G51b fields (lead 04:05): B5 draws, controls.csv, compare.csv, reference notes, large inputs outside git.
# 2026-12-06: lead 04:30: model two's coin reference row; ``size`` (the page at real size); per-ETF view every 21
# sessions as the smoke fallback only (lead 05:06: the real page is weekly with every field, after G51c).
# 2026-12-06: lead 06:27, G51c merged: the per-ETF view is weekly with all five fields; the 21-session fallback is gone.
# 2026-12-06: owner DX87 (lead 11:15): AUC is a description beside the random-price reference (references.csv rows,
# compare.csv notes); 0.49-0.51 is the negative control's leak line only; each book's IBKR commission passed through;
# daily.csv.gz written with no gzip time (G51d).
"""G55's outputs in the shared results-page schema ``ml_deliverable/1`` (G51, docs/guides/ml_deliverable_builder.md).

No page code here: the shared builder draws the page. This module turns the study's own arrays into the
builder's files, one run folder per label (``l_cash``, ``l_drift``):

- model one's out-of-sample events per model type (with each ETF's class shares before the test year as the
  base-rate reference, DX82) and model two's signals;
- the plan's step-5 position rule (direction sign(P(+1) - P(-1)); bet size 2 Phi(z) - 1; the mean over the signals
  still in play; equal risk with a 5% floor; the main book trades at the week's last close), each book's unscaled
  daily series, its weights and per-asset contributions (contributions + rf = total);
- per-asset returns, the assets table, SPY's key events (DX69) from the run's own SPY series;
- importance with its 95% interval, the B5 noise band with every shuffled-label draw behind it
  (``importance_noise.csv``) and the controls' "below detection power" marks; the DX82 control's reference values
  with their caveats as notes (``references.csv``) and its lines (``controls.csv``); the derivation panel;
- the Lo (2008) split of each book's mean excess return into static tilt and timing (``extra_stats``, and by
  class in ``extra_tables``);
- the two labels side by side (``compare.csv``): AUC, tail statistics, the Lo split, net exposure in SPY's falls.

The large files (daily series, weights, contributions, asset returns, model outputs) carry G55's own names and go
to the run's ``inputs_dir`` outside git (G51b): ``data/ml_deliverables/g55/<run>/`` in the main checkout for the
real run. The page is committed with the builder's ``inputs_manifest.json``, never with the large files.

Nothing here fits a model on real data or reads a result. ``smoke`` proves the writer on made-up data (the real
model-one code on ``controls_items.made_up_built``; model two's q, importance, the B5 draws and the control's
per-draw rows are made up): small files to the folder it is given, large ones to this checkout's git-ignored
``data/ml_deliverables/g55_smoke/``. ``selftest`` checks the position rule against ``controls_items.timing_sharpe``,
the base-rate reference against DX82's predictor (``diag_negative.base_rate``) and the control rows against DX82's
pass rule.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/outputs.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/outputs.py smoke <folder>
"""

from __future__ import annotations

import json
import shutil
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

from alpha_research.backtests.reporting.ml_deliverable import ml_metrics
from alpha_research.backtests.reporting.ml_deliverable.events import make_events
from alpha_research.backtests.reporting.ml_deliverable.schema import GZIP, SCHEMA
from core.paths import repo_root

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
FIELDS = (
    "direction",
    "q",
    "size",
    "target_weight",
    "sigma",
)  # kept in every weights file, and every one is on the page
# The page's view per ETF keeps the last close of each calendar week, the close the main book trades at, with all
# five fields (DX79: the view at trading frequency; lead 06:27 after the builder's packing, G51c). Before G51c the
# view at every fifth session was 26,827 KB at G55's size, above the builder's 10,000 KB. The portfolio curves on
# the page stay daily.
PAGE_EVERY = "week"
LO_NOTE = "平均超额收益 = 静态倾斜（平均权重 × 平均超额收益）+ 择时（权重与次日超额收益的协方差），未扣成本。"
INPUTS = "data/ml_deliverables/g55"  # G51b: the real run's large inputs, under the main checkout (shared_root)
SMOKE_INPUTS = (
    "data/ml_deliverables/g55_smoke"  # the smoke's, under this checkout; git-ignored
)
COMPARE_STATS = (  # compare.csv rows the builder fills from each run's own statistics table (marked †)
    (
        "avg_gross",
        "平均总敞口",
        "pct",
    ),  # first: a smaller book has a smaller drawdown for that reason alone
    ("sharpe", "夏普（超额）", "num"),
    ("max_drawdown", "最大回撤", "pct"),
    ("calmar", "Calmar", "num"),
    ("beta", "对 SPY 的 beta", "num"),
    ("spy_worst5_mean", "SPY 最差 5% 交易日的平均收益", "pct2"),
    ("monthly_skew", "月收益偏度", "num"),
)
# the caveats of the reference values sit beside them on the page (references.csv note; lead 2026-12-06 04:05)
NOTE_CONTROL = (
    "DX82 第三版控制模型（不含 etf_effect），线 {:g}–{:g} 查泄漏，不是真实 AUC 的零点（DX87）；过线与否见对照表".format(
        *items.AUC_BAND
    )
)
NOTE_FULL = "完整模型，只作参照，不设线"
NOTE_WORLD = (  # DX87 (owner 2026-12-06 11:05): the AUC's own zero point, plan s.12 AV, AX, BC
    "随机价格参照：拟合好的模型原样不动，给每天所有 ETF 一起随机翻转方向的价格打分；价格里没有信号，"
    "读数离 0.5 的部分是统计量本身的偏移（计划 s.12 AV），真实 AUC 与它比，不与 0.5 比；± 为单个世界的标准差"
)
AUC_DESCRIBED = "描述（DX87），不以 0.5 为零点"
NOTE_BASE = "各 ETF 测试年开始前的类别份额，一层之内分数相同：按构造读 0.5，查的是统计量本身，不是模型"
NOTE_M2 = "本研究没有模型二的打乱标签对照；0.5 只是抛硬币的理论值，不是对照的读数"  # lead 04:30, item (d)
# DX85: G55's own plain-words lines (the other panels take the guide's entries for now)
INTUITION = {
    "auc": "随机抽一个后来涨了的样本和一个后来跌了的样本，模型给前者打分更高的概率，0.5 等于抛硬币。"
    "本研究里 AUC 只作描述（DX87）：在同一只 ETF、同一测试年内比较时，前一个事件的标签窗口正是后一个事件的特征窗口，"
    "没有信号的随机游走上也能读到 0.34 到 0.67（计划 s.12 AV），所以旁边放随机价格参照，不拿 0.5 当零点。"
    "0.49 到 0.51 只是负对照（打乱标签 60 次）查泄漏的线。择时的主读数是组合的择时项。",
    "importance": "把一组特征打乱，看模型在没见过的数据上成绩掉多少；掉得多，说明模型真的在用它。"
    "只读样本外：一列纯噪声，HGB 在样本内 20 次全被读成有用，样本外 0 次（见下面的 B2 表）。"
    "柱子上的点是标签打乱 20 次时同一组的掉分（B5 噪声带），柱子要高过这些点的 95% 分位才算比噪声大。",
    "compare": "同一套模型和仓位规则，只换标签并排看：L-cash 问持有期内跑赢现金没有，L-drift 扣掉每只 ETF 自己的漂移，只问择时。"
    "若 L-cash 的超额几乎全在 Lo 分解的倾斜项、L-drift 的择时项贴着打乱标签时的值，模型学到的只是哪些 ETF 长期上涨；"
    "每个组合的最后一行看 SPY 跌 15% 以上那几段，组合平均是净多还是净空。",
    "controls": "把标签打乱 60 次，用同一套模型和仓位规则重走一遍：标签里已没有信息，ETF × 年 AUC 应在 0.49 到 0.51 之间，"
    "择时夏普应在 ±0.25 以内；越线说明读数来自规则或统计量本身，不是模型学到的东西。",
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


def group_name(group: str) -> tuple:
    """B5's group id (``family:<letter>`` or ``feature:<column>``) as the page's level and name."""
    level, key = group.split(":", 1)
    return level, FAMILY_NAMES.get(key, key) if level == "family" else key


def importance_table(
    read: pd.DataFrame, noise: pd.DataFrame, below: set, notes=None
) -> pd.DataFrame:
    """``read``: model, group, value, lo, hi (out of sample); ``noise``: model, group, draw, value (B5, the same
    groups on shuffled labels). The band is the shuffled values' median and 95% quantile (numpy's linear rule, as
    in ``negative_dx82.b5_summary`` and the builder's check); ``below``: the groups the controls marked below
    detection power.
    """
    band = (
        noise.groupby(["model", "group"])["value"]
        .agg(noise_median="median", noise_p95=lambda v: float(np.quantile(v, 0.95)))
        .reset_index()
    )
    t = read.merge(band, on=["model", "group"], how="left", validate="one_to_one")
    t["level"], t["name"] = zip(*map(group_name, t["group"]))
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


def noise_table(noise: pd.DataFrame) -> pd.DataFrame:
    """B5's raw shuffled-label values for ``importance_noise.csv`` (G51b): model, level, name, draw, value, one row
    per group and draw, so every draw sits beside the band (lead 00:15, PR #211)."""
    level, name = zip(*map(group_name, noise["group"]))
    return pd.DataFrame(
        {
            "model": noise["model"].to_numpy(),
            "level": level,
            "name": name,
            "draw": noise["draw"].to_numpy(int),
            "value": noise["value"].to_numpy(float),
        }
    )


def references_from(
    rows: pd.DataFrame, rates: pd.DataFrame, label: str, world=None
) -> pd.DataFrame:
    """``references.csv`` from DX82's per-draw rows (``controls_dx82.csv``; ``rates``: ``controls_dx82_baserate.csv``):
    per model the shuffled-label means of the control model (``shuffled``, the line), of the full model
    (``shuffled_full``, no line) and of the base rate (0.5 by construction), each caveat in ``note`` beside its
    value. The page's ``auc_within`` is DX82's ``auc_within_year`` (ETF x test year); DX82's own ``auc_within``
    (one ETF, test years pooled) is not on the page. ``world`` (``null_worlds.reference_summary``) adds the
    random-price reference (DX87) beside both AUCs: the mean over the worlds, one world's sd and the world count.
    """
    out = []
    if world is not None:
        for _, w in world[world["label"] == label].iterrows():
            for metric, mean, sd in (
                ("auc_within", "mean", "sd"),
                ("auc_pooled", "pooled_mean", "pooled_sd"),
            ):
                out.append(
                    {
                        "model": w["model"],
                        "metric": metric,
                        "reference": "random_price",
                        "value": w[mean],
                        "sd": w[sd],
                        "n_draws": int(w["worlds"]),
                        "note": NOTE_WORLD,
                    }
                )
    b = rates.loc[rates["label"] == label, "auc_within_year"]
    for m in MODELS:
        g = rows[(rows["label"] == label) & (rows["model"] == m)]
        for kind, ref, note in (
            ("control", "shuffled", NOTE_CONTROL),
            ("full", "shuffled_full", NOTE_FULL),
        ):
            x = g[g["set"] == kind]
            for metric, col in (
                ("auc_within", "auc_within_year"),
                ("auc_pooled", "auc_pooled"),
                ("macro_f1", "f1_macro"),
            ):
                out.append(
                    {
                        "model": m,
                        "metric": metric,
                        "reference": ref,
                        "value": x[col].mean(),
                        "sd": x[col].std(),
                        "n_draws": len(x),
                        "note": note if metric == "auc_within" else "",
                    }
                )
        out.append(
            {
                "model": m,
                "metric": "auc_within",
                "reference": "shuffled_base_rate",
                "value": b.mean(),
                "sd": b.std(),
                "n_draws": len(b),
                "note": NOTE_BASE,
            }
        )
        out.append(
            {
                "model": m,
                "metric": "m2_auc",
                "reference": "coin",
                "value": 0.5,
                "sd": np.nan,
                "n_draws": np.nan,
                "note": NOTE_M2,
            }
        )
    return pd.DataFrame(out)


def controls_from(rows: pd.DataFrame, label: str) -> pd.DataFrame:
    """``controls.csv`` (G51b) from DX82's per-draw rows: per model the control model's means against DX82's lines,
    one row per side (the builder takes one line a row; DX82's pass needs all four sides and all 60 draws), and the
    full model's timing Sharpe as a reference with no line. Means come from the rows at full precision (the summary
    file keeps four digits, which could put a mean on a line). The builder's test is strict and DX82's inclusive,
    so a mean exactly on a line stops here instead of reading differently on the page.
    """
    lo, hi = items.AUC_BAND
    out = []
    for m, name in MODELS.items():
        g = rows[(rows["label"] == label) & (rows["model"] == m)]
        c, f = g[g["set"] == "control"], g[g["set"] == "full"]
        assert len(c) == negative_dx82.DRAWS, (label, m, len(c))
        for col, what, fmt, sides in (
            ("auc_within_year", "ETF × 年 AUC", "num3", ((lo, "above"), (hi, "below"))),
            (
                "timing_sharpe",
                "择时夏普",
                "num",
                ((-items.MAX_TIMING, "above"), (items.MAX_TIMING, "below")),
            ),
        ):
            v = c[col]
            note = f"控制模型（不含 etf_effect）打乱标签 {len(v)} 次的平均，标准误 {v.std() / np.sqrt(len(v)):.4f}"
            for line, side in sides:
                assert (
                    v.mean() != line
                ), f"{label} {m}: {col} sits on DX82's line {line}; report to the lead"
                out.append(
                    {
                        "name": f"{name}：{what}，{'下沿' if side == 'above' else '上沿'}",
                        "value": v.mean(),
                        "line": line,
                        "pass_if": side,
                        "draws": len(v),
                        "note": note,
                        "format": fmt,
                    }
                )
        out.append(
            {
                "name": f"{name}：完整模型的择时夏普",
                "value": f["timing_sharpe"].mean(),
                "draws": len(f),
                "note": NOTE_FULL,
                "format": "num",
            }
        )
    cols = ["name", "value", "line", "pass_if", "draws", "note", "format"]
    return pd.DataFrame(out, columns=cols)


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


def write_run(folder: Path, market: dict, run: dict, inputs=None) -> dict:
    """One run folder (a label). ``market``: cal, tickers, assets, ret, rf, eligible, spy (ticker), start.
    ``run``: run_id, title, label, books [{id, name, reference, held, fields, commission (optional: the book's
    commission per day and ETF as NAV fractions, ``account``'s rows)}], m1 / m2 {model: frame},
    references, importance, noise and controls (optional), below [{what, where}], derivation, case_books, tables.
    ``inputs``: (root, rel) puts the large files under ``root / rel``, ``rel`` being the run's repo-relative
    ``inputs_dir`` under data/ml_deliverables/ (G51b; the real run: shared_root() and INPUTS/<run>); None keeps
    them in the run folder. The large files carry G55's own names (guide, "G55's file names"), read through
    ``run.json`` ``files``. Returns the daily frame and the Lo split.
    """
    folder.mkdir(parents=True, exist_ok=True)
    large = folder if inputs is None else Path(inputs[0]) / inputs[1]
    large.mkdir(parents=True, exist_ok=True)
    rid = run["run_id"]
    files = {}
    for b in run["books"]:
        files[f"weights/{b['id']}"] = f"positions_{rid}_{b['id']}.parquet"
        files[f"contrib/{b['id']}"] = f"contrib_{rid}_{b['id']}.parquet"
    for stage in ("m1", "m2"):
        files |= {
            f"oos_{stage}/{m}": f"oos_{stage}_{rid}_{m}.parquet" for m in run[stage]
        }
    cal, tickers, start = market["cal"], market["tickers"], market["start"]
    ret, rf, eligible = market["ret"], market["rf"], market["eligible"]
    pos, dates = iso(cal[start:-1]), iso(cal[start + 1 :])
    x = ret[start + 1 :] - rf[start + 1 :, None]
    daily = {"date": dates, "position_date": pos, "rf": rf[start + 1 :]}
    lo, by_class = [], []
    cls = market["assets"].set_index("asset").loc[tickers, "class"].to_numpy()
    for b in run["books"]:
        acc = account(b["held"], ret, rf, start, b.get("commission"))
        for key in ("total", "gross", "net", "cost"):
            daily[f"{b['id']}__{key}"] = acc[key]
        h = acc["held"]
        fields = {f: v[start:-1] for f, v in b["fields"].items()}
        long_rows(pos, tickers, h != 0, {"weight": h, **fields}).to_parquet(
            large / files[f"weights/{b['id']}"], index=False
        )
        long_rows(
            dates, tickers, acc["contrib"] != 0, {"contribution": acc["contrib"]}
        ).to_parquet(large / files[f"contrib/{b['id']}"], index=False)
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
    daily.to_csv(  # no gzip time: the file's hash in inputs_manifest.json holds on a rebuild (G51d, PP-126)
        large / "daily.csv.gz", index=False, float_format="%.12g", compression=GZIP
    )
    market["assets"].to_csv(folder / "assets.csv", index=False)
    have = ~np.isnan(ret[start + 1 :])
    long_rows(dates, tickers, have, {"ret": ret[start + 1 :]}).to_parquet(
        large / "asset_returns.parquet", index=False
    )
    for stage in ("m1", "m2"):
        for m, frame in run[stage].items():
            frame.to_parquet(large / files[f"oos_{stage}/{m}"], index=False)
    if (
        inputs is not None
    ):  # the lead's check fails a file under inputs_dir the manifest does not list
        written = {*files.values(), "daily.csv.gz", "asset_returns.parquet"}
        stray = sorted(p.name for p in large.iterdir() if p.name not in written)
        assert not stray, f"{inputs[1]} holds files this run did not write: {stray}"
    run["references"].to_csv(folder / "references.csv", index=False)
    run["importance"].to_csv(folder / "importance.csv", index=False)
    for key, name in (("noise", "importance_noise.csv"), ("controls", "controls.csv")):
        if run.get(key) is not None:
            run[key].to_csv(folder / name, index=False)
    lo = pd.DataFrame(lo)
    lo.to_csv(folder / "lo_split.csv", index=False, float_format="%.10g")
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
        "sample_every": PAGE_EVERY,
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
        "files": files,
    }
    if inputs is not None:
        meta["inputs_dir"] = inputs[1]
    (folder / "run.json").write_text(dump(meta), encoding="utf-8")
    return {"daily": daily, "lo": lo}


def fall_days(dates, events: dict) -> np.ndarray:
    """Return days inside SPY's 15%+ falls (the DX69 events): after a fall's peak close, up to its trough close."""
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(dates)))
    inside = np.zeros(len(d), bool)
    for e in events["events"]:
        inside |= (d > pd.Timestamp(e["peak"])) & (d <= pd.Timestamp(e["trough"]))
    return inside


def compare_rows(run: dict, out: dict, events: dict) -> list:
    """One run's rows of ``compare.csv`` (G51b), the labels side by side: model one's AUC within ETF x test year
    per model (the builder's own function, so it equals the run's AUC panel); then per book of
    ``run["compare_books"]`` the tail statistics (filled by the builder from the run's statistics table), the Lo
    split and the mean net exposure on the days of SPY's 15%+ falls. A book the label does not change (the G52
    reference) is left out: its two columns would be the same.
    """
    rid = run["run_id"]
    refs = run["references"]
    world = refs[
        (refs["reference"] == "random_price") & (refs["metric"] == "auc_within")
    ]
    world = world.set_index("model")
    rows = [
        {
            "section": "模型一：ETF × 年 AUC（样本外）",
            "metric": MODELS[m],
            "run": rid,
            "value": ml_metrics.auc_within(frame, CLASSES)["auc"],
            "format": "num3",
            "note": AUC_DESCRIBED
            + (
                f"；随机价格参照 {world.loc[m, 'value']:.3f} ± {world.loc[m, 'sd']:.3f}"
                f"（{int(world.loc[m, 'n_draws'])} 个世界）"
                if m in world.index
                else ""
            ),
        }
        for m, frame in run["m1"].items()
    ]
    daily, lo = out["daily"], out["lo"].set_index("book")
    falls = fall_days(daily["date"], events)
    names = {b["id"]: b["name"] for b in run["books"]}
    for b in run["compare_books"]:
        rows += [
            {
                "section": names[b],
                "metric": metric,
                "run": rid,
                "book": b,
                "stat": stat,
                "format": fmt,
            }
            for stat, metric, fmt in COMPARE_STATS
        ]
        rows += [
            {
                "section": names[b],
                "metric": f"Lo {what}（年化，未扣成本）",
                "run": rid,
                "value": lo.loc[b, col],
                "format": "pct2",
            }
            for col, what in (("static", "倾斜"), ("timing", "择时"))
        ]
        if falls.any():
            rows.append(
                {
                    "section": names[b],
                    "metric": "SPY 跌 15% 以上各段的平均净敞口",
                    "run": rid,
                    "value": daily.loc[falls, f"{b}__net"].mean(),
                    "format": "pct",
                    "note": f"{len(events['events'])} 段共 {int(falls.sum())} 个交易日，峰值收盘到谷底收盘",
                }
            )
    return rows


def write_deliverable(
    folder: Path,
    runs: list,
    title: str,
    notes: list,
    events: dict,
    intuition=None,
    compare=None,
) -> None:
    """deliverable.json, events.json (DX69: SPY's falls of 15% or more, from the run's SPY series alone) and,
    given ``compare`` rows, compare.csv."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "events.json").write_text(dump(events), encoding="utf-8")
    if compare:
        cols = ["section", "metric", "run", "value", "book", "stat", "format", "note"]
        pd.DataFrame(compare, columns=cols).to_csv(folder / "compare.csv", index=False)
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
    # the control rows (one line a row, strict) pass a model exactly when DX82's rule (inclusive) does
    rows, _ = made_up_control(np.random.default_rng(1))
    rows.loc[rows["model"] == "hgb", "timing_sharpe"] += 0.5  # a failing model
    c = controls_from(rows, "cash").dropna(subset=["line"])
    side_ok = np.where(
        c["pass_if"] == "below", c["value"] < c["line"], c["value"] > c["line"]
    )
    page = pd.Series(side_ok).groupby(c["name"].str.split("：").str[0].to_numpy()).all()
    for m, name in MODELS.items():
        g = rows[
            (rows["label"] == "cash")
            & (rows["model"] == m)
            & (rows["set"] == "control")
        ]
        dx82 = (
            items.AUC_BAND[0] <= g["auc_within_year"].mean() <= items.AUC_BAND[1]
            and abs(g["timing_sharpe"].mean()) <= items.MAX_TIMING
        )
        assert page[name] == dx82, (m, page[name], dx82)
    assert page["逻辑回归"] and not page["HGB"]
    assert group_name("family:H") == ("family", "H ETF 效应")
    assert group_name("feature:class_b") == ("feature", "class_b")
    print("outputs selftest ok")


def fake_calendar(cal: pd.DatetimeIndex) -> pd.DataFrame:
    """Made-up FOMC / CPI / payroll days every 28 days, as in model_two.smoke."""
    days = pd.date_range(cal[0], cal[-1], freq="28D")
    events = pd.DataFrame(
        {"id": np.resize(features_e.EVENTS, len(days)), "scheduled": True, "day": days}
    )
    return model_two.to_next(cal, events)


def made_up_control(rng) -> tuple:
    """Made-up rows in the columns of DX82's files (``controls_dx82.csv``, ``controls_dx82_baserate.csv``): 60
    draws of the control model, the full model on the first 20; the base rate reads 0.5 as it does by construction.
    """
    rows = pd.DataFrame(
        [
            {
                "label": label,
                "draw": d,
                "set": kind,
                "model": m,
                "auc_within_year": rng.normal(0.5, 0.02),
                "auc_pooled": rng.normal(0.5, 0.01),
                "f1_macro": rng.normal(0.3, 0.01),
                "timing_sharpe": rng.normal(0.0, 0.3),
            }
            for label in base.LABELS
            for d in range(negative_dx82.DRAWS)
            for kind in ("control", "full")[: 2 if d < negative_dx82.REF_DRAWS else 1]
            for m in MODELS
        ]
    )
    rates = pd.DataFrame(
        [
            {"label": label, "draw": d, "auc_within_year": 0.5}
            for label in base.LABELS
            for d in range(negative_dx82.DRAWS)
        ]
    )
    return rows, rates


def smoke(out: str) -> None:
    """The whole writer on made-up data, both labels: model one's real code, a made-up q, the builder's files; the
    large files under this checkout's git-ignored SMOKE_INPUTS (its own earlier copy removed first).
    """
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
    control_rows, rates = made_up_control(rng)
    root, outs = repo_root(), []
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
            f = m1[
                kind
            ]  # DX82's control reads the statistic the page's AUC panel shows
            dx82 = negative_dx82.within_etf_year_auc(
                f["asset"].to_numpy(),
                f["test_year"].to_numpy(),
                f["y"].to_numpy(),
                (f["p__1"] - f["p__-1"]).to_numpy(),
                f["weight"].to_numpy(),
            )[0]
            assert abs(dx82 - ml_metrics.auc_within(f, CLASSES)["auc"]) < 1e-12, kind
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
        rid = RUNS[label]
        rel = f"{SMOKE_INPUTS}/{rid}"
        if (root / rel).exists():  # the smoke's own earlier copy
            shutil.rmtree(root / rel)
        run = {
            "run_id": rid,
            "title": f"{rid}（合成数据冒烟测试）",
            "label": LABEL_NAMES[label],
            "books": books,
            "m1": m1,
            "m2": m2,
            "references": references_from(control_rows, rates, label),
            "importance": importance_table(read, noise, below),
            "noise": noise_table(noise),
            "controls": controls_from(control_rows, label),
            "compare_books": [f"{s}_{k}" for k in MODELS for s in ("m1", "m1m2")],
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
        outs.append((run, write_run(folder / rid, market, run, (root, rel))))
    spy = [o["daily"]["spy__total"].to_numpy() for _, o in outs]
    assert all(
        np.array_equal(spy[0], s) for s in spy[1:]
    ), "the runs' SPY series differ"
    events = make_events(spy_close(outs[0][1]["daily"]))
    write_deliverable(
        folder,
        list(RUNS.values()),
        "G55 两个模型：结果页冒烟测试（合成数据，不是研究结果）",
        [
            "全部是合成数据（随机游走），用来检查 G55 的写出代码和共享页面；数字没有任何含义。",
            "模型一是本研究的真实代码在合成数据上的样本外概率；模型二的 q 是编造的（真实的模型二前推还没跑）。",
            "成本只含 5 个基点滑点和每年 0.50% 融券费；IBKR 分层佣金在真实运行时加。DX38 最短持有期：合成代码不适用。",
            "B2 表是第 8 步已记录的真实对照结果；重要性、B5 的打乱值、对照表和打乱标签的参照值都是编造的。",
        ],
        events,
        INTUITION,
        [row for run, o in outs for row in compare_rows(run, o, events)],
    )
    print("smoke written:", folder, "; large inputs under", root / SMOKE_INPUTS)


def size(out: str, k: str = "104") -> None:
    """The page at G55's real size on made-up outputs, no model fit (lead 04:30, item e): ``k`` ETFs (three in
    ten start later), 2006 to 2025-09 out of sample, both labels, the same books, fields and tables as the real run,
    model one's events on about half the ETF-days (the real run has about 261,000 a label). Large files under this
    checkout's git-ignored SMOKE_INPUTS (``size_<run>``), its own earlier copy removed first.
    """
    k, rng = int(k), np.random.default_rng(104)
    folder, root = Path(out) / "deliverable", repo_root()
    cal = pd.bdate_range("2005-01-03", "2025-09-30")
    n, tickers = len(cal), [f"E{j:03d}" for j in range(k)]
    vol = np.geomspace(0.003, 0.03, k)
    spy = int(np.argmin(np.abs(vol - 0.012)))
    born = np.where(rng.random(k) < 0.3, rng.integers(0, n // 3, k), 0)
    born[spy] = 0
    days = np.arange(n)[:, None]
    ret = np.where(days > born, rng.standard_normal((n, k)) * vol, np.nan)
    eligible = days > born + 60
    sigma = np.broadcast_to(vol, (n, k)).copy()
    start = int(cal.searchsorted(pd.Timestamp("2006-01-01")))
    names = ("甲类", "乙类", "丙类")
    market = {
        "cal": cal,
        "tickers": tickers,
        "assets": pd.DataFrame(
            {
                "asset": tickers,
                "name": [f"合成 {t}" for t in tickers],
                "class": [names[j % 3] for j in range(k)],
                "class_order": [j % 3 for j in range(k)],
            }
        ),
        "ret": ret,
        "rf": np.full(n, 0.00008),
        "eligible": eligible,
        "spy": tickers[spy],
        "start": start,
    }
    level = pd.DataFrame(np.log1p(np.nan_to_num(ret))).cumsum()
    tsmom = np.where(
        eligible, np.sign((level - level.shift(base.YEAR)).fillna(0.0).to_numpy()), 0.0
    )
    groups = [f"family:{f}" for f in "ABCDEFHIJ"] + [
        f"feature:f{i:02d}" for i in range(53)
    ]
    example_row = {
        "asset": tickers[0],
        "date": iso(cal[start : start + 1])[0],
        "p_up": 0.4,
        "p_down": 0.3,
        "d": 1.0,
        "q": 0.6,
        "z": 0.204,
        "m": 0.162,
        "n": 12,
        "a": 0.1,
        "sigma": 0.15,
        "sigma_f": 0.15,
        "n_elig": k,
        "inv_sum": 500.0,
        "w": 0.002,
        "exposure": [{"step": "合成", "avg_gross": 0.5}],
    }
    control_rows, rates = made_up_control(rng)
    outs = []
    for label in base.LABELS:
        books, m1, m2 = [], {}, {}
        for kind in MODELS:
            noise = (
                pd.DataFrame(rng.standard_normal((n, k)))
                .ewm(halflife=10)
                .mean()
                .to_numpy()
            )
            a = np.where(eligible, np.tanh(3 * noise), 0.0)
            direction, bet = np.sign(a), np.abs(a)
            fields = {
                "direction": direction,
                "q": 0.5 + 0.4 * bet,
                "size": bet,
                "sigma": sigma * np.sqrt(base.YEAR),
            }
            for book, x, name in (
                (f"m1_{kind}", direction, f"模型一，等大小（{MODELS[kind]}）"),
                (f"m1m2_{kind}", a, f"模型一 + 模型二定大小（{MODELS[kind]}）"),
            ):
                target = equal_risk(x, sigma, eligible)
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
            i, j = np.nonzero(eligible & (days >= start) & (rng.random((n, k)) < 0.5))
            year = cal[i].year.to_numpy()
            stratum = pd.Series(list(zip(j, year))).factorize()[0]
            shares = rng.dirichlet([3, 4, 3], stratum.max() + 1)[stratum]
            p = rng.dirichlet([2, 3, 2], len(i))
            frame = pd.DataFrame(
                {
                    "date": iso(cal[i]),
                    "asset": np.asarray(tickers)[j],
                    "y": rng.choice(CLASSES, len(i), p=[0.28, 0.45, 0.27]),
                    "weight": rng.uniform(0.02, 0.2, len(i)),
                    "test_year": year,
                }
            )
            for c_i, c in enumerate(CLASSES):
                frame[f"p__{c}"] = p[:, c_i]
            for c_i, c in enumerate(CLASSES):
                frame[f"ref_base__{c}"] = shares[:, c_i]
            m1[kind] = frame
            signal = direction[i, j] != 0
            m2[kind] = pd.DataFrame(
                {
                    "date": frame["date"].to_numpy()[signal],
                    "asset": frame["asset"].to_numpy()[signal],
                    "y": rng.integers(0, 2, int(signal.sum())),
                    "q": fields["q"][i, j][signal],
                    "weight": frame["weight"].to_numpy()[signal],
                    "test_year": year[signal],
                }
            )
        books.append(
            {
                "id": "tsmom",
                "name": "G52 式不加门控的时序动量（合成）",
                "reference": "equal_weight",
                "held": weekly(equal_risk(tsmom, sigma, eligible), cal),
                "fields": {"direction": tsmom, "sigma": fields["sigma"]},
            }
        )
        read = pd.DataFrame(
            [
                {"model": m, "group": g, "value": v, "lo": v - 0.004, "hi": v + 0.004}
                for m in MODELS
                for g, v in zip(groups, rng.uniform(0, 0.01, len(groups)))
            ]
        )
        drawn = pd.DataFrame(
            [
                {"model": m, "group": g, "draw": d, "value": abs(rng.normal(0, 0.002))}
                for m in MODELS
                for g in groups
                for d in range(negative_dx82.REF_DRAWS)
            ]
        )
        rid = RUNS[label]
        rel = f"{SMOKE_INPUTS}/size_{rid}"
        if (root / rel).exists():  # this test's own earlier copy
            shutil.rmtree(root / rel)
        run = {
            "run_id": rid,
            "title": f"{rid}（真实规模的编造输出：只测页面大小）",
            "label": LABEL_NAMES[label],
            "books": books,
            "m1": m1,
            "m2": m2,
            "references": references_from(control_rows, rates, label),
            "importance": importance_table(read, drawn, {"family:H", "family:I"}),
            "noise": noise_table(drawn),
            "controls": controls_from(control_rows, label),
            "compare_books": [f"{s}_{kind}" for kind in MODELS for s in ("m1", "m1m2")],
            "below": [{"what": "(H) ETF 效应族", "where": "合成"}],
            "derivation": derivation(example_row),
            "case_books": ["m1_logistic", "m1m2_logistic"],
            "tables": [b2_table(label)],
        }
        outs.append((run, write_run(folder / rid, market, run, (root, rel))))
    events = make_events(spy_close(outs[0][1]["daily"]))
    write_deliverable(
        folder,
        list(RUNS.values()),
        "G55 结果页：真实规模的编造输出（只测页面大小，不是研究结果）",
        ["全部是编造的输出，规模与真实运行相同，只用来测页面大小和构建时间；数字没有任何含义。"],
        events,
        INTUITION,
        [row for run, o in outs for row in compare_rows(run, o, events)],
    )
    print("size test written:", folder, "; large inputs under", root / SMOKE_INPUTS)


if __name__ == "__main__":
    {"selftest": selftest, "smoke": smoke, "size": size}[sys.argv[1]](*sys.argv[2:])
