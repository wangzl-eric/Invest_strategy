# Shared Backtester — Node Pattern & Output Reference

> Created 2026-06-14. How a strategy plugs into the **one shared backtester**, and the
> full set of results every run produces. Grounding: `RESEARCH_PHILOSOPHY.md` §4 (rigor
> battery), `docs/guides/alpha_factory_workflow.md` (stages), `strategy_pool_workflow.md`
> (commands). The engine is `alpha_research/review/`: the vectorized run is the screen, and
> the integer-share replay on the native engine produces the promotion numbers (D7, WP-3.2).

## The shared backtester is a node graph

There is **one** backtester (`alpha_research.review.run_review`). A strategy is a **node**
plugged into it — you never write backtest plumbing. A node is two files:

1. **A weights function** (the node's logic) under `alpha_research/backtests/runners/<id>.py`:

   ```python
   def build_weights(prices: pd.DataFrame,
                     macro: dict[str, pd.Series] | None,
                     params: dict) -> pd.DataFrame:   # DatetimeIndex × ticker target weights
       ...
   ```
   Pure function. Weights at date *t* use only data ≤ *t*; return them **unshifted** — the
   engine applies the execution shift. Long-only (Σw=1) or dollar-neutral L/S (Σw=0, gross
   normalized) both work; the engine is sign-correct. (Reference nodes:
   `runners/sector_rotation.py` long-only, `runners/vol_conditioned_reversal.py` L/S.)

2. **A manifest** (the node's registration) at `alpha_research/research/pool/<id>/manifest.yaml`
   declaring `entrypoint`, `universe`, `params`, `rebalance`, `cost_model`,
   `data_requirements` (price + macro, e.g. FRED `VIXCLS`), `benchmark`, `n_trials`,
   `promotion_rules`. Schema: `alpha_research/backtests/strategies/manifest.py`.
   Optional, presentation only: `report_benchmark` — a fixed mix such as
   `{SHY: 0.5, TLT: 0.5}` that both reports plot and measure the excess against,
   rebalanced on `rebalance.frequency` (not in the spec hash; default: buy & hold).

Then run the shared logic with the node as input — **one command, no other code**:

```bash
python -m alpha_research.review run alpha_research/research/pool/<id>/manifest.yaml
```

That's the entire contribution required to backtest an idea: write `build_weights`, declare
the manifest, run. The pipeline loads data (local Parquet first, PIT-shifted macro), runs
QC, backtests, runs the full battery, writes the bundle, and registers the pool entry.

## Canonical strategy deliverable (exactly 4 docs)

Each strategy folder `research/strategies/<id>_<date>_<verdict>/` holds four templated
markdown docs (numeric-prefixed; templates in `docs/templates/strategy/`):
`00_BRIEFING.md` (what/expression/why/gates), `01_RESEARCH_LOG.md` (dated per-stage audit
trail), `02_BACKTEST_REPORT.md` (**auto-generated**, charts embedded), `03_PM_REVIEW.md`
(challenges + verdict). The runner, manifest, and machine bundle live in their own homes
(below) and are linked from `00`. Full convention: `docs/templates/strategy/README.md`.

## The output bundle (`data/backtest_runs/<run_id>/`)

Every run emits the same comprehensive set:

| Artifact | Contents |
|---|---|
| `metrics.json` | headline: Sharpe, ann. return/vol, max DD, turnover, **+ CAGR, Sortino, Calmar, tail ratio, win rate, profit factor, max-DD duration** |
| `performance.json` | **comprehensive return/risk suite** (see groups below) |
| `replay.json` | **executable replay** (WP-3.2): whole shares, IBKR per-order commissions, next-open fills, cash and financing, at design and first-live capital; the gap vs the vectorized run, the no-trade band and its source, and the granularity report at $25k / $50k / $100k. `metrics.json`, `daily_returns.parquet` and the battery all read the design-capital replay |
| `replay_trades.parquet` / `replay_positions.parquet` | every fill, and daily share holdings, at design capital |
| `timings.json` | wall-clock seconds per stage, and whether parameter reruns ran serially or in processes |
| `engine_reconciliation.json` | vectorized engine vs an **independent reference loop** — `reconciled: true` corroborates the result; a divergence flags a shift/cost/look-ahead bug |
| `stats_battery.json` | PSR, DSR (deflated by ledger n_trials), MinBTL, Sharpe CI, walk-forward segments, regime-conditional Sharpe |
| `sensitivity.json` | cost 1×/2×/3× and every numeric parameter ±20/40% |
| `correlations.json` | pairwise \|ρ\| vs every active pool strategy |
| `gates.json` | pre-committed promotion-gate pass/fail |
| `daily_returns.parquet`, `equity_curve.parquet` | the return stream |
| `qc_report.json` | data QC preflight |
| `verdict.md` | human-readable summary (now includes the rich headline metrics) |
| `review.json` / `review.md` | standardized review payload |
| `report.md` + `charts/` | **auto-generated, chart-embedded report** (deliverable artifact `02`): equity+drawdown, rolling Sharpe, monthly heatmap, cost sensitivity, return distribution + all metric/gate/significance/sensitivity tables + engine reconciliation. Re-render into a strategy folder with `python -m alpha_research.review report <run_id> --out <folder>`. |
| main equity chart (both `02` and `03`) | strategy, **benchmark** and **cash (T-bill)** growth of $1, with the **cumulative excess** $S_t/S_0 - B_t/B_0$ shaded green (ahead) / red (behind) on a secondary axis — the raw excess, the headline — and, as a line on the same axis, the **vol-matched excess** (benchmark held at $k_t = \sigma_S/\sigma_B$ over the 63 sessions to $t-1$, clipped to $[0, 3]$, rest in cash), plus an *Excess vs benchmark* table with both columns. Benchmark: the manifest's `report_benchmark` fixed mix (or `--benchmark SHY=0.5,TLT=0.5` on `report` / `report-pro`), else buy & hold of the `benchmark` ticker, else equal-weight buy & hold of the universe. |
| `03_PROFESSIONAL_REPORT.md` + `charts_pro/` | **auto-generated, presentation-grade report** (additive deliverable artifact `03`, alongside — not replacing — the human `03_PM_REVIEW.md`): return-vs-buy&hold with buy/sell markers, drawdown, parameter stability, signal seasonality decomposition, skew/kurtosis distribution, multi-index beta, rolling & vol-adjusted Sharpe + the signal's mathematical rationale, a methodology/rigor section (horizon, win-probability, data source, engine, qualitative process), and a generated PM review. Re-render with `python -m alpha_research.review report-pro <run_id> --out <folder>`. |
| `weights.parquet`, `prices.parquet`, `benchmarks.parquet` | support frames for the professional report (effective post-shift weights, universe prices, benchmark price level) — additive; absent → that report degrades gracefully |
| `risk_free.parquet`, `benchmark_mix_prices.parquet` | report-only inputs (RF-REPORT-1, 2026-11-09): the daily risk-free rate already used for Sharpe (drives the **cash line**) and the prices of the manifest's `report_benchmark` mix. Never fed to a gate or statistic; older bundles without them are filled from the verified lake when re-rendered through the CLI |
| `quantstats_report.html` | **rich visual tear sheet** (when `quantstats` is installed; degrades gracefully otherwise) |

### `performance.json` groups (computed in-house, always present)

- **returns** — total, CAGR, annualized, best/worst day, win rate, avg win/loss, win/loss
  ratio, profit factor, gain-to-pain.
- **risk** — annual vol, downside deviation, skew, (excess) kurtosis, 95% VaR/CVaR, tail
  ratio, max drawdown (depth + duration days + current + avg + episode count +
  time-in-drawdown), Ulcer index.
- **risk_adjusted** — Sharpe, Sortino, Calmar, common-sense ratio.
- **periodic** — monthly & yearly return tables, positive-period %, best/worst month/year.
- **vs_benchmark** (when a `benchmark` is set) — beta, annualized alpha, correlation, R²,
  tracking error, information ratio, up/down capture, benchmark Sharpe.

## Sweep mode

`run_review(..., sweep=True)` / `--sweep` is for parameter sweeps. The primary stream, battery,
gates, verdict and trial-ledger row are the same as a full run. It skips the tear sheet, both
reports, the first-live replay, the granularity report and the parameter reruns (no gate reads
them), and it never touches the pool. **A sweep run still counts as a trial.** It cannot be the
final run. Parameter reruns default to serial and move to worker processes only when they are
estimated above 8 s, because starting workers costs about 4 s; `--workers N` forces N.

## Third-party packages

- **QuantStats** (`quantstats`, in `requirements.txt`) — the HTML tear sheet
  (`reporting/review.py::generate_quantstats_tearsheet`). Our in-house `performance.json`
  covers the metrics dependency-free so reviews are complete even without it.
- Fill/slippage realism comes from the in-house native engine (`backtests/native/`, D7);
  the Backtrader adapter was removed in WP-0.5a. The always-on `engine_reconciliation.json`
  is the lightweight engine-agreement check that runs every review.

## Adding a node — checklist

1. `runners/<id>.py:build_weights` (+ a `test_<id>_strategy.py` with the
   `test_no_lookahead_truncation_invariance` pattern).
2. `research/pool/<id>/manifest.yaml` (honest `n_trials`; pre-committed `params`/gates).
3. `python -m alpha_research.review run <manifest>` → inspect the bundle (`verdict.md`,
   `performance.json`, `engine_reconciliation.json` first; promotion stays human).
4. `python -m alpha_research.review report <run_id> --out <strategy folder>` → drops the
   chart-embedded `02_BACKTEST_REPORT.md` (+ `charts/`) into the strategy folder.
5. `python -m alpha_research.review report-pro <run_id> --out <strategy folder>` → drops the
   presentation-grade `03_PROFESSIONAL_REPORT.md` (+ `charts_pro/`) into the strategy folder
   (both reports also land in the run bundle automatically during `run`).
