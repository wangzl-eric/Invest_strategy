# Execution Plan v2 — Next-Gen Research Factory

> **Version 2 · 2026-10-01** · Owner: Zelin (solo decision-maker) · Drafted with Claude from a
> five-part read-only audit of the repo, an owner Q&A of ~60 decisions, and line-level
> verification of every finding cited below.
> **Supersedes the v1 roadmap (2026-06-12).** v1's Phase 1 deliverables (manifest contract, PIT
> layer, QC preflight, one-call review, pool registry) remain the foundation; v1 Phases 2–4 are
> re-planned here (status map in §9). The origin brief (`next_gen_investment_plan.md`) still holds
> where not overridden.
> **Executing agent:** each work package (WP) ships as one or more small PRs (≤ ~400 changed lines
> of code each). Start a WP only when the owner says so. Read §2 before every WP.
> **Amended 2026-11-11 (owner decision DX31, Notion):** no paper trading, and no D18 canary, until
> a strategy has passed the formal review gates unforced and the owner promotes it to paper. The
> affected places are marked: D18 in §1, Phase 5 in §4, the timeline in §5.
> **Precedence:** numbers → `alpha_research/research/factory/factory_config.yaml` (v2) wins;
> decisions → §1 of this file wins; principles → `alpha_research/research/RESEARCH_PHILOSOPHY.md`
> until `PLAYBOOK.md` replaces it (WP-2.6).

---

## 0. Why v2 — verified findings (2026-10-01)

The owner's investment process, simplified: **signal generation → signal aggregation → backtest**.
Phase 1 built a rigorous *strategy-level* gate, but the audit found:

1. **Compliance breaks the v1 roadmap.** Only instruments on the owner's personal-trading
   compliance list (plus futures/options on listed ETFs/indices, pending broker permissions) are
   tradable. The only pool candidate, `sector_rotation_v1`, trades SPDR sector ETFs that are not on
   the list; v1's MTUM rotation, FX ETFs and commodity micro futures are not tradable either. v1
   predates the compliance confirmation (2026-09-28).
2. **The signal layer barely exists.** No standalone signal object (scores are computed inside
   runners and discarded), no IC / decay / turnover evaluation, and the weights contract only passes
   close prices + PIT macro. 46 mechanisms in `knowledge/reports/IDEAS.md`, 0 tested. Legacy
   `SignalBlender`, `compute_features` and `PortfolioBuilder.compute_signals` crash.
3. **Validation fails open.**
   - `quant_data.api.get_data` silently truncates history (DFF returns 60 rows; SPY/TLT/GLD start
     in 2024). 26 tickers this plan needs are not in `ticker_map`, so `get_data` raises for them.
   - The DB URL is CWD-relative (`sqlite:///./ibkr_analytics.db`): every worktree silently gets its
     own empty DB. `experiment_ledger` has 0 rows; trial-ledger failures only log a warning.
   - Gates test absolute Sharpe only: `sector_rotation_v1` has PSR 0.999 but alpha vs SPY of
     −0.57%/yr. Only PASS/REVISE verdicts exist. Nothing reads `factory_config.yaml`.
   - ~21 unit tests fail on the current branch; the fix (`ee99905`) sits on an unmerged branch.
4. **Aggregation and execution are prototypes.** The optimizer hard-codes `sum(w) == 1`; there is no
   allocator, integer sizing or instrument master; the IBKR order path uses a wrong `placeOrder`
   signature; daily ops, reconciliation and heartbeat do not exist.
5. **The process is heavy and throughput is zero.** No strategy-research commit since 2026-06-17;
   the last idea produced 3,133 lines of stage documents before a 279-line backtest — negative even
   gross — killed it.

**Goal (6 months, 2026-10 → 2027-03):** a research factory that is *signal-first,
compliance-native and honestly gated*; run four ETF-executed tracks through it (promote or KILL
honestly); start the unattended paper-trading clock. **Success = the factory runs honestly — not
"a strategy must pass".**

---

## 1. Decisions (D-series v2, owner-approved 2026-10-01)

