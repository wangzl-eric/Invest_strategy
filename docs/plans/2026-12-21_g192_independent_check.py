"""Independent check of PR 367 (G183, the parameter-sensitivity read) for G192.

2026-12-21, researcher session spare-4. Uses the repo's entrypoints and engine and none of ``param_read``'s
code: its own grid, its own in-between speeds, its own tables. Training years only (to 2021-12-31), no trial.

Run in a checkout that holds PR 367 (868b8fec), with DATA_LAKE_ROOT set and RUNS = the folder of recorded runs:

    PYTHONPATH=. RUNS=<data/backtest_runs> python <this file> <out.json>
"""

from __future__ import annotations

import copy
import itertools
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

import alpha_research.backtests.runners.sector_rotation as sector
from alpha_research.backtests.stats.sharpe_tests import expected_max_z
from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory.config import load_factory_config
from alpha_research.review import pipeline
from alpha_research.review.engine import equal_weight_baseline, run_weights_backtest
from alpha_research.signals.library import trend

END, SCALES = "2021-12-31", [0.5, 0.8, 1.2, 2.0]
SAVED = Path("knowledge/studies/2026-12-20_param_sensitivity/results")
BOOKS = {"rp_trend_book_v1": "d8cba4eb", "sector_rotation_v1": "dbc75d7c"}


def sharpe(x):
    return x.mean() / x.std() * 252**0.5


def own(x, basket):
    """Sharpe of what is left after taking out the book's beta to the equal-weight basket."""
    return sharpe(x - np.polyfit(basket, x, 1)[0] * basket)


def between(table, speeds):
    """The printed scalars plus the missing speeds, on the log-log line through the two nearest."""
    out, known = dict(table), sorted(table)
    for s in (s for s in speeds if s not in table):
        low, high = [k for k in known if k < s], [k for k in known if k > s]
        a, b = (low[-1], high[0]) if low and high else known[-2:] if low else known[:2]
        share = (math.log(s) - math.log(a)) / (math.log(b) - math.log(a))
        out[s] = math.exp((1 - share) * math.log(table[a]) + share * math.log(table[b]))
    return out


def scaled(value, factor):
    if isinstance(value, list):
        return [scaled(v, factor) for v in value]
    return max(1, round(value * factor)) if isinstance(value, int) else value * factor


def grid(book, params):
    if book.startswith("rp"):
        knobs = {
            k: [[k]]
            for k in (
                "vol_target",
                "gross_max",
                "vol_window",
                "cov_window",
                "max_weight",
            )
        }
        first, second = ["gate", "signals", 0, "params"], [
            "gate",
            "signals",
            1,
            "params",
        ]
        knobs["gate.signals.0.params.vol_span"] = [[*first, "vol_span"]]
        knobs["gate.cap"] = [["gate", "cap"]]
        for k in ("recover_above", "flat_days", "probation_days"):
            knobs[f"drawdown_rules.{k}"] = [["drawdown_rules", k]]
        knobs["trend"] = [[*first, "speeds"], [*second, "lookbacks"]]
    else:
        knobs = {k: [[k]] for k in params}
    settings = {"x1": params}
    for name, paths in knobs.items():
        for factor in SCALES:
            new = copy.deepcopy(params)
            for path in paths:
                node = new
                for key in path[:-1]:
                    node = node[key]
                node[path[-1]] = scaled(node[path[-1]], factor)
            settings[f"{name} x{factor:g}"] = new
    return settings, list(knobs)


def weigh(task):
    build, prices, macro, params = task
    signals = (params.get("gate") or {}).get("signals", [])
    kept = trend.EWMAC_SCALARS, trend.BREAKOUT_SCALARS
    trend.EWMAC_SCALARS = between(
        kept[0], [v for s in signals for v in s["params"].get("speeds", [])]
    )
    trend.BREAKOUT_SCALARS = between(
        kept[1], [v for s in signals for v in s["params"].get("lookbacks", [])]
    )
    try:
        weights = build(prices, macro, params)
    finally:
        trend.EWMAC_SCALARS, trend.BREAKOUT_SCALARS = kept
    weights.attrs = {}
    return weights


