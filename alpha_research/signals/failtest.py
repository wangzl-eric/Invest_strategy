"""Fail test: does the signal fail where its thesis says it should? (DX16, 2026-11-08)

Every thesis lists the conditions under which the signal should stop working, each with
a measurable regime proxy where one exists (:mod:`alpha_research.signals.regimes`). This
module splits a recorded test by each proxy and compares the regime with the rest of
the sample:

* quick screen — the daily primary IC (Newey-West lag = the primary horizon) and the
  net signal / long-flat books;
* conditional screen — the gated-minus-ungated net return (what the gate adds) and the
  gated book;
* formal review — the native replay at design capital and the vectorized book.

It reads only the saved stages of the recorded run (WP-2.8) and the regime proxies at
that run's research clock, so it never re-runs a test and adds no trial. It is a
diagnostic for the adversarial review, not a gate: verdicts never change. The result
is written as ``failtest.md`` / ``failtest.json`` next to the test's report.

    python -m alpha_research.signals failtest <signal.yaml | condition.yaml | manifest.yaml> [--run RUN]
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yaml

from alpha_research.signals.regimes import REGIMES, regime_frame
from alpha_research.signals.thesis import (
    EARNS_LABELS,
    THESIS_TAG,
    Thesis,
    thesis_digest,
)

MIN_DAYS = 60  # fewer regime days than this: no reading
ANN = 252


@dataclass
class Subject:
    """What the fail test splits: one primary stream plus context books."""

    kind: str  # screen | condition | review
    test_id: str
    out_dir: Path
    clock: pd.Timestamp
    fingerprint: str
    thesis: Optional[Thesis]
    primary_name: str
    primary: pd.Series
    primary_is_ic: bool
    lag: int
    books: Dict[str, pd.Series]


# -- loading a recorded test ---------------------------------------------------------


def _net(x: Any) -> pd.Series:
    if isinstance(x, pd.DataFrame):
        x = x["net"] if "net" in x else x.iloc[:, 0]
    return pd.Series(x, dtype=float).dropna()


def subject_for(spec_path: str | Path, run: Optional[str] = None) -> Subject:
    """Load the saved stages of the recorded test a spec file points at."""
    from alpha_research.research_pack.stages import StageStore

    spec_path = Path(spec_path)
    raw = yaml.safe_load(spec_path.read_text()) or {}
    if "signal_id" in raw:
        from alpha_research.signals.spec import load_signal_manifest
        from alpha_research.signals.store import run_dir

        m = load_signal_manifest(spec_path)
        store = StageStore(run_dir(m))
        battery = store.get("04_eval", "battery")
        col = battery.get("gate_statistic", "ic")
        ic = store.get("04_eval", "ic_daily_primary")[col]
        books = {
            "signal book (net)": _net(store.get("05_portfolio", "portfolio_signal"))
        }
        if any(
            e["name"] == "portfolio_long_flat" for e in store.entries("05_portfolio")
        ):
            books["long/flat book (net)"] = _net(
                store.get("05_portfolio", "portfolio_long_flat")
            )
        meta = store.manifest()
        from alpha_research.research_pack.withheld import pack_folder

        return Subject(
            "screen",
            m.signal_id,
            pack_folder(spec_path),
            pd.Timestamp(meta["research_clock"]),
            meta["fingerprint"]["id"],
            m.thesis,
            f"daily {'rank IC' if col == 'rank_ic' else 'IC'} at {m.primary_horizon}d",
            ic.dropna(),
            True,
            int(m.primary_horizon),
            books,
        )
    if "condition_id" in raw:
        from alpha_research.research_pack.condition_pack import condition_run_dir
        from alpha_research.signals.condition import load_condition_spec

        c = load_condition_spec(spec_path)
        store = StageStore(condition_run_dir(c))
        gated = _net(store.get("05_portfolio", "returns_gated"))
        ungated = _net(store.get("05_portfolio", "returns_ungated"))
        both = pd.concat([gated, ungated], axis=1, join="inner")
        meta = store.manifest()
        return Subject(
            "condition",
            c.condition_id,
            spec_path.parent,
            pd.Timestamp(meta["research_clock"]),
            meta["fingerprint"]["id"],
            c.thesis,
            "gated minus ungated net return (what the gate adds)",
            both.iloc[:, 0] - both.iloc[:, 1],
            False,
            5,
            {"gated book (net)": gated, "ungated book (net)": ungated},
        )
    if "strategy_id" in raw:
        from alpha_research.backtests.strategies.manifest import load_manifest
        from alpha_research.research_pack.review_pack import (
            pack_dir,
            recorded_runs,
            review_run_dir,
        )

        man = load_manifest(spec_path)
        runs = recorded_runs(man.strategy_id)
        if not runs:
            raise FileNotFoundError(f"{man.strategy_id} has no recorded review run")
        run = run or runs[-1]
        if run not in runs:
            raise FileNotFoundError(f"{man.strategy_id} has no recorded run {run}")
        store = StageStore(review_run_dir(run))
        native = _net(store.get("05b_native", "native_returns_design"))
        meta = store.manifest()
        return Subject(
            "review",
            f"{man.strategy_id}@{run}",
            pack_dir(man.strategy_id, run),
            pd.Timestamp(meta["research_clock"]),
            meta["fingerprint"]["id"],
            man.thesis,
            "native replay at design capital (net daily return)",
            native,
            False,
            5,
            {
                "native replay (net)": native,
                "vectorized book (net)": _net(
                    store.get("05_portfolio", "vectorized_returns")
                ),
            },
        )
    raise ValueError(f"{spec_path}: not a signal.yaml, condition.yaml or pool manifest")


# -- statistics ------------------------------------------------------------------------


def hac_diff(y: pd.Series, d: pd.Series, lag: int) -> Tuple[float, Optional[float]]:
    """In-minus-out mean of ``y`` (``d`` = 1 inside) with a Newey-West t-stat."""
    y, d = y.to_numpy(float), d.to_numpy(float)
    n = len(y)
    X = np.column_stack([np.ones(n), d])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    if n < max(30, 3 * lag) or d.sum() < 2 or (1 - d).sum() < 2:
        return float(beta[1]), None
    e = y - X @ beta
    Xe = X * e[:, None]
    S = Xe.T @ Xe / n
    for k in range(1, lag + 1):
        g = Xe[k:].T @ Xe[:-k] / n
        S += (1.0 - k / (lag + 1.0)) * (g + g.T)
    Q = np.linalg.inv(X.T @ X / n)
    V = Q @ S @ Q / n
    return float(beta[1]), float(beta[1] / np.sqrt(max(V[1, 1], 1e-300)))


def _ann(x: pd.Series) -> Dict[str, Optional[float]]:
    if len(x) < 2:
        return {"ann_return": None, "sharpe": None}
    sd = x.std(ddof=1)
    return {
        "ann_return": float(x.mean() * ANN),
        "sharpe": float(x.mean() / sd * np.sqrt(ANN)) if sd > 0 else None,
    }


def outcome(n_in: int, in_mean: float, diff: float, t: Optional[float]) -> str:
    if n_in < MIN_DAYS:
        return "too few days"
    sig = " (significant)" if t is not None and abs(t) >= 1.96 else ""
    if diff < 0 and in_mean <= 0:
        return "fails there" + sig
    if diff < 0:
        return "weaker there" + sig
    return "holds up there" + sig


def split(subject: Subject, states: pd.DataFrame) -> List[Dict[str, Any]]:
    """One row per thesis failure condition."""
    rows: List[Dict[str, Any]] = []
    thesis = subject.thesis
    if thesis is None:
        return rows
    for f in thesis.fails_when:
        row: Dict[str, Any] = {"when": f.when, "proxy": f.proxy}
        if f.proxy is None:
            row.update(outcome="not measured", unmeasured=f.unmeasured)
            rows.append(row)
            continue
        state = states[f.proxy]
        df = pd.concat(
            [subject.primary.rename("y"), state.rename("d")], axis=1
        ).dropna()
        n_in = int(df["d"].sum())
        y_in, y_out = df.loc[df["d"] == 1, "y"], df.loc[df["d"] == 0, "y"]
        diff, t = hac_diff(df["y"], df["d"], subject.lag)
        scale = 1.0 if subject.primary_is_ic else ANN
        in_mean = float(y_in.mean()) * scale if len(y_in) else float("nan")
        row.update(
            description=REGIMES[f.proxy].description,
            n_days=len(df),
            n_in=n_in,
            share_in=n_in / len(df) if len(df) else None,
            in_mean=in_mean,
            out_mean=float(y_out.mean()) * scale if len(y_out) else None,
            diff=diff * scale,
            diff_t=t,
            outcome=outcome(n_in, in_mean, diff, t),
            books={},
        )
        for name, b in subject.books.items():
            j = pd.concat([b.rename("r"), state.rename("d")], axis=1).dropna()
            row["books"][name] = {
                "in": _ann(j.loc[j["d"] == 1, "r"]),
                "out": _ann(j.loc[j["d"] == 0, "r"]),
            }
        rows.append(row)
    return rows


# -- the command -----------------------------------------------------------------------


def run_failtest(
    spec_path: str | Path,
    *,
    run: Optional[str] = None,
    write: bool = True,
    loader: Optional[Callable] = None,
) -> Dict[str, Any]:
    from alpha_research.signals.thesis import require_thesis

    subject = subject_for(spec_path, run)
    thesis = require_thesis(subject, spec_path)
    proxies = thesis.proxies
    states = (
        regime_frame(proxies, research_clock=subject.clock, loader=loader)
        if proxies
        else pd.DataFrame(index=subject.primary.index)
    )
    result = {
        "test": subject.test_id,
        "kind": subject.kind,
        "fingerprint": subject.fingerprint,
        "research_clock": str(subject.clock.date()),
        "primary": subject.primary_name,
        "primary_is_ic": subject.primary_is_ic,
        "nw_lag": subject.lag,
        "earns": thesis.earns.source,
        "thesis": thesis_digest(thesis),
        "rows": split(subject, states),
    }
    if write:
        subject.out_dir.mkdir(parents=True, exist_ok=True)
        (subject.out_dir / "failtest.json").write_text(
            json.dumps(result, indent=2, sort_keys=True, default=_jsonable) + "\n"
        )
        (subject.out_dir / "failtest.md").write_text(render(result, thesis))
    return result


def _jsonable(o: Any) -> Any:
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    return str(o)


def _f(x: Optional[float], pct: bool = False, digits: int = 3) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return f"{x:.1%}" if pct else f"{x:.{digits}f}"


_VIX_STATES = {"high_vol", "low_vol", "vol_spike"}


def _vix_day_note(rows: List[Dict[str, Any]]) -> List[str]:
    """Which day a VIX state is dated: a reader takes "the days VIX was above 25" for the closes themselves (E-01)."""
    if not any(r["proxy"] in _VIX_STATES for r in rows):
        return []
    return [
        "Regime days are the sessions on which the reading was known: for the VIX states, "
        "one session after the close."
    ]


def render(result: Dict[str, Any], thesis: Thesis) -> str:
    unit = "mean IC" if result["primary_is_ic"] else "ann. mean"
    pct = not result["primary_is_ic"]
    lines = [
        f"<!-- research-pack fingerprint: {result['fingerprint']} -->",
        THESIS_TAG.format(thesis_digest(thesis)),
        f"# Fail test — {result['test']}",
        "",
        "Does the signal fail where its thesis says it should? Each condition below is "
        "split by its regime proxy, built only from data available on each day, over the "
        f"recorded run (research clock {result['research_clock']}). A diagnostic for the "
        "adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.",
        *_vix_day_note(result["rows"]),
        "",
        f"What it earns: **{EARNS_LABELS[result['earns']]}**. Primary stream: "
        f"{result['primary']} (Newey-West lag {result['nw_lag']}).",
        "",
        f"| when it should fail | proxy | days in regime | {unit} in | {unit} out | "
        "in − out (NW t) | reading |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in result["rows"]:
        if r["proxy"] is None:
            lines.append(
                f"| {r['when']} | — | — | — | — | — | not measured: {r['unmeasured']} |"
            )
            continue
        t = f" ({r['diff_t']:.2f})" if r.get("diff_t") is not None else ""
        lines.append(
            f"| {r['when']} | `{r['proxy']}` | {r['n_in']:,} ({_f(r['share_in'], True)}) | "
            f"{_f(r['in_mean'], pct)} | {_f(r['out_mean'], pct)} | "
            f"{_f(r['diff'], pct)}{t} | **{r['outcome']}** |"
        )
    books = [r for r in result["rows"] if r.get("books")]
    if books:
        names = list(books[0]["books"])
        lines += [
            "",
            "## Books in and out of each regime",
            "",
            "Annualized net return / Sharpe.",
            "",
            "| proxy | " + " | ".join(f"{n} in | {n} out" for n in names) + " |",
            "|---|" + "---|---|" * len(names),
        ]
        for r in books:
            cells = []
            for n in names:
                b = r["books"][n]
                for side in ("in", "out"):
                    s = b[side]
                    cells.append(
                        f"{_f(s['ann_return'], True)} / {_f(s['sharpe'], digits=2)}"
                    )
            lines.append(f"| `{r['proxy']}` | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Proxies",
        "",
        *[
            f"- `{r['proxy']}`: {r['description']}"
            for r in result["rows"]
            if r["proxy"] is not None
        ],
        "",
        "Readings: *fails there* — the primary stream is no better than zero in the regime "
        "and below the rest of the sample; *weaker there* — lower but still positive; "
        "*holds up there* — the predicted failure does not show; *too few days* — under "
        f"{MIN_DAYS} regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out "
        "difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.",
        "",
    ]
    return "\n".join(lines)


__all__ = [
    "Subject",
    "hac_diff",
    "outcome",
    "render",
    "run_failtest",
    "split",
    "subject_for",
]
