"""A synthetic ML deliverable folder (kind ``ml``): random data with a known shape, for tests and the render check.

Nothing here is a research result. Twelve made-up assets in three classes, a long/short momentum primary, a gate that
keeps the signals a fake model two likes, SPY with a planted 25% fall so the DX69 event rule finds an event. One run
per label; every label sees the same market, so the key events hold for all of them.

:func:`scale` writes the same kind of folder at G55's real size (G51c): 104 ETFs from 2005 to 2025-09, two labels,
five weekly books and six model outputs per position, for the page-size test.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd

from .events import make_events
from .schema import GZIP, SCHEMA, SYNTHETIC_MARK

CLASSES = {
    "股票": ["EQA", "EQB", "EQC", "EQD", "EQE"],
    "债券": ["BDA", "BDB", "BDC", "BDD"],
    "商品": ["CMA", "CMB", "CMC"],
}
LABELS = {
    "label_a": ("合成标签 A", [0.35, 0.2, 0.45]),
    "label_b": ("合成标签 B", [0.3, 0.4, 0.3]),
}
HORIZON = 21  # sessions a synthetic label lives


def base_rates(
    frame: pd.DataFrame, pos: Sequence[str], prior: Sequence[float], classes=(-1, 0, 1)
) -> pd.DataFrame:
    """The DX82 reference: per asset, the class shares among labels that ended before the test year starts.

    Fixed for the whole test year (one value per AUC stratum); the all-asset share stands in for an asset with no
    finished label yet, and ``prior`` for the first year.
    """
    year_start = {}
    for t, d in enumerate(pos):
        year_start.setdefault(int(d[:4]), t)
    end = frame["t"] + HORIZON
    out = pd.DataFrame(
        index=frame.index, columns=[f"ref_base__{c}" for c in classes], dtype=float
    )
    for year, start in year_start.items():
        rows = frame["test_year"] == year
        past = frame[end < start]
        pooled = past["y"].value_counts(normalize=True).reindex(classes, fill_value=0.0)
        if past.empty:
            pooled = pd.Series(prior, index=classes)
        shares = (
            past.groupby("asset")["y"]
            .value_counts(normalize=True)
            .unstack(fill_value=0.0)
        )
        shares = shares.reindex(columns=classes, fill_value=0.0)
        for a in frame.loc[rows, "asset"].unique():
            s = shares.loc[a] if a in shares.index else pooled
            for c in classes:
                out.loc[rows & (frame["asset"] == a), f"ref_base__{c}"] = float(s[c])
    return out


def _run(out: Path, label: str, market: dict, rng: np.random.Generator) -> None:
    title, prior = LABELS[label]
    run = out / label
    run.mkdir(parents=True, exist_ok=True)
    pos, dates, tickers, rf, spy, rets, side = (
        market[k] for k in ("pos", "dates", "tickers", "rf", "spy", "rets", "side")
    )
    n, k = len(dates), len(tickers)
    q = np.clip(0.5 + 0.08 * rng.standard_normal((n, k)), 0.01, 0.99)
    p_m1 = np.clip(0.5 + 0.1 * np.abs(rng.standard_normal((n, k))), 0.5, 0.99)
    w_primary = side / k
    w_gate = np.where(q > 0.5, w_primary, 0.0)
    cost = 0.0002
    books = {"primary": w_primary, "gate": w_gate}
    daily = {"date": dates, "position_date": pos, "rf": rf}
    for name, w in books.items():
        turnover = np.abs(np.diff(w, axis=0, prepend=0.0)).sum(axis=1)
        daily[f"{name}__total"] = (
            rf + (w * (rets - rf[:, None])).sum(axis=1) - cost * turnover
        )
        daily[f"{name}__gross"] = np.abs(w).sum(axis=1)
        daily[f"{name}__net"] = w.sum(axis=1)
        frame = pd.DataFrame(
            {
                "date": np.repeat(pos, k),
                "asset": np.tile(tickers, n),
                "weight": w.ravel(),
            }
        )
        if (
            name == "gate"
        ):  # model outputs exist for the gated book only; the primary has none (G51b item e)
            frame["p_m1"], frame["q"], frame["size"] = (
                p_m1.ravel(),
                q.ravel(),
                (2 * q - 1).clip(0).ravel(),
            )
        frame[frame["weight"] != 0].to_parquet(
            run / f"weights_{name}.parquet", index=False
        )
    daily["spy__total"], daily["spy__gross"], daily["spy__net"] = spy, 1.0, 1.0
    daily["equal_weight__total"] = rets.mean(axis=1)
    daily["equal_weight__gross"], daily["equal_weight__net"] = 1.0, 1.0
    pd.DataFrame(daily).to_csv(
        run / "daily.csv.gz", index=False, float_format="%.10g", compression=GZIP
    )
    pd.DataFrame(
        {"date": np.repeat(dates, k), "asset": np.tile(tickers, n), "ret": rets.ravel()}
    ).to_parquet(run / "asset_returns.parquet", index=False)
    pd.DataFrame(
        [
            {"asset": t, "name": f"合成 {t}", "class": c, "class_order": j}
            for j, (c, ts) in enumerate(CLASSES.items())
            for t in ts
        ]
    ).to_csv(run / "assets.csv", index=False)
    # model outputs: one event per asset every 5 sessions, weak skill
    rows = []
    for m, skill in (("logistic", 0.6), ("hgb", 0.4)):
        ev = []
        for t in range(60, n - HORIZON, 5):
            for a in tickers:
                y = int(rng.choice([-1, 0, 1], p=prior))
                logits = rng.normal(0, 1, 3) + skill * np.array(
                    [y == -1, y == 0, y == 1], float
                )
                p = np.exp(logits) / np.exp(logits).sum()
                ev.append(
                    {
                        "date": pos[t],
                        "t": t,
                        "asset": a,
                        "y": y,
                        "weight": rng.uniform(0.05, 1.0),
                        "test_year": int(pos[t][:4]),
                        "p__-1": p[0],
                        "p__0": p[1],
                        "p__1": p[2],
                    }
                )
        frame = pd.DataFrame(ev)
        frame = pd.concat([frame, base_rates(frame, pos, prior)], axis=1).drop(
            columns="t"
        )
        frame.to_parquet(run / f"oos_m1_{m}.parquet", index=False)
        sig = frame[frame["y"] != 0].copy()
        sig["y"] = (rng.uniform(size=len(sig)) < 0.52).astype(int)
        sig["q"] = np.clip(
            0.5 + 0.1 * (sig["y"] - 0.5) * skill + rng.normal(0, 0.06, len(sig)),
            0.01,
            0.99,
        )
        sig[["date", "asset", "y", "q", "weight", "test_year"]].to_parquet(
            run / f"oos_m2_{m}.parquet", index=False
        )
        for metric, value, sd in (
            ("auc_within", 0.500, 0.004),
            ("auc_pooled", 0.497, 0.006),
            ("macro_f1", 0.331, 0.006),
            ("m2_auc", 0.501, 0.005),
            ("m2_f1", 0.512, 0.02),
        ):
            rows.append(
                {
                    "model": m,
                    "metric": metric,
                    "reference": "shuffled",
                    "value": value,
                    "sd": sd,
                    "n_draws": 60,
                    "note": "合成",
                }
            )
        rows.append(
            {
                "model": m,
                "metric": "auc_within",
                "reference": "full model",
                "value": 0.512,
                "sd": np.nan,
                "n_draws": np.nan,
                "note": "只作参照，不设线",
            }
        )
    pd.DataFrame(rows).to_csv(run / "references.csv", index=False)
    imp, noise = [], []
    for m in ("logistic", "hgb"):
        for level, names in (
            ("family", ["A 动量", "B 波动", "C 宏观", "D 日历"]),
            ("feature", ["mom21", "vol63", "rate", "dow"]),
        ):
            for name in names:
                v = float(rng.uniform(0.0, 0.01))
                row = {
                    "model": m,
                    "level": level,
                    "name": name,
                    "value": v,
                    "lo": v - 0.004,
                    "hi": v + 0.004,
                    "noise_median": 0.0005,
                    "noise_p95": 0.004,
                    "below_power": name in ("C 宏观", "rate"),
                    "note": "与 vol63 相关 0.74，按对读" if name == "mom21" else "",
                }
                if (
                    level == "family"
                ):  # raw shuffled-label draws behind the family band (B5), 20 per row
                    draws = rng.normal(0.0005, 0.0015, 20)
                    noise += [
                        {
                            "model": m,
                            "level": level,
                            "name": name,
                            "draw": d,
                            "value": x,
                        }
                        for d, x in enumerate(draws)
                    ]
                    row["noise_median"] = float(np.median(draws))
                    row["noise_p95"] = float(np.quantile(draws, 0.95))
                imp.append(row)
    pd.DataFrame(imp).to_csv(run / "importance.csv", index=False)
    pd.DataFrame(noise).to_csv(run / "importance_noise.csv", index=False)
    pd.DataFrame(
        [
            {
                "name": "择时夏普（打乱标签）",
                "value": 0.08,
                "line": 0.25,
                "pass_if": "below",
                "draws": 20,
                "note": "合成；线来自计划",
            },
            {
                "name": "植入信号找到次数（日期层面）",
                "value": 15,
                "line": 16,
                "pass_if": "above",
                "draws": 20,
                "format": "int",
                "note": "合成；低于线，所以这类读数标“低于检出能力”",
            },
            {
                "name": "完整模型的择时夏普",
                "value": 0.31,
                "line": np.nan,
                "pass_if": np.nan,
                "draws": np.nan,
                "note": "只作参照，不设线",
            },
        ]
    ).to_csv(run / "controls.csv", index=False)
    derivation = {
        "timing": "日期 t 的目标权重只用到 t 收盘为止的数据；周五收盘后算，下一个交易日按收盘价执行。",
        "steps": [
            {
                "name": "模型一给方向",
                "latex": r"d_{i,t} = \mathrm{sign}(P(+1) - P(-1))",
                "numbers": "P(0) 最大时不下单",
                "plain": "模型一说涨的概率比跌的大就做多，反之做空。",
            },
            {
                "name": "模型二的概率变成下注大小",
                "latex": r"z = \frac{q - 0.5}{\sqrt{q(1-q)}},\quad m = 2\Phi(z) - 1",
                "numbers": "q ≤ 0.5 时 m = 0",
                "plain": "模型二越有把握，仓位越大；没有把握就不下。",
            },
            {
                "name": "按波动缩放",
                "latex": r"w_{i,t} = \frac{d_{i,t}\, m_{i,t}}{N} \cdot \frac{\sigma^*}{\max(\sigma_{i,t},\ 5\%)}",
                "numbers": "σ* = 10%，波动下限 5%",
                "plain": "波动大的资产给小一点的仓位。",
            },
        ],
        "example": {
            "asset": "EQA",
            "date": pos[n * 9 // 16],
            "rows": [
                ["P(+1)", "0.47"],
                ["P(−1)", "0.31"],
                ["方向", "+1"],
                ["q", "0.58"],
                ["z", "0.162"],
                ["m", "0.129"],
                ["σ", "18%"],
                ["目标权重", "+0.60% NAV"],
            ],
        },
        "exposure": [
            {"step": "主信号（1/N）", "avg_gross": 1.0},
            {"step": "加门控", "avg_gross": 0.5},
            {"step": "加下注大小", "avg_gross": 0.11},
        ],
    }
    (run / "derivation.json").write_text(
        json.dumps(derivation, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    meta = {
        "run_id": label,
        "title": title,
        "label": "合成三重障碍",
        "model": "逻辑回归、HGB（合成）",
        "books": [
            {"id": "primary", "name": "主信号（合成）", "reference": "equal_weight"},
            {"id": "gate", "name": "门控（合成）", "reference": "primary"},
        ],
        "benchmarks": [
            {"id": "spy", "name": "SPY（合成）"},
            {"id": "equal_weight", "name": "等权持有（合成 12 只）"},
        ],
        "heat_scale": "max",
        "position_fields": ["p_m1", "q", "size"],
        "sample_every": 5,
        "models": [{"id": "logistic", "name": "逻辑回归"}, {"id": "hgb", "name": "HGB"}],
        "classes": [-1, 0, 1],
        "bet_probability": "m2",
        "f1_threshold": 0.5,
        "below_detection_power": [
            {"what": "日期层面的读数", "where": "B3：植入信号 20 次找到 15 次，低于 16 次的线"}
        ],
    }
    (run / "run.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
    )


def make(
    out: Path, seed: int = 7, days: int = 1600, labels: Sequence[str] = ("label_a",)
) -> Path:
    rng = np.random.default_rng(seed)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    closes = pd.bdate_range("2014-01-02", periods=days + 1).strftime("%Y-%m-%d")
    pos, dates = list(closes[:-1]), list(closes[1:])
    tickers = [t for ts in CLASSES.values() for t in ts]
    n, k = days, len(tickers)
    rf = np.full(n, 0.00008)
    spy = rng.normal(0.0004, 0.011, n)
    fall = int(0.44 * n)  # a planted fall of about 30%, 44% of the way in
    spy[fall : fall + 60] = rng.normal(-0.006, 0.02, 60)
    beta = rng.uniform(0.2, 1.1, k)
    rets = rf[:, None] + beta * (spy - rf)[:, None] + rng.normal(0.0001, 0.008, (n, k))
    # momentum primary: sign of the trailing 50-day return known at the position close, 1/N slot
    px = np.cumprod(1 + rets, axis=0)
    side = np.sign(np.vstack([np.zeros((50, k)), px[50:] / px[:-50] - 1]))
    market = {
        "pos": pos,
        "dates": dates,
        "tickers": tickers,
        "rf": rf,
        "spy": spy,
        "rets": rets,
        "side": side,
    }
    spy_close = pd.Series(
        np.concatenate([[1.0], np.cumprod(1 + spy)]), index=pd.DatetimeIndex(closes)
    )
    (out / "events.json").write_text(
        json.dumps(make_events(spy_close), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    for label in labels:
        _run(out, label, market, rng)
    # the cross-run table: numbers given by the study, or a statistic the builder fills (book + stat)
    rows = []
    for j, label in enumerate(labels):
        rows += [
            {
                "section": "模型质量",
                "metric": "ETF × 年 AUC（逻辑回归，合成）",
                "run": label,
                "value": 0.503 - 0.002 * j,
                "format": "num3",
                "note": "合成数字",
            },
            {
                "section": "组合",
                "metric": "夏普（门控）",
                "run": label,
                "book": "gate",
                "stat": "sharpe",
                "format": "num",
            },
            {
                "section": "组合",
                "metric": "最大回撤（门控）",
                "run": label,
                "book": "gate",
                "stat": "max_drawdown",
                "format": "pct",
            },
            {
                "section": "尾部",
                "metric": "SPY 最差 5% 日子的平均日收益（门控）",
                "run": label,
                "book": "gate",
                "stat": "spy_worst5_mean",
                "format": "pct2",
            },
        ]
    pd.DataFrame(rows).to_csv(out / "compare.csv", index=False)
    config = {
        "schema": SCHEMA,
        "kind": "ml",
        "data_source": "synthetic",
        "title": f"{SYNTHETIC_MARK}合成数据演示：ML 结果页",
        "runs": list(labels),
        "compare_basis": "real",
        "notes": ["全部是随机生成的合成数据，用来检查页面能不能画出来；数字没有任何含义。"],
    }
    (out / "deliverable.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


# ---------------------------------------------------------------------------
# G55's real size (G51c): the page-size fixture
# ---------------------------------------------------------------------------

SCALE_MODELS = {"logistic": "逻辑回归", "hgb": "HGB"}
SCALE_FIELDS = ["direction", "p_m1", "q", "size", "target_weight", "sigma"]
VOL_FLOOR = 0.05  # G55's equal-risk sizing floors an asset's annual volatility at 5%


def _iso(days) -> np.ndarray:
    return np.asarray(pd.DatetimeIndex(days).strftime("%Y-%m-%d"))


def _equal_risk(a: np.ndarray, sigma: np.ndarray, eligible: np.ndarray) -> np.ndarray:
    """G55's sizing: w = (a / s) / sum_j (1 / s_j) over the day's eligible assets, s = max(annual sigma, 5%)."""
    inverse = np.where(eligible, 1 / np.maximum(sigma, VOL_FLOOR), 0.0)
    return a * inverse / np.maximum(inverse.sum(axis=1, keepdims=True), 1e-12)


def _weekly(w: np.ndarray, closes: pd.DatetimeIndex) -> np.ndarray:
    """Trade only at the week's last close, to that close's target, and hold it (G55's main books)."""
    week = closes.to_period("W")
    last = np.append(week[1:] != week[:-1], True)
    return (
        pd.DataFrame(np.where(last[:, None], w, np.nan)).ffill().fillna(0.0).to_numpy()
    )


def _smooth(rng: np.random.Generator, shape: tuple, halflife: float = 10) -> np.ndarray:
    """Made-up model output: exponentially smoothed noise, as G55's size test draws it."""
    return (
        pd.DataFrame(rng.standard_normal(shape))
        .ewm(halflife=halflife)
        .mean()
        .to_numpy()
    )


def _long(dates, tickers, keep: np.ndarray, columns: dict) -> pd.DataFrame:
    i, j = np.nonzero(keep)
    return pd.DataFrame(
        {
            "date": np.asarray(dates)[i],
            "asset": np.asarray(tickers)[j],
            **{k: v[i, j] for k, v in columns.items()},
        }
    )


def scale(
    out: Path,
    assets: int = 104,
    first: str = "2005-01-03",
    last: str = "2025-09-30",
    book_start: str = "2006-01-01",
    labels: Sequence[str] = ("label_a", "label_b"),
    event_share: float = 0.5,
    seed: int = 104,
) -> Path:
    """A made-up ML deliverable at G55's real size, to test the page's size and build time (G51c).

    ``assets`` ETFs (three in ten start later), sessions from ``first`` to ``last``, books from ``book_start``; per
    label the five books G55 runs (model one alone and model one + model two for each of two model types, and a
    time-series momentum book), each holding its target from the week's last close; every model output G55 keeps
    (direction, q, size, target weight, sigma) plus model one's probability, and model one's events on
    ``event_share`` of the eligible asset-days. Nothing here is a research result.
    """
    rng = np.random.default_rng(seed)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cal = pd.bdate_range(first, last)
    n, k = len(cal), assets
    tickers = [f"E{j:03d}" for j in range(k)]
    vol = np.geomspace(0.003, 0.03, k)
    spy = int(np.argmin(np.abs(vol - 0.012)))
    born = np.where(rng.random(k) < 0.3, rng.integers(0, n // 3, k), 0)
    born[spy] = 0
    days = np.arange(n)[:, None]
    ret = rng.standard_normal((n, k)) * vol + 0.0002
    fall = int(
        0.44 * n
    )  # a planted fall in the SPY stand-in, so the DX69 event rule finds an event
    ret[fall : fall + 60, spy] = rng.normal(-0.006, 0.02, 60)
    ret = np.where(days > born, ret, np.nan)
    eligible = days > born + 60
    # an annualised, exponentially weighted volatility estimate that moves from day to day as a real one does, so the
    # page packs these outputs no better than it would G55's
    sigma = pd.DataFrame(ret).ewm(
        halflife=21, min_periods=20
    ).std().to_numpy() * np.sqrt(252)
    rf = np.full(n, 0.00008)
    start = int(cal.searchsorted(pd.Timestamp(book_start)))
    pos, dates = _iso(cal[start:-1]), _iso(cal[start + 1 :])
    x = np.nan_to_num(ret[start + 1 :]) - rf[start + 1 :, None]
    names = ("甲类", "乙类", "丙类")
    assets_frame = pd.DataFrame(
        {
            "asset": tickers,
            "name": [f"合成 {t}" for t in tickers],
            "class": [names[j % 3] for j in range(k)],
            "class_order": [j % 3 for j in range(k)],
        }
    )
    level = pd.DataFrame(np.log1p(np.nan_to_num(ret))).cumsum()
    tsmom = np.where(
        eligible, np.sign((level - level.shift(252)).fillna(0.0).to_numpy()), 0.0
    )
    spy_close = pd.Series(
        np.concatenate([[1.0], np.cumprod(1 + np.nan_to_num(ret[start + 1 :, spy]))]),
        index=pd.DatetimeIndex(cal[start:]),
    )
    (out / "events.json").write_text(
        json.dumps(make_events(spy_close), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    families = [f"{c} 族" for c in "ABCDEFHIJ"]
    features = [f"f{i:02d}" for i in range(53)]
    for label in labels:
        title, prior = LABELS[label]
        run = out / label
        run.mkdir(parents=True, exist_ok=True)
        daily = {"date": dates, "position_date": pos, "rf": rf[start + 1 :]}
        books, refs, imp, noise = [], [], [], []
        for kind, kind_name in SCALE_MODELS.items():
            a = np.where(eligible, np.tanh(3 * _smooth(rng, (n, k))), 0.0)
            direction, bet = np.sign(a), np.abs(a)
            p_m1 = np.where(
                eligible, 0.34 + 0.6 * np.abs(np.tanh(2 * _smooth(rng, (n, k)))), np.nan
            )
            fields = {
                "direction": direction,
                "p_m1": p_m1,
                "q": 0.5 + 0.4 * bet,
                "size": bet,
                "sigma": sigma,
            }
            for book, signal, name, reference in (
                (f"m1_{kind}", direction, f"模型一，等大小（{kind_name}）", "equal_weight"),
                (f"m1m2_{kind}", a, f"模型一 + 模型二定大小（{kind_name}）", f"m1_{kind}"),
            ):
                target = _equal_risk(signal, sigma, eligible)
                books.append(
                    (book, name, reference, target, {**fields, "target_weight": target})
                )
            # model one's events (the DX82 reference fixed per asset and test year) and model two's
            i, j = np.nonzero(
                eligible[start:-1] & (rng.random((n - start - 1, k)) < event_share)
            )
            year = cal[start:-1][i].year.to_numpy()
            stratum = pd.Series(list(zip(j, year))).factorize()[0]
            shares = rng.dirichlet([3, 4, 3], stratum.max() + 1)[stratum]
            p = rng.dirichlet([2, 3, 2], len(i))
            m1 = pd.DataFrame(
                {
                    "date": pos[i],
                    "asset": np.asarray(tickers)[j],
                    "y": rng.choice([-1, 0, 1], len(i), p=prior),
                    "weight": rng.uniform(0.02, 0.2, len(i)),
                    "test_year": year,
                }
            )
            for c_i, c in enumerate((-1, 0, 1)):
                m1[f"p__{c}"] = p[:, c_i]
            for c_i, c in enumerate((-1, 0, 1)):
                m1[f"ref_base__{c}"] = shares[:, c_i]
            m1.to_parquet(run / f"oos_m1_{kind}.parquet", index=False)
            sig = direction[start:-1][i, j] != 0
            pd.DataFrame(
                {
                    "date": m1["date"].to_numpy()[sig],
                    "asset": m1["asset"].to_numpy()[sig],
                    "y": rng.integers(0, 2, int(sig.sum())),
                    "q": fields["q"][start:-1][i, j][sig],
                    "weight": m1["weight"].to_numpy()[sig],
                    "test_year": year[sig],
                }
            ).to_parquet(run / f"oos_m2_{kind}.parquet", index=False)
            for metric, value, sd in (
                ("auc_within", 0.500, 0.004),
                ("auc_pooled", 0.497, 0.006),
                ("macro_f1", 0.331, 0.006),
                ("m2_auc", 0.501, 0.005),
                ("m2_f1", 0.512, 0.02),
            ):
                refs.append(
                    {
                        "model": kind,
                        "metric": metric,
                        "reference": "shuffled",
                        "value": value,
                        "sd": sd,
                        "n_draws": 60,
                        "note": "合成",
                    }
                )
            for level_name, group_names in (
                ("family", families),
                ("feature", features),
            ):
                for g in group_names:
                    draws = np.abs(rng.normal(0, 0.002, 20))
                    v = float(rng.uniform(0, 0.01))
                    imp.append(
                        {
                            "model": kind,
                            "level": level_name,
                            "name": g,
                            "value": v,
                            "lo": v - 0.004,
                            "hi": v + 0.004,
                            "noise_median": float(np.median(draws)),
                            "noise_p95": float(np.quantile(draws, 0.95)),
                            "below_power": False,
                            "note": "",
                        }
                    )
                    noise += [
                        {
                            "model": kind,
                            "level": level_name,
                            "name": g,
                            "draw": d,
                            "value": float(dv),
                        }
                        for d, dv in enumerate(draws)
                    ]
        books.append(
            (
                "tsmom",
                "不加门控的时序动量（合成）",
                "equal_weight",
                _equal_risk(tsmom, sigma, eligible),
                {"direction": tsmom, "sigma": sigma},
            )
        )
        for book, _, _, target, fields in books:
            held = _weekly(target, cal)
            h = held[start:-1]
            trade = np.abs(np.diff(h, axis=0, prepend=np.zeros((1, k))))
            daily[f"{book}__total"] = (
                rf[start + 1 :] + (h * x).sum(axis=1) - 0.0005 * trade.sum(axis=1)
            )
            daily[f"{book}__gross"] = np.abs(h).sum(axis=1)
            daily[f"{book}__net"] = h.sum(axis=1)
            _long(
                pos,
                tickers,
                h != 0,
                {"weight": h, **{f: v[start:-1] for f, v in fields.items()}},
            ).to_parquet(run / f"weights_{book}.parquet", index=False)
        held_ew = np.where(eligible[:-1], ret[1:], np.nan)
        count = (~np.isnan(held_ew)).sum(axis=1)
        ew = np.where(count > 0, np.nansum(held_ew, axis=1) / np.maximum(count, 1), 0.0)
        daily |= {
            "spy__total": np.nan_to_num(ret[start + 1 :, spy]),
            "spy__gross": 1.0,
            "spy__net": 1.0,
            "equal_weight__total": ew[start:],
            "equal_weight__gross": 1.0,
            "equal_weight__net": 1.0,
            "n_eligible": eligible[start:-1].sum(axis=1),
        }
        pd.DataFrame(daily).to_csv(
            run / "daily.csv.gz", index=False, float_format="%.12g", compression=GZIP
        )
        have = ~np.isnan(ret[start + 1 :])
        _long(dates, tickers, have, {"ret": ret[start + 1 :]}).to_parquet(
            run / "asset_returns.parquet", index=False
        )
        assets_frame.to_csv(run / "assets.csv", index=False)
        pd.DataFrame(refs).to_csv(run / "references.csv", index=False)
        pd.DataFrame(imp).to_csv(run / "importance.csv", index=False)
        pd.DataFrame(noise).to_csv(run / "importance_noise.csv", index=False)
        pd.DataFrame(
            [
                {
                    "name": "择时夏普（打乱标签）",
                    "value": 0.08,
                    "line": 0.25,
                    "pass_if": "below",
                    "draws": 60,
                    "note": "合成",
                }
            ]
        ).to_csv(run / "controls.csv", index=False)
        (run / "derivation.json").write_text(
            json.dumps(
                {
                    "timing": "目标权重只用到当周最后一个收盘为止的数据，在那个收盘调仓（合成）。",
                    "steps": [
                        {
                            "name": "按波动等风险",
                            "latex": r"w_{i,t} = \frac{a_{i,t} / s_i}{\sum_j 1 / s_j},\quad s_i = \max(\sigma_i,\ 5\%)",
                            "numbers": "合成",
                            "plain": "波动大的资产给小一点的仓位，总敞口不超过 1。",
                        }
                    ],
                    "example": {
                        "asset": tickers[0],
                        "date": pos[0],
                        "rows": [["a", "0.1"]],
                    },
                    "exposure": [{"step": "合成", "avg_gross": 0.5}],
                },
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
        meta = {
            "run_id": label,
            "title": f"{title}（真实规模的编造输出：只测页面大小）",
            "label": "合成三重障碍",
            "model": "、".join(SCALE_MODELS.values()) + "（合成）",
            "books": [
                {"id": b, "name": name, "reference": ref}
                for b, name, ref, _, _ in books
            ],
            "benchmarks": [
                {"id": "spy", "name": "SPY（合成）"},
                {"id": "equal_weight", "name": "等权持有（当天合格的合成 ETF）"},
            ],
            "heat_scale": "slot",
            "position_fields": SCALE_FIELDS,
            "case_books": ["m1_logistic", "m1m2_logistic"],
            "sample_every": "week",
            "models": [{"id": m, "name": v} for m, v in SCALE_MODELS.items()],
            "classes": [-1, 0, 1],
            "bet_probability": "m2",
            "f1_threshold": 0.5,
        }
        (run / "run.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    rows = []
    for label in labels:
        rows += [
            {
                "section": "组合",
                "metric": f"夏普（{b}）",
                "run": label,
                "book": b,
                "stat": "sharpe",
                "format": "num",
            }
            for b in ("m1_logistic", "m1m2_logistic")
        ]
    pd.DataFrame(rows).to_csv(out / "compare.csv", index=False)
    (out / "deliverable.json").write_text(
        json.dumps(
            {
                "schema": SCHEMA,
                "kind": "ml",
                "data_source": "synthetic",
                "title": f"{SYNTHETIC_MARK}真实规模的编造输出：只测页面大小",
                "runs": list(labels),
                "compare_basis": "real",
                "notes": ["全部是编造的输出，规模与 G55 的真实运行相同，只用来测页面大小和构建时间；数字没有任何含义。"],
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    return out


__all__ = ["LABELS", "SCALE_FIELDS", "base_rates", "make", "scale"]
