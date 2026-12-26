"""Research pack for a conditional screen with a book base (WP-2.8 part 2, DX14).

A conditional screen asks whether a conditioner X improves a book Y when used as a gate
(``signals.condition``). Its pack replays the same production steps the run took:

    book_bundle → conditioner forecast + gate → ungated / gated weights
    → book_backtests (review engine) → book_result (crisis months, vol matching)
    → condition_checks (BH p from the ledger as it stood) → verdict

and adds stage ``05b_native``: both books replayed on the native event-driven engine at
the first-live capital (whole shares, IBKR minimums, cash, the no-trade band). The native
replay is a **diagnostic**: it never changes the verdict.

Stages:

* ``01_data`` — the bundle; ``02_features`` — every traced intermediate (the conditioner's
  signal legs as ``x.<signal>.<name>``, the combined forecast, the gate);
* ``03_scores`` — the target weights of both books; ``04_eval`` — the crisis benchmark and
  the battery; ``05_portfolio`` — the daily returns of both books;
* ``05b_native`` — native returns of both books + a summary; ``06_verdict`` — as recorded.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import pandas as pd

from alpha_research.research_pack import iplots, plots
from alpha_research.research_pack.native import native_book
from alpha_research.research_pack.report import BOOKS_COUNT_FROM
from alpha_research.research_pack.stages import StageStore, code_commit
from alpha_research.signals import condition as C
from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle

BATTERY_KEYS = (
    "primary",
    "window",
    "vol_match",
    "raw",
    "vol_matched",
    "crisis_months",
    "sharpe_difference_test",
    "turnover_annual",
    "gate",
    "start_rule_date",
    "cost_model",
)
BOOKS = ("ungated", "gated")
_OWN = (
    {f"weights_{b}" for b in BOOKS}
    | {f"returns_{b}" for b in BOOKS}
    | {"crisis_benchmark"}
)


#: on reports of conditional screens recorded from 2026-12-24 on (guard E-09); the Chinese front says it in Chinese
RIVAL_EN = (
    "The rival is the same book without the gate: same days, same cost table, both Sharpes above cash. The two "
    "vol-matched columns are at the same volatility, and they are the comparison that counts."
)


def rule_text(spec: C.ConditionSpec) -> str:
    """The gate rule in words: only the fields its type uses."""
    cond, r = spec.conditioner, spec.conditioner.rule
    if r.type == "scale":
        text = f"scale: gate = (clip(x, {r.floor:g}, {r.cap:g}) − {r.floor:g}) / {r.cap - r.floor:g}"
    else:
        op = ">" if r.direction == "above" else "<"
        text = f"threshold: gate = {r.when_true:g} where x {op} {r.level:g}, else {r.when_false:g}"
    if cond.broadcast:
        text += f" · one gate from `{cond.broadcast}` for every instrument"
    if cond.gated_instruments:
        text += f" · gates only {', '.join(cond.gated_instruments)}"
    return text


def condition_run_dir(spec: C.ConditionSpec) -> Path:
    from alpha_research.signals.store import signal_runs_root

    return signal_runs_root() / spec.condition_id / spec.spec_hash()


def _jsonable(obj: Any) -> Any:
    def default(o: Any) -> Any:
        if isinstance(o, pd.Timestamp):
            return str(o.date())
        if hasattr(o, "item"):
            return o.item()
        return str(o)

    return json.loads(json.dumps(obj, default=default))


def battery_of(result: Dict[str, Any]) -> Dict[str, Any]:
    return _jsonable({k: result[k] for k in BATTERY_KEYS if k in result})


def condition_native(
    spec: C.ConditionSpec, parts: Dict[str, Any], *, capital: Optional[float] = None
) -> Dict[str, Any]:
    """Both books on the native engine (long-only ETFs, next-open fills, first-live capital)."""
    base = spec.base
    bt = parts["backtests"]
    cols = list(base.universe) + list(base.cash_instruments)
    out: Dict[str, Any] = {}
    for name in BOOKS:
        out[name] = native_book(
            parts["books"][name][cols],
            bt["close"],
            open_=bt["open"],
            rf_daily=bt["rf"],
            capital=capital,
            cost_id=base.cost_model,
            slippage_bps=base.slippage_bps,
            allow_short=False,
            vectorized_excess=bt["results"][name].excess_returns,
        )
    return out


def condition_stage_items(
    *,
    bundle: SignalBundle,
    traced: Dict[str, Any],
    result: Dict[str, Any],
    native: Dict[str, Any],
    verdict: Dict[str, Any],
) -> List[Tuple[str, str, Any]]:
    items: List[Tuple[str, str, Any]] = []
    for kind, fields in bundle.data.items():
        for f, frame in fields.items():
            items.append(("01_data", f"{kind}.{f}", frame))
    for name, value in traced.items():
        if name not in _OWN:
            items.append(("02_features", name, value))
    for b in BOOKS:
        items.append(("03_scores", f"weights_{b}", traced[f"weights_{b}"]))
    items.append(("04_eval", "crisis_benchmark", traced["crisis_benchmark"]))
    items.append(("04_eval", "battery", battery_of(result)))
    for b in BOOKS:
        items.append(("05_portfolio", f"returns_{b}", traced[f"returns_{b}"]))
    for b in BOOKS:
        items.append(("05b_native", f"native_returns_{b}", native[b]["returns"]))
    items.append(
        ("05b_native", "native", {b: _jsonable(native[b]["summary"]) for b in BOOKS})
    )
    items.append(("06_verdict", "verdict", _jsonable(verdict)))
    return items


def write_condition_stages(
    run_dir: Path,
    spec: C.ConditionSpec,
    *,
    research_clock: pd.Timestamp,
    bundle: SignalBundle,
    traced: Dict[str, Any],
    parts: Dict[str, Any],
    result: Dict[str, Any],
    verdict: Dict[str, Any],
    provenance: str,
    note: Optional[str] = None,
) -> Dict[str, Any]:
    from alpha_research.research_pack.capture import _verification

    native = condition_native(spec, parts)
    meta = {
        "test_type": "conditional_screen",
        "signal_id": spec.condition_id,
        "spec_hash": spec.spec_hash(),
        "research_clock": str(pd.Timestamp(research_clock).date()),
        "provenance": provenance,  # condition | backfill-replay
        "code": code_commit(),
        "verification": _verification(bundle),
        **({"note": note} if note else {}),
    }
    items = condition_stage_items(
        bundle=bundle, traced=traced, result=result, native=native, verdict=verdict
    )
    return StageStore(run_dir).write(items, meta=meta)


@dataclass
class ConditionReplay:
    spec: C.ConditionSpec
    bundle: SignalBundle
    traced: Dict[str, Any]
    parts: Dict[str, Any]
    result: Dict[str, Any] = field(default_factory=dict)


def replay_condition(
    spec: C.ConditionSpec, research_clock: str | pd.Timestamp, *, bundle=None
) -> ConditionReplay:
    """Re-run a book-base conditional screen at ``research_clock``: no ledger, no files."""
    if spec.base.kind != "book":
        raise NotImplementedError("research packs cover book-base conditional screens")
    clock = pd.Timestamp(research_clock).normalize()
    bundle = C.book_bundle(spec, clock) if bundle is None else bundle.truncate(clock)
    parts: Dict[str, Any] = {}
    with trace.capture() as traced:
        result = C.evaluate_book(spec, bundle, parts=parts)
    return ConditionReplay(spec, bundle, dict(traced), parts, result)


# ---------------------------------------------------------------------------
# Notebook
# ---------------------------------------------------------------------------

SETUP = """\
# Replay setup: run from the repo root so the production modules import.
import os, sys
from pathlib import Path

