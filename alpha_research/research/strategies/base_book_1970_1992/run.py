"""The one run of the simplified base book on 1970-1992 (lead goal G127, 2026-12-13). Nothing has been run.

Without arguments this says what is missing. ``--go`` runs the book once, and refuses unless

* design.yaml, book.py, this file and the shared functions the book uses are what FROZEN.json recorded;
* ``go.yaml`` is committed in this folder with the lead's go, the owner's words on the number of counted trials, that
  number, the evidence tier and the sign-off of the stock returns;
* the review's thresholds in factory_config.yaml are still the ones in design.yaml;
* no ``result.json`` exists. There is no second run.

    PYTHONPATH=. python alpha_research/research/strategies/base_book_1970_1992/run.py [--go]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import inspect
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple

import pandas as pd
import yaml

from core.paths import repo_root, shared_path

HERE = Path(__file__).resolve().parent
FILES = ("design.yaml", "book.py", "run.py")
CONFIG = "alpha_research/research/factory/factory_config.yaml"
GO_KEYS = (
    "lead_go",
    "owner_words_on_the_count",
    "n_trials",
    "evidence_tier",
    "stock_returns_signed_off",
)


class NotReady(RuntimeError):
    """The run is not allowed yet, or not allowed again."""


def _module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


B = _module("g127_book", HERE / "book.py")


# ------------------------------------------------------------------ the guard
def fingerprints(folder: Path = HERE) -> Dict[str, str]:
    """Hash of each frozen file, and of the source of every shared function the book calls."""
    out = {f: hashlib.sha256((folder / f).read_bytes()).hexdigest() for f in FILES}
    shared = (
        B.ledoit_wolf,
        B.erc_weights,
        B.cap_budgets,
        B.risk_contributions,
        B.probabilistic_sharpe_ratio,
        B.deflated_sharpe_ratio,
        B.expected_max_z,
        B.minimum_backtest_length,
        B.spanning_alpha,
    )
    for f in shared:
        text = inspect.getsource(f).encode()
        out[f"{f.__module__}.{f.__name__}"] = hashlib.sha256(text).hexdigest()
    return out


def check_frozen(folder: Path = HERE) -> None:
    frozen = json.loads((folder / "FROZEN.json").read_text())["sha256"]
    moved = [k for k, v in fingerprints(folder).items() if frozen.get(k) != v]
    if moved:
        raise NotReady(f"changed since the design was frozen: {', '.join(moved)}")


def check_gates(rules: Mapping[str, Any], config: Mapping[str, Any]) -> None:
    """The judge's thresholds are the review's, unless the config moved after the freeze."""
    g, k = config["gates"]["candidate_to_paper"], config["gates"]["kill_thresholds"]
    same = {
        "min_psr": g["min_psr"],
        "min_dsr": g["min_dsr"],
        "spanning_alpha_min_tstat": g["spanning_alpha_min_tstat"],
        "cost_multiplier_survival": g["cost_multiplier_survival"],
        "standalone_sharpe_min": k["standalone_sharpe_min"],
        "cost_3x_sharpe_min": k["cost_3x_sharpe_min"],
    }
    moved = [n for n, v in same.items() if rules[n] != v]
    if moved:
        raise NotReady(
            f"factory_config.yaml no longer agrees with design.yaml on: {', '.join(moved)}"
        )


def read_go(design: Mapping[str, Any], folder: Path = HERE) -> Dict[str, Any]:
    path = folder / "go.yaml"
    if (folder / "result.json").exists():
        raise NotReady("result.json exists: the one run has been made")
    if not path.exists():
        raise NotReady(
            "no go.yaml: the lead's go and the owner's word on the count are missing"
        )
    go = yaml.safe_load(path.read_text()) or {}
    empty = [k for k in GO_KEYS if not go.get(k)]
    if empty:
        raise NotReady(f"go.yaml lacks: {', '.join(empty)}")
    n = go["n_trials"]
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise NotReady("n_trials must be a whole number, 1 or more")
    tiers = design["judge"]["evidence_tiers"]
    if go["evidence_tier"] not in tiers:
        raise NotReady(f"evidence_tier must be one of {tiers}")
    return go


def check_committed(folder: Path = HERE) -> str:
    """Everything in the folder is committed; returns the commit the run is made from."""

    def git(*a: str) -> str:
        return subprocess.run(
            ["git", "-C", str(folder), *a], check=True, capture_output=True, text=True
        ).stdout.strip()

    if git("status", "--porcelain", "--", "."):
        raise NotReady("this folder has uncommitted changes")
    return git("rev-parse", "HEAD")


# ------------------------------------------------------------------ the data
def weekly_inputs(
    stocks: pd.Series,
    bills: pd.Series,
    yields: pd.Series,
    adjusted: pd.DataFrame,
    price: pd.DataFrame,
    contract: pd.DataFrame,
    design: Mapping[str, Any],
) -> Tuple[Any, List[str]]:
    """Daily frames (session x series) to :class:`book.Weekly`, and the markets left out for a suspect week.

    ``stocks`` is the daily return in excess of bills, ``bills`` the daily bill return, ``yields`` the 10-year yield in
    percent on the day it was known.
    """
    stock = B.compound_week(stocks)
    index = stock.index
    y = B.last_of_week(yields.to_frame("y"))["y"].reindex(index).ffill() / 100.0
    years = float(design["instruments"]["treasury"]["maturity_years"])
    bond = pd.Series(
        B.par_bond_return(y.shift(1).to_numpy(), y.to_numpy(), years), index=index
    ) - B.compound_week(bills).reindex(index)
    markets = B.futures_return(B.last_of_week(adjusted), B.last_of_week(price)).reindex(
        index
    )
    suspect = markets.abs() > float(design["data_rules"]["suspect_week"])
    notes = [
        f"{m}: {', '.join(str(d.date()) for d in index[suspect[m]])}"
        for m in markets.columns
        if suspect[m].any()
    ]
    keep = [m for m in markets.columns if not suspect[m].any()]
    held = contract.astype(object).ffill()
    changed = held.ne(held.shift(1)) & held.shift(1).notna()
    rolls = changed.resample("W-FRI").sum().reindex(index).fillna(0.0)
    fresh = adjusted.notna().resample("W-FRI").sum().reindex(index).fillna(0) > 0
    assets = (
        pd.DataFrame({"stocks": stock, "treasury": bond})
        .iloc[1:]
        .loc[: stocks.index[-1]]
    )
    cut = assets.index
    return (
        B.Weekly(
            assets, markets.loc[cut, keep], fresh.loc[cut, keep], rolls.loc[cut, keep]
        ),
        notes,
    )


def load_daily(design: Mapping[str, Any], end: str) -> Dict[str, Any]:
    """The lake's daily series from the warm-up to ``end``; nothing later is returned."""
    from alpha_research.quant_data.pipelines.ingest_ken_french import load_french
    from alpha_research.quant_data.pipelines.ingest_pysystemtrade import (
        load_pysystemtrade,
    )
    from alpha_research.quant_data.pit import apply_publication_lag
    from alpha_research.quant_data.qconfig import QuantDataSettings

    start, stop = pd.Timestamp(design["window"]["warm_up_from"]), pd.Timestamp(end)
    daily = load_french("ff3_daily", wide=True).loc[start:stop]
    # the daily file prints the bill return to 0.01% a day; its monthly value spread over the month's sessions is exact
    monthly = load_french("ff3_monthly", wide=True)["RF"]
    monthly.index = monthly.index.to_period("M")
    month = daily.index.to_period("M")
    count = pd.Series(1, index=month).groupby(level=0).transform("sum").to_numpy()
    bills = pd.Series(
        (1.0 + monthly.reindex(month).to_numpy()) ** (1.0 / count) - 1.0,
        index=daily.index,
    )
    root = Path(QuantDataSettings.from_env().data_lake_root)
    path = root / "clean/fred/macro/global/native/series_id=DGS10/part-000.parquet"
    raw = pd.read_parquet(path, columns=["date", "value"]).assign(series_id="DGS10")
    yields = (
        apply_publication_lag(raw).set_index("date")["value"].dropna().loc[start:stop]
    )
    names = design["instruments"]["basket"]["markets"]

    def wide(table: str, column: str) -> pd.DataFrame:
        f = load_pysystemtrade(table, names, daily=True)
        f = f[f["session_date"] <= stop]
        return f.pivot(index="session_date", columns="instrument", values=column)[names]

    return {
        "stocks": daily["Mkt-RF"],
        "bills": bills,
        "yields": yields,
        "adjusted": wide("adjusted", "price"),
        "price": wide("multiple", "price"),
        "contract": wide("multiple", "price_contract"),
    }