| # | Decision | vs v1 |
|---|---|---|
| D1 | Pool store: YAML manifests in git + SQLite state. No MLflow. | kept |
| D2 | Data: Databento CME (GLBX.MDP3, included plan) + yfinance / FRED / Cboe CSVs (Stooq dropped 2026-10-18: it now blocks scripted downloads). **Budget $0/month.** CME futures and options are **signal inputs** until compliance clears them. | revises D2 |
| D3 | **Tradable = local compliance list ∩ committed core pool** (40–60 ETFs, chosen by a pre-committed rule). ETFs are long-only; shorts only via futures/options (Phase 6). Non-tradable instruments are signal inputs only. The full compliance list is never committed. *(New specs since G184: universe version 2, `factory_config.yaml` → `universe_rules`; DX144, DX159, DX163.)* Tracks: **A cross-asset trend → C Treasury duration → B commodity-ETF carry → D equity sleeve**; derivatives in Phase 6. `sector_rotation_v1` retires. | replaces D3 |
| D4 | Daily ops: idempotent scripts + macOS launchd on the owner's Mac + IB Gateway + IBC; email alerts; heartbeat-on-silence. | kept, extended |
| D5 | Dash: no new features in this plan; reporting via email digest + markdown run reports. | replaces D5 |
| D6 | Two contracts: **signal** `signal_fn(bundle, params) → scores[date × instrument]` and **weights v2** (`trade_universe` vs `signal_inputs`), composed by a generic composite runner. v1 manifests keep working via an adapter. | replaces D6 |
| D7 | Engines: vectorized `review/engine.py` = screening; the native event-driven engine = **executable replay that produces promotion numbers**. Backtrader layer, `builder.py`, `walkforward.py` are deleted. | replaces D7 |
| D8 | Cerebro deleted (was frozen). Idea intake = IDEAS cards + owner selection. | replaces D8 |
| D9 | Research unit = **signal**. A **quick screen** precedes any proposal; screen trials count toward DSR through signal families. | new |
| D10 | Gates: **marginal contribution first** — spanning alpha t ≥ 1.96 vs [benchmark, EW baseline, active pool]; **DSR tiered by pre-declared evidence tier** (documented ≥ 0.80 / novel ≥ 0.95); standalone Sharpe kill 0.3; 18-month embargo; quick screen passes at BH-adjusted p ≤ 0.067 (≈ t ≥ 1.5). | new |
| D11 | Execution convention: signals after the close, fills at the **next open (MOO)**; daily check + no-trade band. | new |
| D12 | Aggregation: within a strategy — simple combination (EW z-score or trailing-IC weights shrunk to EW); across strategies — ERC with Ledoit-Wolf, 10% vol target, risk contribution ≤ 40%, gross ≤ 1.5×. Mean-variance only as a challenger. | new |
| D13 | Risk: portfolio drawdown tiers −10% → halve gross, −20% → flatten + owner review; strategy −15% → review. Idle cash in BIL/SGOV with cash yield modelled; Sharpe on excess returns. | new |
| D14 | Capital: design $100k; first live ≈ $50k (paper book NAV $50k); executability reported at $25k / $50k / $100k. | new |
| D15 | Owner capacity 5–10 h/week; Claude implements; small PRs. WIP: quick-screen queue ≤ 3, one formal candidate in flight. Weekly email digest on Saturday morning (owner's local time). | new |
| D16 | Persona agent teams (research + knowledge playground) retire → three skills (`idea-card`, `quick-screen`, `adversarial-review`). Canon collapses to `PLAYBOOK.md` + `factory_config.yaml` + `STRATEGY_TRACKER.md` (plus DATA_TRACKER/SOP and this plan). Legacy code is deleted (git history keeps it). | new |
| D17 | ML: evidence first — ML is just another `signal_fn` (purged CV, PBO, out-of-sample predictions only). News: free sources (GDELT, free API tiers) archived forward; no news signals until history accrues. | new |
| D18 | ~~Ops canary: if no research strategy has passed by Feb 2027, a vol-targeted risk-parity canary on the core pool runs the paper loop (ops validation only; never registered in the pool).~~ **Superseded 2026-11-11 by DX31:** no canary; the paper loop starts only when a strategy has passed the gates unforced and the owner promotes it to paper. | superseded |
| D19 | Taxable account: report the short/long-term gain mix; no tax optimisation in this plan. | new |
| D20 | Costs: IBKR Fixed commission model by default (conservative) until the owner confirms Fixed vs Tiered. | new |

---

## 2. Conventions for the executing agent (read before every WP)

1. Environment: `conda activate ibkr-analytics && export PYTHONPATH=.`; run from the repo (or worktree) root.
2. Branching: until the data branch merges into `main`, WP branches start from
   `reports-idea-library`. One WP part per branch; PRs ≤ ~400 changed lines of code (pure deletions
   may be larger); every PR description carries a short summary and the acceptance checklist.
   Never commit data files while a Databento backfill is still appending to `docs/data/ledger.jsonl`.
3. Shared state: from WP-0.0 on, the DB, `data_lake/` and `data/backtest_runs/` resolve to the main
   checkout (via the git common dir), so worktrees share one ledger, pool and lake. Before WP-0.0
   lands, run reviews from the main checkout only.
4. Every PR ends with `make lint && make test` green (the baseline is green only after WP-0.0). New
   modules ≥ 70% line coverage (`pytest --cov=<module>`). Tests use the `tests/conftest.py`
   fixtures (`test_db` for SQLite).
5. Layering: `core/` imports nothing internal; `alpha_research/` imports `core/`; `dashboard/` may
   import both.
6. Look-ahead: signals and weights at *t* use only data *available* at or before *t* (availability
   time, not reference date). Never pre-shift. Every new feature or signal gets a
   truncation-invariance test (template: `tests/unit/test_sector_rotation_strategy.py::
   test_no_lookahead_truncation_invariance`).
7. Tracking: research work → `alpha_research/research/STRATEGY_TRACKER.md` (one entry per session);
   data work → `python -m alpha_research.quant_data.tracker` (never hand-edit
   `docs/data/DATA_TRACKER.md` or `ledger.jsonl`).
8. Public repo: never commit the compliance list, employer names, account IDs, statements,
   NAV-bearing notebook outputs or credentials. Check staged files before every commit. Secrets go
   through `core/config.py` + `.env`.
9. Gates and risk limits are owner-only: no agent edits `gates`, `kill_thresholds` or `risk_limits`
   in `factory_config.yaml`, or a manifest's promotion rules, except as an owner-approved change
   with a tracker entry.
10. If a WP forces a decision not covered in §1, stop and ask the owner.
11. Do not add MLflow (D1) or a second backtest engine (D7); extend in place.

---

## 3. Target architecture

### 3.1 Three stages → eight layers

```
L0 Tradability & compliance (local list ∩ core pool; signal inputs unrestricted)
L1 Data (verified ingest → one PIT research facade → read-time verification gate)
L2 Idea funnel (reports / papers → IDEAS cards → owner selects)
L3 Signals (PIT feature functions → signal_fn → evaluation battery → quick screen)   ← signal generation
L4 Construction (within: combine signals + construct; across: ERC allocator)        ← signal aggregation
L5 Validation (vectorized screen → formal review + v2 gates → executable replay)     ← backtest
L6 Pool & portfolio (lifecycle, correlation matrix, DAC, portfolio replay vs 60/40)
L7 Operations (daily paper run → reconciliation → shadow book → health → email)
   └ feedback: ledger / FDR, graveyard, verdicts written back to IDEAS status, decay → new ideas ──► L2
```

### 3.2 Where the owner's framework lives

| Framework element | Home |
|---|---|
| Sell-side / paper distillation, native ideas | L2 IDEAS cards |
| Stocks, indices, futures, options, volume, news | L1 facade kinds: `etf_bars` (OHLCV incl. volume), indices and the ^VIX family (signal-only), `futures_curve`, `option_features`, `events`, `news` |
| Basic processing, feature engineering | L3 PIT feature functions (pure, truncation-tested); heavy derived datasets (curves, option surfaces) materialised into the lake in L1 |
| ML models | L3, as one more `signal_fn` (WP-2.7) |
| Discrete direction vs continuous indicator | `SignalManifest.kind = direction / continuous / gate` |
| Portfolio optimisation → buy / sell / hold | L4 construction + allocator → `sizing` (integer shares) → L7 orders |
| Backtest (return, Sharpe, drawdown) | L5 screen → review → replay |

### 3.3 Key contracts

- **TradableRegistry** (`core/universe.py`).
  - Local file `config/local/tradable_instruments.yaml` (gitignored), generated by
    `scripts/build_tradable_registry.py --pdf <local path>`; stores ticker, region, asset class and
    name only — never internal IDs or ISINs.
  - Index rows are recognised by the asset-class column (some index rows carry region `USA`).
  - Intersected with the committed `config/universe/core_etfs.yaml`.
  - Since DX38 (2026-11-16, UP-5) the core pool is the **theme pool**: rule version 2, one ETF per
    theme, 104 picks (the 28 version-1 picks frozen) plus cash. ETFs off the exempt list are
    tradable with a **30-day minimum hold**, per lot, FIFO, in calendar days, enforced by the
    vectorized screen, the native engine and the replay (`alpha_research/backtests/hold.py`). Which
    picks carry the hold is worked out at run time and never written down.
  - Derivative status: ES/NQ/RTY + MES/MNQ/M2K and SPX/XSP/RUT/NDX/VIX options →
    `pending_permissions`; ES futures options → `pending_compliance`; ZN/ZQ/SR3 and commodity
    futures → `signal_only`.
  - Without the local file, paper/live layers fail closed; unit tests use a synthetic fixture.
- **Shared roots.** DB, `data_lake/` and `data/backtest_runs/` resolve to the main checkout root
  (git common dir), overridable by environment variables.
- **Research facade** `quant_data/research.py: load(kind, ids, start, end, research_clock)`.
  - Lake-only, PIT by availability time by default.
  - Refuses unverified datasets unless `allow_unverified=True`; stamps the verification id on the
    returned frame.
  - `research_clock` is the embargo cutoff: every input is hard-truncated by availability time.
  - Tickers come from the TradableRegistry and declared signal inputs, not `ticker_map` strict mode.
- **SignalManifest** + `signal_fn(bundle, params) → DataFrame[date × instrument]` (new package
  `alpha_research/signals/`).
  - Fields: `signal_id, family, idea_ids, evidence_tier (documented | novel), kind,
    scope (time_series | cross_sectional), primary_horizon, inputs, target_universe, params,
    n_trials`.
  - Output is unshifted; scores persist to `data/signal_runs/<id>/<spec_hash>/scores.parquet`
    (gitignored).
- **Evaluation battery** (`signals/evaluate.py`).
  - Forward excess returns measured from the **t+1 open**, h ∈ {1, 5, 21, 63}; **only the
    pre-declared `primary_horizon` gates**, the rest are diagnostics.
  - IC / rank-IC t-stats: Newey-West (lag = h) on the daily IC series, plus a non-overlapping
    subsample as a robustness check.
  - Also: decay and half-life, score autocorrelation and implied turnover, quantile spreads
    (gross / net), long-flat and top-k-vs-EW returns, regime-split IC, incremental IC and spanning
    regression vs naive baselines (EW, inverse-vol, 12-1 momentum). The embargo window is excluded.
- **StrategyManifest v2.**
  - `trade_universe` (must be tradable) separate from `signal_inputs`.
  - New blocks: `signals`, `combine {ew_z | ic_weighted(lookback, shrink)}`,
    `construct {ts_vol_target | xs_rank_topk | risk_parity, vol_target, caps, long_only, gross_max,
    no_trade_band, cash_instrument}`, `benchmark`, `idea_ids`, `evidence_tier`.
  - Generic runner `alpha_research/backtests/runners/composite.py:build_weights`; v1 manifests run
    through an adapter.
- **Verdicts:** `PASS | REVISE | KILL | NON_TRADABLE | FORCED | PROVISIONAL`. A ledger-write
  failure or a missing compliance list yields PROVISIONAL and leaves the pool untouched.

### 3.4 Statistical conventions (pre-committed; numbers live in `factory_config.yaml`)

- **Quick screen:** one-sided p from the HAC t-stat at the primary horizon; Benjamini–Hochberg
  across every signal spec of the same family in the ledger. Pass = BH-adjusted p ≤ 0.067
  (≈ t ≥ 1.5), beats the naive baselines, and IC half-life ≥ the rebalance period.
- **n_trials for DSR:** max(manifest floor, distinct strategy specs of the hypothesis) **plus** the
  number of distinct signal specs screened in each component signal family (conservative sum).
- **DSR tiers:** `documented` (≥ 2 independent out-of-sample studies of the same mechanism, with
  notes in `knowledge/papers/`) → DSR ≥ 0.80; `novel` → DSR ≥ 0.95. The tier is written to the
  ledger at card time and cannot change afterwards. Since 2026-12-13 (DX131, review rule set 4) the
  minimum-backtest-length gate of a new book is read at the same tier level; before that it stayed at
  0.95 for both tiers. Sharpe needed (15y daily, current DSR implementation):

  | trials N | DSR ≥ 0.80 | DSR ≥ 0.95 |
  |---|---|---|
  | 1 | 0.22 | 0.42 |
  | 3 | 0.45 | 0.66 |
  | 10 | 0.67 | 0.88 |
  | 20 | 0.76 | 0.97 |

- **Excess returns:** risk-free = FRED DTB3 (PIT, 1-day lag). Cash leg = actual BIL (2007+) /
  SGOV (2020+) returns. Financing for gross > 1 = rf + 1.5% (configurable).
- **Spanning alpha:** daily excess returns regressed (Newey-West OLS) on [strategy benchmark, EW
  baseline of the trade universe, every active pool stream]; t ≥ 1.96. With an empty pool, the
  first two only.
- **Replay vs vectorized:** report ΔSharpe; |Δ| > 0.15 → PROVISIONAL until explained in the
  verdict. Flag when the $50k replay Sharpe differs from the $100k one by > 0.1.
- **Trend sanity (Track A, pre-committed):** (i) the self-built naive CME long/short trend
  correlates ≥ 0.5 with DBMF/KMLM over 2019+; (ii) the ETF trend correlates ≥ 0.3 with the naive
  trend; (iii) the ETF trend's mean return in the worst 10% of 60/40 months is > 0 (crisis
  convexity).
