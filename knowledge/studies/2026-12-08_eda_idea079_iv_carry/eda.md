# EDA — IDEA-079 implied-vol carry on E-mini S&P options

*2026-12-08, researcher event-flows, plan goal G76, on the owner's ask "看看有没有 IV carry trade". Plan:
`eda_plan.md` (committed and pushed before any data run, 28c016f). Straddles: `straddles.py` →
`data/straddles.csv` (183 months, 2010-07 to 2025-09); checks: `checks.py` → `eda_results.json`;
panels: `run_panels.py` → `data/panels.json`; looks: `run_looks.py` → `p7_looks.json`,
`data/p7_detail.json`; figures in `eda_assets/`. Descriptive rows read to 2025-09-30; the P&L is read
only by the power check (link to the score broken) and by the three looks, on training months to
2021-12-31.*

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the gap between high-volatility and other sessions is smaller, with the same sign. (Line added 2026-12-24.)

> **Note, 2026-12-23 (G280).** The recorded trailing-volatility column this study reads is wrong on many dates (known data
> issue IV-KI-1). The timing score (P7-2, P7-3) uses it; the recorded looks stay as they are, and they were against the idea.

**The answer in one paragraph.** On E-mini S&P options from 2010-07 to 2021-12, selling a one-month
at-the-money straddle every month and hedging its delta daily earned **+17.8 bp of notional a month
before costs** ($t$ 1.87). After costs of 1 tick per option and half a tick per future, that falls to
**+10.9 bp** ($t$ 1.15, $p$ 0.13), and at double costs to +3.9 bp. By halves it
reads +17.7 bp net ($t$ 1.84) in 2010–2016 and +0.2 bp a month in 2017–2021, and most of that gap is one
month, not a premium that faded (corrected 2026-12-24): March 2020 alone lost 600 bp, **55 months of
average carry**. February 2018 lost 273 bp. The book moves with the S&P (correlation 0.59): read
against the ES future's own return over each month (post hoc), its alpha is −0.4 bp a month gross
($t$ −0.04). The timing score, implied minus trailing realised vol, points the wrong way: the richest
fifth of months earned −2.9 bp, the cheapest fifth +35.7 bp. So in this sample the "IV carry" is
mostly equity beta carried through the spot-vol link, with a worse tail than the beta itself, and
timing it by richness loses.

## 1. Economic logic

- **Who:** natural buyers of index protection (pension plans, insurers, structured-product desks,
  funds with drawdown limits) hold more puts than calls; dealers who sell protection carry the
  inventory.
- **Pressure:** they pay up for the downside: out-of-the-money puts trade at higher implied vols than
  calls, and implied vol sits above the vol the index has just realised.
- **Trace:** implied above trailing realised vol on most sessions; the implied-vol curve slopes up in
  calm markets and inverts in stress.
- **Returns:** a delta-hedged short straddle earns after costs (P7-1), more when implied is rich
  against realised at entry (P7-2), and the timed book beats the always-on book at the same exposure
  (P7-3).

## 2. Implications: results

