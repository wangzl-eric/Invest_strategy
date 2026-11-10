"""One entry point for all research: an index in the repo and a local research browser.

    python -m alpha_research.research_pack index            # both
    python -m alpha_research.research_pack index --no-browser

(WP-2.8, DX14 follow-up, 2026-11-07: the owner asked for one place to see every test, its
intermediate steps and its final report.)

RF-TAXO-1 (2026-11-10): both views group the tests by **construction** (time series,
cross-sectional, relative value, overlay, event, allocation — ``alpha_research.signals.taxonomy``)
with tested / passed / failed counts per group, and add a construction x asset coverage table
(tests, and in brackets the IDEAS cards there) so under-explored kinds are visible.

* ``alpha_research/research/RESEARCH_INDEX.md`` (committed): every recorded test — quick
  screens, conditional screens, formal-review runs, and the legacy runs that cannot be
  replayed — with verdict, primary statistic, the native replay, re-runs and forks, linked
  to its report and replay notebook. Readable on GitHub.
* ``data/research_browser/`` (local, git-ignored, built from the saved stages): an overview
  page and one page per test with the report, the executed replay notebook, and a **stage
  explorer** — every intermediate from ``01_data`` to ``06_verdict`` with its shape, dates,
  a preview chart and its last rows; JSON stages expand in place. Serve it with
  ``python -m http.server --directory data 8765`` and open
  ``http://localhost:8765/research_browser/index.html``.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from alpha_research.research_pack.stages import StageStore
from alpha_research.signals import taxonomy as tx
from core.paths import repo_root, shared_path

RESEARCH = Path("alpha_research/research")
# JupyterLab started by `make lab` serves the repo root on this port; links open a pack's
# notebook there, live and editable (the save hook keeps its report in step).
LAB_URL = os.environ.get("RESEARCH_LAB_URL", "http://localhost:8888/lab/tree/")
QUICK_LINKS = (
    ("🧭 Notion hub", "https://app.notion.com/p/40004b45ecf38194bb98f74957bc80a7"),
    ("🧪 Experiments", "https://app.notion.com/p/5e21856bcef74d59911b19597e3e54b7"),
    (
        "📚 Research index (GitHub)",
        "https://github.com/wangzl-eric/Invest_strategy/blob/main/alpha_research/research/RESEARCH_INDEX.md",
    ),
)
INDEX_MD = RESEARCH / "RESEARCH_INDEX.md"
KINDS = {
    "quick_screen": "Quick screens",
    "conditional_screen": "Conditional screens (gates)",
    "formal_review": "Formal reviews",
}
KIND_SHORT = {
    "quick_screen": "screen",
    "conditional_screen": "condition",
    "formal_review": "review",
}
UNTAGGED = "untagged"


@dataclass
class Test:
    kind: str
    key: str  # unique, file-safe
    title: str
    spec_rel: str  # repo-relative spec (or snapshot) path
    pack_rel: Optional[str]  # repo-relative folder with report.md + notebook.ipynb
    verdict: str
    stat: str  # one line: the primary statistic
    clock: str = ""
    ideas: List[str] = field(default_factory=list)
    family: str = ""
    fingerprint: str = ""
    provenance: str = ""
    native: str = ""  # one line, if a native replay exists
    reruns: List[Dict[str, Any]] = field(default_factory=list)
    forks: List[Dict[str, Any]] = field(default_factory=list)
    store: Optional[StageStore] = None
    note: str = ""
    # RF-TAXO-1: the spec's taxonomy block (descriptive; "" when the spec has none)
    construction: str = ""
    style: str = ""
    asset: str = ""

    def tag(self, tax: Any) -> "Test":
        if tax is not None:
            self.construction, self.style, self.asset = (
                tax.construction,
                tax.style,
                tax.asset,
            )
        return self


def _f(x: Any, nd: int = 3) -> str:
    return "—" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def _forks() -> List[Dict[str, Any]]:
    out = []
    for f in sorted((repo_root() / RESEARCH / "forks").glob("*/fork.json")):
        d = json.loads(f.read_text())
        d["path"] = f.parent.relative_to(repo_root()).as_posix()
        out.append(d)
    return out


def _reruns(store: StageStore) -> List[Dict[str, Any]]:
    from alpha_research.research_pack.rerun import reruns

    return reruns(store)


def _native_line(nat: Dict[str, Any]) -> str:
    parts = []
    for book, s in nat.items():
        sh = (s.get("excess") or {}).get("sharpe")
        if sh is None:
            sh = (s.get("vs_vectorized") or {}).get("sharpe_native")
        parts.append(f"{book} {_f(sh, 2)}")
    cap = next(iter(nat.values())).get("capital")
    return f"Sharpe at ${cap:,.0f}: " + ", ".join(parts)


def _screens(forks) -> List[Test]:
    from alpha_research.signals.spec import load_signal_manifest
    from alpha_research.signals.store import run_dir

    out = []
    for spec in sorted((repo_root() / RESEARCH / "signals").glob("*/signal.yaml")):
        m = load_signal_manifest(spec)
        store = StageStore(run_dir(m))
        if not (store.dir / "manifest.json").exists():
            continue
        rec, b, v = (
            store.manifest(),
            store.get("04_eval", "battery"),
            store.get("06_verdict", "verdict"),
        )
        p = b["primary"]
        stat = (
            f"IC {_f(p.get('mean'))} (NW t {_f(p.get('tstat'), 2)}), BH p "
            f"{_f((v.get('fdr') or {}).get('bh_adjusted_p'))}"
        )
        if not v["checks"]["baselines"]["passed"]:
            stat += (
                f"; loses to {', '.join(v['checks']['baselines'].get('failed') or [])}"
            )
        t = Test(
            "quick_screen",
            f"screen__{m.signal_id}",
            m.signal_id,
            spec.relative_to(repo_root()).as_posix(),
            spec.parent.relative_to(repo_root()).as_posix(),
            v["verdict"],
            stat,
            rec["research_clock"],
            list(m.idea_ids),
            m.family,
            rec["fingerprint"]["id"],
            rec["provenance"],
            store=store,
        ).tag(m.taxonomy)
        if store.entries("05b_native"):
            t.native = _native_line(store.get("05b_native", "native"))
        t.reruns = _reruns(store)
        t.forks = [f for f in forks if f.get("test") == m.signal_id]
        out.append(t)
    return out


def _conditions(forks) -> List[Test]:
    from alpha_research.research_pack.condition_pack import condition_run_dir
    from alpha_research.signals.condition import load_condition_spec

    out = []
    for spec in sorted(
        (repo_root() / RESEARCH / "conditions").glob("*/condition.yaml")
    ):
        c = load_condition_spec(spec)
        store = StageStore(condition_run_dir(c))
        if not (store.dir / "manifest.json").exists():
            continue
        rec, b, v = (
            store.manifest(),
            store.get("04_eval", "battery"),
            store.get("06_verdict", "verdict"),
        )
        p = b["primary"]
        delta = (
            f"{p['delta'] * 100:.2f}% per crisis month"
            if p["metric"] == "crisis_month_mean" and p.get("delta") is not None
            else f"Sharpe {_f(p.get('delta'))}"
        )
        t = Test(
            "conditional_screen",
            f"condition__{c.condition_id}",
            c.condition_id,
            spec.relative_to(repo_root()).as_posix(),
            spec.parent.relative_to(repo_root()).as_posix(),
            v["verdict"],
            f"gated − ungated {delta} (t {_f(p.get('tstat'), 2)}), BH p "
            f"{_f((v.get('fdr') or {}).get('bh_adjusted_p'))}",
            rec["research_clock"],
            list(c.idea_ids),
            c.family,
            rec["fingerprint"]["id"],
            rec["provenance"],
            store=store,
        ).tag(c.taxonomy)
        if store.entries("05b_native"):
            t.native = _native_line(store.get("05b_native", "native"))
        t.reruns = _reruns(store)
        t.forks = [f for f in forks if f.get("test") == c.condition_id]
        out.append(t)
    return out


def _reviews(forks) -> List[Test]:
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.research_pack.review_pack import (
        legacy_runs,
        pack_dir,
        recorded_runs,
        review_run_dir,
    )

    out = []
    for manifest in sorted((repo_root() / RESEARCH / "pool").glob("*/manifest.yaml")):
        loaded = load_manifest(manifest)
        sid, tax = loaded.strategy_id, loaded.taxonomy
        for run in recorded_runs(sid):
            store = StageStore(review_run_dir(run))
            pdir = pack_dir(sid, run)
            if not (store.dir / "manifest.json").exists():
                continue
            rec, b, v = (
                store.manifest(),
                store.get("04_eval", "battery"),
                store.get("06_verdict", "verdict"),
            )
            rep = store.get("05b_native", "replay")
            caps = rep["capitals"]
            design = caps.get(f"{float(rep['design_capital']):.0f}", {})
            t = Test(
                "formal_review",
                f"review__{sid}__{run}",
                f"{sid} · run {run}",
                (pdir / "manifest_snapshot.yaml").relative_to(repo_root()).as_posix(),
                pdir.relative_to(repo_root()).as_posix()
                if (pdir / "report.md").exists()
                else None,
                v["verdict"],
                f"native Sharpe {_f(design.get('sharpe_ratio'))}, max DD "
                f"{_f(design.get('max_drawdown'))}; DSR {_f(b.get('dsr'))}; gates alone {v['gate_verdict']}",
                rec["research_clock"],
                family=sid,
                fingerprint=rec["fingerprint"]["id"],
                provenance=rec["provenance"],
                store=store,
            ).tag(tax)
            t.native = ", ".join(
                f"${float(c):,.0f}: Sharpe {_f(x.get('sharpe_ratio'), 2)}"
                for c, x in caps.items()
            )
            t.forks = [f for f in forks if f.get("test") == f"{sid}@{run}"]
            out.append(t)
        for run in legacy_runs(sid):
            vfile = review_run_dir(run) / "verdict.md"
            head = vfile.read_text().splitlines()[0] if vfile.exists() else ""
            verdict = head.rsplit("—", 1)[-1].strip() if "—" in head else "?"
            out.append(
                Test(
                    "formal_review",
                    f"review__{sid}__{run}",
                    f"{sid} · run {run}",
                    manifest.relative_to(repo_root()).as_posix(),
                    None,
                    verdict,
                    "legacy run (before the native replay): not replayable",
                    family=sid,
                    note="legacy",
                ).tag(tax)
            )
    return out


def collect() -> List[Test]:
    forks = _forks()
    return _screens(forks) + _conditions(forks) + _reviews(forks)


def groups(tests: List[Test]) -> List[tuple]:
    """``(construction, label, tests)`` in taxonomy order; untagged specs last."""
    order = list(tx.CONSTRUCTIONS) + [UNTAGGED]
    out = []
    for con in order:
        sel = [t for t in tests if (t.construction or UNTAGGED) == con]
        if sel:
            out.append((con, tx.LABELS.get(con, "Untagged (no taxonomy block)"), sel))
    return out


def counts(tests: List[Test]) -> Dict[str, Dict[str, int]]:
    return tx.group_counts((t.construction or UNTAGGED, t.verdict) for t in tests)


def coverage(tests: List[Test], cards: Optional[List[Any]] = None) -> Dict:
    """construction x asset -> (tests, IDEAS cards). Cards: alpha / conditioner / risk."""
    if cards is None:
        try:
            cards = tx.ideas_cards()
        except Exception:  # noqa: BLE001 — the index still renders without the pool
            cards = []
    return tx.coverage(
        [(t.construction, t.asset) for t in tests if t.construction],
        [(a.card.construction, a.card.asset) for a in cards],
    )


def _count_line(c: Dict[str, int]) -> str:
    return f"{c['tested']} tested · {c['passed']} passed · {c['failed']} failed" + (
        f" · {c['other']} other" if c["other"] else ""
    )


# ---------------------------------------------------------------------------
# RESEARCH_INDEX.md
# ---------------------------------------------------------------------------


def _md_cell(s: str) -> str:
    return s.replace("|", "\\|")


def _slug(heading: str) -> str:
    """GitHub's anchor for a markdown heading."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")


