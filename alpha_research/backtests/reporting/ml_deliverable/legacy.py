"""Convert the G49/G50/G52 saved layout (``daily_actual.csv.gz`` + G49's ``positions.npz``) into ``ml_deliverable/1``.

The old layout already holds the book-level daily series; the positions are int8 shares of the 1/N slot (rounded to 1%
of a slot, so weights add up to the daily exposure within half a percent of NAV). :func:`convert_run` writes one run
folder; :func:`g50` writes G50's whole deliverable folder (both primaries) so the shared builder can redraw G50's page.
Reads saved files only.
"""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import yaml

from .schema import GZIP, SCHEMA

REPO = Path(__file__).resolve().parents[4]
G50 = REPO / "knowledge" / "studies" / "2026-12-04_afml_walkthrough"
#: int8 shares of a 1/N slot: each asset is off by at most half a percent of its slot.
SLOT_ROUNDING = 0.005


def convert_run(
    daily_actual: Path,
    positions: Path,
    out: Path,
    meta: Dict,
    assets: pd.DataFrame,
    case_facts: Optional[Path] = None,
    extra_stats: Optional[pd.DataFrame] = None,
) -> Path:
    """One run folder from the old layout. ``meta`` is ``run.json`` without the generated keys."""
    out.mkdir(parents=True, exist_ok=True)
    daily = pd.read_csv(daily_actual)
    z = np.load(positions)
    if list(z["dates"]) != list(daily["position_date"]):
        raise ValueError(f"{positions}: dates differ from {daily_actual}")
    n_eligible = z["n_eligible"].astype(int)
    daily["n_eligible"] = n_eligible
    daily.to_csv(
        out / "daily.csv.gz", index=False, float_format="%.10g", compression=GZIP
    )
    tickers = [str(t) for t in z["tickers"]]
    for book in meta["books"]:
        share = z[book["id"]].astype(float) / 100.0
        w = share / n_eligible[:, None]
        rows, cols = np.nonzero(z[book["id"]])
        pd.DataFrame(
            {
                "date": np.asarray(z["dates"])[rows],
                "asset": np.asarray(tickers)[cols],
                "weight": w[rows, cols],
            }
        ).to_parquet(out / f"weights_{book['id']}.parquet", index=False)
    assets.to_csv(out / "assets.csv", index=False)
    meta = {**meta, "heat_scale": "slot", "weights_rounding": SLOT_ROUNDING}
    if extra_stats is not None:
        extra_stats.to_csv(out / "extra_stats.csv", index=False)
    if case_facts is not None and case_facts.exists():
        facts = json.loads(case_facts.read_text(encoding="utf-8"))
        own = {
            str(e["event"]): e["sentences"]
            for e in facts["events"]
            if e.get("sentences")
        }
        (out / "case_sentences.json").write_text(
            json.dumps(own, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    (out / "run.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


def g50_groups(study: Path = G50) -> List[tuple]:
    """G50's asset classes, read from its build.py without importing it (no data loader is touched)."""
    tree = ast.parse((study / "deliverable" / "build.py").read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in (
                "GROUPS",
                "SECTORS",
                "GROUP_ORDER",
                "NAME",
                "PRIMARY_NAME",
            ):
                # literals, or lists naming an earlier constant (GROUP_ORDER names SECTORS)
                code = compile(ast.Expression(node.value), "build.py", "eval")
                found[node.targets[0].id] = eval(
                    code, {"__builtins__": {}}, dict(found)
                )  # noqa: S307
    return found


def g50(out: Path, study: Path = G50) -> Path:
    """G50's deliverable folder (both primaries) in the new schema."""
    spec = g50_groups(study)
    universe = yaml.safe_load(
        (REPO / "config" / "universe" / "core_etfs.yaml").read_text()
    )
    core = [e for e in universe["etfs"] if e["role"] == "core"]
    lookup = {b: g for g, text in spec["GROUPS"].items() for b in text.split()}
    order = {g: k for k, g in enumerate(spec["GROUP_ORDER"])}
    assets = pd.DataFrame(
        [
            {
                "asset": e["ticker"],
                "name": e["bucket"],
                "class": lookup.get(e["bucket"], spec["SECTORS"]),
                "class_order": order[lookup.get(e["bucket"], spec["SECTORS"])],
            }
            for e in core
        ]
    )
    names, deliverable = spec["NAME"], study / "deliverable"
    colors = {
        "primary": "#111827",
        "gate_logistic": "#1b9e77",
        "gate_hgb": "#7570b3",
        "sized_logistic": "#66c2a5",
        "sized_hgb": "#b3a9e0",
    }
    extra_cols = [
        "trades_taken",
        "trade_hit_rate",
        "sharpe_before_costs",
        "cost_per_year",
        "borrow_per_year",
        "orders_per_year",
        "median_order_usd",
        "orders_at_minimum_fee",
    ]
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(deliverable / "events.json", out / "events.json")
    for primary in spec["PRIMARY_NAME"]:
        books = [
            {
                "id": b,
                "name": names[b],
                "reference": "equal_weight" if b == "primary" else "primary",
                "color": colors[b],
                "visible": not b.startswith("sized_"),
            }
            for b in (
                "primary",
                "gate_logistic",
                "gate_hgb",
                "sized_logistic",
                "sized_hgb",
            )
        ]
        stats = pd.read_csv(deliverable / primary / "stats.csv")
        meta = {
            "run_id": primary,
            "title": spec["PRIMARY_NAME"][primary],
            "label": "三重障碍（G49）",
            "model": "逻辑回归、HGB（G49）",
            "books": books,
            "benchmarks": [
                {"id": "spy", "name": names["spy"]},
                {"id": "equal_weight", "name": names["equal_weight"]},
            ],
            "case_books": [
                "primary",
                "gate_hgb" if primary == "trend" else "gate_logistic",
            ],
            "extra_stats": {
                "file": "extra_stats.csv",
                "columns": {
                    "sharpe_before_costs": {
                        "label": "扣费前夏普",
                        "format": "num",
                        "basis": "real",
                    },
                    "cost_per_year": {
                        "label": "年交易成本",
                        "format": "pct2",
                        "basis": "real",
                    },
                    "trade_hit_rate": {
                        "label": "笔胜率",
                        "format": "pct",
                        "basis": "real",
                    },
                },
            },
        }
        convert_run(
            deliverable / primary / "daily_actual.csv.gz",
            study / "data" / primary / "positions.npz",
            out / primary,
            meta,
            assets,
            case_facts=deliverable / primary / "case_facts.json",
            extra_stats=stats[["book"] + extra_cols],
        )
    hold = json.loads((study / "data" / "trend" / "hold.json").read_text())
    config = {
        "schema": SCHEMA,
        "kind": "pack",
        # G50's look log: row 2 read the trend primary, row 3 the reversion primary (G51e)
        "data_source": "real",
        "look": [2, 3],
        "looks": (study / "data" / "looks.json").relative_to(REPO).as_posix(),
        "title": "AFML 元标签走通演示：G49 交付包（共用构建器重建）",
        "runs": list(spec["PRIMARY_NAME"]),
        "events": "events.json",
        "seen_from": "2022-01-01",
        "notes": [
            "描述性读数，用的是看过的数据（含 2022-01 到 2025-09）。没有卡、没有试验、没有通过或不通过。",
            "成本和融券费与 G49 相同（NAV 10 万美元、IBKR 阶梯费率 + 5 基点滑点）。做空是研究持仓。",
            f"这里画的是加最短持有期（DX38）之前的仓位；104 只里 {hold['panel_etfs_with_hold']} 只带持有期。",
            "基准：SPY 总回报、一直持有、不扣成本；等权持有 = 同一批 ETF 各 1/N、总敞口 100%、扣同样的成本。",
            "这些组合的敞口远低于 100%，收益曲线低主要是因为大部分钱是现金；比好坏看夏普、回撤和同敞口基准，不看曲线高低。",
        ],
    }
    (out / "deliverable.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


__all__ = ["SLOT_ROUNDING", "convert_run", "g50", "g50_groups"]
