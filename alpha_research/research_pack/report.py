"""``report.md`` for a quick screen, built from its saved stages (WP-2.8, DX14).

The report is the record of the pre-registered run: spec, verdict and its three
conditions, the primary result, baselines, books, regimes, and the same charts the
notebook draws (``plots.screen_figures``), saved under ``report_assets/``. Its first
line carries the run fingerprint, which ``research_pack check`` compares with the
notebook's and the saved stages'.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib.pyplot as plt
from PIL import Image

from alpha_research.research_pack import plots
from alpha_research.research_pack.stages import StageStore
from alpha_research.signals.evaluate import cost_label
from alpha_research.signals.report import (
    baseline_rule_cells,
    rule_set_3_cost_lines,
    rule_set_4_lines,
)


def _save_png(fig, path: Path) -> None:
    """Save a chart as a 64-colour palette PNG: several times smaller in a public repo."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    buf.seek(0)
    img = Image.open(buf).convert("RGB")
    img.quantize(colors=64, method=Image.Quantize.MEDIANCUT).save(path, optimize=True)


FINGERPRINT_TAG = "<!-- research-pack fingerprint: {id} spec: {spec} clock: {clock} -->"


def _f(x: Any, nd: int = 3) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def _pct(x: Optional[float]) -> str:
    return "—" if x is None else f"{x * 100:.2f}%"


def _paper_lines(manifest, eval_frames: Dict[str, Any]) -> List[str]:
    """UP-22 (DX43): the paper-style table, rebuilt from the saved stages (display only)."""
    try:
        from alpha_research.signals.paper_table import (
            render_screen_paper,
            screen_paper_table,
        )

        return render_screen_paper(
            screen_paper_table(
                eval_frames, scope=manifest.scope, h=manifest.primary_horizon
            )
        )
    except Exception as exc:  # noqa: BLE001 — older packs may lack a frame
        return [f"_Paper-style table unavailable: {type(exc).__name__}: {exc}_", ""]


def _raw_lines(
    manifest, scores, eval_frames: Dict[str, Any], rec, battery
) -> List[str]:
    """DX93: raw Sharpe against cash, beside a same-beta SPY hold (display only)."""
    try:
        from alpha_research.backtests.reporting.raw_sharpe import render_markdown
        from alpha_research.signals.paper_table import screen_raw_sharpe

        return render_markdown(
            screen_raw_sharpe(
                manifest,
                scores,
                eval_frames,
                research_clock=rec["research_clock"],
                cost_bps=battery["cost_bps_one_way"],
            )
        )
    except Exception as exc:  # noqa: BLE001 — older packs may lack a frame
        return [
            f"_Raw Sharpe against cash (DX93) unavailable: {type(exc).__name__}: {exc}_",
            "",
        ]


#: What the books table is for, on reports of screens recorded from 2026-12-24 on (guards E-07, E-08, E-09); the Chinese
#: front (home/zh_front.py) writes its own sentence when it finds this one.
BOOKS_COUNT = (
    "Every return above is above cash. The books carry different risk, so compare them by the Sharpe column only. The "
    "rows that are not marked (net) pay no cost: they show where the return comes from and are no rival to beat."
)
BOOKS_COUNT_FROM = "2026-12-24"


