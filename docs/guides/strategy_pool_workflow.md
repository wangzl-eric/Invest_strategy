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
| `gate_rules` | the rule set the book is judged under (default `1`); see "Gate rule sets" below |
| `base_book` | `true` for a base book, a core that holds documented premia; it has its own rule set and declares the rule's 60/40 as `benchmark_portfolio`; see "A base book" below |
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
| `book_rule.json`, `book_rule_streams.parquet` | a base book only: what rule A read against the 60/40, and the daily streams it read it from |
| `review.json`, `review.md`, `quantstats_report.html` | standardized review bundle (reporting layer) |

**QC behavior:** end-side coverage gaps **fail** (stale cache / dead feed); start-side gaps
**warn** (usually genuine inception — e.g. XLC listed 2018). The data layer auto-refreshes a
stale local cache (prices > 7 days behind, macro > 75 days) and falls back to the stale copy
if the API is unreachable.

**Verdict semantics:** `PASS` = all pre-committed gates satisfied; `REVISE` = at least one
failed. Either way the run is registered and the pool entry stays `candidate` —
**promotion is always a human decision**.

### Gate rule sets (UP-26, owner decision DX50)

How a test is judged can change over time without changing any result already recorded.
A `signal.yaml` or a pool `manifest.yaml` declares `gate_rules: N`, the rule set it is
judged under, and keeps it for life:

- **Rule set 1** is the rules in force until DX50. It lives in code
  (`alpha_research/factory/config.py`: `SCREEN_RULES_V1`, `REVIEW_RULES_V1`), needs no
  config and cannot be redefined. A spec that does not say `gate_rules` is under set 1, and
  its spec hash is the one it had before UP-26.
- **Later sets** live in `factory_config.yaml` under `gate_rules.{screen|review}.sets`, with
  `current` naming the set a new test must declare (a base book: `review.current_base_book`).
  Like the rest of that file they are owner-only. A set, once in the config, is frozen: a unit
  test pins its values.
- A recorded quick screen refuses a spec that does not declare the current screen set. A
  review refuses a **new** spec that does not declare the current review set; a spec first
  reviewed under an earlier set finishes under that set (its final run included).
- A set above 1 is part of the spec hash, so the same idea under a new set is a new spec
  and needs its own pre-check.

**Screen rule set 3 is the current set for screens (owner decision DX95, in force from the merge
of its config PR); review rule set 2 is the current set for reviews (DX51, 2026-12-01).** A new
`signal.yaml` declares `gate_rules: 3` and a new pool `manifest.yaml` `gate_rules: 2`; a base book
declares `base_book: true` and `gate_rules: 3` (below). Screen rule set 2 was current from 2026-12-01
to the set-3 config PR.

| | Rule set 1 | Rule set 2 |
|---|---|---|
| Screen, time series: the baselines | against each baseline, a higher mean IC and a spanning alpha above 0 | one regression of the signal's book on the baseline books together, alpha t above 1.645 |
| Screen, cross-sectional: the baselines | against each baseline, a higher mean IC and a spanning alpha above 0 | unchanged |
| Screen: BH-adjusted p limit | `quick_screen.bh_adjusted_p_max` (0.067) | unchanged |
| Screen: lag of the IC t-stat | the horizon | from the IC's own persistence (Andrews), never below the horizon |
| Screen: t on the non-overlapping subsample | shown | a pass condition: at least 1.282 |
| Review: max-drawdown kill | below `max_drawdown_limit` (−30 %) | a never-short book: below −30 % **and** more than 10 points beyond the manifest's `benchmark` (buy and hold) since the same peak. A book with any short, or without usable benchmark returns, keeps the absolute rule |

Evidence, on simulated markets only: `docs/calibration/UP-26_gate_settings_calibration.md`.
How often a quick screen passes under rule set 2, by universe, scope and planted IC:
`docs/calibration/UP-26_rule_set_2_screen_power.md`. The research lead's prior reads the table
of the rule set a spec declares (`python -m alpha_research.lead power …`, `lead prior <spec>`).

