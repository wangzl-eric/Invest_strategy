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
| `universe_rules` | the tradable universe the book is checked against (default `1`); see "Universe versions" below |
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
| `sensitivity.json` | cost grid (1×/2×/3×) + per-param ±20/40% Sharpe grid; outermost numbers only. Nested ones, halved to doubled, in and out of sample: `review.param_read`, shown only ([guide](parameter_sensitivity.md)) |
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

**The page the owner opens (G287, 2026-12-24).** Give the run its entry in `alpha_research/research/lineage/models.yaml`, then
`python -m alpha_research.research_pack build <manifest> --run <run_id>`: beside the notebook and `report.md` it writes the
Chinese page of the review, which the card's 回测报告 button opens. `docs/guides/research_home_page.md`, "The page of a formal review".

**Scripts and tests before a reader (charter P10, 2026-12-27).** The numbers of a review rest on what a program repeats: the
replay, the engine reconciliation and `python -m alpha_research.research_pack check`. The audit by a fresh agent and the
adversarial review after a pass come on top of these checks and never replace one.

**Then zoom into the worst stretches (owner, 2026-12-12).** Every review owes an episode review of the book's three
worst drawdowns: prices, positions, loss by holding, macro, liquidity, in the fixed daily format. It reads the saved
run and is not a trial. Commands, reading order and the guard against fitting one event: `docs/guides/event_study.md`
(skill `event-study`).

### Gate rule sets (UP-26, owner decision DX50)

How a test is judged can change over time without changing any result already recorded.
A `signal.yaml` or a pool `manifest.yaml` declares `gate_rules: N`, the rule set it is
judged under, and keeps it for life:

- **Rule set 1** is the rules in force until DX50. It lives in code
  (`alpha_research/factory/config.py`: `SCREEN_RULES_V1`, `REVIEW_RULES_V1`), needs no
  config and cannot be redefined. A spec that does not say `gate_rules` is under set 1, and
  its spec hash is the one it had before UP-26.
- **Later sets** live in `factory_config.yaml` under `gate_rules.{screen|review}.sets`, with
  `current` naming the set a new test must declare. Like the rest of that file they are
  owner-only. A set, once in the config, is frozen: a unit test pins its values.
- A recorded quick screen refuses a spec that does not declare the current screen set. A
  review refuses a **new** spec that does not declare the current review set; a spec first
  reviewed under an earlier set finishes under that set (its final run included).
- A set above 1 is part of the spec hash, so the same idea under a new set is a new spec
  and needs its own pre-check.

**Screen rule set 4 is the current set for screens and review rule set 5 the current set for reviews
(owner decisions DX195, 2026-12-24, and DX212, 2026-12-27; both in force from the merge of the G300 PR).** A new `signal.yaml`
declares `gate_rules: 4` and a new pool `manifest.yaml` `gate_rules: 5`. Before that merge the current
sets are screen 3 (DX95, from its config PR of 2026-12-07) and review 4 (DX131, from the G124 PR).
Screen rule set 2 was current from 2026-12-01 to the set-3 config PR; review rule set 2 (DX51) from
2026-12-01 to the G124 PR. What sets 4 and 5 change: "Screen rule set 4 and review rule set 5" below.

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
`docs/calibration/UP-26_rule_set_2_screen_power.md`. No pass chance is read off these tables
before a trial (owner decision DX165, 2026-12-21): that gate is the pre-check's `economic_case`.

**Review rule set 4 (G124, owner decision DX131, 2026-12-13)** is review set 2 with one change: the
minimum-backtest-length gate is read at the evidence tier's own DSR level, the number in
`gates.candidate_to_paper.min_dsr` (documented 0.80, novel 0.95). Sets 1 and 2 read it at 95% for
every tier. The length gate asks "would this Sharpe still be there after the best of N worthless
tries", the same question as the DSR gate, so a documented book that passed DSR at 0.80 was then
stopped here at 0.95. With 13 trials and 4,921 sessions the bar moves from an observed Sharpe of
0.80 to 0.62 for a documented book and stays at 0.80 for a novel one. A manifest that tightens its
own `min_dsr` does not move the length gate. `stats_battery.json` and `gates.json` name the
confidence a set-4 review used. Simulation: `docs/calibration/G124_length_tier.md`. Number 3 is
left to the base-book set proposed in the G108 PR.

