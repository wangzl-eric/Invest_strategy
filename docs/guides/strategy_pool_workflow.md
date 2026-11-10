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
python -m alpha_research.pool list [--state candidate] [--construction cross_sectional --style ... --asset ...]
python -m alpha_research.pool show <strategy_id>          # full JSON incl. state history
python -m alpha_research.pool promote <strategy_id> --to paper --reason "gates passed run ee3a7b06"
python -m alpha_research.pool retire <strategy_id> --reason "decayed; see tracker"
```

Lifecycle: `candidate → paper → live → retired`. Demotions (`paper→candidate`, `live→paper`)
are allowed; `retired` is terminal. Every transition is appended to `state_history` with a
timestamp and reason. State lives in the `strategy_pool` table (`core/models.py`); the
manifest in git remains the canonical spec.

### Strategy taxonomy (RF-TAXO-1)

*Owner decisions 2026-11-10.* Ideas, signals and pool strategies are grouped by **how they are
built**, not only by theme, on three descriptive axes. They live on the IDEAS `*card:*` line
(`… · role `alpha` · construction `time_series` · style `carry` · asset `rates``) and as a
`taxonomy:` block in every `signal.yaml`, `condition.yaml` and pool `manifest.yaml`:

```yaml
taxonomy:
  construction: time_series
  style: carry
  asset: rates
```

**Descriptive only.** `family` is unchanged and still drives `n_trials`, correlation grouping and
the DSR / BH passes; the taxonomy is outside every spec hash (`SignalManifest.spec_hash`,
`ConditionSpec.spec_hash`, `review.ledger.manifest_spec_hash`), every gate and every statistic, so
adding or correcting it is never a new trial. Enums: `alpha_research/signals/taxonomy.py`.

| construction | meaning | example from our cards / specs |
|---|---|---|
| `time_series` | per-asset directional: each asset long/short/flat on its own signal | IDEA-049 duration carry (`duration_carry_ts_idea049`, the one screen PASS) |
| `cross_sectional` | rank across assets, top-minus-bottom or long/short | IDEA-008 BAB (`bab_equity_xs_idea008`); `sector_rotation_v1` |
| `relative_value` | a spread, pair, curve or basis between two legs | IDEA-017 HY spread vs equity valuation (HYG vs SPY); IDEA-030 IEF/TLT tenor tilt |
| `overlay` | a conditional / state gate that only scales another book (the `conditioner` role, every `signals condition` spec) | IDEA-047 VIX/VIX3M gate (`cond_vix_term_gate_equity_rp`); IDEA-037 trend gate (`cond_trend_gate_equity_rp`, PASS) |
| `event` | calendar, announcement or central-bank-meeting driven | IDEA-006 month-end 60/40 rebalancing flow (`rebalance_flow_6040_idea006`) |
| `allocation` | risk parity, vol targeting — no alpha signal | IDEA-048 vol-forecast blend; `rp_trend_book_v1` |

| style | example | | asset | example |
|---|---|---|---|---|
| `momentum_trend` | IDEA-037 TSMOM | | `equity` | IDEA-052 vol-spike rebound (SPY/IWM/EFA/EEM) |
| `carry` | IDEA-049 duration carry | | `rates` | IDEA-050 ZQ policy path (Treasury ladder) |
| `value_reversion` | IDEA-017 capital-structure wedge | | `credit` | IDEA-015 refi runway (HYG/LQD) |
| `defensive_lowvol` | IDEA-008 BAB | | `fx` | IDEA-011 intervention-risk overlay |
| `flow_positioning` | IDEA-040 trend saturation | | `commodities` | none yet (IDEA-053 commodity carry in the RF-AUTO stack) |
| `macro` | IDEA-016 balance-sheet liquidity | | `vol` | IDEA-045 vol-term-structure carry |
| | | | `multi_asset` | IDEA-001 stock-bond correlation (2+ classes) |

Rules (`scripts/check_ideas_integrity.py` for cards, `scripts/check_strategy_taxonomy.py` for
specs, both in pre-commit):

- every card with role `alpha` / `conditioner` / `risk` carries the three axes; a `method` card
  has construction and style `none` and names the asset class it applies to (else `multi_asset`);
- a signal spec's `scope` (kept: the screen evaluates on it) must fit its construction —
  `cross_sectional` ↔ `cross_sectional`; `time_series`, `overlay`, `event`, `allocation` ↔
  `time_series`; `relative_value` may be either (a curve spread scored per bucket, or ranked);
- a condition spec is always `overlay`.

**A spec says what its test did; a card says what the idea is.** They may differ, and where a
card's construction was ambiguous the 2026-11-10 backfill picked what the spec or screen used:

- IDEA-037 (TSMOM) — card `overlay`: its role is conditioner and its passing use is the gate
  (`cond_trend_gate_equity_rp`, `rp_trend_book_v1`); its three standalone screens are `time_series`.
- IDEA-001 (stock-bond correlation) — card `overlay` (conditioner, `cond_sbcorr_gate_6040_bond_leg`);
  the two standalone screens scored it per asset, so those specs are `time_series`.
- IDEA-036 (threshold-proximity dispersion) — role `alpha`, but the only test is the conditional
  screen `cond_thresh_disp_gate_track_a_rp`, so `overlay`.
- IDEA-048 (vol memory) — card `allocation` (vol-targeting input); its test ran in the condition
  mode, so `cond_vol_blend_track_a_rp` is `overlay`.
- IDEA-006 (month-end rebalancing) — `event`: the spec trades only the last five weekdays of the
  month (scope `time_series`).
- `rp_trend_book_v1` — `allocation`, not `overlay`: the book is built by ERC across sleeves plus vol
  targeting; the IDEA-037 trend gate only scales its sleeves, and as the one return forecast in the
  book it sets the style (`momentum_trend`).
- `duration_carry_xs_idea049` — `cross_sectional` (it ranked the ladder), though a curve trade is
  often called relative value.

Views:

```bash
python -m alpha_research.ideas queue --construction cross_sectional   # also --style, --asset
python -m alpha_research.ideas inputs --asset equity
python -m alpha_research.ideas coverage            # construction x asset of the cards (screened)
python -m alpha_research.ideas axes IDEA-0NN --construction event --style macro --asset rates
python -m alpha_research.pool list --construction allocation
python -m alpha_research.research_pack index       # RESEARCH_INDEX.md + browser, grouped by construction
```

`RESEARCH_INDEX.md` and the research browser group every recorded test by construction with
tested / passed / failed counts, and show a construction × asset coverage table (tests, and the
IDEAS cards there in brackets) so the under-explored kinds are visible.

## 4. Point-in-time discipline and the research facade

Reviews and signal bundles read data only through the research facade
`alpha_research/quant_data/research.py` (`load(kind, ids, start, end, research_clock)`):
the verified lake only, no network. Every row is keyed by the date it became known; the research
clock (the embargo cutoff) cuts by that date. A read is refused unless every source dataset has a
PASS / WARN sign-off in `docs/data/ledger.jsonl`, and the sign-offs used are listed in the run's
data lineage. Review prices are the lake's total-return index. A ticker that is not in the lake
fails the review: add it to `config/universe/etf_lake.yaml`, ingest it and sign it off first.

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
