# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (plan s.12 BC, BE item 3, BF; owner DX87, DX85).
"""Stage C: the one real read of the training period, from saved outputs only (plan s.12 BC, steps 9 and 10).

Nothing is refitted. Inputs: the fit, the importance and the random-price reference under the git-ignored
``data/ml_deliverables/g55/`` (``real.py fit``, ``real_importance.py run``, ``null_worlds.py reference``); the
recorded controls (``data/controls_dx82.csv``, ``controls_dx82_baserate.csv``, ``controls_b5.csv``); G52's tsmom
positions (G52's own saved file). Reading order of s.12 BC:

1. the timing term of model one's equal-size book (the main read, DX87): ``controls_items.timing_sharpe`` unchanged,
   its 95% interval from whole calendar months drawn 1,000 times, the shuffled-label values of DX82, the books
   without a model;
2. AUC within ETF x test year and pooled (a description, with s.12 AV's offset) beside the random-price reference;
3. F1 and calibration (per event, no offset), with the base-rate predictor and the tsmom direction as references;
4. importance by family against B5's band, and the drop-a-family ablation (no band);
5. the books against the baselines: Sharpe, drawdown, Calmar and tail (step 10, G52 ``tail.book_row``), each with
   SPY plus cash at the book's own beta; SPY's falls of 15% or more;
6. the Lo split by class, the two labels side by side, model two.

Writes the read's tables to ``data/stage_c/`` (small, in git), the month draws outside git, and the DX79 page's run
folders (``deliverable/``; large inputs under ``data/ml_deliverables/g55/<run>/``, outside git). Refuses to run twice
(plan s.14); its look is logged before anything is read; nothing is printed but where the files are. Not here (they
wait for the lead, plan s.12 BE): the raw-unit run, model two's random bet gate, the exposure- and beta-matched
baseline, three details of step 10.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_c.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_c.py events
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_c.py run
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import negative_dx82
import null_worlds
import numpy as np
import outputs
import pandas as pd
import panel
import real
import tail  # G52's tail module (PP-117, PP-118)
import walk
import yaml
from sklearn.metrics import f1_score, log_loss, roc_auc_score

from alpha_research.backtests.costs.ibkr import ibkr_cost
from alpha_research.backtests.hold import apply_min_hold
from alpha_research.backtests.reporting.ml_deliverable import ml_metrics
from alpha_research.backtests.reporting.ml_deliverable.events import make_events

ROOT = real.ROOT
FIT = real.OUT
REFERENCE = ROOT / "data" / "ml_deliverables" / "g55" / "reference" / "worlds.csv"
STAGE = base.HERE / "data" / "stage_c"
DELIVERABLE = base.HERE / "deliverable"
DRAWS = FIT / "stage_c_draws.parquet"
SELFTEST_INPUTS = "data/ml_deliverables/g55_stage_c_selftest"  # the selftest page's large files; git-ignored
G52 = base.HERE.parent / "2026-12-04_afml_features"
G52_POSITIONS = G52 / "data" / "backtest" / "tsmom" / "positions.npz"
G52_DAILY = G52 / "deliverable" / "tsmom" / "daily_actual.csv.gz"
G52_EVENTS = G52 / "deliverable" / "events.json"
FIRST = items.FIRST_OOS  # model one's reads and every book start in 2006 (plan step 7)
TAG = 87  # seed tag of the month draws (plan s.12 BC item 1)
N_BOOT = 1000
# the month draws' model index; "none": the books without a model (s.12 BF)
MODEL_INDEX = {"logistic": 0, "hgb": 1, "none": 2}
CLASSES = outputs.CLASSES
PROB = [f"p_{c}" for c in CLASSES]  # the fit's column names
CLASS_NAMES = {
    "us_style": "美股风格",
    "us_industry": "行业与主题",
    "country": "国家",
    "bond": "债券",
    "commodity": "商品",
}
WEEKDAYS = ("周一", "周二", "周三", "周四")
COST = ibkr_cost("ibkr_tiered", nav=walk.NAV, slippage_bps=walk.SLIPPAGE_BPS)
# step 8: the families the controls could not detect (plan s.12 AH, AR): read, and marked
BELOW = ("E", "H", "I")
DETECT_LINE = 16  # step 8: detected in at least 16 of 20 draws
BOOK_NAMES = {"m1": "模型一，等大小", "m1m2": "模型一 + 模型二定大小"}
VARIANTS = {
    "": "主组合（每周最后一个收盘成交）",
    "_daily": "逐日执行",
    "_an": "a/N（G52 式缩放），每周成交",
    **{f"_wd{k}": f"{d}收盘成交（敏感性）" for k, d in enumerate(WEEKDAYS)},
}
NO_MODEL = {
    "spy_hold": "SPY 持有",
    "ew_hold": "等权持有当天合格的 ETF（每周成交）",
    "er_hold": "等风险只做多（1/σ̃，5% 下限，每周成交）",
    "base_tilt": "上碰率倾斜（上碰率预测器的方向，同一条仓位规则）",
    "tsmom_g52": "G52 不加门控的时序动量（G52 的定义与实际仓位）",
}
TITLE = "G55 两个模型（方向与下注大小），104 只核心 ETF：训练段 2006–2021 的样本外结果"
NOTES = [
    "训练段 2006–2021 的样本外结果：模型一、模型二都按年前推，每个分数只用该年之前已结束的标签；2022 年以后（看过的数据）不在本页。",
    "成本：IBKR 分层佣金（NAV 100,000，每单最低 0.35 美元）加 5 个基点滑点；空头每年 0.50% 融券费；现金与卖空所得赚 T-bill。"
    "DX38 最短持有期另算，只给个数和两位小数的汇总。",
    "择时的主读数是组合的择时项（Lo 2008，DX87），见“主读数”表。AUC 只作描述：同一只 ETF、同一测试年内比较时，"
    "前一个事件的标签窗口正是后一个事件的特征窗口，读数被推离 0.5（计划 s.12 AV），所以旁边放随机价格参照；"
    "0.49–0.51 只是负对照（查泄漏）的线，不是真实 AUC 的零点。",
    "E（市场状态）、H（ETF 效应）、I（周期）三族在第 8 步的对照里低于检出能力：照读，并标出。",
    "G52 时序动量是 G52 的定义与实际仓位（G52 存下的仓位文件），成本照本研究。",
]


def below_rows(label: str) -> list:
    """Step 8's families below detection power for one label, with the recorded counts (plan s.12 AH, AR): the
    date-level family E from ``controls_planted_summary.csv`` (IC 0.10), H and I from ``controls_items_summary.csv``.
    """
    data = base.HERE / "data"
    p = pd.read_csv(data / "controls_planted_summary.csv")
    e = p[(p["label"] == label) & (p["kind"] == "date") & (p["ic"] == 0.1)].iloc[0]
    h = pd.read_csv(data / "controls_items_summary.csv").set_index(["label", "group"])
    rows = [("(E) 市场状态（日期层面）", "种入 IC 0.10", int(e["detected"]), int(e["draws"]))]
    for k, what, how in (
        ("H", "(H) ETF 效应", "各 ETF 上碰率差 4 个百分点"),
        ("I", "(I) 周期", "种入 IC 0.05，整组拿掉重训"),
    ):
        rows.append(
            (what, how, int(h.loc[(label, k), "sum"]), int(h.loc[(label, k), "size"]))
        )
    assert all(
        n < DETECT_LINE for _, _, n, _ in rows
    ), "a family marked below power reached the line"
    return [
        {"what": what, "where": f"第 8 步：{how}，两个模型都检出 {n}/{d}，线 {DETECT_LINE}/{d}"}
        for what, how, n, d in rows
    ]


# --- the accounts (plan s.5) ---


def commission(held: np.ndarray, price: np.ndarray, start: int) -> np.ndarray:
    """G49 ``Market.costs`` without its slippage (``outputs.account`` adds the 5 bps): the IBKR tiered fee of each
    trade at the close it is made, as a NAV fraction, for the rows ``outputs.account`` holds (``start`` to the
    second last close). G52 plan s.16 = G49 s.12: NAV 100,000, 0.35 USD minimum an order.
    """
    h, p = held[start:-1], price[start:-1]
    trade = np.abs(np.diff(h, axis=0, prepend=np.zeros((1, h.shape[1]))))
    notional = trade * COST.nav
    with np.errstate(invalid="ignore", divide="ignore"):
        shares = np.nan_to_num(np.where(notional > 0, notional / p, 0.0))
    fee = np.maximum(shares * COST.per_share, COST.min_per_order)
    fee = np.minimum(fee, notional * COST.max_pct)
    fee = (
        fee
        + shares * COST.pass_through_per_share
        + notional * COST.regulatory_bps / 1e4
    )
    return np.where(notional > 0, fee, 0.0) / COST.nav * COST.scale


def account(held: np.ndarray, mk: dict) -> dict:
    return outputs.account(
        held,
        mk["ret"],
        mk["rf"],
        mk["start"],
        commission(held, mk["price"], mk["start"]),
    )


def equal_risk(a: np.ndarray, mk: dict) -> np.ndarray:
    return outputs.equal_risk(a, mk["sigma"], mk["eligible"])


def per_n(a: np.ndarray, eligible: np.ndarray) -> np.ndarray:
    """G52's scaling (plan s.5): a / N, N the day's eligible ETFs."""
    n = eligible.sum(axis=1)
    return np.where(eligible, np.nan_to_num(a), 0.0) / np.maximum(n, 1)[:, None]


def weekly_on(w: np.ndarray, cal: pd.DatetimeIndex, weekday: int) -> np.ndarray:
    """Plan s.5 (b), Monday to Thursday: trade at the close of the week's first session on or after ``weekday``
    (0 Monday ... 3 Thursday), none that week when there is none, and hold in between (s.12 BF).
    """
    days = pd.Series(np.arange(len(cal)), index=cal)
    later = days[cal.weekday >= weekday]
    picks = later.groupby(later.index.to_period("W")).min().to_numpy()
    trade = np.zeros(len(cal), bool)
    trade[picks] = True
    return (
        pd.DataFrame(np.where(trade[:, None], w, np.nan)).ffill().fillna(0.0).to_numpy()
    )


# --- whole months drawn with replacement (plan s.12 BC item 1) ---


class Months:
    """``N_BOOT`` draws of as many calendar months as the window has, with replacement: each draw is a vector of
    counts, and a statistic of the draw weights every day by its month's count."""

    def __init__(self, dates, seed: list):
        self.ids = pd.factorize(pd.DatetimeIndex(dates).to_period("M"))[0]
        self.m = int(self.ids.max()) + 1
        rng = np.random.default_rng(seed)
        self.draws = rng.multinomial(
            self.m, np.full(self.m, 1 / self.m), size=N_BOOT
        ).astype(float)
        self.n = self.draws @ np.bincount(self.ids, minlength=self.m)

    def sums(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, float)
        if x.ndim == 1:
            return np.bincount(self.ids, x, self.m)
        out = np.zeros((self.m, x.shape[1]))
        np.add.at(out, self.ids, x)
        return out

    def mean(self, x: np.ndarray) -> np.ndarray:
        s = self.draws @ self.sums(x)
        return s / (self.n if s.ndim == 1 else self.n[:, None])

    def sharpe(self, x: np.ndarray) -> np.ndarray:
        """Annualised mean over the standard deviation (numpy's population rule, as ``timing_sharpe``)."""
        mu, m2 = self.mean(x), self.mean(np.asarray(x, float) ** 2)
        return mu / np.sqrt(np.maximum(m2 - mu**2, 1e-300)) * np.sqrt(base.YEAR)


