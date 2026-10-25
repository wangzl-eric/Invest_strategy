"""Render one idea's study page from the study-dashboard template (2026-10-25).

``render(study)`` fills ``knowledge/shared/study_dashboard/idea/page.html`` (built from the
template skeleton) with the sections of one idea, following TEMPLATE.md's page anatomy: a title
and a takeaway with marked numbers, headline tiles, "where the data come from", a conventions
drop-down, one section per question (claim heading, marked numbers, chart cards, a "formulas and
assumptions" drop-down) and method and limits. Every number is a mark filled from the embedded
``facts`` dataset; the data come from ``alpha_research.ideas.study.idea_study``.
"""

import html
import json
import os
import re
from pathlib import Path
from typing import Dict, List

TEMPLATE = (
    Path(__file__).resolve().parents[2]
    / "knowledge/shared/study_dashboard/idea/page.html"
)
DASH_URL = os.getenv("DASH_URL", "http://localhost:8050")

ORIGIN = {
    "etf_bars": (
        "ETF total returns",
        "Yahoo Finance via yfinance, verified ETF lake",
        "ok",
        "Verified, signed off (WARN: IBKR second source pending)",
    ),
    "fred": (
        "Macro series",
        "FRED, verified FRED lake with publication lags (point in time)",
        "ok",
        "Verified, signed off (WARN)",
    ),
    "futures_curve": (
        "Futures curve features",
        "CME via Databento, verified futures lake",
        "ok",
        "Verified, signed off",
    ),
}
DATA_TEXT = {
    "in_lake": "the data are in the lake",
    "reachable": "the data are public but not in the lake yet",
    "gap": "the data are not available (a gap)",
}


def _md(text: str) -> str:
    """Inline markdown of IDEAS.md prose → safe HTML (bold, italics, code, links as text)."""
    t = html.escape(text or "", quote=False)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<i>\1</i>", t)
    return t


def _mark(table: str, key: str, fmt: str = ".2f") -> str:
    return (
        f'<b data-source="facts" data-field="value" '
        f'data-where="table={table}&amp;key={key}&amp;field=value" data-fmt="{fmt}">—</b>'
    )


def _claim(statement: str) -> str:
    """The statement's first sentence: a section heading that states the claim."""
    m = re.match(r"(.+?[.!?])(\s|$)", statement or "", re.S)
    return (m.group(1) if m else statement or "").strip()


def _how(title: str, formulas: List[str], assumptions: List[str], ref: str) -> str:
    fx = "".join(
        f'<div class="fx"><span class="fx-l">{html.escape(label)}</span>'
        f'<div class="fx-m">$${tex}$$</div></div>'
        for label, tex in formulas
    )
    asm = "".join(f"<li>{a}</li>" for a in assumptions)
    return (
        f'<details class="how"><summary>Formulas and assumptions<span class="muted">{html.escape(title)}</span></summary>'
        f'<div class="how-body"><h4>Formulas</h4><div class="fx-list">{fx}</div>'
        f'<h4>Assumptions</h4><ul>{asm}</ul><h4>Reference</h4><p class="muted">{ref}</p></div></details>'
    )


def _header(m: dict, screens: list, conditions: list) -> str:
    c = m.get("card") or {}
    if screens:
        verdicts = [s["verdict"] for s in screens]
        lede = (
            f"Screened {_mark('headline', 'n_screens', '.0f')} time(s) — "
            f"{', '.join(verdicts)}. "
        )
        best = max(
            (s for s in screens if s["found"]),
            key=lambda s: s["idx"],
            default=None,
        )
        if best is not None:
            i = best["idx"]
            lede += (
                f"Latest: IC {_mark(f's{i}', 'ic', '.3f')} (t {_mark(f's{i}', 'ic_t', '.2f')}, "
                f"BH p {_mark(f's{i}', 'bh_p', '.3f')}), net Sharpe {_mark(f's{i}', 'net_sharpe', '.2f')} "
                f"vs {_mark(f's{i}', 'ew_sharpe', '.2f')} for equal-weight long."
            )
    elif conditions:
        lede = (
            f"Tested {_mark('headline', 'n_conditions', '.0f')} time(s) as a conditioner — "
            f"{', '.join(x['verdict'] for x in conditions)}."
        )
    else:
        lede = (
            f"Not studied yet: score {_mark('headline', 'total', '.0f')}/15; "
            f"{DATA_TEXT.get(c.get('data'), 'data status unknown')}."
        )
    badge = (
        lambda t, cls="": f'<span class="badge {cls}">{html.escape(str(t))}</span>'
    )  # noqa: E731
    st = m.get("status") or ""
    st_cls = (
        "ok"
        if st in ("screened-pass", "pooled")
        else "bad"
        if st in ("screened-fail", "graveyard")
        else ""
    )
    badges = "".join(
        [
            badge(m.get("kind") or ""),
            badge(st, st_cls),
            badge(f"role {c.get('role', '')}"),
            badge(f"family {c.get('family', '')}"),
            badge(f"via {c.get('tradable_via', '')}"),
            badge(f"data {c.get('data', '')}"),
            badge(f"evidence {c.get('evidence_tier', '')}"),
        ]
    )
    return (
        f'<div class="head"><a class="back" href="{DASH_URL}">← IBKR Analytics · Ideas</a>'
        f"<h1>{html.escape(m['id'])} · {html.escape(m['slug'])}</h1>"
        f'<p class="lede">{lede}</p><div class="badges">{badges}</div>'
        f'<p class="muted">Idea study page — exploratory; screens use data up to the 18-month embargo cutoff. '
        f"Source of truth: <code>knowledge/reports/IDEAS.md</code>.</p></div>"
    )