def screen_report(
    manifest, store: StageStore, *, spec_dir: Path, spec_home: Optional[Path] = None
) -> Path:
    """Write ``spec_dir/report.md`` and its figures; returns the report path.

    ``spec_home``: the folder of the spec when the pack is written elsewhere (``WITHHELD.md``, G262).
    """
    spec_home = spec_home or spec_dir
    rec = store.manifest()
    fp = rec["fingerprint"]
    new = str(rec.get("written_at", "")) >= BOOKS_COUNT_FROM
    battery: Dict[str, Any] = store.get("04_eval", "battery")
    saved = store.get("06_verdict", "verdict")
    scores = store.get("03_scores", "scores")
    eval_frames = {
        e["name"]: store.get(e["stage"], e["name"])
        for e in rec["entries"]
        if e["stage"] in ("04_eval", "05_portfolio") and e["kind"] != "json"
    }
    traced = {
        e["name"]: store.get("02_features", e["name"])
        for e in store.entries("02_features")
    }

    assets = spec_dir / "report_assets"
    assets.mkdir(exist_ok=True)
    for old in assets.glob("*.png"):
        if not old.name.startswith("exploration_"):  # the addendum's own figures stay
            old.unlink()
    figs = plots.screen_figures(
        battery=battery, scores=scores, eval_frames=eval_frames, traced=traced
    )
    for stem, fig in figs.items():
        _save_png(fig, assets / f"{stem}.png")
        plt.close(fig)

    p = battery["primary"]
    gate = battery["gate_statistic"]
    checks = saved["checks"]
    verdict = saved["verdict"]
    sample = battery["sample"]
    rule_cells = baseline_rule_cells(battery)  # None under screen rule set 1
    prereg = (
        "preregistration.md" if (spec_home / "preregistration.md").exists() else None
    )

    lines = [
        FINGERPRINT_TAG.format(
            id=fp["id"], spec=manifest.spec_hash()[:12], clock=rec["research_clock"]
        ),
        f"# {manifest.signal_id} — quick screen: **{verdict}**",
        "",
        *_raw_lines(manifest, scores, eval_frames, rec, battery),
        f"Ideas {', '.join(manifest.idea_ids) or '—'} · family `{manifest.family}` · "
        f"research clock {rec['research_clock']} · recorded by `{rec['provenance']}` · "
        f"fingerprint `{fp['id']}`",
        "",
        "Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same "
        "charts); spec: [`signal.yaml`](signal.yaml)"
        + (f"; pre-registration: [`{prereg}`]({prereg})" if prereg else "")
        + ".",
        "",
        *_paper_lines(manifest, eval_frames),
        "## Hypothesis",
        "",
        manifest.description.strip() or "—",
        "",
        "## Thesis",
        "",
        thesis_section(manifest.thesis, spec_dir),
        "",
        "## Spec",
        "",
        "| | |",
        "|---|---|",
        f"| signal_fn | `{manifest.signal_fn}` |",
        f"| scope / kind | {manifest.scope} / {manifest.kind} |",
        f"| primary horizon / rebalance | {manifest.primary_horizon}d / {manifest.rebalance_days}d |",
        f"| universe | {', '.join(manifest.target_universe)} |",
        f"| inputs | {'; '.join(f'{i.kind}: ' + ', '.join(i.ids) for i in manifest.inputs)} |",
        f"| n_trials (declared) | {manifest.n_trials} |",
        f"| sample | {sample['first_score']} → {sample['last_score']} ({sample['n_instruments']} instruments) |",
        f"| spec hash | `{manifest.spec_hash()[:12]}` |",
        "",
        "## Verdict",
        "",
        "| condition | value | threshold | passed |",
        "|---|---|---|---|",
        f"| BH-adjusted p (family `{manifest.family}`) | {_f(checks['fdr']['value'])} | "
        f"≤ {_f(checks['fdr']['threshold'])} | {_f(checks['fdr']['passed'])} |",
        f"| beats every baseline | failed: {', '.join(checks['baselines']['failed']) or 'none'} | "
        f"{', '.join(checks['baselines']['required'])} | {_f(checks['baselines']['passed'])} |",
        f"| IC half-life | {_half_life(checks['half_life']['value'])} | ≥ {checks['half_life']['threshold']} days | "
        f"{_f(checks['half_life']['passed'])} |",
        # UP-26: a later screen rule set says how it judged the baselines and adds the
        # non-overlapping t (both absent under set 1)
        *(
            [f"| baseline rule | {rule_cells[0]} | {rule_cells[1]} | — |"]
            if rule_cells
            else []
        ),
        *(
            [
                f"| non-overlapping t | {_f(checks['nonoverlap']['value'], 2)} | "
                f"≥ {checks['nonoverlap']['threshold']} | {_f(checks['nonoverlap']['passed'])} |"
            ]
            if "nonoverlap" in checks
            else []
        ),
        "",
        "## Primary result",
        "",
        f"| {gate} mean | NW t | one-sided p | non-overlapping t | % days positive | n days |",
        "|---|---|---|---|---|---|",
        f"| {_f(p.get('mean'))} | {_f(p.get('tstat'), 2)} | {_f(p.get('p_one_sided'))} | "
        f"{_f(p.get('tstat_nonoverlap'), 2)} | {_pct(p.get('pct_positive'))} | {p.get('n_obs')} |",
        "",
        f"Incremental {gate} after removing the baselines: {_f(battery['incremental_ic'].get('mean'))} "
        f"(t {_f(battery['incremental_ic'].get('tstat'), 2)}). Joint spanning α of the signal book vs the "
        f"baselines: {_spanning(battery['spanning_vs_baselines'])}.",
        "",
        "![daily IC](report_assets/ic.png)",
        "",
        "### By horizon",
        "",
        f"| horizon | {gate} mean | NW t | non-overlapping t |",
        "|---|---|---|---|",
        *[
            f"| {h}d | {_f(v[gate].get('mean'))} | {_f(v[gate].get('tstat'), 2)} | "
            f"{_f(v[gate].get('tstat_nonoverlap'), 2)} |"
            for h, v in battery["horizons"].items()
        ],
        "",
        "## Baselines",
        "",
        f"| baseline | {gate} mean | spanning α t | beaten |",
        "|---|---|---|---|",
        *[
            f"| {name} | {_f(b.get('ic_mean'))} | {_f((b.get('spanning') or {}).get('alpha_tstat'), 2)} | "
            f"{_f(b.get('beaten'))} |"
            for name, b in battery["baselines"].items()
        ],
        "",
        "![signal vs baselines](report_assets/baselines.png)",
        "",
        "## Stability",
        "",
        "![IC by fold](report_assets/folds.png)",
        "",
        "![IC decay](report_assets/decay.png)",
        "",
        "| regime | mean | NW t | n |",
        "|---|---|---|---|",
        *[
            f"| {REGIME_LABEL.get(k, k)} | {_f(v.get('mean'))} | {_f(v.get('tstat'), 2)} | {v.get('n_obs')} |"
            for k, v in battery["regimes"].items()
        ],
        "",
        "## Books",
        "",
        f"Traded at the next open, {cost_label(battery['cost_bps_one_way'])} per unit of turnover.",
        "",
        "| book | ann. return | ann. vol | Sharpe |",
        "|---|---|---|---|",
        *_book_rows(battery["portfolios"]),
        "",
        *([BOOKS_COUNT, ""] if new else []),
        *rule_set_3_cost_lines(battery, judge=new),
        *rule_set_4_lines(battery, saved.get("fdr")),
        *plots.same_volatility_block(
            {"cumulative": "cumulative"},
            plots.multiples(
                {
                    n.replace("portfolio_", ""): f
                    for n, f in eval_frames.items()
                    if n.startswith("portfolio_")
                }
            ),
        ),
        *native_section(store, assets),
        "## Signal construction",
        "",
        "![scores](report_assets/scores.png)",
        "",
        *[
            f"![{stem}](report_assets/{stem}.png)\n"
            for stem in figs
            if stem.startswith("feature_")
        ],
        "## Reproduce",
        "",
        "```bash",
        f"jupyter lab {manifest_rel(spec_dir)}/notebook.ipynb",
        f"python -m alpha_research.research_pack check {manifest_rel(spec_home)}/signal.yaml",
        "```",
        "",
    ]
    out = spec_dir / "report.md"
    out.write_text("\n".join(lines))
    from alpha_research.research_pack.home import (  # the card's one HTML report (G224, DX173)
        mdhtml,
    )

    mdhtml.refresh(out)
    return out