def write_markdown(tests: List[Test]) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [
        "# Research index",
        "",
        f"*Generated {stamp} by `python -m alpha_research.research_pack index` — do not edit by hand.*",
        "",
        "Every recorded test, newest packs included. Each row links to its **report** (spec, verdict, "
        "numbers, charts) and its **replay notebook** (the pipeline step by step, each step checked "
        "against the saved stage). The intermediate stages themselves live beside each run "
        "(local); browse them with the research browser: `python -m alpha_research.research_pack index` "
        "then `python -m http.server --directory data 8765` → `http://localhost:8765/research_browser/`.",
        "",
        f"**{len(tests)} tests:** "
        + ", ".join(
            f"{sum(t.kind == k for t in tests)} {label.lower()}"
            for k, label in KINDS.items()
        )
        + ".",
        "",
    ]
    per = counts(tests)
    lines += [
        "Grouped by **construction** — how the position is built (RF-TAXO-1; definitions in "
        "[strategy_pool_workflow.md](../../docs/guides/strategy_pool_workflow.md#strategy-taxonomy-rf-taxo-1)). "
        "*Passed* = verdict PASS; *failed* = FAIL / KILL; *other* = REVISE, FORCED, NON_TRADABLE, "
        "PROVISIONAL. The axes are descriptive: trials and BH passes still count per `family`.",
        "",
        "| construction | tested | passed | failed | other |",
        "|---|---:|---:|---:|---:|",
    ]
    for con, label, _sel in groups(tests):
        c = per[con]
        lines.append(
            f"| [{label}](#{_slug(label)}) | {c['tested']} | {c['passed']} | {c['failed']} | {c['other']} |"
        )
    lines += [
        "",
        "## Coverage: construction × asset",
        "",
        "Recorded tests per cell, and in brackets the IDEAS cards (role alpha / conditioner / risk) "
        "built that way; `·` = neither. Empty columns and rows are the under-explored kinds.",
        "",
        *tx.coverage_markdown(coverage(tests)),
        "",
    ]
    for con, label, rows in groups(tests):
        lines += [
            f"## {label}",
            "",
            f"*{_count_line(per[con])}.*",
            "",
            "| test | type | style · asset | ideas | verdict | primary result | native replay | clock | pack |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for t in rows:
            pack = (
                f"[report]({Path(t.pack_rel).relative_to(RESEARCH).as_posix()}/report.md) · "
                f"[notebook]({Path(t.pack_rel).relative_to(RESEARCH).as_posix()}/notebook.ipynb)"
                if t.pack_rel
                else "—"
            )
            extra = []
            if t.reruns:
                extra.append(
                    "re-runs: "
                    + ", ".join(
                        f"v{r['version']} {r['verdict_rerun']} ({r['status']})"
                        for r in t.reruns
                    )
                )
            if t.forks:
                extra.append("forks: " + ", ".join(f["idea"] for f in t.forks))
            stat = t.stat + (f" · {'; '.join(extra)}" if extra else "")
            axes = f"{t.style} · {t.asset}" if t.style else "—"
            lines.append(
                f"| `{t.title}` | {KIND_SHORT[t.kind]} | {axes} | {', '.join(t.ideas) or '—'} | "
                f"**{t.verdict}** | {_md_cell(stat)} | "
                f"{_md_cell(t.native) or '—'} | {t.clock or '—'} | {pack} |"
            )
        lines.append("")
    out = repo_root() / INDEX_MD
    out.write_text("\n".join(lines))
    return out


# ---------------------------------------------------------------------------
# The local research browser
# ---------------------------------------------------------------------------

CSS = """
:root { --bg:#fbfbfa; --fg:#1d1d1f; --mute:#6b6b70; --line:#e4e4e7; --card:#fff; --accent:#2f5d8a;
        --pass:#2e7d32; --fail:#b3261e; --other:#8a6d00; }
@media (prefers-color-scheme: dark) { :root { --bg:#141416; --fg:#ececee; --mute:#9a9aa2; --line:#2a2a2e;
        --card:#1c1c1f; --accent:#7aa7d6; --pass:#7bc47f; --fail:#f08a80; --other:#e0c060; } }
* { box-sizing: border-box; }
body { margin:0; font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background:var(--bg); color:var(--fg); }
a { color: var(--accent); text-decoration: none; } a:hover { text-decoration: underline; }
.wrap { display:flex; min-height:100vh; }
nav { width: 280px; flex: none; border-right:1px solid var(--line); padding:16px; position:sticky; top:0; height:100vh; overflow:auto; background:var(--card); }
nav h2 { font-size:12px; text-transform:uppercase; letter-spacing:.05em; color:var(--mute); margin:18px 0 6px; }
nav h2 .m { text-transform:none; letter-spacing:0; font-weight:400; }
nav a { display:block; padding:3px 6px; border-radius:6px; font-size:13px; }
nav a.cur { background: var(--line); }
main { flex:1; padding: 24px 32px; max-width: 1200px; min-width: 0; }
h1 { font-size: 22px; margin: 0 0 4px; } .sub { color: var(--mute); margin-bottom: 16px; }
.badge { display:inline-block; padding:1px 8px; border-radius:999px; font-size:12px; font-weight:600; border:1px solid currentColor; }
.PASS { color: var(--pass); } .FAIL, .KILL { color: var(--fail); } .other { color: var(--other); }
table { border-collapse: collapse; width: 100%; margin: 8px 0 16px; font-size: 13px; }
th, td { border-bottom: 1px solid var(--line); padding: 6px 8px; text-align: left; vertical-align: top; }
th { color: var(--mute); font-weight: 600; }
.tabs { display:flex; gap:4px; border-bottom:1px solid var(--line); margin: 16px 0; }
.tabs button { background:none; border:none; padding:8px 12px; color:var(--mute); cursor:pointer; font-size:14px; border-bottom:2px solid transparent; }
.tabs button.on { color: var(--fg); border-bottom-color: var(--accent); }
.pane { display:none; } .pane.on { display:block; }
.report img { max-width: 100%; } .report table { width:auto; }
.plot { width: 100%; min-height: 300px; margin: 8px 0; background: #fff; border-radius: 8px; }
iframe { width:100%; height: 80vh; border:1px solid var(--line); border-radius: 8px; background:#fff; }
details { border:1px solid var(--line); border-radius:8px; margin:8px 0; background:var(--card); }
summary { cursor:pointer; padding:8px 12px; } summary .m { color:var(--mute); font-size:12px; margin-left:8px; }
details .body { padding: 0 12px 12px; overflow-x: auto; } details img { max-width: 100%; }
pre { white-space: pre-wrap; font-size: 12px; background: var(--bg); padding: 8px; border-radius: 6px; max-height: 420px; overflow:auto; }
.lab { display:inline-block; padding:6px 12px; border-radius:8px; background:var(--accent); color:#fff; font-weight:600; margin: 4px 8px 4px 0; }
.lab:hover { text-decoration:none; opacity:.9; } .lab.small { padding:1px 8px; font-size:12px; font-weight:500; }
.hint { color: var(--mute); font-size: 12px; }
.quick { display:flex; flex-wrap:wrap; gap:4px; margin-bottom: 12px; }
.stage { margin-top: 18px; } .stage h3 { font-size: 15px; margin: 0 0 4px; }
@media (max-width: 760px) { .wrap { display:block; } nav { width:auto; height:auto; position:static; } main { padding:16px; } }
"""

STAGE_HELP = {
    "01_data": "the data the test saw, cut at the research clock",
    "02_features": "intermediates the signal or conditioner recorded on the way",
    "03_scores": "the signal's scores, or the books' target weights",
    "04_eval": "labels, daily IC, the evaluation battery",
    "05_portfolio": "the books' returns (fast engine)",
    "05b_native": "the books on the native event-driven engine",
    "06_verdict": "the verdict and its conditions, as recorded",
}


def _lab(rel: str, label: str, cls: str = "lab") -> str:
    """A link that opens a repo notebook in the running JupyterLab (`make lab`)."""
    from urllib.parse import quote

    return f'<a class="{cls}" href="{LAB_URL}{quote(rel)}" target="_blank" rel="noopener">{label}</a>'


def _badge(v: str) -> str:
    cls = v if v in ("PASS", "FAIL", "KILL") else "other"
    return f'<span class="badge {cls}">{html.escape(v)}</span>'


def _page(title: str, nav: str, body: str, depth: int) -> str:
    up = "../" * depth
    return f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(title)}</title>
