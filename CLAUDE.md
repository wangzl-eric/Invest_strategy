# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

IBKR Portfolio Analytics & Quantitative Research Platform — a full-stack quant analytics platform for Interactive Brokers accounts. Covers data ingestion, research, backtesting, portfolio optimization, execution, and real-time monitoring.

## Commands

```bash
# Environment
conda activate ibkr-analytics          # Python 3.12 (Miniforge, arm64); fallback: the Anaconda 3.10 env, docs/guides/python_env.md
export PYTHONPATH=.                     # Required before running anything

# Tests
make test                              # All tests
make test-cov                          # Tests with coverage (backend, portfolio, backtests, execution)
pytest tests/unit/test_foo.py -v       # Single test file
pytest tests/unit/test_foo.py::TestClass::test_method -v  # Single test

# Lint & Format
make lint                              # flake8 + black --check
make format                            # black + isort (--profile black)
make typecheck                         # mypy backend/

# Servers
make serve-backend                     # FastAPI on :8000 (with --reload)
make serve-frontend                    # Dash on :8050

# Strategy pool & one-call review (Phase 1, see EXECUTION_PLAN.md)
python -m alpha_research.review run alpha_research/research/pool/<id>/manifest.yaml
python -m alpha_research.review run <manifest> --sweep --workers 4   # fast: no reports or pool, still a trial
python -m alpha_research.review report <run_id> --out <strategy_folder>      # chart-embedded 02_BACKTEST_REPORT.md
python -m alpha_research.review report-pro <run_id> --out <strategy_folder>  # presentation-grade 03_PROFESSIONAL_REPORT.md
python -m alpha_research.pool list                                  # pool overview
python -m alpha_research.pool show <strategy_id>                    # full entry JSON
python -m alpha_research.pool promote <strategy_id> --to paper --reason "..."

# Research pack (WP-2.8, DX14): replayable notebook + report per test, from saved stages
python -m alpha_research.research_pack build <spec>               # signal.yaml | condition.yaml | pool manifest.yaml [--run ID]; or --all
python -m alpha_research.research_pack check <spec>               # notebook = report = stages = ledger (--all: every test)
python -m alpha_research.research_pack sync <notebook.ipynb>      # cells tagged `report` → report's post-hoc addendum (auto on save: `make lab`)
python -m alpha_research.research_pack rerun <spec>               # today's code/data; moved numbers → report.vN.md; a verdict flip is held for the owner
python -m alpha_research.ideas fork <IDEA> --from <spec> --stage <stage>/<name> ...   # derived card + starter notebook
python -m alpha_research.research_pack index                      # RESEARCH_INDEX.md + local research browser (data/research_browser/)
python -m alpha_research.research_pack home serve                 # owner's home page, live on :8765 (make home): principles, cards by stage, effort, team, threads
python -m alpha_research.research_pack home check                 # Chinese charter and card lines match their English; `home stamp <ID>` after re-translating
#   new card: one Chinese line in research/cards_zh.yaml; lead's queue/notes files: `home queue|ask|note`. Guide: docs/guides/research_home_page.md
make research                                                     # index + browser on :8765 + JupyterLab :8888, prints every link
make lab                                                          # JupyterLab :8888 with the research-pack save hook

# ML-backtest pages (G51): the DX69 pack and the DX79 results page from saved outputs, schema ml_deliverable/1
python -m alpha_research.backtests.reporting.ml_deliverable validate <study>/deliverable  # run-folder schema check
python -m alpha_research.backtests.reporting.ml_deliverable build <study>/deliverable     # deliverable.html, <= 10,000 KB
#   large inputs stay out of git (G51b): run.json inputs_dir under data/ml_deliverables/, build writes inputs_manifest.json
#   curves packed to a step the page states (G51c): run.json sample_every "week" keeps every weekly trade on the chart
#   model outputs on one sub-panel per scale, each with its intuition line (G51d); write .csv.gz with mtime=0 (schema.GZIP)
#   deliverable.json data_source real (cites look rows of data/looks.json) or synthetic (title, banner, watermark 【假数据·不是研究结果】);
#   every study table declares basis real or control (extra_tables, extra_stats columns, compare_basis) (G51e)
#   G49/G50's pages and G50's tear sheets of 2026-12-04 are not rebuilt: `... mark-old <page>` adds the mark, lines only (G51e)
python -m alpha_research.lead deliverable --level backtest --folder <study>/deliverable    # the lead's check of the page

# Event study (G116): zoom into one stretch of a saved run; interactive page + pictures, fixed format (skill event-study)
python -m alpha_research.backtests.reporting.event_study <run_id> --worst 3                  # the deepest drawdowns: where to zoom
python -m alpha_research.backtests.reporting.event_study <run_id> --start D --end D --out DIR [--phase START:END:red:label] [--mark DATE:label]
#   prices, positions, loss by holding, macro, liquidity; no backtest, no trial. Guide: docs/guides/event_study.md

# EDA before a screen (UP-21, DX42, DX106): cards IDEA-063+ (alpha / conditioner / risk); plan committed before any data
python -m knowledge.shared.eda new IDEA-0NN --slug <topic>          # knowledge/studies/<date>_eda_<topic>/ (eda_plan.md, checks.py, eda.ipynb)
python -m knowledge.shared.eda run <folder>                         # the card's @eda_check analyses → eda_results.json + eda.md table
python -m knowledge.shared.eda fill <folder>                        # eda.md section 2 table from the saved eda_results.json (no check re-run, G7)
python -m knowledge.shared.eda check IDEA-0NN [--spec <spec>]       # spec-check item 7 (plan first, chain covered, P7 looks counted, each inside the training period)
#   from IDEA-094 a close also needs its failure review: .claude/skills/failure-review/SKILL.md (G132)

# A recorded PASS at a later research clock (DX52): a diagnostic, never a trial; the recorded p-value stays
python -m alpha_research.signals clock-rerun <signal.yaml | condition.yaml> [--clock D]   # one signal_diagnostics row, files under data/signal_runs/_clock_rerun/

# Book chart (G139): every owner page with a return curve draws it with knowledge.shared.book_chart
#   (growth, drawdown, holdings by sleeve, start-date control, table that follows the start); example docs/examples/
python -m knowledge.shared.book_chart check <page.html ...>      # exit 1: a growth chart without it (pre-commit, new or changed pages)
#   every curve name starts with its model id from the lineage registry: "M-010 旧底仓：…" (G146)

# Model lineage (G146): every model a curve was drawn for, its parent and card; cards' *inspired by:* line
python -m alpha_research.lineage check                           # registry (ids, parents, no cycles, names) + inspired-by links (pre-commit)
python -m alpha_research.lineage export [--vault DIR] [--digests DIR]  # Obsidian map: models, cards, studies, report index (G152); default ~/PA Investment/研究谱系; make lineage
#   add a model to alpha_research/research/lineage/models.yaml before drawing it; guide docs/guides/model_lineage.md

# Process audit (UP-18): seven checks of the research process, red or green, no model
python -m alpha_research.audit [--notion-experiments N] [--json]  # exit 0 green · 1 a check failed · 2 a check could not run

# Research lead (UP-24, DX44): weekly plan, pass probability before each trial, powered-trials scoreboard
python -m alpha_research.lead next                                # the goal a run works now (exit 2 = no plan in force: fall back)
python -m alpha_research.lead prior <spec> --ic 0.04 --ic-source "..."   # prior.json beside the spec, committed before the pre-check
python -m alpha_research.lead scoreboard [--weeks 6]              # trials and powered trials (p >= 20%) per DX23 week
```

