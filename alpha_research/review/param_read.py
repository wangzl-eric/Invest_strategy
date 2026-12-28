# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G183), plan committed first:
#   knowledge/studies/2026-12-20_param_sensitivity/plan.md
"""Parameter sensitivity of one book, in sample beside out of sample. **Shown only.**

Principle 4 of the methodology charter (DX158): trust a plateau, not a spike. Every number in a manifest's
``params``, nested ones included, is moved to 0.5, 0.8, 1.2 and 2 times its value, one at a time, on real prices
up to the end of the training years (DX136). Real days are split, never redrawn (DX155, DX156). A number written
in the code of the entrypoint or of a signal is not reached and not listed: name those by hand.

Nothing reads the result: it is no gate, no input of a verdict and no trial. This module calls the recorded
entrypoint with other parameters and edits nothing a review or a screen runs through. Guide:
``docs/guides/parameter_sensitivity.md``.

    python -m alpha_research.review.param_read <manifest.yaml> --recorded <run folder> --out <study>/results \\
        --together trend=gate.signals.0.params.speeds,gate.signals.1.params.lookbacks
"""

from __future__ import annotations

import argparse
import copy
import json
import math
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from alpha_research.backtests.stats.sharpe_tests import (
    deflated_sharpe_ratio,
    expected_max_z,
    probabilistic_sharpe_ratio,
)
from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory.config import load_factory_config
from alpha_research.review import pipeline as P
from alpha_research.review.engine import equal_weight_baseline, run_weights_backtest
from alpha_research.signals.library import trend

TRAIN_END = "2021-12-31"  # DX136; a later end is refused
SCALES = (0.5, 0.8, 1.2, 2.0)
KEEPS, READABLE = 0.5, 0.2  # the flag: under half is lit; no ratio under Sharpe 0.2
FOLD_ENDS, FOLD_YEARS, MIN_CHOICE_YEARS = (2009, 2012, 2015, 2018), 3, 3
BLOCKS, YEAR = 8, 252
WEIGHT_TOLERANCE = 0.002
BASE = "x1"

Path_ = Tuple[Any, ...]


# ---- the grid -----------------------------------------------------------------------------------


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def walk(node: Any, at: Path_ = ()) -> Iterator[Tuple[Path_, Any]]:
    """Every leaf of nested params; a list of numbers is one leaf."""
    if isinstance(node, Mapping):
        for k, v in node.items():
            yield from walk(v, at + (k,))
    elif (
        isinstance(node, (list, tuple))
        and node
        and not all(_is_number(v) for v in node)
    ):
        for i, v in enumerate(node):
            yield from walk(v, at + (i,))
    else:
        yield at, node


def name_of(path: Path_) -> str:
    return ".".join(map(str, path))


