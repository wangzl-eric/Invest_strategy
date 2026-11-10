# Research index

*Generated 2026-11-10 by `python -m alpha_research.research_pack index` — do not edit by hand.*

Every recorded test, newest packs included. Each row links to its **report** (spec, verdict, numbers, charts) and its **replay notebook** (the pipeline step by step, each step checked against the saved stage). The intermediate stages themselves live beside each run (local); browse them with the research browser: `python -m alpha_research.research_pack index` then `python -m http.server --directory data 8765` → `http://localhost:8765/research_browser/`.

**30 tests:** 15 quick screens, 6 conditional screens (gates), 9 formal reviews.

Grouped by **construction** — how the position is built (RF-TAXO-1; definitions in [strategy_pool_workflow.md](../../docs/guides/strategy_pool_workflow.md#strategy-taxonomy-rf-taxo-1)). *Passed* = verdict PASS; *failed* = FAIL / KILL; *other* = REVISE, FORCED, NON_TRADABLE, PROVISIONAL. The axes are descriptive: trials and BH passes still count per `family`.

| construction | tested | passed | failed | other |
|---|---:|---:|---:|---:|
| [Time series](#time-series) | 11 | 1 | 10 | 0 |
| [Cross-sectional](#cross-sectional) | 10 | 0 | 3 | 7 |
| [Overlay (gates)](#overlay-gates) | 6 | 1 | 5 | 0 |
| [Event](#event) | 1 | 0 | 1 | 0 |
| [Allocation](#allocation) | 2 | 0 | 0 | 2 |

## Coverage: construction × asset

Recorded tests per cell, and in brackets the IDEAS cards (role alpha / conditioner / risk) built that way; `·` = neither. Empty columns and rows are the under-explored kinds.

| construction | equity | rates | credit | fx | commodities | vol | multi_asset | **tests** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| time_series | 1 (2) | 2 (4) | 0 (1) | · | · | 0 (1) | 8 (3) | **11** |
| cross_sectional | 8 (1) | 2 (2) | · | · | · | · | · | **10** |
| relative_value | · | 0 (1) | · | · | · | 0 (1) | 0 (1) | **0** |
| overlay | 3 (1) | 0 (1) | · | 0 (1) | · | · | 3 (3) | **6** |
| event | · | · | · | · | · | 0 (1) | 1 (1) | **1** |
| allocation | · | · | · | · | · | · | 2 (2) | **2** |
| **tests** | **12** | **4** | **0** | **0** | **0** | **0** | **14** | **30** |

## Time series

*11 tested · 1 passed · 10 failed.*

| test | type | style · asset | ideas | verdict | primary result | native replay | clock | pack |
|---|---|---|---|---|---|---|---|---|
| `breakout_multi_track_a` | screen | momentum_trend · multi_asset | IDEA-037 | **FAIL** | IC 0.060 (NW t 2.52), BH p 0.018; loses to equal_weight, inverse_vol | — | 2025-04-24 | [report](signals/breakout_multi_track_a/report.md) · [notebook](signals/breakout_multi_track_a/notebook.ipynb) |
| `dollar_trend_idea051` | screen | macro · multi_asset | IDEA-051 | **FAIL** | IC -0.038 (NW t -0.64), BH p 1.000; loses to equal_weight, inverse_vol | — | 2025-03-25 | [report](signals/dollar_trend_idea051/report.md) · [notebook](signals/dollar_trend_idea051/notebook.ipynb) |
| `duration_carry_ts_idea049` | screen | carry · rates | IDEA-049 | **PASS** | IC 0.223 (NW t 2.64), BH p 0.021 | Sharpe at $50,000: signal 0.32, long_flat 0.36 | 2025-04-28 | [report](signals/duration_carry_ts_idea049/report.md) · [notebook](signals/duration_carry_ts_idea049/notebook.ipynb) |
| `ewmac_multi_track_a` | screen | momentum_trend · multi_asset | IDEA-037 | **FAIL** | IC 0.053 (NW t 2.14), BH p 0.033; loses to equal_weight, inverse_vol | — | 2025-04-24 | [report](signals/ewmac_multi_track_a/report.md) · [notebook](signals/ewmac_multi_track_a/notebook.ipynb) |
| `policy_path_zq_idea050` | screen | macro · rates | IDEA-050 | **FAIL** | IC 0.069 (NW t 0.58), BH p 0.704; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-04-29 | [report](signals/policy_path_zq_idea050/report.md) · [notebook](signals/policy_path_zq_idea050/notebook.ipynb) |
| `reserve_drain_idea016` | screen | macro · multi_asset | IDEA-016 | **FAIL** | IC 0.148 (NW t 2.30), BH p 0.173; loses to equal_weight, inverse_vol | — | 2025-03-25 | [report](signals/reserve_drain_idea016/report.md) · [notebook](signals/reserve_drain_idea016/notebook.ipynb) |
| `stock_bond_corr_regime_idea001` | screen | macro · multi_asset | IDEA-001 | **FAIL** | IC 0.002 (NW t 0.08), BH p 1.000; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-04-26 | [report](signals/stock_bond_corr_regime_idea001/report.md) · [notebook](signals/stock_bond_corr_regime_idea001/notebook.ipynb) |
| `stock_bond_hmm_regime_idea001` | screen | macro · multi_asset | IDEA-001 | **FAIL** | IC -0.001 (NW t -0.02), BH p 1.000; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-04-26 | [report](signals/stock_bond_hmm_regime_idea001/report.md) · [notebook](signals/stock_bond_hmm_regime_idea001/notebook.ipynb) |
| `trend_saturation_track_a_idea040` | screen | flow_positioning · multi_asset | IDEA-040 | **FAIL** | IC -0.044 (NW t -1.63), BH p 1.000; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-05-06 | [report](signals/trend_saturation_track_a_idea040/report.md) · [notebook](signals/trend_saturation_track_a_idea040/notebook.ipynb) |
| `tsmom_12_1_track_a` | screen | momentum_trend · multi_asset | IDEA-037 | **FAIL** | IC 0.037 (NW t 1.55), BH p 0.060; loses to equal_weight, inverse_vol | — | 2025-04-24 | [report](signals/tsmom_12_1_track_a/report.md) · [notebook](signals/tsmom_12_1_track_a/notebook.ipynb) |
| `vol_spike_idea052` | screen | flow_positioning · equity | IDEA-052 | **FAIL** | IC 0.076 (NW t 1.22), BH p 0.447; loses to equal_weight, inverse_vol | — | 2025-03-25 | [report](signals/vol_spike_idea052/report.md) · [notebook](signals/vol_spike_idea052/notebook.ipynb) |

## Cross-sectional

*10 tested · 0 passed · 3 failed · 7 other.*

| test | type | style · asset | ideas | verdict | primary result | native replay | clock | pack |
|---|---|---|---|---|---|---|---|---|
| `bab_equity_xs_idea008` | screen | defensive_lowvol · equity | IDEA-008 | **FAIL** | IC -0.018 (NW t -0.78), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/bab_equity_xs_idea008/report.md) · [notebook](signals/bab_equity_xs_idea008/notebook.ipynb) |
| `duration_carry_xs_idea049` | screen | carry · rates | IDEA-049 | **FAIL** | IC -0.064 (NW t -1.76), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-04-28 | [report](signals/duration_carry_xs_idea049/report.md) · [notebook](signals/duration_carry_xs_idea049/notebook.ipynb) |
| `issuance_mix_xs_idea005` | screen | flow_positioning · rates | IDEA-005 | **FAIL** | IC -0.073 (NW t -1.51), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/issuance_mix_xs_idea005/report.md) · [notebook](signals/issuance_mix_xs_idea005/notebook.ipynb) |
| `sector_rotation_v1 · run dbc75d7c` | review | momentum_trend · equity | — | **NON_TRADABLE** | native Sharpe 0.747, max DD -0.348; DSR 0.813; gates alone KILL | $100,000: Sharpe 0.75, $50,000: Sharpe 0.75 | 2025-03-25 | [report](pool/sector_rotation_v1/runs/dbc75d7c/report.md) · [notebook](pool/sector_rotation_v1/runs/dbc75d7c/notebook.ipynb) |
| `sector_rotation_v1 · run 0f63c0e1` | review | momentum_trend · equity | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
| `sector_rotation_v1 · run 869aeb07` | review | momentum_trend · equity | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
| `sector_rotation_v1 · run ee3a7b06` | review | momentum_trend · equity | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
| `vol_conditioned_reversal_v1 · run 20d2ae78` | review | value_reversion · equity | — | **NON_TRADABLE** | native Sharpe -0.299, max DD -0.221; DSR 0.000; gates alone KILL | $100,000: Sharpe -0.30, $50,000: Sharpe -0.30 | 2025-03-25 | [report](pool/vol_conditioned_reversal_v1/runs/20d2ae78/report.md) · [notebook](pool/vol_conditioned_reversal_v1/runs/20d2ae78/notebook.ipynb) |
| `vol_conditioned_reversal_v1 · run 611aceeb` | review | value_reversion · equity | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
| `vol_conditioned_reversal_v1 · run 995752b0` | review | value_reversion · equity | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |

## Overlay (gates)

*6 tested · 1 passed · 5 failed.*

| test | type | style · asset | ideas | verdict | primary result | native replay | clock | pack |
|---|---|---|---|---|---|---|---|---|
| `cond_rv_stress_gate_equity_rp` | condition | defensive_lowvol · equity | IDEA-047 | **FAIL** | gated − ungated 0.11% per crisis month (t 0.40), BH p 0.348 | Sharpe at $50,000: ungated 0.21, gated 0.22 | 2025-04-25 | [report](conditions/cond_rv_stress_gate_equity_rp/report.md) · [notebook](conditions/cond_rv_stress_gate_equity_rp/notebook.ipynb) |
| `cond_sbcorr_gate_6040_bond_leg` | condition | macro · multi_asset | IDEA-001 | **FAIL** | gated − ungated 0.15% per crisis month (t 1.55), BH p 0.799 | Sharpe at $50,000: ungated 0.62, gated 0.60 | 2025-04-27 | [report](conditions/cond_sbcorr_gate_6040_bond_leg/report.md) · [notebook](conditions/cond_sbcorr_gate_6040_bond_leg/notebook.ipynb) |
| `cond_thresh_disp_gate_track_a_rp` | condition | flow_positioning · multi_asset | IDEA-036 | **FAIL** | gated − ungated Sharpe -0.003 (t -0.04), BH p 1.000 | Sharpe at $50,000: ungated 0.19, gated 0.17 | 2025-03-25 | [report](conditions/cond_thresh_disp_gate_track_a_rp/report.md) · [notebook](conditions/cond_thresh_disp_gate_track_a_rp/notebook.ipynb) |
| `cond_trend_gate_equity_rp` | condition | momentum_trend · equity | IDEA-037 | **PASS** | gated − ungated 0.70% per crisis month (t 2.53), BH p 0.027 | Sharpe at $50,000: ungated 0.28, gated 0.26 | 2025-04-24 | [report](conditions/cond_trend_gate_equity_rp/report.md) · [notebook](conditions/cond_trend_gate_equity_rp/notebook.ipynb) |
| `cond_vix_term_gate_equity_rp` | condition | defensive_lowvol · equity | IDEA-047 | **FAIL** | gated − ungated 0.27% per crisis month (t 0.48), BH p 0.475 | Sharpe at $50,000: ungated 0.18, gated 0.27 | 2025-04-25 | [report](conditions/cond_vix_term_gate_equity_rp/report.md) · [notebook](conditions/cond_vix_term_gate_equity_rp/notebook.ipynb) |
| `cond_vol_blend_track_a_rp` | condition | defensive_lowvol · multi_asset | IDEA-048 | **FAIL** | gated − ungated Sharpe -0.082 (t -1.64), BH p 1.000 | Sharpe at $50,000: ungated 0.13, gated 0.04 | 2025-03-25 | [report](conditions/cond_vol_blend_track_a_rp/report.md) · [notebook](conditions/cond_vol_blend_track_a_rp/notebook.ipynb) |

## Event

*1 tested · 0 passed · 1 failed.*

| test | type | style · asset | ideas | verdict | primary result | native replay | clock | pack |
|---|---|---|---|---|---|---|---|---|
| `rebalance_flow_6040_idea006` | screen | flow_positioning · multi_asset | IDEA-006 | **FAIL** | IC 0.052 (NW t 1.39), BH p 0.495; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/rebalance_flow_6040_idea006/report.md) · [notebook](signals/rebalance_flow_6040_idea006/notebook.ipynb) |

## Allocation

*2 tested · 0 passed · 0 failed · 2 other.*

| test | type | style · asset | ideas | verdict | primary result | native replay | clock | pack |
|---|---|---|---|---|---|---|---|---|
| `rp_trend_book_v1 · run cc1feaca` | review | momentum_trend · multi_asset | — | **FORCED** | native Sharpe 0.475, max DD -0.050; DSR 0.638; gates alone KILL | $100,000: Sharpe 0.48, $50,000: Sharpe 0.46 | 2025-03-25 | [report](pool/rp_trend_book_v1/runs/cc1feaca/report.md) · [notebook](pool/rp_trend_book_v1/runs/cc1feaca/notebook.ipynb) |
| `rp_trend_book_v1 · run d8cba4eb` | review | momentum_trend · multi_asset | — | **FORCED** | native Sharpe 0.519, max DD -0.070; DSR 0.707; gates alone KILL | $100,000: Sharpe 0.52, $50,000: Sharpe 0.51 | 2025-03-25 | [report](pool/rp_trend_book_v1/runs/d8cba4eb/report.md) · [notebook](pool/rp_trend_book_v1/runs/d8cba4eb/notebook.ipynb) |
