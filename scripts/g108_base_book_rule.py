"""Evidence for review rule set 3, the base-book rule (G108, owner decision DX117).

Re-reads of saved files only: no review run, no trial, nothing written into a run folder.

    RUNS=<main checkout>/data/backtest_runs        # git-ignored, so it lives there only
    PYTHONPATH=. python scripts/g108_base_book_rule.py verdicts --runs-dir $RUNS --out v.json
    PYTHONPATH=. python scripts/g108_base_book_rule.py fixture  --runs-dir $RUNS
    PYTHONPATH=. python scripts/g108_base_book_rule.py evidence --runs-dir $RUNS --main-verdicts v_main.json

``verdicts`` judges every recorded review again from its own saved inputs and hashes every
committed spec, with the code on PYTHONPATH. Run it on the code before and after a rule
change: the two files must be equal. It imports only what existed before G108.

``fixture`` writes the daily streams of the recorded rp_trend_book_v1 run that the known-answer
test reads. ``evidence`` writes docs/calibration/G108_base_book_rule.{md,json,png}.
"""

from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import json
import textwrap
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
RESEARCH = REPO / "alpha_research" / "research"
OUT = REPO / "docs" / "calibration" / "G108_base_book_rule"
FIXTURE = REPO / "tests/fixtures/review/rp_trend_book_v1_d8cba4eb_daily.csv.gz"
RUN, RUN_2 = "d8cba4eb", "cc1feaca"
BOOK = "the recorded book"
# Rule set 3 with every open item settled as the PR recommends; the config holds the draft.
RECOMMENDED = {
    "max_drawdown": {"rule": "absolute", "limit": -0.10},
    "reported_only": ["dsr", "minbtl", "spanning_alpha", "is_oos_ratio"],
    "book_rule": {
        "worst_month_return": "over_cash",
        "spy_beta_at": "reference_volatility",
    },
}
CLOCK = "2025-09-30"  # the lake's research clock; both runs end 2025-03-25
TD = 252


def _read(path: Path) -> Any:
    return json.loads(path.read_text()) if path.exists() else None


# ---------------------------------------------------------------------------
# verdicts: what the code on PYTHONPATH makes of every recorded review and spec
# ---------------------------------------------------------------------------


def judge_run(run: Path, config: Any) -> Dict[str, Any]:
    """One recorded review judged again, gate by gate, from the inputs it saved."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.review.ledger import manifest_spec_hash
    from alpha_research.review.pipeline import evaluate_gates

    manifest = load_manifest(run / "manifest_snapshot.yaml")
    recorded = _read(run / "gates.json")
    paper = (_read(run / "main_table.json") or {}).get("kill_input")
    result = evaluate_gates(
        manifest,
        _read(run / "stats_battery.json"),
        _read(run / "sensitivity.json")["cost"],
        _read(run / "correlations.json"),
        metrics=_read(run / "metrics.json"),
        config=config,
        spanning=_read(run / "spanning.json"),
        paper=paper,
        drawdown=_read(run / "drawdown_reference.json"),
    )
    ledger = _read(run / "trial_ledger.json") or {}
    return {
        "strategy": manifest.strategy_id,
        "gate_rules": manifest.gate_rules,
        "recorded_verdict": recorded["verdict"],
        "recorded_gate_verdict": recorded.get("gate_verdict"),
        "gate_verdict": result["verdict"],
        "gates": result["gates"],
        "kills": result["kills"],
        "all_passed": result["all_passed"],
        "spec_hash": manifest_spec_hash(manifest),
        "recorded_spec_hash": ledger.get("manifest_hash"),
        "manifest_yaml_sha256": hashlib.sha256(manifest.to_yaml().encode()).hexdigest(),
    }


def committed_specs() -> Dict[str, str]:
    """The spec hash of every signal, condition and strategy spec in the repo."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.review.ledger import manifest_spec_hash
    from alpha_research.signals.condition import load_condition_spec
    from alpha_research.signals.spec import load_signal_manifest

    out = {}
    for path in sorted(RESEARCH.rglob("*.yaml")):
        if path.name == "signal.yaml":
            value = load_signal_manifest(path).spec_hash()
        elif path.name == "condition.yaml":
            value = load_condition_spec(path).spec_hash()
        elif path.name in ("manifest.yaml", "manifest_snapshot.yaml"):
            value = manifest_spec_hash(load_manifest(path))
        else:
            continue
        out[str(path.relative_to(REPO))] = value
    return out


