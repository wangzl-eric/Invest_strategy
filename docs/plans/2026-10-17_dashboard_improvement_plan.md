# Dashboard Improvement Plan — accuracy, portfolio analysis, strategy attribution

*Created 2026-10-17 from a review of `dashboard/backend`, `dashboard/frontend`, `core/` (models, Flex,
data_processor) and the live `ibkr_analytics.db`. Decisions below were made by the owner in the
same session.*

**Status: APPROVED by the owner on 2026-10-17.** Phase 0 is in progress: P0.3 done in Client
Portal (both sections verified in a 365-day API statement on 2026-10-18); P0.2 — the most recent
365-day window is imported; the older window awaits a one-off Client Portal download.

## 1. Goals

1. **Accurate numbers on screen** — every figure has a known source, as-of time, currency and method.
2. **Flexible portfolio analysis, end of day and live** — one coherent set of views, with an
   on-demand intraday snapshot layered over the official end-of-day record.
3. **Strategy-level P&L attribution** — P&L, costs, beta vs residual, and live-vs-backtest tracking per
   pool strategy, reconciling to the account's NAV change.

Delivery order (decided): **Accuracy → Attribution → UX**.

## 2. Decisions taken

| Topic | Decision |
|---|---|
| Strategy linkage | Strategy ID in the IBKR order's `orderRef` (returned by Flex as `orderReference`); manual tags for historical/discretionary trades; untagged → `discretionary` |
| Source of truth | Flex end-of-day statements are the official record for every closed day; TWS/Gateway numbers show only for *today*, labelled **provisional**, replaced when the Flex statement lands; never written into return history |
| Currency | HKD (IBKR base) for account NAV/returns, USD toggle using Flex `ConversionRate`s; positions also show their native currency |
| Returns | Time-weighted (TWR, flows stripped) for performance and ratios; money-weighted (IRR) alongside |
| Intraday | On-demand snapshot button; drop the 1-second polling loop |
| Unused backend analytics | Bring in factor/beta exposure, stress test, drawdown alerts; freeze the rest |
| Frontend | Keep Dash; split `app.py` into multi-page modules with a shared header |
| Benchmarks | Per strategy from its pool manifest (`benchmark:`); configurable portfolio default |
| Flex fetch | One scheduled fetch each morning HKT + manual button; single attempt, no retry loop |
| Attribution scope | P&L per strategy **plus** live-vs-backtest tracking, cost breakdown, beta/residual split, and the existing LLM news narrative layered on top |

## 3. Review findings

### 3.1 Data accuracy (confirmed against the DB on 2026-10-17)

| # | Finding | Evidence | Impact |
|---|---|---|---|
| F1 | **Data is 7 months stale, silently** | Latest PnL/position/snapshot rows were months old while Flex had newer trades. No freshness indicator in the UI | Everything on screen is old with no warning |
| F2 | **Returns count deposits/withdrawals as performance** | `core/data_processor.py` `get_returns_series`: `net_liquidation.pct_change()`; any deposit or withdrawal day is scored as a gain or loss | Wrong return, Sharpe, drawdown on any flow day |
| F3 | **Intraday snapshots mixed into "daily" history** | `pnl_history` holds many intraday rows per day for some days, and some days have both Flex-midnight and intraday rows. `drop_duplicates(subset=["date"])` dedupes on exact timestamp only | "Daily" returns between arbitrary snapshot times; vol annualised with √252 on irregular steps |
| F4 | **`/pnl?limit=365` limits rows, not days** | `dashboard/frontend/app.py` `fetch_db_data` | With intraday rows, "365" can be a few days, not a year |
| F5 | **Currency mixing and hard-coded `$`** | Base currency HKD, positions USD; `app.py` formats 9 values with `$`, sums `market_value` across currencies, no FX | Allocation and totals mislabelled / wrong once non-USD holdings exist |
| F6 | **Contract multiplier ignored** | `app.py` computes `qty * price`; 0 references to `multiplier` in the frontend | Futures/options values off by 50×–100× once derivatives trade |
| F7 | **Performance-metric table is empty** | `performance_metrics`: 0 rows; `/performance` returns `[]` | Panels depending on it show nothing |
| F8 | **Positions = latest row per symbol ever** | `routes.py` `get_positions` groups all history by symbol | A position closed between snapshots would show forever (not present in data yet — latent) |
| F9 | **Flex and DB data merged without provenance** | `create_portfolio_tab`: `flex.get("positions") or db.get("positions")` | Can't tell which source/as-of a number came from |
| F10 | Timestamps are naive `utcnow()`; Flex dates are ET report dates; user is in HKT | `core/models.py`, `data_fetcher.py` | Day boundaries can be off by one |

### 3.2 Portfolio analysis / UX

- `dashboard/frontend/app.py` is one 3,050-line file with 8 tabs; portfolio tabs share one data blob.
- The refresh callback blocks (`time.sleep(0.5)` after an HTTP-triggered IBKR fetch); auto-refresh
  every 5 min triggers a TWS fetch.
