# Repository Layout

This repository is a **layered architecture**: a shared infrastructure package at the bottom, then three product components.

- **`core/`** — shared infrastructure: config, DB (models/database/persistence), IBKR broker client, market-data platform, Flex ingestion, LLM plumbing. Depends on nothing internal.
- **`dashboard/`** — IBKR portfolio analytics & market-price application (FastAPI backend + Dash frontend)
- **`alpha_research/`** — alpha research & backtesting infrastructure (review pipeline, strategy pool, backtest/portfolio/execution libraries, data ingestion, research notes)
- **`knowledge/`** — learning & study material: the indexed concept/verdict KB (`brain/`), domain KBs, paper and practitioner-report notes, book chapter notes, dated topic studies, and source PDFs

For the end-to-end research flow, see [`docs/guides/strategy_pool_workflow.md`](./guides/strategy_pool_workflow.md).

Imports use real, component-qualified paths (`from core.config import settings`, `from alpha_research.portfolio... import`) with repo root on `PYTHONPATH` (pytest sets `pythonpath = .`). There are **no compatibility symlinks** — the packages are real directories and the dependency graph is a DAG (see Import Layering below).

## Stack Map

| Path | Component | Status | Purpose |
|------|-----------|--------|---------|
| `core/` | Infrastructure | Active | Config, DB/persistence, IBKR client, market-data platform, Flex ingestion, LLM plumbing (bottom layer) |
| `dashboard/backend/` | Dashboard | Active | FastAPI service, IBKR integration, APIs (imports `core.*`) |
| `dashboard/frontend/` | Dashboard | Active | Dash dashboard for monitoring and controls |
| `alpha_research/backtests/` | Alpha research | Active | Native event-driven engine, runners, signals, stats, costs (incl. `costs/tables/`, the dated per-ETF screen cost table of screen rule set 3, UP-29), the AFML meta-labeling pipeline `afml/` (G48, guide `docs/guides/afml_pipeline.md`), reporting (incl. `reporting/ml_deliverable/`, the shared ML-backtest page builder, G51; its large inputs live in the git-ignored `data/ml_deliverables/`, G51b; its curves are packed to a stated step by `pack.py`, G51c; and `reporting/event_study/`, the event study of a saved run in the owner's fixed format, G116, guide `docs/guides/event_study.md`, pages in the git-ignored `data/event_studies/`) |
| `alpha_research/review/` | Alpha research | Active | One-call review pipeline: manifest → QC → backtest → rigor battery → run artifacts → pool (`python -m alpha_research.review`) |
| `alpha_research/pool/` | Alpha research | Active | Strategy pool registry: lifecycle state machine + CLI (`python -m alpha_research.pool`) |
| `alpha_research/portfolio/` | Alpha research | Active | Alpha blending, optimization, risk analytics |
| `alpha_research/execution/` | Alpha research | Active | Paper/live order flow, broker abstraction, risk checks |
| `alpha_research/quant_data/` | Alpha research | Active | Data-ingestion code, schemas, connectors, lake, registry, PIT layer (`pit.py`), QC preflight (`qc.py`), local-folder ingest of hand-downloaded files (`connectors/local_files.py`, `verify_kit.py`; G106) |
| `alpha_research/research/` | Alpha research | Active | Strategy notes, reviews, tracker, framework audits; `research/factory/factory_config.yaml` holds every gate; `research/pool/` holds git-versioned strategy manifests |
| `alpha_research/research_tracker/` | Research | Active | Research tracker (G220, DX172): one entry file per PR under `alpha_research/research/tracker/`, the frozen `STRATEGY_TRACKER.md`, the chronological view (`make tracker`), `check` and `migrate-branch` |
| `alpha_research/lineage/` | Research | Active | Model lineage (G146): checks `alpha_research/research/lineage/models.yaml` and the cards' `*inspired by:*` lines, exports the Obsidian map (outside the repo) |
| `knowledge/brain/` | Knowledge | Active | Concept/verdict KB — indexed into `data_lake/brain.sqlite` by `alpha_research/kb_index/`, pre-commit guarded |
| `knowledge/domains/` | Knowledge | Active | Domain KBs (`KNOWLEDGE_{FX,EQUITY,MACRO,VOL}.md`) |
| `knowledge/{papers,reports,books}/` | Knowledge | Active | Paper notes, practitioner report library (+ `IDEAS.md`), book chapter notes |
| `knowledge/{studies,tutorials}/` | Knowledge | Active | Dated topic investigations (+ `_legacy/`); numbered platform tutorials |
| `knowledge/fields/` | Knowledge | Reference | Field primers — taxonomy retired 2026-08-18, see `knowledge/FIELDS.md` |
| `knowledge/{sources,shared}/` | Knowledge | Active | Source PDFs; `viz_helpers` + notebook templates + the growth chart `book_chart` and `same_vol`, which puts a saved page's charts at the same volatility, and `benchmark_lines`, the list of lines the website adds to those charts (`knowledge.shared.*`) |
| `data/` | Shared runtime data | Active | Pulled datasets, market data files, broker exports, catalogs |
| `docs/` | Documentation | Active | Guides, specs, architecture notes |
| `scripts/` | Tooling | Active | CLI entry points, ingestion jobs, automation |
| `tests/` | Verification | Active | Unit and integration coverage |

## Import Layering

The dependency graph is a DAG with `core/` at the bottom:

```
            core/                  (imports nothing internal)
           /      \
   alpha_research/   dashboard/    (both import core/)
                \    /
        dashboard/ → alpha_research/   (one-way: the app uses research libs)
```

Rules:
- `core/` must not import `dashboard` or `alpha_research`.
- `alpha_research/` may import `core/` only (never `dashboard`).
- `dashboard/` may import `core/` and `alpha_research/`.

This keeps the components independently testable/deployable. (There are no
compatibility symlinks; an earlier transition used them but imports are now explicit.)

## Naming Decisions

### `data/` vs `alpha_research/quant_data/`

- `data/` is not a Python package. It is the runtime storage root for pulled datasets and broker artifacts.
- `alpha_research/quant_data/` (importable as `quant_data`) is the Python package that fetches, validates, normalizes, and registers those datasets.
- The names overlap semantically, but they represent different layers: storage vs code.

### `data/` vs `data_lake/`

- `data/` is the primary runtime storage root used by the dashboard and most pipelines
  (Flex reports, market-data Parquet under `data/market_data/`, `catalog.json`).
- `data_lake/` is the DuckDB-backed research lake used by `alpha_research/quant_data`
  (default `data_lake/research.duckdb`, overridable via `DATA_LAKE_ROOT`/`QDATA_DUCKDB_PATH`).
- They are separate stores by design; consolidating them is a possible future cleanup.
- `data_lake/inbox/<source>/` holds hand-downloaded files waiting for a local-folder ingest
  (G106, `docs/guides/local_file_ingest.md`); it is git-ignored with the rest of `data_lake/`.

### Backtesting

- The primary research path is the weights-contract vectorized engine in `alpha_research/review/engine.py`, driven by strategy manifests (see `docs/guides/strategy_pool_workflow.md`).
- `alpha_research/backtests/native/` is the native event-driven engine (orders, fills, cash) used for executable replay (EXECUTION_PLAN.md decision D7). Both reconcile against the numpy reference loop in `alpha_research/backtests/equivalence.py`.

### `dashboard/`

- `dashboard/backend/` and `dashboard/frontend/` are the deployable app.
- `backtests/`, `portfolio/`, `execution/`, and `quant_data/` (under `alpha_research/`) are shared domain libraries used by the app and scripts.

### Backtesting engine

- The in-house engine under `alpha_research/backtests/` is the single supported
  backtesting framework (review engine, native engine, stats). The legacy builder, walk-forward
  and Backtrader adapter were removed in WP-0.5a.
- The former QuantConnect Lean workspace (`qc_lean/`) has been **removed/deprecated**;
  do not reintroduce an external engine without a deliberate decision.

## Recommended Boundaries

- Put API, DB, broker, and scheduler code in `dashboard/backend/`.
- Put UI code in `dashboard/frontend/`.
- Put reusable research logic in `alpha_research/{backtests,portfolio,execution,quant_data}/`.
- Put strategy notes in `alpha_research/research/`; study notebook templates in `knowledge/shared/`.
- Put platform tutorials in `knowledge/tutorials/` and worked studies in `knowledge/studies/`.
- Put book/paper learning material and study notes in `knowledge/`.
- Put raw or generated files in `data/`.
- Keep optional or experimental integrations clearly marked.

## Completed Refactors

The major structural cleanups are done:

- Three-component split (`dashboard/`, `alpha_research/`, `knowledge/`) with explicit imports (no symlinks).
- `core/` extracted as the shared-infrastructure bottom layer — the dashboard↔research cycle is broken.
- Legacy engines (builder, walk-forward, Backtrader adapter), Cerebro and the execution prototypes removed (WP-0.5a–c).
- QuantConnect Lean (`qc_lean/`) removed in favor of the in-house engine.
