# EDA plan — IDEA-091 a fall that is half won back stays out of the book's risk window

*Design only, not run. Written 2026-12-13 by researcher ml-lit-basis (lead goal G114, theme base-book). G114 asks for
the card and this plan; the EDA itself waits for its own goal.*
*Commit this file **before** running any data (DX42, design §3a step 3). Anything added after the first data run goes
into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. No P7 look is planned (§4);
if one were added it would read the training period only, to 2021-12-31 (DX52).*

The rule was not applied to any month other than the two runs for cash already read (§7). What was known is listed
there, including what followed those two runs.

## 1. Economic chain

- **Who:** holders who need cash now (funds with redemptions, borrowers with margin calls). They sell what they can,
  so stocks, credit, TIPS, gold and Treasuries fall together.
- **Pressure:** a balanced book falls by a normal month's move or more, not because one market is wrong but because
  most of what it holds is sold at once.
- **Trace:** when buyers with cash step in, prices come back within weeks and the daily moves shrink with them. The
  book's risk window does not know that. It averages 252 sessions, so the days of the run stay in it for a year and
  keep the book small for a year.
- **Returns:** the months after a run are when holding these assets is paid best, and the book is at its smallest
  then. If the run is over, the small size costs premium and protects against nothing.

The other side of the same coin: if the run is not over, the cut is right. The share of the fall won back by the
rebalance is what separates the two, and it is known at the rebalance.

## 2. Implications