**Screen rule set 4 and review rule set 5 (G300, owner decision DX195, 2026-12-24; in force from the
merge of the G300 PR).** They judge tests recorded from then on. A recorded screen, look or review keeps
its rule set, its numbers and its verdict, and is never run again because of them. Screen set 4 is set 3
value for value plus rules 1 to 4; review set 5 is set 4 value for value plus rule 5. The only number is
1.645, the line already in force for time-series specs since DX51.

1. **Cash is charged in full** (`cash_accrual: sessions_252`). Each trading session charges the annual
   T-bill rate (DTB3) / 252, the review's formula, so a year of sessions charges the whole rate. Before:
   DTB3 / 360 a session, about 70% of the rate in a year. A book that is mostly long looks a little worse
   than before, a time-series book that is often short a little better: its short side also earned too little.
2. **An old method plus a switch must first beat itself without the switch**
   (`switch_rule: spanning_joint_with_ungated`, `switch_spanning_min_tstat: 1.645`). The same method
   without the switch joins the comparison. What the switched book earns beyond all its controls, that one
   included, must be significant: one joint spanning alpha with a HAC t above 1.645. For such a spec this
   replaces "a higher mean IC and a spanning alpha above 0 against each baseline": the two mean ICs were
   averages over different days. The spec declares the method without the switch, and the screen builds that
   score and its book itself:
   ```yaml
   switch:
     ungated: {fn: my_package.my_module:old_score, params: {lookback: 252}}   # what the score is without the switch
     why: "What the switch is and why it should help"                         # prose, outside the spec hash
   ```
   A cross-sectional spec whose whole target book is empty on days when its inputs exist, without a
   `switch:` block, is refused before anything is recorded. Such days count between the first and the last
   day with a book, each one, rebalance day or not. A dry run is not refused; it warns.
   **Known side effect: honest single days.** A score that is one market move times each fund's sensitivity
   is zero for every fund on a day that move is exactly zero (IDEA-055: the oil fund closed where it had
   closed 21 sessions earlier, on 7 days; IDEA-017: its gap was exactly 0 on one day). No data are missing
   there and there is nothing to repair. The rule has no exception for it, since "a few days" would be a new
   line the owner has not set. Do not change a correct score, and do not declare a switch that does not
   exist: take the case to the owner. If data really are missing, repair them.
   **What the code cannot see, so the pre-check (skill `spec-check`) asks:** whether a time-series score is an
   old score times a state (the code does not refuse those: they already meet the joint alpha against
   always-long); whether a switch is on in one stretch only or goes off for good (those empty days look like
   a warm-up or an input that ends); whether a declared `switch:` exists at all, since declaring one changes
   how the baselines are judged; and whether `ungated` really is the same method without it.
3. **A target of zero goes to zero** (`zero_target: full_exit`). On a rebalance day, an instrument whose
   target is zero (up to the rounding of the arithmetic) and that can trade is closed in full. Every other target keeps set 3's no-trade
   band, entries included. The same rule holds for every costed book of the screen, so an equal-weight
   comparison book behind the same switch empties too. Before: a zero target was sold only to the band's edge.
4. **A card's own earlier tries count, and never help** (`own_tries: count_only`). Every earlier look and
   every earlier test in the same family that names the same card enters the family's multiple-testing
   correction (BH) with p = 1: it counts as a try and cannot lower the bar. The rows of other cards are
   unchanged. The card is found by its name, so a spec whose `idea_ids` is empty or not spelled `IDEA-NNN`,
   one per entry, is refused. The audit had found this for looks only; earlier specs of the same card open the same door, so
   the research lead widened the wording to both and told the owner.