**Screen rule set 3 (UP-29, owner decision DX95, 2026-12-07)** keeps every gate value of set 2
and changes how the screen's books are costed:

| | Rule sets 1 and 2 | Rule set 3 |
|---|---|---|
| Trading | every rebalance day, to the target | a no-trade band on every costed book (signal, long-only, each baseline, equal-weight long, the DX93 raw-Sharpe line): a holding more than b = 0.25 / n_t from its target trades to the band's edge, else it does not trade; n_t = instruments with a valid open-to-open return that day; books start flat |
| Cost, ETF spec | 5 bp one way for every ETF | each ETF's measured one-way cost: half its published 30-day median spread (G70's regression spread where none is published) + IBKR tiered fees on the design capital over the spec's instruments, floor 2 bp; an ETF missing from the table pays 5 bp and the report lists it |
| Cost, futures spec | 5 bp | 5 bp, and the report says so; the band applies |
| Report | the 1x line | the 1x line, the band, the cost, and the net results at 2x the charged cost (signal book, long-only book, joint spanning alpha t), shown and never gated |

The cost table is a committed, dated file, `alpha_research/backtests/costs/tables/
etf_screen_costs_<YYYYMMDD>.csv` (built from G70's outputs by `python -m
alpha_research.backtests.costs.screen_costs build ...`); a screen uses the latest one and records
its name and sha256 in `signal_eval.json` (`cost_model`). It is refreshed once a year from the
issuers' pages as a new dated file and a data-tracker event (`python -m
alpha_research.quant_data.tracker note costs/etf_screen_costs ...`). Pass probability under set 3:
`docs/calibration/UP-29_rule_set_3_screen_power.md` (judged under the candidate block
`docs/calibration/UP-29_candidate_rule_set_3.yaml`); design note
`docs/plans/2026-12-07_screen_rule_set_3_design.md`.

**A base book: review rule set 3 (G108, owner decision DX117, 2026-12-12; in force from the merge of
its config PR).** A base book is a core that holds documented premia. Twenty years cannot prove a
Sharpe of about 0.5, so rule set 2 would fail almost every such book on DSR and minimum backtest length.
Rule A asks another question: is the book not clearly worse than a 60/40 on return, and better on
losses? Four lines, read on the executable replay against 60% SPY / 40% IEF (total returns, reset
each month, no costs), and all must hold:

| Line | Reads | Limit |
|---|---|---|
| `book_sharpe_shortfall` | how far the book's Sharpe is below the 60/40's | less than one standard error of the difference (Memmel 2003, daily returns over cash) |
| `book_drawdown` | the book's max drawdown, scaled to the 60/40's volatility | no deeper than the 60/40's |
| `book_worst_months` | the book's mean total return over the 60/40's worst tenth of months | at least 0 |
| `book_spy_beta` | the book's SPY beta as run | at most 0.3 |

DSR and minimum backtest length are shown with their pass mark and marked `reported only`
(`binding: false` in `gates.json`); every other gate and kill of set 2 decides as before. A line that
cannot be read fails. A failed line gives REVISE; a breached kill gives KILL.

A manifest reaches the set by declaring `base_book: true`, `gate_rules: 3` and
`benchmark_portfolio: {SPY: 0.6, IEF: 0.4}`. The review refuses a base book under any other set and any
other book under this one, before it loads data. Every base-book spec is a counted trial like any
other. The recorded `rp_trend_book_v1` fails the third line (−0.26% a month) and a unit test pins that
answer. Evidence: `docs/calibration/G108_base_book_rule.md` (`scripts/g108_base_book_rule.py`); code:
`alpha_research/review/book_rule.py`.

A spec recorded under rule set 1 is replayed under rule set 1 and its verdict does not move.
Screening such an idea again under rule set 2 is a new spec (a new folder and id, never an edit
of the recorded one) and a new counted trial. Only the cards the research lead's weekly plan
names are screened again.

A spec with a recorded PASS is never screened again as a trial (owner decision DX52): the
recorded screen refuses it, and its ledger row and p-value stay as recorded. How it holds at a
later research clock is a diagnostic, `python -m alpha_research.signals clock-rerun <spec>`: one
`signal_diagnostics` row, outside every trial count and every Benjamini-Hochberg family.

What a later set can change:

| Kind | Key | Meaning |
|---|---|---|
| screen | `time_series_baseline_rule: spanning_only` | a time-series signal beats a baseline on spanning alpha alone, one regression per baseline (set 1 also asks for a higher raw IC) |
| screen | `time_series_baseline_rule: spanning_joint` | the same, read from one regression of the signal's book on all the baseline books together: every baseline is beaten or none is |
| screen | `time_series_spanning_min_tstat` | the least spanning-alpha t, against each baseline or against them together under `spanning_joint` (set 1: above 0) |
| screen | `time_series_bh_adjusted_p_max` | the BH-adjusted p limit of a time-series signal (set 1: `quick_screen.bh_adjusted_p_max`) |
| screen | `ic_tstat_method: newey_west_andrews` | the Newey-West lag follows the IC's own persistence (Andrews 1991 plug-in), never below the horizon |
| screen | `nonoverlap_tstat_min` | a fourth pass condition: the t on every h-th IC observation |
| screen | `no_trade_band` | a no-trade band of this share of an equal slot on every costed book (set 3: 0.25) |
| screen | `cost_model: etf_measured` | each ETF's measured one-way cost from the dated table, with `cost_floor_bps` (set 3: 2) and `cost_missing_bps` for an ETF the table lacks (set 3: 5) |
| screen | `cost_stress_multiple` | the net results at this multiple of the charged cost, shown and never gated (set 3: 2) |
| review | `max_drawdown.rule: relative_long_only` | a never-short book below `max_drawdown_limit` is killed only if it also lost more than `max_excess_drawdown` beyond its `reference` (`equal_weight_baseline` or `benchmark`) since the same peak; a book with any short keeps the absolute rule |
| review | `applies_to: base_book` | the set judges base books (`base_book: true` in the manifest) and nothing else; the three keys below need it |
| review | `book_rule` | the reference mix and the limits of rule A. `worst_month_return`: `total` or `over_cash`; `spy_beta_at`: `as_run` or `reference_volatility` |
| review | `reported_only` | gates and kills that are computed and shown and do not decide |
| review | `max_drawdown.limit` | a base book's own max-drawdown kill, under `rule: absolute`; it may only be tighter than `max_drawdown_limit` (set 3: not set) |

Under `spanning_only` and `spanning_joint` the alpha is the only evidence, so a missing
regression is a fail: a baseline that holds positions but has no regression is not beaten,
and under `spanning_joint` no joint regression means no baseline is beaten. A baseline that
holds nothing in the scope is skipped, as under set 1. The verdict and the pack report of
a later set say how the baselines were judged (a `Baseline rule` row).

The absolute max drawdown stays in every report. Candidate values are tried on simulated
markets before anything is proposed, and the evidence for a set is under `docs/calibration/`:

```bash
# a study judged under a candidate block (the block as it would enter factory_config.yaml)
python -m alpha_research.planted run --name <study> --seed <fresh seed> --rules <yaml> --save-series
# the second null: a time-series score that is long most of the time and has no skill
python -m alpha_research.planted run --name <study>_b10 --scopes time_series --score-bias 1.0 --save-series
# every candidate on the saved runs, without running a screen again (--with: more studies)
python -m alpha_research.planted.gate_calibration screen --name <study> --with <study>_b10 --rules <yaml>
python -m alpha_research.planted.gate_calibration drawdown --name <study>
# a set's quick-screen pass-probability table, from saved studies judged under exactly that set
# (refused otherwise); the research lead's prior reads the table. Before the config defines the
# set, --rules names the candidate block (UP-29); --ics picks the planted ICs of a study
python -m alpha_research.planted rule-set-power --rule-set <N> --names <study> [<study> ...] --out docs/calibration/<file>.md [--rules <yaml>]
```

A time-series rule has to hold under both nulls. The zero-mean score has no edge at all;
the long-biased one earns the market's drift, passes the IC test almost every time, and
only its spanning alpha can show that it has no skill.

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