# ------------------------------------------------------------------ the run
def summary(run: Mapping[str, Any], since: str | None = None) -> Dict[str, Any]:
    """Return, volatility, Sharpe, drawdown and worst week of the book, its sleeves and the simple mixes."""
    t = run["targets"]
    book = run["book"][1.0]
    series = {
        "book": book.net,
        "book_before_costs": book.gross,
        "book_at_twice_the_cost": run["book"][2.0].net,
        "book_at_the_costs_of_the_time": run["of_the_time"].net,
        "sixty_forty": run["sixty_forty"].net,
        "equal_weight": run["equal_weight"].net,
        **{f"sleeve_{s}": t.sleeves[s].reindex(book.net.index) for s in B.SLEEVES},
    }
    out = {}
    for name, x in series.items():
        x = x if since is None else x.loc[since:]
        vol = float(x.std() * B.WEEKS**0.5)
        out[name] = {
            "return_a_year": float(x.mean() * B.WEEKS),
            "volatility": vol,
            "sharpe": B.sharpe(x),
            "max_drawdown": B.max_drawdown(x),
            "max_drawdown_at_10_vol": B.max_drawdown(x * 0.10 / vol),
            "worst_week": float(x.min()),
            "skew": float(x.skew()),
        }
    return out


def report(
    run: Mapping[str, Any], design: Mapping[str, Any], go: Mapping[str, Any]
) -> Dict[str, Any]:
    """The verdict with the count and tier of ``go``, and the figures shown beside it."""
    nets = {m: h.net for m, h in run["book"].items()}
    x, rules = nets[1.0], design["judge"]

    def judged(n_trials: int, tier: str) -> Dict[str, Any]:
        mix = run["equal_weight"].net
        return B.judge(
            nets, run["stocks"], mix, n_trials=n_trials, tier=tier, rules=rules
        )

    with_bonds = B.spanning_alpha(
        x,
        {
            "equal_weight": run["equal_weight"].net,
            "stocks": run["stocks"],
            "treasury": run["targets"].series["treasury"].reindex(x.index),
        },
        periods_per_year=B.WEEKS,
    )
    t = run["targets"]
    halves = {"1971-1981": x.loc[:"1981"], "1982-1992": x.loc["1982":]}
    return {
        "verdict": judged(go["n_trials"], go["evidence_tier"]),
        "shown_not_deciding": {
            "verdict_at_other_counts": {
                f"{n} counted, {tier}": judged(n, tier)["verdict"]
                for n in rules["counts_shown"]
                for tier in rules["evidence_tiers"]
            },
            "figures": summary(run),
            "alpha_with_the_treasury_added": with_bonds,
            "sharpe_by_half": {k: B.sharpe(v) for k, v in halves.items()},
            "first_trade": str(x.index[0].date()),
            "average_weights": t.weights.mean().to_dict(),
            "average_risk_shares": t.risk_shares.mean().to_dict(),
            "markets_in_basket": {
                str(d.date()): int(n)
                for d, n in t.members["basket"].sum(axis=1).items()
                if d.month == 12
            },
            "turnover_a_year": float(run["book"][1.0].turnover.mean() * B.WEEKS),
            "rolled_a_year": float(run["book"][1.0].rolled.mean() * B.WEEKS),
        },
    }


