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

:func:`screen_raw_sharpe` builds the lines above that table (owner decision DX93): the
screen's long-only book against cash, beside a simple SPY hold with the same beta. Also
display only, also rebuilt from the captured frames.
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
    eval_frames: Mapping[str, Any], *, scope: str, h: int, fill: str = "next_open"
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
    seen = adj.shift(1) if fill == "same_close" else adj  # G261: closes to t-1
    for name, s in display_baseline_scores(seen).items():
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


def screen_raw_sharpe(
    manifest,
    scores: pd.DataFrame,
    eval_frames: Mapping[str, Any],
    *,
    research_clock: Any,
    cost_bps: Any,
    ext: Any = None,
    rules: Any = None,
) -> Dict[str, Any]:
    """DX93: the screen's long-only book against cash, beside a same-beta SPY hold.

    The book is the one the battery trades (long-flat for a time-series signal, top
    third for a cross-sectional one; next-open fills, the flat cost), rebuilt on the
    captured open-to-open returns with cash at DTB3 / 252 per session, so the screen's
    own /360 (G6) never reaches this line. ``ext``: a bundle holding FRED DTB3 and SPY's
    ETF bars; read from the lake, cut at ``research_clock``, when not given.

    ``cost_bps`` is what the battery charged (one number, or per ETF under screen rule
    set 3). ``rules``: the screen rule set (default: the one the spec declares); under
    set 3 the book trades inside the same no-trade band as the battery's (UP-29).
    """
    from alpha_research.backtests.reporting import raw_sharpe as rs
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.evaluate import (
        adjusted_open,
        band_width,
        cost_label,
        long_only_book,
        open_to_open_returns,
        portfolio_returns,
        screen_rules_for,
    )
    from alpha_research.signals.spec import SignalInput

    r_oo = eval_frames.get("open_to_open")
    if r_oo is None or len(r_oo) == 0:
        return rs.unavailable("long-only book", "this run did not capture its returns")
    universe = list(r_oo.columns)
    name, w = long_only_book(
        scores.reindex(index=r_oo.index, columns=universe),
        manifest.scope,
        len(universe),
    )
    rules = rules if rules is not None else screen_rules_for(manifest)
    delay = 0 if getattr(manifest, "fill", "next_open") == "same_close" else 1
    r_known = r_oo if delay else r_oo.shift(1)
    band = band_width(r_known, rules.no_trade_band) if rules.no_trade_band else None
    book = (
        f"long-only book `{name}`, net of {cost_bps:g} bps"
        if isinstance(cost_bps, (int, float))
        else f"long-only book `{name}`, net of {cost_label(cost_bps)}"
    ) + ("" if band is None else f", no-trade band {rules.no_trade_band:g} of a slot")
    try:
        if ext is None:
            ext = load_bundle(
                [
                    SignalInput(kind="fred", ids=["DTB3"]),
                    SignalInput(kind="etf_bars", ids=["SPY"]),
                ],
                research_clock=research_clock,
                start=r_oo.index[0] - pd.Timedelta(days=31),
            )
        dtb3 = ext.macro()["DTB3"]
    except Exception as exc:  # noqa: BLE001 — no cash series, no line
        return rs.unavailable(book, f"DTB3 could not be read ({type(exc).__name__})")
    cash = rs.cash_per_session(dtb3, r_oo.index)
    futures = getattr(manifest, "asset_class", "etf") == "futures"
    pf = portfolio_returns(  # futures labels are already excess; ETF labels are not
        w,
        r_oo,
        pd.Series(0.0, index=r_oo.index) if futures else cash,
        rebalance_days=manifest.rebalance_days,
        cost_bps=cost_bps,
        self_financing=False,
        band=band,
        delay=delay,
    )
    total = pf["net"] + cash.reindex(pf.index)  # idle cash and collateral earn cash
    try:
        spy = (
            ext.etf("tr_index")["SPY"].pct_change(fill_method=None)
            if futures or not delay
            else open_to_open_returns(adjusted_open(ext, ["SPY"]))["SPY"]
        )
    except Exception:  # noqa: BLE001 — the strategy row still prints
        spy = None
    return rs.raw_sharpe_line(total, cash, spy, book=book)


__all__ = [
    "DISPLAY_BASELINES",
    "GATE_BASELINES",
    "display_baseline_scores",
    "render_screen_paper",
    "screen_multiple_testing_line",
    "screen_paper_table",
    "screen_raw_sharpe",
]