| check | link | result | key numbers |
|---|---|---|---|
| `put_call_open_interest` | who | **holds** | puts / calls open interest (ES and EW parents, each scoring session): median 1.9; out-of-the-money puts below 0.95 F over calls above 1.05 F: 4.0; above 1.2 in all 16 years |
| `put_skew_bid` | pressure | **holds** | 30-day 25-delta risk reversal below 0 on 100% of 3,851 sessions; mean −5.4 vol points (−10.0 in 2020) |
| `implied_above_trailing` | trace | undecided | 30-day ATM implied above trailing 21-session realised vol on 67% of sessions, mean +0.9 vol points (median +1.6), below the plan's 2-to-5 line; negative in 2018, 2019, 2020, 2022, 2025 |
| `curve_shape` | trace | **holds** | 90-day minus 30-day ATM vol below 0 on 16.5% of sessions; 61% of inverted sessions are in `vol_spike` or `high_vol` |
| `p7_1_always_on` (P7) | returns | undecided | mean +10.9 bp of notional a month net of 1x costs, NW $t$ 1.15, one-sided $p$ 0.125, 138 months (ledger 38) |
| `p7_2_timing_slope` (P7) | returns | **refuted** | slope −2.4 bp a month per vol point of score, $t$ −1.29, 137 months (ledger 39) |
| `p7_3_timed_vs_always` (P7) | returns | **refuted** | timed minus 0.44 × always-on: −7.7 bp a month, $t$ −1.45, 126 months (ledger 40) |
| `score_shape_and_costs` | returns | **holds** | 1x costs a median 1.9% of the premium sold (5.4 bp of notional a month; 2x: 3.7%); score mean +1.0, sd 5.9 vol points, monthly ACF within ±0.09; the timed book sells 39% of months |
| `power_at_prior` | returns | **holds** | detection at the prior: P7-1 1.00, P7-2 0.39, P7-3 0.20 (500 draws each) |
| `vol_spike_and_crash_legs` | failure:vol_spike | undecided | before 2018-02-05 the score sat at its median (timed book out); before March 2020 it was at its 99th percentile (12.7 vol points, timed book sold into the crash) |
| `high_vol_premium` | failure:high_vol | **holds** | trailing premium −1.6 vol points inside `high_vol`, +1.2 outside, in every period |
| `bear_share` | failure:equity_bear | undecided | 1.6% of months start in `equity_bear` (below the 5% line); premium −7.9 vol points inside |
| `crowding_era` | failure:post_2021 | **holds** | trailing premium 1.6 vol points in 2010–2016, 0.5 in 2017–2021, 0.1 in 2022–2025-09, at the same entry IV (15.3, 15.1, 16.3) |
| `iv_curve_inversion` | failure:curve | undecided | 36 months (19.7%) start with the curve inverted, above the 15% line |

**Intuition, one line each (DX85).**
- Put/call 1.9: for every index call open there are almost two puts; far out of the money, four. The
  buyers of protection are there.
- Risk reversal −5.4: a 25-delta put costs about 5 vol points more than the matching call every
  single day. That is the protection bid in price.
- Implied above trailing realised by 0.9 points: at the money, the premium over the vol just realised
  is small, under a tenth of a 15-point vol level. Most of the well-known "VIX minus realised" gap
  sits in the wings (the skew), not at the strike this card sells.
- +17.8 bp gross a month: the straddle collects about 340 bp of notional in premium (about 77 index
  points at the training average of 2,290). The seller keeps about 5% of it before costs and 3%
  after.
- 55 months of carry: March 2020's loss equals four and a half years of the average month. One
  crash every decade erases the decade.
- Beta 0.145, alpha −0.4 bp: the book behaves like holding 0.145 of the S&P (when the market
  rises, vol falls and the short straddle gains). The ES future returned 125 bp a month over these
  holds, and 0.145 of that, 18 bp, is the whole premium.

## 3. Standard panels

**P1 audit.** 183 of 183 months have a straddle; the entry forward is the future's settle in every
month (no parity forward needed). The strike sits a median 5 bp (at most 20 bp) from the forward.
Nine months have a session with a missing leg settle (10 days in all, carried forward); 26 sessions
in all failed the implied-vol inversion (carried forward). Entry is 24 to 30 days before expiry
(median 29), held 17 to 22 sessions (median 20). The IV features cover 3,851 sessions from
2010-06-07 to 2025-09-30, 20 with no `vrp` (the first 21 sessions); the first month (2010-07) has no
score.

**P4 events and regimes.** Twelve of the owner's 17 anchors from 2010 on verify on the ES future's
returns (a move of 2 sd or more nearby, or a level extreme for a start or end anchor). Five do not
move ES that much: the taper tantrum (0.8 sd), the CNY devaluation (1.2), the UK LDI crisis (1.9),
SVB (1.8) and Israel-Iran (1.1); they are bond, currency or regional events.
Every event falls inside one month's hold (for example volmageddon in 2018-02, the COVID bottom in
2020-03). The scoring session sits in `vol_spike` in 7% of months, `high_vol` 14%, `equity_bear`
2%, `post_2021` 31%. ATM implied vol at the scoring session, mean by year: 21.8 (2010), 12.0
(2014), 8.4 (2017, the low), 25.5 (2020), 22.9 (2022), 15.2 (2025).

**P8 redundancy** (monthly, at the scoring session, 182 months):