5. **An unlisted fund takes no slot** (`equal_weight_baseline: listed_only`). The review's equal-weight book
   splits its money at each rebalance only over the funds that have a price that day; a fund joins at the
   first rebalance after its listing. It covers the strategy's own window: it starts on the first day the
   runner issues weights, so a runner should issue missing values, not zeros, while it warms up. A listed fund
   whose price is missing on a rebalance day also sits out until the next one. Before: an unlisted fund kept
   an empty slot that earned nothing, not even interest, which set the comparison too low.

What they do not cover: a `condition.yaml` declares no gate rule set, so rules 1 to 4 do not reach it. Rules
1 to 3 have nothing to repair in a book test: it charges the full bill rate, compares the book with and
without the switch, and has no no-trade band. **Rule 4 is a gap that stays open there:** a card's own earlier
good result can still lower the bar of its next conditional test (it happened once, IDEA-047's second test:
adjusted p 0.348 as recorded, 0.522 with its own earlier row at 1; FAIL either way). Closing it needs an owner
decision. The labels of a conditional test on a signal follow that signal's own rule set for cash. A
cross-sectional spec without a switch keeps set 3's baseline rule. The planted-signal harness sizes its
signals at DTB3 / 360 (simulated markets, a code check). Tests: `tests/unit/test_g300_rule_sets.py`.

### Universe versions (G184, owner decisions DX144, DX159 and DX163)

What a spec may trade is versioned the same way as how it is judged. A `signal.yaml`, a
`condition.yaml` or a pool `manifest.yaml` declares `universe_rules: N` and keeps it for life:

- **Version 1** is the universe in force until DX159: the local list, the core pool and the 30-day
  minimum hold (DX38). It lives in `core/universe.py`. A spec that does not say `universe_rules` is
  under it, with the spec hash it always had.
- **Version 2** is current for new specs (`factory_config.yaml` → `universe_rules`). Every product is
  permitted, leveraged and inverse ones included (DX163). The committed core pool is tradable as it
  is: no local list, no minimum hold, and its selection rule is unchanged (DX22). ETFs are long only,
  nothing trades faster than daily, futures books stay research-only, ZQ and SDA feed signals only.
- **Permission is not data.** Outside the core pool a spec can use only what
  `config/universe/signed_off_products.yaml` lists: products and futures roots whose data is in the
  lake and signed off. Everything else is refused with "no signed-off data". That file grows with the
  lake and needs no new version; a unit test checks every row against the data ledger. A spec names the
  full-size futures root, never the micro.
- **A leveraged or inverse product needs its `friction`** (DX163), one entry per ticker, on a signal, a
  condition on a book, or a pool manifest. A version 2 spec without it is refused:
  ```yaml
  friction:
    UVXY: {daily_reset: in_price, fee: in_price, financing: in_price, spread_bps: 5}
  ```
  `in_price` means the returns come from the product's own traded prices, which already carry that
  loss. Returns built from the underlying index need a number instead, percent a year. The spread is
  never in a closing price: always a number, basis points one way. The declaration is in the spec hash.
  No engine charges it yet; that comes with the wiring of these products' prices.
- A recorded screen, a recorded condition and a new review refuse a spec that does not
  declare the current version, or that trades something outside it, before a trial is spent. A
  condition on a recorded signal keeps that signal's instruments; a signal that was never recorded
  is checked as a new spec. A rebalance word must be a known frequency of a day or longer. Signal
  inputs are never checked. A recorded spec is replayed, never recorded a second time.
- A version above 1 is in the spec hash. A version in the config is frozen (a unit test pins it): a
  change is a new version, and it is the owner's.
- New study code asks `alpha_research.factory.universe.tradable_registry()` for the current version;
  `TradableRegistry.load()` stays on version 1 for the recorded studies that call it.