def deflated(u, bar_z, bar_sd):
    x, days = u["x1"], len(u)
    s = x.mean() / x.std()
    wobble = math.sqrt(1 - skew(x) * s + (kurtosis(x, fisher=False) - 1) / 4 * s * s)
    return float(norm.cdf((s - bar_z * bar_sd) * math.sqrt(days - 1) / wobble))


def score_weights(prices, macro, params, uni, kw, days):
    """The sector book's three score weights stand in its code, not in the manifest: move them too."""
    source, base, out = Path(sector.__file__).read_text(), (0.5, 0.3, 0.2), {}
    for i, name in enumerate(("momentum 0.5", "macro 0.3", "short-term 0.2")):
        for factor in (0, 0.5, 2):
            a, b, c = (v * factor if j == i else v for j, v in enumerate(base))
            text = source.replace("0.5 * _zscore", f"{a} * _zscore")
            text = text.replace("+ 0.3 * macro", f"+ {b} * macro")
            text = text.replace("+ 0.2 * _zscore", f"+ {c} * _zscore")
            space: dict = {}
            exec(compile(text, "sector_rotation_moved", "exec"), space)
            run = run_weights_backtest(
                space["build_weights"](prices, macro, params), uni, **kw
            )
            out[f"{name} x{factor:g}"] = float(sharpe(run.excess_returns.reindex(days)))
    return out


class NoHold:
    def __init__(self, rules):
        self.rules = rules

    def hold_map(self, _):
        return {}