def verdicts(runs_dir: Path) -> Dict[str, Any]:
    from alpha_research.factory.config import load_factory_config

    config = load_factory_config()
    review = {}
    for version in (1, 2):
        r = config.review_rules(version)
        review[version] = [
            r.drawdown_rule,
            r.drawdown_reference,
            r.max_excess_drawdown,
        ]
    return {
        "runs": {
            p.name: judge_run(p, config)
            for p in sorted(runs_dir.iterdir())
            if (p / "gates.json").exists()
        },
        "specs": committed_specs(),
        "screen_rule_sets": {v: repr(config.screen_rules(v)) for v in (1, 2, 3)},
        "review_rule_sets": review,
        "current": {
            "screen": config.screen_rules_version(),
            "review": config.review_rules_version(),
        },
        "gate_table": {
            k: config.raw[k] for k in ("gates", "quick_screen", "risk_limits", "rigor")
        },
    }


# ---------------------------------------------------------------------------
# The recorded book's daily streams
# ---------------------------------------------------------------------------


def daily_streams(run: Path) -> pd.DataFrame:
    """The recorded book's daily return, SPY and IEF total returns and cash, same days."""
    from knowledge.shared.eda.data import load_etf_panel, load_fred

    book = pd.read_parquet(run / "daily_returns.parquet")["returns"]
    legs = load_etf_panel(["SPY", "IEF"], clock=CLOCK)["ret"]
    bill = load_fred(["DTB3"], clock=CLOCK)["DTB3"]
    cash = bill.reindex(legs.index, method="ffill") / 100.0 / TD
    frame = pd.DataFrame(
        {"book": book, "SPY": legs["SPY"], "IEF": legs["IEF"], "cash": cash}
    ).reindex(book.index)
    if frame.isna().any().any():
        raise ValueError(f"{run.name}: the lake does not cover the book's sessions")
    return frame


def prices_of(streams: pd.DataFrame) -> pd.DataFrame:
    """SPY and IEF price levels whose daily returns are the streams' (base: the day before)."""
    levels = (1.0 + streams[["SPY", "IEF"]]).cumprod()
    base = pd.DataFrame(
        1.0, index=[streams.index[0] - pd.Timedelta(days=1)], columns=levels.columns
    )
    return pd.concat([base, levels])


def write_fixture(runs_dir: Path) -> None:
    streams = daily_streams(runs_dir / RUN)
    head = (
        f"# Daily returns of recorded review run {RUN} (rp_trend_book_v1, made 2026-11-04, "
        "data to 2025-03-25): the book as run at USD 100k, SPY and IEF total returns, cash "
        "(DTB3 / 252). Written by scripts/g108_base_book_rule.py fixture.\n"
    )
    body = streams.round(9).to_csv(index_label="date", date_format="%Y-%m-%d")
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_bytes(gzip.compress((head + body).encode(), 9, mtime=0))
    print(f"{FIXTURE.relative_to(REPO)}: {len(streams)} sessions")


# ---------------------------------------------------------------------------
# evidence
# ---------------------------------------------------------------------------


def _phi(x: float) -> float:
    from scipy import stats

    return float(stats.norm.cdf(x))


def read_rule(streams: pd.DataFrame, rule: Any) -> Dict[str, Any]:
    from alpha_research.review.book_rule import (
        book_rule_gates,
        book_rule_input,
        book_rule_streams,
    )

    s = book_rule_streams(streams["book"], prices_of(streams), streams["cash"], rule)
    inp = book_rule_input(s, rule)
    gates = book_rule_gates(rule, inp)
    return {
        "input": inp,
        "gates": gates,
        "passed": all(g["passed"] for g in gates.values()),
    }


def by_volatility(streams: pd.DataFrame, rule: Any) -> List[Dict[str, Any]]:
    """Lines 3 and 4 for the same book run at other volatilities (cash + k x excess)."""
    cash = streams["cash"]
    annual = float(np.sqrt(TD))
    own = float(streams["book"].std() * annual)
    spy = float(streams["SPY"].std() * annual)
    rows = []
    for vol in (0.005, 0.01, 0.021, own, 0.0283, 0.05):
        k = vol / own
        scaled = streams.assign(book=cash + k * (streams["book"] - cash))
        inp = read_rule(scaled, rule)["input"]
        rows.append(
            {
                "volatility": vol,
                "as_run": vol == own,
                "worst_total": inp["worst_months"]["book_total"],
                "worst_over_cash": inp["worst_months"]["book_over_cash"],
                "beta": inp["spy_beta"]["as_run"],
                "beta_all_spy": vol / spy,
            }
        )
    return rows


def is_oos(streams: pd.DataFrame, mix: pd.Series) -> Dict[str, Dict[str, Any]]:
    """The DX43 kill input (validation over train Sharpe) of the book and of its benchmarks."""
    from alpha_research.review.main_table import kill_input

    series = {
        BOOK: streams["book"],
        "60/40": mix,
        "SPY": streams["SPY"],
        "IEF": streams["IEF"],
    }
    return {k: kill_input(r - streams["cash"]) for k, r in series.items()}