- `realtime_broadcaster.py` polls every **1 s**.
- ~25 backend endpoints (Monte Carlo, Black-Litterman, risk parity, stress test, regime/anomaly
  detection, Fama-French, alerts, reports) are never called by the UI.
- No views by strategy, currency, or exposure (gross/net/notional); no trade blotter filters beyond basics.

### 3.3 Attribution

- `attribution_engine.py` is **news + LLM narrative**, not a P&L decomposition.
  `pnl_change_pct = Δtotal_pnl / |previous total_pnl|` (percent of P&L, not of NAV); "yesterday"
  is just the previous row, which can be minutes earlier.
- Strategy → symbols comes from static `SIGNAL_METADATA`; no quantities.
- `ExecutionOrder` / `ExecutionFill` / `Trade` have **no strategy field**; the runner sets no `orderRef`.
- Good news: the Flex Trades section already returns `orderReference` (present on every row,
  empty today), so tags will flow back with no query change.

## 4. Work packages

Sizes: S ≤ ½ day, M 1–2 days, L 3–5 days. Each WP is one PR with tests.

### Phase 0 — prerequisites

| WP | Work | Size | Done when |
|---|---|---|---|
| P0.1 | Merge PR #23 (config → query 1674871) and PR #24 (NAV / cash / MTM import) | S | Both on `main` |
| P0.2 | **Full-history backfill**: the Flex API only serves the query's saved period (last 365 days); its `fd`/`td` date override returned 1001 on every request for this account (2026-10-17/18), so older history is downloaded once from Client Portal (custom date range, XML) and imported with `scripts/import_flex_statements.py` (validates, imports oldest first, idempotent). Daily API fetches keep it current | M | Trades, cash transactions and daily NAV cover full account life; counts reconcile to Client Portal |
| P0.3 | Add **Prior Period Positions** (daily price + prior-day MTM P&L per instrument — no quantity field; quantities come from replaying trades) and **Change in NAV** (period roll-forward for reconciliation) to query 1674871 | S | Statement carries both sections; daily per-instrument MTM sums to the NAV change |

### Phase A — accuracy foundation

| WP | Work | Size | Done when |
|---|---|---|---|
| A1 | **Split live from EOD storage.** New `daily_nav` (date, account, nav_base, deposits_withdrawals, income, fees, source, statement_generated_at) from Flex `EquitySummaryByReportDateInBase` + `CashTransaction`; new `live_snapshots` for TWS data (today only). Migrate existing intraday `pnl_history` rows out of the daily series | M | One row per account per report date; intraday rows never enter returns |
| A2 | **Returns engine** in `core/` (pure functions): daily TWR with flows at start-of-day (Modified Dietz), MWR/XIRR, drawdown on the TWR index, ratios annualised on trading days. Replaces `get_returns_series` / `get_comprehensive_metrics` | M | Golden tests with synthetic statements (known deposits, known TWR) pass; Sharpe identical to `alpha_research` stats on the same series |
| A3 | **Currency layer**: FX table from Flex `ConversionRate`; every money value carries currency; API takes `?ccy=HKD|USD`; positions report local + base | M | No hard-coded `$`; totals in one currency; toggle works |
| A4 | **Instrument layer**: `SecurityInfo` → instruments table (conid, multiplier, underlying, expiry, strike, put/call); values = qty × price × multiplier × FX | S | Futures/options valued correctly (unit tests with ES/SPX examples) |
| A5 | **Position snapshots by batch**: `snapshot_id` per fetch; `/positions` returns the latest *batch* (or the Flex as-of date), not latest row per symbol | S | A closed position disappears on the next snapshot |
| A6 | **Provenance in every API response**: `as_of`, `source` (`flex` / `tws_provisional`), `ccy`, `method` in the existing envelope; timestamps tz-aware (store UTC, display HKT, report dates in ET) | S | Frontend can show "as of 2026-10-16 close (Flex)" on every panel |
| A7 | **Reconciliation checks** run after each import: ΔNAV − flows ≈ MTM + income − fees; Flex trade count vs DB; TWS vs Flex positions for the overlap day. Results stored and shown in a Data Health panel | M | Breaks above tolerance flagged in UI and logged |
| A8 | **Flex fetch hardening**: scheduled once each morning HKT; single attempt; 1025 terminal (no retries), 1001/1018 back off to next day; last-fetch status persisted and shown | S | No retry loops; status visible in header |
| A9 | Retire the empty `performance_metrics` dependency: compute on read from `daily_nav` (cached) | S | `/performance` never empty when NAV exists |

### Phase B — strategy attribution