- **Survivorship:** universes expand dynamically with inception dates and a historical-liquidity
  admission rule; closed ETFs cannot be recovered — the residual bias is stated in every report.
- **Calibration discipline:** any threshold change prompted by Track A results must land (with a
  tracker entry) before the next track's formal run.

### 3.5 Research flow (replaces the S0–S7 stage stack)

```
IDEAS card (owner picks) → quick screen (signal_fn + screen, ≤ 1 day, queue ≤ 3)
  → pass (BH p ≤ 0.067): 1-page proposal + adversarial-review (contradicting evidence + data assessment)
  → ≤ 2 formal review runs (embargo excluded) → final run (embargo unlocked, once)
  → owner promotes (pool promote) → paper → live gate
  every step writes the ledger; KILL → graveyard + IDEAS status write-back
```

---

## 4. Roadmap

### Phase 0 — Foundation (October)

**WP-0.0 Baseline** — *depends on: —*
- Cherry-pick `ee99905` (fixes ~21 failing unit tests; its 8 files are unchanged since the fork,
  so it should apply cleanly) and `22b36a6` (skills consolidation; small manual conflict in
  `.claude/skills/data_fetcher/SKILL.md`).
- `core/config.py`: shared roots for the DB, lake and run bundles (see §3.3).
- Remove the two dead `PostToolUse` hooks in `.claude/settings.json` (they call scripts at a path
  that no longer exists).
