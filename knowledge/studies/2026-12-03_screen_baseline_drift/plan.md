<!-- 2026-12-03: created by researcher ml-signal-demo, plan G45 (RF-TEAM). Committed before any run. -->
# Drift in the screen's baseline comparison (G45): plan, fixed before any run

Kind: study, non-trial. **Simulated worlds only.** No real return is paired with a score, and no screen, condition test or
review is run, dry runs included. Nothing in `alpha_research/signals/`, the gate rule sets or `factory_config.yaml`
changes. Item 4 reads the recorded screens' saved `signal_eval.json` files and re-runs nothing.

## 1. The rule in force (read from code, quoted in the report with file and line)

- Baselines: `GATE_BASELINES = ("equal_weight", "inverse_vol", "momentum_12_1")` (`alpha_research/signals/paper_table.py`),
  built by `baseline_scores` (`alpha_research/signals/evaluate.py`):
  - equal weight is a constant 1;
  - inverse vol is 1 / realised vol over 63 sessions;
  - momentum is the return from 252 to 21 sessions back, ranked across the whole universe for a cross-sectional spec,
    and left raw for a time-series spec.
- The rule (`ScreenRules.baseline_rule`, `alpha_research/factory/config.py`):

  | scope | rule set 1 | rule set 2 |
  |---|---|---|
  | cross-sectional (including a score ranked within groups: there is no separate scope) | `ic_and_spanning`: spec mean rank IC > each baseline's, and spanning alpha t > 0 against each baseline's book | the same (set 2 changes only the time-series rule) |
  | time-series | `ic_and_spanning`, with the undemeaned pooled IC | `spanning_joint`: one alpha against all three books, t > 1.645; no IC comparison |

- Both ICs use raw forward excess returns. The cross-sectional books are dollar-neutral (scores demeaned across the
  whole universe). Equal weight has no cross-sectional rank IC and no dollar-neutral position, so it is beaten
  automatically in that scope.

## 2. Worlds

- G42's harness (`../2026-12-03_power_scout/scout.py`), unchanged. Core panel, 104 ETFs in six classes, shaped to
  2021-12-31. Monthly blocks of 21 sessions, 179 non-overlapping rebalances.
- **Drift scale** $d$. Each name's mean daily return is set to the grand mean plus $d$ times its distance from it:
  - $d = 1$ is G42's shape (each name's realised 2006–2021 mean);
  - $d = 0.5$ halves the spread, because realised means overstate the spread of true expected returns (G42 limit);
  - $d = 0$ gives every name the same drift: the control.
- 200 worlds for each drift scale and world type:

  | world type | seeds |
  |---|---|
  | null (nothing planted) | 21000–21199 |
  | W1 planted | 22000–22199 |
  | T1 planted | 23000–23199 |

  The same seeds are used at every $d$, so the scales differ only in drift.

## 3. Specs scored in every world

- **W1** (IDEA-072, cross-sectional): 12-1 momentum, rank-z within class.
  - Planted at G43's calibrated strength: AMP's per-class ICs (pooled 0.0185) × 0.9393, the same planting as G43.
- **T1** (time-series): a drift-neutral timing score.
  - Per name, a zero-mean AR(1) series with monthly φ = 0.9, standing for the macro and state timing lenses of
    VERDICT-014. It is exogenous, so planting does not feed back into the score.
  - Planted at a per-name time-series IC of **0.02**. This is G42's written level for a monthly timing lens (L4).
    Its realised increment is reported; there is no calibration pass.
- **D**, momentum in disguise (cross-sectional). The universe-ranked 12-1 rank-z plus independent N(0, 1) noise,
  which gives a correlation of about 0.7.
  - It is declared as ranked within class, so under variant A its baselines are the within-class ones.
  - It is scored in null worlds and in W1 worlds. It must not pass under any rule kept.

## 4. Statistics (screen-shaped, simplified like G42)