<link rel="stylesheet" href="{up}style.css"><script src="{up}plotly.min.js"></script></head><body><div class="wrap"><nav>
<a href="{up}index.html"><strong>Research browser</strong></a>{nav}</nav><main>{body}</main></div>
<script>
document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => {{
  document.querySelectorAll('.tabs button').forEach(x => x.classList.toggle('on', x === b));
  document.querySelectorAll('.pane').forEach(p => p.classList.toggle('on', p.id === b.dataset.p));
}});
// interactive charts load when they come into view (a closed stage or a hidden tab waits)
const io = new IntersectionObserver(es => es.forEach(e => {{
  if (!e.isIntersecting) return;
  const el = e.target; io.unobserve(el);
  fetch(el.dataset.src).then(r => r.json()).then(f => Plotly.newPlot(el, f.data, f.layout,
    {{responsive: true, displaylogo: false}}));
}}));
document.querySelectorAll('.plot[data-src]').forEach(el => io.observe(el));
</script></body></html>"""


def _nav(tests: List[Test], cur: Optional[str], depth: int) -> str:
    """Tests grouped by construction (RF-TAXO-1), with tested / passed / failed per group."""
    up = "../" * depth
    per = counts(tests)
    out = []
    for con, label, sel in groups(tests):
        c = per[con]
        out.append(
            f"<h2>{html.escape(label)} · {c['tested']} "
            f'<span class="m">({c["passed"]}✓ {c["failed"]}✗)</span></h2>'
        )
        for t in sel:
            cls = ' class="cur"' if t.key == cur else ""
            out.append(
                f'<a{cls} href="{up}tests/{t.key}.html">{_badge(t.verdict)} {html.escape(t.title)}</a>'
            )
    return "".join(out)


def _preview(value: Any, out: Path, title: str) -> Optional[str]:
    """An interactive preview of one stage, written as plotly JSON (loaded on demand)."""
    from alpha_research.research_pack import iplots

    frame = value.to_frame() if isinstance(value, pd.Series) else value
    if (
        isinstance(frame, pd.DataFrame)
        and isinstance(frame.index, pd.DatetimeIndex)
        and len(frame) > 3000
    ):
        frame = frame.resample("W-FRI").last()
        title += " (weekly points; the notebook has every day)"
    fig = iplots.preview(frame, title)
    if fig is None:
        return None
    out.write_text(fig.to_json())
    return out.name


def _plot(src: str) -> str:
    return f'<div class="plot" data-src="{src}"></div>'


def _stage_html(t: Test, assets: Path, rel: str) -> str:
    store = t.store
    rec = store.manifest()
    parts = [
        f'<p class="sub">Fingerprint <code>{rec["fingerprint"]["id"]}</code> · recorded by '
        f'<code>{html.escape(rec["provenance"])}</code> · {len(rec["entries"])} saved stages. '
        "These are the receipts of the recorded run; the notebook replays and checks each one.</p>"
    ]
    for stage, help_ in STAGE_HELP.items():
        entries = [e for e in rec["entries"] if e["stage"] == stage]
        if not entries:
            continue
        parts.append(
            f'<div class="stage"><h3>{stage}</h3><div class="sub">{help_}</div>'
        )
        for e in entries:
            meta = e["kind"]
            if e.get("shape"):
                meta += f" · {e['shape'][0]:,} × {e['shape'][1]}"
            if e.get("first"):
                meta += f" · {e['first']} → {e.get('last')}"
            value = store.get(stage, e["name"])
            inner = ""
            if e["kind"] == "json":
                txt = json.dumps(value, indent=2, default=str)
                if len(txt) > 20000:
                    txt = txt[:20000] + "\n… (truncated)"
                inner = f"<pre>{html.escape(txt)}</pre>"
            else:
                name = (
                    re.sub(r"[^A-Za-z0-9_.-]", "_", f"{stage}__{e['name']}") + ".json"
                )
                img = _preview(value, assets / name, e["name"])
                if img:
                    inner += _plot(f"{rel}/{img}")
                frame = value.to_frame() if isinstance(value, pd.Series) else value
                tail = frame.dropna(how="all").tail(5)
                if tail.shape[1] > 12:
                    tail = tail.iloc[:, :12]
                inner += tail.to_html(float_format=lambda x: f"{x:.4g}", border=0)
            parts.append(
                f'<details><summary><strong>{html.escape(e["name"])}</strong>'
                f'<span class="m">{html.escape(meta)}</span></summary><div class="body">{inner}</div></details>'
            )
        parts.append("</div>")
    return "".join(parts)


def _report_html(t: Test, assets: Path, rel: str) -> str:
    import mistune

    if not t.pack_rel:
        return "<p>No report.</p>"
    src = repo_root() / t.pack_rel
    report = src / "report.md"
    if not report.exists():
        return "<p>No report.md yet: run <code>research_pack build</code>.</p>"
    if (src / "report_assets").exists():
        shutil.copytree(
            src / "report_assets", assets / "report_assets", dirs_exist_ok=True
        )
    text = report.read_text().replace("](report_assets/", f"]({rel}/report_assets/")
    # files beside the report (notebook, spec, pre-registration) open in JupyterLab
    from urllib.parse import quote

    text = re.sub(
        r"\]\((?!https?:|#|\.\./|/)([^)\s]+)\)",
        lambda m: (
            m.group(0)
            if m.group(1).startswith(f"{rel}/")
            else f"]({LAB_URL}{quote(t.pack_rel + '/' + m.group(1))})"
        ),
        text,
    )
    body = mistune.html(text)
    # every chart the stages can redraw becomes interactive (same data as the PNG)
    if t.store is not None:
        from alpha_research.research_pack import iplots

        try:
            figs = iplots.figures_from(t.kind, t.store)
        except (
            Exception
        ):  # noqa: BLE001 — a chart that cannot be redrawn stays a picture
            figs = {}
        (assets / "figs").mkdir(exist_ok=True)
        for stem, fig in figs.items():
            (assets / "figs" / f"{stem}.json").write_text(fig.to_json())
        body = re.sub(
            r'<img src="' + re.escape(f"{rel}/report_assets/") + r'([^"]+)\.png"[^>]*>',
            lambda m: _plot(f"{rel}/figs/{m.group(1)}.json")
            if m.group(1) in figs
            else m.group(0),
            body,
        )
    out = [f'<div class="report">{body}</div>']
    for v in sorted(src.glob("report.v*.md")):
        out.append(
            f"<h2>{v.name}</h2><div class='report'>{mistune.html(v.read_text())}</div>"
        )
    return "".join(out)


def _failtest_html(t: Test) -> str:
    """The thesis fail test (DX16), when one has been run for this test."""
    import mistune

    path = repo_root() / t.pack_rel / "failtest.md" if t.pack_rel else None
    if path is None or not path.exists():
        return ""
    return f'<div class="report">{mistune.html(path.read_text())}</div>'


def _test_page(t: Test, tests: List[Test], root: Path) -> None:
    assets = root / "assets" / t.key
    if assets.exists():
        shutil.rmtree(assets)
    assets.mkdir(parents=True)
    rel = f"../assets/{t.key}"
    head = (
        f"<h1>{html.escape(t.title)} {_badge(t.verdict)}</h1>"
        f'<div class="sub">{KINDS[t.kind]} · ideas {", ".join(t.ideas) or "—"} · family '
        f"<code>{html.escape(t.family)}</code> · clock {t.clock or '—'}</div>"
        f'<div class="sub">construction <code>{html.escape(t.construction or "—")}</code> · '
        f'style <code>{html.escape(t.style or "—")}</code> · '
        f'asset <code>{html.escape(t.asset or "—")}</code></div>'
        f"<table><tr><th>primary result</th><td>{html.escape(t.stat)}</td></tr>"
        f"<tr><th>native replay</th><td>{html.escape(t.native) or '—'}</td></tr>"
        + (
            "<tr><th>re-runs</th><td>"
            + "; ".join(
                f"v{r['version']}: {r['verdict_recorded']} → {r['verdict_rerun']} ({r['status']})"
                for r in t.reruns
            )
            + "</td></tr>"
            if t.reruns
            else ""
        )
        + (
            "<tr><th>forks</th><td>"
            + "; ".join(
                f"{f['idea']} from <code>{html.escape(f['stage'])}</code>"
                for f in t.forks
            )
            + "</td></tr>"
            if t.forks
            else ""
        )
        + f"<tr><th>spec</th><td><code>{html.escape(t.spec_rel)}</code></td></tr></table>"
    )
    if t.pack_rel:
        nb_rel = f"{t.pack_rel}/notebook.ipynb"
        head += (
            "<div>"
            + _lab(nb_rel, "▶ Open the notebook in JupyterLab")
            + "".join(
                _lab(
                    f"{f['path']}/notebook.ipynb",
                    f"fork {html.escape(f['idea'])} ↗",
                    "lab small",
                )
                for f in t.forks
            )
            + f'<div class="hint">Needs <code>make research</code> (or <code>make lab</code>) running (port 8888; the first visit asks '
            f"for the token it prints). Or: <code>jupyter lab {html.escape(nb_rel)}</code>. Cells you tag "
            "<code>report</code> in the Exploration section reach this report on save.</div></div>"
        )
    if t.note == "legacy":
        body = head + (
            "<p>This run predates the native replay and cannot be replayed by today's pipeline; "
            "it has no saved stages. See its re-test under the same strategy, if any.</p>"
        )
    else:
        nb_html = t.store.run_dir / "notebook.html"
        data_root = shared_path("data")
        try:
            nb_src = "../../" + nb_html.relative_to(data_root).as_posix()
        except ValueError:
            nb_src = None
        notebook = (
            f'<iframe src="{nb_src}" loading="lazy"></iframe>'
            if nb_src and nb_html.exists()
            else "<p>No executed notebook: run <code>research_pack build</code>.</p>"
        )
        failtest = _failtest_html(t)
        body = (
            head
            + '<div class="tabs"><button class="on" data-p="report">Report</button>'
            + ('<button data-p="failtest">Fail test</button>' if failtest else "")
            + '<button data-p="stages">Intermediate stages</button>'
            '<button data-p="notebook">Replay notebook</button></div>'
            f'<div class="pane on" id="report">{_report_html(t, assets, rel)}</div>'
            + (f'<div class="pane" id="failtest">{failtest}</div>' if failtest else "")
            + f'<div class="pane" id="stages">{_stage_html(t, assets, rel)}</div>'
            f'<div class="pane" id="notebook">{notebook}</div>'
        )
    (root / "tests" / f"{t.key}.html").write_text(
        _page(t.title, _nav(tests, t.key, 1), body, 1)
    )


def _coverage_html(cov: Dict) -> str:
    """The construction x asset coverage table: tests (IDEAS cards); empty cells muted."""
    head = "".join(f"<th>{a}</th>" for a in tx.ASSETS)
    out = [
        "<h2>Coverage: construction × asset</h2>"
        '<p class="hint">Recorded tests per cell, and in brackets the IDEAS cards (role alpha / '
        "conditioner / risk) built that way. Empty rows and columns are the under-explored kinds.</p>"
        f"<table><tr><th>construction</th>{head}<th>tests</th></tr>"
    ]
    for con in tx.CONSTRUCTIONS:
        cells, total = [], 0
        for a in tx.ASSETS:
            n, k = cov.get((con, a), (0, 0))
            total += n
            cells.append(
                '<td class="hint">·</td>'
                if not (n or k)
                else f"<td><strong>{n}</strong> ({k})</td>"
            )
        out.append(
            f"<tr><td>{con}</td>{''.join(cells)}<td><strong>{total}</strong></td></tr>"
        )
    out.append("</table>")
    return "".join(out)


def write_browser(tests: List[Test]) -> Path:
    root = shared_path("data", "research_browser")
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "style.css").write_text(CSS)
    import plotly

    shutil.copyfile(
        Path(plotly.__file__).parent / "package_data" / "plotly.min.js",
        root / "plotly.min.js",
    )
    for t in tests:
        _test_page(t, tests, root)
    per = counts(tests)
    rows = [
        "<h2>By construction</h2><table><tr><th>construction</th><th>tested</th><th>passed</th>"
        "<th>failed</th><th>other</th></tr>"
    ]
    for con, label, _sel in groups(tests):
        c = per[con]
        rows.append(
            f'<tr><td><a href="#c-{con}">{html.escape(label)}</a></td><td>{c["tested"]}</td>'
            f'<td class="PASS">{c["passed"]}</td><td class="FAIL">{c["failed"]}</td>'
            f"<td>{c['other']}</td></tr>"
        )
    rows.append("</table>")
    rows.append(_coverage_html(coverage(tests)))
    for con, label, sel in groups(tests):
        rows.append(
            f'<h2 id="c-{con}">{html.escape(label)} ({_count_line(per[con])})</h2><table><tr>'
            "<th>test</th><th>type</th><th>style · asset</th><th>verdict</th><th>ideas</th>"
            "<th>primary result</th><th>native replay</th><th>clock</th><th>notebook</th></tr>"
        )
        for t in sel:
            rows.append(
                f'<tr><td><a href="tests/{t.key}.html">{html.escape(t.title)}</a></td>'
                f"<td>{KIND_SHORT[t.kind]}</td>"
                f"<td>{html.escape(f'{t.style} · {t.asset}' if t.style else '—')}</td>"
                f"<td>{_badge(t.verdict)}</td><td>{', '.join(t.ideas) or '—'}</td>"
                f"<td>{html.escape(t.stat)}</td><td>{html.escape(t.native) or '—'}</td><td>{t.clock or '—'}</td>"
                + (
                    f"<td>{_lab(t.pack_rel + '/notebook.ipynb', 'open ↗', 'lab small')}</td>"
                    if t.pack_rel
                    else "<td>—</td>"
                )
                + "</tr>"
            )
        rows.append("</table>")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    quick = (
        '<div class="quick">'
        + _lab("", "📓 JupyterLab", "lab small").replace(
            f'href="{LAB_URL}"', f'href="{LAB_URL.rsplit("/tree/", 1)[0]}"'
        )
        + "".join(
            f'<a class="lab small" href="{url}" target="_blank" rel="noopener">{label}</a>'
            for label, url in QUICK_LINKS
        )
        + "</div>"
    )
    body = (
        quick + "<h1>Research browser</h1>"
        f'<div class="sub">{len(tests)} tests · built {stamp} from the saved stages · '
        "each test: report, intermediate stages, replay notebook</div>"
        '<p class="hint">Start everything with <code>make research</code> (this browser on :8765 and '
        "JupyterLab on :8888 with the research-pack save hook); the <em>open ↗</em> links then open each "
        "test's replay notebook, live and editable.</p>" + "".join(rows)
    )
    (root / "index.html").write_text(
        _page("Research browser", _nav(tests, None, 0), body, 0)
    )
    return root / "index.html"


def build_index(*, browser: bool = True) -> Dict[str, Any]:
    tests = collect()
    md = write_markdown(tests)
    out: Dict[str, Any] = {
        "tests": len(tests),
        "index": md.relative_to(repo_root()).as_posix(),
    }
    if browser:
        out["browser"] = str(write_browser(tests))
    return out


__all__ = [
    "Test",
    "build_index",
    "collect",
    "counts",
    "coverage",
    "groups",
    "write_browser",
    "write_markdown",
]