- Add `alpha_research.review`, `alpha_research.quant_data` and `alpha_research.signals` to the
  coverage scope.
- Once the Databento backfill finishes, and with owner approval, commit the pending data work
  (`quant_data/lake.py`, `scripts/verify_option_chains.py`, tests, tracker files) as its own PR.
- **Acceptance:** `make test` green; a review launched from a worktree writes its ledger row into
  the main DB.

**WP-0.1 Compliance gate** — *depends on: 0.0*
- `scripts/build_tradable_registry.py` (parses a local file only; tests use a synthetic fixture),
  `core/universe.py`, `config/local/` gitignored.
- Manifest: split `trade_universe` / `signal_inputs`. Review emits `NON_TRADABLE`.
  `pool.set_state('paper')` requires a tradable universe.
- **Acceptance:** re-running `sector_rotation_v1` yields NON_TRADABLE; `git grep` finds no list
  content or employer information.

**WP-0.2 Data read-path repair** — *depends on: 0.0*
- `get_data`: merge-append write-back (pattern: `core/market_data_store.py:_append_parquet`);
  cache validity checks start, end and inception; unsupported sources raise.
- QC: a start-side gap FAILs unless it matches the documented inception date.
- `git rm` the truncated, tracked cache fragments under `data/market_data/`.
- Lake readers: read-time verification gate (tracker state), verification id stamped on frames.
- Update the `data_fetcher` skill and the data-sources memory note.
- **Acceptance:** a regression test reproducing the DFF case gets full history; tracker events
  recorded.