_here = Path.cwd().resolve()
ROOT = next(p for p in (_here, *_here.parents) if (p / "CLAUDE.md").exists() and (p / "alpha_research").is_dir())
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

import inspect, json
import pandas as pd
from IPython.display import Markdown, display

from alpha_research.research_pack import StageStore, plots
from alpha_research.research_pack import iplots
import plotly.io as pio
pio.renderers.default = "plotly_mimetype+notebook"  # interactive in JupyterLab and in the exported HTML
from alpha_research.research_pack.condition_pack import (
    battery_of, condition_native, condition_run_dir, rule_text,
)
from alpha_research.signals import trace
from alpha_research.signals.condition import (
    book_backtests, book_bundle, book_result, book_weights, condition_checks,
    load_condition_spec,
)
from alpha_research.signals.registry import load_builtin, resolve_signal_fn

SPEC = "{spec}"
spec = load_condition_spec(SPEC)
store = StageStore(condition_run_dir(spec))
recorded = store.manifest()
CLOCK = recorded["research_clock"]
assert spec.spec_hash() == recorded["spec_hash"], "condition.yaml no longer matches the recorded run"
print(f"{{spec.condition_id}} · spec {{spec.spec_hash()[:12]}} · clock {{CLOCK}} · "
      f"fingerprint {{recorded['fingerprint']['id']}} · recorded by {{recorded['provenance']}}")