Flake8 config: `--max-line-length=120 --ignore=E501,W503,E203` (E203 ignored — it conflicts with black's slice formatting; matches `.pre-commit-config.yaml`)

## Architecture

The repo is a three-layer DAG — `core/` (infrastructure) at the bottom, then the
three product components. `core/` depends on nothing internal; `alpha_research/`
and `dashboard/` depend on `core/`; `dashboard/` may also use `alpha_research/`
(one-way). See `docs/repo_layout.md` for the full stack map.

```
core/                Shared infrastructure (bottom layer — imports nothing internal)
  config.py          Pydantic BaseSettings (env prefix: IBKR_, DB_, APP_)
  models.py          SQLAlchemy models (AccountSnapshot, Position, PnLHistory, Trade, PerformanceMetric)
  database.py        Engine creation, session management
  db_utils.py, data_processor.py        Persistence helpers + account-data processing
  flex_*.py          IBKR Flex Query ingestion (parser, query_client, importer)
  ibkr_client.py, circuit_breaker.py    Broker connectivity
  market_data_store.py, market_data_service.py, data_providers.py,
    data_source_manager.py, cb_meeting_schedule.py   Market-data platform
  llm_client.py, token_tracker.py, llm_verdict.py    LLM plumbing + verdicts
dashboard/           Component 1 — IBKR portfolio analytics + market-data app
  backend/           FastAPI API service (imports core.* for infra)
    api/             Route handlers (15+ routers: auth, backtest, data, market, news, research, etc.)
    main.py          App entry point — CORS, metrics, rate limiting, APScheduler
  frontend/          Dash web dashboard (CYBORG dark theme)
    app.py           Entry point, callbacks, tab rendering
    components/      UI panels (charts, positions table, market panels, data manager, strategy monitor)
alpha_research/      Component 2 — alpha research & backtesting infrastructure
  backtests/         Backtesting engines
    native/          Native event-driven engine (orders, fills, cash) — executable replay (D7)
    equivalence.py   Cross-engine equivalence harness + numpy reference loop
    forward_pass/    Forward-pass tracking & comparison (kept for dashboard plan B7)
    strategies/      Pure-pandas signal framework + labeling
      manifest.py    Strategy manifest schema + weights contract (pool registration unit)
    runners/         Weights-contract strategy entrypoints (sector_rotation, momentum, ...)
    stats/           Statistical tests (PSR, deflated Sharpe, CPCV, bootstrap)
    afml/            AFML meta-labeling pipeline (G48): CUSUM events, dollar bars, side-aware triple-barrier
                     labels (extends strategies/labeling.py), uniqueness + sequential bootstrap, purged date folds,
                     yearly walk-forward, bet size, side-matched nulls, power reads (docs/guides/afml_pipeline.md)
    costs/           Transaction cost & slippage models; tables/ = dated per-ETF screen cost table
                     (screen rule set 3, UP-29/DX95; screen_costs.py builds and reads it)
    reporting/       Performance suite + Markdown / professional reports
      ml_deliverable/  Shared ML-backtest page builder (G51): DX69 pack + DX79 results page from saved outputs
                       (large inputs outside git under data/ml_deliverables/, checked by inputs_manifest.json; G51b;
                       curves packed to a stated step by pack.py, one underlying inflated when shown; G51c;
                       every page says real run or made-up data, every table real or control; G51e)
      event_study/     Event study of a saved run (G116): the owner's fixed daily chart format, five panel sets,
                       loss by holding that adds up to the recorded return (docs/guides/event_study.md)
  review/            One-call review pipeline: manifest → QC → backtest + replay → rigor battery
                     → artifacts under run_id → pool (python -m alpha_research.review)
  pool/              Strategy pool registry: lifecycle candidate→paper→live→retired,
                     SQLite state + CLI (python -m alpha_research.pool)
  factory/           Loader for research/factory/factory_config.yaml (gates, kill thresholds, risk limits)
  features/          DuckDB research helpers + legacy feature catalogue (metadata only)
  portfolio/         Portfolio optimization (CVXPY mean-variance, risk parity, blending)
  execution/         Trade execution framework (runner, risk, brokers, audit)
  quant_data/        Data lake & market data pipelines (connectors, pipelines, futures, lake, registry)
    pit.py           Point-in-time FRED layer (publication-lag shifting; default-on in get_data)
    qc.py            Data QC preflight (missing bars, stale prices, extreme returns)
    connectors/local_files.py, verify_kit.py   Local-folder ingest of hand-downloaded files
                     (data_lake/inbox/<source>/) and PASS/WARN/FAIL verifiers (G106, docs/guides/local_file_ingest.md)
  kb_index/          Indexer for knowledge/brain + IDEAS.md (data_lake/brain.sqlite)
  audit/             Process audit: cards = ledger = index, pre-checks, open PRs, stale checkout, tracker (G220)
  research_tracker/  Research tracker (G220, DX172): one entry file per PR under research/tracker/, the frozen
                     STRATEGY_TRACKER.md, one chronological view (make tracker), check, migrate-branch
                     (python -m alpha_research.audit)
  lead/              Research lead (DX44): weekly plan check, pass probability before each trial
                     (prior.json, pass-probability table of the spec's gate rule set), powered-trials
                     scoreboard (python -m alpha_research.lead)
  lineage/           Model lineage (G146): check of research/lineage/models.yaml, cards' inspired-by links,
                     Obsidian export (python -m alpha_research.lineage)
  research/          Strategy research notes, tracker, external ideas (docs only)
    factory/         factory_config.yaml (the one gate table) + hypothesis queue
    pool/            Git-versioned strategy manifests (<strategy_id>/manifest.yaml)
knowledge/           Component 3 — learning & study material
  brain/             Concept/verdict knowledge base (indexed by alpha_research/kb_index)
  domains/           Domain KBs (KNOWLEDGE_{FX,EQUITY,MACRO,VOL}.md)
  papers/            Paper notes + INDEX.md
  reports/           Practitioner report library (by year/month) + IDEAS.md
  books/             Book chapter notes ({date}_{book}/notes/chXX_notes.md)
  studies/           Dated topic investigations ({date}_{topic}/ + study.yaml) + generated INDEX.md + _legacy/
  tutorials/         Numbered platform tutorials (00-08)
  fields/            Field primers only — taxonomy RETIRED (see knowledge/FIELDS.md)
  sources/           Source PDFs of books and papers
  shared/            viz_helpers + notebook templates + study_dashboard/ report template (importable: knowledge.shared.*)
                     + book_chart (the one growth / drawdown / holdings chart for owner pages, G139)
bin/                 Entry scripts & launchers (start.sh/.bat, stop.sh, start_scheduler.py, .app/.command)
scripts/             Automation (PA downloads, data ingestion, backfill, verification, scheduling, hooks)
config/              App config YAML, ticker universe
data/                Flex reports (CSV), market data (Parquet), catalog.json
data_lake/           DuckDB research lake (research.duckdb)
docs/                Documentation and setup guides (docs/guides/)
infrastructure/      Docker / docker-compose deployment configs
tests/               Unit + integration tests
```

**Imports**: components are imported by their full, component-qualified path —
`from core.config import settings`, `from core.database import ...`,
`from core.models import ...`, `from alpha_research.portfolio... import`, etc.
Shared infrastructure (config, DB, broker, market data, LLM) lives in `core/` —
**never** import it from `dashboard.backend`. Layering rule: `core` imports
nothing internal; `alpha_research` and `dashboard` import `core`; `dashboard` may
import `alpha_research` (not vice-versa). Repo root must be on `PYTHONPATH`
(pytest sets `pythonpath = .`; the Makefile/bin launchers run from repo root).
There are **no compatibility symlinks**. `config/`, `data/`, `data_lake/` are not
Python packages (the settings package is `core.config`).

## Data Flow

IBKR TWS/Gateway (real-time) + Flex Query (historical CSV) + External APIs (yfinance, FRED, Binance)
→ Data Fetcher/Processor → SQLite/PostgreSQL (account data) + Parquet data lake (market data via DuckDB)
→ Research/Backtesting → Portfolio Optimization → Execution → Dashboard

## Key Patterns

- **Config**: Pydantic BaseSettings with env prefixes (`IBKR_HOST`, `DB_URL`, `APP_DEBUG`, `FLEX_TOKEN`, `FRED_API_KEY`). Loads `.env` from project root.
- **Database**: SQLAlchemy 2.0 declarative base. Default SQLite (`ibkr_analytics.db`), PostgreSQL in production.
- **API responses**: Pydantic schemas in `dashboard/backend/api/schemas.py`. Consistent envelope (success, data, error, metadata).
- **Parquet schema**: prices = `(date, ticker, open, high, low, close, volume)`, FRED = `(date, series_id, value)`. `catalog.json` auto-updated on pull — don't edit manually.
- **Test fixtures**: `tests/conftest.py` provides `test_db` (in-memory SQLite), `mock_ibkr_client`, sample data series. Markers: `unit`, `integration`, `slow`, `requires_ibkr`, `requires_db`.

## Look-Ahead Bias Prevention (Backtesting)

When writing signals in backtesting code:
- End-of-day trading (trade after close): use `[0]` for current bar
- Intraday / start-of-day: use `[-1]` for previous bar (safe, no look-ahead)
- Every `self.data.X[0]` access should have a comment explaining why `[0]` is valid
- **Weights contract** (`alpha_research/review`): entrypoints return *unshifted* target
  weights — weights at date *t* use only data ≤ *t*; the review engine applies the
  execution-convention shift. Never pre-shift inside a strategy function.
- **Macro/FRED data is PIT-shifted by default**: `quant_data.api.get_data` moves macro
  observations to their availability date (`pit=True` default; lag table in
  `quant_data/pit.py`). `pit=False` logs a look-ahead warning — never use it in backtests.

## Strategy Pool & One-Call Review

The mandatory path from idea to pool (philosophy & methodology:
`alpha_research/research/RESEARCH_PHILOSOPHY.md`; full guide:
`docs/guides/strategy_pool_workflow.md`; plan: `EXECUTION_PLAN.md`):

1. Write/refresh the proposal under `alpha_research/research/strategies/<name>/proposal.md`.
   **Every strategy states its thesis first (owner decision DX16):** the economic rationale, what
   it earns (a *mispricing* — which exposure is over/under-priced, by whom — or a *risk premium* —
   which risk is borne, who pays — or *both*) and when it fails (each condition with a regime proxy
   from `alpha_research/signals/regimes.py` or why it is unmeasurable). It sits on the IDEAS card
   (`**Thesis.**` block) and in every `signal.yaml` / `condition.yaml` / pool `manifest.yaml`
   (`thesis:`, outside the spec hash); recorded screens and reviews refuse a spec without one, and
   `python -m alpha_research.signals failtest <spec>` checks the failure conditions against the
   recorded run (every `research_pack build` runs it, and `research_pack check` fails a pack whose
   report or fail test predates the current thesis). Guide: `docs/guides/strategy_thesis.md`.
   **EDA before the screen (owner decision DX42, UP-21):** an alpha or conditioner card from IDEA-063 on
   (and a risk card, DX106, 2026-12-11) gets an EDA (`knowledge/shared/eda/`, design `docs/plans/2026-11-19_eda_step_design.md`) before its
   spec: the economic chain (who → pressure → trace → returns, plus each failure condition) as an
   implication table committed before any data run, the standard panels P1/P4/P8, and at most three
   counted predictive looks (P7, signal ledger). Exploratory data stop at 2025-09-30; later data is
   the holdout for the single final run. **Two windows (owner decision DX52):** the descriptive
   panels and checks read to 2025-09-30; a P7 look reads the training period only, to 2021-12-31
   (`predictive.run_look` cuts the data there and refuses a later clock; `eda check` holds a look
   past it). **A recorded PASS is never screened again as a trial (DX52):** `signals screen` /
   `signals condition` refuse it, and its ledger row and p-value stay as recorded. How it holds at
   a later clock is the `clock-rerun` diagnostic (`signal_diagnostics`, outside every trial count).
2. Implement the weights-contract entrypoint under `alpha_research/backtests/runners/`:
   `fn(prices, macro, params) -> DataFrame[date × ticker]` of target weights.
3. Create `alpha_research/research/pool/<strategy_id>/manifest.yaml`
   (schema: `alpha_research/backtests/strategies/manifest.py`). Declare `n_trials`
   honestly — it feeds the DSR gate. Promotion rules are pre-committed here.
   **Gate rule sets (UP-26 / UP-29 / G300, owner decisions DX50/DX51/DX95/DX131/DX195/DX212):** a new
   `signal.yaml` declares `gate_rules: 4` and a new pool `manifest.yaml` `gate_rules: 5`, the current
   rule sets in `factory_config.yaml` (`gate_rules.{screen|review}.current`); a recorded screen and a
   new review refuse another value. A spec recorded under an earlier set keeps it and is only replayed
   there; the same idea under the current set is a new spec and a new counted trial. Rule sets are
   owner-only and frozen once in the config. Screen rule set 3 (DX95) keeps set 2's gates and costs
   the books differently: a no-trade band of 25% of an equal slot, each ETF's measured cost with a
   2 bp floor, a 2x cost line shown and not gated. Screen rule set 4 and review rule set 5 (DX195,
   DX212) add five rules: cash is charged in full; an old method plus a switch must beat itself
   without the switch (`switch:` in the spec); a target of zero is sold in full; a card's earlier tries
   count but never help; the review's equal-weight book holds only funds listed that day. Guide:
   `docs/guides/strategy_pool_workflow.md` ("Gate rule sets").
4. `python -m alpha_research.review run <manifest>` — runs QC preflight, a vectorized
   backtest (the screen), an **integer-share replay on the native engine at design and
   first-live capital** (the promotion numbers, `replay.json`, D7), walk-forward segments, PSR/DSR/MinBTL/bootstrap CI, cost (1×/2×/3×) and
   parameter (±20/40%) sensitivity, correlation vs active pool, equal-weight baseline,
   the **raw Sharpe against cash** beside a same-beta SPY hold, which opens every
   strategy report (`raw_sharpe.json`, DX93, display only), a **comprehensive performance suite** (`performance.json`: Sortino/Calmar/CAGR/VaR/
   CVaR/tail ratio/monthly+yearly tables/alpha-beta vs benchmark), an **independent
   event-driven reconciliation** of the engine (`engine_reconciliation.json`), and a
   QuantStats tear sheet when available; auto-renders both the chart-embedded
   `02_BACKTEST_REPORT.md` and the presentation-grade `03_PROFESSIONAL_REPORT.md`
   (return-vs-buy&hold with the largest exposure changes marked and a strip of every trade day,
   drawdown, parameter stability, seasonality
   decomposition, skew/kurtosis distribution, multi-index beta, rolling & vol-adjusted
   Sharpe, signal math, methodology/rigor, and a generated PM review); emits the artifact
   bundle under `data/backtest_runs/<run_id>/` and registers the pool entry (`strategy_pool`
   table). A strategy is just a node (a `build_weights` runner + a manifest) plugged into
   this one shared backtester — see `docs/guides/backtest_output_reference.md`.
   **Episode review (owner, 2026-12-12):** every backtest or re-read of a book zooms into its three worst
   drawdown stretches with the `event-study` skill (`python -m alpha_research.backtests.reporting.event_study`),
   never with a hand-made chart. An episode is discovery data: a change it suggests goes on a card, is tested on
   the other episodes, and counts as a trial if it changes a spec. Guide: `docs/guides/event_study.md`.
5. Promotion stays human: `python -m alpha_research.pool promote <id> --to paper --reason "..."`.
   Lifecycle: candidate → paper → live → retired (demotions allowed; retired is terminal).

## Adding Market Data

1. Add FRED series ID + metadata to the appropriate dict in `core/market_data_service.py`
2. Add instrument definition (tooltip) to `DEFINITIONS` in `dashboard/frontend/components/market_panels.py`
3. If new category, add to `CATEGORY_ORDER` in `dashboard/frontend/components/market_panels.py`
4. Test: `curl http://localhost:8000/api/market/overview | python3 -m json.tool`

For Parquet data lake: define tickers in `core/market_data_store.py`, map to file path, use Data Manager UI or `POST /api/data/pull`.

Hand-downloaded files (pysystemtrade, Ken French, AQR, Cboe; G106): a person downloads them on the owner's yes into
`data_lake/inbox/<source>/`, then `python -m alpha_research.quant_data.pipelines.ingest_<source>` and
`python -m alpha_research.quant_data.verify_<source>` (PASS / WARN / FAIL per check). The code has no network path.
AQR's and Cboe's terms forbid redistribution: their files and values stay in the git-ignored lake. VIX futures (Cboe
settles, `cboe/futures_chain/vx/1d`) and the six VIX ETPs (`ingest_etf_bars --universe vix_etp`, then `verify_vix_etp`;
own dataset and sign-off) came with G117. Guide: `docs/guides/local_file_ingest.md`.

Daily flow features from the CME 1-minute bars (G135): `python -m alpha_research.quant_data.futures.flow_features build`
writes `features/futures/flow_daily/cme/1d`, then `python -m alpha_research.quant_data.verify_futures_flow`. Read it with
`flow_features.read_table` (refuses ZQ, SR3, SDA). Row *t* is complete at 17:00 New York, after the cash close. Signed off WARN
2026-12-14 (DX139) for 12 roots; ZQ, SR3, SDA not. Report: `docs/data/history/2026-12-14_cme_daily_flow_verification.md`.

Daily analyst-consensus snapshot (DATA-5, DX153): `python -m alpha_research.quant_data.pipelines.ingest_earnings_estimates`,
then `python -m alpha_research.quant_data.verify_earnings_estimates`; no model call, companies in
`config/universe/earnings_watch.yaml`. Append-only, a missed day stays a gap. Match forecasts by `period_end`, never by
Yahoo's period label. The scheduled job runs from its own clone (`~/PA Investment/Invest_strategy_jobs`, never edited;
`scripts/setup_earnings_watch.sh update` after a merge that touches it). Not signed off. Guide: `docs/guides/earnings_watch.md`.

