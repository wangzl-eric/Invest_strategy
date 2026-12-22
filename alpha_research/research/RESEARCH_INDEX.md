# Research index

*Generated 2026-12-22 by `python -m alpha_research.research_pack index` — do not edit by hand.*

Every recorded test, newest packs included. Each row links to its **report** (spec, verdict, numbers, charts) and its **replay notebook** (the pipeline step by step, each step checked against the saved stage). The intermediate stages themselves live beside each run (local); browse them with the research browser: `python -m alpha_research.research_pack index` then `python -m http.server --directory data 8765` → `http://localhost:8765/research_browser/`.

**39 tests:** 23 quick screens, 7 conditional screens (gates), 9 formal reviews.

## Quick screens

| test | ideas | verdict | primary result | native replay | clock | pack |
|---|---|---|---|---|---|---|
| `auction_cycle_ts_idea074_rs3` | IDEA-074 | **FAIL** | IC 0.016 (NW t 2.07), BH p 0.035; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-09-30 | [report](signals/auction_cycle_ts_idea074_rs3/report.md) · [notebook](signals/auction_cycle_ts_idea074_rs3/notebook.ipynb) |
| `bab_equity_xs_idea008` | IDEA-008 | **FAIL** | IC -0.018 (NW t -0.78), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/bab_equity_xs_idea008/report.md) · [notebook](signals/bab_equity_xs_idea008/notebook.ipynb) |
| `breakout_multi_track_a` | IDEA-037 | **FAIL** | IC 0.060 (NW t 2.52), BH p 0.018; loses to equal_weight, inverse_vol | — | 2025-04-24 | [report](signals/breakout_multi_track_a/report.md) · [notebook](signals/breakout_multi_track_a/notebook.ipynb) |
| `commodity_carry_xs_idea053` | IDEA-053 | **FAIL** | IC 0.003 (NW t 0.10), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/commodity_carry_xs_idea053/report.md) · [notebook](signals/commodity_carry_xs_idea053/notebook.ipynb) |
| `credit_equity_wedge_idea017` | IDEA-017 | **FAIL** | IC -0.104 (NW t -1.60), BH p 1.000; loses to momentum_12_1 | — | 2025-03-25 | [report](signals/credit_equity_wedge_idea017/report.md) · [notebook](signals/credit_equity_wedge_idea017/notebook.ipynb) |
| `currency_carry_xs_idea067` | IDEA-067 | **PASS** | numbers kept on the owner's computer (exchange terms) | — | 2025-09-30 | — |
| `dollar_trend_idea051` | IDEA-051 | **FAIL** | IC -0.038 (NW t -0.64), BH p 1.000; loses to equal_weight, inverse_vol | — | 2025-03-25 | [report](signals/dollar_trend_idea051/report.md) · [notebook](signals/dollar_trend_idea051/notebook.ipynb) |
| `duration_carry_ts_idea049` | IDEA-049 | **PASS** | IC 0.223 (NW t 2.64), BH p 0.021 | Sharpe at $50,000: signal 0.32, long_flat 0.36 | 2025-04-28 | [report](signals/duration_carry_ts_idea049/report.md) · [notebook](signals/duration_carry_ts_idea049/notebook.ipynb) |
| `duration_carry_xs_idea049` | IDEA-049 | **FAIL** | IC -0.064 (NW t -1.76), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-04-28 | [report](signals/duration_carry_xs_idea049/report.md) · [notebook](signals/duration_carry_xs_idea049/notebook.ipynb) |
| `ewmac_multi_track_a` | IDEA-037 | **FAIL** | IC 0.053 (NW t 2.14), BH p 0.033; loses to equal_weight, inverse_vol | — | 2025-04-24 | [report](signals/ewmac_multi_track_a/report.md) · [notebook](signals/ewmac_multi_track_a/notebook.ipynb) |
| `issuance_mix_xs_idea005` | IDEA-005 | **FAIL** | IC -0.073 (NW t -1.51), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/issuance_mix_xs_idea005/report.md) · [notebook](signals/issuance_mix_xs_idea005/notebook.ipynb) |
| `lt_reversal_country_idea062` | IDEA-062 | **FAIL** | IC -0.047 (NW t -3.13), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/lt_reversal_country_idea062/report.md) · [notebook](signals/lt_reversal_country_idea062/notebook.ipynb) |
| `oil_beta_diffusion_idea055` | IDEA-055 | **FAIL** | IC -0.013 (NW t -0.63), BH p 1.000; loses to inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/oil_beta_diffusion_idea055/report.md) · [notebook](signals/oil_beta_diffusion_idea055/notebook.ipynb) |
| `oil_shock_idea054` | IDEA-054 | **FAIL** | IC 0.050 (NW t 0.74), BH p 0.914; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/oil_shock_idea054/report.md) · [notebook](signals/oil_shock_idea054/notebook.ipynb) |
| `policy_path_zq_idea050` | IDEA-050 | **FAIL** | IC 0.069 (NW t 0.58), BH p 0.704; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-04-29 | [report](signals/policy_path_zq_idea050/report.md) · [notebook](signals/policy_path_zq_idea050/notebook.ipynb) |
| `rebalance_flow_6040_idea006` | IDEA-006 | **FAIL** | IC 0.052 (NW t 1.39), BH p 0.495; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/rebalance_flow_6040_idea006/report.md) · [notebook](signals/rebalance_flow_6040_idea006/notebook.ipynb) |
| `reserve_drain_idea016` | IDEA-016 | **FAIL** | IC 0.148 (NW t 2.30), BH p 0.173; loses to equal_weight, inverse_vol | — | 2025-03-25 | [report](signals/reserve_drain_idea016/report.md) · [notebook](signals/reserve_drain_idea016/notebook.ipynb) |
| `seasonality_xs_idea056` | IDEA-056 | **FAIL** | IC 0.016 (NW t 0.85), BH p 0.923; loses to inverse_vol, momentum_12_1 | — | 2025-03-25 | [report](signals/seasonality_xs_idea056/report.md) · [notebook](signals/seasonality_xs_idea056/notebook.ipynb) |
| `stock_bond_corr_regime_idea001` | IDEA-001 | **FAIL** | IC 0.002 (NW t 0.08), BH p 1.000; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-04-26 | [report](signals/stock_bond_corr_regime_idea001/report.md) · [notebook](signals/stock_bond_corr_regime_idea001/notebook.ipynb) |
| `stock_bond_hmm_regime_idea001` | IDEA-001 | **FAIL** | IC -0.001 (NW t -0.02), BH p 1.000; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-04-26 | [report](signals/stock_bond_hmm_regime_idea001/report.md) · [notebook](signals/stock_bond_hmm_regime_idea001/notebook.ipynb) |
| `trend_saturation_track_a_idea040` | IDEA-040 | **FAIL** | IC -0.044 (NW t -1.63), BH p 1.000; loses to equal_weight, inverse_vol, momentum_12_1 | — | 2025-05-06 | [report](signals/trend_saturation_track_a_idea040/report.md) · [notebook](signals/trend_saturation_track_a_idea040/notebook.ipynb) |
| `tsmom_12_1_track_a` | IDEA-037 | **FAIL** | IC 0.037 (NW t 1.55), BH p 0.060; loses to equal_weight, inverse_vol | — | 2025-04-24 | [report](signals/tsmom_12_1_track_a/report.md) · [notebook](signals/tsmom_12_1_track_a/notebook.ipynb) |
| `vol_spike_idea052` | IDEA-052 | **FAIL** | IC 0.076 (NW t 1.22), BH p 0.447; loses to equal_weight, inverse_vol | — | 2025-03-25 | [report](signals/vol_spike_idea052/report.md) · [notebook](signals/vol_spike_idea052/notebook.ipynb) |