def interval(draws: np.ndarray) -> tuple:
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return float(lo), float(hi)


def months_for(mk: dict, label: str, model: str) -> Months:
    seed = [walk.SEED, TAG, base.LABELS.index(label), MODEL_INDEX[model]]
    return Months(mk["cal"][mk["start"] + 1 :], seed)


# --- the main read (plan s.12 BC) ---


def timing_daily(built: dict, signals: pd.DataFrame) -> tuple:
    """``controls_items.timing_sharpe`` line for line, returning its daily timing series, the held weights and the
    start instead of the Sharpe (the run asserts the same Sharpe to the last bit)."""
    data = built["data"]
    shape, cal = data["tr"].shape, data["tr"].index
    total, count = np.zeros(shape), np.zeros(shape)
    for p0, p1, c, side in signals[["p0", "p1", "col", "side"]].to_numpy():
        total[int(p0) : int(p1), int(c)] += side
        count[int(p0) : int(p1), int(c)] += 1
    a = total / np.maximum(count, 1)
    sig = np.maximum(data["sigma"].to_numpy() * np.sqrt(base.YEAR), items.VOL_FLOOR)
    inverse = np.where(data["eligible"].to_numpy(), 1 / sig, 0.0)
    w = np.nan_to_num(
        a * inverse / np.maximum(inverse.sum(axis=1, keepdims=True), 1e-12)
    )
    week = cal.to_period("W")
    last = np.append(week[1:] != week[:-1], True)
    held = (
        pd.DataFrame(np.where(last[:, None], w, np.nan)).ffill().fillna(0.0).to_numpy()
    )
    start = int(signals["p0"].min())
    r = np.nan_to_num(data["excess"].to_numpy())[start + 1 :]
    h = held[start:-1]
    daily = ((h - h.mean(axis=0)) * (r - r.mean(axis=0))).sum(axis=1)
    return daily, held, start


def annual_sharpe(x: np.ndarray) -> float:
    return float(x.mean() / x.std() * np.sqrt(base.YEAR))


def lo_read(held: np.ndarray, mk: dict, months: Months) -> tuple:
    """Lo (2008) on the book's held weights, before costs: static tilt and timing (annual) and the timing Sharpe,
    each with the month draws. Timing uses the full-sample means (s.12 BC item 1); the static term re-takes the
    means in each draw."""
    s = mk["start"]
    h = held[s:-1]
    x = np.nan_to_num(mk["ret"][s + 1 :] - mk["rf"][s + 1 :, None])
    static, timing = outputs.lo_split(h, x)
    d = ((h - h.mean(axis=0)) * (x - x.mean(axis=0))).sum(axis=1)
    assert abs(d.mean() * base.YEAR - timing.sum()) < 1e-12
    point = {"static": float(static.sum()), "timing": float(timing.sum())}
    draws = {
        "static": (months.mean(h) * months.mean(x)).sum(axis=1) * base.YEAR,
        "timing": months.mean(d) * base.YEAR,
    }
    if d.std() > 1e-14:
        point["timing_sharpe"] = annual_sharpe(d)
        draws["timing_sharpe"] = months.sharpe(d)
    else:  # a weight that never moves has no timing term: 0 by construction
        point["timing_sharpe"] = 0.0
        draws["timing_sharpe"] = np.zeros(N_BOOT)
    return point, draws, static, timing


# --- inputs ---


def read_mask(ev: pd.DataFrame) -> np.ndarray:
    return (ev["fit_year"] >= FIRST).fillna(False).to_numpy(bool)


def assets_table(tickers: list, classes: dict) -> pd.DataFrame:
    doc = yaml.safe_load((ROOT / "config" / "universe" / "core_etfs.yaml").read_text())
    # the two cash entries have no bucket; they are not in the panel (plan step 1)
    bucket = {e["ticker"]: e["bucket"] for e in doc["etfs"] if "bucket" in e}
    assert set(tickers) <= set(bucket), "a panel ETF without a bucket"
    order = list(CLASS_NAMES)
    return pd.DataFrame(
        {
            "asset": tickers,
            "name": [f"{t} · {bucket[t]}" for t in tickers],
            "class": [CLASS_NAMES[classes[t]] for t in tickers],
            "class_order": [order.index(classes[t]) for t in tickers],
        }
    )


def market(built: dict) -> dict:
    """The panel's arrays every book uses (``outputs.write_run``'s ``market``), start at 2006's first close."""
    data = built["data"]
    cal, tickers = data["tr"].index, list(data["tr"].columns)
    ret = data["tr"].pct_change(fill_method=None).to_numpy()
    rf = data["rf"].to_numpy(float)
    x, y = data["excess"].to_numpy(), ret - rf[:, None]
    ok = np.isfinite(x)
    assert np.array_equal(ok, np.isfinite(y)) and np.array_equal(
        x[ok], y[ok]
    ), "excess is not ret - rf"
    real_panel = "SPY" in tickers
    return {
        "built": built,
        "cal": cal,
        "tickers": tickers,
        "ret": ret,
        "rf": rf,
        "sigma": data["sigma"].to_numpy(),
        "eligible": data["eligible"].to_numpy(bool),
        "price": data["close"].ffill().to_numpy(float),
        "spy": "SPY" if real_panel else tickers[0],
        "start": int(cal.searchsorted(pd.Timestamp(f"{FIRST}-01-01"))),
        "assets": assets_table(tickers, built["classes"]) if real_panel else None,
    }


def g52_weights(mk: dict, path: Path = G52_POSITIONS) -> np.ndarray:
    """G52's ungated tsmom at its actual weights (G49 ``Incidence.weights``: the in-play signal over the day's
    eligible count), from G52's saved positions (the signal is kept to 0.01)."""
    z = np.load(path, allow_pickle=True)
    dates = pd.DatetimeIndex(z["dates"])
    cols = [str(t) for t in z["tickers"]]
    n = z["n_eligible"].astype(float)
    w = z["primary"].astype(float) / 100.0 / np.where(n > 0, n, 1.0)[:, None]
    inside = np.asarray(dates <= mk["cal"][-1])
    rows = mk["cal"].get_indexer(dates[inside])
    assert (rows >= 0).all(), "a G52 position date is not a session of the panel"
    out = np.zeros((len(mk["cal"]), len(mk["tickers"])))
    out[rows] = w[inside][:, [cols.index(t) for t in mk["tickers"]]]
    return out