| series | corr (level) | corr (change) |
|---|---|---|
| VIX level | −0.26 | −0.11 |
| VIX / VIX3M (IDEA-047) | −0.13 | +0.20 |
| log VIX / 252-day median (IDEA-052) | −0.35 | −0.03 |
| 2s10s (IDEA-045's conditioner) | +0.19 | −0.02 |
| 25-delta risk reversal | +0.15 | −0.06 |
| IV term slope | +0.13 | −0.26 |

All six explain 23% of the score. It is not a re-labelled VIX: high implied-over-realised comes in
calm months, after realised vol has fallen. Each one-month hold spends 24% of its sessions in
IDEA-076's expiration weeks and 29% in IDEA-077's turn window. A monthly hold overlaps both by
construction; neither card had an option P&L.

## 4. Failure conditions

- **Vol shock (`vol_spike`).** The two crash months are the book's two worst training months: −273
  bp (February 2018) and −600 bp (March 2020) net. A trailing-vol score could not see either. Before
  March 2020 it was at its 99th percentile, so the timed book sold into the crash.
- **High vol (`high_vol`).** The trailing premium is negative inside high vol (−1.6 points) in every
  period, as Cheng (2019) found for VIX futures. Selling more when vol is high is not paid.
- **Bear market (`equity_bear`).** Too few months (3) start in a bear market to read apart.
- **Crowding (`post_2021`).** The trailing premium fell from 1.6 to 0.5 to 0.1 vol points across
  the three periods at the same entry vol. The book's net carry went from +17.7 bp (2010–2016) to
  +0.2 bp (2017–2021); most of that fall is March 2020, not crowding.
- **Inverted IV curve.** 20 of the 138 training months start inverted. Their net P&L is mixed,
  −600 to +179 bp; not read as a look.

## 5. Spec choices

None proposed (recommendation close, §8). If the lead reopens the carry, these would be the
choices:
- always-on, not timed;
- read against a same-beta ES hold (0.145 of notional), not cash;
- the 2x cost line as the gate.

## 6. Prior and power

Prior (card): the always-on book keeps 15% of the premium a month; the timing score correlates 0.10
with the month's P&L. The lead's table had no options universe, so the EDA's planted check, on the
real P&L of the 138 training months (500 draws), gives:

| planted | P7-1 always-on | P7-2 timing slope | P7-3 timed vs always-on |
|---|---|---|---|
| nothing | 0.08 | 0.05 | 0.05 |
| prior (15% of premium; correlation 0.10) | **1.00** | **0.39** | 0.20 |
| high (30% of premium; correlation 0.25) | 1.00 | 0.95 | 0.51 |

*Intuition.*
- Each look clears the plan's 0.20 line at the prior, so all three were run.
- The P7-1 null rate is 0.08, not 0.05: resampling a series this skewed (−2.1) over-rejects slightly.
  It is noted and not corrected.
- The realised always-on carry, +10.9 bp a month net, is about 3% of the premium, not 15%. The card's
  prior was too high, and P7-1's detection at the realised size is far below 1.00.

## 7. Predictive looks

Predictive looks: 3

All three declared looks were run once, on 2010-07 to 2021-12. Each is one ledger row in family
`carry` (rows 38, 39, 40); the family now has 4 rows. P7-1 and P7-3 ran through `run_look` with a
mean as the statistic, as the plan declared.

> The books in the table below are not brought to the same volatility; compare them by Sharpe only.

| book (training months) | mean bp/month | NW $t$ | Sharpe (annual) | max drawdown bp | Calmar | skew | worst month | 2018-02 | 2020-03 |
|---|---|---|---|---|---|---|---|---|---|
| always-on, gross | +17.8 | 1.87 | 0.59 | −1,376 | 0.16 | −2.1 | −595 (2020-03) | −268 | −595 |
| always-on, net 1x | **+10.9** | **1.15** | 0.36 | −1,506 | 0.09 | −2.1 | −600 | −273 | −600 |
| always-on, net 2x | +3.9 | 0.42 | 0.13 | −1,650 | 0.03 | −2.1 | −604 | −278 | −604 |
| timed, net 1x (from 2011-07) | −5.4 | −0.67 | −0.23 | −1,319 | −0.05 | −3.6 | −600 | 0 (out) | −600 |
| timed − 0.44 × always-on, net 1x | **−7.7** | **−1.45** | −0.49 | −1,223 | — | −2.0 | −338 | | |

In-sample next to out-of-sample (the same fixed rules, read on the two halves of training):

| | 2010-07 to 2016-12 | 2017-01 to 2021-12 |
|---|---|---|
| always-on net 1x: mean / $t$ / Sharpe / max drawdown | +17.7 / 1.84 / 0.72 / −340 | +0.2 / 0.01 / 0.01 / −1,506 |
| always-on net 2x: mean / $t$ | +9.1 / 0.95 | −4.3 / −0.24 |
| timed minus scaled always-on: mean / $t$ | −8.7 / −1.64 | −6.7 / −0.69 |
| P7-2 correlation of score with P&L (Pearson / Spearman) | −0.04 / +0.01 | −0.20 / +0.01 |

P7-2 by fifths of the score (net 1x, bp a month, about 27 months each):

| fifth of score | lowest | 2 | 3 | 4 | highest |
|---|---|---|---|---|---|
| mean | **+35.7** | +14.9 | +1.9 | +1.0 | **−2.9** |
| worst month | −142 | −143 | −273 | −289 | −600 |

*Intuition.*
- The carry exists before costs but is small (about 3% of the premium net) and it cannot be told from luck.
  The second half shows almost nothing because of March 2020; without that month it was positive on average too.
- Its tail is the trade: skew −2.1, a 15% drawdown of notional, a Calmar of 0.09.
- Timing by richness is backwards. High implied-over-realised comes when realised vol has dropped
  in a calm market, and that is where the crash months were sold. Low or negative scores come right
  after realised vol has jumped above implied, and those months earned most. The Spearman
  correlation is about zero, so the negative Pearson slope comes from the tail months.

*Post hoc notes (after the first data run, 2026-12-08; none changes a plan definition).*
1. While testing `straddles.py` before the looks, the P&L of three training months was printed:
   2011-01, 2015-03 and 2020-03. No score was paired with them.
2. **Beta to the S&P.** The plan asked for the correlation with the ES return over each hold (0.59).
   A regression on it, added after the looks, gives:

   | | alpha bp/month | alpha $t$ | beta per bp of ES | $R^2$ |
   |---|---|---|---|---|
   | gross | −0.4 | −0.04 | 0.145 | 0.35 |
   | net 1x | −7.3 | −0.76 | 0.145 | 0.35 |
   | net 2x | −14.2 | −1.50 | 0.145 | 0.35 |

   Against a same-beta hold of the future (owner: judge against an exposure- and beta-matched
   baseline), the short straddle adds nothing before costs and loses after. In March 2020 the
   same-beta hold lost about 212 bp (0.145 × −1,465); the straddle lost 600.
3. The reversed timing (sell right after realised vol rises above implied) is visible in the
   training fifths above. That is a data-mined observation, not a tested one: any card on it would be
   new, counted in `carry`, and could only be confirmed after 2021.

## 8. Conclusion

Recommendation: close
Reason: The one-month at-the-money E-mini straddle, sold every month and delta-hedged, earns +10.9 bp of notional a month net of 1x costs over 2010–2021 ($t$ 1.15), which cannot be told from luck (the second half's near zero is mostly March 2020), and it is equity beta (post hoc alpha after the ES return −0.4 bp gross) with a worse tail (March 2020 = 55 months of carry). The timing score is refuted twice (slope $t$ −1.29; timed minus scaled always-on −7.7 bp, $t$ −1.45), so no engine build for an options P&L model is justified by this card.
Concluded: 2026-12-08
Lead decision: close (lead, 2026-12-08)

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

**Close memo.** The owner asked whether there is an IV carry trade in the option chains we hold. In
the form the literature measures, a delta-hedged at-the-money S&P straddle, the answer from
2010–2021 is: a small one before costs, one that a single crash month wiped out in the second half, and none at all
once the S&P's own return is taken out.

What the chain shows:
- The protection bid is real: puts outnumber calls about two to one, and the skew is negative every
  day.
- At the money the premium over trailing realised vol is under one vol point. The rich part of index
  options is the downside wing, which this card does not sell.

What would reopen it:
- **The wing, not the strike.** Selling the 25-delta put (or a put spread), delta-hedged, is where the
  risk-reversal premium sits. That is a new card in `carry`, with its own tail read.
- **Form (c), ES against ZB implied vol,** once the owner signs off DATA-4 (OZB). Rates vol has its
  own payers, the hedgers of mortgage convexity, and IDEA-045's conditioner.
- **The reversed timing** (§7 post hoc 3), only as a new counted card confirmed after 2021.

A screen of any of them still needs an options P&L model in the native engine. This EDA's
`straddles.py` is the research version: settle to settle, delta at the settle, ticks for costs.