## Project Management (Notion) (MANDATORY)

Goals, priorities, owner decisions and progress live in the owner's private Notion **"PA Investment —
Project Hub"** (https://app.notion.com/p/40004b45ecf38194bb98f74957bc80a7), not in this repo. It holds
Objectives & Key Results (gates G0–G5, dashboard/data milestones), four project pages (Workstreams:
RF research factory, DASH portfolio dashboard, FLEX Flex/IBKR data, KNOW knowledge studies), Work Items
(one per work package, with an ID such as `WP-1.2`, `DASH-A7`, `FLEX-P0.2`, `KNOW-3`, `TRACK-A`),
Decisions, and Weekly Reviews. Use the Notion connector (desktop app / claude.ai), or in a terminal
session `claude mcp add --transport http notion https://mcp.notion.com/mcp` then `/mcp` to sign in.

**Before work (every new session or task):** read the hub's "Waiting on me" and "New initiatives",
the project page for your workstream, and the Work Item you are about to work on. Notion edits by the
owner (status, priority, Decision needed, Decisions) override EXECUTION_PLAN.md and older docs. If the
connector is unavailable, say so and ask before relying on older docs.

**While working, update the right place in Notion, sized to the change:**
- Start a work item → Status *In progress*; open a PR → *In review* + PR number in "PRs" + "PR links";
  merged → *Done* + "Last synced" date + one-line dated note. A PR title and branch carry the item ID.