**WP-0.3 Review fails closed** — *depends on: 0.0*
- Ledger failure → PROVISIONAL (pool untouched).
- `alpha_research/factory/config.py` loads `factory_config.yaml`; manifests may tighten, never
  loosen, its gates.
- Verdicts KILL / FORCED / PROVISIONAL; iteration cap 3; `--final` + `research_clock` implement the
  18-month embargo.
- `data_lineage.json` + `data_hash` (reuse `alpha_research/backtests/cache.py:SignalCache.compute_data_hash`);
  assert every declared data requirement is non-empty; formal NaN semantics (all-NaN row = hold,
  partial NaN = error) in both engines.
- Fix the PSR kurtosis term with known-answer tests.
- New ledger columns (`family`, `evidence_tier`, `idea_ids`) through a hand-written idempotent
  migration script (the repo has no Alembic).
- **Acceptance:** a review with empty macro inputs is stopped; review runs write ledger rows.

**WP-0.4 Gates v2 + realism** — *depends on: 0.3*
- Spanning alpha; tiered DSR; standalone Sharpe kill 0.3.
- Cash / financing legs and excess-return Sharpe (§3.4).
- Vectorized `t+1_open`: split close→open (not earned) from open→close, replacing the 2-bar shift.
- `cost_model.id` resolves to a real `CostModel` (IBKR Fixed default).
- **Acceptance:** known-answer tests; a before/after gate comparison report.

**WP-0.5a/b/c Deletions** — *depends on: 0.0* (grep every importer before deleting; lint/test
green; the dashboard still starts)
- **a** `backtests/builder.py`, `backtests/walkforward.py`, `backtests/event_driven/` (with
  `tests/unit/test_backtest_engine.py` and the related parts of `test_bugfixes.py` /
  `test_phase1_gates.py`), `strategies/auto_signals/`, `strategies/metadata.py` (with
  `dashboard/backend/attribution_engine.py`, `dashboard/backend/api/attribution_routes.py` and the
  re-export in `strategies/__init__.py`), `reporting/templates/`; rename `reconcile_event_driven`
  (it is a reference numpy loop, not an event-driven engine).
- **b** `alpha_research/cerebro/` with its dashboard router, panels and tests.
- **c** `execution/{strategy_runner,sim_broker}.py`, `portfolio/rebalancer.py`,
  `backtests/forward_pass/`, `scripts/run_paper_trader.py`, `quant_data/duckdb_store.py`, the
  polygon / ecb connectors, `features/features.py` FeaturePipeline, dead `research_routes`
  endpoints, duplicate test pairs, the repo-root `skills/`, empty files; rewrite `AGENTS.md`
  briefly.
- Pool hygiene: `sector_rotation_v1` → retired (non-tradable universe);
  `vol_conditioned_reversal` → graveyard; `equity_momentum` / `fx_carry` strategy folders renamed
  `_blocked`.

**WP-0.6 Team retirement + doc triage** — *depends on: 0.5*
- Archive `.claude/agents/*`, `knowledge/agents/` and the agent-deck / playground scripts.
- Every gate table becomes a pointer to `factory_config.yaml`.
- CLAUDE.md: architecture tree, real tracker path, agent-deck sections removed.
- Skills: drop references to `get_data` internals, polygon and cerebro.
- **Acceptance:** no dead paths; one gate table; IDEAS/brain integrity hooks pass.

### Phase 1 — Data rails (late October – November)