def pass_odds(
    inp: Dict[str, Any], split: Dict[str, int], config: Any
) -> Dict[str, Any]:
    """How often each check passes a book of a given true Sharpe, over this sample length.

    Normal approximation, no simulation: an annual Sharpe estimate has a standard error of
    1 / sqrt(years); the 60/40's true Sharpe is taken as the measured one.
    """
    from alpha_research.backtests.stats.sharpe_tests import expected_max_z

    years = inp["sessions"] / TD
    se = 1.0 / np.sqrt(years)
    se_train = 1.0 / np.sqrt(split["train"] / TD)
    se_val = 1.0 / np.sqrt(split["validation"] / TD)
    ratio_min = config.kill_thresholds()["is_oos_sharpe_ratio_min"]
    z_psr = float(_ppf(config.min_psr()))
    z_dsr = float(_ppf(config.min_dsr("novel"))) + expected_max_z(13)
    grid = np.linspace(-8, 8, 4001)
    density = np.exp(-(grid**2) / 2)
    density /= density.sum()
    rows = []
    for true in (0.0, 0.3, 0.5, 0.6, 0.8):
        train = true + se_train * grid
        survive = np.where(
            train > 0,
            [_phi(x) for x in (true - ratio_min * train) / se_val],
            1.0,  # a train Sharpe at or below 0 gives no ratio, so no kill
        )
        rows.append(
            {
                "true_sharpe": true,
                "line_1": _phi(
                    1.0 - (inp["mix"]["sharpe"] - true) / inp["sharpe_difference_se"]
                ),
                "psr": _phi(true / se - z_psr),
                "dsr_13_trials": _phi(true / se - z_dsr),
                "is_oos_kill_spared": float((survive * density).sum()),
            }
        )
    t_min = config.spanning_alpha_min_tstat()
    return {
        "years": years,
        "sharpe_se": float(se),
        "psr_needs_sharpe": z_psr * float(se),
        "dsr_needs_sharpe_13_trials": z_dsr * float(se),
        "rows": rows,
        "spanning": [
            {"residual_sharpe": x, "passes": _phi(x / se - t_min)}
            for x in (0.2, 0.3, 0.44, 0.6)
        ],
    }


def _ppf(p: float) -> float:
    from scipy import stats

    return float(stats.norm.ppf(p))


def recommended_config(config: Any) -> Any:
    """The repo's config with rule set 3 as the PR recommends it."""
    from alpha_research.factory.config import FactoryConfig

    raw = copy.deepcopy(config.raw)
    drafted = raw["gate_rules"]["review"]["sets"][3]
    drafted["book_rule"].update(RECOMMENDED["book_rule"])
    drafted.update({k: v for k, v in RECOMMENDED.items() if k != "book_rule"})
    out = FactoryConfig(raw)
    out.validate_rule_sets()
    return out


def recorded_under_set_3(
    run: Path, inp: Dict[str, Any], kill: Dict[str, Any], config: Any
) -> Dict[str, Any]:
    """The recorded run's saved inputs judged under rule set 3 (a re-read, not a verdict)."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.review.pipeline import evaluate_gates

    manifest = load_manifest(run / "manifest_snapshot.yaml").model_copy(
        update={"base_book": True, "gate_rules": 3}
    )
    result = evaluate_gates(
        manifest,
        _read(run / "stats_battery.json"),
        _read(run / "sensitivity.json")["cost"],
        _read(run / "correlations.json"),
        metrics=_read(run / "metrics.json"),
        config=config,
        spanning=_read(run / "spanning.json"),
        paper=kill,
        book_rule=inp,
    )
    return {
        "verdict": result["verdict"],
        "gates": result["gates"],
        "kills": result["kills"],
    }


def costed_mix(run: Path, streams: pd.DataFrame, rule: Any) -> pd.Series:
    """The 60/40 charged like the book: IBKR Tiered + 5 bps on USD 100k, each month's reset.

    The first day buys the whole portfolio; after that a trade is only what the month's drift
    moved away from 60/40. Share counts use the run's own saved prices.
    """
    from alpha_research.backtests.costs.ibkr import ibkr_cost
    from alpha_research.review.book_rule import mix_returns

    legs = list(rule.reference)
    target = pd.Series(rule.reference)
    months = streams.index.to_period("M")
    trades = {}
    held = pd.Series(0.0, index=legs)
    for month in months.unique():
        days = streams.index[months == month]
        trades[days[0]] = (target - held).abs()
        grown = target * (1.0 + streams.loc[days, legs]).prod()
        held = grown / grown.sum()
    prices = pd.read_parquet(run / "stages/01_data/prices.parquet")[legs]
    charge = ibkr_cost("ibkr_tiered", nav=100_000.0, slippage_bps=5.0)
    cost = charge(pd.DataFrame(trades).T, prices)
    gross = mix_returns(streams[legs], rule.reference)
    return gross - cost.reindex(gross.index).fillna(0.0)


def mix_with_costs(
    run: Path, streams: pd.DataFrame, rule: Any, inp: Dict[str, Any]
) -> Dict[str, float]:
    """What the book's own cost model would take from the 60/40, and what it does to line 1."""
    from alpha_research.review.book_rule import mix_returns

    mix = costed_mix(run, streams, rule)
    gross = mix_returns(streams[list(rule.reference)], rule.reference)
    excess = mix - streams["cash"]
    sharpe = float(excess.mean() / excess.std() * np.sqrt(TD))
    level = (1 + mix).cumprod()
    return {
        "cost_bps_a_year": float((gross - mix).mean() * TD * 1e4),
        "sharpe": sharpe,
        "max_drawdown": float((level / level.cummax() - 1).min()),
        "sharpe_shortfall": sharpe - inp["book"]["sharpe"],
    }


