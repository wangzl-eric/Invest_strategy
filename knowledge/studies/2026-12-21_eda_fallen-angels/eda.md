# EDA — IDEA-110 Fallen angels instead of broad high yield

*2026-12-22 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) (committed 2026-12-21, before any data) · owner page: [2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html](2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html) · code: `state.py`, `checks.py`, `p7_looks.py`, `beyond_controls.py`, `build_page.py`*

*Revised 2026-12-22 after the lead's review: the plan's residual $e_t$ has the training average $\alpha$ (0.22% a month, about 2.7% a year) taken out, so $e_t = 0$ means "as good as the training average", not "no excess over the controls". Every level read now carries the level **beyond the controls**, $b_t = e_t + \alpha$ (same betas, NW lag 3; `results/beyond_controls.json`), a second reading made after the results. The recorded verdicts and the three looks are unchanged; the earlier claims that ANGL did worse than its controls after 2021 are withdrawn.*

*Data: the six credit ETFs signed off WARN by the owner on 2026-12-22 (about 07:53 SGT, relayed by the lead). Read as monthly returns only (the sign-off's limit for ANGL before 2015 and FALN before 2018, kept for all months here); the owner page's growth figure is daily from 2018-01 only (HYBB from 2021-01). Nothing after 2025-09-30 is read; the looks read to 2021-12-31.*

## 1. Economic logic

Forced sellers (insurers under capital rules, investment-grade index funds, IG-only mandates) dump a bond when it falls to
high yield; the fallen-angel funds buy it at the month-end exclusion and earn the discount back. The data support the
**returns** link: in the training years ANGL beat its rating-and-duration controls by 5.11% a year (t 3.51, 46 months)
in the 24 months after a wave and by 1.07% (t 0.93, 70 months) in other months. They do not support the **timing**
the plan wrote: beyond the controls ANGL fell only a little in the six months before each dated wave (-0.62%, -0.49%)
and gained in the wave months (+2.57%, +1.52%), so there is no fall inside the wave. That matches the post-2008
literature that most repricing now happens before the downgrade (ECB 2020, FTSE 2025). Two more corrections: after W2
a large part of the excess came in the Fed's buying months (2020-04 to 2020-12; without them +1.80% a year, t 1.27, 15
months: weaker, not negative); and after the training period (2022-01 to 2025-09, no wave) ANGL was about level with
its controls (-0.63% a year, t -0.80), as the thesis predicts without a wave.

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

Second reading of the two refuted rows (after the results, beyond the controls): `wave_drawdown` summed $b_t$ in the
wave months ANGL W1 +2.57%, W2 +1.52%, FALN W2 +2.86%, all positive, so the committed line still refutes it;
`wave_v_shape` six months before the wave ANGL -0.62% (W1) and -0.49% (W2), then a rise through the wave months, so
there is no fall into the wave and the verdict stands. The differences in `steady_or_wave`, `duration_part` and the
looks' slopes do not see $\alpha$.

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
  near zero elsewhere (owner page figure 4). Beyond the controls, a year: 2012-05..2015-12 +2.0% (t 1.19), 2016-17
  +5.3% (t 2.23), 2018-19 -1.1% (t -2.01), 2020-21 +5.0% (t 3.66), 2022-01..2025-09 -0.6% (t -0.80). Training period:
  ANGL - HYG +3.6% a year (t 3.17), +2.2% at the same volatility (t 2.40). 2022-01 to 2025-09: -1.0% a year (t -0.90),
  -1.0% at the same volatility, mostly 2022's longer duration; beyond the controls -0.63% a year (t -0.80; own fit on
  those 45 months -0.46%, t -0.57), about zero; the residual -3.3% a year (t -4.22) is the training average not
  carrying on, not a loss to the controls. A joint regression in training with a post-wave dummy: +0.34% a month
  (t 2.15); without the Fed months +0.27% (t 1.49); W1 only (sample to 2020-01) +0.41% (t 1.89).