- Something only the owner can decide or do → tick "Needs owner decision" and write "Decision needed".
- A new owner decision → a row in **Decisions** (ID, date, decision, source).
- New work nobody planned → a Work Item with Status *Proposed* in the right workstream (the owner
  accepts it by moving it to *Not started*).
- Small changes (typo, comment, one-line fix) need no item of their own: add a dated note to the
  related Work Item instead.
- Never write account data, credentials or the compliance list into Notion.

A scheduled task (`weekly-notion-project-sync`, Saturdays 09:00) re-syncs PR states and writes the week's
Weekly Review snapshot; the hub's live sections always show the current state. A SessionStart hook
(`scripts/session_start_notion.sh`) prints this reminder at the start of every session.

## Data Work Tracking (MANDATORY)

Data-layer work (ingestion, verification, sign-offs, known issues, vendor anomalies) is
logged in `docs/data/DATA_TRACKER.md`, **not** in the strategy tracker. That file is
generated from the append-only `docs/data/ledger.jsonl` — never edit either by hand.

- Ingest pipelines and verification scripts record their own events (`tracker.record_ingest` /
  `record_safely`); new pipelines and verifiers must do the same.
- A scheduled job in the jobs clone records to a spool outside git (`DATA_TRACKER_SPOOL`);
  `python -m alpha_research.quant_data.tracker fold` copies new spool events into the ledger, in a work branch.
