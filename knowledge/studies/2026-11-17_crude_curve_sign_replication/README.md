# Crude curve sign and the next month's rolled return, 1983–2024 (replication for IDEA-060)

- **Date**: 2026-11-17 (research autopilot run 18 pm, non-trial goal)
- **Topic**: does the month-end sign of the NYMEX crude curve separate the months in which a rolled long crude futures position earned from those in which it paid?
- **Hypothesis**: rolled long crude earns more in the month after a backwardated month-end than after a contango month-end (the IDEA-060 thesis: in contango the always-invested holder pays the storage bill; in backwardation hedgers and short users pay the holder).
- **Status**: Complete (run 2026-11-18, research autopilot run 19 pm; design committed before the run, `8bd9293`)
- **Script**: `replicate.py` (run from the repo root; reads only the lake)

## Motivation

[IDEA-060](../../reports/IDEAS.md#idea-060) wants to gate a book's energy holdings on the sign of the crude curve. The lake's CME chain starts in 2010-06 and holds only about seven spells of each curve state, too few to carry a trial. The EIA history (`eia/futures_chain/nymex_energy_nearby/1d`, verified WARN, owner sign-off 2026-11-16) gives contracts 1 to 4 from 1983/1985 to 2024-04-05, about 41 years. This study asks the question once on that history, without a trial, before any spec is written.

## Written prior (fixed before any return was paired with a curve state)

- **Published evidence.** Erb & Harvey (2006) and Gorton, Hayashi & Rouwenhorst (2013) find that backwardated commodities earn more later than contangoed ones, and Koijen, Moskowitz, Pedersen & Vrugt (2018) find the same in the time series of each commodity. For one commodity the gap we expect is of the order of 0.5 to 1.5% a month in the rolled return.
- **Power.** Rolled crude has a monthly volatility near 9–10%. With about 470 month pairs split roughly in half between the states, the standard error of the difference in mean next-month return is about $9.5\%\sqrt{2/235} \approx 0.9\%$. Expected $t$ for the difference: 0.6 to 1.7, central about 1.1. A difference above 2% a month ($t \approx 2.2$) would be stronger than the literature leads us to expect; one near zero or negative is entirely possible.
- **What would count.** Not a trial and no gate: the study informs whether one conditional screen of IDEA-060 is worth a slot. The bar for that screen would be $t \ge 2.8$ or so (IDEA-053's 8 trials in family `carry` plus every variant below). If the full-sample difference is under $t = 1$, the card's prior for the ETF-era screen (about seven spells) is too weak to justify a trial.

## Design (fixed before running)

- **Data.** Crude (`product=CL`) contracts 1 to 4 from the EIA dataset; sample 1985-01 (when contracts 2–4 start) to 2024-03, the last full month. Nothing after 2025-03-25 exists in the source.
- **Rolled position.** Long the second nearby contract (avoids the expiry-month squeeze, and is what most ETFs and indices hold); its daily return is $C_2(t)/C_2(t-1)-1$, except on the first session after contract 1 expires, when the old second contract has become contract 1 and the return is $C_1(t)/C_2(t-1)-1$. Contract 1 expiry: three sessions before the 25th calendar day of the month (or before the last session preceding the 25th if it is not a session), the NYMEX rule, on the EIA session calendar. Excess return (no collateral yield). Compounded to calendar months.
- **Spot proxy (diagnostic).** The same chained second contract without the roll: the next month's change in $\log C_1$ measured on the last session of each month. Splits the rolled return into price change and roll.
- **Curve state at month-end $m$.** (a) front pair: $\log C_1 - \log C_2$; (b) longer slope: $\log C_1 - \log C_4$ (the EIA data hold no one-year contract). Backwardated if positive.
- **Outcome.** The rolled return over month $m+1$, paired with the state at the last session of month $m$ (the state is known at the close; the return starts the next session).
- **Tests, each counted as a variant.** For each state (a, b): (1) the difference in mean next-month rolled return, backwardated minus contango, with a Newey–West $t$ (3 lags) from the regression on a sign dummy; (2) the regression on the continuous slope. Repeated with the spot proxy as the outcome to read the split. 2 states × 2 forms × 2 outcomes = **8 variants**, all to be counted in the `n_trials` of any later IDEA-060 spec. Sub-periods (1985–2009, 2010–2024) and the gate's descriptive Sharpe (hold when backwardated, cash otherwise, against always held) are reported for reading, not as further tests.

## Results

See [FINDINGS_LOG.md](FINDINGS_LOG.md).