def _tiles(has_queue: bool) -> str:
    def tile(name, mark, note):
        return f'<div class="tile"><span class="muted">{name}</span><span class="big">{mark}</span><span class="muted">{note}</span></div>'

    tiles = [
        tile(
            "Score",
            _mark("headline", "total", ".0f"),
            "out of 15 (economics + durability + testability)",
        ),
        tile(
            "Economic rationale",
            _mark("headline", "econ", ".0f"),
            "1–5: is there a payer?",
        ),
        tile("Durability", _mark("headline", "dur", ".0f"), "1–5: does it persist?"),
        tile("Testability", _mark("headline", "test", ".0f"), "1–5: is the data here?"),
        tile(
            "Screens",
            _mark("headline", "n_screens", ".0f"),
            "quick screens run on this idea",
        ),
    ]
    if has_queue:
        tiles.append(
            tile(
                "Queue score",
                _mark("headline", "queue_score", ".2f"),
                "funnel rank (factory_config weights)",
            )
        )
    else:
        tiles.append(
            tile(
                "Conditional tests",
                _mark("headline", "n_conditions", ".0f"),
                "tests as a gate on another book",
            )
        )
    return f'<div class="tiles">{"".join(tiles)}</div>'


def _sources(study: dict) -> str:
    m, rows, seen = study["meta"], [], set()
    for s in study["screens"]:
        for inp in s.get("inputs") or []:
            kind = inp.get("kind")
            ids = ", ".join(inp.get("ids") or [])
            if (kind, ids) in seen or kind not in ORIGIN:
                continue
            seen.add((kind, ids))
            name, origin, cls, status = ORIGIN[kind]
            rows.append(
                f"<tr><td>{name}</td><td>{html.escape(ids)}</td><td>{origin}</td>"
                f'<td><span class="tag {cls}">{status}</span></td><td>screens</td></tr>'
            )
    for cond in study["conditions"]:
        uni = ", ".join(cond.get("universe") or [])
        if ("etf_bars", uni) not in seen and uni:
            seen.add(("etf_bars", uni))
            name, origin, cls, status = ORIGIN["etf_bars"]
            rows.append(
                f"<tr><td>{name}</td><td>{html.escape(uni)}</td><td>{origin}</td>"
                f'<td><span class="tag {cls}">{status}</span></td><td>conditional tests (the base book)</td></tr>'
            )
    test_note = next(
        (n["note"] for n in m.get("score_notes") or [] if n["axis"] == "Testability"),
        "",
    )
    rows.append(
        f"<tr><td>What the idea needs</td><td>{_md(m.get('card', {}).get('sketch', ''))}</td>"
        f"<td>{_md(test_note)}</td><td><span class=\"tag\">card data: {html.escape(m.get('card', {}).get('data', ''))}</span></td>"
        f"<td>the next test</td></tr>"
    )
    refs = "".join(
        f"<li><b>{html.escape(r['kind'])}</b>: {html.escape(r['label'])} — <code>{html.escape(r['target'])}</code></li>"
        for r in m.get("references") or []
    )
    return (
        '<div class="section"><h2>Where the data come from</h2>'
        '<p class="muted">Screens and tests read only verified lakes, cut at the research clock (today − 18 months).</p>'
        '<div class="tablewrap"><table class="src"><thead><tr><th>Data</th><th>Series</th><th>Origin</th>'
        f"<th>Check status</th><th>Used for</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
        + (f"<h3>Where the idea comes from</h3><ul>{refs}</ul>" if refs else "")
        + "</div>"
    )