def tunables(params: Mapping[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """``(number path -> value, paths not moved)``. Not moved: words, switches, empty values, zeros."""
    moved, left = {}, []
    for path, v in walk(params):
        values = v if isinstance(v, (list, tuple)) else [v]
        if values and all(_is_number(x) for x in values) and any(values):
            moved[name_of(path)] = v
        else:
            left.append(name_of(path))
    return moved, left


def _scaled(v: Any, scale: float) -> Any:
    if isinstance(v, (list, tuple)):
        return [_scaled(x, scale) for x in v]
    if isinstance(v, int):  # a count of days stays a whole number, at least 1
        return int(math.copysign(max(1, round(abs(v) * scale)), v)) if v else 0
    return v * scale


def move(params: Mapping[str, Any], names: Sequence[str], scale: float) -> dict:
    """A copy of ``params`` with the named numbers times ``scale``."""
    out = copy.deepcopy(dict(params))
    paths = {name_of(p): p for p, _ in walk(params)}
    for name in names:
        node = out
        for k in paths[name][:-1]:
            node = node[k]
        node[paths[name][-1]] = _scaled(node[paths[name][-1]], scale)
    return out


def groups_of(
    params: Mapping[str, Any], together: Optional[Mapping[str, Sequence[str]]] = None
) -> Dict[str, List[str]]:
    """Knob -> the number paths it moves. ``together`` joins paths that are one idea."""
    moved, _ = tunables(params)
    together = {k: list(v) for k, v in (together or {}).items()}
    joined = [p for v in together.values() for p in v]
    unknown = sorted(set(joined) - set(moved))
    if unknown or len(joined) != len(set(joined)):
        raise ValueError(
            f"--together: unknown or repeated paths {unknown or joined}; known: {sorted(moved)}"
        )
    single = {p: [p] for p in moved if p not in joined}
    if set(single) & set(together):
        raise ValueError("--together: a group has the name of a number")
    return {**single, **together}


def column(knob: str, scale: float) -> str:
    return BASE if scale == 1 else f"{knob} x{scale:g}"


# ---- speeds between Carver's printed ones -------------------------------------------------------


class Between(dict):
    """Carver's printed scalars; any other speed on the straight line in logs through the two nearest."""

    def __missing__(self, speed: int) -> float:
        k = np.array(sorted(self))
        i = int(np.clip(np.searchsorted(k, speed), 1, len(k) - 1))
        a, b = k[i - 1], k[i]
        slope = np.log(self[b] / self[a]) / np.log(b / a)
        return float(self[a] * (speed / a) ** slope)


@contextmanager
def any_speed() -> Iterator[None]:
    """The trend code accepts unprinted speeds inside this block only; printed ones do not change."""
    printed = trend.EWMAC_SCALARS, trend.BREAKOUT_SCALARS
    trend.EWMAC_SCALARS, trend.BREAKOUT_SCALARS = map(Between, printed)
    try:
        yield
    finally:
        trend.EWMAC_SCALARS, trend.BREAKOUT_SCALARS = printed


def _weigh(task: tuple) -> Tuple[str, Optional[pd.DataFrame], str]:
    """One setting's target weights, or why it was refused."""
    name, fn, prices, macro, params = task
    try:
        with any_speed():
            w = fn(prices, macro, params)
        if w.dropna(how="all").empty:
            raise ValueError("no weights at all")
    except Exception as exc:  # shown as refused: the read is then incomplete
        return name, None, f"{type(exc).__name__}: {exc}"
    w.attrs = {}
    return name, w, ""


# ---- the arithmetic (pure: returns in, numbers out) ---------------------------------------------


def sharpe(x: Any) -> np.ndarray:
    """Yearly Sharpe ratio of daily excess returns, per column."""
    x = np.asarray(x, dtype=float)
    return x.mean(axis=0) / x.std(axis=0, ddof=1) * np.sqrt(YEAR)


def own_part(x: pd.Series, basket: pd.Series) -> Dict[str, float]:
    """What is left after beta to the equal-weight basket: beta and appraisal ratio."""
    beta = float(x.cov(basket) / basket.var())
    return {"beta": beta, "ratio": float(sharpe(x - beta * basket))}


def _knob_table(
    r: pd.DataFrame, cols: Mapping[float, str], basket: pd.Series
) -> Dict[str, Any]:
    base, years = r[BASE], len(r) / YEAR
    s0, rows = float(sharpe(base)), {}
    for scale, c in cols.items():
        rho = float(base.corr(r[c]))
        s = float(sharpe(r[c]))
        rows[f"{scale:g}"] = {
            "sharpe": s,
            "kept": s / s0,
            "rho": rho,
            "difference": s - s0,
            "se": float(np.sqrt(max(0.0, 2 * (1 - rho)) / years)),
            "own_part": own_part(r[c], basket)["ratio"],
        }
    worst = min(rows, key=lambda k: rows[k]["sharpe"])
    return {"moved": rows, "worst": worst, "worst_kept": rows[worst]["kept"]}


def flag_line(
    chosen: float,
    worst: Mapping[str, float],
    refused: Mapping[str, str],
) -> Dict[str, Any]:
    """The one flag, on the whole window. ``worst``: knob -> lowest Sharpe ratio among its moved settings."""
    lit = sorted(k for k, s in worst.items() if s < KEEPS * chosen)
    if chosen < READABLE:
        return {
            "state": "not readable",
            "by": [],
            "why": f"chosen Sharpe {chosen:.2f} is under {READABLE}",
        }
    if lit:
        return {
            "state": "lit",
            "by": lit,
            "why": "keeps less than half the Sharpe ratio, or changes sign",
        }
    if refused:
        return {
            "state": "incomplete",
            "by": sorted(refused),
            "why": "these settings could not run",
        }
    return {
        "state": "not lit",
        "by": [],
        "why": "every moved number keeps at least half",
    }


def choose_then_score(r: pd.DataFrame) -> List[Dict[str, Any]]:
    """Best setting on the years so far, scored on the next three real years."""
    folds = []
    for end in FOLD_ENDS:
        a = r.loc[:f"{end}-12-31"]
        b = r.loc[f"{end + 1}-01-01":f"{end + FOLD_YEARS}-12-31"]
        if len(a) < MIN_CHOICE_YEARS * YEAR or len(b) < (FOLD_YEARS - 0.1) * YEAR:
            continue
        si, so = pd.Series(sharpe(a), r.columns), pd.Series(sharpe(b), r.columns)
        win = si.idxmax()
        folds.append(
            {
                "choose_on": [str(a.index[0].date()), str(a.index[-1].date())],
                "score_on": [str(b.index[0].date()), str(b.index[-1].date())],
                "winner": win,
                "winner_in_out": [float(si[win]), float(so[win])],
                "chosen_in_out": [float(si[BASE]), float(so[BASE])],
                "winner_place_out": int(so.rank(ascending=False, method="min")[win]),
                "rank_correlation": float(si.corr(so, method="spearman")),
            }
        )
    return folds


def cscv(r: pd.DataFrame) -> Dict[str, Any]:
    """Every half of eight blocks of real days: where does its winner land in the other half?"""
    x, blocks = r.to_numpy(), np.array_split(np.arange(len(r)), BLOCKS)
    place = []
    for pick in combinations(range(BLOCKS), BLOCKS // 2):
        i = np.concatenate([blocks[j] for j in pick])
        o = np.concatenate([blocks[j] for j in range(BLOCKS) if j not in pick])
        ranks = stats.rankdata(sharpe(x[o]))
        place.append(ranks[int(np.argmax(sharpe(x[i])))] / (x.shape[1] + 1))
    return {
        "halves": len(place),
        "share_below_middle": float(np.mean(np.array(place) < 0.5)),
        "median_place": float(np.median(place)),
    }


def dsr(r: pd.DataFrame) -> Dict[str, float]:
    """Our deflated Sharpe ratio and the published one, N = the settings in ``r``."""
    b, n, root = r[BASE].to_numpy(), r.shape[1], np.sqrt(YEAR)
    luck = expected_max_z(n) * float((sharpe(r) / root).std(ddof=1)) * root
    return {
        "n": n,
        "ours": float(deflated_sharpe_ratio(b, n)),
        "ours_luck_bar": expected_max_z(n) * float(np.sqrt(1 / (len(b) - 1))) * root,
        "published": float(probabilistic_sharpe_ratio(b, benchmark_sharpe=luck)),
        "published_luck_bar": luck,
    }


def read(
    r: pd.DataFrame,
    basket: pd.Series,
    knobs: Mapping[str, Mapping[float, str]],
    refused: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """The whole read. ``r``: day x setting, daily excess returns, :data:`BASE` the chosen one."""
    if r.isna().any().any() or basket.isna().any():
        raise ValueError("every setting needs a return on every day of the window")
    half = len(r) // 2
    parts = {"whole": r, "first half": r.iloc[:half], "second half": r.iloc[half:]}
    tables = {
        k: {p: _knob_table(x, cols, basket.loc[x.index]) for p, x in parts.items()}
        for k, cols in knobs.items()
        if cols
    }
    distinct = r.loc[
        :, ~r.T.duplicated().to_numpy()
    ]  # settings that are the same book count once
    worst = {
        k: t["whole"]["moved"][t["whole"]["worst"]]["sharpe"] for k, t in tables.items()
    }
    chosen = {p: float(sharpe(x[BASE])) for p, x in parts.items()}
    return {
        "window": [str(r.index[0].date()), str(r.index[-1].date()), len(r)],
        "halves_split": str(r.index[half].date()),
        "settings": r.shape[1],
        "different_settings": distinct.shape[1],
        "chosen": chosen,
        "own_part": {
            p: own_part(x[BASE], basket.loc[x.index]) for p, x in parts.items()
        },
        "basket": {p: float(sharpe(basket.loc[x.index])) for p, x in parts.items()},
        "knobs": tables,
        "choose_then_score": choose_then_score(distinct),
        "cscv": cscv(distinct) if distinct.shape[1] > 1 else None,
        "dsr": dsr(distinct) if distinct.shape[1] > 1 else None,
        "refused": dict(refused or {}),
        # added after the first two reads (post hoc): at half or more, throwing the strategy
        # away would not light the flag, so "not lit" says nothing about the signal
        "no_strategy_keeps": float(sharpe(basket)) / chosen["whole"],
        "flag": flag_line(chosen["whole"], worst, refused or {}),
    }


# ---- one book ------------------------------------------------------------------------------------


class _NoHold:
    """No minimum hold (DX144); carries the universe version of the manifest, which the pipeline compares (G192)."""

    def __init__(self, rules: Any) -> None:
        self.rules = rules

    @staticmethod
    def hold_map(_: Any) -> Dict[str, int]:
        return {}


def weights_check(new: pd.DataFrame, recorded: Path, end: str) -> Dict[str, Any]:
    """The chosen setting's held weights against the recorded run's, day by day up to ``end``."""
    old = pd.read_parquet(Path(recorded) / "weights.parquet")
    old = (old.set_index("date") if "date" in old.columns else old).loc[:end]
    days, names = new.index.union(old.index), new.columns.union(old.columns)
    a, b = (x.reindex(index=days, columns=names).fillna(0.0) for x in (new, old))
    off = (a - b).abs().max(axis=1)
    return {
        "recorded": Path(recorded).name,
        "days": len(off),
        "largest_difference": float(off.max()),
        "on": str(off.idxmax().date()),
        "days_over_tolerance": int((off > WEIGHT_TOLERANCE).sum()),
    }


def run(
    manifest_path: str | Path,
    *,
    recorded: Optional[str | Path] = None,
    together: Optional[Mapping[str, Sequence[str]]] = None,
    end: str = TRAIN_END,
    workers: int = 4,
    price_loader: Optional[P.PriceLoader] = None,
    macro_loader: Optional[P.MacroLoader] = None,
) -> Tuple[Dict[str, Any], pd.DataFrame]:
    """``(result, daily returns)``; the daily frame holds every setting's excess return, the
    basket's (``basket``) and cash (``cash``)."""
    if pd.Timestamp(end) > pd.Timestamp(TRAIN_END):
        raise ValueError(f"training years only, to {TRAIN_END} (DX136); got {end}")
    manifest, config = load_manifest(manifest_path), load_factory_config()
    if manifest.futures_roots:
        raise NotImplementedError("futures books are not supported yet")
    data = P.load_review_data(
        manifest,
        config,
        start=manifest.backtest_start or "2010-01-01",
        end=end,
        price_loader=price_loader or P.default_price_loader,
        macro_loader=macro_loader or P.default_macro_loader,
    )
    missing = data["missing_inputs"]
    if missing and (not recorded or config.risk_free_series() in missing):
        raise RuntimeError(f"no data for {missing}")
    # a declared series may be empty in these years if the recorded run had none either:
    # the weights check below decides, and the result names the series
    prices = data["prices"]
    if prices.index.max() > pd.Timestamp(end):
        raise RuntimeError("the loader returned days after the training years")
    uni = prices[[t for t in manifest.universe if t in prices.columns]]
    seen = prices[[*uni.columns, *(t for t in manifest.signal_inputs if t in prices)]]
    cash = {"cash_rate": data["rf_daily"], "financing_spread": config.financing_spread()}  # fmt: skip
    rules = config.universe_rules(int(getattr(manifest, "universe_rules", 1) or 1))
    _, fills, _, engine_kw = P.execution_setup(
        manifest, config, prices, uni, cash, _NoHold(rules)
    )
    kw = engine_kw(1.0)

    params = manifest.runner_params()
    groups = groups_of(params, together)
    settings = {BASE: params}
    for knob, names in groups.items():
        for scale in SCALES:
            settings[column(knob, scale)] = move(params, names, scale)
    fn, given = manifest.resolve_entrypoint(), seen.copy()
    given.attrs = {}
    tasks = [(k, fn, given, data["macro"], p) for k, p in settings.items()]
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            done = list(pool.map(_weigh, tasks))
    else:
        done = [_weigh(t) for t in tasks]
    weights = {k: w for k, w, _ in done if w is not None}
    refused = {k: why for k, w, why in done if w is None}
    if BASE not in weights:
        raise RuntimeError(f"the chosen setting did not run: {refused[BASE]}")

    # the recorded book first; no moved setting's return is computed before it passes
    base = run_weights_backtest(weights[BASE], uni, **kw)
    check = weights_check(base.weights, Path(recorded), end) if recorded else None
    if check and check["days_over_tolerance"]:
        raise SystemExit(
            f"the recorded weights are not reproduced, so nothing is read: {check}"
        )
    books = {
        k: base if k == BASE else run_weights_backtest(w, uni, **kw)
        for k, w in weights.items()
    }
    basket = equal_weight_baseline(uni, rebalance=manifest.rebalance.frequency, **kw)
    start = max(w.dropna(how="all").index[0] for w in weights.values())
    r = pd.DataFrame({k: b.excess_returns for k, b in books.items()})
    r = r.loc[r.index > start]
    basket_r = basket.excess_returns.reindex(r.index)

    knobs = {
        k: {v: column(k, v) for v in SCALES if column(k, v) in weights} for k in groups
    }
    _, left = tunables(params)
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "strategy_id": manifest.strategy_id,
        "kind": "train sandbox, shown only: no gate, no verdict input, no trial",
        "weights_check": check,
        "no_data_in_these_years": missing,
        "fills": fills,
        "groups": groups,
        "values": {
            k: {f"{v:g}": _values(params, n, v) for v in (1, *SCALES)}
            for k, n in groups.items()
        },
        "not_moved": left,
        "same_book": _same(weights, knobs),
        **read(r, basket_r, knobs, refused),
    }
    daily = r.assign(basket=basket_r, cash=data["rf_daily"].reindex(r.index))
    return out, daily


def _values(params: Mapping[str, Any], names: Sequence[str], scale: float) -> List[Any]:
    moved = dict((name_of(p), v) for p, v in walk(params))
    return [_scaled(moved[n], scale) for n in names]


def _same(weights: Mapping[str, pd.DataFrame], knobs: Mapping) -> Dict[str, List[str]]:
    """Knob -> settings whose weights equal the chosen book or the next step (held at a limit)."""
    out: Dict[str, List[str]] = {}
    for knob, cols in knobs.items():
        for near, far in ((1.2, 2.0), (0.8, 0.5)):
            a, b = cols.get(near), cols.get(far)
            for c, other in ((a, BASE), (b, BASE), (b, a)):
                if c and other and weights[c].equals(weights[other]):
                    out.setdefault(knob, []).append(f"{c} = {other}")
    return out


def summary(out: Mapping[str, Any]) -> str:
    """The flag line and one row per number, for the terminal."""
    f = out["flag"]
    lines = [
        f"{out['strategy_id']}  {out['window'][0]} to {out['window'][1]}  chosen Sharpe {out['chosen']['whole']:.2f}",
        f"flag: {f['state']} ({f['why']}) {', '.join(f['by'])}",
        f"{'number':<36}" + "".join(f"{f'x{s:g}':>8}" for s in SCALES) + "   kept",
    ]
    for k, t in out["knobs"].items():
        m = t["whole"]["moved"]
        cells = [m.get(f"{s:g}", {}).get("sharpe") for s in SCALES]
        row = "".join(f"{'refused' if c is None else f'{c:.2f}':>8}" for c in cells)
        lines.append(f"{k:<36}{row}   {100 * t['whole']['worst_kept']:.0f}%")
    keeps = out["no_strategy_keeps"]
    if f["state"] == "not lit":
        says = "says nothing about the signal" if keeps >= KEEPS else "can be read"
        lines.append(
            f"equal weights, no strategy: keeps {100 * keeps:.0f}%, so 'not lit' {says}"
        )
    if out["no_data_in_these_years"]:
        lines.append(
            f"no data in these years, so unused: {', '.join(out['no_data_in_these_years'])}"
        )
    if not out["weights_check"]:
        lines.append("the recorded weights were not checked (no --recorded)")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m alpha_research.review.param_read", description=__doc__.split("\n")[0])  # fmt: skip
    ap.add_argument("manifest")
    ap.add_argument("--recorded", help="run folder whose weights must come back first")
    ap.add_argument("--out", required=True, help="folder for the json, the daily file and sandbox_log.jsonl")  # fmt: skip
    ap.add_argument("--together", action="append", default=[], metavar="NAME=PATH,PATH", help="numbers that are one idea")  # fmt: skip
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    together = {k: v.split(",") for k, v in (t.split("=", 1) for t in a.together)}
    out, daily = run(
        a.manifest, recorded=a.recorded, together=together, workers=a.workers
    )
    folder = Path(a.out)
    folder.mkdir(parents=True, exist_ok=True)
    name = out["strategy_id"]
    (folder / f"{name}.json").write_text(json.dumps(out, indent=1) + "\n")
    daily.round(7).to_csv(
        folder / f"{name}_daily.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    with open(folder / "sandbox_log.jsonl", "a") as log:
        row = {
            "when": out["made"],
            "event": f"param_read: {out['settings']} settings of {name}",
            "data_to": TRAIN_END,
            "trial": False,
        }
        log.write(json.dumps(row) + "\n")
    print(summary(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