- Everything else goes through the CLI: `python -m alpha_research.quant_data.tracker
  {note,signoff,issue,vendor,resolve} <dataset> ...` (dataset = lake slug, e.g.
  `databento/futures_chain/cme/1d`). Long narratives go in `docs/data/history/` and are
  linked with `--ref`.
- Pre-commit (`check-data-tracker`) fails if the rendered file is out of sync with the ledger.

## Research Work Tracking (MANDATORY)

Any work — code, fixes, analysis, or discussion — that directly addresses topics covered in `alpha_research/research/` **must** be logged with a timestamp, regardless of which files are actually modified. This includes:

- Fixes or changes to `alpha_research/{backtests,review,portfolio,execution}/`, `dashboard/backend/`, etc. that are motivated by a research finding or strategy requirement
- Conversations or analysis that resolve open questions in a strategy doc
- New signals, parameter changes, or risk rule adjustments tied to a research strategy

**Where (G220, owner decision DX172, 2026-12-21):** each PR writes its own entry file,
`alpha_research/research/tracker/<YYYY-MM-DD>_<ITEM>_<branch>.md`, so no two PRs edit the same tracker file. Start it with
`python -m alpha_research.research_tracker new <ITEM> --session <who> --title "..."`. The history up to 2026-12-21 is the
frozen `alpha_research/research/STRATEGY_TRACKER.md`: never edit it (its hash is pinned; pre-commit, the unit suite and
audit check 7 refuse a change). Guide: `docs/guides/research_tracker.md`.

