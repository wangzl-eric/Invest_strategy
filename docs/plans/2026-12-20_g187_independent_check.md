<!-- 2026-12-20: RF-TEAM G187, researcher session rf-team-g162-credit-hedge. Independent check of PR 368 (G184). No trial, nothing recorded. -->
# G187: independent check of PR 368, tradable universe version 2

**Verdict: cleared on head `fc234d38`, 2026-12-21.** The last open point, a screen that could run without a product it names, is fixed, and so are the six points of the first check. Recorded results do not move. The merge still needs the owner's word (DX163).

## Head `fc234d38`: the last point is fixed

A recorded screen and a recorded condition now refuse, before the ledger write, when an instrument the spec trades has no prices (`require_traded_prices` in `alpha_research/signals/evaluate.py`). What I ran:

| What | Result |
|---|---|
| UVXY, recorded path, real lake, scratch ledger | **Refused:** `no prices for ['UVXY'], which the spec trades`. No ledger row, no file. The pre-check step was skipped for this probe |
| The same spec without UVXY | Runs and is recorded, so the check stops only the gap |
| Conditions | The base signal is checked the same way (read in the code; PR test). A condition on a book was already covered: every ETF it holds is a checked input |
| False refusals | **None.** All 25 committed signal specs pass the new check on the real lake |
| Hashes | **36 of 36 equal** |
| The six points | **Still cleared**, same script |
| Dry runs | Not repeated by me. spare-4 reports 36 identical |
| Full unit suite, Python 3.12 | 3,424 passed, 0 failed, exit 0 |

Two notes, neither a hold:

- **A dry run still goes ahead without the missing product.** It spends no trial, but it logs only one line, so a dry-run report can describe a smaller book than the spec.
- **The charter's GL-18 names `lead prior` as a place that checks the universe.** It checks the declared version only, not the instruments (`alpha_research/lead/prior.py:456`). The screen, condition and review check both.

## The point as found on `45366fbf` (fixed on `fc234d38`): a screen can run without the product it names

Version 2 now lets a spec name UVXY, SVXY, VIXY, VIXM and VXX. Their prices are signed off but not connected to the screen. The owner's page says these products cannot run yet. A screen runs anyway:

- **Tried:** a copy of `bab_equity_xs_idea008` on version 2 with UVXY added and its `friction` declared. Dry run, nothing recorded, data to 2021-12-31.
- **Result:** it passes the universe check, writes one log line (`no lake rows for ['UVXY']`), finishes on the other 12 ETFs, and its report says "13 instruments".
- **Why it matters:** nothing between the data load and the ledger write looks for missing instruments (`alpha_research/signals/screen.py`). A recorded run would spend a trial on a book that is not the one the spec describes.
- **Not new, but newly reachable:** the loader already behaved this way. Version 2 is what makes these products allowed.
- **Not affected:** a formal review stops with an error (`alpha_research/review/pipeline.py`, `default_price_loader`). VX, Bund and the micros stop while loading.

**Repeated on `f9bb51e9`, 2026-12-21:** same result. The run writes `no lake rows for ['UVXY']` and finishes with a verdict.

**What would clear it:** a screen refuses, before the ledger write, when a traded instrument has no prices. Add a test with UVXY.

Checked first: head `1d6f9724` against main `4c10fc2c`. I wrote none of it and changed none of its files.

## Head `f9bb51e9`, 2026-12-21

One commit on top of `45366fbf`: five files, one of them code (`core/universe.py`).

| What | Result |
|---|---|
| `leverage` on every row | **Works.** A row without it, with 0, empty, not a number, or with an extra key is refused; all 13 rows state it. A wrong value can still be typed in, as spare-4 says |
| Hashes | **36 of 36 equal** |
| The six points | **Still cleared**, same script |
| Futures | **All 44 full-size roots with a contract spec load** for 2021, 246 to 252 daily returns each. The 7 micros, VX and the non-US bond roots do not load |
| Dry runs | Not repeated by me. spare-4 reports 36 identical |
| Full unit suite, Python 3.12 | 3,422 passed, 0 failed, exit 0 |

## Re-check of the six points, head `e082e666`, repeated on `45366fbf`

The table describes both heads. My scripts for points 1 and 2 and the hash comparison were run on each, with the same result.