## Conditional screens (gates)

| test | ideas | verdict | primary result | native replay | clock | pack |
|---|---|---|---|---|---|---|
| `cond_rv_stress_gate_equity_rp` | IDEA-047 | **FAIL** | gated − ungated 0.11% per crisis month (t 0.40), BH p 0.348 | Sharpe at $50,000: ungated 0.21, gated 0.22 | 2025-04-25 | [report](conditions/cond_rv_stress_gate_equity_rp/report.md) · [notebook](conditions/cond_rv_stress_gate_equity_rp/notebook.ipynb) |
| `cond_sbcorr_gate_6040_bond_leg` | IDEA-001 | **FAIL** | gated − ungated 0.15% per crisis month (t 1.55), BH p 0.799 | Sharpe at $50,000: ungated 0.62, gated 0.60 | 2025-04-27 | [report](conditions/cond_sbcorr_gate_6040_bond_leg/report.md) · [notebook](conditions/cond_sbcorr_gate_6040_bond_leg/notebook.ipynb) |
| `cond_thresh_disp_gate_track_a_rp` | IDEA-036 | **FAIL** | gated − ungated Sharpe -0.003 (t -0.04), BH p 1.000 | Sharpe at $50,000: ungated 0.19, gated 0.17 | 2025-03-25 | [report](conditions/cond_thresh_disp_gate_track_a_rp/report.md) · [notebook](conditions/cond_thresh_disp_gate_track_a_rp/notebook.ipynb) |
| `cond_trend_gate_6040_equity_leg` | IDEA-086 | **FAIL** | gated − ungated 0.49% per crisis month (t 1.47), BH p 0.154 | Sharpe at $50,000: ungated 0.67, gated 0.68 | 2025-09-30 | [report](conditions/cond_trend_gate_6040_equity_leg/report.md) · [notebook](conditions/cond_trend_gate_6040_equity_leg/notebook.ipynb) |
| `cond_trend_gate_equity_rp` | IDEA-037 | **PASS** | gated − ungated 0.70% per crisis month (t 2.53), BH p 0.027 | Sharpe at $50,000: ungated 0.28, gated 0.26 | 2025-04-24 | [report](conditions/cond_trend_gate_equity_rp/report.md) · [notebook](conditions/cond_trend_gate_equity_rp/notebook.ipynb) |
| `cond_vix_term_gate_equity_rp` | IDEA-047 | **FAIL** | gated − ungated 0.27% per crisis month (t 0.48), BH p 0.475 | Sharpe at $50,000: ungated 0.18, gated 0.27 | 2025-04-25 | [report](conditions/cond_vix_term_gate_equity_rp/report.md) · [notebook](conditions/cond_vix_term_gate_equity_rp/notebook.ipynb) |
| `cond_vol_blend_track_a_rp` | IDEA-048 | **FAIL** | gated − ungated Sharpe -0.082 (t -1.64), BH p 1.000 | Sharpe at $50,000: ungated 0.13, gated 0.04 | 2025-03-25 | [report](conditions/cond_vol_blend_track_a_rp/report.md) · [notebook](conditions/cond_vol_blend_track_a_rp/notebook.ipynb) |

