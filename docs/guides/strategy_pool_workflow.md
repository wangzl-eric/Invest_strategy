# Strategy Pool Workflow — Manifest → Review → Pool

> Created 2026-06-12 (EXECUTION_PLAN.md Phase 1). This is the **mandatory** path from a
> research idea to a registered strategy. There is no supported way into the pool that
> bypasses the review battery. The *why* behind every gate:
> `alpha_research/research/RESEARCH_PHILOSOPHY.md`.

```
proposal.md ──► weights entrypoint ──► manifest.yaml ──► python -m alpha_research.review run
                                                              │
                       data QC preflight ◄────────────────────┤
                       vectorized backtest + EW baseline      │
                       integer-share replay (promotion nos.)  │
                       walk-forward segments                  │
                       PSR / DSR / MinBTL / bootstrap CI      │
                       cost 1×/2×/3× + params ±20/40%         │
                       correlation vs active pool             │
                                                              ▼
                              data/backtest_runs/<run_id>/  artifacts
                              strategy_pool table            (candidate)
                                                              │
                  python -m alpha_research.pool promote ... ◄─┘  (human decision)
```

## 1. The strategy contract

A strategy is the pair **(manifest, weights function)**.

**Weights function** — a pure function, importable as `package.module:function`:

```python
def build_weights(prices, macro, params) -> pd.DataFrame:
    """
    prices: wide close-price DataFrame (DatetimeIndex × ticker) for the manifest universe
    macro:  dict[series_id -> pd.Series] PIT-shifted & as-of aligned to prices.index,
            or None when the manifest declares no macro requirements
    params: the manifest `params` dict
    returns: target weights (DatetimeIndex × ticker). NaN = no target set that day
             (the engine forward-fills the last target). DO NOT pre-shift — weights
             at date t may use only data ≤ t; the engine applies the execution shift.
    """
```

Reference implementation: `alpha_research/backtests/runners/sector_rotation.py`.

**Manifest** — git-versioned YAML at `alpha_research/research/pool/<strategy_id>/manifest.yaml`,
validated by `alpha_research/backtests/strategies/manifest.py` (Pydantic). Key fields:

| Field | Notes |
|---|---|
| `strategy_id` | lowercase slug; the pool key |
| `track` | `etf_rotation` \| `cta_futures` \| `factor_etf` (locked decision D3) |
| `universe` | explicit ticker list |
| `entrypoint` | `"package.module:function"` |
| `params` | passed to the entrypoint; numeric params drive ±20/40% sensitivity |
| `rebalance.execution_convention` | `t_close` (1-bar shift) or `t+1_open`/`t+1_close` (2-bar, conservative) |
| `cost_model` | `proportional` + `bps`; review re-runs at 2× and 3× |
| `data_requirements` | macro series (kind: `macro`) are loaded PIT-shifted |
| `n_trials` | **declare honestly** — number of variations tried; feeds DSR & MinBTL |
| `promotion_rules` | pre-committed gates; defaults come from `alpha_research/research/factory/factory_config.yaml` (`gates:`) and may only be tightened |
| `proposal_path` | pointer to the narrative/PM-review document |

## 2. Run the review

```bash
export PYTHONPATH=.
python -m alpha_research.review run alpha_research/research/pool/<id>/manifest.yaml
# options: --force (proceed past QC fail), --no-tearsheet, --no-register, --output-dir
```

Artifact bundle under `data/backtest_runs/<run_id>/`:

| File | Content |
|---|---|
| `config.yaml` | frozen run config: params, git commit, seed (RunManager) |
| `manifest_snapshot.yaml` | the manifest exactly as reviewed |
| `qc_report.json` | data QC findings (missing bars, stale prices, extreme returns, coverage) |
| `metrics.json` | net Sharpe/vol/drawdown/turnover + equal-weight-baseline comparison |
| `daily_returns.parquet`, `equity_curve.parquet` | return streams (also feed the pool correlation gate for later candidates) |
| `stats_battery.json` | PSR, DSR, MinBTL, bootstrap CI, walk-forward segment Sharpes, regime-conditional Sharpe |
| `sensitivity.json` | cost grid (1×/2×/3×) + per-param ±20/40% Sharpe grid |
| `correlations.json` | pairwise correlation vs every active pool strategy |
| `gates.json`, `verdict.md` | gate evaluation against the manifest's promotion rules |
| `review.json`, `review.md`, `quantstats_report.html` | standardized review bundle (reporting layer) |

**QC behavior:** end-side coverage gaps **fail** (stale cache / dead feed); start-side gaps
**warn** (usually genuine inception — e.g. XLC listed 2018). The data layer auto-refreshes a
stale local cache (prices > 7 days behind, macro > 75 days) and falls back to the stale copy
if the API is unreachable.

**Verdict semantics:** `PASS` = all pre-committed gates satisfied; `REVISE` = at least one
failed. Either way the run is registered and the pool entry stays `candidate` —
**promotion is always a human decision**.

## 3. Manage the pool

```bash
python -m alpha_research.pool list [--state candidate]
python -m alpha_research.pool show <strategy_id>          # full JSON incl. state history
python -m alpha_research.pool promote <strategy_id> --to paper --reason "gates passed run ee3a7b06"
python -m alpha_research.pool retire <strategy_id> --reason "decayed; see tracker"
```