**Format — one or more entries in that file:**
```
### YYYY-MM-DD — <ITEM>: <short description> (<who>)
- What changed / what was discussed and why
- Files modified (if any; write "discussion only" if no code changed)
- Status: [IN PROGRESS | COMPLETE | BLOCKED]
```

**Rules:**
- Edit only your own PR's entry file. A later PR that adds to an older entry writes its own file.
- If creating a new file under `alpha_research/research/`, add the creation date and author context in the file header.
- Do not batch multiple days of work into a single entry.
- The tracker is the source of truth for all research-related history. Read it as one chronological view with
  `make tracker` (or `python -m alpha_research.research_tracker show --since D --grep X`).
- An open branch that still appends to `STRATEGY_TRACKER.md`: `python -m alpha_research.research_tracker migrate-branch --commit`.

## Workflow Changes: Keep Docs and Files in Step (MANDATORY)

Owner, 2026-12-05 (DX81): whenever a work process changes, the same piece of work also brings every related
document and file up to date. A process is a research step, a deliverable format, a gate or review procedure, a
team routine, a CLI, a schedule, or a folder or naming convention. The change is not done until:

- **Guides and designs say the new thing.** Update the guide under `docs/guides/` or the design under `docs/plans/`
  that describes the process; write the guide if none exists.