- **Own IC test.**
  - Cross-sectional: the rank IC against raw forward 21-session returns across the whole universe.
  - Time-series: the screen's undemeaned pooled IC, $\text{mean}_i\,(s_{it}/\text{rms}_i(s))\,(f_{it}/\text{rms}_i(f))$.
  - NW t with lag 2 on the monthly blocks.
  - Two bars:
    1. *nominal*: t ≥ 1.50, the screen's BH line for a single spec (p ≤ 0.067);
    2. *null-centred*: the 95th percentile of the same spec's 200 null worlds at the same $d$.
- **Books.**
  - Cross-sectional: demeaned score, unit gross.
  - Time-series: score over its absolute sum, unit gross.
  - Held 21 sessions. Spanning alpha HAC t with lag 21.
- **Baseline comparison variants.**
  - **V0, in force:**
    - cross-sectional: `ic_and_spanning` against equal weight (automatic), inverse vol and the universe-ranked 12-1;
    - time-series: set 1 `ic_and_spanning` and set 2 `spanning_joint` (t > 1.645), both reported.
  - **VA, baselines ranked within the spec's groups:**
    - inverse vol and 12-1 are rank-z within class, then the same `ic_and_spanning`;
    - cross-sectional only (a time-series score has no groups).
  - **VB, drift-net returns:**
    - every IC, the spec's and the baselines', and every book return use forward returns net of each name's
      expanding mean of its past block returns (known at $t$; at least 24 blocks);
    - otherwise the same rule as V0.
  - **VC, increment:**
    - the spec's score is residualised on the three baseline scores per date (cross-sectional) or per name
      (time-series), as `_residualise` does;
    - the pass condition is the residual IC's t above its bar (nominal 1.50, or null-centred), in place of
      "raw IC > baseline IC";
    - the spanning condition is as in V0.
- **Pass** = own IC test above its bar, and the variant's baseline comparison passed.
  - Reported for each $d$, spec, world type and bar: the pass rate with a Wilson 95% interval.
  - W1 and T1 in planted worlds give power. W1, T1 and D in null worlds give the false-pass rate. D in W1 worlds is
    the disguise check with a real effect present.

## 5. Read (written before any run)

- A variant is **acceptable** if all three hold:
  1. at $d = 1$ the false-pass rates of W1, T1 and D in null worlds stay at or below 0.05 under the null-centred bar;
  2. D passes at or below 0.05 under both bars;
  3. W1's power at the written IC is not lower than under V0.
- Of the acceptable variants, I recommend the one with the highest W1 power at $d = 0.5$. That scale is the middle
  case, because the true spread of drift is unknown.
- The owner decides. The report lists what stays the owner's:
  - which variant;
  - whether it is a new rule set (3);
  - whether it applies to time-series specs;
  - how a spec declares its groups.

## 6. Recorded verdicts (item 4, read only)

- For every recorded screen under `data/signal_runs/` (not `_dry`, not `_clock_rerun`), read its `signal_eval.json`:
  - scope, rule set, primary IC and t;
  - each baseline's IC and beaten flags;
  - the incremental IC;
  - the verdict.
- Say which verdict could move under each variant, as far as the saved numbers allow (VA and VB need numbers that
  were not saved; they are marked "not determinable without a re-run").
- G6's diagnostic table (PR #199) is read if it has landed; otherwise this is noted.

## 7. Outputs and limits

- **Outputs:**
  - `drift_case.py`;
  - `data/runs.csv` (one row per world and spec);
  - `pass_table.csv`;
  - `recorded_verdicts.csv`;
  - `figures/` (pass rates by variant);
  - `report.md` in Chinese;
  - `study.yaml`.
- **Limits:**
  - G42's factor model;
  - planted effects linear in rank and constant;
  - no costs;
  - G42's simplified statistics (NW lag 2 on blocks; no Andrews lag, no non-overlap gate, no BH across a family);
  - T1's persistence is assumed;
  - D's noise level is a choice written here.
