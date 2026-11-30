"""One-page markdown verdict for a quick screen (``verdict.md``)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from alpha_research.signals.spec import SignalManifest


def _f(x: Optional[float], fmt: str = ".3f") -> str:
    return "—" if x is None else format(x, fmt)


def _pct(x: Optional[float]) -> str:
    return "—" if x is None else f"{x:.1%}"


def render_verdict(
    m: SignalManifest, r: Dict[str, Any], paper: Optional[List[str]] = None
) -> str:
    """``paper``: the paper-style table lines (UP-22), placed first, before the gates."""
    c, s, p = r["checks"], r["sample"], r["primary"]
    mark = {True: "pass", False: "**fail**"}
    gate = r["gate_statistic"]
    lines = [
        f"# Quick screen — `{m.signal_id}`: **{r['verdict']}**",
        "",
        f"Family `{m.family}` · tier `{m.evidence_tier}` · {m.scope} · kind `{m.kind}` · "
        f"primary horizon {m.primary_horizon}d · rebalance {m.rebalance_days}d · "
        f"spec `{r['spec_hash'][:12]}`",
        "",
        f"Sample {s['first_score']} → {s['last_score']} ({s['n_instruments']} instruments); "
        f"research clock {s['research_clock']} (embargo cutoff {r['embargo_cutoff']}). "
        f"Labels: forward excess return from the t+1 open. Gate statistic: `{gate}`.",
        "",
        *(paper or []),
        "## Gates",
        "",
        "| Check | Value | Threshold | Result |",
        "|---|---|---|---|",
        f"| BH-adjusted p (family of {r['fdr'].get('n_family_specs', '—')}) | "
        f"{_f(c['fdr']['value'], '.4f')} | ≤ {c['fdr']['threshold']} | {mark[c['fdr']['passed']]} |",
        f"| Beats baselines | failed: {', '.join(c['baselines']['failed']) or 'none'} | "
        f"all of {', '.join(c['baselines']['required'])} | {mark[c['baselines']['passed']]} |",
        f"| IC half-life (days) | {_f(c['half_life']['value'], '.1f') if c['half_life']['value'] is not None else '> 126'} | "
        f"≥ {c['half_life']['threshold']} | {mark[c['half_life']['passed']]} |",
        "",
        f"Primary {gate}: mean {_f(p['mean'], '.4f')}, NW t {_f(p['tstat'], '.2f')} "
        f"(non-overlapping t {_f(p['tstat_nonoverlap'], '.2f')}, n = {p['n_nonoverlap']}), "
        f"raw one-sided p {_f(p['p_one_sided'], '.4f')}, positive on {_pct(p['pct_positive'])} of days.",
        "",
        "## Horizons (diagnostic except the primary)",
        "",
        "| h | IC | NW t | rank IC | NW t |",
        "|---|---|---|---|---|",
    ]
    for h, row in r["horizons"].items():
        lines.append(
            f"| {h}{' (primary)' if int(h) == m.primary_horizon else ''} | {_f(row['ic']['mean'], '.4f')} | "
            f"{_f(row['ic']['tstat'], '.2f')} | {_f(row['rank_ic']['mean'], '.4f')} | {_f(row['rank_ic']['tstat'], '.2f')} |"
        )
    lines += [
        "",
        "## Baselines",
        "",
        "| Baseline | Baseline IC | Spanning α (ann.) | α t | Beaten |",
        "|---|---|---|---|---|",
    ]
    for name, b in r["baselines"].items():
        span = b["spanning"]
        lines.append(
            f"| {name} | {_f(b['ic_mean'], '.4f')} | "
            f"{_pct(span.get('alpha_annual')) if span.get('available') else '—'} | "
            f"{_f(span.get('alpha_tstat'), '.2f') if span.get('available') else span.get('reason', '—')} | "
            f"{'yes' if b['beaten'] else 'no'} |"
        )
    inc, joint = r["incremental_ic"], r["spanning_vs_baselines"]
    lines += [
        "",
        f"Incremental {gate} after removing the baselines: {_f(inc['mean'], '.4f')} (NW t {_f(inc['tstat'], '.2f')}). "
        + (
            f"Joint spanning α {_pct(joint['alpha_annual'])}/yr, t {_f(joint['alpha_tstat'], '.2f')} (R² {_f(joint['r2'], '.2f')})."
            if joint.get("available")
            else ""
        ),
        "",
        "## Portfolios (next-open fills, flat cost "
        f"{r['cost_bps_one_way']} bps one way, rebalance {m.rebalance_days}d)",
        "",
        "| Book | Ann. return | Vol | Sharpe |",
        "|---|---|---|---|",
    ]
    for name, row in r["portfolios"].items():
        if name == "quantile_spread":
            continue
        for leg, perf in row.items() if "net" in row else [("net", row)]:
            lines.append(
                f"| {name} ({leg}) | {_pct(perf['ann_return'])} | {_pct(perf['ann_vol'])} | {_f(perf['sharpe'], '.2f')} |"
            )
    fold, dec, to = r["fold_ic"], r["decay"], r["turnover"]
    lines += [""]
    if fold.get("available"):
        ics = ", ".join(_f(fd["mean_ic"], ".3f") for fd in fold["folds"])
        lines.append(
            f"**Fold IC** (purged {fold['n_folds']}-fold): {ics} — positive in {fold['n_positive']}/{fold['n_folds']}, IR {_f(fold['ic_ir'], '.2f')}."
        )
    regimes = ", ".join(
        f"{k} {_f(v['mean'], '.3f')} (t {_f(v['tstat'], '.1f')})"
        for k, v in r["regimes"].items()
    )
    by_lag = ", ".join(f"{k}d {_f(v, '.3f')}" for k, v in dec["ic_by_lag"].items())
    lines += [
        f"**Regimes**: {regimes}.",
        f"**Decay**: IC by lag {by_lag}.",
        f"**Turnover**: score autocorrelation 1d {_f(to['score_autocorr_1d'], '.3f')}; "
        f"annual one-way turnover {_f(to['annual_turnover'], '.1f')}×.",
        "",
        "## Caveats",
        "",
        "- Quick screen only: flat costs, no integer sizing, no compliance check — the formal review and "
        "executable replay decide promotion.",
        "- ETF lake survivorship: closed ETFs are absent, so the universe is biased toward survivors.",
        f"- Ledger: {'recorded' if r['ledger']['recorded'] else 'NOT recorded (' + str(r['ledger']['error']) + ')'}; "
        "a spec that is not recorded cannot pass.",
        "",
    ]
    return "\n".join(lines)


__all__ = ["render_verdict"]
