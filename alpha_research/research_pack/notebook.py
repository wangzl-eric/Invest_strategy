"""Generate, execute and save a test's replay notebook (WP-2.8, DX14).

The notebook is a replay, not a source listing: it imports the production code and
re-runs the pipeline step by step — the lake data at the run's clock, the signal (with
its traced intermediates), the labels and daily IC, the full evaluation battery, the
books, the verdict — asserting after every step that the result equals the saved stage.
It writes nothing and records no trial.

Two copies are written:

* ``<spec folder>/notebook.ipynb`` — clean (no outputs), committed next to ``signal.yaml``;
  it holds no absolute paths and finds the repo root itself when opened in Jupyter.
* ``<run dir>/notebook.executed.ipynb`` + ``notebook.html`` — executed, with every table
  and chart, git-ignored beside the run.
"""

from __future__ import annotations

import copy
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from alpha_research.research_pack.stages import ON_MISMATCH_ENV
from core.paths import repo_root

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

from alpha_research.research_pack import StageStore
from alpha_research.research_pack import plots
from alpha_research.research_pack import iplots
import plotly.io as pio
pio.renderers.default = "plotly_mimetype+notebook"  # interactive in JupyterLab and in the exported HTML
from alpha_research.signals import trace
from alpha_research.signals.bundle import bundle_for
from alpha_research.signals.evaluate import (
    adjusted_open, daily_ic, evaluate, forward_excess_returns, ic_summary,
    label_index, label_rf, open_to_open_returns, risk_free_daily,
)
from alpha_research.signals.registry import compute_scores, resolve_signal_fn
from alpha_research.signals.screen import screen_checks
from alpha_research.signals.spec import load_signal_manifest
from alpha_research.signals.store import run_dir

SPEC = "{spec}"
manifest = load_signal_manifest(SPEC)
store = StageStore(run_dir(manifest))
recorded = store.manifest()
CLOCK = recorded["research_clock"]
assert manifest.spec_hash() == recorded["spec_hash"], "signal.yaml no longer matches the recorded run"
print(f"{{manifest.signal_id}} · spec {{manifest.spec_hash()[:12]}} · clock {{CLOCK}} · "
      f"fingerprint {{recorded['fingerprint']['id']}} · recorded by {{recorded['provenance']}}")
"""

DATA = """\
# The bundle the signal sees: lake data through the research facade (point in time,
# signed-off datasets only), every frame cut at the research clock.
bundle = bundle_for(manifest, research_clock=CLOCK)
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

SIGNAL_SRC = """\
# The signal function as it is in the library at this commit (read it; it is the research).
fn = resolve_signal_fn(manifest.signal_fn)
print(inspect.getsource(fn))
display(Markdown("**Parameters**")); print(json.dumps(manifest.params, indent=2))
"""

SIGNAL_RUN = """\
# Run it, recording the intermediates the signal traces (stage 02) and its scores (stage 03).
with trace.capture() as traced:
    scores = compute_scores(manifest, bundle)
for name, value in traced.items():
    print(store.check("02_features", name, value))
print(store.check("03_scores", "scores", scores))
if not traced:
    print("(this signal records no intermediates; its inputs are stage 01)")
display(scores.dropna(how="all").tail())
iplots.lines(scores, "Signal scores (as of each date)")
"""

LABELS = """\
# Labels: a score known after the close of t trades at the t+1 open (D11). The label for
# horizon h is the open-to-open total return from t+1 to t+1+h, minus h days of DTB3.
# A futures spec (asset_class: futures, DX40) fills at settle t+1 instead: the label is
# the held-contract return from settle t+1 to settle t+1+h, with no rf taken off.
h, scope = manifest.primary_horizon, manifest.scope
universe = list(manifest.target_universe)
adj = label_index(bundle, universe, manifest.asset_class).reindex(scores.index)
rf = label_rf(bundle, scores.index, manifest.asset_class)
fwd = forward_excess_returns(adj, rf, h)
ic = daily_ic(scores, fwd, scope)
print(store.check("04_eval", "fwd_excess_primary", fwd))
print(store.check("04_eval", "ic_daily_primary", ic))
gate = "rank_ic" if scope == "cross_sectional" else "ic"
display(pd.DataFrame(ic_summary(ic, h)).T)
iplots.ic(ic, gate, h)
"""