# --- books (plan s.5, s.9 item 4, s.12 AG) ---


def model_books(ev: pd.DataFrame, s: pd.DataFrame, kind: str, mk: dict) -> tuple:
    """Model one alone (equal size) and with model two's sizes, from 2006: the main book (weekly), daily, a/N and
    Monday to Thursday. Returns the held weights by book id, the daily targets, the page's fields and the parts of
    the worked example."""
    cal = mk["cal"]
    shape = (len(cal), len(mk["tickers"]))
    e = ev[read_mask(ev)]
    d = e["side"].to_numpy(float)
    assert np.array_equal(
        d, outputs.side(e[PROB].to_numpy(float))
    ), "the saved side is not sign(P(+1) - P(-1))"
    q = (
        e[["p0", "col"]]
        .merge(
            s[["p0", "col", "q"]], on=["p0", "col"], how="left", validate="one_to_one"
        )["q"]
        .to_numpy(float)
    )
    sig = d != 0
    assert not np.isnan(q[sig]).any(), "a read signal without model two's probability"
    size = np.zeros(len(e))
    size[sig] = outputs.bet_size(q[sig])
    direction = outputs.in_play(e, d, shape)
    sized = outputs.in_play(e, d * size, shape)
    fields = {
        "direction": direction,
        "q": outputs.in_play(e[sig], q[sig], shape),
        "size": outputs.in_play(e, size, shape),
        "sigma": mk["sigma"] * np.sqrt(base.YEAR),
    }
    books, targets = {}, {}
    for stem, a in (("m1", direction), ("m1m2", sized)):
        target = equal_risk(a, mk)
        name = f"{stem}_{kind}"
        targets[name] = target
        books[name] = outputs.weekly(target, cal)
        books[f"{name}_daily"] = target
        books[f"{name}_an"] = outputs.weekly(per_n(a, mk["eligible"]), cal)
        for k in range(len(WEEKDAYS)):
            books[f"{name}_wd{k}"] = weekly_on(target, cal, k)
    example = {
        "q_of": dict(zip(e.index[sig], q[sig])),
        "direction": direction,
        "sized": sized,
    }
    return books, targets, fields, example


def no_model_books(ev: pd.DataFrame, g52: np.ndarray, mk: dict) -> dict:
    """s.12 AG's books without a model; the base-rate tilt from this label's events."""
    cal, el = mk["cal"], mk["eligible"]
    spy = np.zeros(el.shape)
    spy[:, mk["tickers"].index(mk["spy"])] = 1.0
    e = ev[read_mask(ev)]
    tilt = np.sign(e["ref_base_1"] - e["ref_base_-1"]).to_numpy(float)
    return {
        "spy_hold": spy,
        "ew_hold": outputs.weekly(el / np.maximum(el.sum(axis=1), 1)[:, None], cal),
        "er_hold": outputs.weekly(equal_risk(np.ones(el.shape), mk), cal),
        "base_tilt": outputs.weekly(
            equal_risk(outputs.in_play(e, tilt, el.shape), mk), cal
        ),
        "tsmom_g52": g52,
    }


def book_name(book: str) -> str:
    if book in NO_MODEL:
        return NO_MODEL[book]
    stem, kind, *rest = book.split("_")
    return f"{BOOK_NAMES[stem]}（{outputs.MODELS[kind]}）：{VARIANTS['_' + rest[0] if rest else '']}"


def book_model(book: str) -> str:
    """The model index of a book's month draws: the books without a model share index 2 (s.12 BF)."""
    if book in NO_MODEL or book.startswith("spy_beta_"):
        return "none"
    return next(k for k in real.KINDS if f"_{k}" in book)


def daily_frame(books: dict, mk: dict) -> tuple:
    """Each book's unscaled daily series (G52 ``tail``'s columns), costs included; SPY's own return beside."""
    s, cal = mk["start"], mk["cal"]
    frame = {
        "date": outputs.iso(cal[s + 1 :]),
        "position_date": outputs.iso(cal[s:-1]),
        "rf": mk["rf"][s + 1 :],
        "spy__total": mk["ret"][s + 1 :, mk["tickers"].index(mk["spy"])],
    }
    costs = []
    for name, held in books.items():
        acc = account(held, mk)
        for key in ("total", "gross", "net", "cost"):
            frame[f"{name}__{key}"] = acc[key]
        years = len(acc["cost"]) / base.YEAR
        costs.append(
            {
                "book": name,
                "cost_per_year": float(acc["cost"].sum() / years),
                "turnover_per_year": float(
                    np.abs(np.diff(acc["held"], axis=0)).sum() / years
                ),
            }
        )
    return pd.DataFrame(frame), costs


# --- model quality (plan s.9 items 1 and 3, s.12 AG, AJ item 1) ---


def m1_frame(ev: pd.DataFrame, cal: pd.DatetimeIndex) -> pd.DataFrame:
    p = np.where(read_mask(ev)[:, None], ev[PROB].to_numpy(float), np.nan)
    f = outputs.oos_m1(ev, p, cal)
    saved = ev[read_mask(ev)][[f"ref_base_{c}" for c in CLASSES]].to_numpy(float)
    assert np.allclose(
        f[[f"ref_base__{c}" for c in CLASSES]].to_numpy(float),
        saved,
        rtol=0,
        atol=1e-12,
    )
    return f


def multiclass(y: np.ndarray, p: np.ndarray) -> dict:
    onehot = np.stack([y == c for c in CLASSES], axis=1).astype(float)
    return {
        "log_loss": float(log_loss(y, np.clip(p, 1e-15, 1), labels=list(CLASSES))),
        "brier": float(((p - onehot) ** 2).sum(axis=1).mean()),
    }


def quality_rows(
    ev: pd.DataFrame, label: str, kind: str, cal, control: pd.DataFrame
) -> tuple:
    """Model one per test year and pooled (the builder's functions, so the page shows the same numbers), F1 with
    DX82's uniqueness weights beside the shuffled-label F1, calibration per class, and the two references of
    s.12 AG: the base-rate predictor and the tsmom direction."""
    f = m1_frame(ev, cal)
    e = ev[read_mask(ev)]
    p = e[PROB].to_numpy(float)
    y = e["y"].to_numpy(int)
    w = e["uniq"].to_numpy(float)
    within = null_worlds.auc(ev, ev[PROB].to_numpy(float), FIRST)
    assert (
        abs(within - ml_metrics.auc_within(f, CLASSES)["auc"]) < 1e-12
    ), "page AUC != DX82 statistic"
    years = ml_metrics.model_one_table(f, CLASSES).assign(
        label=label, model=kind, scorer="model"
    )
    rb = "ref_base__"
    years_base = ml_metrics.model_one_table(f, CLASSES, rb).assign(
        label=label, model=kind, scorer="base_rate"
    )
    guess = np.array(CLASSES)[p.argmax(axis=1)]
    shuffled = control[
        (control["label"] == label)
        & (control["model"] == kind)
        & (control["set"] == "control")
    ]
    f1_w = float(
        f1_score(
            y,
            guess,
            labels=list(CLASSES),
            average="macro",
            sample_weight=w,
            zero_division=0,
        )
    )
    tsm = np.nan_to_num(e["ref_tsmom"].to_numpy(float))
    signed = y != 0
    block = ml_metrics.f1_block(f, CLASSES)
    base_p = e[[f"ref_base_{c}" for c in CLASSES]].to_numpy(float)
    row = {
        "label": label,
        "model": kind,
        "events": int(len(e)),
        "auc_within_year": within,
        "auc_pooled": null_worlds.pooled_auc(ev, ev[PROB].to_numpy(float), FIRST),
        "macro_auc": ml_metrics.macro_auc(f, CLASSES),
        "macro_f1": block["macro_f1"],
        "macro_f1_weighted": f1_w,
        "shuffled_f1_mean": float(shuffled["f1_macro"].mean()),
        "shuffled_f1_sd": float(shuffled["f1_macro"].std()),
        "shuffled_f1_draws": int(len(shuffled)),
        "shuffled_f1_at_or_above": int((shuffled["f1_macro"] >= f1_w).sum()),
        **{f"m1_{k}": v for k, v in multiclass(y, p).items()},
        "base_auc_within_year": ml_metrics.auc_within(f, CLASSES, rb)["auc"],
        "base_auc_pooled": ml_metrics.auc_pooled(f, CLASSES, rb),
        "base_macro_f1": ml_metrics.f1_block(f, CLASSES, rb)["macro_f1"],
        "base_macro_f1_weighted": float(
            f1_score(
                y,
                np.array(CLASSES)[base_p.argmax(axis=1)],
                labels=list(CLASSES),
                average="macro",
                sample_weight=w,
                zero_division=0,
            )
        ),
        **{f"base_{k}": v for k, v in multiclass(y, base_p).items()},
        "tsmom_auc_pooled": float(
            roc_auc_score(y[signed] == 1, tsm[signed], sample_weight=w[signed])
        ),
        "tsmom_auc_within_year": negative_dx82.within_etf_year_auc(
            e["col"].to_numpy(), e["t0"].dt.year.to_numpy(), y, tsm, w
        )[0],
        "tsmom_macro_f1_weighted": float(
            f1_score(
                y,
                tsm.astype(int),
                labels=list(CLASSES),
                average="macro",
                sample_weight=w,
                zero_division=0,
            )
        ),
    }
    per_class = [
        {"label": label, "model": kind, "class": c, **v}
        for c, v in block["per_class"].items()
    ]
    confusion = {
        "label": label,
        "model": kind,
        "rows_true_cols_predicted": block["confusion"],
    }
    curves = []
    for j, c in enumerate(CLASSES):
        for scorer, prob in (("model", p[:, j]), ("base_rate", base_p[:, j])):
            got = ml_metrics.calibration(prob, (y == c).astype(int))
            curves += [
                {
                    "label": label,
                    "model": kind,
                    "scorer": scorer,
                    "class": c,
                    "bin": k,
                    **pt,
                    "brier": got["brier"],
                    "log_loss": got["log_loss"],
                    "base_rate": got["base_rate"],
                }
                for k, pt in enumerate(got["curve"])
            ]
    return row, pd.concat([years, years_base]), per_class, confusion, curves, f


