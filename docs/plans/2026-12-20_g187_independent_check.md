<!-- 2026-12-20: RF-TEAM G187, researcher session rf-team-g162-credit-hedge. Independent check of PR 368 (G184). No trial, nothing recorded. -->
# G187: independent check of PR 368, tradable universe version 2

**Verdict: hold, for small fixes.** Recorded results do not move, and version 1 behaves as before. Two checks let some specs through, and three statements on the owner's page need correcting. The full unit suite passes.

Checked: head `1d6f9724` against main `4c10fc2c`. I wrote none of it and changed none of its files.

## What would clear it

1. **Intraday check** (`alpha_research/factory/universe.py:30-47`). It lets through any frequency it does not recognise: `15m`, `5 minutes`, `1 hour`, `H`, `30T`, `bh` and `minute` all pass as "not faster than daily". `1h`, `30min` and `intraday` are refused. Refuse unknown words instead. The harm today is small, because reviews use daily prices.
2. **Condition on a signal** (`alpha_research/signals/condition.py`, `require_current_condition_universe`). The signal's instruments are skipped because "a recorded signal keeps its universe", but nothing checks that the signal was recorded. A test condition on an unrecorded signal that trades UVXY passed.
3. **The 31 roots** (page sections 2 and 4). The page says the owner has signed off their data. Four of them, MCL, MGC, MHG and SIL, have no chain in the lake. They are micro contracts, which DX40 prices from the full-size chain. The other 27 are in the signed-off chains.
4. **VXX is an exchange-traded note, not an ETF.** The owner is asked to confirm "VIX ETF 就是 VIXY、VIXM、VXX", so the page should say so: a note also carries the issuer's credit risk.
5. **What changes on the merge day is incomplete.** Add two things:
   - The `CLAUDE.md` line is proposed only in the PR text. DX81 wants it in the same change.
   - A recorded screen at gate rule set 3, or a recorded condition, could be recorded again under the same hash. After the merge it is refused, and the message tells the reader to set version 2. Dry runs, clock re-runs and research-pack re-runs do not use this check.

## Item by item

| | Item | Result |
|---|---|---|
| 1 | Recorded results | **Clear.** 36 of 36 hashes are equal on main, on the head and in the saved file; 32 are recorded. Dry runs are below. The 49 looks hash no universe field (`knowledge/shared/eda/predictive.py:64`) |
| 2 | Default path | **Clear.** No declared version gives version 1 (`core/universe.py`, `UNIVERSE_RULES_V1`). Without the local list the registry is unavailable, as before. Proved by `test_the_default_registry_is_version_one` and the older `test_tradable_registry.py:173` |
| 3 | Table against Notion | **Hold** on points 3 and 4. Every other row agrees; notes below |
| 4 | New checks | **Hold** on points 1 and 2 |
| 5 | 60 of 106 | **Clear.** Recounted: 106 in the pool (104 and 2 cash), 60 with the hold under version 1, 0 under version 2. No name was printed |
| 6 | Skills and documents | **Clear, with a note** |
| 7 | Blast radius | **Clear.** No importer in `dashboard/` or `alpha_research/execution/`. The study scripts call `TradableRegistry.load()`, which stays on version 1. The planted-signal harness builds version-1 books and passes a version-1 registry |
| 8 | Tests | **Clear.** Full unit suite on this head, Python 3.12, run here: 3,347 passed, 0 failed, exit 0. The PR's own CI is green too (lint, both unit jobs). Python 3.10, run here: four related files, 98 passed, exit 0 |
| 9 | Wording | **Clear.** No personal matter, list content or account detail in the added lines |
| 10 | Page and sentence | **Hold** on points 3 to 5. The sentence does say what it approves, and the 31 codes are printed on the page. They are added after the owner's word, so the new head needs the tests again |

### Dry runs

Data to 2021-12-31, files in a scratch folder, no ledger row added (reviews 5, signal ledger 78, pool 2 before and after).

| Spec | Kind | Result |
|---|---|---|
| bab_equity_xs_idea008 | ETF screen | Same output; only times, the code fingerprint and the new field `universe_rules: 1` in `spec.json` differ |
| commodity_carry_xs_idea053 | futures screen | Same |
| cond_trend_gate_6040_equity_leg | condition on a book | Same; only the code fingerprint differs |
| rp_trend_book_v1 | pool book | Same numbers: weights, daily returns, replay, gates and metrics match; run ids, times and stage timings differ |

The pool book stopped at the data check on **both** sides when the window was cut to 2021, so I ran it again with the check forced and in sweep mode (no parameter re-runs or reports).

### Decisions, read in Notion

- **The four added checks.** Long-only ETFs is in D3. Nothing faster than daily is in DX144. ZQ and SDA as inputs only is in DX40. That screens and conditions must check the universe is **not stated in any decision**; it follows from DX159 applying the universe to new specs. The page says all were already decided.
- **Version 2 opens nothing that no decision covers.** The index options rest on DX7 and DX144 together.
- **The five open choices are closed in the code.** None of the 31 roots is open, and SVXY, UVXY, VXZ, crypto funds and single stocks are refused. Tests cover SVXY and 6E; I read the rest by running the code.
- DX125 and DX135 have an empty Status in Notion. Both are written as the owner's decisions.

### Recorded specs that version 2 would refuse if declared again

- `tsmom_12_1_track_a`: DBO is not in the core pool.
- `sector_rotation_v1`: XLC and XLRE are not in the core pool.
- `vol_conditioned_reversal_v1`: the same two, and its saved weights go to −0.20, so the long-only check would also refuse it.

None of them is declared again by this PR.

### Changed instructions

- **quick-screen** and **spec-check**: they say which version a new spec declares and what it is checked against. Nothing else changes.
- **idea-card** changes more than the declaration. "tradable via `etf`" was "the exempt ETF list" and is now "the committed core pool … or a volatility ETP that `factory_config.yaml` → `universe_rules` names". `futures` / `options` was "blocked until IBKR derivatives permissions — Phase 6" and is now "the roots open to research there; research books only, no orders before Phase 6". The example "e.g. FX or non-US rates" is dropped from `signal_only`. All three follow from DX144, DX143 and DX40.
- **RESEARCH_PHILOSOPHY.md** adds "superseded for new specs by DX144, 2026-12-16". **EXECUTION_PLAN.md** adds "New specs since G184: universe version 2". Pointers only.

## How

Hashes: both trees loaded with their own code. Dry runs: `record=False`, or no ledger and no pool entry for the book. Comparison: file by file, ignoring run ids and times. Decisions: the Notion rows themselves. Numbers: [json](2026-12-20_g187_independent_check.json).