BATTERY = """\
# The full evaluation battery, exactly as the screen ran it.
eval_frames = {}
result = evaluate(manifest, bundle, scores, capture=eval_frames.__setitem__)
battery = json.loads(json.dumps(result, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
print(store.check("04_eval", "battery", battery))
for name, value in eval_frames.items():
    stage = "05_portfolio" if name.startswith(("portfolio_", "baseline_portfolio_")) else "04_eval"
    print(store.check(stage, name, value))
display(pd.DataFrame({k: v for k, v in battery["baselines"].items()}).T[["ic_mean", "beaten"]])
iplots.baselines(battery)
"""

FOLDS = """\
iplots.folds(battery["fold_ic"])
"""

DECAY = """\
iplots.decay(battery["decay"])
"""

BOOKS = """\
# The books: the signal's positions traded at the next open, net of a flat cost per unit
# of turnover, against holding the universe equally (the drift a signal must beat).
books = {k.replace("portfolio_", ""): v for k, v in eval_frames.items() if k.startswith("portfolio_")}
perf = pd.DataFrame({name: {"ann_return": pf["net"].mean() * 252,
                            "ann_vol": pf["net"].std() * 252 ** 0.5,
                            "sharpe": pf["net"].mean() / pf["net"].std() * 252 ** 0.5}
                     for name, pf in books.items()}).T
display(perf)
iplots.cumulative(books)
"""

BOOKS_CLOSE = BOOKS.replace("traded at the next open", "traded at the close of t")
assert BOOKS_CLOSE != BOOKS

NATIVE = """\
# Diagnostic for a PASS (does not change the verdict): the signal book and the long-only
# book on the native event-driven engine at the first-live capital — whole shares, IBKR
# per-order fees and minimums, next-open fills, cash, the no-trade band.
from alpha_research.research_pack.capture import screen_native
native = screen_native(manifest, bundle, scores, eval_frames)
for name, n in native.items():
    print(store.check("05b_native", f"native_returns_{name}", n["returns"]))
print(store.check("05b_native", "native", {k: n["summary"] for k, n in native.items()}))
display(pd.DataFrame({k: {"sharpe vectorized": n["summary"].get("vs_vectorized", {}).get("sharpe_vectorized"),
                          "sharpe native": n["summary"]["excess"]["sharpe"],
                          "orders / yr": n["summary"]["orders_per_year"],
                          "commission bps / yr": n["summary"]["commission_bps_per_year"],
                          "mean cash weight": n["summary"]["mean_cash_weight"],
                          "mean short weight": n["summary"]["short_weight_mean"]}
                      for k, n in native.items()}))
iplots.books({k: n["returns"] for k, n in native.items()}, "Native replay (growth of $1)")
"""

VERDICT = """\
# The verdict, from the screen's own pass conditions. The BH-adjusted p comes from the
# signal ledger as it stood when the run was recorded (it depends on the whole family).
saved = store.get("06_verdict", "verdict")
checks = screen_checks(manifest, battery, saved["fdr"])
display(pd.DataFrame(checks).T)
verdict = "PASS" if all(c["passed"] for c in checks.values()) else "FAIL"
recorded_verdict = saved["verdict"] if saved["verdict"] != "PROVISIONAL" else verdict
assert verdict == recorded_verdict, f"replayed verdict {verdict} != recorded {saved['verdict']}"
print(f"✓ verdict {verdict} reproduced")
"""