def m2_rows(s: pd.DataFrame, label: str, kind: str) -> tuple:
    r = s[(s["fit_year"] >= FIRST).fillna(False).to_numpy(bool)]
    assert r["q"].notna().all()
    f = outputs.oos_m2(r, r["q"].to_numpy(float))
    years = ml_metrics.model_two_table(f, 0.5).assign(label=label, model=kind)
    got = ml_metrics.calibration(f["q"], f["y"])
    curve = [
        {
            "label": label,
            "model": kind,
            "bin": k,
            **pt,
            "brier": got["brier"],
            "log_loss": got["log_loss"],
            "base_rate": got["base_rate"],
        }
        for k, pt in enumerate(got["curve"])
    ]
    return years, curve, f


# --- importance (plan s.9 item 2, s.12 AI, AJ item 3) ---


def below_groups() -> set:
    """B5's groups of the families below detection power, and each of their features."""
    fam = negative_dx82.model_families()
    return {f"family:{k}" for k in BELOW} | {
        f"feature:{n}" for n, k in fam.items() if k in BELOW
    }


def importance_rows(imp: pd.DataFrame, b5: pd.DataFrame, label: str) -> tuple:
    """The real read beside B5's band (the page's ``outputs.importance_table``) and how many of the 20 shuffled
    values sit below it; the ablation alone (no band, s.12 AI)."""
    cols = ["model", "group", "value", "lo", "hi"]
    is_drop = imp["group"].str.startswith("drop:")
    read, drops = imp[~is_drop][cols], imp[is_drop][cols]
    noise = b5[b5["label"] == label][["model", "group", "draw", "value"]]
    keys = ["model", "group"]
    assert set(map(tuple, read[keys].to_numpy())) == set(
        map(tuple, noise[keys].drop_duplicates().to_numpy())
    ), "the real read's groups are not B5's"
    table = outputs.importance_table(read, noise, below_groups())
    band = (
        noise.groupby(keys)["value"]
        .agg(
            noise_median="median",
            noise_p95=lambda v: float(np.quantile(v, 0.95)),
            noise_max="max",
            draws="count",
        )
        .reset_index()
    )
    below = (
        read.merge(noise, on=keys, suffixes=("", "_noise"))
        .assign(n=lambda t: t["value_noise"] < t["value"])
        .groupby(keys)["n"]
        .sum()
        .rename("noise_draws_below_value")
        .reset_index()
    )
    out = read.merge(band, on=keys).merge(below, on=keys)
    out["below_power"] = out["group"].isin(below_groups())
    return out.assign(label=label), drops.assign(label=label), table, noise


# --- DX38 (plan s.5): counts and two-decimal summaries only ---


def hold_summary(books: dict, mk: dict, hold_map: dict) -> dict:
    s, cal = mk["start"], mk["cal"]
    out = {
        "panel_etfs": len(mk["tickers"]),
        "panel_etfs_with_hold": int(sum(t in hold_map for t in mk["tickers"])),
        "books": {},
    }
    for name, held in books.items():
        frame = pd.DataFrame(held[s:-1], index=cal[s:-1], columns=mk["tickers"])
        with_hold = held.copy()
        with_hold[s:-1] = apply_min_hold(frame, hold_map, cal[s + 1 :]).to_numpy(float)
        rows = {}
        for which, h in (("without_hold", held), ("with_hold", with_hold)):
            acc = account(h, mk)
            x = acc["total"] - mk["rf"][s + 1 :]
            equity = np.concatenate(
                [[1.0], np.cumprod(1 + acc["total"])]
            )  # from 1.0, as G52 tail.curve
            years = len(x) / base.YEAR
            rows[which] = {
                "cagr": round(float(equity[-1] ** (1 / years) - 1), 2),
                "sharpe_net": round(
                    float(x.mean() / x.std(ddof=1) * np.sqrt(base.YEAR)), 2
                ),
                "max_drawdown": round(
                    float((equity / np.maximum.accumulate(equity) - 1).min()), 2
                ),
                "avg_exposure": round(float(acc["gross"].mean()), 2),
                "turnover_per_year": round(
                    float(np.abs(np.diff(acc["held"], axis=0)).sum() / years), 2
                ),
            }
        out["books"][name] = rows
    return out


# --- the read ---


def spy_events(mk: dict) -> dict:
    """DX69's key events from SPY's own series over the read's window (no model output); G52's names kept."""
    s = mk["start"]
    daily = pd.DataFrame(
        {
            "position_date": outputs.iso(mk["cal"][s:-1]),
            "date": outputs.iso(mk["cal"][s + 1 :]),
            "spy__total": mk["ret"][s + 1 :, mk["tickers"].index(mk["spy"])],
        }
    )
    names = {}
    if G52_EVENTS.exists() and mk["assets"] is not None:
        names = {
            e["peak"]: e["name"] for e in json.loads(G52_EVENTS.read_text())["events"]
        }
    return make_events(outputs.spy_close(daily), names)