| WP | Work | Size | Done when |
|---|---|---|---|
| B1 | **Tagging**: add `strategy_id` to `ExecutionOrder`, `ExecutionFill`, `Trade`; the execution runner sets IBKR `orderRef = "<strategy_id>|<run_id>"`; Flex import parses `orderReference` into `Trade.strategy_id` | M | Paper order placed by the runner comes back tagged in the next Flex statement |
| B2 | **Manual tagging** for historical / discretionary trades: CLI (`python -m dashboard.backend.tags ...`) and editable blotter column; untagged default `discretionary` | S | Every trade has exactly one strategy |
| B3 | **Strategy sub-books**: per-strategy positions rebuilt from tagged trades; residual vs actual account position shown as `unassigned` (must be zero after tagging) | M | Σ sub-book quantities = account quantities per symbol per day |
| B4 | **Daily P&L per strategy**: holding P&L (qty₍t−1₎ × ΔP × mult × FX) + trading P&L (fill vs close) − commissions/fees + income; account-level residual (cash interest, FX on cash) as its own line | L | Σ strategies + account lines = ΔNAV − flows, within tolerance, every day |
| B5 | **Cost breakdown** per strategy: commission, exchange/regulatory fees, financing/borrow, FX conversion | S | Costs table by strategy and month |
| B6 | **Beta / residual split**: rolling beta vs the manifest benchmark (portfolio default for `discretionary`); P&L = β·benchmark P&L + residual | M | Each strategy shows beta P&L vs alpha P&L |
| B7 | **Live vs backtest tracking**: for paper/live pool strategies, rerun the manifest's runner over the live window through the review engine (reuse `alpha_research/backtests/forward_pass/comparison.py`); report tracking error, implementation shortfall (decision price vs fill), modeled vs actual costs. Feeds the pool's promotion evidence | L | Per-strategy tracking report; flag when tracking error exceeds the manifest threshold |
| B8 | **LLM narrative on correct inputs**: feed per-strategy numbers from B4 (NAV-based %, true previous close) into `attribution_engine`; narrative becomes an annotation, never the number | S | Narrative cites the same figures the tables show |

### Phase C — portfolio analysis UX

| WP | Work | Size | Done when |
|---|---|---|---|
| C1 | **Split `app.py`** into Dash pages: Overview, Performance, Positions, Trades, Attribution, Risk, Data Health (Markets / Data / Cerebro kept as-is) | M | No behaviour change; each page in its own module |
| C2 | **Shared header**: account, currency toggle, date range, data freshness badge (Flex as-of + last fetch status), "Snapshot now" button | S | Visible on every page |
| C3 | **Overview**: NAV, day / MTD / YTD TWR, cash by currency, gross / net exposure, today's provisional P&L clearly marked | M | Matches Flex for closed days |
| C4 | **Performance**: TWR vs benchmark, drawdown, rolling vol / Sharpe, monthly / yearly table, TWR vs MWR | M | Same numbers as the returns engine tests |
| C5 | **Positions**: group by asset class / currency / strategy; notional and % of NAV with multipliers | S | — |
| C6 | **Trades blotter**: filters (date, symbol, strategy, side), editable strategy tag, export | S | — |
| C7 | **Attribution page**: strategy P&L waterfall, cumulative P&L by strategy, cost table, beta vs alpha, tracking report | M | Reconciliation line shown under the waterfall |
| C8 | **Risk page** (brings in frozen endpoints): factor / beta exposure, stress test, drawdown alerts. Freeze the rest behind a flag | M | Endpoints run on corrected data |
| C9 | **Live path rework**: replace the 1 s broadcaster and 5-min auto TWS fetch with the on-demand snapshot; make callbacks non-blocking (Dash background callbacks) | S | No polling when idle |

## 5. Other ideas (not yet scheduled)

1. **Allowed-universe panel** — flag any holding or trade outside a configurable list of approved
   instruments (and their futures/options). Cheap, and catches mistakes early.
2. **Income and withholding-tax view** — show gross yield vs after-WHT yield per holding (US WHT drag matters for ETF choice, e.g. US- vs
   Ireland-domiciled).
3. **Capital allocation per strategy** — target capital from the pool vs actual sub-book capital;
   drift alerts.
4. **Pool status on the Attribution page** — candidate / paper / live / retired badge next to each
   strategy, linking to its review run.
5. **Morning EOD digest** — after the scheduled Flex import, one message (existing `notifications.py`)
   with yesterday's NAV, TWR, strategy P&L, reconciliation status and any compliance flags.
6. **FX exposure** — HKD cash vs USD assets; show the HKD-return effect of USD/HKD moves separately.
7. **Order audit link** — tie `ExecutionOrder` (decision) → IBKR order → Flex execution for every trade.

## 6. Risks and notes

- **Flex lockout (error 1025)** lasts hours; the scheduled single-attempt design avoids it. Never add
  retry loops.
- **Account data is private and the repo is public**: tests use synthetic statements only; real
  statements stay in gitignored `data/flex_reports/`.
- **Layering**: `dashboard` may import `alpha_research` (B7 uses the review engine and forward-pass);
  never the reverse. The returns engine (A2) lives in `core/` so both can use it.
- `orderRef` length is limited (keep `strategy_id|run_id` short); IBKR echoes it into Flex
  `orderReference` for both Trades and Orders.
- Historical trades before B1 depend on manual tags (B2); until then they sit in `discretionary`.