EXPLORE_START = """\
%matplotlib inline
# Your exploration starts here. To put a cell's code and output into the report, give the
# cell the tag `report` (JupyterLab: right sidebar → Property Inspector → Cell Tags); the
# save hook (`make lab`) or `python -m alpha_research.research_pack sync <notebook>` copies
# it into the report's post-hoc addendum. Untagged cells stay in the notebook.
"""

EXPLORE = """\
## Exploration

Everything above replays the pre-registered run and is checked against its saved
stages. Below this line is yours: change a parameter, plot an intermediate, try a
variant. Nothing here changes the record — a finding becomes a new card and spec
(`python -m alpha_research.ideas fork …`, counted in the family's trials), not an edit
to this run.
"""


# UP-26: under a later screen rule set the IC t-stat's Newey-West lag follows the spec's
# rule set, so the IC cell shows what the battery reads. Rule set 1 packs keep LABELS and
# the section text exactly (a pack's replay cells are compared with today's template).
LABELS_RULES = LABELS.replace(
    "display(pd.DataFrame(ic_summary(ic, h)).T)\n",
    "from alpha_research.signals.evaluate import screen_rules_for\n"
    "display(pd.DataFrame(ic_summary(ic, h, screen_rules_for(manifest).ic_tstat_method)).T)\n",
)
assert LABELS_RULES != LABELS
# G261: fill at the close of t (close-to-close labels)
LABELS_CLOSE = (
    LABELS_RULES.replace(
        "manifest.asset_class).reindex", "manifest.asset_class, manifest.fill).reindex"
    )
    .replace(
        "forward_excess_returns(adj, rf, h)",
        "forward_excess_returns(adj, rf, h, manifest.fill_delay)",
    )
    .replace(
        "trades at the t+1 open (D11)", "trades at the close of t (fill: same_close)"
    )
)
assert LABELS_CLOSE.count("manifest.fill") == 2
IC_TEXT = (
    "## 3 · Labels and daily IC\n\nThe gate statistic is the time-series IC "
    "(an undemeaned pooled correlation) for `time_series` specs and the rank IC "
    "for `cross_sectional` ones; its t-stat is Newey–West with lag $h$."
)
IC_TEXT_RULES = (
    "## 3 · Labels and daily IC\n\nThe gate statistic is the time-series IC "
    "(an undemeaned pooled correlation) for `time_series` specs and the rank IC "
    "for `cross_sectional` ones; its t-stat is Newey–West with the lag of the spec's "
    "screen rule set (`gate_rules`; `nw_lag` in the table)."
)