def read_all(mk: dict, inputs: dict, stage: Path, draws_file: Path) -> dict:
    """Every table of the read from in-memory inputs (``run`` loads the real ones, ``selftest`` made-up ones).
    ``inputs``: m1 / m2 {(label, kind): frame}, importance {label: frame}, b5, control, reference (summary or None),
    g52 (weights), events, hold_map. Returns the tables and what the page needs."""
    stage.mkdir(parents=True, exist_ok=True)
    built, cal = mk["built"], mk["cal"]
    cls = mk["assets"].set_index("asset").loc[mk["tickers"], "class"].to_numpy()
    timing, lo, by_class, book_rows, legs, costs = [], [], [], [], [], []
    quality, years, per_class, confusion, curves, m2_years, m2_curves = (
        [],
        [],
        [],
        [],
        [],
        [],
        [],
    )
    importance, ablation, auc, draws_long, hold, page = [], [], [], [], {}, {}
    for label in base.LABELS:
        pg = page[label] = {
            "books": {},
            "fields": {},
            "targets": {},
            "example": {},
            "m1": {},
            "m2": {},
        }
        books, main_value, tails = {}, {}, {}
        for kind in real.KINDS:
            ev, s = inputs["m1"][label, kind], inputs["m2"][label, kind]
            got, targets, fields, example = model_books(ev, s, kind, mk)
            books |= got
            pg["fields"][kind], pg["example"][kind] = fields, example
            pg["targets"] |= targets
            # 1. the main read: timing_sharpe on model one's read signals, unchanged (s.12 BC)
            signals = ev[read_mask(ev)][["p0", "col", "p1", "side"]]
            assert (
                int(signals["p0"].min()) == mk["start"]
            ), "the reads do not start at 2006's first close"
            daily, held, _ = timing_daily(built, signals)
            value = main_value[kind] = annual_sharpe(daily)
            assert value == items.timing_sharpe(
                built, signals
            ), "timing_daily differs from timing_sharpe"
            assert np.allclose(
                held, books[f"m1_{kind}"], rtol=0, atol=1e-15
            ), "main book != the control's book"
            sh = inputs["control"]
            sh = sh[(sh["label"] == label) & (sh["model"] == kind)]
            c, full = (
                sh[sh["set"] == "control"]["timing_sharpe"],
                sh[sh["set"] == "full"]["timing_sharpe"],
            )
            boot = months_for(mk, label, kind).sharpe(daily)
            lo_, hi_ = interval(boot)
            timing.append(
                {
                    "label": label,
                    "model": kind,
                    "book": f"m1_{kind}",
                    "timing_sharpe": value,
                    "lo": lo_,
                    "hi": hi_,
                    "shuffled_mean": float(c.mean()),
                    "shuffled_sd": float(c.std()),
                    "shuffled_draws": int(len(c)),
                    "shuffled_at_or_above": int((c >= value).sum()),
                    "z_vs_shuffled": float((value - c.mean()) / c.std()),
                    "full_mean": float(full.mean()),
                    "full_sd": float(full.std()),
                    "full_draws": int(len(full)),
                    "signals": int(len(signals)),
                }
            )
            draws_long.append(
                pd.DataFrame(
                    {
                        "label": label,
                        "book": f"m1_{kind}",
                        "stat": "main_timing_sharpe",
                        "draw": np.arange(N_BOOT),
                        "value": boot,
                    }
                )
            )
            row, yr, pc, conf, cv, frame1 = quality_rows(
                ev, label, kind, cal, inputs["control"]
            )
            quality.append(row)
            years.append(yr)
            per_class += pc
            confusion.append(conf)
            curves += cv
            pg["m1"][kind] = frame1
            m2y, m2c, frame2 = m2_rows(s, label, kind)
            m2_years.append(m2y)
            m2_curves += m2c
            pg["m2"][kind] = frame2
            auc.append(
                {
                    "label": label,
                    "model": kind,
                    "auc_within_year": row["auc_within_year"],
                    "auc_pooled": row["auc_pooled"],
                }
            )
        books |= no_model_books(inputs["m1"][label, real.KINDS[0]], inputs["g52"], mk)
        pg["books"] = books
        frame, cost = daily_frame(books, mk)
        pg["frame"] = frame
        costs += [{"label": label, **r} for r in cost]

        def lo_row(b: str, name: str, held: np.ndarray) -> tuple:
            point, dr, static, tim = lo_read(
                held, mk, months_for(mk, label, book_model(b))
            )
            row = {"label": label, "book": b, "name": name, **point}
            for k, v in dr.items():
                row[f"{k}_lo"], row[f"{k}_hi"] = interval(v)
                draws_long.append(
                    pd.DataFrame(
                        {
                            "label": label,
                            "book": b,
                            "stat": k,
                            "draw": np.arange(N_BOOT),
                            "value": v,
                        }
                    )
                )
            lo.append(row)
            return point, static, tim

        for b, held in books.items():
            point, static, tim = lo_row(b, book_name(b), held)
            if (
                b.startswith("m1_") and b.count("_") == 1
            ):  # the same number as the main read, by another path
                assert abs(point["timing_sharpe"] - main_value[b[3:]]) < 1e-12, b
            if b in NO_MODEL or b.count("_") == 1:
                for c_ in dict.fromkeys(cls):
                    by_class.append(
                        {
                            "label": label,
                            "book": b,
                            "class": c_,
                            "static": float(static[cls == c_].sum()),
                            "timing": float(tim[cls == c_].sum()),
                        }
                    )
            tails[b] = tail.book_row(frame, b)
            book_rows.append({"label": label, "name": book_name(b), **tails[b]})
        spy_col = mk["tickers"].index(mk["spy"])
        for (
            kind
        ) in (
            real.KINDS
        ):  # s.12 BC item 3: SPY plus cash at the main book's beta, a constant weight
            beta = tails[f"m1_{kind}"]["beta"]
            held = np.zeros(mk["eligible"].shape)
            held[:, spy_col] = beta
            name = f"同 β 的 SPY 加现金（β = {beta:.2f}，配{BOOK_NAMES['m1']}（{outputs.MODELS[kind]}））"
            point, _, _ = lo_row(f"spy_beta_m1_{kind}", name, held)
            assert (
                abs(point["timing"]) < 1e-15 and point["timing_sharpe"] == 0.0
            )  # the mean of a constant rounds
        legs += [
            {"label": label, **r}
            for r in tail.leg_rows(frame, inputs["events"]["events"], ["spy", *books])
        ]
        imp, drops, table, noise = importance_rows(
            inputs["importance"][label], inputs["b5"], label
        )
        importance.append(imp)
        ablation.append(drops)
        pg["importance"], pg["noise"] = table, noise
        main = {
            b: books[b]
            for b in books
            if b.count("_") == 1 and b.split("_")[0] in BOOK_NAMES
        }
        main["tsmom_g52"] = books["tsmom_g52"]
        hold[label] = hold_summary(main, mk, inputs["hold_map"])
    auc = pd.DataFrame(auc)
    if inputs["reference"] is not None:
        auc = null_worlds.against(auc, inputs["reference"])
    tables = {
        "timing.csv": pd.DataFrame(timing),
        "lo_books.csv": pd.DataFrame(lo),
        "lo_by_class.csv": pd.DataFrame(by_class),
        "auc.csv": auc,
        "m1_quality.csv": pd.DataFrame(quality),
        "m1_by_year.csv": pd.concat(years),
        "m1_per_class.csv": pd.DataFrame(per_class),
        "m1_calibration.csv": pd.DataFrame(curves),
        "m2_by_year.csv": pd.concat(m2_years),
        "m2_calibration.csv": pd.DataFrame(m2_curves),
        "importance.csv": pd.concat(importance),
        "ablation.csv": pd.concat(ablation),
        "books.csv": pd.DataFrame(book_rows),
        "legs.csv": pd.DataFrame(legs),
        "costs.csv": pd.DataFrame(costs),
    }
    for name, t in tables.items():
        t.to_csv(stage / name, index=False, float_format="%.8g")
    (stage / "m1_confusion.json").write_text(outputs.dump(confusion))
    (stage / "hold.json").write_text(outputs.dump(hold))
    pd.concat(draws_long).to_parquet(draws_file, index=False)
    return {"page": page, "tables": tables, "hold": hold}


# --- the DX79 page (outputs.write_run, the shared builder's files) ---


def fmt(x: float, spec: str) -> str:
    return (
        "—" if x is None or (isinstance(x, float) and np.isnan(x)) else format(x, spec)
    )


def pct(x: float) -> str:
    return fmt(x, ".1%")


def num(x: float) -> str:
    return fmt(x, ".2f")