- **P8 redundancy:** correlation of the ANGL residual with SPY -0.12, LQD -0.16, IEF -0.12, the base book's credit sleeve
  (LQD, HYG, EMB equal weight) -0.15, the static spread premium of IDEA-100 (HYG hedged by IEF) -0.18, the wave clock
  +0.19. Not a re-labelled existing exposure.

## 4. Failure conditions

- **Rates rising (`rates_rising`):** the residual is not significantly lower in the 21 rate-rise months (difference t
  -1.20), but the raw ANGL minus HYG is (-0.29% vs +0.26% a month, t -3.26): held directly, ANGL's longer duration is a
  real cost in rate rises. 2022: ANGL -16.6%, HYG -12.9% (excess); beyond the controls -0.6% (residual -3.2%).
- **Fed buyer (`qe_expanding`):** beyond the controls, after W1 (no official buyer) +5.31% a year (t 2.23); after W2
  +4.13% (t 2.50), of which the Fed months 2020-04 to 2020-12 carry a large part; without them +1.80% a year (t 1.27, 15
  months), weaker but not negative (the residual there is -0.07% a month, the training average taken out). W1 carries
  the evidence that does not depend on the Fed.
- **Equity bear (`equity_bear`):** three month-ends only (2020-03, 2022-06, 2022-09); the residual was positive on
  average (so positive beyond the controls too). Too few to say more.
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
dates is built on hindsight); much of W2's evidence overlaps the Fed's buying (without it +1.80% a year, t 1.27); and
two waves are few cases. The thesis predicts a positive sign after waves and about zero elsewhere; beyond the controls
the data give +5.1% a year after waves in training, +1.1% in other training months and -0.6% after 2021: the predicted
pattern.

## 7. Predictive looks

Predictive looks: 3

All three in family `credit`, tier `novel`, horizon 21 sessions, time series, clock 2021-12-31, recorded once each on
2026-12-22 (`p7_looks.json`; signal-ledger rows 92, 93, 94). Score: the month-end wave clock of the coming month (+1 in
the 24 months after a wave start, -1 otherwise).

| look | question | slope a month | recorded t (NW 21 rows) | one-sided p | BH-adjusted p | t at the right lag (1 month) | one-sided p | months |
|---|---|---|---|---|---|---|---|---|
| P7-1 | ANGL minus HYG | 0.179% | 2.43 | 0.0075 | 0.030 | 1.69 | 0.046 | 116 |
| P7-2 | ANGL residual after HYG, LQD, IEF | 0.152% | 2.03 | 0.021 | 0.054 | 1.81 | 0.035 | 116 |
| P7-3 | FALN minus HYG (W2 only) | 0.133% | 2.59 | 0.0048 | 0.023 | 1.10 | 0.135 | 66 |

