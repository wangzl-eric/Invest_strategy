# EDA plan — {card} {title}

*Written {date}. Commit this file **before** running any data (DX42, design §3a step 3). Anything
added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff {cutoff}. A P7
predictive look reads the training period only, to {train_end} (DX52).*

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** who is forced to trade, or has a preference (who pays, who is paid)
- **Pressure:** what flow, position or price pressure that behaviour creates
- **Trace:** where that pressure should leave a mark in the data (volume, positions, curve, spread, persistence of some quantity)
- **Returns:** which assets, at which horizon, the returns should show it in

## 2. Implications

One row at least per link and per failure condition of the thesis. `check` is the function name in
`checks.py`; `tier` is `descriptive` or `predictive` (a predictive row is a P7 look, §4).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `name_of_check` | who | "If the mechanism holds, the data should show …" | | direction, rough size | | descriptive |
| | pressure | | | | | descriptive |
| | trace | | | | | descriptive |
| | returns | | | | | predictive |
| | failure:<proxy> | | | | | descriptive |

## 3. Standard panels

- **P1 signal and input audit** — required
- **P4 events, regimes and change over time** — required
- **P8 redundancy** — required
- **P2 linear relation (beta ± NW SE)** — used / not used: reason
- **P3 tails (exceedance correlation, tail beta)** — used / not used: reason
- **P5 multi-asset rotation** — used / not used: reason (required for a cross-sectional card)
- **P6 futures curve** — used / not used: reason (required for a futures card)

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in the card's family (BH and n_trials). A look reads the
training period only: the tool cuts the score and the returns at {train_end} and refuses a later
clock (DX52). A card whose data start after that date has no look to run. Write each as
`- P7-<n>: <question>, horizon <h> sessions, <cross_sectional | time_series>`, or write `none`.

- none