- **Instructions agree.** Update `CLAUDE.md` (commands, architecture map, the mandatory sections) and every skill
  under `.claude/skills/` that encodes the old process.
- **Templates and indexes follow.** Templates (for example `knowledge/studies/TEMPLATE.md`), generated indexes and
  `docs/repo_layout.md` match the new process; regenerate what is generated.
- **Files sit where the convention says.** Move or rename with `git mv`, fix every link, and leave no orphan,
  duplicate or stale copy.
- **Rules kept outside the repo have a repo copy.** A rule that lives in a team manual or a scheduled-task prompt is
  mirrored in a repo guide in the same change, so the repo is never behind.
- **Trackers carry it.** The PR's research tracker entry file or the data ledger, the Notion Decisions row and the Work Item note.
- **Old text does not contradict.** Remove superseded text or mark it superseded with the date.

Every PR that changes a process lists the documents it updated in its description ("Docs updated: ..."), or says
why none needed it. Where a convention matters, add a check (pre-commit, audit, CLI refusal) and not only a note.

ML studies: the process and the deliverable format are in `docs/guides/ml_research_process.md` (DX69, DX79, DX80);
the pages are built by the shared builder, schema and commands in `docs/guides/ml_deliverable_builder.md` (G51).

## Knowledge Base (Learning & Study Platform)

The `knowledge/` directory is a **separate space** from formal research (`alpha_research/`)
for learning, exploration, and hypothesis generation. `alpha_research/` is rigor-gated
(manifest → review → DSR gate → PM review → pool); `knowledge/` is not.

```
knowledge/
├── README.md  QUICK_REFERENCE.md  GET_STARTED_QUICK.md  FIELDS.md  TICKERS.md
├── brain/                      # Concept/verdict KB — the durable, indexed core
│   ├── CONCEPTS.md  VERDICTS.md  INBOX.md  CAPTURE.md  HOWTO.md
│   └── concepts/CONCEPT-NNN-*.md
├── domains/                    # Domain KBs
│   └── KNOWLEDGE_{FX,EQUITY,MACRO,VOL}.md
├── papers/                     # Paper notes (read-to-learn) + INDEX.md
├── reports/                    # Practitioner report library (read-industrial-report)
│   ├── {year}/{month}/{topic}_{house}_{slug}_{date}.md
│   └── INDEX.md  IDEAS.md  LEARNING_ROADMAP.md
├── books/                      # Book chapter notes
│   └── {date}_{book}/notes/chXX_notes.md
├── studies/                    # Dated topic investigations (cross-field) + INDEX.md (generated)
│   └── {date}_{topic}/{README,FINDINGS_LOG}.md + study.yaml + notebooks/ + data/
├── fields/                     # Field primers only — taxonomy RETIRED
│   └── {field}/{README.md,studies/,notebooks/,data/}
├── sources/                    # Source PDFs of books and papers
├── shared/                     # viz_helpers.py + notebook templates + study_dashboard/
│                               #   (importable as knowledge.shared.*; study report template)
├── tutorials/                  # Numbered platform tutorials (00_getting_started … 08)
└── skills/                     # market-study (not harness-loaded — see .claude/skills/)
```

