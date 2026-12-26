# EDA — IDEA-080 Treasury variance risk premium on OZB options

*2026-12-08, researcher afml-etf-meta for the event-flows theme, plan goal G78, on the owner's ask
"还可以开一开期权的卡，看看有没有 IV carry trade" (the equity side is IDEA-079, G76).
- Plan: `eda_plan.md`, committed and pushed before any data run, merged in #247.
- Data: the OZB chain was signed off by the owner on 2026-12-08 ("签收", DATA-4, #245). The EDA
  follows the sign-off's exceptions.
- Code and outputs:
  - `straddles.py` → `data/cycles.csv`: 183 expiry cycles, 2010-07 to 2025-09, with P&L only for the
    138 training cycles;
  - `daily_vol.py` → `data/daily_vol.csv`: 3,840 sessions of ATM implied vol and trailing realised vol;
  - `checks.py` → `eda_results.json`; `run_panels.py` → `data/panels.json`;
  - `run_looks.py` → `p7_looks.json` and `data/p7_detail.json`; figures in `eda_assets/`.
- Windows: descriptive rows read to 2025-09-30. The P&L is read only by the power check (demeaned or
  shuffled), by the three looks and by the P8 row after P7-1, on cycles ending by 2021-12-31.*

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the two scores still move together more inside a spike. (Line added 2026-12-24.)

**The answer in one paragraph.**
- **The setup.** On 30-year Treasury bond futures options from 2010-07 to 2021-12, we sold the
  one-month at-the-money straddle at every expiry and hedged its delta daily with the ZB future.
- **Before costs.** It earned **+5.4 bp of notional a cycle** ($t$ 1.24). That is 2.6% of the
  premium sold: of the 222 bp collected each month, the bond's own moves took back all but about 5.
- **After costs.** At 1/64 per option and per future, costs run about 7.9 bp a cycle, so the net
  is **−2.3 bp a cycle** ($t$ −0.51, $p$ 0.70, P7-1). At double costs it is −9.9 bp ($t$ −2.27).
- **Over time.** In-sample (2010–2016) gross was +9.8 bp ($t$ 1.72); out-of-sample (2017–2021) it
  was −0.2 bp.
- **The tail.** The two cycles through COVID (2020-01-27 to 03-20) lost **317 bp gross**, 58
  cycles of average gross carry.
- **Timing.** The score, implied minus trailing realised vol, does not time it (P7-2 slope $t$
  −0.49; P7-3 timed minus scaled always-on 0.0 bp, $t$ 0.00).
- **Against the equity book.** The book's monthly P&L correlates **0.47** with IDEA-079's hedged
  E-mini straddle, and both lost in 2011-08 and 2020-03, so it does not diversify the equity one.
- **Why.** The trace itself is thin: implied vol stood above trailing realised vol at only 56% of
  scoring sessions, by 0.10 vol points on average (on about 10 points of vol).

## 1. Economic logic

- **Who:** holders of duration who must limit losses (banks and insurers with rate limits, asset
  managers, mortgage investors short convexity) buy Treasury options; dealers hold the other side.
- **Pressure:** they buy protection whatever its price, so implied vol should sit above the vol the
  bond then realises. Which side they pay up for follows what they fear: calls when bonds hedge
  equities, puts when the two fall together.
- **Trace:** implied above trailing realised vol; a standing open interest; a large share of variance
  on announcement days.
- **Returns:** a short delta-hedged ATM straddle earns after costs (P7-1); more when the score is
  rich (P7-2, P7-3).

*Intuition for the P&L.* A delta-hedged short straddle earns the gap between the variance it sold and
the variance the bond delivers over the month. In 2010-07 to 2021-12, the premium sold was 222 bp of
notional at the median. The hedged book kept 5.4 bp of it before costs: the bond realised almost
exactly the vol that was sold.

## 2. Implications: results

Table from `eda_results.json` (`python -m knowledge.shared.eda run`). Each check is described below.

| check | link | result | key numbers |
|---|---|---|---|
| `options_open_interest` | who | **holds** | options OI (two nearest expiries) a median 39% of ZB futures OI, above 5% in every year 2010–2025; 45% of it within ±3% of the forward |
| `skew_by_correlation_regime` | pressure | undecided | the 25-delta risk reversal (call IV − put IV) is above 0 at 45% of scoring sessions outside `stock_bond_corr_positive` and 17% inside; mean −0.06 vol pts outside, −0.53 inside |
| `implied_above_trailing` | trace | undecided | $s > 0$ at 56% of 182 scoring sessions, mean 0.10 vol pts, median 0.27; daily 62%, mean 0.33 |
| `announcement_variance_share` | failure:announcement | undecided | FOMC, CPI and payroll days: 12.4% of sessions, 16.5% of variance (ratio 1.39); payroll days alone 1.84x a normal day, FOMC days 0.88x |
| `p7_1_always_on` | returns | **refuted** | −2.3 bp a cycle net 1x, $t$ −0.51, $p$ 0.70, n 138 (ledger 41) |
| `p7_2_timing_slope` | returns | **refuted** | slope < 0, $t$ −0.49, $p$ 0.69, n 137 (ledger 42) |
| `p7_3_timed_vs_always` | returns | **refuted** | 0.0 bp a cycle, $t$ 0.00, $p$ 0.50, n 126 (ledger 43) |
| `score_shape_and_costs` | returns | holds | 1x costs a median 3.6% of the premium (2x 7.3%); $s$ ACF under 0.14 at every lag 1–12; the timed book sells 47% of cycles |
| `power_at_prior` | returns | holds | at the prior: P7-1 0.996, P7-2 0.45, P7-3's own 0.156; with nothing planted 0.056, 0.104, 0.062 |
| `flight_to_quality_vol` | failure:rates_falling | undecided | the score before 2020-03-09 was at its 69th percentile, before 2023-03-10 at its 95th: the timed book sold into both |
| `selloff_vol` | failure:rates_rising | holds | $s$ −0.16 inside `rates_rising`, +0.14 outside; 2022 daily mean −0.14, below 0 on 48% of sessions |
| `hiking_cycle_vol` | failure:hiking_cycle | undecided | $s$ +0.29 inside (12 cycles), +0.09 outside |
| `equity_stress_co_move` | failure:vol_spike | holds | daily correlation of $s$ with the E-mini `vrp`: 0.64 inside `vol_spike`, 0.47 outside |
| `correlation_regime_premium` | failure:stock_bond_corr_positive | holds | entry implied vol 11.5 inside, 9.8 outside; realised 11.4 against 9.7; $s$ about the same |
| `refinancing_wave_vol` | failure:refinancing | holds (stand-in) | DGS10 > 100 bp below its two-year high: realised vol 10.3 against 9.8 outside; cycle $s$ −0.11 against +0.20 |

The rows in words:
- **Who: holds.** About 340,000 OZB contracts are open in the two nearest expiries at the median
  scoring session, against about 870,000 ZB futures. A standing book of Treasury options exists.
- **Pressure: undecided.** The skew is the other way round from the chain.
  - Puts are bid most of the time: the risk reversal is negative on 55% of sessions outside the
    regime.
  - Puts are bid more when bonds and stocks move together (83% negative inside, mean −0.53 points).
  - So holders fear a bond sell-off more than they pay for flight-to-quality upside. That fits the
    "puts when the two fall together" half of the chain, not the "calls when bonds hedge" half.
- **Trace: undecided, close to refuted.**
  - Averaged over the scoring sessions, its options priced 10.1 vol points against 10.0 realised over
    the month before (medians 9.9 and 9.3).
  - The spread is under a third of a vol point. On a 222 bp premium that is about 3% of what was
    sold, the same 2–3% the gross P&L kept.
  - Several years have it negative: 2015, 2019, 2020 and 2022.
- **Announcement days: undecided.** They carry more than their share of variance (16.5% of variance
  on 12.4% of sessions), but less than the 20–40% the plan expected.
  - Payroll days are the big ones (1.8x a normal day).
  - FOMC days are quieter than an average day (0.88x).
  - Per hold, announcement days carry a median 15% of the month's variance.

## 3. Standard panels

**P1 signal and input audit** (`data/panels.json`, P1).
- **Cycles and expiries.**
  - 183 cycles, every one with a straddle; no cycle lost its underlying from ranks 0-1 or a leg at
    entry.
  - The chain's expiries match CME's rule in 176 of 183 cycles. Six of the misses are holiday
    Fridays where the expiry moved to the Thursday (2010-12-23, 2011-04-21, 2015-12-24, 2016-03-24,
    2020-12-24, 2021-12-23).
  - The seventh, 2020-06-26, is a ZB chain gap: the futures chain has no 2020-06-30 session, so the
    rule check reads the wrong last business day. That hold steps over the day.
- **Missing values.**
  - 2 leg-days carried their last settle.
  - No settle below intrinsic in the selected legs; the zero OZBU5 C0110 on 2015-06-29 is not
    selected.
  - No theoretical-only rows near the money in any read.
- **Implied vol and strike.**
  - BAW failed on 38 leg-days in 7 cycles. All are late in a cycle with the leg deep in the money,
    where price ≈ intrinsic; the last vol is carried, and delta there is ±1 either way.
  - Strike distance from the forward at entry: median 11 bp, max 40 bp (strikes are 1 point apart).
  - In 46 of 183 cycles the strike ended more than 3% from the forward at exit, where the European
    delta of an American leg is least exact.
- **Rate.**
  - The parity discount was used at entry in every cycle and on 99.6% of hold sessions.
  - The implied rate sits a median 16 bp below DTB3 (mean −48 bp, 5th to 95th percentile about
    −170 to +60). This is American exercise and the 1/64 tick, as the verification notes said.
  - The rate moves a one-month ATM price by about $rT \approx 0.1\%$ here.
- **Score.** $s$ has a median of 0.27 and a minimum of −20.6 (the cycle scored 2020-03-27, when
  trailing realised vol was 33.5 points against 12.9 implied). One cycle has no score.

**P4 events, regimes and change over time.**
- **Event anchors** (`knowledge/shared/eda/events.yaml`), verified against ZB's daily moves:
  - 13 of 17 pass. Of the 4 that do not, 2015-08-11, 2018-02-05 and 2025-06-13 are equity or oil
    events where the bond moved under 2 sd. 2020-03-23 sits inside a 6.3 sd move but is not its
    local extreme.
  - The training crash legs are the cycles entered 2011-07-25, 2013-04-29 / 05-28 / 06-24 and
    2020-01-27 / 02-24.
- **By year.** The premium sold was smallest in 2018–2019 (about 162 bp a cycle) and largest in 2022
  (306 bp). $s$ was negative in 2015, 2019, 2020 and 2022.
- **Regimes.** Share of scoring sessions in each:
  - `zero_rates` 49%;
  - `stock_bond_corr_positive` 19%;
  - `rates_rising` 13%;
  - `rates_falling` 11%;
  - `hiking_cycle` 7%;
  - `vol_spike` 5%.

**P8 redundancy.**
- **Score levels.**
  - $s$ against the E-mini `vrp` (IDEA-079's score): correlation 0.53 (changes 0.52).
  - Against VIX: −0.31.
  - Against T10Y2Y (IDEA-045): 0.10.
  - Against the 63-session change in T10YIE (IDEA-063): 0.20.
  - Against the 63-session change in DGS10: 0.11.
  - All five together explain $R^2$ 0.31.
- **P&L, after P7-1, training months only** (`p7_detail.json`, `p8_after_p7_1`).
  - Net 1x P&L against IDEA-079's net 1x P&L over 138 paired months: Pearson 0.47, Spearman 0.22.
    Four months sit in both books' worst decile.
  - Crash legs side by side (OZB / E-mini, bp of notional):
    - 2011-08: −87 / −249;
    - 2013-06: −7 / −112;
    - 2020-03: −349 / −600.
  - The two sell vol together and lose together. An equal-bp blend earns +4.3 bp a month (Sharpe
    0.22, max drawdown −1,153 bp, skew −2.8).
- **Auction weeks.** A hold spends a mean 33% of its sessions in a week with a 10- or 30-year
  auction (IDEA-074), quartiles 26–43%.

## 4. Failure conditions

- **announcement** (proxy: the calendar). Payroll days carry 1.8x normal variance and FOMC days
  0.9x. Implied vol has to price about 15% of a month's variance in two or three days. Not enough
  to make the straddle a loser by itself.
- **rates_falling** (flight to quality). A trailing-vol score cannot see the jump:
  - before 2020-03-09 the score was at its 69th percentile and the timed book sold;
  - before 2011-08-08, 50th percentile;
  - before 2023-03-10 (outside training, vol only), 95th.
  - After each, realised vol rose to 19, 34 and 18 points.
- **rates_rising.** $s$ is lower inside (−0.16 against +0.14). Through 2022 the daily mean was −0.14,
  below 0 on 48% of sessions. The condition holds: in a sell-off the premium is not there.
- **hiking_cycle.** Only 12 cycles inside; $s$ +0.29 inside against +0.09 outside. Not a failure
  in this sample.
- **vol_spike.** The bond score co-moves with the equity score more in a spike (0.64 against
  0.47), and the P&Ls lose together (P8). The diversification fails when it is needed.
- **stock_bond_corr_positive.** Implied and realised vol are both higher inside, by about 1.8
  points, and $s$ is unchanged. Options are dearer there, but not rich.
- **refinancing** (stand-in, DGS10 > 100 bp below its two-year high; no MBS index is held).
  Realised vol is 0.5 points higher inside and the cycle score lower. Weak support, labelled a
  stand-in.

## 5. Spec choices

- **Library change.** OZB is now in `alpha_research/quant_data/options/parents.yaml`: American, on
  ZB, with a test.
  - The ES IV feature build now reads only ES parents (`parents_on("ES")`). Before this, OZB rows
    in the lake would have stopped that build on an unknown parent, or entered ES smiles.
  - `prepare_options` times expiry from each parent's own futures close (ZB 14:00 CT against ES
    15:00 CT); ES rows are unchanged.
- **Discount factor.** `surface.parity_forwards` fits European rows only and returns the forward,
  not the discount. So `straddles.py` fits the same regression ($C-P$ on $K$, slope $-D$) on the
  OZB expiry within 5% of the forward, with at least 5 pairs. A rate outside −1% to 10% falls back
  to DTB3. This is the plan's rate, implemented in the study.
- **Conflicts.** The sign-off's 9 settle conflicts keep the lake's resolved value: `prepare_options`
  would have dropped conflict rows, so the flag is cleared for OZB.
- **Open interest.** It publishes a day after the settle, so `options_open_interest` reads OI
  anchored on itself (`pit_anchor="open_interest"`). It is a description, not a signal.
- **One P&L value seen early.** While checking the plumbing on the first cycles, one training
  cycle's P&L printed: the hold 2010-09-27 to 10-21, gross +98 bp. It was the first cycle checked,
  before any look. It changed no definition, and the looks were run as declared.

## 6. Prior and power

- **The prior.** The always-on book earns 10% of the entry premium a cycle net of 1x costs: about
  22 bp on the 222 bp median premium. Timing has a correlation of 0.10.
- **Power at the prior** (500 draws, seed 20261208+80; real cycles, demeaned or shuffled):

| part | nothing planted | prior | high end |
|---|---|---|---|
| (a) P7-1, mean | 0.056 | **0.996** (10% of premium) | 1.000 (20%) |
| (b) P7-2, slope | 0.104 | **0.45** (ρ 0.10) | 0.952 (ρ 0.25) |
| (c) P7-3, timed minus scaled | 0.062 | 0.156 (ρ 0.10) | 0.476 (ρ 0.25) |

- **The rule.**
  - P7-1 runs on part (a): 0.996 ≥ 0.20.
  - P7-2 and P7-3 run on part (b), as the plan fixed: 0.45 ≥ 0.20.
  - Two readings matter here:
    - P7-3's own detection is only 0.156, so a null P7-3 says little by itself.
    - P7-2's test passes 10.4% of the time with nothing planted, against a nominal 5%; a $p$ near
      0.05 would have needed that discount.
  - Neither matters for the result: all three statistics came out at or below 0.
- *Intuition:* a +22 bp mean on cycles with a 52 bp standard deviation gives a $t$ of about 5 over
  138 cycles, so P7-1 could not miss the prior. A correlation of 0.10 gives a $t$ of about 1.2, so
  the timing looks see it less than half the time.

## 7. Predictive looks

Predictive looks: 3

All three declared looks were run once, on cycles ending 2010-07 to 2021-12. Each is one ledger row
in family `carry`, evidence `novel`:

| look | statistic | $t$ (NW, lag 1) | one-sided $p$ | n | ledger | BH-adjusted $p$ |
|---|---|---|---|---|---|---|
| P7-1 always-on, net 1x | mean −2.25 bp a cycle | −0.51 | 0.70 | 138 | 41 | 0.93 |
| P7-2 slope of $\Pi$ on $s$ | slope −0.90 bp per vol point | −0.49 | 0.69 | 137 | 42 | 0.93 |
| P7-3 timed − 0.47 × always-on | −0.002 bp a cycle | −0.00 | 0.50 | 126 | 43 | 0.93 |

**Gross, 1x and 2x, the halves and the tail** (`data/p7_detail.json`, bp of notional a cycle):

> The books in the table below are not brought to the same volatility; compare them by Sharpe only.

| book | n | mean | $t$ | Sharpe (ann.) | max drawdown | Calmar | skew | worst cycle | hit rate |
|---|---|---|---|---|---|---|---|---|---|
| always-on, gross | 138 | +5.4 | 1.24 | 0.36 | −664 | 0.10 | −2.2 | −342 (2020-02-24 entry) | 57% |
| always-on, net 1x | 138 | −2.3 | −0.51 | −0.15 | −1,142 | −0.02 | −2.2 | −349 | 50% |
| always-on, net 2x | 138 | −9.9 | −2.27 | −0.66 | −1,785 | −0.07 | −2.2 | −356 | 41% |
| timed, net 1x | 126 | −1.9 | −0.53 | −0.16 | −783 | −0.03 | −4.8 | −349 | 22% |

| half (always-on) | gross mean ($t$) | net 1x mean ($t$) | net 1x Sharpe | net 1x skew | net 1x max drawdown |
|---|---|---|---|---|---|
| in-sample 2010-07 to 2016-12, 78 cycles | +9.8 (1.72) | +1.9 (0.33) | 0.13 | −0.1 | −444 |
| out-of-sample 2017 to 2021, 60 cycles | −0.2 (−0.04) | −7.6 (−1.14) | −0.46 | −3.7 | −874 |

- **Crash legs** (net 1x, sum over the cycles whose hold touches each window, and in cycles of
  average gross carry):
  - US downgrade, entry 2011-07-25: −87 bp; gross −80 bp, 15 cycles of gross carry.
  - Taper tantrum, three cycles: −14 bp; gross +12. The 2013 sell-off was priced: entry implied
    vol rose 7.8 → 10.4 → 11.8 while trailing realised rose 7.3 → 9.4 → 10.2.
  - COVID, entries 2020-01-27 and 02-24: −332 bp; gross −317 bp, 58 cycles of gross carry. The
    worst single day lost 259 bp.
- **Beta control** (the plan's). The correlation of $\Pi$ with ZB's own return over the hold is
  −0.16: the hedge works, and the book is not a disguised bond position. Post hoc: regressing $\Pi$
  on that return leaves an intercept of +5.9 bp gross ($t$ 1.38) and −1.8 bp net 1x ($t$ −0.42).
- **Timing in the halves.** $s$ against $\Pi$ has correlation +0.08 in-sample and −0.13
  out-of-sample. By quintile of $s$, net 1x: +3.3, +3.4, −12.6, −18.0, +10.6 bp. There is no
  monotone pattern; the fourth quintile holds COVID.

*Intuition:* the book collects about 2.6% of the premium before costs and pays about 3.6% in costs.
One month in 2020 erased five years of the gross edge.

## 8. Conclusion

Recommendation: close
Reason: The delta-hedged one-month ATM OZB straddle kept +5.4 bp of notional a cycle before costs over 2010–2021 ($t$ 1.24), all of it before 2017, and −2.3 bp net of 1x costs ($t$ −0.51); one COVID cycle pair took 58 cycles of gross carry, and the timing score is refuted (P7-2 $t$ −0.49, P7-3 0.0). Its monthly P&L correlates 0.47 with the E-mini version (IDEA-079) and loses in the same crashes, so it neither earns nor diversifies.
Concluded: 2026-12-08
Lead decision: close (lead, 2026-12-08)

The researcher writes the first three lines: exactly one recommendation, a reason in one or two
sentences, and the date. The research lead writes the decision at the next shift (DX54), as
`Lead decision: <one of the four> (lead, YYYY-MM-DD)`.

**Close memo.** The owner asked whether there is an IV carry trade in the option chains we hold.
After the E-mini (IDEA-079), the 30-year bond gives the same answer more plainly: at the money,
Treasury implied vol is a fair forecast of the vol that follows.
- Averaged over 2010–2025 it priced 10.1 points against 10.0 realised over the month before.
- The hedged short straddle kept 2.6% of the premium before costs and lost money after them.

What the chain does show:
- A large standing book of Treasury options: options OI about 40% of futures OI.
- A put bid that is strongest when bonds and stocks move together. The premium, if there is one,
  sits in the downside wing, not at the strike this card sells.
- Payroll days as the bond's real event risk.

What would reopen it:
- **The put wing.** A delta-hedged short 25-delta OZB put, or a put spread, sells the side the
  holders pay up for. That is a new card in `carry`, with its own tail read: 2022 and 2023-03 are
  the test, both outside training.
- **Relative value.** ZB implied against ES implied vol, where the two scores correlate 0.53
  (P8): a spread card, not a carry card.

A screen of either still needs an options P&L model in the native engine. The tradable form is
TLT options, which the lake does not hold. This EDA's `straddles.py` is the research version:
settle to settle, delta at the settle, ticks for costs.