| WP | Deliverables |
|---|---|
| **1.1a ETF/FRED verified ingest** | `connectors/yfinance_etf.py` + `pipelines/ingest_etf_bars.py` (owner 2026-10-18: yfinance primary, Stooq dropped; IBKR sample cross-check after PR 22): raw OHLCV, dividends and splits stored separately, total return derived; dated raw snapshots with revision diff; QC (open within high/low); inception dates; ingest manifest + tracker. Universe `config/universe/etf_lake.yaml` (Track A + cash + commodity ETFs). FRED: the PIT lag-table series + DTB3, with lag metadata. |
| **1.1b Core pool selection** | Unverified stats pull for every US ETF on the local list → `scripts/select_core_etfs.py` applies the pre-committed rule (one per exposure bucket; inception ≥ 10y; ADV threshold) → `config/universe/core_etfs.yaml` reviewed in the PR → SOP sign-off for the core pool only. Also benchmarks (SPY, IEF), cash (BIL, SGOV) and signal-only inputs (SPDR sectors, DBMF/KMLM, ^VIX family, Cboe VX CSVs). |
| **1.1c Research facade** | `quant_data/research.py`; the review's default loaders switch to the read-only lake facade (no network in reviews). |
| **1.2 ES options verification + IV features** | As soon as the backfill finishes: run P3 (put-call parity, no-arbitrage, futures-settle alignment via `underlying_id`) and sign off. `quant_data/options/`: Black-76 IV (exercise style per parent from the 1.3 spec table); constant-maturity features (ATM IV30, 25Δ risk reversal, term slope, VRP, skew) written PIT to `data_lake/features/options/`. |
| **1.3 Futures specs + continuous + curve features** | `quant_data/futures/{contracts.yaml,spec.py,continuous.py}` for the 15 roots + micros: OI/volume-crossover rolls with a days-to-expiry fallback, active months (FUT-KI-3/4), Panama / ratio / unadjusted series + roll table. `quant_data/futures/curve_features.py`: carry, slope, curvature, roll yield (OI publishes next day — align by availability). Dollar-exact reconciliation tests for ES and CL. |
| **1.4 1-minute futures backfill** | Starts right after the options backfill: confirm $0 via `get_cost`, check disk (27 GiB free on 2026-10-01); shrink to c.0 or a subset of roots if short. SOP ingest; range-vol and overnight-gap features. |
| **1.5 Events & news** | Macro event calendar (FOMC / CPI / NFP release timestamps) into the lake. Survey GDELT and free news-API tiers (history depth, rate limits, PIT semantics); archive the chosen one forward daily (launchd, receipt timestamps). No news signals until history accrues. |

### Phase 2 — Signal factory (November – December)