def go_once(folder: Path = HERE) -> Dict[str, Any]:
    design = B.load_design(folder / "design.yaml")
    check_frozen(folder)
    go = read_go(design, folder)
    check_gates(design["judge"], yaml.safe_load((repo_root() / CONFIG).read_text()))
    commit = check_committed(folder)
    w = design["window"]
    inputs, left_out = weekly_inputs(
        **load_daily(design, str(w["verdict_end"])), design=design
    )
    run = B.run_book(inputs, design)
    out: Dict[str, Any] = {
        "name": design["name"],
        "version": design["version"],
        "commit": commit,
        "go": dict(go),
        "left_out_for_a_suspect_week": left_out,
        **report(run, design, go),
    }
    (folder / "result.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    later, _ = weekly_inputs(**load_daily(design, str(w["side_end"])), design=design)
    side = B.run_book(later, design)
    out["side_1993_2005"] = summary(side, since="1993")
    (folder / "result.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    series = shared_path("data", "base_book_1970_1992")
    series.mkdir(parents=True, exist_ok=True)
    side["targets"].series.join(side["targets"].sleeves["trend"]).join(
        side["book"][1.0].net.rename("book")
    ).join(side["sixty_forty"].net.rename("sixty_forty")).to_csv(series / "weekly.csv")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--go", action="store_true", help="make the one run")
    a = ap.parse_args()
    try:
        if a.go:
            v = go_once()["verdict"]
            print(json.dumps(v, indent=1, default=str))
        else:
            check_frozen()
            read_go(B.load_design())
            print("ready: everything the run needs is here; --go makes the one run")
    except NotReady as why:
        print(f"not run: {why}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
