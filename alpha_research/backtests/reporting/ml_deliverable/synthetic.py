"""A synthetic ML deliverable folder (kind ``ml``): random data with a known shape, for tests and the render check.

Nothing here is a research result. Twelve made-up assets in three classes, a long/short momentum primary, a gate that
keeps the signals a fake model two likes, SPY with a planted 25% fall so the DX69 event rule finds an event.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .events import make_events
from .schema import SCHEMA

CLASSES = {
    "股票": ["EQA", "EQB", "EQC", "EQD", "EQE"],
    "债券": ["BDA", "BDB", "BDC", "BDD"],
    "商品": ["CMA", "CMB", "CMC"],
}


def make(out: Path, seed: int = 7, days: int = 1600) -> Path:
    rng = np.random.default_rng(seed)
    out = Path(out)
    run = out / "label_a"
    run.mkdir(parents=True, exist_ok=True)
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
    mom = np.vstack([np.zeros((50, k)), px[50:] / px[:-50] - 1])
    side = np.sign(mom)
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
                "p_m1": p_m1.ravel(),
                "q": q.ravel(),
                "size": (2 * q - 1).clip(0).ravel(),
            }
        )
        frame[frame["weight"] != 0].to_parquet(
            run / f"weights_{name}.parquet", index=False
        )
    daily["spy__total"], daily["spy__gross"], daily["spy__net"] = spy, 1.0, 1.0
    daily["equal_weight__total"] = rets.mean(axis=1)
    daily["equal_weight__gross"], daily["equal_weight__net"] = 1.0, 1.0
    pd.DataFrame(daily).to_csv(run / "daily.csv.gz", index=False, float_format="%.10g")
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
    spy_close = pd.Series(
        np.concatenate([[1.0], np.cumprod(1 + spy)]), index=pd.DatetimeIndex(closes)
    )
    (out / "events.json").write_text(
        json.dumps(make_events(spy_close), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    # model outputs: one event per asset every 5 sessions, weak skill
    rows = []
    for m, skill in (("logistic", 0.6), ("hgb", 0.4)):
        ev = []
        for t in range(60, n - 21, 5):
            for j, a in enumerate(tickers):
                y = int(rng.choice([-1, 0, 1], p=[0.35, 0.2, 0.45]))
                logits = rng.normal(0, 1, 3) + skill * np.array(
                    [y == -1, y == 0, y == 1], float
                )
                p = np.exp(logits) / np.exp(logits).sum()
                base = np.array([0.35, 0.2, 0.45]) + rng.normal(0, 0.01, 3)
                base = base / base.sum()
                ev.append(
                    {
                        "date": pos[t],
                        "asset": a,
                        "y": y,
                        "weight": rng.uniform(0.05, 1.0),
                        "test_year": int(pos[t][:4]),
                        "p__-1": p[0],
                        "p__0": p[1],
                        "p__1": p[2],
                        "ref_base__-1": base[0],
                        "ref_base__0": base[1],
                        "ref_base__1": base[2],
                    }
                )
        frame = pd.DataFrame(ev)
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
                    "note": "synthetic",
                }
            )
    pd.DataFrame(rows).to_csv(run / "references.csv", index=False)
    imp = []
    for m in ("logistic", "hgb"):
        for level, names in (
            ("family", ["A 动量", "B 波动", "C 宏观", "D 日历"]),
            ("feature", ["mom21", "vol63", "rate", "dow"]),
        ):
            for j, name in enumerate(names):
                v = float(rng.uniform(0.0, 0.01))
                imp.append(
                    {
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
                )
    pd.DataFrame(imp).to_csv(run / "importance.csv", index=False)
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
        "run_id": "label_a",
        "title": "合成标签 A",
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
    config = {
        "schema": SCHEMA,
        "kind": "ml",
        "title": "合成数据演示：ML 结果页（不是研究结果）",
        "runs": ["label_a"],
        "notes": ["全部是随机生成的合成数据，用来检查页面能不能画出来；数字没有任何含义。"],
    }
    (out / "deliverable.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


__all__ = ["make"]