CONVENTIONS = (
    '<details class="how"><summary>Conventions used throughout</summary><div class="how-body"><ul>'
    "<li>Returns are total returns (dividends reinvested); forward returns start at the next open (t+1).</li>"
    "<li>Macro data are keyed by the day they became available (point in time), never the day they describe.</li>"
    "<li>Every screen stops at the research clock — the 18-month embargo cutoff — so the last 18 months stay untouched.</li>"
    "<li>t-statistics are Newey-West (lag = horizon); p-values are one-sided; Benjamini–Hochberg corrects them across every spec in the family.</li>"
    "<li>Costs: quick screens charge a flat 5 bps one way; conditional tests use IBKR Tiered with pass-through fees and 5 bps slippage.</li>"
    "</ul></div></details>"
)


def _mechanism(m: dict) -> str:
    scores = "".join(
        f"<tr><td>{html.escape(n['axis'])}</td><td>{_mark('headline', {'Economic rationale': 'econ', 'Durability': 'dur', 'Testability': 'test'}[n['axis']], '.0f')}/5</td>"
        f'<td style="text-align:left">{_md(n["note"])}</td></tr>'
        for n in m.get("score_notes") or []
    )
    role_note = (m.get("card") or {}).get("role_note")
    return (
        f'<div class="section"><h2>{_md(_claim(m.get("statement", "")))}</h2>'
        f"<p>{_md(m.get('statement', ''))}</p>"
        f"<p><b>Who pays, why it persists.</b> {_md(m.get('mechanism', ''))}</p>"
        f"<p class=\"muted\"><b>Applies to:</b> {_md(m.get('applies_to', ''))}</p>"
        f"<p class=\"muted\"><b>Signal sketch:</b> {_md((m.get('card') or {}).get('sketch', ''))}</p>"
        + (
            f'<p class="muted"><b>Role note:</b> {_md(role_note)}</p>'
            if role_note
            else ""
        )
        + '<div class="card"><h3>Scores</h3><span class="muted">How the pool scored this idea, with the reason for each</span>'
        f'<div class="tablewrap"><table><thead><tr><th>Axis</th><th>Score</th><th style="text-align:left">Why</th></tr></thead><tbody>{scores}</tbody></table></div></div>'
        "</div>"
    )


SCREEN_HOW = _how(
    "quick screen",
    [
        (
            "Information coefficient on day t: the correlation of the scores with the forward returns",
            r"\mathrm{IC}_t=\operatorname{corr}\big(s_{i,t},\,r_{i,t+1\to t+1+h}\big)",
        ),
        (
            "Gate statistic: the mean IC with a Newey-West t (lag h)",
            r"\overline{\mathrm{IC}}=\tfrac1T\sum_t \mathrm{IC}_t,\qquad t_{NW}=\overline{\mathrm{IC}}\,/\,\widehat{\mathrm{se}}_{NW}(h)",
        ),
        (
            "Benjamini–Hochberg across the m specs of the family",
            r"p^{BH}_{(k)}=\min_{j\ge k}\tfrac{m}{j}\,p_{(j)}",
        ),
        (
            "Spanning: does the signal book add return beyond the baselines?",
            r"r^{sig}_t=\alpha+\sum_b \beta_b\, r^{b}_t+\varepsilon_t",
        ),
    ],
    [
        "PASS needs all three: BH-adjusted p ≤ 0.067, a higher primary-horizon IC than every baseline with positive spanning α, and an IC half-life at least the rebalance period.",
        "A time-series IC on assets that all drift up rewards always-long books; the equal-weight baseline exists to catch that.",
        "Folds are purged five-fold splits; regime splits are by sample half and by trailing volatility.",
    ],
    "EXECUTION_PLAN v2 §3.4; alpha_research/signals/evaluate.py",
)
CONDITION_HOW = _how(
    "conditional test",
    [
        (
            "Gated book: the base weights times the gate in [0, 1]; the rest goes to cash",
            r"w^{g}_{i,t}=g_{t}\,w_{i,t}",
        ),
        (
            "Vol matching: the riskier book is de-levered into cash",
            r"r^{vm}_t=k\,r_t+(1-k)\,r^{f}_t,\qquad k=\sigma_{gated}/\sigma_{ungated}\le 1",
        ),
        (
            "Primary metric: the gated minus vol-matched ungated mean over the worst 10% of 60/40 months, paired t",
            r"\Delta=\tfrac1n\sum_{m\in\text{crisis}}\big(r^{g}_m-r^{vm}_m\big)",
        ),
    ],
    [
        "Compared at equal risk: a drawdown cut that is only cash does not count.",
        "Each test is one trial in the base book's family; BH corrects across them.",
        "Crisis months cluster in a few episodes (2008–09, 2020, 2022): the effective sample is the episode count.",
    ],
    "alpha_research/signals/condition.py; Track A overlay results (2026-10-24)",
)