# What a row of the regime and book tables is (audit of 2026-12-23): the engine's volatility split is not the thesis's
# market regime of the same name, and its equal weight holds only the funds that have a score that day.
REGIME_LABEL = {
    "high_vol": "own volatility above its past median (high_vol)",
    "low_vol": "own volatility below its past median (low_vol)",
}
BOOK_LABEL = {
    "equal_weight_long": "equal_weight_long (funds with a score that day)",
    "top_minus_ew_net": "top_minus_ew_net (against funds with a score that day)",
}


def _half_life(v: Optional[float]) -> str:
    if v is None:
        return "> 126 days (the IC never halves within the lag grid)"
    if (
        v == 0
    ):  # evaluate writes 0 when the IC at lag 0 is not positive: nothing there to halve
        return "not defined (IC not positive)"
    return f"{v:.1f} days"


def _spanning(s: Dict[str, Any]) -> str:
    if not s or not s.get("available"):
        return "not available"
    alpha = s.get("alpha_annual", s.get("alpha"))
    return f"{_pct(alpha) if alpha is not None else '—'} per year, t {_f(s.get('alpha_tstat'), 2)}"


def _book_rows(pfs: Dict[str, Any]):
    for name, v in pfs.items():
        if "net" in v and isinstance(v["net"], dict):
            n = v["net"]
            yield f"| {name} (net) | {_pct(n.get('ann_return'))} | {_pct(n.get('ann_vol'))} | {_f(n.get('sharpe'), 2)} |"
        elif "sharpe" in v:
            yield f"| {BOOK_LABEL.get(name, name)} | {_pct(v.get('ann_return'))} | {_pct(v.get('ann_vol'))} | {_f(v.get('sharpe'), 2)} |"