def check(book, run_id, runs):
    saved = json.loads((SAVED / f"{book}.json").read_text())
    daily = pd.read_csv(SAVED / f"{book}_daily.csv.gz", index_col=0, parse_dates=True)
    manifest = load_manifest(f"alpha_research/research/pool/{book}/manifest.yaml")
    config = load_factory_config()
    data = pipeline.load_review_data(
        manifest,
        config,
        start=manifest.backtest_start,
        end=END,
        price_loader=pipeline.default_price_loader,
        macro_loader=pipeline.default_macro_loader,
    )
    prices, uni = data["prices"], data["prices"][list(manifest.universe)]
    cash = {
        "cash_rate": data["rf_daily"],
        "financing_spread": config.financing_spread(),
    }
    rules = getattr(config, "universe_rules", lambda _: None)(1)
    _, _, _, engine = pipeline.execution_setup(
        manifest, config, prices, uni, cash, NoHold(rules)
    )
    kw, plain = engine(1.0), prices.copy()
    plain.attrs = {}

    settings, knobs = grid(book, manifest.runner_params())
    build = manifest.resolve_entrypoint()
    with ProcessPoolExecutor(3) as pool:
        tasks = [(build, plain, data["macro"], p) for p in settings.values()]
        weights = dict(zip(settings, pool.map(weigh, tasks)))
    books = {k: run_weights_backtest(w, uni, **kw) for k, w in weights.items()}

    held = books["x1"].weights.fillna(0)
    old = pd.read_parquet(runs / run_id / "weights.parquet")
    old = (old.set_index("date") if "date" in old else old).loc[:END]
    assert set(old) == set(held) and len(old) == len(held)
    weight_gap = float(
        (held - old.reindex(columns=held.columns).fillna(0)).abs().to_numpy().max()
    )

    start = max(w.dropna(how="all").index[0] for w in weights.values())
    r = pd.DataFrame({k: b.excess_returns for k, b in books.items()})
    r = r[r.index > start]
    basket = equal_weight_baseline(uni, rebalance=manifest.rebalance.frequency, **kw)
    basket = basket.excess_returns.reindex(r.index)

    half, gaps = len(r) // 2, []
    parts = {
        "whole": slice(None),
        "first half": slice(0, half),
        "second half": slice(half, None),
    }
    for part, rows in parts.items():
        x, m = r.iloc[rows], basket.iloc[rows]
        s = sharpe(x)
        gaps += [s["x1"] - saved["chosen"][part], sharpe(m) - saved["basket"][part]]
        gaps += [own(x["x1"], m) - saved["own_part"][part]["ratio"]]
        for k in knobs:
            for f in SCALES:
                c, v = f"{k} x{f:g}", saved["knobs"][k][part]["moved"][f"{f:g}"]
                rho = np.corrcoef(x["x1"], x[c])[0, 1]
                se = math.sqrt(2 * max(0, 1 - rho) / (len(x) / 252))
                gaps += [
                    v["sharpe"] - s[c],
                    v["kept"] - s[c] / s["x1"],
                    v["own_part"] - own(x[c], m),
                ]
                gaps += [v["rho"] - rho, v["se"] - se]

    u = r.loc[:, ~r.T.duplicated()]
    folds = []
    for f in saved["choose_then_score"]:
        year = int(f["choose_on"][1][:4])
        before = sharpe(u.loc[: f["choose_on"][1]])
        after = sharpe(u.loc[f"{year + 1}":f"{year + 3}"])
        best = before.idxmax()
        place = int((after > after[best]).sum() + 1)
        assert best == f["winner"] and place == f["winner_place_out"]
        folds.append(float(after[best] - after["x1"]))

    blocks, values, below = np.array_split(np.arange(len(u)), 8), u.to_numpy(), []
    for chosen in itertools.combinations(range(8), 4):
        inside = np.concatenate([blocks[j] for j in chosen])
        outside = np.concatenate([blocks[j] for j in range(8) if j not in chosen])
        s_in, s_out = (
            values[i].mean(0) / values[i].std(0, ddof=1) for i in (inside, outside)
        )
        mine = s_out[s_in.argmax()]
        rank = (s_out < mine).sum() + ((s_out == mine).sum() + 1) / 2
        below.append(rank / (values.shape[1] + 1) < 0.5)

    n, g = u.shape[1], 0.5772156649
    textbook = (1 - g) * norm.ppf(1 - 1 / n) + g * norm.ppf(1 - 1 / (n * math.e))
    spread, one = float((u.mean() / u.std()).std()), math.sqrt(1 / (len(u) - 1))
    s = sharpe(r)
    out = {
        "window": [str(r.index[0].date()), str(r.index[-1].date()), len(r)],
        "recorded_run": run_id,
        "recorded_weights": {"days": len(old), "largest_gap": weight_gap},
        "daily_returns_largest_gap": float(
            (r - daily[r.columns]).abs().to_numpy().max()
        ),
        "basket_largest_gap": float((basket - daily["basket"]).abs().max()),
        "table_numbers": len(gaps),
        "table_largest_gap": max(abs(x) for x in gaps),
        "sharpe": {"chosen": s["x1"], "lowest": s.min(), "highest": s.max()},
        "lowest_kept": s.min() / s["x1"],
        "basket_keeps": sharpe(basket) / s["x1"],
        "own_part": {
            "chosen": own(r["x1"], basket),
            "lowest": min(own(r[c], basket) for c in r),
            "se": (252 / len(r)) ** 0.5,
        },
        "different_settings": n,
        "folds_winner_minus_chosen": folds,
        "halves_below_middle": float(np.mean(below)),
        "dsr_ours": {
            "page": saved["dsr"]["ours"],
            "same_luck_bar": deflated(u, expected_max_z(n), one),
            "textbook_luck_bar": deflated(u, textbook, one),
        },
        "dsr_published": {
            "page": saved["dsr"]["published"],
            "same_luck_bar": deflated(u, expected_max_z(n), spread),
        },
        "luck_bar_z": {"repo": expected_max_z(n), "textbook": textbook},
    }
    if book == "sector_rotation_v1":
        out["score_weights_in_code"] = score_weights(
            plain, data["macro"], manifest.runner_params(), uni, kw, r.index
        )
    return out


if __name__ == "__main__":
    runs = Path(os.environ["RUNS"])
    result = {b: check(b, i, runs) for b, i in BOOKS.items()}
    text = json.dumps(result, indent=1, default=float)
    Path(sys.argv[1]).write_text(text + "\n")
    print(text)