- Signed off is not wired: the screen and the review cannot read VIX product prices or non-US bond
  contracts yet. Table of classes: `docs/plans/2026-12-20_tradable_universe_v2.md`.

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
alpha_research.quant_data.tracker note costs/etf_screen_costs ...`). How often set 3 passes a
planted signal on simulated markets:
`docs/calibration/UP-29_rule_set_3_screen_power.md` (judged under the candidate block
`docs/calibration/UP-29_candidate_rule_set_3.yaml`); design note
`docs/plans/2026-12-07_screen_rule_set_3_design.md`.

A spec recorded under rule set 1 is replayed under rule set 1 and its verdict does not move.
Screening such an idea again under rule set 2 is a new spec (a new folder and id, never an edit
of the recorded one) and a new counted trial. Only the cards the research lead's weekly plan
names are screened again.

A spec with a recorded PASS is never screened again as a trial (owner decision DX52): the
recorded screen refuses it, and its ledger row and p-value stay as recorded. How it holds at a
later research clock is a diagnostic, `python -m alpha_research.signals clock-rerun <spec>`: one
`signal_diagnostics` row, outside every trial count and every Benjamini-Hochberg family.

**A run that counted and never got its ledger row (G200).** A look or a book trial that ran outside `run_look`, the screen or
the review is entered afterwards, never typed in by hand:

```bash
python -m alpha_research.signals ledger-late <entries.json>          # check and show, nothing written
python -m alpha_research.signals ledger-late <entries.json> --write  # record: all rows or none
```

The entry names the run's committed record (PR, commit, path, run); the command reads every number from it. The commit must be on
`origin/main`, and its full hash is stored. The row is marked
`recorded_late`, carries the run's own time (`ran_at`) and source (`source_ref`), and keeps the moment of writing in
`created_at`. Its identity is `log:` plus the hash of the record, since the run never had a spec hash. Recorded values do not
move. A late row has no family-adjusted p. The command refuses:

- a late screen, and any verdict of a book other than `FAIL`, `BASE` or `NOT_PROMOTED`, or one the record contradicts;
- a run that has a row: the same record, the same `run_id`, or the same path, run and time after the log was written again;
- a book without its Sharpe, or without a trial count and the file and sentence that state it (`n_trials_from`);
- a look whose `p7_looks.json` cannot be written: the rows and that file are saved together or not at all.

**What a late row counts for.** A look counts for later tests of its **family**. A book counts only for later reviews under the
same **strategy name**; no code reads a book row's family. With G144's five rungs and G138's run in the ledger, a review named
`modular_base_book_v2` starts at 6 trials and `best_book_v2` at 2. The same book under another name, such as `base_book_v2`,
still starts at 1, so **its manifest must declare those runs** in `n_trials`.

Each entry says why the run belongs to its family. A whole book goes with the books (`experiment_ledger`, the manifest track),
never into a signal family: it has no p-value of its own, and one made from its Sharpe would measure the return of holding the
assets. Format: `alpha_research/signals/late.py`; first use: `docs/plans/2026-12-21_g199_late_entries.json`.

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
| review | `min_length_confidence: evidence_tier` | the minimum-backtest-length gate is read at the evidence tier's DSR level instead of 95% (set 4) |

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
# a set's quick-screen pass table, from saved studies judged under exactly that set
# (refused otherwise); it documents the set, no trial gate reads it (DX165). Before the config defines the
# set, --rules names the candidate block (UP-29); --ics picks the planted ICs of a study
python -m alpha_research.planted rule-set-power --rule-set <N> --names <study> [<study> ...] --out docs/calibration/<file>.md [--rules <yaml>]
```

A time-series rule has to hold under both nulls. The zero-mean score has no edge at all;
the long-biased one earns the market's drift, passes the IC test almost every time, and
only its spanning alpha can show that it has no skill.

### Every recorded test once more, after a rule or code change (G311)