def _screen(s: dict) -> str:
    i = s["idx"]
    head = f"{html.escape(s['signal_id'] or 'screen')} — {html.escape(s['verdict'])}"
    if not s["found"]:
        return (
            f'<div class="section"><h2>{head}</h2><p>{_md(s.get("summary", ""))}</p>'
            '<p class="muted">The screen\'s report is not in the local signal-run folder.</p></div>'
        )
    lost = s.get("failed_baselines") or []
    claim = (
        f"{head}: IC {_mark(f's{i}', 'ic', '.3f')} (t {_mark(f's{i}', 'ic_t', '.2f')})"
        + (
            f", loses to {html.escape(', '.join(b.replace('_', ' ') for b in lost))}"
            if lost
            else ""
        )
    )
    win = " → ".join(x for x in s.get("window") or [] if x)
    return (
        f'<div class="section" data-screen="{i}"><h2>{claim}</h2>'
        f"<p>{_md(s.get('description', ''))}</p>"
        f"<p>On {_mark(f's{i}', 'n_instruments', '.0f')} ETFs, {html.escape(win)}, primary horizon {s.get('primary_horizon')} days: "
        f"BH-adjusted p {_mark(f's{i}', 'bh_p', '.3f')} across {_mark(f's{i}', 'n_family_specs', '.0f')} spec(s) of "
        f"<code>{html.escape(s.get('family') or '')}</code>; rank IC {_mark(f's{i}', 'rank_ic', '.3f')}; "
        f"spanning α {_mark(f's{i}', 'alpha_annual', '.1%')} a year (t {_mark(f's{i}', 'alpha_t', '.2f')}); "
        f"folds positive {_mark(f's{i}', 'fold_positive', '.0f')} of {_mark(f's{i}', 'n_folds', '.0f')}.</p>"
        '<div class="grid2">'
        f'<div class="card"><h3>IC by horizon, with the equal-weight baseline</h3><span class="muted">Mean daily IC; the grey bar is what always-long equal weight scores</span>'
        f'<div class="legend" id="lg-h{i}"></div><div class="chart" id="c-h{i}"></div></div>'
        f'<div class="card"><h3>IC decay</h3><span class="muted">IC of the score lagged by k sessions; dashed line = 0</span><div class="chart" id="c-d{i}"></div></div>'
        f'<div class="card"><h3>IC by fold</h3><span class="muted">Purged five-fold split, mean IC per fold</span><div class="chart" id="c-f{i}"></div></div>'
        f'<div class="card"><h3>Baselines</h3><span class="muted">Baseline IC and the signal book\'s spanning α against it</span>'
        f'<div class="tablewrap"><table id="t-b{i}"><thead><tr><th>Baseline</th><th>IC</th><th>α / yr</th><th>α t</th><th>Beaten</th></tr></thead><tbody></tbody></table></div></div>'
        f'<div class="card"><h3>Books</h3><span class="muted">Next-open fills, rebalance at the screen\'s period, 5 bps one way</span>'
        f'<div class="tablewrap"><table id="t-p{i}"><thead><tr><th>Book</th><th>Return / yr</th><th>Vol</th><th>Sharpe</th></tr></thead><tbody></tbody></table></div></div>'
        f'<div class="card"><h3>Regimes</h3><span class="muted">Mean IC and t by half and by volatility state</span>'
        f'<div class="tablewrap"><table id="t-r{i}"><thead><tr><th>Regime</th><th>IC</th><th>t</th></tr></thead><tbody></tbody></table></div></div>'
        "</div>" + SCREEN_HOW + "</div>"
    )