Definitions are in §5. A *won-back month* is a month in which the core fell by at least 0.61% from a high and had won
back at least half by the rebalance. March 2020 and September and October 2008 are left out of every check and shown
beside it.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_trade_in_falls` | who | Holders rush to sell what the book holds | SPY, LQD, EMB, TIP, IEF, GLD: mean daily dollar volume from the core's high to its low over the median of the 63 sessions before, in months with a fall of at least 0.61%; the same ratio for windows of equal length in other months. Volume has a buyer for every seller, so this is weak evidence | at least 1.3 for four of the six; about 1 in other months | under 1.1 for three or more | descriptive |
| `pressure_falls_are_broad` | pressure | A balanced book falls this much only when most of it falls together | Same months: how many of the six fell from the core's high to its low | at least 4.5 of 6 on average, against about 3 in windows of equal length in other months | under 4 | descriptive |
| `trace_cut_lasts` | trace | The window cuts the book and keeps it small for a year | Invested share of the core at the rebalance before and after each won-back month, and at the twelve after that. Weights only | a lower share at every one of the next eleven rebalances in most cases | back to the old share within three rebalances in half the cases or more | descriptive |
| `trace_better_forecast` | trace | Once half is won back, leaving the month out forecasts risk better; before that, it forecasts worse | Weights held before the fall, kept fixed. Their volatility over sessions 1 to 63 and 64 to 252 after the rebalance, against two forecasts: the usual window, and the window without the month. Error = absolute log ratio. Won-back months against months with the same fall not won back. Volatility only, no return | won-back months: smaller error without the month in at least two thirds of the cases; other falls: larger or equal | won-back months: no smaller in half the cases or more | descriptive |
| `returns_at_stake` | returns | The extra size is worth having | Extra size the rule gives in each month, times the core's average excess return per unit invested over all months. An average over all months, not grouped by the rule, so it counts the ordinary premium only | 5 bp of the book a year or more without the two known runs | under 5 bp a year: too small to spend a trial on | descriptive |
| `fail_pause` | failure:`equity_bear` | In a bear market the rebound is a pause and the run starts again | The error of `trace_better_forecast` inside and outside `equity_bear`; how many won-back months are followed by a quarter more volatile than the usual window said (volatility only) | worse inside | — (reported) | descriptive |
| `fail_rate_shock` | failure:`rates_rising` | A fall on rising yields goes on after a short rebound | The same error inside and outside `rates_rising` | worse inside | — (reported) | descriptive |
| `fail_vol_stays` | failure:`high_vol` | Prices came back but the daily moves did not shrink | The same error with VIX above and below 25 at the rebalance | worse above 25 | — (reported) | descriptive |
| `fail_no_hedge` | failure:`stock_bond_corr_positive` | Stocks and bonds fall together afterwards, so nothing in the core cushions the rest | The same error inside and outside `stock_bond_corr_positive` | worse inside | — (reported) | descriptive |

**Points the card must settle** (descriptive):

| check | question | method | what decides |
|---|---|---|---|
| `coverage` | Do the inputs cover the window? | First and last date of the 18 core ETFs, SGOV, BIL, DTB3, VIXCLS, DGS10; first rebalance of the core | reported |
| `month_list` | Which months does the rule touch? | Every won-back month: date, fall, share won back, how many of the six fell, regimes. The same list for falls not won back. Nothing after the rebalance is read | reported; the count feeds §6 |
| `definition_sensitivity` | Does the count hang on the two round numbers? | Count of won-back months with a fall of 0.75, 1 and 1.5 normal months and a third, a half and two thirds won back | reported. The rule stays at 1 and a half whatever this shows |
| `realised_above_target` | Does leaving months out make the book riskier than meant? | Volatility of the core with the rule over all months against the 2.1% target, and against the core without it | reported: above 2.3% means the rule buys its size by running more risk |
| `limits_bind` | Do the risk limits stop the rule? | Months in which gross 1.5 or the 25% cap binds with the rule and not without it | reported |
| `power_measured` | Pass probability at the unit of analysis | §6 | §6 |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage; the distribution of the fall, the share won back and the size of
  the core.
- **P4 events, regimes and change over time** — required. Size of the core over time with and without the rule, every
  won-back month marked; months by year and by regime.
- **P8 redundancy** — required. Overlap of the won-back months with the states already recorded or in work: VIX 1.5
  times its 21-day low (`vol_spike`, IDEA-052), the inverted VIX curve (goal G118), the realised-volatility stress
  state (`rv_stress`), and how much of the cut would be left if the four slow bond funds were sized as in IDEA-090.
  States and weights only, no return.
- **P3 tails** — not used. The claim is about how long risk stays high after a fall, not about its shape.
- **P2 linear relation** — not used. The card makes no claim that the rule forecasts a return.
- **P5 multi-asset rotation, P6 futures curve** — not used. Nothing is ranked and there is no curve.

## 4. P7 predictive looks (counted; at most 3)

- none

The return after a won-back month belongs to one recorded test of the book. A look here would raise `n_trials` and
lower the pass probability of that test, which §6 already puts near the line.

## 5. Fixed definitions (before any data)

- **The core:** the five asset-class sleeves of the draft `base_book_v1` (18 ETFs), without the recorded book's trend
  gate and without the new trend and carry sleeves. Inside a sleeve, weights in proportion to one over the 63-session
  volatility; across sleeves, equal risk from a 252-session covariance; the whole scaled to 2.1% volatility, gross at
  most 1.5, no ETF above 25%, monthly. The base book itself is not run.
  - *A new ETF* enters once it has 126 daily returns; until then the other ETFs of its sleeve carry its weight, and no
    month is skipped. This is the allocator as repaired by goal G126 (added here on 2026-12-13, before any data run; the
    recorded book skipped 18 monthly rebalances instead). The EDA waits until that repair is merged.
- **Its size:** $k_t = 0.021 / \hat\sigma_t$, where $\hat\sigma_t$ is the volatility of the unscaled core over the last 252
  sessions. Twice the volatility, half the book.
- **A normal month:** $N = 0.021 / \sqrt{12} = 0.0061$, so 0.61% of the book's value.
- **Fall and share won back,** inside the month from one rebalance to the next, on the core's own value $V$:
  $$F_t = 1 - \frac{V_{low}}{V_{high}}, \qquad R_t = \frac{V_t - V_{low}}{V_{high} - V_{low}} ,$$
  with $V_{high}$ and $V_{low}$ the ends of the deepest fall inside the month. $R$ is 0 at the low and 1 back at the
  high.
- **The rule:** if $F_t \ge N$ and $R_t \ge 1/2$ at the rebalance, the sessions of that month are left out of the
  252-session window, at this rebalance and later. The window is filled with older sessions. Nothing else changes: the
  63-session volatility inside a sleeve, the caps and the drawdown limits act as before.
  - *In plain words:* a month in which the book fell and then won back at least half does not count when the book
    decides how big it should be.
  - *Why not simply skip one rebalance, the form in which the idea came up:* in the new book the cut lasts a year (§7),
    so skipping one rebalance would only delay it by a month.
  - *Why one half:* a round number that says more of the fall is gone than is left. It was written after March 2020
    (64%) and September 2008 (0%) were known, so those two do not support it.
- **Months:** from the first rebalance of the core to the last with 252 sessions before the cutoff for the long
  forecast, 63 for the short one.
- **Discovery windows:** March 2020, and September and October 2008. Both were read before this plan.
- **Data:** `yfinance/bars/etf_us/1d` and FRED (DTB3, VIXCLS, DGS10) through
  `alpha_research.quant_data.research.check_verified` and the point-in-time layer; regimes from
  `alpha_research/signals/regimes.py`.

## 6. Power at the unit of analysis

**Unit:** one won-back month is one observation: the return of the core with the rule minus the core without it, over
the twelve months the month would have stayed in the window, both at the same volatility. Months less than a year apart
share their window and count as one.

**Count, before any data.** In a random walk with fat tails and a volatility that moves, 27% of months have a fall of
at least one normal month, and in 20% of those half is won back by the end: about 11 months in 200. The book's real
months may differ; the EDA counts them.

**Pass probability.** One-sided paired $t$, pass at BH $p \le 0.067$ with `n_trials` 2 (the spec, and the reading of
the eleven stretches that suggested it):

| number of months | 4 | 5 | 6 | 8 | 10 | 12 |
|---|---|---|---|---|---|---|
| true $d$ 0.10 | 0.047 | 0.050 | 0.052 | 0.057 | 0.061 | 0.065 |
| **true $d$ 0.20** | 0.063 | 0.071 | 0.078 | 0.092 | **0.105** | 0.117 |
| true $d$ 0.40 | 0.110 | 0.133 | 0.157 | 0.203 | 0.247 | 0.291 |

The prior is $d = 0.20$ (the card gives the sources). It takes ten months to reach the line of 0.10 that holds since
2026-12-13 (DX130).

**The count overstates what there is to learn.** A month changes the size of the book by as much as it raised the
window. An ordinary won-back month raises it a little, a run for cash doubles it. So `power_measured` uses the
effective number of months, $(\sum x_j)^2 / \sum x_j^2$, where $x_j$ is the extra size after month $j$. I expect 3 to 6,
which puts the probability at 0.06 to 0.08, under the line.

**What this test cannot show.** The record has two runs for cash, and both were read before the rule was written. One
supports it, one is the reason for its second condition. The other months say whether the risk window is too slow in
ordinary falls.

**Recommendation rule, fixed now:**

1. `close` if `trace_better_forecast` is refuted, or if `returns_at_stake` is under 5 bp a year.
2. No `spec` while the measured pass probability is under 0.10.
3. `conditioner` if both checks hold and the probability is under 0.10. The rule then stays on the card. Whether the
   base book's risk window should leave such months out would be a design choice, made on the volatility evidence
   before the book's first run and counted as a trial of the book, not a result of a test.

## 7. What was known before this plan (prior looks)

- **The recorded book around the two runs** (run d8cba4eb, saved stages, read for goal G114 on 2026-12-12 and 13):
  - On 31 March 2020 it had fallen 7.30% from 6 to 18 March and won back 64%; all six assets fell. On 30 September 2008
    it had fallen 1.37% and stood at its low; five of the six fell, gold rose.
  - Its invested share went from 79% to 41% on 1 April 2020 and from 58% to 24% on 1 October 2008. Nearly all of both
    cuts came from its trend gate, which the new book does not have. Without the gate the same book would have gone
    from 121% to 114%, and from 141% to 127%, with TIP at its 25% cap throughout (weights only, computed for this plan).
  - **What followed was read for these two months only:** weights of the month before, kept fixed, against the weights
    after the cut, no costs. April 2020: +1.9% kept against +0.4% cut. October 2008: −3.1% kept against −0.1% cut. The
    simple rule "do not cut after a run" was worth +1.5 points in one and −3.0 points in the other.
- **The core without the trend gate, at the 2.1% target, around the same two runs** (weights and covariances only,
  2008-05 to 2009-12 and 2019-12 to 2021-06, computed for this plan):
  - invested share 71% at the end of February 2020, 31% at the end of March, and 29 to 31% at each of the next eleven
    month-ends; 47% at the end of March 2021, when the run's days left the window;
  - 51% at the end of August 2008, 37% a month later, 26% at the end of October, and 25 to 27% until September 2009.
- **The other nine stretches** of the recorded book: how much had been won back by the next rebalance (none reached
  half: 43% in September 2019, 42% in August 2015, 30% in January 2022, 16% in November 2010, 11% in October 2018; in
  the other four the fall was still going on). This was on the gated book, not on the core.
- **The lead's notes of 2026-12-12** on which assets fall together on the recorded book's worst days, and on the two
  kinds of joint falls (a run for cash, a rate shock).
- **Recorded trials nearby, all FAIL:** long stocks after a VIX spike (IDEA-052, $t$ 1.22); the two-speed volatility
  estimate on a risk-parity core (IDEA-048, Sharpe $t$ −1.64); the realised-volatility gate on an equity book
  (crisis-month $t$ 0.40).

## 8. Not in this EDA

- **A shorter window for every month,** for example 63 sessions for the size and 252 for the correlations. It answers
  the same slowness with a different claim, touches every month, and would be its own variant and its own trial.
- **A fall that is won back only in a later month.** The rule looks once, at the first rebalance.
- **The return curve of the core with the rule.** It comes with a recorded test, not before.
- **A longer record.** A four-asset count from 1990 on futures could add the runs of 1998 and earlier. It is not part
  of this plan.

## 9. Amendment of 2026-12-22, before any data

*Written by the lead for goal G264 and added here before any price was loaded. Sections 1, 2, 5, 7 and 8 stay as they
are: no definition and no number in them changes. The EDA is description only: no counted look, no spec, no trial.*

1. **No pass chance** (DX165). Section 6, the check `power_measured` and points 2 and 3 of the recommendation rule are
   void. New rule: `close` if `trace_better_forecast` is refuted or `returns_at_stake` is under 5 bp a year. Otherwise
   `conditioner`: the rule stays on the card as a design choice of the base book, and whether the book tests it is the
   owner's decision.
2. **The second half of the expectation counts.** `trace_better_forecast` is also refuted if leaving the month out
   improves the forecast no more often in won-back months than in falls that were not won back (share of cases, both
   horizons averaged). The volatility of any bad month fades, so leaving out ANY bad month may forecast better. Then the
   finding is that the window is slow, and the rebound says nothing. The number of separate years behind each share is
   stated: months under a year apart share a window.
3. **One ordinary comparator, shown and not judged:** on the same months, the error of a standard exponentially weighted
   volatility with a half-life of 63 sessions. Volatility only; no book is built with it. It answers whether the rule
   says anything a standard faster estimate does not.
4. **FRED from 1993 only** (RES-001: DGS10). ETF bars and FRED to 2025-09-30.
