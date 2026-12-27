"""One-page markdown verdict for a quick screen (``verdict.md``)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from alpha_research.signals.evaluate import cost_label
from alpha_research.signals.spec import SignalManifest


def _f(x: Optional[float], fmt: str = ".3f") -> str:
    return "—" if x is None else format(x, fmt)


def _pct(x: Optional[float]) -> str:
    return "—" if x is None else f"{x:.1%}"


def _half_life(v: Optional[float]) -> str:
    if v is None:
        return "> 126"
    # evaluate writes 0 when the IC at lag 0 is not positive: there is nothing to halve
    return "not defined (IC not positive)" if v == 0 else _f(v, ".1f")


def baseline_rule_cells(r: Dict[str, Any]) -> Optional[List[str]]:
    """``[value, threshold]`` describing how a later rule set judged the baselines
    (the battery's ``baseline_rule``, UP-26); None under rule set 1."""
    rule = r.get("baseline_rule") or {}
    name, min_t = rule.get("rule"), rule.get("spanning_min_tstat")
    if name == "spanning_joint":
        joint = r.get("spanning_vs_baselines") or {}
        value = (
            f"joint spanning α t {_f(joint.get('alpha_tstat'), '.2f')}"
            if joint.get("available")
            else "no joint spanning regression"
        )
        return [value, f"> {min_t:g} against the baselines together"]
    if name == "spanning_only":
        return ["see Baselines", f"spanning α t > {min_t:g} against each baseline"]
    if name == "ic_and_spanning":
        return [
            "see Baselines",
            f"IC above each baseline's and spanning α t > {min_t:g} against each",
        ]
    return None


def rule_set_lines(r: Dict[str, Any], mark: Dict[bool, str]) -> List[str]:
    """Rows a later screen rule set adds to the gates table (UP-26); none under set 1."""
    c = r["checks"]
    lines: List[str] = []
    cells = baseline_rule_cells(r)
    if cells:
        lines.append(f"| Baseline rule | {cells[0]} | {cells[1]} | — |")
    if "nonoverlap" in c:
        lines.append(
            f"| Non-overlapping t | {_f(c['nonoverlap']['value'], '.2f')} | "
            f"≥ {c['nonoverlap']['threshold']} | {mark[c['nonoverlap']['passed']]} |"
        )
    if r.get("gate_rules", 1) != 1:
        lag = (r.get("primary") or {}).get("nw_lag")
        lines.append(
            f"| Rule set | {r['gate_rules']} | NW lag {lag if lag is not None else '—'} | — |"
        )
    return lines


def rule_set_3_cost_lines(r: Dict[str, Any], judge: bool = False) -> List[str]:
    """How a screen rule set 3 battery costed its books, and the cost-stress line
    (UP-29, DX95); no line for a battery without them (sets 1 and 2).
    ``judge``: say beside the stress table that its books differ in risk (reports from 2026-12-24 on).
    """
    lines: List[str] = []
    band, cm, st = r.get("no_trade_band"), r.get("cost_model"), r.get("cost_stress")
    if band:
        lines.append(
            f"- **No-trade band**: {band['fraction_of_equal_slot']:g} of an equal slot "
            f"(median {band['band_median']:.2%} of the book over "
            f"{band['n_instruments_median']:g} instruments), on every costed book; a "
            "holding outside it trades to the band's edge; books start flat. "
            f"Annual one-way turnover of the signal book "
            f"{_f((r.get('turnover') or {}).get('annual_turnover_banded'), '.1f')}× "
            f"banded against {_f((r.get('turnover') or {}).get('annual_turnover'), '.1f')}× "
            "at the target."
        )
    if cm and cm.get("model") == "etf_measured":
        miss = cm.get("missing") or []
        lines.append(
            f"- **Cost**: each ETF's measured one-way cost, {cost_label(r['cost_bps_one_way'])} "
            f"(half the spread + IBKR tiered fees at {cm['order_usd']:,.0f} USD an order: "
            f"{cm['order_rule']}; floor {cm['floor_bps']:g} bp, {cm['n_on_floor']} ETFs on "
            f"it; table `{cm['table']}`). "
            + (
                f"Not in the table, charged {cm['missing_bps']:g} bp: {', '.join(miss)}."
                if miss
                else "Every ETF is in the table."
            )
        )
    elif cm:
        lines.append(
            f"- **Cost**: {cost_label(r['cost_bps_one_way'])}: {cm.get('reason')}."
        )
    if st:
        joint = st.get("spanning_vs_baselines") or {}
        lo = next((k for k in st if k.endswith("_net") and k != "signal_net"), None)
        lines += [
            "",
            f"**Net at {st['multiple']:g}× the charged cost ({st['cost']}), shown, not gated**",
            "",
            *(
                ["The books differ in risk: compare them by Sharpe only.", ""]
                if judge
                else []
            ),
            "| Book | 1× Sharpe | "
            f"{st['multiple']:g}× Sharpe | {st['multiple']:g}× ann. return |",
            "|---|---|---|---|",
            f"| signal (net) | {_f(r['portfolios']['signal']['net']['sharpe'], '.2f')} | "
            f"{_f(st['signal_net']['sharpe'], '.2f')} | {_pct(st['signal_net']['ann_return'])} |",
        ]
        if lo:
            name = lo[: -len("_net")]
            one = (r["portfolios"].get(name) or {}).get("net") or {}
            lines.append(
                f"| {name} (net) | {_f(one.get('sharpe'), '.2f')} | "
                f"{_f(st[lo]['sharpe'], '.2f')} | {_pct(st[lo]['ann_return'])} |"
            )
        one_j = r.get("spanning_vs_baselines") or {}
        lines.append(
            f"| joint spanning α t | {_f(one_j.get('alpha_tstat'), '.2f')} | "
            f"{_f(joint.get('alpha_tstat'), '.2f')} | {_pct(joint.get('alpha_annual'))} |"
        )
    return lines + ([""] if lines else [])


def rule_set_4_lines(
    r: Dict[str, Any], fdr: Optional[Dict[str, Any]] = None
) -> List[str]:
    """Which DX195 rules a battery and its ledger pass were read under (screen rule set 4);
    no line for a run that carries none of them (sets 1 to 3)."""
    lines: List[str] = []
    if r.get("cash_accrual") == "sessions_252":
        lines.append(
            "- **Cash**: the T-bill rate / 252 a session, so a year of sessions earns or "
            "pays the whole annual rate."
        )
    if r.get("zero_target") == "full_exit":
        lines.append(
            "- **Zero target**: sold in full that day; every other target keeps the "
            "no-trade band."
        )
    sw = r.get("switch")
    if sw:
        u = sw["ungated"]
        lines.append(
            f"- **Switch**: compared with its own score without the switch (`{u['fn']}` "
            f"{u['params']}) in one joint spanning α with the other baselines, t > "
            f"{sw['min_tstat']:g}: {'passed' if sw['passed'] else 'failed'}"
            + (f" ({sw['reason']})." if sw.get("reason") else ".")
        )
    n = (fdr or r.get("fdr") or {}).get("n_own_count_only")
    if n is not None:
        lines.append(
            f"- **The card's own earlier tries**: {n} other specs of the family name the "
            "same card; they count in the BH pass with p = 1."
        )
    return lines + ([""] if lines else [])


def render_verdict(
    m: SignalManifest,
    r: Dict[str, Any],
    paper: Optional[List[str]] = None,
    raw: Optional[List[str]] = None,
) -> str:
    """``paper``: the paper-style table lines (UP-22), placed before the gates.
    ``raw``: the raw-Sharpe-against-cash lines (DX93), placed first, under the title."""
    c, s, p = r["checks"], r["sample"], r["primary"]
    mark = {True: "pass", False: "**fail**"}
    gate = r["gate_statistic"]
    lines = [
        f"# Quick screen — `{m.signal_id}`: **{r['verdict']}**",
        "",
        *(raw or []),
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
        f"| IC half-life (days) | {_half_life(c['half_life']['value'])} | "
        f"≥ {c['half_life']['threshold']} | {mark[c['half_life']['passed']]} |",
        *rule_set_lines(r, mark),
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
        "## Portfolios (next-open fills, "
        + (
            f"cost {cost_label(r['cost_bps_one_way'])}"
            if isinstance(r["cost_bps_one_way"], dict)
            else f"flat cost {r['cost_bps_one_way']} bps"
        )
        + f" one way, rebalance {m.rebalance_days}d)",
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
    set3 = rule_set_3_cost_lines(r)
    lines += set3
    lines += rule_set_4_lines(r)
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
        (
            "- Quick screen only: measured costs inside a no-trade band "
            f"(rule set {max(3, r.get('gate_rules', 3))}), no integer sizing, "
            "no compliance check — the formal review and executable replay decide promotion."
            if set3
            else "- Quick screen only: flat costs, no integer sizing, no compliance check — the formal review and "
            "executable replay decide promotion."
        ),
        "- ETF lake survivorship: closed ETFs are absent, so the universe is biased toward survivors.",
        f"- Ledger: {'recorded' if r['ledger']['recorded'] else 'NOT recorded (' + str(r['ledger']['error']) + ')'}; "
        "a spec that is not recorded cannot pass.",
        "",
    ]
    return "\n".join(lines)


__all__ = ["render_verdict", "rule_set_3_cost_lines", "rule_set_4_lines"]