```bash
python -m alpha_research.research_pack rerun-all [--only ID ...] [--out DIR] [--workers N] [--fresh]
python -m alpha_research.research_pack rerun-all --explain ID [--out DIR]   # which rule of the current set moved it
```

The owner's Chinese page of a complete run is in `knowledge/studies/2026-12-27_rerun_all/`. It is built, never edited:

```bash
python knowledge/studies/2026-12-27_rerun_all/count.py --out data/rerun_all --write          # counts.json
python knowledge/studies/2026-12-27_rerun_all/build_page.py --extract --out data/rerun_all   # rows.json, then the page
```

A test on licensed exchange prices is counted as a test and stays out of every count that goes gate by gate, so that
no gate of it can be got by subtraction. `rows.json` also keeps the list of what the command left out (`summary.json`),
and for the other tests the drawdown of each column, whether today's column is comparable and a conditional test's own
measure. A sentence about a card (closed, or picked for the pool) is checked against `IDEAS.md` when the page is built.
`rows.json` keeps of a test on licensed exchange prices its name, day and outcome words only. The reasons a number or
an outcome differs are written by hand in `causes.yaml`, with the sizes the page shows under `page_numbers`; a new run
whose differences have no line there stops the build.

It reads the list from the record (signal ledger rows with verdict PASS or FAIL, and formal reviews whose saved
folder holds target weights), so a new test joins by itself. Each test gets three columns with the same signal,
parameters, window and research clock: **recorded** (as it stands), **again** (today's code and data under the rule
set it was recorded with: shows drift) and **now** (the saved signal and data under the current sets, all rules
together, or "refused before the test" with the reason). Per column: net Sharpe, the test's statistic, every gate
and the deepest fall of the net returns scaled to 10% volatility. Recorded numbers that do not come back within a
relative 1e-6 (absolute 1e-9) are listed one by one; the cause is for a person to check.

**Verdict words.** Recorded and again carry `gate_verdict` (gates and kills alone) and `verdict`. For a review the
two can differ: tradability, a research-only book and forced runs stand outside the gates (NON_TRADABLE,
PROVISIONAL, RESEARCH_ONLY, FORCED). `now` is never a verdict: it says whether the gates would all pass
(`gates_today`), names those that would not, and lists the limits that apply (counts, never instrument names).

**Comparable.** `now` reads saved data. It is marked `comparable` only when that data and signal give the record
back under the recorded rules (`control` lists what moved, a changed saved portfolio included) and nothing the run
needs was left unsaved. Reviews 611aceeb and 995752b0 saved no open prices and no cash rate: their `now` column
fills with a 2-bar shift, starts from the saved positions taken back by that shift, and is not comparable. A review
with no `data_lineage.json` states the window used (`window`).

**Today's rules for a review and for a book.** Only `again` reads today's data. A review's `now` takes today's
universe rules as well as today's gate rules, and every review is compared with the pool run its own record names
(the saved run that gives back the correlation the record holds; where there is none, the column says so). Each
result also carries `not_a_gate_etfs_held_short`, the number of ETFs its recorded book holds short: a fact, not a gate.

**For the owner.** A row is flagged when the outcome of `again` or of `now` differs from the record; the line says
which. Such a row is neither a pass nor a fail. The same idea under the current set is a new spec and a new counted
trial, which only the owner starts.

Nothing is recorded: no ledger or pool row, no stages, no report version, no card, no verdict. The only files
written are under `--out` (default `data/rerun_all/`, git-ignored): one JSON per test and `summary.json`. An `--out`
inside `data_lake`, `data/signal_runs`, `data/backtest_runs`, `alpha_research/research` or a spec folder is refused.
A run that stopped goes on where it was. A finished file is used again only when the code commit (no local edits),
the spec hash, the saved run's files and ledger row, the local tradable list and the data files it read are all
unchanged; `--fresh` ignores finished files. `summary.json` is removed when a run starts, and counts a test as done
only when its file is current: errors, tests not run and stale files stand in `could_not_run`. Exit code 1 means a
chosen test stopped with an error; its file says why.