| | Point | Result |
|---|---|---|
| 1 | Intraday check | **Cleared.** It now lists what is allowed. 41 spellings that are not a day or longer, or not a frequency at all, are refused, among them all seven from the first check. 27 daily-or-slower spellings pass, and so do the two that committed specs use (`monthly`, `weekly`) |
| 2 | Condition on a signal | **Cleared.** The base signal is looked up in the ledger by its spec hash. Never recorded and trading UVXY: refused, on version 1 and on version 2 (on `45366fbf` because it declares no `friction`). Never recorded, version 2, SPY: passes. Recorded: keeps its own universe, as DX159 says |
| 3 | The 31 roots | **Cleared.** The page says 27 have signed-off data, and that the micros have none of their own and are priced from the full-size contract (DX40) |
| 4 | VXX | **Cleared.** The page says it is a note that carries the issuer's credit risk, and on `e082e666` gave a second sentence for the owner without VXX. DX163 makes that sentence unnecessary |
| 5 | Merge day | **Cleared.** The page says `CLAUDE.md` is not changed in this PR and who adds the line, and that a recorded spec can no longer be recorded again |
| 6 | idea-card | **Cleared.** The changed meaning of "tradable via" is on the owner's page and in the PR text, with DX144, DX143 and DX40. This was a note in the first check, and the lead asked for it to be listed |

- **Hashes:** 36 of 36 still equal.
- **Dry runs:** not repeated by me on either head. spare-4 reports all 36 the same again.
- **Tests on `e082e666`:** full unit suite run here on Python 3.12: 3,379 passed, 0 failed, exit 0. CI there: lint and Python 3.10 passed; the 3.12 job was cancelled by the next push.
- **Tests on `45366fbf`:** the PR's own test file, 74 passed. I did not finish the full suite on this head. spare-4 reports 3,419 passed. CI: lint passed, both unit jobs still running when this was written.

## What DX163 added, head `45366fbf`

| What | Result |
|---|---|
| The decision | **Agrees.** Notion's DX163 says all products, leveraged ones included, if the modelling accounts for their price frictions. It says the PR needs the owner's word. Daily at the fastest, long-only ETFs, the core pool rule and no futures orders stay |
| Products with data | **Agrees with the lake.** The 8 ETFs outside the pool and the 27 new futures roots load through the screen's own loader. All listed datasets have a sign-off in the data ledger |
| Products without data | **Refused:** TQQQ, IBIT, AAPL, VXZ, VIX options. ZQ and SDA are refused as traded products |
| `friction` | **Works as a declaration.** UVXY and SVXY are refused without it. Missing items, a zero or missing spread, negative or non-numeric values are refused. No engine charges it yet, and the page says so |
| Version 1 | **Unchanged.** 36 of 36 hashes equal |

Three notes, none of them a hold:

1. **`leverage` is optional in `signed_off_products.yaml`.** A 3x fund added later without it counts as an ordinary ETF and is never asked for `friction`. The tests compare leverage only for the VIX products. Making the field required on every row closes this. *Closed on `f9bb51e9`.*
2. **The long futures history (pysystemtrade) was signed off by the lead by default (DX104, DX120), not by the owner.** The page lists it as signed off without saying so. *The page says so on `fc234d38`.*
3. **The list below of recorded specs that version 2 would refuse is out of date.** DBO, XLC and XLRE may now be named. Only `vol_conditioned_reversal_v1` would still be refused, because it holds ETFs short.

## First check, head `1d6f9724`: what would clear it

1. **Intraday check** (`alpha_research/factory/universe.py:30-47`). It lets through any frequency it does not recognise: `15m`, `5 minutes`, `1 hour`, `H`, `30T`, `bh` and `minute` all pass as "not faster than daily". `1h`, `30min` and `intraday` are refused. Refuse unknown words instead. The harm today is small, because reviews use daily prices.
2. **Condition on a signal** (`alpha_research/signals/condition.py`, `require_current_condition_universe`). The signal's instruments are skipped because "a recorded signal keeps its universe", but nothing checks that the signal was recorded. A test condition on an unrecorded signal that trades UVXY passed.
3. **The 31 roots** (page sections 2 and 4). The page says the owner has signed off their data. Four of them, MCL, MGC, MHG and SIL, have no chain in the lake. They are micro contracts, which DX40 prices from the full-size chain. The other 27 are in the signed-off chains.
4. **VXX is an exchange-traded note, not an ETF.** The owner is asked to confirm "VIX ETF 就是 VIXY、VIXM、VXX", so the page should say so: a note also carries the issuer's credit risk.
5. **What changes on the merge day is incomplete.** Add two things:
   - The `CLAUDE.md` line is proposed only in the PR text. DX81 wants it in the same change.
   - A recorded screen at gate rule set 3, or a recorded condition, could be recorded again under the same hash. After the merge it is refused, and the message tells the reader to set version 2. Dry runs, clock re-runs and research-pack re-runs do not use this check.

## First check: item by item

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