def evidence(runs_dir: Path, main_verdicts: Path) -> Dict[str, Any]:
    from alpha_research.factory.config import load_factory_config
    from alpha_research.review.book_rule import mix_returns

    config = load_factory_config()
    versions = {"drafted": config, "recommended": recommended_config(config)}
    rule = config.review_rules(3).book_rule
    out: Dict[str, Any] = {"recommended_set_3": RECOMMENDED, "runs": {}}
    for run in (RUN, RUN_2):
        streams = daily_streams(runs_dir / run)
        mix = mix_returns(streams[["SPY", "IEF"]], rule.reference)
        kills = is_oos(streams, mix)
        out["runs"][run] = {
            "made_on": "2026-11-04",
            "by_volatility": by_volatility(streams, rule),
            "is_oos": kills,
            # the reading of that check when the run was recorded: walk-forward over full window
            "recorded_is_oos": _read(runs_dir / run / "gates.json")["kills"][
                "is_oos_ratio"
            ]["value"],
        }
        for name, cfg in versions.items():
            read = read_rule(streams, cfg.review_rules(3).book_rule)
            judged = recorded_under_set_3(
                runs_dir / run, read["input"], kills[BOOK], cfg
            )
            out["runs"][run][name] = {**read, "under_set_3": judged}
        if run == RUN:
            inp = out["runs"][run]["drafted"]["input"]
            out["runs"][run]["mix_with_costs"] = mix_with_costs(
                runs_dir / run, streams, rule, inp
            )
            plot(streams, mix, out["runs"][run])
            split = {k: v["n_days"] for k, v in _segments(streams.index).items()}
            out["pass_odds"] = pass_odds(inp, split, config)
    before, now = _read(main_verdicts), json.loads(
        json.dumps(verdicts(runs_dir), default=float)
    )
    out["blast_radius"] = {
        "identical": before == now,
        "specs_hashed": len(now["specs"]),
        "runs": {
            k: {
                "strategy": v["strategy"],
                "rule_set": v["gate_rules"],
                "recorded": v["recorded_verdict"],
                "recorded_gate_verdict": v["recorded_gate_verdict"],
                "before": before["runs"][k]["gate_verdict"],
                "after": v["gate_verdict"],
                "hash_matches_ledger": (
                    None
                    if v["recorded_spec_hash"] is None
                    else v["recorded_spec_hash"] == v["spec_hash"]
                ),
            }
            for k, v in now["runs"].items()
        },
    }
    return out


def _segments(index: pd.DatetimeIndex) -> Dict[str, Dict[str, int]]:
    from alpha_research.review.main_table import segment_split

    split = segment_split(index)
    return {k: {"n_days": int(split[k].sum())} for k in ("train", "validation")}