"""

DATA = """\
# The bundle the run saw: the book's ETFs (total-return index, open, close), the cash
# ETFs, the crisis benchmark, DTB3, and the conditioner's own inputs — cut at the clock.
bundle = book_bundle(spec, pd.Timestamp(CLOCK))
coverage = pd.DataFrame(
    {f"{kind}.{f}": {"first": frame.index.min().date(), "last": frame.index.max().date(),
                     "columns": frame.shape[1], "non-null": int(frame.notna().sum().sum())}
     for kind, fields in bundle.data.items() for f, frame in fields.items()}
).T
display(coverage)
for kind, fields in bundle.data.items():
    for f, frame in fields.items():
        print(store.check("01_data", f"{kind}.{f}", frame))
"""

COND_SRC = """\
# The conditioner X: each signal as it is in the library at this commit, then the rule
# that turns the combined forecast into a gate in [0, 1].
load_builtin()
for ref in spec.conditioner.signals:
    display(Markdown(f"**`{ref.signal}`** · params `{json.dumps(ref.params)}`"))
    print(inspect.getsource(resolve_signal_fn(ref.signal)))
display(Markdown(f"combine `{spec.conditioner.combine}` · {rule_text(spec)}"))
"""

WEIGHTS = """\
# The base book Y (the composite runner) and the same book with the gate applied: the gate
# scales the risky weights on each rebalance row and parks what it removes in the cash ETFs.
with trace.capture() as traced:
    books = book_weights(spec, bundle)
for name, value in traced.items():
    stage = "03_scores" if name.startswith("weights_") else "02_features"
    print(store.check(stage, name, value))
print(f"both books start {books['start'].date()} (first rebalance where book and gate are live)")
gate_live = books["gate"].loc[books["start"]:]
iplots.lines(gate_live, "Gate by instrument (1 = fully invested)")
"""

BACKTESTS = """\
# Both books on the review engine: decided at the close, filled at the next open, IBKR fees
# at design capital plus slippage, a cash leg at DTB3.
with trace.capture() as traced_bt:
    bt = book_backtests(spec, bundle, books)
for name, value in traced_bt.items():
    stage = "05_portfolio" if name.startswith("returns_") else "04_eval"
    print(store.check(stage, name, value))
iplots.books({k: r.daily_returns for k, r in bt["results"].items()})
"""

BATTERY = """\
# The pre-registered comparison: crisis months of the 60/40 benchmark, raw and at matched
# volatility (the riskier book de-levered into cash), plus the Sharpe-difference test.
result = book_result(spec, books, bt)
battery = battery_of(result)
print(store.check("04_eval", "battery", battery))
display(pd.DataFrame({"raw": {f"{b} {k}": v for b, s in battery["raw"].items() for k, v in s.items()},
                      "vol-matched": {f"{b} {k}": v for b, s in battery["vol_matched"].items() for k, v in s.items()}}))