**Study registry:** every dated study folder has a `study.yaml` (question, status, data cutoff,
inputs and their check status, report, linked IDEAS cards, verdict, next step; schema in
`knowledge/studies/TEMPLATE.md`). `python -m knowledge.shared.study_registry {list,show,check,index}`;
`INDEX.md` is generated, and pre-commit (`check-study-registry`) enforces the schema, the 2025-09-30
exploratory cutoff (DX42; unless `cutoff_override`), reciprocal IDEAS links and INDEX sync, and that a
`kind: eda` folder has its card, `eda_plan.md` and `eda.md`, and a `kind: literature` folder (G140) its scored `reading_list.md`.

**Integrity:** `brain/` and `reports/IDEAS.md` are machine-indexed into
`data_lake/brain.sqlite` by `alpha_research/kb_index/` and guarded in
`.pre-commit-config.yaml` by `scripts/check_brain_integrity.py` and
`scripts/check_ideas_integrity.py`. Rebuild with `python -m alpha_research.kb_index.index --build`.

**Philosophy:**
- **Process-driven and logical** — Material understanding is systematic: extract structure, identify key claims, condense knowledge points rigorously
- **Quant researcher focus** — Target audience is a quantitative researcher. Cover frontier methodologies, market microstructure, portfolio theory, factor models, and adjacent fields
- **No rigor gates** — No statistical thresholds or PM review. Fast iteration and learning-focused
- **Lightweight docs** — Simple findings.md instead of formal proposals

**Reading-Type Protocols:**

*Books:*
- Track content progression and the author's central argument arc chapter by chapter
- Extract technicalities (formulas, methods, frameworks) and draft structured documentation to maintain context across sessions
- Produce key notes: concepts encountered, how they build on each other, and what the author is ultimately trying to convey

*Articles / Papers:*
- Identify the core focus, narrative, and central claim
- Suggest concrete ways to validate or challenge the author's perspective (data, replication, alternative methodology)
- Note data sources, methodology choices, and replication potential

**Material Scoring (apply to all related materials surfaced during reading):**

| Dimension | Description |
|-----------|-------------|
| Credibility (1–5) | Author reputation, publication venue, methodology soundness |
| Relevance (1–5) | Direct applicability to quant research and the current research scope |
| Actionability (1–5) | Can findings be implemented, tested, or studied concretely? |

Only materials scoring ≥ 3 in all three dimensions warrant deeper follow-up.

**Paper notes:** when writing paper notes, explicitly check whether the paper's findings
contradict, expose issues in, or validate existing strategy code, signals or notebooks in the
codebase, and flag any discrepancy directly in the note.

**Directory structure:**
- Book chapter notes live under `knowledge/books/<date>_<book>/`
- Topic investigations live under `knowledge/studies/<date>_<topic>/`
- Each study folder is organized as:
  ```
  {date}_{topic}/
  ├── notes/          # chXX_notes.md files (one per book chapter)
  ├── notebooks/      # .ipynb files + *_assets/ dirs
  ├── paper_notes_*.md
  ├── reading_queue.md
  ├── FINDINGS_LOG.md
  └── (briefings, book maps, data files at root)
  ```
- Example: `knowledge/books/2026-03-26_fixed_income_relative_value_analysis_2e/`

**Markdown math rendering:**
- All markdown notes must use standard LaTeX delimiters: `$...$` for inline, `$$...$$` for display math
- Review every markdown file you produce and fix math formatting before considering the work complete

**Leverages existing infrastructure:**
- Data: `quant_data/`, `market_data_store`, `market_data_service`
- Skills: `data_fetcher`, `read-to-learn`, `read-industrial-report`, `explain-mechanism` (`.claude/skills/`)
- Notebooks: complements the tutorials in `knowledge/tutorials/`

**ML studies** follow `docs/guides/ml_research_process.md`: stage A (ML EDA), stage B (model validation), stage C
(result evaluation), then the results page (DX79, DX80).

**Migration to research:** when a study shows promise, capture it as an IDEAS card
(`knowledge/reports/IDEAS.md`), then follow the formal path in "Strategy Pool & One-Call Review"
above (proposal → weights-contract runner → manifest → review).

## Working Style (zelin-mode, always on)

The owner's working style is loaded into every session (TOOL-6). CLAUDE.md, the research
philosophy and the Notion decisions (DX rows) win over anything in it — scheduled research
autopilot runs keep running without asking (DX11).

@.claude/skills/zelin-mode/SKILL.md