Numbers that rest on CME or Cboe settles, or belong to a spec with `WITHHELD.md`, carry `vendor: true` and never
leave the output folder. IDEA-017, 051, 067 and 070 had one run each: all their columns start from the saved signal
stages, never from raw data.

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

### Before a strategy enters: look at it beside the pool (G278, 2026-12-23)

`http://localhost:8765/basket` (策略篮子 on the research home page) puts saved strategies together like a shopping cart and
shows what one more would do to the pool. A strategy that is weak alone can still earn a place if it moves differently from
what is there. Read three things, in this order:

1. **The hurdle.** A small position raises the pool's Sharpe only if the strategy's own Sharpe is above *its correlation with
   the pool x the pool's Sharpe* (Benhamou & Guez 2018, arXiv:1807.09864, proposition 3). A pool at 0.5 and a correlation of
   0.3 ask for 0.15. The page also gives the t of the gap: well below 2, the gap can be luck. Level with the hurdle (0.00
   apart) it makes no difference whether the strategy goes in.
2. **The bad months.** What each earned in SPY's worst tenth of months, and in how many of them both lost money. Two
   strategies that part company in calm years and fall together in a crash do not diversify. The correlation inside those
   months stands beside it, but does not decide: two books that lose in every one of them can still show a negative number.
3. **Before and after,** at 10% volatility: Sharpe, drawdown and Calmar of the pool, with a small part of the new strategy (one to
   nine of the pool, both at the same volatility), and with the share the chosen weighting gives it. The page says both shares,
   of the money and of the risk: half the money can be nearly all the risk, and the small part is often 4% of it, not a tenth.

A saved book is worked out on paper, except a review of today, which saves its share-by-share replay as its curve. Where another run has
a replay beside its book, the page asks the hurdle of both and answers with the worse one. IDEA-070 long only is the example: on paper 0.22 against a hurdle of 0.16, bought and sold in whole shares 0.07, so the
answer is no for now: 卡片通过了，纸面也过了门槛，但逐股回放没过，先不加. That answer is the first line of the result. The basket's Sharpe stands under it, and where the replays make it lower, that number comes
first: 0.38 for the pool with this one, 0.46 on paper, 0.52 for the pool alone.

