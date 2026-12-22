# EDA — IDEA-110 Fallen angels instead of broad high yield

*2026-12-22 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) (committed 2026-12-21, before any data) · owner page: [fallen_angels.html](fallen_angels.html) · code: `state.py`, `checks.py`, `p7_looks.py`, `build_page.py`*

*Data: the six credit ETFs signed off WARN by the owner on 2026-12-22 (about 07:53 SGT, relayed by the lead). Read as monthly returns only (the sign-off's limit for ANGL before 2015 and FALN before 2018, kept for all months here); the owner page's growth figure is daily from 2018-01 only (HYBB from 2021-01). Nothing after 2025-09-30 is read; the looks read to 2021-12-31.*

## 1. Economic logic

Forced sellers (insurers under capital rules, investment-grade index funds, IG-only mandates) dump a bond when it falls to
high yield; the fallen-angel funds buy it at the month-end exclusion and earn the discount back. The data support the
**returns** link: in the 24 months after each of the two downgrade waves ANGL earned more than HYG and more than its
rating-and-duration controls explain. They do not support the **timing** the plan wrote: the residual fell in the months
*before* each dated wave and was already rising during it. That matches the post-2008 literature that most repricing
now happens before the downgrade (ECB 2020, FTSE 2025) and cuts against the plan's "pressure inside the wave" reading.
Two more corrections: after W2 most of the excess came in the Fed's buying months (2020-04 to 2020-12), and after the
training period (2022-01 to 2025-09, no wave) the residual was strongly negative, not zero.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** wave_drawdown (pressure), wave_v_shape (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `seller_on_record` | who | the forced seller is documented outside our data | not testable with free data | holds — documented in the literature (citations.md); Ambrose, Cai and Helwege cut against the rebound part. Not testable with free data. | ejl_2011 insurers sell under capital pressure; median price falls about 10% in the two weeks before the cut, dnr_2019 index-forced sales; price lowest at the month-end exclusion, recovers over 30 days, ach_2012_against no-news downgrades: -1.21% (t -1.23); the rebound is in bad-news cases |
| `wave_drawdown` | pressure | in W1 and W2 the fallen-angel fund falls by more than HYG, LQD and IEF explain | the summed residual is zero or positive in both waves | **refuted** — summed monthly residual over the wave months (W1 2015-12..2016-03, W2 2020-02..2020-05) | ANGL_W1 0.0168, ANGL_W2 0.0063, FALN_W2 0.025, ANGL_by_month {'W1': {'2015-12': -0.0117, '2016-01': 0.0062, '2016-02': 0.0083, '2016-03': 0.014}, 'W2': {'2020-02': 0.0052, '2020-03': -0.0059, '2020-04': 0.0066, '2020-05': 0.0005}} |
| `wave_v_shape` | trace | the residual falls into the wave and recovers after it (a V) | no fall, or a fall that never recovers | **refuted** — cumulative residual from 6 months before to 24 months after each wave start | ANGL_W1 {'pre': -0.019619335547341073, 'at_wave_end': -0.0028273762999095203, 'low': -0.03127583848034811, 'low_month': '2015-12', 'at_plus24': 0.021423568752451872, 'last_month': '2017-12', 'back_above_pre': '2016-04', 'path': {'2015-06': 0.0043, '2015-07': 0.0054, '2015-08': -0.0045, '2015-09': -0.0024, '2015-10': -0.0157, '2015-11': -0.0196, '2015-12': -0.0313, '2016-01': -0.0251, '2016-02': -0.0168, '2016-03': -0.0028, '2016-04': 0.0217, '2016-05': 0.0182, '2016-06': 0.0314, '2016-07': 0.0278, '2016-08': 0.0288, '2016-09': 0.0322, '2016-10': 0.0395, '2016-11': 0.0412, '2016-12': 0.0348, '2017-01': 0.044, '2017-02': 0.0362, '2017-03': 0.0412, '2017-04': 0.0383, '2017-05': 0.0285, '2017-06': 0.0212, '2017-07': 0.0221, '2017-08': 0.0281, '2017-09': 0.029, '2017-10': 0.0256, '2017-11': 0.0252, '2017-12': 0.0214}}, ANGL_W2 {'pre': -0.018315863438282023, 'at_wave_end': -0.011993270331693014, 'low': -0.01916221761580041, 'low_month': '2019-12', 'at_plus24': 0.016055451971810828, 'last_month': '2022-02', 'back_above_pre': '2020-06', 'path': {'2019-08': -0.0116, '2019-09': -0.0136, '2019-10': -0.015, '2019-11': -0.0175, '2019-12': -0.0192, '2020-01': -0.0183, '2020-02': -0.0131, '2020-03': -0.019, '2020-04': -0.0124, '2020-05': -0.012, '2020-06': 0.0015, '2020-07': 0.0139, '2020-08': 0.0176, '2020-09': 0.0066, '2020-10': 0.0078, '2020-11': 0.0138, '2020-12': 0.0211, '2021-01': 0.0278, '2021-02': 0.0354, '2021-03': 0.0214, '2021-04': 0.0241, '2021-05': 0.0228, '2021-06': 0.0255, '2021-07': 0.031, '2021-08': 0.033, '2021-09': 0.0327, '2021-10': 0.0318, '2021-11': 0.0274, '2021-12': 0.0275, '2022-01': 0.0188, '2022-02': 0.0161}}, FALN_W2 {'pre': -0.011082091905484582, 'at_wave_end': 0.013940946917143766, 'low': -0.023919946861481932, 'low_month': '2019-12', 'at_plus24': 0.03935627307130475, 'last_month': '2022-02', 'back_above_pre': '2020-06', 'path': {'2019-08': -0.0081, '2019-09': -0.0106, '2019-10': -0.0129, '2019-11': -0.023, '2019-12': -0.0239, '2020-01': -0.0111, '2020-02': -0.0077, '2020-03': -0.0153, '2020-04': 0.0155, '2020-05': 0.0139, '2020-06': 0.021, '2020-07': 0.0235, '2020-08': 0.0339, '2020-09': 0.0313, '2020-10': 0.0355, '2020-11': 0.0298, '2020-12': 0.0372, '2021-01': 0.0454, '2021-02': 0.0499, '2021-03': 0.0382, '2021-04': 0.0401, '2021-05': 0.0403, '2021-06': 0.0349, '2021-07': 0.0418, '2021-08': 0.0427, '2021-09': 0.0447, '2021-10': 0.0438, '2021-11': 0.0423, '2021-12': 0.039, '2022-01': 0.037, '2022-02': 0.0394}} |
| `steady_or_wave` | returns | the residual is larger after waves (forced sale), not the same in every month (BB tilt) | equal (|t| < 1), or larger outside the waves | holds — mean residual in post-wave months minus the rest, NW t (lag 3), 2012-05 to 2025-09 | ANGL {'mean_on': 0.0017, 'n_on': 48.0, 'mean_off': -0.0018, 'n_off': 113.0, 'diff': 0.0035, 't': 2.5203}, ANGL_minus_HYG_raw {'mean_on': 0.0046, 'n_on': 48.0, 'mean_off': 0.0008, 'n_off': 113.0, 'diff': 0.0038, 't': 1.9499}, ANGL_resid_mean_all {'mean': -0.0008, 'se': 0.0006, 't': -1.2172, 'n': 161.0}, FALN {'mean_on': 0.0009, 'n_on': 42.0, 'mean_off': -0.0011, 'n_off': 69.0, 'diff': 0.002, 't': 1.6246}, FALN_minus_HYG_raw {'mean_on': 0.0031, 'n_on': 42.0, 'mean_off': 0.0004, 'n_off': 69.0, 'diff': 0.0027, 't': 1.2799}, FALN_resid_mean_all {'mean': -0.0004, 'se': 0.0006, 't': -0.6043, 'n': 111.0} |
| `bb_tilt_rival` | failure:BB tilt | ANGL earns more than a BB-only fund (HYBB) at the same duration | ANGL about equal to HYBB (|t| < 1) or below it | undecided — ANGL minus HYBB monthly excess on IEF's, 2020-11 to 2025-09 (only after W2) | alpha_after_IEF 0.0011, alpha_t 1.13, beta_IEF 0.087, n 59, raw_mean_diff 0.0007, raw_t 0.727, ANGL_resid_same_months -0.0018, ANGL_resid_t -2.39 |
| `duration_part` | failure:rates_rising | the excess over HYG is not just longer duration losing in rate rises | the residual is negative in rate-rise months (difference t <= -2) | holds — rates_rising at the month's last session; 2022 shown on its own | resid {'mean_on': -0.0028, 'n_on': 21.0, 'mean_off': -0.0005, 'n_off': 140.0, 'diff': -0.0023, 't': -1.2016}, raw_minus_HYG {'mean_on': -0.0029, 'n_on': 21.0, 'mean_off': 0.0026, 'n_off': 140.0, 'diff': -0.0055, 't': -3.258}, 2022 {'resid_sum': -0.0323, 'raw_minus_HYG_sum': -0.0376, 'ANGL_sum': -0.1662, 'HYG_sum': -0.1286} |
| `fed_buyer` | failure:qe_expanding | W2's recovery is not only the Fed's buying | positive only after W2, and gone without the Fed's months | holds — mean monthly residual in the 24 months after each wave start; Fed months 2020-04..2020-12 | after_W1 {'mean': 0.0022, 'se': 0.002, 't': 1.1082, 'n': 24.0}, after_W2 {'mean': 0.0012, 'se': 0.0014, 't': 0.8842, 'n': 24.0}, after_W2_without_fed_months {'mean': -0.0007, 'se': 0.0012, 't': -0.6138, 'n': 15.0}, W2_fed_months_sum 0.0401, qe {'mean_on': 0.0006, 'n_on': 49.0, 'mean_off': -0.0014, 'n_off': 112.0, 'diff': 0.002, 't': 1.526} |
| `deep_recession` | failure:equity_bear | in equity bear markets the fallen-angel fund does not fall far below HYG on defaults | a large negative residual that does not recover | holds — equity_bear at the month's last session; HYG scaled to ANGL's 2012-05..2021-12 volatility | bear_months ['2020-03', '2022-06', '2022-09'], resid {'mean_on': 0.001, 'n_on': 3.0, 'mean_off': -0.0007, 'n_off': 156.0, 'diff': 0.0017, 't': 0.527}, ANGL_minus_HYG_same_vol {'mean_on': 0.0081, 'n_on': 3.0, 'mean_off': 0.0011, 'n_off': 156.0, 'diff': 0.0071, 't': 0.9656}, hyg_scale 1.3 |
| `old_angels` | failure:dilution | the effect survives the funds holding old fallen angels | not measurable: no free history of the funds' holdings by downgrade date | undecided — not measurable: no free history of holdings by downgrade date |  |
| `cost_and_liquidity` | failure:implementation | the fund can be held in the book's size | median daily dollar volume below 50 times the sleeve's position | holds — daily volume read for this row only (not returns), 2024-10 to 2025-09; HYBB expense ratio not checked | median_dollar_volume {'ANGL': 18014148.0, 'FALN': 15740539.0, 'HYG': 2651312112.0, 'HYBB': 995267.0}, expense_ratio {'ANGL': 0.0025, 'FALN': 0.0025, 'HYG': 0.0049, 'HYBB': None}, position_upper_bound 100000, multiple_ANGL 180, multiple_FALN 157 |
<!-- eda-checks:end -->

Reading rules, written with `checks.py` before its first run: "larger" needs a NW t of 2 or more, "about equal" is |t| < 1,
between them is undecided. Rows with a time or regime split use the regime at the month's last session.

## 3. Standard panels

Numbers in `results/panels.json`, `results/fits.json`; charts on the owner page.

- **P1 signal and input audit:** monthly excess returns from each fund's first full month: ANGL 2012-05, FALN 2016-07,
  HYBB 2020-11 (lake first sessions 2012-04-11, 2016-06-21, 2020-10-08; verification report 2026-12-21). No gaps. ANGL's
  index changed on 2020-02-28 (to the 10% issuer-capped ICE index), inside W2: not used to cut the sample.
- **P2 linear relation:** the train fit (2012-05 to 2021-12, 116 months, NW lag 3): ANGL alpha 0.22% a month (t 2.97),
  beta HYG 0.82 (t 8.7), LQD 0.61 (t 5.2), IEF -0.41 (t -4.3), R² 0.86. FALN (66 months): alpha 0.09% (t 1.31), HYG 0.94,
  LQD 0.73, IEF -0.55, R² 0.92. Refit on all months to 2025-09: alpha 0.16% a month (t 2.63), HYG 0.74, LQD 0.63, IEF -0.46 (`P2_full`).
- **P3 tails** (monthly, 2012-05 to 2025-09): ANGL vol 8.6%, worst month -13.2% (2020-03), max drawdown -19.2%, beta to SPY
  in SPY's worst 10% of months 1.07; HYG at ANGL's volatility (x1.30): 9.2%, -12.7%, -20.9%, 1.12. Same tails at the same
  volatility.
- **P4 events, regimes and change over time:** ANGL minus HYG a year and the residual a year by period: 2012-05..2015-12,
  2016-2017 (after W1), 2018-2019, 2020-2021 (W2 and after), 2022-01..2025-09; the excess sits in 2016-17 and 2020-21,
  near zero or negative elsewhere, negative after 2021 (owner page figure 4). Training period: ANGL - HYG +3.6% a year
  (t 3.17), +2.2% at the same volatility (t 2.40). 2022-01 to 2025-09: -1.0% a year (t -0.90), -1.0% at the same
  volatility, residual -3.3% a year (t -4.22).
- **P8 redundancy:** correlation of the ANGL residual with SPY -0.12, LQD -0.16, IEF -0.12, the base book's credit sleeve
  (LQD, HYG, EMB equal weight) -0.15, the static spread premium of IDEA-100 (HYG hedged by IEF) -0.18, the wave clock
  +0.19. Not a re-labelled existing exposure.

## 4. Failure conditions

- **Rates rising (`rates_rising`):** the residual is not significantly lower in the 21 rate-rise months (difference t
  -1.20), but the raw ANGL minus HYG is (-0.29% vs +0.26% a month, t -3.26): held directly, ANGL's longer duration is a
  real cost in rate rises. 2022: ANGL -16.6%, HYG -12.9% (excess), residual -3.2%.
- **Fed buyer (`qe_expanding`):** after W1 (no official buyer) the residual averaged +0.22% a month (t 1.11); after W2
  +0.12% (t 0.88), of which the Fed months 2020-04 to 2020-12 add up to +4.0%; without them -0.07% a month. One clean
  wave, and it is weak on its own.
- **Equity bear (`equity_bear`):** three month-ends only (2020-03, 2022-06, 2022-09); the residual was positive on
  average. Too few to say more.
- **BB tilt (rival):** ANGL minus HYBB after IEF +0.11% a month, t 1.13, 59 months (2020-11 to 2025-09, all after W2):
  undecided, and the window holds no wave.
- **Old angels (dilution):** not measurable with free data.

## 5. Spec choices

- Monthly data throughout (the sign-off's limit and the plan). Horizon of the looks: 21 sessions from each month-end.
- The wave dates were fixed from memory of public reports (plan §1). The data say the fall comes before these dates; a
  rule needs a real-time wave signal, not these dates (section 8).
- HYG is compared at ANGL's volatility with one multiple (1.30) from the training period, never rolling.

## 6. Economic case

The forced seller is real and documented, and the excess after waves showed up in both waves in the training years. An
informed sceptic would still object on three counts: the pressure came before the dated waves (so a rule built on these
dates is built on hindsight); half of the evidence (W2) overlaps the Fed's buying; and with no wave after 2021 the fund
did worse than its controls, by more than "no excess" would allow. The thesis predicts a positive sign after waves and
about zero elsewhere; the data give a positive sign after waves, a negative one after 2021.

## 7. Predictive looks

Predictive looks: 3

All three in family `credit`, tier `novel`, horizon 21 sessions, time series, clock 2021-12-31, recorded once each on
2026-12-22 (`p7_looks.json`; signal-ledger rows 92, 93, 94). Score: the month-end wave clock of the coming month (+1 in
the 24 months after a wave start, -1 otherwise).

| look | question | slope a month | t (NW 21) | one-sided p | BH-adjusted p | months |
|---|---|---|---|---|---|---|
| P7-1 | ANGL minus HYG | 0.179% | 2.43 | 0.0075 | 0.030 | 116 |
| P7-2 | ANGL residual after HYG, LQD, IEF | 0.152% | 2.03 | 0.021 | 0.054 | 116 |
| P7-3 | FALN minus HYG (W2 only) | 0.133% | 2.59 | 0.0048 | 0.023 | 66 |

Each slope is half the gap between post-wave months and the rest: about 0.36% a month for ANGL minus HYG. Two waves
(one for FALN) are few independent cases: consistent with the claim, not proof (plan §5).

## 8. Conclusion

Recommendation: narrow
Reason: the returns link held in both waves (three looks, t 2.0 to 2.6), but the pressure and trace links failed on the plan's dates (the fall came before each wave), W2's excess sits in the Fed's buying months, and outside waves ANGL did worse than its controls (residual -3.3% a year after 2021); so the card narrows from "ANGL instead of HYG" to "ANGL instead of HYG only after a downgrade wave that a free, real-time signal dates", and no screen is written until that signal is checked.
Concluded: 2026-12-22
Lead decision: pending

## 9. Failure review

Not a close: written for the two refuted links and the after-2021 result.

### Where it failed

The pressure link (`wave_drawdown`): summed residual in the wave months +1.7% (W1) and +0.6% (W2), against an expected
fall. The trace link (`wave_v_shape`): the low of the cumulative residual is the wave's first month for W1 (2015-12) and
two months before the wave for W2 (2019-12), never the wave's last month. Deciding number: in the six months before W1 the residual fell 3.6 points.

### Why, in the data

W1: high-yield energy names were falling through the second half of 2015 as oil fell, and the residual bottomed in
2015-12, the month we dated as the wave's start; by 2016-03 it was rising. W2: the March 2020 dip was small (-0.6%),
and the recovery from 2020-06 coincides with the Fed's facility. After 2021: 2022's rate rise (residual -3.2% that year)
and no new wave; 2023 to 2025-09 ANGL also lagged HYG at the same volatility (13% vs 17% cumulative excess).

### Scope comparison

| choice | alternatives | what the data say |
|---|---|---|
| hold ANGL always | hold ANGL only after a wave; hold HYG | always: +3.6% a year in training, -1.0% after; only after waves: the looks' +0.36% a month gap |
| wave dated by downgrade start | dated by a market trace (spread jump, ANGL month-end volume) | not tested: the next step |
| HYG as the thing replaced | HYBB (BB only) | ANGL vs HYBB +0.11% a month, t 1.13 |

### What to add

1. A real-time, free wave signal: ANGL's month-end dollar volume against its own past (its index buys the new fallen
   angels at the month-end), or a jump in the high-yield minus investment-grade return gap. Check first, without reading
   returns, that it marks 2015-12 to 2016-02 and 2020-03 to 2020-05 and few other months.
2. If it does, one screen spec: HYG to ANGL for 24 months after the signal fires, at the same volatility, family `credit`.
3. Duration: hold the switch duration-matched (ANGL against HYG plus a small IEF short), since the raw switch loses in
   rate rises.