def page_tables(label: str, tables: dict, hold: dict) -> list:
    """The read's tables for this label as the page's ``extra_tables``, each with its plain-words note (DX85)."""
    t = tables["timing.csv"].query("label == @label")
    lo = tables["lo_books.csv"].query("label == @label")
    timing = pd.DataFrame(
        {
            "模型": t["model"].map(outputs.MODELS),
            "择时夏普": t["timing_sharpe"].map(lambda v: fmt(v, ".3f")),
            "95% 区间（整月重抽 1,000 次）": [
                f"{a:.3f} 至 {b:.3f}" for a, b in zip(t["lo"], t["hi"])
            ],
            "打乱标签 60 次：均值 ± 逐次标准差": [
                f"{m:.3f} ± {s:.3f}"
                for m, s in zip(t["shuffled_mean"], t["shuffled_sd"])
            ],
            "60 次里不低于真实值的次数": t["shuffled_at_or_above"].astype(str),
        }
    )
    none = lo[lo["book"].isin(list(NO_MODEL)) | lo["book"].str.startswith("spy_beta_")]
    base_rows = pd.DataFrame(
        {
            "模型": none["name"],
            "择时夏普": none["timing_sharpe"].map(lambda v: fmt(v, ".3f")),
            "95% 区间（整月重抽 1,000 次）": [
                f"{a:.3f} 至 {b:.3f}"
                for a, b in zip(none["timing_sharpe_lo"], none["timing_sharpe_hi"])
            ],
            "打乱标签 60 次：均值 ± 逐次标准差": "—",
            "60 次里不低于真实值的次数": "—",
        }
    )
    books = pd.DataFrame(
        {
            "组合": lo["name"],
            "倾斜（年化）": [
                f"{v:.2%}（{a:.2%} 至 {b:.2%}）"
                for v, a, b in zip(lo["static"], lo["static_lo"], lo["static_hi"])
            ],
            "择时（年化）": [
                f"{v:.2%}（{a:.2%} 至 {b:.2%}）"
                for v, a, b in zip(lo["timing"], lo["timing_lo"], lo["timing_hi"])
            ],
            "择时夏普": [
                f"{v:.3f}（{a:.3f} 至 {b:.3f}）"
                for v, a, b in zip(
                    lo["timing_sharpe"], lo["timing_sharpe_lo"], lo["timing_sharpe_hi"]
                )
            ],
        }
    )
    auc = tables["auc.csv"].query("label == @label")
    have_ref = "mean" in auc
    auc_t = pd.DataFrame(
        {
            "模型": auc["model"].map(outputs.MODELS),
            "真实 ETF × 年 AUC": auc["auc_within_year"].map(lambda v: fmt(v, ".4f")),
            "随机价格参照：均值 ± 95% 半宽": [
                f"{m:.4f} ± {h:.4f}" for m, h in zip(auc["mean"], auc["half_width"])
            ]
            if have_ref
            else "—",
            "单个世界的标准差": auc["sd"].map(lambda v: fmt(v, ".4f")) if have_ref else "—",
            "差 d": auc["d"].map(lambda v: fmt(v, "+.4f")) if have_ref else "—",
            "d / 单个世界标准差": auc["d_over_sd"].map(lambda v: fmt(v, "+.2f"))
            if have_ref
            else "—",
            "世界数": auc["worlds"].astype(str) if have_ref else "—",
            "真实合并 AUC": auc["auc_pooled"].map(lambda v: fmt(v, ".4f")),
            "随机价格参照（合并）：均值 ± 单个世界的标准差": [
                f"{m:.4f} ± {s:.4f}"
                for m, s in zip(auc["pooled_mean"], auc["pooled_sd"])
            ]
            if have_ref
            else "—",
        }
    )
    ab = tables["ablation.csv"].query("label == @label")
    ablation = pd.DataFrame(
        {
            "模型": ab["model"].map(outputs.MODELS),
            "拿掉后重训": ab["group"].str.replace("drop:", "", regex=False),
            "样本外对数损失的增加": ab["value"].map(lambda v: fmt(v, ".5f")),
            "95% 区间（整月重抽）": [f"{a:.5f} 至 {b:.5f}" for a, b in zip(ab["lo"], ab["hi"])],
        }
    )
    h = hold[label]
    held = pd.DataFrame(
        [
            {
                "组合": book_name(b),
                "情形": "加 DX38 持有期" if k == "with_hold" else "不加",
                **{kk: format(vv, ".2f") for kk, vv in v.items()},
            }
            for b, r in h["books"].items()
            for k, v in r.items()
        ]
    )
    shown = [f"{st}_{k}" for k in real.KINDS for st in BOOK_NAMES] + list(NO_MODEL)
    br = tables["books.csv"].query("label == @label").set_index("book").loc[shown]
    baselines = pd.DataFrame(
        {
            "组合": br["name"].to_numpy(),
            "夏普（超额）": br["sharpe"].map(num).to_numpy(),
            "年化收益": br["annual_return"].map(pct).to_numpy(),
            "最大回撤": br["max_drawdown"].map(pct).to_numpy(),
            "Calmar": br["calmar"].map(num).to_numpy(),
            "平均总敞口": br["avg_gross"].map(num).to_numpy(),
            "对 SPY 的 beta": br["beta"].map(num).to_numpy(),
            "SPY 最差 5% 日的平均": br["spy_worst5_mean"]
            .map(lambda v: fmt(v, ".2%"))
            .to_numpy(),
            "最差 1% 日的平均（ES99）": br["es99"].map(lambda v: fmt(v, ".2%")).to_numpy(),
            "最差月": [
                f"{pct(v)}（{w}）"
                for v, w in zip(br["worst_month"], br["worst_month_when"])
            ],
            "月收益偏度": br["monthly_skew"].map(num).to_numpy(),
            "同 β 的 SPY + 现金：夏普 / 最大回撤 / Calmar": [
                f"{num(a)} / {pct(b)} / {num(c)}"
                for a, b, c in zip(
                    br["base_sharpe"], br["base_max_drawdown"], br["base_calmar"]
                )
            ],
        }
    )
    return [
        {
            "file": "main_timing.csv",
            "frame": pd.concat([timing, base_rows], ignore_index=True),
            "title": "主读数（DX87）：模型一等大小组合的择时项，年化夏普",
            "note": "问的是模型下注重的那些日子，之后的收益是不是也高：权重在 t 日收盘定好，乘 t+1 日的超额收益，"
            "所以没有 AUC 那种前后事件重叠的偏移。打乱标签 60 次的均值和逐次标准差是“标签里没有信息时这个数会散到哪里”；"
            "区间来自整月重抽 1,000 次。没有模型的组合放在下面作对照（SPY 持有的权重不动，择时项按构造为 0）。"
            "无事后通过线，只描述并给区间。",
        },
        {
            "file": "auc_reference.csv",
            "frame": auc_t,
            "title": "AUC（描述）与随机价格参照（翻转世界，固定做法）",
            "note": "参照 = 同一批拟合好的模型原样不动，给“每天所有 ETF 一起随机翻转方向”的价格打分：这种价格什么都预测不了，"
            "但前后事件的重叠还在，所以参照就是这个模型在没有信号时的读数（随机游走上 0.34–0.67，计划 s.12 AV）。"
            "d 除以单个世界的标准差，说明真实读数离这个读数有几个“世界与世界之间的差距”；不设线。"
            "VIX、BAA 利差和美元在世界里保留真实值，经由它们的那部分偏移不在参照里（计划 s.12 BC）。",
        },
        {
            "file": "books_vs_baselines.csv",
            "frame": baselines,
            "title": "组合与没有模型的基线：夏普、最大回撤、Calmar 与尾部（扣成本，每周成交，2006–2021）",
            "note": "不只看夏普（PP-117/118）：最大回撤是净值从高点到低点的最大跌幅，Calmar = 年化收益 ÷ 最大回撤；"
            "SPY 最差 5% 日的平均回答“股市大跌那几天这个组合在干什么”；最后一列是按本组合自己的 beta 配 SPY 加现金，"
            "敞口一样大时被动持有能拿到多少。",
        },
        {
            "file": "lo_books.csv",
            "frame": books,
            "title": "各组合的 Lo (2008) 分解（年化，未扣成本），括号内为整月重抽 1,000 次的 95% 区间",
            "note": outputs.LO_NOTE + "择时项的中心化用全样本均值；倾斜项每次重抽重算均值。模型二没有打乱标签的对照。",
        },
        {
            "file": "ablation.csv",
            "frame": ablation,
            "title": "去一族消融：拿掉一族后重训，样本外对数损失增加多少（没有噪声带）",
            "note": "与上面的排列重要性互补：排列是“打乱这组、模型不重训”，消融是“没有这组、模型重新学”；"
            "别的族能替它说话时消融读数就小。B5 只给了排列重要性的噪声带，这张表只有自己的区间。",
        },
        {
            "file": "dx38_hold.csv",
            "frame": held,
            "title": f"DX38 最短持有期（{h['panel_etfs']} 只中 {h['panel_etfs_with_hold']} 只有持有期；只给两位小数）",
            "note": "持有期在运行时加，只写个数和两位小数的汇总，不写名单。",
        },
    ]