What it is not: a test, a gate or a registration. Every number is in sample, from the returns the recorded runs saved; nothing
is run again and nothing is written to `strategy_pool`. 存下这个篮子 only keeps a basket on the owner's own list. A strategy
still enters as a candidate through `review run`, and `pool promote` still takes the owner's word. The page counts the
different baskets that were looked at; one strategy read beside the pool is one of them, and so are the same strategies under
another weighting (of two strategies the first three weightings are the same basket and count once). If one becomes a card, that count goes into its `n_trials`: the best of many looks good by luck. A run whose spec folder holds `WITHHELD.md` is marked
只在本机看，不要外传: its numbers stay out of git, PRs and messages. A book without the mark is not cleared by that. The calculation is `alpha_research/portfolio/basket.py`; how the page works is in
[research_home_page.md](research_home_page.md#the-strategy-basket-g278-owner-by-voice-2026-12-23).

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
- **Pool:** the book registers at `candidate` and `promote --to paper|live` refuses it. The strategy basket (above) reads
  `RESEARCH_ONLY` as a pass that may not be traded yet (正式评审过了，但只供研究，还不能上模拟盘) and asks for margin, not a loan.
- **Spec hash:** `futures_roots` enters the hash only when set, and `research_only` never does,
  so every ETF manifest keeps its hash.
- **Review run:** `python -m alpha_research.review run <manifest>` runs the full battery on a
  futures book. What the review needs:
  - The universe is futures roots only.
  - `rebalance.execution_convention: t+1_close`: decide on settle *t*, fill at settle *t+1* (DX40).
  - Every root has its settlement chain in the lake (HO and RB since the 2026-12 extension).
  - There is no `benchmark_portfolio`.

  `review.pipeline.check_futures_review` refuses anything else before data is read. How the
  review treats a futures book:
  - **Prices:** the CME continuous series from the signed-off chain, read as a returns index
    `(1 + r).cumprod()` of the contract held overnight. It is never a back-adjusted level and
    has no EIA splice. The `benchmark` and signal inputs still come from the ETF lake.
  - **Dates (G111, 2026-12-13):** screen and replay run on trading sessions. Friday's settle is
    mostly published on Sunday; its return still sits on Friday, where the ETF close is. On the
    publication days a book of ES lost 518 of SPY's 2,702 closes from 2015 to 2025-09, nearly all
    Fridays; by session it loses 5.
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
data lineage. VIX futures, volatility indices, VIX ETPs and the Ken French
factors have their own kinds (`docs/guides/local_file_ingest.md`).
Review prices are the lake's total-return index. A ticker that is not in the lake
fails the review: add it to `config/universe/etf_lake.yaml`, ingest it and sign it off first.

One kind is used on the day it describes: `futures_returns`, the daily return of the futures contract
held overnight (G111). Its `date` is still the publication day, so the clock cuts by what was known,
but `wide` and the signal bundle index it by session: Friday's return belongs to Friday, and its settle
comes out on Sunday, before Monday's trade. `futures_curve` and the FRED series stay on their
publication days and have no Friday row. Before you combine them with returns, carry them onto the
sessions: forward-fill over the union of both date sets, then keep the sessions.

A new review trades universe version 2 ("Universe versions" above). The rest of this paragraph is
version 1, which every book reviewed before it keeps. A review may trade only the core pool
(`config/universe/core_etfs.yaml`, ∩ the local tradable list). Since owner decision DX38 (2026-11-16) that is the theme pool: one ETF per theme, 104 picks
plus cash. An ETF off the exempt list is tradable with a 30-day minimum hold — per lot, FIFO, in
calendar days. The screen, the native engine and the replay all apply it: a sale waits until the
lot is old enough, and the weight stays in the name meanwhile (the cash leg finances any
shortfall). `replay.json` `min_hold` gives the count of such ETFs, never the names.

For ad-hoc work outside reviews,
`quant_data.api.get_data` (local first, network fallback) ships macro/FRED series **availability-dated by default**
(`pit=True`): each observation's date is shifted by a conservative publication lag
(`quant_data/pit.py`, e.g. CPI +56d, employment +40d, market-derived series +1d; unknown
series get a spacing-based conservative fallback + warning). The original reference date is
kept in a `reference_date` column. The review pipeline's macro loader additionally as-of
aligns series to the price calendar (`pit.as_of_series`) so a strategy can never see an
unpublished print. `pit=False` is for display/debugging only and logs a warning.

Two weekly Fed releases are dated by a release rule and not by a number of days (G286, 2026-12-23;
`pit.WeeklyRelease`). Both come out after the New York close, so the first close that can use a value is the
next day's; a federal holiday on the release day moves it to the next business day.

| Release | Series | Comes out | First usable close |
|---|---|---|---|
| H.10, exchange rates and dollar index | `DTWEXBGS`, `DEXUSEU`, `DEXJPUS`; any other `DEX*` or `DTWEX*` id | Monday 16:15 New York, with the whole week before | Tuesday (Wednesday after a Monday holiday): 4 to 9 days after the value's own date |
| H.4.1, the Fed's balance sheet | `WALCL`, `WTREGEN`, `WRESBAL`, `TREAS*` | Thursday 16:30, with Wednesday's level | Friday, 2 days later (3 after a Thursday holiday) |

- `pit.available_dates(series_id, reference_dates)` turns reference dates into availability dates for every
  series. `get_publication_lag` refuses these two groups, because they have no single lag.
- A whole H.10 week shares one availability date. Keyed by availability (`bundle.macro()`, `load_fred`,
  `as_of_series`), such a series has one value a week, the latest day's. For a daily path, as description only,
  read it on `reference_date`.
- An H.10 series steps once a week there: never take daily changes, volatility or beta of it by availability date
  (`.diff()`, `.pct_change()`, a rolling std give one jump and four zeros a week, without an error). Compute them on
  `reference_date`, then date the finished number by its release with `pit.available_dates`.
- The lake stores `value_available_at`. Files ingested before the rule still carry the old, earlier day, so
  `lake.scan` returns the later of the stored date and the rule's (`pit.hold_until_release`). Code that reads
  `value_available_at` straight from the Parquet file does not get this. `verify_fred` checks only
  the series listed in the last ingest manifest, so a PASS says nothing about the stored dates of these older files;
  it reports L4 `availability` FAIL only when the manifest lists one of them.
- A new weekly release: one `WeeklyRelease` in `pit.py` with its source, the ids in `PUBLICATION_LAG_DAYS`, and a
  test for an ordinary week, a holiday and a year end (`tests/unit/test_pit.py`).

A shifted date can be a day the market is closed: a Friday VIX close is dated Saturday, a Friday
futures settlement Sunday. Put such a series on trading days with `pit.as_of_series` (the long
rows) or `pit.as_of` (a date × series frame): both carry it over the union of the two date sets and
take the sessions last. `x.reindex(sessions).ffill()` drops Friday's value, and Monday shows
Thursday's (found 2026-12-13, G123). The unit tests run every registered signal on closed-day dates
(`tests/unit/test_signals_truncation.py`).

A frame of several FRED series has a row for every date any of them has, and the others are blank
there. `x.reindex(sessions, method="ffill")` looks rows up by date and copies the blank; with
`.fillna(0)` after it, cash earns nothing that day (found 2026-12-13, G129: 126 sessions of IDEA-085).
A quick screen under rule sets 1 to 3 charges about 70% of the bill rate as "above cash": DTB3 / 360, once per trading
session. A long-only book therefore looks slightly too good there (SPY over IDEA-070's window: Sharpe 0.47, against 0.44
with DTB3 / 252). From screen rule set 4 on (in force from the merge of the G300 PR) a screen charges DTB3 / 252 like the
review's `raw_sharpe.json`. Recorded runs stay as they are (noted 2026-12-23, G280).
In an EDA use `load_fred([...], on=sessions)` and `load_cash(sessions)`
(`knowledge/shared/eda/data.py`). `eda run` refuses a folder with such a line, and a unit test scans
the repo (`knowledge/shared/eda/blank_rows.py`).

An EDA, screen or review that fails gets a failure review before anyone recommends closing the idea
(owner, 2026-12-13, G132): `.claude/skills/failure-review/SKILL.md`. From card IDEA-094 on, `eda check`
refuses an `eda.md` that recommends `close` without it (`knowledge/shared/eda/failure_review.py`).

## 5. Current pool

| strategy_id | track | state | note |
|---|---|---|---|
| `sector_rotation_v1` | etf_rotation | retired (2026-10-02) | Phase 1 reference strategy. First review (run `ee3a7b06`, 2026-06-12): net Sharpe 0.84, cash included, vs EW baseline 0.83 → REVISE. Re-test over cash (run `dbc75d7c`): Sharpe 0.747 vs 0.707 (0.727 when a fund not yet listed takes no slot, the rule of review set 5), DSR 0.813 (< 0.95 gate), too short a history, no alpha over the benchmarks (t 0.85). Its high-yield spread rule had no data before November 2023, so no run tests that rule. |
| `rp_trend_book_v1` | etf_rotation | candidate | Risk-parity book with a trend gate. Review run `d8cba4eb` (2026-11-04): Sharpe over cash 0.52, verdict FORCED: finished with `--force` after the data check had failed on CPER's extreme returns. Not promoted. |

The live list is `python -m alpha_research.pool list`, and the 策略篮子 page of the home page names its members; this table was
checked against it on 2026-12-23.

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