| WP | Deliverables |
|---|---|
| **2.1 Signal contract** | `alpha_research/signals/{spec,bundle,store,registry,features/}`; parametrised truncation-invariance test over every registered feature and signal. |
| **2.2 Evaluation battery + screen CLI** | `python -m alpha_research.signals screen <signal.yaml>` → `signal_eval.json` + a one-page markdown verdict; ledger rows per family, FDR, evidence tier. Port the fold-IC logic of `run_signal_research_ml`, then delete the legacy `strategies/signals.py`. |
| **2.3 Construction / combination + composite runner + manifest v2** | `portfolio/{construct,combine}.py`: cross-sectional z-score / rank, per-asset vol targeting, asset-class risk parity, caps, long-only, no-trade band, idle cash to BIL/SGOV, gross ≤ 1.5×. Combination weights count toward `n_trials`. |
| **2.4 Idea funnel + three skills** | IDEAS card fields (`tradable_via`, signal sketch, data needs, predicted correlation family, `evidence_tier`, lifecycle status) with integrity-check and `kb_index` updates; a queue-view CLI; skills `idea-card`, `quick-screen`, `adversarial-review`; `read-industrial-report` and `read-to-learn` also emit card fields. |
| **2.5 Weekly digest** | Move `NotificationService` to `core/`; `scripts/weekly_digest.py` + launchd (Saturday morning, owner's local time): pool states, ledger totals per family, FDR, quick-screen results, open data issues, paper ops (later). |
| **2.6 PLAYBOOK** | Written only **after** the new flow runs: `PLAYBOOK.md` (principles + process + commands + artifacts). Archive `RESEARCH_PHILOSOPHY.md`, `docs/guides/alpha_factory_workflow.md`, `docs/guides/strategy_pool_workflow.md`, `next_gen_investment_plan.md`, `alpha_research/research/framework_audit/`, etc. |
| **2.7 ML scaffolding** (optional, after Track A) | `cpcv_split` with purge/embargo + PBO; an ML `signal_fn` template (ridge / rank models, purged walk-forward, out-of-sample predictions only); YAML model cards. |

### Phase 3 — Executable replay (December)

| WP | Deliverables |
|---|---|
| **3.1 Instrument master + sizing** | `core/instruments.py` + `config/instruments.yaml`; `portfolio/sizing.py`: weights → integer shares with a no-trade band and minimum-commission drag; granularity report at $25k / $50k / $100k. |
| **3.2 Native engine inside the review** | Expose the engine's existing `exec_prices` in `native/api.backtest_weights`; pass opens with `execution_delay=1` (MOO). Integer shares, IBKR Fixed costs, cash and financing legs. Fix the duplicate-order bug for delay ≥ 2 and the O(n²) target lookup. Promotion numbers = replay at $100k; also report $50k. |
| **3.3 Throughput** | Per-stage timings in run artifacts; parallel sensitivity reruns; a no-tearsheet sweep mode. |

### Phase 4 — Four tracks (December – March, serial)

| Track | Trades (core-pool ETFs) | Signal inputs | Construction / benchmark / start |
|---|---|---|---|
| **A Cross-asset trend** (first end-to-end) | Equity indices (SPY/IWM/EFA/EEM/EWJ…), rates (SHY/IEF/TLT), TIP, credit (LQD/HYG/EMB), commodities (GLD/SLV/DBO/CPER/DBA/GSG) | Multi-speed EWMAC + breakout | Per-asset vol target + asset-class risk parity, long/flat, idle cash in BIL/SGOV; §3.4 trend sanity checks; from each ETF's inception (cover 2007–08 where possible) |
| **C Treasury duration** | SHY/IEI/IEF/TLT/ZROZ/TIP/BIL | FRED curve (PIT), ZQ/SR3-implied path (by availability), ZN trend, carry + roll-down | Rotation across durations; benchmark IEF; start as A |
| **B Commodity-ETF carry** | USO/USL/BNO, UNG, GLD/IAU, SLV, CPER, CORN/SOYB/WEAT, DBA | CME curve carry, slope, roll yield | Long/flat timing + risk parity; benchmark EW commodity ETFs; from 2010-06 |
| **D Equity sleeve** | QUAL/USMV/VLUE, IWD/IWO/IWN, EFA/EEM/EWJ/VGK/INDA… | SPDR sector signals (input only), momentum, ES-options IV/VRP gate | Cross-sectional top-k; benchmark SPY; start as A |

Each track: card → quick screen → proposal + adversarial review → formal review → final run →
owner decision. The final tickers come from the core pool (WP-1.1b).

### Phase 5 — Portfolio and paper loop (January – March)

> **Amended 2026-11-11 (DX31):** 5.2–5.5 have no calendar date. They start when a strategy has
> passed the formal review gates unforced and the owner promotes it to paper. The canary is
> cancelled. 5.1 is not affected.

| WP | Deliverables |
|---|---|
| **5.1 Allocator** | `portfolio/allocator.py`: ERC + Ledoit-Wolf, 10% vol target, risk contribution ≤ 40%, gross ≤ 1.5×, drawdown tiers; netting → sizing; portfolio replay vs a vol-matched 60/40; correlation-matrix artifact. |
| **5.2 Execution session rewrite** | On top of `core/ibkr_client.py`: `placeOrder(contract, order)`, `qualifyContracts`, a dedicated clientId, a paper-account guard (`DU*`), MOO/OPG with an LMT fallback, `orderRef` = deterministic intent id, what-if margin check; an `order_intents` state machine; RiskEngine v2 (NAV-relative, fail-closed allowlist, gross, risk budget, drawdown tiers, fat-finger, stale price, max orders per day). Mocked-IB unit tests + a `@requires_ibkr` paper smoke test. |
| **5.3 Daily ops + canary** | `scripts/run_daily_ops.py`: staged, journaled, idempotent, dry-run by default, degraded mode (QC fail → hold + alert). Scheduled in America/New_York and converted to local time: ~18:30 ET data → QC → signals → allocation → sizing → diff → risk → next-open MOO orders; ~10:00 ET fill reconciliation. IBC + launchd + heartbeat-on-silence + email. ~~The canary (D18) runs here if needed.~~ No canary (DX31). |
| **5.4 Reconciliation + shadow book + health** | `scripts/run_reconcile.py`; persisted targets / shares / positions / PnL; `health_json` (realised vs design vol, tracking error vs replay, drawdown vs tiers). |
| **5.5 Phase gate** | Failure injection (kill the Gateway, stale data, partial fills + re-run). Confirm whether the paper login needs a weekly 2FA; if so, pre-define it as a planned action. Then start the 20 consecutive unattended trading days. |

### Phase 6 — Derivatives (after month 6; requires the compliance answer, IBKR permissions, ~$100k)

- **6.1** Futures economics in the native engine (multipliers, variation margin, rolls, integer
  micros); MES/MNQ/M2K as trend short legs / hedges.
- **6.2** Options engine; XSP tail hedge / VRP overlay, backtested on ES options as a proxy (state
  the basis vs XSP).
- **6.3** Live-gate engine + capital-ramp runbook.
- Track D's formal review and WP-2.7 will probably also land here.

---

## 5. Timeline, gates, owner load

| Month | Main line | Gate |
|---|---|---|
| Oct | 0.0–0.6; after the backfill: 1.2 P3, start 1.4 | **G0** tests green; ledger rows in the shared DB; `sector_rotation_v1` re-run → NON_TRADABLE, retired |
| Nov | 1.1, 1.3, 1.5, 1.2 IV; 2.1, 2.2 | **G1** core ETFs and options P3 signed off; curve-feature tests green; screen CLI runs one signal |
| Dec | 2.3–2.5; 3.1–3.3; Track A card + quick screen | **G2** ≥ 3 signals screened; replay inside the review; Track A quick-screen verdict |
| Jan | Track A formal + final; Track C quick screen; 2.6; 5.1 | **G3** honest Track A verdict (calibrate gates here if needed) |
| Feb | Track C formal; Track B quick screen; 5.2, 5.3 (canary dry-run) | **G4** Track C verdict; 5 consecutive clean dry-run days |
| Mar | Track B formal; Track D quick screen; 5.4, 5.5 | **G5** paper loop live (canary or promoted strategy); failure injection passed; 20-day clock started |

> **Amended 2026-11-11 (DX31):** the paper-loop parts of the Feb and Mar rows — 5.2 to 5.5, the
> dry-run days in G4, and G5 — no longer have a date. They follow the first strategy that passes
> the gates unforced and is promoted to paper; there is no canary. The research parts of both rows
> stand.

- **Owner load:** ~55 small PRs over 26 weeks ≈ 2 per week at 15–30 min each, plus a 30-minute
  weekly decision and proposal / review reading → ~3–5 h/week, within the 5–10 h budget.
- **Critical path:** 0.0 → 0.2/0.3 → 1.1 → 2.1 → 2.2 → 2.3 → 3.2 → Track A formal review. The
  allocator needs ≥ 2 strategies to matter; ~~the paper loop does not depend on research outcomes
  (canary)~~ since DX31 (2026-11-11) the paper loop waits for the first strategy that passes.

---

## 6. Numbers

All tunables — quick screen, `n_trials` rule, gates, kill thresholds, risk limits, WIP, capital,
execution, costs, data budget, ops — live in `alpha_research/research/factory/factory_config.yaml`
(v2, 2026-10-01). The code reads it from WP-0.3 on. **The config wins over any prose.**

---

## 7. Risks

| Risk | Mitigation |
|---|---|
| Long/flat ETF trend has no short leg → low Sharpe | Marginal-contribution gates + DSR tiers; micro-futures short legs in Phase 6 |
| Evidence tier gamed (a novel signal labelled "documented") | Tier written to the ledger at card time; adversarial review must verify the cited studies |
| Free ETF data: adjustment revisions, survivorship | Raw prices + corporate actions stored separately; IBKR sample cross-check; inception-aware universes; sign-off for the core pool only |
| A running Databento backfill appends to `docs/data/ledger.jsonl` | No data-file commits until it finishes; docs PRs from a separate worktree |
| Disk (27 GiB free) | 1.4 checks disk first; the superseded options directory is deleted after P3 (owner); shrink the backfill if needed |
| Sliding back to docs-before-code | PLAYBOOK only after the flow runs; gates only read from config by code |
| Public-repo leaks | Compliance list local-only; IBKR account-page PDFs removed from the tree; staged-file checks; gitleaks |
| Mac downtime / sleep, IBKR session expiry | Heartbeat-on-silence; degraded mode holds positions; IBC; power settings owned by the owner |

---

## 8. Owner actions

1. Ask compliance whether ES futures options and ZN/ZQ/SR3 count as derivatives on listed
   ETFs/indices.
2. IBKR: enable futures/options permissions, confirm the margin account; prepare the paper login
   and IBC credentials (entered by the owner).
3. Security: rotate IBKR / Flex / FRED credentials; ask GitHub to purge PR refs; rewrite history
   (git filter-repo) to drop the removed IBKR account-page PDFs.
4. Mac power / sleep settings; SMTP credentials in `.env`; confirm the commission plan (Fixed vs
   Tiered).
5. After P3 passes, confirm deletion of `data_lake/clean/databento/options_chain_pre_identity_fix_2026-09-30/`.
6. Weekly: review ~2 PRs; read the Saturday digest and take the 30-minute decision; pick idea cards.

---

## 9. v1 work-package status

| v1 WP | Status | v2 home |
|---|---|---|
| 1.1 Manifest contract | done | extended in 0.1 / 2.3 |
| 1.2 PIT FRED layer | done | generalised by the 1.1c research clock |
| 1.3 QC preflight | done | start-gap rule in 0.2 |
| 1.4 One-call review | done | hardened in 0.3 / 0.4 / 3.2 |
| 1.5 Pool registry | done | tradability precondition in 0.1 |
| 1.6 Sector rotation | done (REVISE) | retired — non-tradable universe (0.5) |
| 1.7 Phase 1 gate | never signed off | superseded by G0 |
| 2.1 Futures specs | not started | 1.3 |
| 2.2 Databento ingest | done differently (settle/OI chains for 15 roots + ES options) | kept |
| 2.3 Continuous builder | not started | 1.3 |
| 2.4 Futures costs + sizing | not started | 3.1 (ETF) / 6.1 (futures) |
| 2.5 CTA trend on micros | infeasible under compliance | Track A (ETF) + 6.1 |
| 2.6 Factor-ETF rotation (MTUM) | infeasible as specified | Track D |
| 2.7 Phase 2 gate | — | G2 / G3 |
| 3.1 Strategy allocator | not started | 5.1 |
| 3.2–3.3 Daily ops, scheduling, heartbeat | not started | 5.3 |
| 3.4 Reconciliation | not started | 5.4 |
| 3.5 Closed-loop rebalancer | not started | 3.1 / 5.1 (no-trade band in sizing) |
| 3.6 Phase 3 gate | — | 5.5 / G5 |
| 4.1 Pool dashboard | deferred (D5) | after this plan |
| 4.2 Promotion gate engine | partly | 0.3 / 0.4 (candidate → paper), 6.3 (paper → live) |
| 4.3 Health report | not started | 5.4 |
| 4.4 Go-live runbook | not started | 6.3 |

---

## 10. Deferred / open

- Compliance answers (ES futures options, rate futures) and IBKR permissions → Phase 6.
- Track D's formal review and WP-2.7 (ML) likely after month 6.
- Tax-aware allocation; a Dash pool tab.
- ALFRED vintages for revised macro series (PIT is lag-only today).
- News signals once ≥ 2 years are archived.
- XSP/SPX options data is paid → ES options as the backtest proxy until then.