def _condition(c: dict) -> str:
    i = c["idx"]
    rule = c.get("rule") or {}
    rule_txt = (
        f"to cash when the signal is {rule.get('direction', 'above')} {rule.get('level')}"
        if rule.get("type") == "threshold"
        else "scaled by the clipped signal"
    )
    return (
        f'<div class="section" data-condition="{i}"><h2>{html.escape(c["condition_id"])} — {html.escape(c["verdict"])}: '
        f"crisis months {_mark(f'c{i}', 'delta', '+.2%')} at matched vol (t {_mark(f'c{i}', 't', '.2f')})</h2>"
        f"<p>Gate from <code>{html.escape(', '.join(c.get('signals') or []))}</code>, {html.escape(rule_txt)}, on a "
        f"<code>{html.escape(c.get('family') or '')}</code> book over {html.escape(', '.join(c.get('universe') or []))}, "
        f"{html.escape(' → '.join(c.get('window') or []))}. BH-adjusted p {_mark(f'c{i}', 'bh_p', '.3f')}; "
        f"{_mark(f'c{i}', 'n_months', '.0f')} crisis months in {_mark(f'c{i}', 'n_episodes', '.0f')} episodes; "
        f"mean gate {_mark(f'c{i}', 'gate_mean', '.2f')}; vol-match k {_mark(f'c{i}', 'vol_k', '.2f')}. "
        f"{html.escape(c.get('cost_model') or '')}.</p>"
        '<div class="grid2">'
        f'<div class="card"><h3>Gated vs ungated</h3><span class="muted">Raw and at matched volatility; crisis = worst 10% of 60/40 months</span>'
        f'<div class="tablewrap"><table id="t-cb{i}"><thead><tr><th>Book</th><th>Sharpe</th><th>CAGR</th><th>Vol</th><th>Max DD</th><th>Crisis mean</th></tr></thead><tbody></tbody></table></div></div>'
        f'<div class="card"><h3>The five worst 60/40 months</h3><span class="muted">Monthly return, %; grey = the 60/40 benchmark</span>'
        f'<div class="legend" id="lg-cw{i}"></div><div class="chart" id="c-cw{i}"></div></div>'
        "</div>" + CONDITION_HOW + "</div>"
    )


def _not_studied(m: dict) -> str:
    return (
        '<div class="section"><h2>Not tested yet — the next step is a quick screen</h2>'
        f"<p><b>Sketch:</b> {_md((m.get('card') or {}).get('sketch', ''))}</p>"
        f"<p><b>To test later:</b> {_md(m.get('to_test', ''))}</p>"
        '<p class="muted">Select it in the funnel (<code>python -m alpha_research.ideas status '
        f"{html.escape(m['id'])} selected</code>), then run <code>/quick-screen</code>.</p></div>"
    )


def _related(m: dict) -> str:
    items = "".join(
        f'<li><a href="../{html.escape(r["id"])}/study">{html.escape(r["id"])} · {html.escape(r["slug"])}</a> — {html.escape(r["reason"])}</li>'
        for r in m.get("related") or []
    )
    return (
        f'<div class="section"><h2>Related ideas</h2><ul>{items}</ul></div>'
        if items
        else ""
    )


def _limits(m: dict) -> str:
    return (
        '<div class="section"><h2>Method and limits</h2><ul>'
        f"<li><b>Evidence so far:</b> {_md(m.get('evidence', ''))}</li>"
        f"<li><b>To test later:</b> {_md(m.get('to_test', ''))}</li>"
        "<li>Screens are exploratory gates, not backtests: a PASS goes to an adversarial review and a formal review before any capital.</li>"
        "<li>Overlapping forward windows make day counts overstate the sample; non-overlapping t-statistics are reported where they exist.</li>"
        "</ul></div>"
    )


def render(study: Dict) -> str:
    m = study["meta"]
    has_queue = any(r["key"] == "queue_score" for r in study["datasets"]["facts"])
    body = "".join(
        [
            _header(m, study["screens"], study["conditions"]),
            _tiles(has_queue),
            _sources(study),
            CONVENTIONS,
            _mechanism(m),
            *[_screen(s) for s in reversed(study["screens"])],
            *[_condition(c) for c in study["conditions"]],
            _not_studied(m) if not study["screens"] and not study["conditions"] else "",
            _related(m),
            _limits(m),
        ]
    )
    data = json.dumps(study["datasets"], allow_nan=False, default=str).replace(
        "</", "<\\/"
    )
    page = TEMPLATE.read_text(encoding="utf-8")
    return (
        page.replace("__TITLE__", html.escape(f"{m['id']} · {m['slug']}"))
        .replace("<!--__BODY__-->", f'<div class="sd">{body}</div>')
        .replace("__DATA__", data)
    )


__all__ = ["render"]