## Formal reviews

| test | ideas | verdict | primary result | native replay | clock | pack |
|---|---|---|---|---|---|---|
| `rp_trend_book_v1 · run cc1feaca` | — | **FORCED** | native Sharpe 0.475, max DD -0.050; DSR 0.638; gates alone KILL | $100,000: Sharpe 0.48, $50,000: Sharpe 0.46 | 2025-03-25 | [report](pool/rp_trend_book_v1/runs/cc1feaca/report.md) · [notebook](pool/rp_trend_book_v1/runs/cc1feaca/notebook.ipynb) |
| `rp_trend_book_v1 · run d8cba4eb` | — | **FORCED** | native Sharpe 0.519, max DD -0.070; DSR 0.707; gates alone KILL | $100,000: Sharpe 0.52, $50,000: Sharpe 0.51 | 2025-03-25 | [report](pool/rp_trend_book_v1/runs/d8cba4eb/report.md) · [notebook](pool/rp_trend_book_v1/runs/d8cba4eb/notebook.ipynb) |
| `sector_rotation_v1 · run dbc75d7c` | — | **NON_TRADABLE** | native Sharpe 0.747, max DD -0.348; DSR 0.813; gates alone KILL | $100,000: Sharpe 0.75, $50,000: Sharpe 0.75 | 2025-03-25 | [report](pool/sector_rotation_v1/runs/dbc75d7c/report.md) · [notebook](pool/sector_rotation_v1/runs/dbc75d7c/notebook.ipynb) |
| `sector_rotation_v1 · run 0f63c0e1` | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
| `sector_rotation_v1 · run 869aeb07` | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
| `sector_rotation_v1 · run ee3a7b06` | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
| `vol_conditioned_reversal_v1 · run 20d2ae78` | — | **NON_TRADABLE** | native Sharpe -0.299, max DD -0.221; DSR 0.000; gates alone KILL | $100,000: Sharpe -0.30, $50,000: Sharpe -0.30 | 2025-03-25 | [report](pool/vol_conditioned_reversal_v1/runs/20d2ae78/report.md) · [notebook](pool/vol_conditioned_reversal_v1/runs/20d2ae78/notebook.ipynb) |
| `vol_conditioned_reversal_v1 · run 611aceeb` | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
| `vol_conditioned_reversal_v1 · run 995752b0` | — | **REVISE** | legacy run (before the native replay): not replayable | — | — | — |