def write_page(
    mk: dict,
    page: dict,
    tables: dict,
    hold: dict,
    inputs: dict,
    rates: pd.DataFrame,
    folder: Path,
    root: Path,
    rel: str,
) -> None:
    market_ = {
        k: mk[k]
        for k in ("cal", "tickers", "assets", "ret", "rf", "eligible", "spy", "start")
    }
    rows, outs = inputs["control"], []
    cal = mk["cal"]
    week = cal.to_period("W")
    fridays = np.flatnonzero(np.append(week[1:] != week[:-1], True))
    pos = int(fridays[np.searchsorted(fridays, (mk["start"] + len(cal)) // 2)])
    for label in base.LABELS:
        pg = page[label]
        books = []
        for kind in real.KINDS:
            for stem in ("m1", "m1m2"):
                bid = f"{stem}_{kind}"
                held = pg["books"][bid]
                books.append(
                    {
                        "id": bid,
                        "name": f"{BOOK_NAMES[stem]}（{outputs.MODELS[kind]}）",
                        "reference": f"m1_{kind}" if stem == "m1m2" else "equal_weight",
                        "held": held,
                        "fields": {
                            **pg["fields"][kind],
                            "target_weight": pg["targets"][bid],
                        },
                        "commission": commission(held, mk["price"], mk["start"]),
                    }
                )
        g = pg["books"]["tsmom_g52"]
        books.append(
            {
                "id": "tsmom",
                "name": NO_MODEL["tsmom_g52"],
                "reference": "equal_weight",
                "held": g,
                "fields": {
                    "direction": np.sign(g),
                    "target_weight": g,
                    "sigma": mk["sigma"] * np.sqrt(base.YEAR),
                },
                "commission": commission(g, mk["price"], mk["start"]),
            }
        )
        kind = "logistic"
        ev = inputs["m1"][label, kind]
        p = np.where(read_mask(ev)[:, None], ev[PROB].to_numpy(float), np.nan)
        ex_parts = pg["example"][kind]
        target = pg["targets"][f"m1m2_{kind}"]
        ex = outputs.example(
            ev,
            p,
            ex_parts["q_of"],
            np.nan_to_num(ex_parts["sized"]),
            target,
            mk["sigma"],
            mk["eligible"],
            cal,
            mk["tickers"],
            pos,
        )
        s = mk["start"]
        ex["exposure"] = [
            {
                "step": "模型一方向，等风险（逐日目标）",
                "avg_gross": round(
                    float(np.abs(pg["targets"][f"m1_{kind}"]).sum(axis=1)[s:-1].mean()),
                    4,
                ),
            },
            {
                "step": "加模型二下注大小（逐日目标）",
                "avg_gross": round(float(np.abs(target).sum(axis=1)[s:-1].mean()), 4),
            },
            {
                "step": "只在每周最后一个收盘成交（主组合）",
                "avg_gross": round(
                    float(np.abs(pg["books"][f"m1m2_{kind}"]).sum(axis=1)[s:-1].mean()),
                    4,
                ),
            },
        ]
        rid = outputs.RUNS[label]
        run = {
            "run_id": rid,
            "title": f"{rid}：训练段 2006–2021 样本外",
            "label": outputs.LABEL_NAMES[label],
            "books": books,
            "m1": pg["m1"],
            "m2": pg["m2"],
            "references": outputs.references_from(
                rows, rates, label, inputs["reference"]
            ),
            "importance": pg["importance"],
            "noise": outputs.noise_table(pg["noise"]),
            "controls": outputs.controls_from(rows, label),
            "compare_books": [
                f"{st}_{k}" for k in outputs.MODELS for st in ("m1", "m1m2")
            ],
            "below": below_rows(label),
            "derivation": outputs.derivation(ex),
            "case_books": ["m1_logistic", "m1m2_logistic"],
            "tables": [outputs.b2_table(label), *page_tables(label, tables, hold)],
        }
        outs.append(
            (run, outputs.write_run(folder / rid, market_, run, (root, f"{rel}/{rid}")))
        )
    intuition = outputs.INTUITION
    compare = [
        row for run, o in outs for row in outputs.compare_rows(run, o, inputs["events"])
    ]
    notes = auc_notes(outs)
    for row in compare:  # one text for both runs, so the builder shows it once
        if str(row.get("note", "")).startswith(outputs.AUC_DESCRIBED):
            row["note"] = notes.get(row["metric"], row["note"])
    outputs.write_deliverable(
        folder,
        list(outputs.RUNS.values()),
        TITLE,
        NOTES,
        inputs["events"],
        intuition,
        compare,
    )


def auc_notes(outs: list) -> dict:
    """compare.csv's AUC note per model with every run's random-price reference (DX87): the builder joins the
    runs' notes and keeps a repeated text once, so both runs carry the same text."""
    parts = {}
    for run, _ in outs:
        refs = run["references"]
        world = refs[
            (refs["reference"] == "random_price") & (refs["metric"] == "auc_within")
        ]
        for _, r in world.iterrows():
            parts.setdefault(outputs.MODELS[r["model"]], []).append(
                f"{run['run_id']} {r['value']:.3f} ± {r['sd']:.3f}（{int(r['n_draws'])} 个世界）"
            )
    head = f"{outputs.AUC_DESCRIBED}；随机价格参照（均值 ± 单个世界的标准差）："
    return {m: head + "，".join(p) for m, p in parts.items()}


def g52_check(frame: pd.DataFrame) -> dict:
    """The tsmom book rebuilt from G52's saved positions against G52's own daily series: same days, a small gap
    from the 0.01 signal steps and the borrow day count (G49: days / 360; here 1 / 252).
    """
    g = pd.read_csv(G52_DAILY)
    m = frame[["date", "rf", "tsmom_g52__total"]].merge(
        g[["date", "primary__total"]], on="date", how="inner"
    )
    a, b, rf = (m[c].to_numpy() for c in ("tsmom_g52__total", "primary__total", "rf"))
    return {
        "days": int(len(m)),
        "days_in_book": int(len(frame)),
        "corr": float(np.corrcoef(a, b)[0, 1]),
        "max_abs_daily_gap": float(np.abs(a - b).max()),
        "sharpe_here": float(tail.sharpe(a - rf)),
        "sharpe_g52": float(tail.sharpe(b - rf)),
    }


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def events() -> None:
    """DX69's events.json from SPY alone, written before any page (committed on its own)."""
    mk = market(panel.build())
    payload = spy_events(mk)
    DELIVERABLE.mkdir(parents=True, exist_ok=True)
    (DELIVERABLE / "events.json").write_text(outputs.dump(payload), encoding="utf-8")
    mine = {e["peak"]: e for e in payload["events"]}
    for e in json.loads(G52_EVENTS.read_text())["events"]:
        m = mine.get(e["peak"])
        print(
            e["peak"],
            e["trough"],
            f"{e['spy_return']:+.4f}",
            "| here:",
            m["trough"] if m else "-",
            f"{m['spy_return']:+.4f}" if m else "",
        )
    print(len(payload["events"]), "events; span", payload["span"])


def run() -> None:
    from core.universe import TradableRegistry

    if (STAGE / "timing.csv").exists():
        sys.exit("refused: stage C has been read (plan s.14: one read)")
    head, dirty = real.commit()
    if dirty:
        sys.exit(
            "refused: the study folder has uncommitted changes; the read runs on committed code only"
        )
    need = [
        FIT / f"oos_{st}_{lb}_{k}.parquet"
        for st in ("m1", "m2")
        for lb in base.LABELS
        for k in real.KINDS
    ]
    need += [FIT / f"importance_{lb}.parquet" for lb in base.LABELS]
    need += [REFERENCE, REFERENCE.with_suffix(".n.json"), DELIVERABLE / "events.json"]
    missing = [str(p.relative_to(ROOT)) for p in need if not p.exists()]
    if missing:
        sys.exit(f"refused: inputs missing: {missing}")
    registry = TradableRegistry.load()
    if not registry.available:
        sys.exit("refused: the local tradable list is not available (DX38)")
    step = "stage_c.py run"
    looks = json.loads(real.LOOKS.read_text()) if real.LOOKS.exists() else []
    if not any(r["step"] == step for r in looks):
        real.log_look(
            step,
            "C 阶段：训练段唯一一次真实读数（择时项、AUC 与随机价格参照、F1、校准、重要性对 B5 带、组合对基线、尾部）",
            base.CLOCK_TRAIN,
        )
    began = time.strftime("%Y-%m-%d %H:%M:%S")
    mk = market(panel.build())
    payload = spy_events(mk)
    assert payload == json.loads(
        (DELIVERABLE / "events.json").read_text()
    ), "events differ from the committed file"
    reference = null_worlds.reference_summary(REFERENCE)
    fit = (
        {  # positional row labels: the worked example indexes the probabilities by them
            (st, lb, k): pd.read_parquet(
                FIT / f"oos_{st}_{lb}_{k}.parquet"
            ).reset_index(drop=True)
            for st in ("m1", "m2")
            for lb in base.LABELS
            for k in real.KINDS
        }
    )
    inputs = {
        "m1": {(lb, k): fit["m1", lb, k] for lb in base.LABELS for k in real.KINDS},
        "m2": {(lb, k): fit["m2", lb, k] for lb in base.LABELS for k in real.KINDS},
        "importance": {
            lb: pd.read_parquet(FIT / f"importance_{lb}.parquet") for lb in base.LABELS
        },
        "b5": pd.read_csv(base.HERE / "data" / "controls_b5.csv"),
        "control": pd.read_csv(base.HERE / "data" / "controls_dx82.csv"),
        "reference": reference,
        "g52": g52_weights(mk),
        "events": payload,
        "hold_map": registry.hold_map(mk["tickers"]),
    }
    out = read_all(mk, inputs, STAGE, DRAWS)
    check = g52_check(out["page"][base.LABELS[0]]["frame"])
    rates = pd.read_csv(base.HERE / "data" / "controls_dx82_baserate.csv")
    write_page(
        mk,
        out["page"],
        out["tables"],
        out["hold"],
        inputs,
        rates,
        DELIVERABLE,
        ROOT,
        outputs.INPUTS,
    )
    meta = {
        "began": began,
        "ended": time.strftime("%Y-%m-%d %H:%M:%S"),
        "commit": head,
        "window": [
            outputs.iso(mk["cal"][mk["start"] + 1 : mk["start"] + 2])[0],
            outputs.iso(mk["cal"][-1:])[0],
        ],
        "seed_months": [
            walk.SEED,
            TAG,
            "label index",
            "model index (0 logistic, 1 hgb, 2 none)",
        ],
        "draws": N_BOOT,
        "draws_file": str(DRAWS.relative_to(ROOT)),
        "draws_sha256": digest(DRAWS),
        "inputs_sha256": {str(p.relative_to(ROOT)): digest(p) for p in need},
        "reference_worlds": json.loads(REFERENCE.with_suffix(".n.json").read_text()),
        "g52_check": check,
        "below_detection_power": {lb: below_rows(lb) for lb in base.LABELS},
    }
    (STAGE / "meta.json").write_text(outputs.dump(meta))
    print(
        "stage C written:",
        STAGE.relative_to(ROOT),
        "and",
        DELIVERABLE.relative_to(ROOT),
        "; read the tables",
    )


# --- checks on made-up data ---


def made_up_inputs(mk: dict, rng) -> dict:
    """Made-up fit outputs in the saved files' columns: model one's probabilities from the controls' walk-forward
    on made-up prices, model two's q as noise, made-up importance, B5 rows and control rows.
    """
    built = mk["built"]
    data, classes, cal = built["data"], built["classes"], mk["cal"]
    m1, m2 = {}, {}
    side_ts = np.sign(data["tr"].div(data["tr"].shift(base.YEAR)).sub(1).to_numpy())
    for label in base.LABELS:
        ev = base.events(data, label, classes).reset_index(drop=True)
        trees, linear = panel.matrices(built, ev)
        probs = items.walk_forward(
            {"logistic": linear, "hgb": trees}, ev, cal, FIRST - 1
        )
        ref = outputs.past_shares(ev, cal)
        for kind, p in probs.items():
            have = ~np.isnan(p).any(axis=1)
            f = ev[["p0", "col", "ticker", "t0", "p1", "t1", "y", "uniq"]].copy()
            f["fit_year"] = pd.Series(np.where(have, ev["t0"].dt.year, np.nan)).astype(
                "Int64"
            )
            for j, c in enumerate(CLASSES):
                f[f"p_{c}"] = p[:, j]
            f["side"] = np.where(have, outputs.side(np.nan_to_num(p)), np.nan)
            for j, c in enumerate(CLASSES):
                f[f"ref_base_{c}"] = ref[:, j]
            f["ref_tsmom"] = side_ts[ev["p0"].to_numpy(), ev["col"].to_numpy()]
            m1[label, kind] = f
            sig = f[have & (f["side"] != 0).to_numpy()]
            s = sig[
                ["p0", "col", "ticker", "t0", "p1", "t1", "side", "fit_year"]
            ].copy()
            s["meta"] = rng.integers(0, 2, len(s))
            s["w"] = 1.0
            s["q"] = np.clip(0.5 + rng.normal(0, 0.1, len(s)), 0.02, 0.98)
            m2[label, kind] = s
    groups = [f"family:{k}" for k in "ABCDEFHIJ"] + ["feature:mom21", "feature:rank21"]
    imp = {
        lb: pd.DataFrame(
            [
                {
                    "label": lb,
                    "model": m,
                    "group": g,
                    "value": v,
                    "lo": v - 0.004,
                    "hi": v + 0.004,
                }
                for m in real.KINDS
                for g, v in zip(
                    groups + ["drop:A", "drop:etf_effect"],
                    rng.uniform(0, 0.01, len(groups) + 2),
                )
            ]
        )
        for lb in base.LABELS
    }
    b5 = pd.DataFrame(
        [
            {
                "label": lb,
                "draw": k,
                "group": g,
                "model": m,
                "value": abs(rng.normal(0, 0.002)),
            }
            for lb in base.LABELS
            for m in real.KINDS
            for g in groups
            for k in range(20)
        ]
    )
    control = pd.DataFrame(
        [
            {
                "label": lb,
                "draw": k,
                "set": st,
                "model": m,
                "timing_sharpe": rng.normal(0.04, 0.24),
                "f1_macro": rng.normal(0.3, 0.01),
                "auc_within_year": rng.normal(0.5, 0.02),
                "auc_pooled": rng.normal(0.5, 0.02),
            }
            for lb in base.LABELS
            for m in real.KINDS
            for st, n in (
                ("control", negative_dx82.DRAWS),
                ("full", negative_dx82.REF_DRAWS),
            )
            for k in range(n)
        ]
    )
    reference = pd.DataFrame(
        [
            {
                "label": lb,
                "model": m,
                "worlds": 10,
                "mean": 0.5 + rng.normal(0, 0.01),
                "sd": 0.01,
                "pooled_mean": 0.5,
                "pooled_sd": 0.005,
            }
            for lb in base.LABELS
            for m in real.KINDS
        ]
    )
    reference["half_width"] = 1.96 * reference["sd"] / np.sqrt(reference["worlds"])
    return {
        "m1": m1,
        "m2": m2,
        "importance": imp,
        "b5": b5,
        "control": control,
        "reference": reference,
    }


def selftest(folder: str | None = None) -> None:
    """On made-up data: the commission with the 5 bps equals G49's ``Market.costs``; drawing each month once gives
    the point value; the Monday-Thursday rule; the whole read and the page writer end to end on made-up outputs
    (``timing_daily`` = ``timing_sharpe`` to the last bit and the main book = the control's book are asserted
    inside the read). Given ``folder``, the made-up page goes to ``folder/deliverable`` with its large files under
    this checkout's git-ignored ``SELFTEST_INPUTS`` (its earlier copy removed), for the builder's validate.
    """
    global FIRST
    built = items.made_up_built(n=1500, k=10)
    data = built["data"]
    cal = data["tr"].index
    data["rf"] = pd.Series(0.00008, index=cal)
    data.update(base.derive(data["tr"], data["rf"]))
    data["close"] = data["tr"]
    keep_first, FIRST = FIRST, cal[-1].year - 2
    try:
        mk = market(built)
        mk["assets"] = pd.DataFrame(
            {
                "asset": mk["tickers"],
                "name": mk["tickers"],
                "class": [built["classes"][t] for t in mk["tickers"]],
                "class_order": 0,
            }
        )
        rng = np.random.default_rng(87)
        held = rng.normal(0, 0.05, (len(cal), len(mk["tickers"]))) * mk["eligible"]
        mkt = walk.Market(
            {"tr": data["tr"], "close": data["close"], "rf": data["rf"]},
            data["eligible"],
            FIRST,
        )
        s = mkt.start
        trade = np.abs(
            np.diff(held[s:-1], axis=0, prepend=np.zeros((1, held.shape[1])))
        )
        mine = (commission(held, mk["price"], s) + trade * outputs.SLIP_BPS / 1e4).sum(
            axis=1
        )
        assert np.allclose(mine, mkt.costs(held[s : mkt.end]), rtol=0, atol=1e-15)
        assert COST.slippage_bps == outputs.SLIP_BPS
        for k in range(len(WEEKDAYS)):
            h = weekly_on(
                np.arange(len(cal), dtype=float)[:, None] * np.ones((1, 2)), cal, k
            )
            moved = np.flatnonzero(np.diff(h[:, 0]) != 0) + 1
            assert (cal[moved].weekday >= k).all() and pd.Series(
                cal[moved].to_period("W")
            ).is_unique
        x = rng.normal(0.001, 0.01, 400)
        months = Months(cal[:400], [1, 2, 3])
        months.draws = np.ones((1, months.m))
        months.n = months.draws @ np.bincount(months.ids, minlength=months.m)
        assert (
            abs(months.sharpe(x)[0] - annual_sharpe(x)) < 1e-12
            and abs(months.mean(x)[0] - x.mean()) < 1e-15
        )
        inputs = made_up_inputs(mk, rng)
        n = len(mk["tickers"])
        g = np.zeros((len(cal), n))
        g[mk["start"] :] = np.sign(rng.normal(size=(len(cal) - mk["start"], n))) / n
        inputs["g52"] = g * mk["eligible"]
        inputs["hold_map"] = {mk["tickers"][1]: 30}
        inputs["events"] = spy_events(mk)
        rates = pd.DataFrame({"label": list(base.LABELS) * 3, "auc_within_year": 0.5})
        with tempfile.TemporaryDirectory() as tmp:
            out = read_all(
                mk, inputs, Path(tmp) / "stage_c", Path(tmp) / "draws.parquet"
            )
            t = out["tables"]
            assert (
                len(t["timing.csv"]) == 4
                and t["timing.csv"]["timing_sharpe"].notna().all()
            )
            lo = t["lo_books.csv"]
            assert (
                lo["timing_lo"].le(lo["timing_hi"]).all()
                and lo["static_lo"].le(lo["static_hi"]).all()
            )
            assert (lo.query("book == 'spy_hold'")["timing"].abs() < 1e-15).all()
            assert len(pd.read_parquet(Path(tmp) / "draws.parquet")) == N_BOOT * (
                4 + 3 * len(lo)
            )
            for name in t:
                assert (Path(tmp) / "stage_c" / name).exists(), name
            assert set(t["auc.csv"]) >= {"mean", "sd", "d", "d_over_sd"}
            if folder is None:
                page, root = Path(tmp) / "deliverable", Path(tmp)
            else:
                page, root = Path(folder) / "deliverable", ROOT
                if (
                    ROOT / SELFTEST_INPUTS
                ).exists():  # this selftest's own earlier copy
                    shutil.rmtree(ROOT / SELFTEST_INPUTS)
            write_page(
                mk,
                out["page"],
                t,
                out["hold"],
                inputs,
                rates,
                page,
                root,
                SELFTEST_INPUTS,
            )
            refs = pd.read_csv(page / outputs.RUNS["cash"] / "references.csv")
            assert (refs["reference"] == "random_price").sum() == 2 * len(real.KINDS)
            assert (page / "deliverable.json").exists()
    finally:
        FIRST = keep_first
    print(
        "stage_c selftest ok",
        "" if folder is None else f"; page in {Path(folder) / 'deliverable'}",
    )


if __name__ == "__main__":
    {"selftest": selftest, "events": events, "run": run}[sys.argv[1]](*sys.argv[2:])