Lifecycle: `candidate → paper → live → retired`. Demotions (`paper→candidate`, `live→paper`)
are allowed; `retired` is terminal. Every transition is appended to `state_history` with a
timestamp and reason. State lives in the `strategy_pool` table (`core/models.py`); the
manifest in git remains the canonical spec.

### Research-only futures books (UP-6, DX40)

Futures are research-only until Phase 6. A manifest that trades futures names them in
`futures_roots` (roots from `alpha_research/quant_data/futures/contracts.yaml`, each also in
`universe`) and sets `research_only: true`; a manifest with `futures_roots` but no flag does
not load (fail closed). The roots are named explicitly because a root can share a ticker with
an ETF (`SIL`).

- **Compliance:** futures roots are checked by `core.universe.derivative_status`, not the ETF
  list. A root with no status is `NON_TRADABLE`. `permitted_not_traded` (ES, NQ, RTY and their
  micros) and `signal_only` (the rest) are both fine for research.
- **Verdict:** a research-only book that passes its gates is labelled `RESEARCH_ONLY`; the gate
  verdict stays in `gates.json` as `gate_verdict`.
- **Pool:** the book registers at `candidate` and `promote --to paper|live` refuses it.
- **Spec hash:** `futures_roots` enters the hash only when set, and `research_only` never does,
  so every ETF manifest keeps its hash.
- **Review run:** `python -m alpha_research.review run <manifest>` runs the full battery on a
  futures book. What the review needs:
  - The universe is futures roots only.
  - `rebalance.execution_convention: t+1_close`: decide on settle *t*, fill at settle *t+1* (DX40).
  - Every root has a CME chain, so HO and RB (EIA history only) are refused.
  - There is no `benchmark_portfolio`.

  `review.pipeline.check_futures_review` refuses anything else before data is read. How the
  review treats a futures book:
  - **Prices:** the CME continuous series from the signed-off chain, read as a returns index
    `(1 + r).cumprod()` of the contract held overnight. It is never a back-adjusted level and
    has no EIA splice. The `benchmark` and signal inputs still come from the ETF lake.
  - **Vectorized screen:** futures are margined columns, so the cash leg earns the risk-free
    rate on all equity and never borrows. Costs are charged per contract
    (`costs.ibkr.FuturesContractCost`), with the same fee and tick slippage the replay charges.
  - **Replay:** the replay at design and first-live capital is
    `review.replay.run_futures_replays`, on `micros_replay`. `replay.json` adds `traded`,
    `margin_to_equity` and `hypothetical`.
- Screens of futures signals still run through `signals screen` with `asset_class: futures`.

## 4. Point-in-time discipline and the research facade

Reviews and signal bundles read data only through the research facade
`alpha_research/quant_data/research.py` (`load(kind, ids, start, end, research_clock)`):
the verified lake only, no network. Every row is keyed by the date it became known; the research
clock (the embargo cutoff) cuts by that date. A read is refused unless every source dataset has a
PASS / WARN sign-off in `docs/data/ledger.jsonl`, and the sign-offs used are listed in the run's
data lineage. Review prices are the lake's total-return index. A ticker that is not in the lake
fails the review: add it to `config/universe/etf_lake.yaml`, ingest it and sign it off first.

A review may trade only the core pool (`config/universe/core_etfs.yaml`, ∩ the local tradable
list). Since owner decision DX38 (2026-11-16) that is the theme pool: one ETF per theme, 104 picks
plus cash. An ETF off the exempt list is tradable with a 30-day minimum hold — per lot, FIFO, in
calendar days. The screen, the native engine and the replay all apply it: a sale waits until the
lot is old enough, and the weight stays in the name meanwhile (the cash leg finances any
shortfall). `replay.json` `min_hold` gives the count of such ETFs, never the names.

For ad-hoc work outside reviews,
`quant_data.api.get_data` (local first, network fallback) ships macro/FRED series **availability-dated by default**
(`pit=True`): each observation's date is shifted by a conservative publication lag
(`quant_data/pit.py`, e.g. CPI +45d, employment +38d, market-derived series +1d; unknown
series get a spacing-based conservative fallback + warning). The original reference date is
kept in a `reference_date` column. The review pipeline's macro loader additionally as-of
aligns series to the price calendar (`pit.as_of_series`) so a strategy can never see an
unpublished print. `pit=False` is for display/debugging only and logs a warning.

## 5. Current pool

| strategy_id | track | state | note |
|---|---|---|---|
| `sector_rotation_v1` | etf_rotation | candidate | Phase 1 reference strategy. First review (run `ee3a7b06`, 2026-06-12): net Sharpe 0.84 vs EW baseline 0.83, PSR 0.999, DSR 0.912 (< 0.95 gate), MinBTL 4095d > 3485d available → verdict REVISE. Honest marginal result — exactly what the gates are for. |

## 6. Troubleshooting

- `Unknown ticker or alias` — the ticker isn't in `quant_data/ticker_map.py`'s registry.
  ETFs/equities are auto-registered from `config/ticker_universe.py`; add the symbol there.
- `Data QC failed` — read the listed findings. Stale-end failures usually fix themselves on
  re-run (cache refresh); real gaps need a data pull. `--force` records the failure in the
  artifacts and proceeds.
- FRED fetch without `pandas_datareader` — the API falls back to FRED's keyless
  `fredgraph.csv` endpoint automatically.
- Reviews are deterministic (seeded bootstrap): re-running the same manifest on the same
  data and commit reproduces metrics under a new `run_id`.