def native_section(store: StageStore, assets: Path) -> list:
    """The native-replay diagnostic of a PASS, if its stages hold one."""
    if not store.entries("05b_native"):
        return []
    nat = store.get("05b_native", "native")
    rets = {k: store.get("05b_native", f"native_returns_{k}") for k in nat}
    fig = plots.fig_books(rets, title="Native replay (growth of $1)")
    _save_png(fig, assets / "native.png")
    plt.close(fig)
    books = list(nat)
    rows = (
        (
            "Sharpe, vectorized (excess)",
            lambda s: s.get("vs_vectorized", {}).get("sharpe_vectorized"),
            _f,
        ),
        ("Sharpe, native (excess)", lambda s: s["excess"]["sharpe"], _f),
        (
            "tracking error vs vectorized (monthly, ann.)",
            lambda s: s.get("vs_vectorized", {}).get("tracking_error_annual_monthly"),
            _pct,
        ),
        ("orders per year", lambda s: s["orders_per_year"], lambda x: _f(x, 1)),
        (
            "commission, bps of NAV per year",
            lambda s: s["commission_bps_per_year"],
            lambda x: _f(x, 1),
        ),
        ("mean cash weight", lambda s: s["mean_cash_weight"], _pct),
        (
            "mean short weight (not tradable in ETFs)",
            lambda s: s["short_weight_mean"],
            _pct,
        ),
        (
            "max drawdown (total return, cash included)",
            lambda s: s["net"]["max_drawdown"],
            _pct,
        ),
        (
            "max drawdown above cash",
            lambda s: s["excess"].get("max_drawdown"),
            _pct,
        ),
    )
    return [
        "## Native replay (diagnostic, not part of the verdict)",
        "",
        f"The PASS replayed on the native event-driven engine at ${nat[books[0]]['capital']:,.0f}: "
        "whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the "
        "no-trade band. The account trades ETFs long-only, so the long-only book is the one "
        "it could hold; short legs would go through futures.",
        "",
        "| | " + " | ".join(books) + " |",
        "|---|" + "---|" * len(books),
        *[
            f"| {label} | " + " | ".join(fmt(get(nat[b])) for b in books) + " |"
            for label, get, fmt in rows
        ],
        "",
        "![native](report_assets/native.png)",
        "",
    ]


def thesis_section(thesis, spec_dir: Path) -> str:
    """DX16: rationale, what it earns, when it fails; links the fail test when run."""
    from alpha_research.signals.thesis import THESIS_TAG, thesis_digest, thesis_markdown

    ft = "failtest.md" if (spec_dir / "failtest.md").exists() else None
    body = thesis_markdown(thesis, failtest=ft)
    # the digest lets `research_pack check` catch a report built before the thesis changed
    return (
        body
        if thesis is None
        else THESIS_TAG.format(thesis_digest(thesis)) + "\n\n" + body
    )


def manifest_rel(spec_dir: Path) -> str:
    from core.paths import repo_root

    try:
        return str(spec_dir.resolve().relative_to(repo_root()))
    except ValueError:
        return str(spec_dir)


__all__ = ["FINGERPRINT_TAG", "screen_report"]