def screen_notebook(
    spec_rel: str, manifest, recorded: Dict[str, Any]
) -> nbformat.NotebookNode:
    rules_v1 = getattr(manifest, "gate_rules", 1) == 1
    fp = recorded["fingerprint"]
    title = f"# Replay · {manifest.signal_id}"
    ideas = ", ".join(manifest.idea_ids) or "—"
    intro = (
        f"{title}\n\n"
        f"**Ideas:** {ideas} · **family:** `{manifest.family}` · **scope:** {manifest.scope} · "
        f"**horizon:** {manifest.primary_horizon}d · **rebalance:** {manifest.rebalance_days}d · "
        f"**n_trials:** {manifest.n_trials}\n\n"
        f"> {manifest.description.strip()}\n\n"
        f"Research clock **{recorded['research_clock']}** · fingerprint `{fp['id']}` · "
        f"spec `{manifest.spec_hash()[:12]}` · code `{(fp.get('code_commit') or '')[:10]}`\n\n"
        "This notebook re-runs the recorded quick screen with the production code and checks "
        "each step against its saved stage (✓ lines). It writes nothing and records no trial. "
        "The report (`report.md`, same folder) is built from the same stages."
    )
    cells: List[Any] = [
        new_markdown_cell(intro),
        new_code_cell(SETUP.format(spec=spec_rel)),
        new_markdown_cell("## 1 · Data"),
        new_code_cell(DATA),
        new_markdown_cell("## 2 · Signal construction"),
        new_code_cell(SIGNAL_SRC),
        new_code_cell(SIGNAL_RUN),
        new_markdown_cell(IC_TEXT if rules_v1 else IC_TEXT_RULES),
        new_code_cell(
            LABELS_CLOSE
            if manifest.fill == "same_close"
            else LABELS
            if rules_v1
            else LABELS_RULES
        ),
        new_markdown_cell(
            "## 4 · Evaluation battery\n\nBaselines, folds, decay, spanning α."
        ),
        new_code_cell(BATTERY),
        new_code_cell(FOLDS),
        new_code_cell(DECAY),
        new_markdown_cell("## 5 · Books"),
        new_code_cell(BOOKS_CLOSE if manifest.fill == "same_close" else BOOKS),
        *(
            [
                new_markdown_cell("## 5b · Native replay (diagnostic)"),
                new_code_cell(NATIVE),
            ]
            if any(e["stage"] == "05b_native" for e in recorded.get("entries", []))
            else []
        ),
        new_markdown_cell("## 6 · Verdict"),
        new_code_cell(VERDICT),
        new_markdown_cell(EXPLORE),
        new_code_cell(EXPLORE_START),
    ]
    return finish(
        cells,
        {
            "test_type": "quick_screen",
            "signal_id": manifest.signal_id,
            "spec_hash": manifest.spec_hash(),
            "spec_path": spec_rel,
            "fingerprint": fp["id"],
        },
    )


def finish(cells: List[Any], meta: Dict[str, Any]) -> nbformat.NotebookNode:
    """A notebook from ``cells`` with the python3 kernel and the research-pack metadata."""
    nb = new_notebook(cells=cells)
    nb.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3",
        "language": "python",
    }
    nb.metadata["research_pack"] = dict(meta)
    return nb


def execute(nb: nbformat.NotebookNode, *, timeout: int = 1800) -> nbformat.NotebookNode:
    """Run every cell from the repo root; any failed check raises here."""
    from nbclient import NotebookClient

    executed = copy.deepcopy(nb)
    # a recorded replay is always strict, in the reading clone too (G255): only a person reading may see a table instead
    before = os.environ.get(ON_MISMATCH_ENV)
    os.environ[ON_MISMATCH_ENV] = "raise"
    try:
        NotebookClient(
            executed,
            timeout=timeout,
            kernel_name="python3",
            resources={"metadata": {"path": str(repo_root())}},
        ).execute()
    finally:
        if before is None:
            os.environ.pop(ON_MISMATCH_ENV, None)
        else:
            os.environ[ON_MISMATCH_ENV] = before
    executed.metadata["research_pack"]["replay_verified"] = True
    executed.metadata["research_pack"]["executed_at"] = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds")
    return executed


def clean(nb: nbformat.NotebookNode) -> nbformat.NotebookNode:
    out = copy.deepcopy(nb)
    for cell in out.cells:
        if cell.cell_type == "code":
            cell.outputs, cell.execution_count = [], None
    for key in ("replay_verified", "executed_at"):
        out.metadata["research_pack"].pop(key, None)
    return out


def write(nb_clean, nb_executed, *, spec_dir: Path, run_dir: Path) -> Dict[str, Path]:
    from nbconvert import HTMLExporter

    paths = {
        "clean": spec_dir / "notebook.ipynb",
        "executed": run_dir / "notebook.executed.ipynb",
        "html": run_dir / "notebook.html",
    }
    nbformat.write(nb_clean, paths["clean"])
    if nb_executed is not None:
        nbformat.write(nb_executed, paths["executed"])
        body, _ = HTMLExporter().from_notebook_node(nb_executed)
        paths["html"].write_text(body)
    return paths


__all__ = [
    "EXPLORE",
    "EXPLORE_START",
    "clean",
    "execute",
    "finish",
    "screen_notebook",
    "write",
]