def plot(streams: pd.DataFrame, mix: pd.Series, e: Dict[str, Any]) -> None:
    """What lines 2 and 3 see: the recorded book, the 60/40 and SPY at one volatility."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    inp, costed = e["drafted"]["input"], e["mix_with_costs"]
    blue, orange, green = "#2a78d6", "#eb6834", "#1baf7a"
    ink, grid = "#52514e", "#e1e0d9"
    cash, vol = streams["cash"], mix.std()
    period = mix.index.to_period("M")
    m_mix = (1 + mix).groupby(period).prod() - 1
    m_book = (1 + streams["book"]).groupby(period).prod() - 1
    worst = m_mix.nsmallest(inp["worst_months"]["n"]).sort_index().index

    fig = plt.figure(figsize=(11.5, 8.6), facecolor="#fcfcfb")
    spec = fig.add_gridspec(3, 1, height_ratios=[1.6, 1.05, 1.1], hspace=0.4)
    top, under, low = (fig.add_subplot(spec[i]) for i in range(3))
    k_book, k_spy = vol / streams["book"].std(), vol / streams["SPY"].std()
    lines = (
        (mix, orange, "60/40", "\n(SPY 60, IEF 40)", 1.0),
        (
            streams["SPY"],
            green,
            "SPY buy and hold",
            f",\n{k_spy:.2f}x, the rest in cash",
            k_spy,
        ),
        (streams["book"], blue, "recorded book", f",\nlevered {k_book:.1f}x", k_book),
    )
    for series, color, name, scaled, k in lines:
        equity = (1 + cash + k * (series - cash)).cumprod()
        label = f"{name}{scaled}: ends at {equity.iloc[-1]:.2f}"
        top.plot(equity.index, equity, color=color, lw=1.6, label=label)
        drop = equity / equity.cummax() - 1
        label = f"{name}: {drop.min():.1%}\nin {drop.idxmin():%B %Y}"
        under.plot(drop.index, drop * 100, color=color, lw=1.1, label=label)
        under.plot(drop.idxmin(), drop.min() * 100, "o", color=color, ms=5)
    for ax, head in ((top, None), (under, "deepest fall")):
        ax.legend(
            title=head,
            loc="center left",
            bbox_to_anchor=(1.0, 0.5),
            frameon=False,
            fontsize=8.5,
            title_fontsize=8.5,
            labelcolor=ink,
            labelspacing=1.1,
            alignment="left",
        )
    top.set_yscale("log")
    top.set_yticks([1, 2, 4], ["1", "2", "4"])
    top.minorticks_off()
    top.set_ylabel("growth of 1, log scale", color=ink, fontsize=9)
    under.set_ylabel("% below the last peak, linear", color=ink, fontsize=9)
    low.set_ylabel("month's return, %, linear", color=ink, fontsize=9)
    title = dict(loc="left", fontsize=10, color=ink)
    top.set_title(
        f"All three at the 60/40's volatility ({vol * np.sqrt(TD):.1%} a year), each times a fixed "
        "multiple. For comparison only, not a sizing",
        **title,
    )
    under.set_title("Line 2: drawdown from the last peak", **title)
    for ax in (top, under):
        ax.axvline(pd.Timestamp("2022-01-01"), color=ink, lw=0.8, ls=":")
    top.text(
        pd.Timestamp("2021-11-15"),
        1.0,
        "training period to 2021",
        color=ink,
        fontsize=8,
        ha="right",
    )
    top.text(pd.Timestamp("2022-02-15"), 1.0, "validation", color=ink, fontsize=8)
    x = np.arange(len(worst))
    means = inp["worst_months"]
    for dx, months, color, label in (
        (-0.2, m_mix, orange, f"60/40: mean {means['mix']:.2%}"),
        (
            0.2,
            m_book,
            blue,
            f"recorded book: mean {means['book_total']:.2%}\n(line 3 asks for at least 0)",
        ),
    ):
        low.bar(x + dx, months[worst] * 100, 0.36, color=color, label=label)
    low.legend(
        loc="center left",
        bbox_to_anchor=(1.0, 0.5),
        frameon=False,
        fontsize=8.5,
        labelcolor=ink,
        labelspacing=1.1,
    )
    low.axhline(0, color=ink, lw=0.8)
    low.set_xticks(x, [str(p) for p in worst], rotation=60, fontsize=8)
    low.set_xlim(-0.8, len(worst) - 0.2)
    low.set_title(
        f"Line 3: the 60/40's {len(worst)} worst months of {len(m_mix)}, both as run (not scaled)",
        **title,
    )
    for ax in (top, under, low):
        ax.set_facecolor("#fcfcfb")
        ax.grid(axis="y", color=grid, lw=0.7)
        ax.set_axisbelow(True)
        ax.tick_params(colors=ink, length=0, labelsize=8.5)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color("#c3c2b7")
    note = (
        f"Re-read of recorded run {RUN} (rp_trend_book_v1, made 2026-11-04, daily returns 2005-09-01 to "
        "2025-03-25); no new backtest. Book: net of IBKR Tiered commissions and 5 bp slippage on every "
        "trade, whole shares on USD 100k, monthly rebalance on data up to the close, filled at the next "
        "open. 60/40: total returns, reset to 60/40 at each month's end, no costs; with the book's "
        f"costs its Sharpe is {costed['sharpe']:.3f} instead of {inp['mix']['sharpe']:.3f}. SPY: total "
        "return, no costs. Cash earns the 3-month bill."
    )
    fig.text(
        0.07,
        0.0,
        "\n".join(textwrap.wrap(note, 175)),
        fontsize=8.2,
        color=ink,
        va="top",
    )
    fig.subplots_adjust(left=0.07, right=0.76, top=0.95, bottom=0.1)
    fig.savefig(OUT.with_suffix(".png"), dpi=130, bbox_inches="tight")
    plt.close(fig)


def render(e: Dict[str, Any]) -> str:
    """docs/calibration/G108_base_book_rule.md, every number from the json beside it."""
    a = e["runs"][RUN]
    i, odds, blast = a["drafted"]["input"], e["pass_odds"], e["blast_radius"]
    c = a["mix_with_costs"]
    in_ledger = {True: "yes", False: "no", None: "not saved"}

    def yes(flag: bool) -> str:
        return "holds" if flag else "**fails**"

    def two(x: float) -> str:
        return f"{x:.2f}".replace("-0.00", "0.00")

    def decides(judged: Dict[str, Any]) -> str:
        """The verdict, and the binding checks behind it."""
        kills = [
            k
            for k, x in judged["kills"].items()
            if x["breached"] and x.get("binding", True)
        ]
        gates = [
            k
            for k, x in judged["gates"].items()
            if not x["passed"] and x.get("binding", True)
        ]
        why = ", ".join(f"`{k}`" for k in kills or gates)
        return f"{judged['verdict']}{f' ({why})' if why else ''}"

    L = [
        "<!-- generated by scripts/g108_base_book_rule.py evidence; edit the script, not this file -->",
        "# Review rule set 3, the base-book rule (G108, DX117): the evidence",
        "",
        "**Conclusion.** The built rule gives the recorded book the answer the gate note gave: "
        f"three lines hold and line 3 fails, {i['worst_months']['book_total']:.2%} a month in the "
        f"60/40's {i['worst_months']['n']} worst months, where at least 0 is asked. No recorded "
        f"verdict moves: {len(blast['runs'])} recorded reviews, judged again from their saved inputs, "
        f"and {blast['specs_hashed']} spec hashes come out the same before and after the change. Two "
        "things need the owner's word before the merge. At the 2.1% volatility the book will run at, "
        "line 4 cannot fail and cash pays part of line 3 (section 2). And a kill that set 3 keeps from "
        "set 2 would end the 60/40 itself (section 3).",
        "",
        "| what | kind | made on | data to |",
        "|---|---|---|---|",
        f"| sections 1, 2 and 5, the chart: the recorded book against the 60/40 | re-read of saved returns "
        f"of runs `{RUN}` and `{RUN_2}` (no new backtest) | runs 2026-11-04, re-read 2026-12-12 | "
        "2025-03-25 |",
        "| section 3: Sharpe after 2021 over Sharpe before | re-read of the same returns | 2026-12-12 | "
        "2025-03-25 |",
        "| section 4: how often each check passes | arithmetic, normal approximation, no simulation | "
        "2026-12-12 | not applicable |",
        "| section 6: recorded verdicts judged again | re-read of each run's saved inputs | runs "
        "2026-06 to 2026-11, re-read 2026-12-12 | as recorded |",
        "| a review of base_book_v1 | design only, not run | not run | not run |",
        "",
        "![the recorded book against the 60/40](G108_base_book_rule.png)",
        "",
        "## 1. Rule A on the two recorded runs of rp_trend_book_v1",
        "",
        "The book holds 18 ETFs in five sleeves (equity, Treasuries, inflation-linked, credit, "
        "commodities), each sleeve with the same share of the risk, and moves an ETF towards cash as "
        "its trend weakens. `d8cba4eb` may hold up to 1.5 times its capital, `cc1feaca` up to 1.0.",
        "",
        f"| line | `{RUN}` | `{RUN_2}` | the 60/40, or the limit |",
        "|---|---|---|---|",
    ]
    b = e["runs"][RUN_2]["drafted"]
    j, ga, gb = b["input"], a["drafted"]["gates"], b["gates"]
    L += [
        f"| 1. Sharpe over cash, below by less than one standard error | {i['book']['sharpe']:.2f}, "
        f"short by {i['sharpe_shortfall']:.2f} of {i['sharpe_difference_se']:.2f} allowed: "
        f"{yes(ga['book_sharpe_shortfall']['passed'])} | {j['book']['sharpe']:.2f}, short by "
        f"{j['sharpe_shortfall']:.2f} of {j['sharpe_difference_se']:.2f}: "
        f"{yes(gb['book_sharpe_shortfall']['passed'])} | {i['mix']['sharpe']:.2f} |",
        f"| 2. max drawdown at the 60/40's volatility | "
        f"{i['book_max_drawdown_at_reference_volatility']:.1%}: {yes(ga['book_drawdown']['passed'])} "
        f"| {j['book_max_drawdown_at_reference_volatility']:.1%}: "
        f"{yes(gb['book_drawdown']['passed'])} | {i['mix']['max_drawdown']:.1%} |",
        f"| 3. mean of the 60/40's {i['worst_months']['n']} worst months of "
        f"{i['worst_months']['of']}, total return | {i['worst_months']['book_total']:.2%}: "
        f"{yes(ga['book_worst_months']['passed'])} | {j['worst_months']['book_total']:.2%}: "
        f"{yes(gb['book_worst_months']['passed'])} | at least 0; the 60/40 "
        f"{i['worst_months']['mix']:.2%} |",
        f"| 4. SPY beta, as run | {i['spy_beta']['as_run']:.2f}: {yes(ga['book_spy_beta']['passed'])} "
        f"| {j['spy_beta']['as_run']:.2f}: {yes(gb['book_spy_beta']['passed'])} | at most 0.30; the "
        f"60/40 {i['spy_beta']['mix']:.2f} |",
        f"| all four | {yes(a['drafted']['passed'])} | {yes(b['passed'])} | |",
        "",
        f"The book ran at {i['book']['volatility']:.2%} volatility (`{RUN_2}`: "
        f"{j['book']['volatility']:.2%}), the 60/40 at {i['mix']['volatility']:.2%}. One standard "
        "error is the usual size of luck in the gap between two Sharpe ratios measured on the same "
        f"{i['sessions']:,} days: {i['sharpe_difference_se']:.2f} here.",
        "",
        "The book's returns are net of IBKR Tiered commissions and 5 bp slippage on every trade, rebalanced "
        "monthly on data up to the close and filled at the next open. The 60/40 bears no costs, as the rule "
        f"reads it. Charged the same way on USD 100,000 it would lose {c['cost_bps_a_year']:.1f} bp a year: its "
        f"Sharpe goes from {i['mix']['sharpe']:.3f} to {c['sharpe']:.3f}, its drawdown from "
        f"{i['mix']['max_drawdown']:.2%} to {c['max_drawdown']:.2%} and line 1's gap from "
        f"{i['sharpe_shortfall']:.3f} to {c['sharpe_shortfall']:.3f}. No line changes.",
        "",
        "## 2. What a low volatility does to lines 3 and 4",
        "",
        f"The same book (`{RUN}`) at other volatilities. Line 3 reads the total return, and cash paid "
        f"{i['worst_months']['cash']:.2%} a month in those months, so a small enough book passes on "
        "its cash. Line 4 reads the beta as run. A book's beta is at most its volatility over SPY's "
        "19.2%, so at 2.1% no book can have more than 0.11 and the line cannot fail.",
        "",
        "| volatility | worst months, total return (as drafted) | worst months, over cash | SPY beta as "
        "run (as drafted) | highest beta any book of that volatility can have |",
        "|---|---|---|---|---|",
        *[
            f"| {r['volatility']:.2%}{' (as run)' if r['as_run'] else ''} | {r['worst_total']:+.2%} | "
            f"{r['worst_over_cash']:+.2%} | {r['beta']:.3f} | {r['beta_all_spy']:.2f} |"
            for r in a["by_volatility"]
        ],
        "",
        "Read tighter (line 3 over cash, line 4 at the 60/40's volatility) neither line depends on the "
        f"book's size. `{RUN}` then reads {i['worst_months']['book_over_cash']:+.2%} a month (fails) and "
        f"a beta of {i['spy_beta']['reference_volatility']:.2f} (holds); `{RUN_2}` reads "
        f"{j['worst_months']['book_over_cash']:+.2%} (fails) and "
        f"{j['spy_beta']['reference_volatility']:.2f} (holds). The verdict is the same.",
        "",
        "## 3. The kill that would end the 60/40",
        "",
        "Rule set 2 kills a book whose Sharpe after 2021 is less than half its Sharpe before "
        "(`is_oos_ratio`). In 2022 stocks and bonds fell together, so for a book that holds both, the "
        "check mostly reads that year.",
        "",
        "| book | Sharpe to 2021 | Sharpe 2022 to 2025-03 | ratio | at least 0.5? |",
        "|---|---|---|---|---|",
        *[
            f"| {name} | {two(k['train_sharpe'])} | {two(k['validation_sharpe'])} | {k['ratio']:.3f} | "
            f"{'yes' if k['ratio'] >= 0.5 else '**killed**'} |"
            for name, k in a["is_oos"].items()
        ],
        "",
        "The two runs of the recorded book were killed by this check in November too, on the reading it had then: the mean "
        "Sharpe of the walk-forward segments over the Sharpe of the whole window, "
        f"{a['recorded_is_oos']:.2f} for `{RUN}` and {e['runs'][RUN_2]['recorded_is_oos']:.2f} for `{RUN_2}`.",
        "",
        "## 4. How often each check passes a book of a given true Sharpe",
        "",
        f"Over {odds['years']:.1f} years an annual Sharpe is measured with a standard error of "
        f"{odds['sharpe_se']:.2f}. The last column asks whether the book survives the check of section 3. "
        "DSR is read with the 13 trials the draft manifest of base_book_v1 declares.",
        "",
        "| true Sharpe | line 1 | PSR at least 0.90 (binds) | DSR at least 0.95 (reported) | "
        "survives the 2022-2025 check |",
        "|---|---|---|---|---|",
        *[
            f"| {r['true_sharpe']:.1f} | {r['line_1']:.0%} | {r['psr']:.0%} | {r['dsr_13_trials']:.0%} | "
            f"{r['is_oos_kill_spared']:.0%} |"
            for r in odds["rows"]
        ],
        "",
        f"PSR at 0.90 asks for a measured Sharpe of at least {odds['psr_needs_sharpe']:.2f}; DSR at 0.95 "
        f"with 13 trials for {odds['dsr_needs_sharpe_13_trials']:.2f}. With DSR only reported, PSR is the "
        "check that keeps out a book with no premium: one in ten such books passes it. The spanning "
        "alpha asks for t of at least 1.96 against SPY and an equal-weight hold of the book's own ETFs. "
        "It passes "
        + ", ".join(f"{q['passes']:.0%}" for q in odds["spanning"])
        + " of books whose own part, what those two do not explain, has a true Sharpe of "
        + ", ".join(f"{q['residual_sharpe']:g}" for q in odds["spanning"])
        + ".",
        "",
        "## 5. The draft and the recommended version",
        "",
        "The config holds the draft: rule A as the note words it, and every check of set 2 but DSR and "
        "minimum backtest length still deciding. The recommended version settles the open items of the "
        "PR. Each was chosen before any base_book_v1 return exists, and neither version lets a recorded "
        "book through.",
        "",
        "| | as drafted | as recommended |",
        "|---|---|---|",
        "| line 3 reads | the book's total return | its return over cash |",
        "| line 4 reads | the beta as run | the beta at the 60/40's volatility |",
        "| shown, not deciding | DSR, minimum backtest length | these, spanning alpha, Sharpe after 2021 "
        "over before |",
        "| drawdown kill | -30%; a never-short book must also lose 10 points more than SPY | -10% for "
        "the book as run, the owner's line |",
        *[
            f"| `{run}` line 3 | {d['gates']['book_worst_months']['value']:+.2%}: "
            f"{yes(d['gates']['book_worst_months']['passed'])} | "
            f"{q['gates']['book_worst_months']['value']:+.2%}: "
            f"{yes(q['gates']['book_worst_months']['passed'])} |\n"
            f"| `{run}` line 4 | {d['gates']['book_spy_beta']['value']:.2f}: "
            f"{yes(d['gates']['book_spy_beta']['passed'])} | "
            f"{q['gates']['book_spy_beta']['value']:.2f}: "
            f"{yes(q['gates']['book_spy_beta']['passed'])} |\n"
            f"| `{run}` max drawdown as run | {d['input']['book']['max_drawdown']:.1%} | the same |\n"
            f"| `{run}`, its saved inputs judged | {decides(d['under_set_3'])} | "
            f"{decides(q['under_set_3'])} |"
            for run, d, q in (
                (k, v["drafted"], v["recommended"]) for k, v in e["runs"].items()
            )
        ],
        "",
        "## 6. Blast radius: no recorded verdict moves",
        "",
        "Every recorded review judged again from its own saved inputs, with the code before this change "
        "and after it. The two outputs are "
        f"{'identical' if blast['identical'] else '**different**'}: every gate, kill, threshold and "
        f"verdict, the hash of each of the {blast['specs_hashed']} committed signal, condition and "
        "strategy specs, the screen rule sets 1 to 3, the review rule sets 1 and 2, and the `gates`, "
        "`quick_screen`, `risk_limits` and `rigor` blocks. The five runs of June 2026 were recorded as "
        "REVISE before the review had kill rules; today's code reads a KILL for them, with or without "
        "this change.",
        "",
        "| run | strategy | rule set | recorded verdict | gates alone, recorded | before | after | spec "
        "hash = ledger |",
        "|---|---|---|---|---|---|---|---|",
        *[
            f"| `{k}` | {r['strategy']} | {r['rule_set']} | {r['recorded']} | "
            f"{r['recorded_gate_verdict'] or 'not saved'} | {r['before']} | {r['after']} | "
            f"{in_ledger[r['hash_matches_ledger']]} |"
            for k, r in blast["runs"].items()
        ],
        "",
    ]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=("verdicts", "fixture", "evidence"))
    ap.add_argument("--runs-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, help="verdicts: the json to write")
    ap.add_argument(
        "--main-verdicts",
        type=Path,
        help="evidence: the json of the code before the change",
    )
    args = ap.parse_args()
    if args.what == "fixture":
        write_fixture(args.runs_dir)
    elif args.what == "verdicts":
        text = json.dumps(
            verdicts(args.runs_dir), indent=1, sort_keys=True, default=float
        )
        args.out.write_text(text + "\n")
        print(f"{args.out}: sha256 {hashlib.sha256(text.encode()).hexdigest()[:16]}")
    else:
        result = evidence(args.runs_dir, args.main_verdicts)
        OUT.with_suffix(".json").write_text(
            json.dumps(result, indent=1, default=float) + "\n"
        )
        OUT.with_suffix(".md").write_text(render(result))
        print(f"{OUT.relative_to(REPO)}.md, .json, .png written")


if __name__ == "__main__":
    main()