The recorded t is the tool's: `run_look` passes the horizon in sessions (21) as the Newey-West lag in rows, but each
row is a month-end, so the 21-session returns overlap only the next row and the right lag is 1 month (`right_lag.py`,
`results/right_lag.json`: same inputs, same cut, reproduces the recorded t at lag 21 before reading lag 1; added
2026-12-22 after the lead's review). The ledger rows stay as recorded; the tool is fixed under G238.

Each slope is half the gap between post-wave months and the rest: about 0.36% a month for ANGL minus HYG. Two waves
(one for FALN) are few independent cases: consistent with the claim, not proof (plan §5).

## 8. Conclusion

Recommendation: narrow
Reason: beyond its controls ANGL earned more only after downgrade waves (training +5.1% a year after waves, t 3.51, against +1.1% otherwise; three looks positive but at the right Newey-West lag t 1.69, 1.81 and 1.10, none 2 on its own; about zero after 2021 with no wave), but the pressure and trace links failed on the plan's dates (no fall inside the waves) and W2's excess leans on the Fed's buying months; so the card narrows from "ANGL instead of HYG" to "ANGL instead of HYG only after a downgrade wave that a free, real-time signal dates", and no screen is written until that signal is checked.
Concluded: 2026-12-22
First decision of the day: narrow (lead, 2026-12-22). ANGL replaces HYG only after a downgrade wave that a free, real-time signal dates; no screen until that signal is checked against published yearly fallen-angel volumes, without reading ANGL's returns. If no such signal is found, the card closes. Checked: `right_lag.py` re-run from the lake gives the same t (1.69, 1.81, 1.10); the residual reading and the few-waves limits stand as written above.

Lead decision: close (lead, 2026-12-22, after G240). The narrow decision above stands as the record of the EDA. The
plan for a wave signal ([wave_signal_plan.md](wave_signal_plan.md), rules written before any read) met its close rule
1: no free, live signal distinct from a spread or VIX threshold, and no free one-rule yearly fallen-angel series to
judge one. The effect rests on two waves and no look reaches t 2 at the right lag, so the ICE history is not bought.

## 9. Failure review

Written for the close (2026-12-22, after the lead's decision; replaces the version written for the two refuted
links, whose numbers are kept below). Saved outputs only: no new data, look or trial.

### Where it failed

The link that decided the close is **timing**: the excess beyond the controls sits in the 24 months after a wave
(training +5.1% a year, t 3.51, against +1.1%, t 0.93, otherwise), but a wave was dated only afterwards, and G240
found no free, live signal that dates one and differs from a spread or VIX threshold (close rule 1, met on
availability before any read). The counted looks agree that the evidence is thin: slopes positive, t 1.69, 1.81 and
1.10 at the right Newey-West lag, none at 2. The pressure and trace links were refuted on the planned dates: beyond
the controls ANGL gained in the wave months (+2.57% W1, +1.52% W2) and fell only -0.62% and -0.49% in the six months
before.

### Why, in the data

Two waves, read one by one. W1 (from 2015-12): the repricing was small and early, and the recovery came over 2016-17
(+5.3% a year beyond the controls, t 2.23). W2 (from 2020-02): the recovery overlaps the Fed's buying; without
2020-04 to 2020-12 the 15 post-wave months give +1.8% a year (t 1.27). Outside waves ANGL did not hold its edge:
2018-19 -1.1% a year (t -2.01), 2022-01 to 2025-09 -0.6% (t -0.80). So the success group is two recoveries, one of
them shared with an official buyer, and the failure group is every month without a wave; two cases cannot separate
a forced-sale recovery from a rebound after any credit sell-off. The signals named here before G240 also fail its
rules: ANGL's month-end volume starts in 2012 (two waves, rule 1), and a high-yield minus investment-grade return gap
is a spread measure of the rival's kind and reads fund returns.

### Scope comparison

| choice | alternatives | what the saved data say |
|---|---|---|
| hold ANGL always | hold HYG | always: +3.6% a year over HYG in training, -1.0% after; beyond controls +1.1% (t 0.93) outside waves |
| ANGL after a wave, dated afterwards | dated by a live signal | after waves +5.1% a year (t 3.51) but the dates are hindsight; no live dating exists (G240) |
| wave as the trigger | wide spreads as the trigger (IDEA-111's percentile ≥ 0.8) | **not in the saved files**: this folder holds no spread percentile and IDEA-111's holds no ANGL; pairing them is a new look and needs a plan, so nothing was computed |
| HYG as the fund replaced | HYBB (BB only) | ANGL vs HYBB +0.11% a month, t 1.13, 59 months |

### What to add

1. The lead's question, whether a spread trigger is good enough even if not distinct: unanswered by saved outputs. If
   pursued, it belongs to IDEA-111's narrowed rule as a choice of instrument (which high-yield fund the wide-spread
   weight buys), under that card's plan, not as a revival of this one.
2. A duration-matched switch (ANGL against HYG plus a small IEF short) would remove the 2022 rate loss but not the
   timing problem; not worth a trial alone.

**What would reopen the card:** a free, live wave signal whose history covers at least three waves and passes
G240's rules, or the owner's decision to buy the ICE fallen-angel index history (a one-rule yardstick and pre-2012
returns). Either is a new plan and new counted looks; the recorded rows 92-94 stay.