cm = battery["crisis_months"]
display(pd.DataFrame(cm["worst_5"]).T)
print(f"{cm['n_months']} crisis months in {cm['n_episodes']} episodes · primary {battery['primary']}")
"""

NATIVE = """\
# Diagnostic (does not change the verdict): both books on the native event-driven engine at
# the first-live capital — whole shares, IBKR per-order fees and minimums, next-open fills,
# cash, and the no-trade band.
parts = {"books": books, "backtests": bt}
native = condition_native(spec, parts)
for b in ("ungated", "gated"):
    print(store.check("05b_native", f"native_returns_{b}", native[b]["returns"]))
print(store.check("05b_native", "native", {b: native[b]["summary"] for b in ("ungated", "gated")}))
display(pd.DataFrame({b: {"sharpe vectorized": native[b]["summary"]["vs_vectorized"]["sharpe_vectorized"],
                          "sharpe native": native[b]["summary"]["vs_vectorized"]["sharpe_native"],
                          "orders / yr": native[b]["summary"]["orders_per_year"],
                          "commission bps / yr": native[b]["summary"]["commission_bps_per_year"],
                          "mean cash weight": native[b]["summary"]["mean_cash_weight"]}
                      for b in ("ungated", "gated")}))
"""

VERDICT = """\
# The verdict from the conditional screen's two conditions. The BH-adjusted p comes from the
# signal ledger as it stood when the run was recorded (it depends on the whole family).
saved = store.get("06_verdict", "verdict")
checks = condition_checks(battery["primary"], saved["fdr"])
display(pd.DataFrame(checks).T)
verdict = "PASS" if all(c["passed"] for c in checks.values()) else "FAIL"
recorded_verdict = saved["verdict"] if saved["verdict"] != "PROVISIONAL" else verdict
assert verdict == recorded_verdict, f"replayed verdict {verdict} != recorded {saved['verdict']}"
print(f"✓ verdict {verdict} reproduced")
"""


def condition_notebook(spec_rel: str, spec: C.ConditionSpec, recorded: Dict[str, Any]):
    from nbformat.v4 import new_code_cell, new_markdown_cell

    from alpha_research.research_pack import notebook as nbk

    fp = recorded["fingerprint"]
    base = spec.base
    intro = (
        f"# Replay · {spec.condition_id}\n\n"
        f"**Ideas (X):** {', '.join(spec.idea_ids) or '—'} · **Y:** `{base.family}` book "
        f"({', '.join(base.universe)}) · **metric:** `{spec.primary_metric}` · "
        f"**n_trials:** {spec.n_trials}\n\n"
        f"> {spec.description.strip()}\n\n"
        f"Research clock **{recorded['research_clock']}** · fingerprint `{fp['id']}` · "
        f"spec `{spec.spec_hash()[:12]}` · code `{(fp.get('code_commit') or '')[:10]}`\n\n"
        "This notebook re-runs the recorded conditional screen with the production code and "
        "checks each step against its saved stage (✓ lines). It writes nothing and records no "
        "trial. The report (`report.md`, same folder) is built from the same stages."
    )
    cells = [
        new_markdown_cell(intro),
        new_code_cell(SETUP.format(spec=spec_rel)),
        new_markdown_cell("## 1 · Data"),
        new_code_cell(DATA),
        new_markdown_cell("## 2 · The conditioner and its gate"),
        new_code_cell(COND_SRC),
        new_markdown_cell("## 3 · Books: ungated and gated weights"),
        new_code_cell(WEIGHTS),
        new_markdown_cell("## 4 · Backtests"),
        new_code_cell(BACKTESTS),
        new_markdown_cell("## 5 · Crisis months and matched volatility"),
        new_code_cell(BATTERY),
        new_markdown_cell("## 5b · Native replay (diagnostic)"),
        new_code_cell(NATIVE),
        new_markdown_cell("## 6 · Verdict"),
        new_code_cell(VERDICT),
        new_markdown_cell(nbk.EXPLORE),
        new_code_cell(nbk.EXPLORE_START),
    ]
    return nbk.finish(
        cells,
        {
            "test_type": "conditional_screen",
            "signal_id": spec.condition_id,
            "spec_hash": spec.spec_hash(),
            "spec_path": spec_rel,
            "fingerprint": fp["id"],
        },
    )


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def _same_volatility(store: StageStore):
    """The two books above cash at 10% volatility a year, and the multiple of each (G276)."""
    return iplots.funded_at_same_volatility(
        {b: store.get("05_portfolio", f"returns_{b}") for b in BOOKS},
        store.get("01_data", "fred.value")["DTB3"],
    )


def condition_figures(store: StageStore) -> Dict[str, Any]:
    gate = store.get("02_features", "gate")
    w = store.get("03_scores", "weights_gated")
    start = w.dropna(how="all").index.min()
    rets = {b: store.get("05_portfolio", f"returns_{b}") for b in BOOKS}
    figs: Dict[str, Any] = {}
    for e in store.entries("02_features"):
        if e["name"] in ("gate",) or e["kind"] == "json":
            continue
        value = store.get("02_features", e["name"])
        frame = value.to_frame() if isinstance(value, pd.Series) else value
        if isinstance(frame.index, pd.DatetimeIndex):
            figs[f"feature_{e['name']}"] = plots.fig_lines(
                frame.loc[start:], f"Conditioner: {e['name']}"
            )
    figs["gate"] = plots.fig_lines(
        gate.loc[start:], "Gate by instrument (1 = fully invested)"
    )
    same, _ = _same_volatility(store)
    figs["books"] = plots.fig_books(same, iplots.SAME_BOOKS)
    figs["books_raw"] = plots.fig_books(rets)
    figs["drawdown"] = plots.fig_drawdowns(same, iplots.SAME_DRAWDOWN)
    figs["drawdown_raw"] = plots.fig_drawdowns(rets)
    battery = store.get("04_eval", "battery")
    figs["crisis"] = plots.fig_crisis(battery["crisis_months"]["worst_5"])
    native = {b: store.get("05b_native", f"native_returns_{b}") for b in BOOKS}
    figs["native"] = plots.fig_books(
        {
            **{f"{b} (review engine)": rets[b] for b in BOOKS},
            **{
                f"{b} (native ${store.get('05b_native', 'native')[b]['capital']:,.0f})": native[
                    b
                ]
                for b in BOOKS
            },
        },
        title="Review engine vs native replay (growth of $1)",
    )
    return figs


def _raw_lines(store: StageStore) -> List[str]:
    """DX93: the gated book against cash, beside a same-beta SPY hold (display only)."""
    try:
        from alpha_research.backtests.reporting.raw_sharpe import (
            cash_per_session,
            render_markdown,
        )

        gated = store.get("05_portfolio", "returns_gated")
        cash = cash_per_session(store.get("01_data", "fred.value")["DTB3"], gated.index)
        tr = store.get("01_data", "etf_bars.tr_index")
        return render_markdown(C.condition_raw_sharpe(gated, cash, tr))
    except Exception as exc:  # noqa: BLE001 — older packs may lack a frame
        return [
            f"_Raw Sharpe against cash (DX93) unavailable: {type(exc).__name__}: {exc}_",
            "",
        ]


def condition_report(
    spec: C.ConditionSpec, store: StageStore, *, spec_dir: Path
) -> Path:
    from alpha_research.research_pack.report import (
        FINGERPRINT_TAG,
        _f,
        _pct,
        _save_png,
        thesis_section,
    )

    rec = store.manifest()
    fp = rec["fingerprint"]
    b = store.get("04_eval", "battery")
    saved = store.get("06_verdict", "verdict")
    nat = store.get("05b_native", "native")
    base = spec.base
    cond = spec.conditioner

    assets = spec_dir / "report_assets"
    assets.mkdir(exist_ok=True)
    for old in assets.glob("*.png"):
        if not old.name.startswith("exploration_"):  # the addendum's own figures stay
            old.unlink()
    for stem, fig in condition_figures(store).items():
        _save_png(fig, assets / f"{stem}.png")
        plt.close(fig)

    p = b["primary"]
    checks = saved["checks"]
    cm = b["crisis_months"]
    prereg = (
        "preregistration.md" if (spec_dir / "preregistration.md").exists() else None
    )
    results = "results.md" if (spec_dir / "results.md").exists() else None
    links = "; ".join(
        x
        for x in (
            f"pre-registration: [`{prereg}`]({prereg})" if prereg else "",
            f"results write-up: [`{results}`]({results})" if results else "",
        )
        if x
    )
    metric_unit = "per crisis month" if p["metric"] == "crisis_month_mean" else "Sharpe"

    def row(label: str, key: str, fmt) -> str:
        return (
            f"| {label} | {fmt(b['raw']['ungated'][key])} | {fmt(b['raw']['gated'][key])} | "
            f"{fmt(b['vol_matched']['ungated'][key])} | {fmt(b['vol_matched']['gated'][key])} |"
        )

    lines = [
        FINGERPRINT_TAG.format(
            id=fp["id"], spec=spec.spec_hash()[:12], clock=rec["research_clock"]
        ),
        f"# {spec.condition_id} — conditional screen: **{saved['verdict']}**",
        "",
        *_raw_lines(store),
        f"Ideas (X) {', '.join(spec.idea_ids) or '—'} · family `{base.family}` · research clock "
        f"{rec['research_clock']} · recorded by `{rec['provenance']}` · fingerprint `{fp['id']}`",
        "",
        "Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same "
        "charts); spec: [`condition.yaml`](condition.yaml)"
        + (f"; {links}" if links else "")
        + ".",
        "",
        "## Question",
        "",
        spec.description.strip() or "—",
        "",
        "## Thesis",
        "",
        thesis_section(spec.thesis, spec_dir),
        "",
        "## Spec",
        "",
        "| | |",
        "|---|---|",
        f"| base Y | `{base.construct.get('method', '?')}` book on {', '.join(base.universe)}; cash {', '.join(base.cash_instruments) or '—'}; {base.rebalance} |",
        f"| conditioner X | {', '.join(f'`{r.signal}`' for r in cond.signals)} · combine `{cond.combine}` |",
        f"| gate rule | {rule_text(spec)} |",
        f"| primary metric | `{spec.primary_metric}` (crisis months = worst {spec.crisis_quantile:.0%} of "
        f"{', '.join(f'{t} {w:g}' for t, w in base.crisis_benchmark.items())} months) |",
        f"| costs | {b['cost_model']} |",
        f"| n_trials (declared) | {spec.n_trials} |",
        f"| window | {b['window'][0]} → {b['window'][1]} (books start {b['start_rule_date']}) |",
        f"| spec hash | `{spec.spec_hash()[:12]}` |",
        "",
        "## Verdict",
        "",
        "| condition | value | threshold | passed |",
        "|---|---|---|---|",
        f"| BH-adjusted p (family `{base.family}`) | {_f(checks['fdr']['value'])} | ≤ "
        f"{_f(checks['fdr']['threshold'])} | {_f(checks['fdr']['passed'])} |",
        f"| gated improves Y (primary delta > 0) | {_f(checks['improves']['value'], 4)} | > 0 | "
        f"{_f(checks['improves']['passed'])} |",
        "",
        "## Primary result",
        "",
        "| metric | gated − ungated | t | one-sided p | n |",
        "|---|---|---|---|---|",
        f"| `{p['metric']}` (vol-matched, {metric_unit}) | "
        f"{_pct(p['delta']) if p['metric'] == 'crisis_month_mean' else _f(p['delta'])} | "
        f"{_f(p['tstat'], 2)} | {_f(p['p_one_sided'])} | {p['n_obs']} |",
        "",
        f"Vol matching de-levered the **{b['vol_match']['de_levered'] or 'neither'}** book "
        f"(k = {_f(b['vol_match']['k'])}); mean gate {_f(b['gate']['mean'])}.",
        "",
        "## Books",
        "",
        "| | ungated (raw) | gated (raw) | ungated (vol-matched) | gated (vol-matched) |",
        "|---|---|---|---|---|",
        row("Sharpe", "sharpe", _f),
        row("CAGR", "cagr", _pct),
        row("volatility", "vol", _pct),
        row("max drawdown", "max_drawdown", _pct),
        "",
        *([RIVAL_EN, ""] if str(rec.get("written_at", "")) >= BOOKS_COUNT_FROM else []),
        f"Annual turnover: ungated {_f(b['turnover_annual']['ungated'], 2)}, gated "
        f"{_f(b['turnover_annual']['gated'], 2)}.",
        "",
        *[
            f"![feature_{e['name']}](report_assets/feature_{e['name']}.png)\n"
            for e in store.entries("02_features")
            if (assets / f"feature_{e['name']}.png").exists()
        ],
        "![gate](report_assets/gate.png)",
        "",
        *plots.same_volatility_block(
            {"books": "books", "drawdown": "drawdown"}, _same_volatility(store)[1]
        ),
        "## Crisis months",
        "",
        f"{cm['n_months']} months in {cm['n_episodes']} episodes. Mean return in them: ungated "
        f"{_pct(cm['mean_raw']['ungated'])} vs gated {_pct(cm['mean_raw']['gated'])} raw; "
        f"{_pct(cm['mean_vol_matched']['ungated'])} vs {_pct(cm['mean_vol_matched']['gated'])} "
        f"at matched vol (paired t {_f(cm['paired_t_vol_matched'], 2)}).",
        "",
        "| month | benchmark | ungated (vol-matched) | gated (vol-matched) |",
        "|---|---|---|---|",
        *[
            f"| {d} | {_pct(v['benchmark'])} | {_pct(v['ungated_vm'])} | {_pct(v['gated_vm'])} |"
            for d, v in cm["worst_5"].items()
        ],
        "",
        "![crisis months](report_assets/crisis.png)",
        "",
        "## Native replay (diagnostic, not part of the verdict)",
        "",
        "Both books on the native event-driven engine: whole shares, IBKR per-order fees and "
        "minimums, next-open fills, a cash leg, the no-trade band.",
        "",
        "| | ungated | gated |",
        "|---|---|---|",
        f"| capital | ${nat['ungated']['capital']:,.0f} | ${nat['gated']['capital']:,.0f} |",
        *[
            f"| {label} | {fmt(get(nat['ungated']))} | {fmt(get(nat['gated']))} |"
            for label, get, fmt in (
                (
                    "Sharpe, review engine (excess)",
                    lambda s: s.get("vs_vectorized", {}).get("sharpe_vectorized"),
                    _f,
                ),
                (
                    "Sharpe, native (excess)",
                    lambda s: s.get("vs_vectorized", {}).get("sharpe_native"),
                    _f,
                ),
                (
                    "tracking error vs review engine (monthly, ann.)",
                    lambda s: s.get("vs_vectorized", {}).get(
                        "tracking_error_annual_monthly"
                    ),
                    _pct,
                ),
                ("orders per year", lambda s: s["orders_per_year"], lambda x: _f(x, 1)),
                (
                    "commission, bps of NAV per year",
                    lambda s: s["commission_bps_per_year"],
                    lambda x: _f(x, 1),
                ),
                ("mean cash weight", lambda s: s["mean_cash_weight"], _pct),
                ("max drawdown (native)", lambda s: s["net"]["max_drawdown"], _pct),
            )
        ],
        "",
        "![native](report_assets/native.png)",
        "",
        "## Reproduce",
        "",
        "```bash",
        f"jupyter lab {spec_dir.as_posix() if not spec_dir.is_absolute() else _rel(spec_dir)}/notebook.ipynb",
        f"python -m alpha_research.research_pack check {_rel(spec_dir)}/condition.yaml",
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


def _rel(path: Path) -> str:
    from alpha_research.research_pack.report import manifest_rel

    return manifest_rel(path)


__all__ = [
    "BATTERY_KEYS",
    "ConditionReplay",
    "battery_of",
    "condition_native",
    "condition_notebook",
    "condition_report",
    "condition_run_dir",
    "condition_stage_items",
    "replay_condition",
    "rule_text",
    "write_condition_stages",
]
