"""The paper-style main table of a quick screen (UP-22, owner decision DX43 §1–2).

The first table of ``verdict.md`` and of the research-pack report. Rows: the signal, the
battery's three gate baselines (equal weight, inverse vol, 12-1 momentum) and two
display-only baselines (1-month reversal: score = −21-day return; time-series momentum:
sign of the 252-day return). Columns per segment of the fixed split
(:mod:`alpha_research.backtests.stats.paper_split`, purge h+1): mean gate IC, ICIR
(mean ÷ std of the daily IC), Newey-West t (lag h) and win rate (% of days IC > 0); the
full-sample gate column on the right is the number the gates use.

Red flags (display only, no gate): the signal's gate IC has opposite signs in train and
validation; a baseline's gate IC is above the signal's on the full sample or on
validation. Built at render time from the frames the battery already captured, so it is
never a stage, a battery key or a trial.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

import numpy as np
import pandas as pd

from alpha_research.backtests.stats.paper_split import describe, fixed_split
from alpha_research.signals.evaluate import daily_ic, hac_mean_test

GATE_BASELINES = ("equal_weight", "inverse_vol", "momentum_12_1")
DISPLAY_BASELINES = ("reversal_1m", "ts_momentum")
SEGMENTS = ("train", "validation", "full")


def display_baseline_scores(adj_open: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """The two display-only baselines, from the adjusted open (data ≤ t)."""
    return {
        "reversal_1m": -(adj_open / adj_open.shift(21) - 1.0),
        "ts_momentum": np.sign(adj_open / adj_open.shift(252) - 1.0),
    }


def _segment_stats(x: pd.Series, h: int) -> Dict[str, Any]:
    x = x.dropna()
    if len(x) < 2:
        return {
            "n_days": int(len(x)),
            "ic": None,
            "icir": None,
            "nw_t": None,
            "win_rate": None,
        }
    sd = float(x.std())
    return {
        "n_days": int(len(x)),
        "ic": float(x.mean()),
        "icir": float(x.mean() / sd) if sd > 0 else None,
        "nw_t": hac_mean_test(x, lag=h)["tstat"],
        "win_rate": float((x > 0).mean()),
    }


def _row(ic: pd.Series, split: Dict[str, Any], h: int) -> Dict[str, Any]:
    ic = ic.dropna()
    return {
        "train": _segment_stats(
            ic[split["train"].reindex(ic.index, fill_value=False)], h
        ),
        "validation": _segment_stats(
            ic[split["validation"].reindex(ic.index, fill_value=False)], h
        ),
        "full": _segment_stats(ic, h),
    }


def screen_paper_table(
    eval_frames: Mapping[str, Any], *, scope: str, h: int
) -> Dict[str, Any]:
    """Per-segment IC table for the signal and its baselines from captured frames.

    ``eval_frames`` needs ``ic_daily_primary``, ``fwd_excess_primary`` and ``adj_open``;
    ``baseline_ic_<name>`` rows are used when present.
    """
    gate = "rank_ic" if scope == "cross_sectional" else "ic"
    ic = eval_frames["ic_daily_primary"][gate].dropna()
    split = fixed_split(ic.index, purge=h + 1)
    rows: Dict[str, Dict[str, Any]] = {
        "signal": {"kind": "signal", **_row(ic, split, h)}
    }
    for name in GATE_BASELINES:
        b = eval_frames.get(f"baseline_ic_{name}")
        if b is not None and gate in b and b[gate].notna().any():
            rows[name] = {"kind": "gate baseline", **_row(b[gate], split, h)}
    fwd, adj = eval_frames["fwd_excess_primary"], eval_frames["adj_open"]
    for name, s in display_baseline_scores(adj).items():
        b_ic = daily_ic(s.reindex(fwd.index), fwd, scope)
        if gate in b_ic and b_ic[gate].notna().any():
            rows[name] = {"kind": "display baseline", **_row(b_ic[gate], split, h)}

    flags: List[str] = []
    tr, va = rows["signal"]["train"]["ic"], rows["signal"]["validation"]["ic"]
    if tr is not None and va is not None and np.sign(tr) != np.sign(va):
        flags.append(
            f"signal {gate} changes sign: train {tr:+.4f}, validation {va:+.4f}"
        )
    for name, r in rows.items():
        if name == "signal":
            continue
        for seg in ("full", "validation"):
            s_ic, b_ic = rows["signal"][seg]["ic"], r[seg]["ic"]
            if s_ic is not None and b_ic is not None and b_ic > s_ic:
                flags.append(
                    f"{name} beats the signal on {seg} ({b_ic:+.4f} vs {s_ic:+.4f})"
                )
    return {
        "gate_statistic": gate,
        "split": describe(split),
        "rows": rows,
        "red_flags": flags,
    }


def _f(x: Optional[float], fmt: str) -> str:
    return "—" if x is None else format(x, fmt)


def render_screen_paper(t: Dict[str, Any]) -> List[str]:
    """Markdown lines of the paper-style table (red flags in bold red text)."""
    sp, gate = t["split"], t["gate_statistic"]
    lines = [
        "## Paper-style table (DX43)",
        "",
        f"Fixed split `{sp['method']}`: train {sp['train']['start']} → {sp['train']['end']} "
        f"({sp['train']['n_days']} days, last {sp['purge_days']} purged), validation "
        f"{sp['validation']['start']} → {sp['validation']['end']} ({sp['validation']['n_days']} days, "
        "report only); test = the final run only. Gate statistic `"
        + gate
        + "`; the **full** column is what the gates use.",
        "",
        "| | train IC | ICIR | NW t | win | validation IC | ICIR | NW t | win | **full IC** | NW t |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, r in t["rows"].items():
        label = f"**{name}**" if name == "signal" else f"{name} ({r['kind']})"
        cells = []
        for seg in ("train", "validation"):
            s = r[seg]
            cells += [
                _f(s["ic"], "+.4f"),
                _f(s["icir"], ".3f"),
                _f(s["nw_t"], ".2f"),
                "—" if s["win_rate"] is None else f"{s['win_rate']:.0%}",
            ]
        cells += [f"**{_f(r['full']['ic'], '+.4f')}**", _f(r["full"]["nw_t"], ".2f")]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines.append("")
    if t["red_flags"]:
        lines.append("Red flags (display only, no gate; copy onto the IDEAS card):")
        lines.append("")
        lines += [f'- <span style="color:red">**{f}**</span>' for f in t["red_flags"]]
    else:
        lines.append("Red flags: none.")
    lines.append("")
    return lines


def screen_multiple_testing_line(
    result: Dict[str, Any], n_trials: int, diag: Optional[Dict[str, Any]] = None
) -> str:
    """DX43 §2.3: the screen's multiple-testing facts in one line (gate values unchanged)."""
    fdr = result.get("fdr") or {}
    thr = ((result.get("checks") or {}).get("fdr") or {}).get("threshold")
    fam = (diag or {}).get("family_stats") or {}
    ras = (fam.get("ras") or {}).get("this_spec") or {}
    ras_txt = (
        f"RAS lower bound {_f(ras.get('subgaussian_lower'), '+.4f')}"
        if ras
        else f"RAS n/a ({(fam.get('ras') or {}).get('reason', 'no family view')})"
    )
    return (
        f"**Multiple testing**: n_trials = {n_trials} declared; BH family "
        f"{fdr.get('n_family_specs', '—')} specs (n_eff {_f(fam.get('n_eff'), '.1f')}); "
        f"BH-adjusted p = {_f(fdr.get('bh_adjusted_p'), '.4f')}"
        + (f" (gate ≤ {thr})" if thr is not None else "")
        + f"; {ras_txt}. Only BH p is a gate."
    )


__all__ = [
    "DISPLAY_BASELINES",
    "GATE_BASELINES",
    "display_baseline_scores",
    "render_screen_paper",
    "screen_multiple_testing_line",
    "screen_paper_table",
]
