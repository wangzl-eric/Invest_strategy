# EDA plan — IDEA-074 Treasury auction supply pays the liquidity provider

*Written 2026-12-07 (researcher event-flows, plan goal G62). Committed and pushed **before** any data
run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post
hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*

*Inputs.* (1) Treasury auction results, lake `official/auctions/us_treasury/native` (Fiscal Data
`auctions_query`, owner sign-off WARN 2026-11-04, exception VA-008; SOMA and the bidder breakdown only
from 2008-04-07). (2) ETF daily total returns, lake yfinance `etf_bars`: SHY, IEI, IEF, TLT, TIP (IEI
from 2007-01, TIP from 2003-12, the rest from 2002-07). (3) FRED constant-maturity yields `DGS2`,
`DGS5`, `DGS10`, `DGS30` (PIT). (4) The macro release calendar, lake `official/events/us_macro`
(FOMC, CPI, payrolls), for redundancy only. (5) Regime states from `alpha_research/signals/regimes.py`.

*What was already seen before this plan:* the auction calendar's dates and tenors, to count the
breadth on the card (1,322 auctions to 2021-12-31, 1,165 ETF-weeks) and the announcement lead (median
4 business days). No ETF return, no yield and no auction result (yield, bidders) has been read.

**Fixed definitions (used by every row below).**

- *Buckets.* SHY ← 2Y and 3Y notes; IEI ← 5Y and 7Y; IEF ← 10Y; TLT ← 20Y and 30Y bonds; TIP ← all
  TIPS. Coupon auctions only (no bills, no FRNs, no cash-management bills), offering above $100mn
  (drops the small contingency-test reopenings), from each ETF's first trading day. Originals and
  reopenings both count. ZROZ is left out (same events as TLT).
- *Sessions.* The trading days of the ETF panel. An auction on a day the panel lacks is moved to the
  next session.
- *Availability.* An auction is known at the close of its announcement date (the lake stamps the
  announcement at 16:00 ET, the ETF close).
- *Cycle score.* For ETF $i$ and session $t$, with $A$ the session index of an auction of $i$'s bucket:
  $s_{i,t} = -1$ if $A-5 \le t \le A-1$ and the auction was announced on or before $t$ (so the next
  return $r_{i,t+1}$ is one of the last five sessions up to and including the auction day);
  $s_{i,t} = +1$ if $A \le t \le A+4$ (the next return is one of the five sessions after the auction
  day); 0 otherwise. Several auctions add; the sum is clipped to $[-1, 1]$.
- *Vol-scaled return.* $\tilde r_{i,t+1} = r_{i,t+1}\,\dfrac{0.08/\sqrt{252}}{\hat\sigma_{i,t}}$, with
  $\hat\sigma_{i,t}$ the standard deviation of the 63 daily total returns up to and including $t$ (an
  8% annual vol target, known at $t$).
- *Level-neutral return.* $\tilde r^{\,LN}_{i,t+1} = \tilde r_{i,t+1} - \frac{1}{n-1}\sum_{j\ne i}\tilde r_{j,t+1}$
  over the other Treasury ETFs live that day (the common rate move removed; long-only it is a rotation
  among the five).
- *Prior effect, for the power row.* $\mu/\sigma = 0.04$ per session in each window (card prior).

## 1. Economic chain

- **Who:** the Treasury sells a fixed amount on a fixed date whatever the price (the forced,
  price-insensitive seller). Primary dealers must bid and carry what end investors do not take at
  once; they are paid. End investors who want the new issue on the day, and the Treasury through a
  higher clearing yield, pay.
- **Pressure:** a large, regular supply of duration lands on dealer balance sheets at every auction:
  each bucket sees a fixed cycle of auctions, and dealers take a material share of each.
- **Trace:** the bucket cheapens into the auction and the auction clears at a yield above the
  market's the day before; the ETF of that bucket carries the auctioned maturity's yield moves
  (otherwise the concession cannot reach it).
- **Returns:** the bucket's ETF returns less in the five sessions up to and including its auction than
  in the five sessions after it; read within each ETF (its drift removed), and against the other
  Treasury ETFs (the common rate move removed).

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `dealers_carry_the_supply` | who | Primary dealers take a material share of each auction, so they carry inventory between auction and end investor | Primary-dealer accepted ÷ competitive accepted, per auction, 2008-04 to 2025-09; median by bucket and by year | median share 20% to 60%, falling over time (Fleming et al. 2026) | median share below 10% in every bucket (dealers carry too little to need a concession) | descriptive |
| `supply_is_large_and_regular` | pressure | Each bucket faces a steady cycle of auctions with large size | Per bucket and year: number of auctions, median offering, offering in 10-year-equivalent dollars (offering × tenor ÷ 10); gaps between auctions in sessions | each bucket has 8 or more auctions a year in 2009–2021 (TIP 5 or more); median gap 25 sessions or less (TIP 60 or less) | a bucket with fewer than 4 auctions a year in most training years | descriptive |
| `auction_clears_cheap` | trace | The auction clears at a yield above the market's the day before (the concession is paid at the auction) | Nominal auctions with a matching CMT series (2Y → `DGS2`, 5Y → `DGS5`, 10Y → `DGS10`, 30Y → `DGS30`; 3Y, 7Y, 20Y and TIPS left out): high yield minus the CMT yield of the previous business day, bp; mean with NW $t$ (lag 5) by tenor, 2002-07 to 2025-09, and by period (to 2014, 2015 on). Reads the auction's own price, not an ETF return | mean +0.5 to +3 bp, $t \ge 2$ in at least two tenors | mean below 0 in every tenor, or $\lvert t \rvert < 1$ in all four | descriptive |
| `etf_carries_the_auctioned_yield` | trace | Each ETF moves with the yield of the maturity auctioned into it, so a concession there reaches the ETF | Daily regression (HAC, lag 5) of each ETF's total return on the daily change of its CMT yield (SHY `DGS2`, IEI `DGS5`, IEF `DGS10`, TLT `DGS30`; TIP on `DGS10`, read as a check), 2003 to 2025-09: slope (≈ −duration) and $R^2$ | $R^2$ above 0.6 for SHY, IEI, IEF, TLT | $R^2$ below 0.3 for any of the four nominal ETFs | descriptive |
| `p7_1_within_etf_timing` | returns | The cycle score times each ETF's next-session return within the ETF | P7-1 (§4) | slope > 0, IC about 0.03 | slope ≤ 0 | predictive |
| `p7_2_level_neutral_timing` | returns | The same, with the common rate move removed | P7-2 (§4) | slope > 0, $t$ above P7-1's | slope ≤ 0 | predictive |
| `p7_3_non_dealer_era` | failure:dealer_share | The level-neutral read in 2015–2021, when funds buy more at auction | P7-3 (§4) | slope > 0, smaller than P7-2's | — (a smaller or zero slope here is the failure condition, not a refutation of the chain) | predictive |
| `score_shape_and_costs` | returns | The score is tradable: both states are common, switches are few enough for costs | Share of sessions at −1, 0, +1 per ETF (2003 to 2025-09); switches a year; round-trip cost of the switches at 1 bp a side against the prior effect (0.04 σ a session over ten sessions a cycle, in bp per ETF) | −1 and +1 shares each 10% to 45%; cost under a third of the prior effect per cycle | cost per cycle above the prior effect in every ETF | descriptive |
| `power_at_prior` | returns | The P7 reads can detect the prior effect | Synthetic: the real score; ETF returns are whole real dates of the training period drawn at random (the cross-ETF correlation kept, the link to the score broken), plus a planted $\mu = 0.04\,\hat\sigma$ in each window (sign of the score); 200 draws; detection rate of P7-1's and P7-2's statistics at one-sided $p \le 0.05$; the same 200 draws without the plant give the null band | detection 0.5 or more for P7-2 | detection below 0.2 for both (the looks are spent on a test that cannot see the prior) | descriptive |
| `dealer_share_falls` | failure:dealer_share | Funds buy more at auction over time, so the dealer share falls | The yearly median dealer share from `dealers_carry_the_supply`, slope per year (HAC) and 2008–2014 against 2015–2025 | falls by 10 points or more between the two periods | — (descriptive; it sizes the failure condition) | descriptive |
| `qe_share_of_windows` | failure:qe_expanding | Fed purchases absorb supply in part of the sample | Share of score-nonzero sessions inside `qe_expanding`, per ETF, training period | 20% to 50% | — (descriptive; it says how much of P7-1/P7-2 sits in the failure state) | descriptive |
| `noise_to_concession` | failure:high_vol | Rate news swamps the concession when vol is high | Each ETF's daily return sd inside and outside `high_vol`; the prior effect (bp) as a share of one daily sd inside and outside | sd 1.5 to 2.5 times higher inside `high_vol` | — (descriptive) | descriptive |
| `front_end_pinned` | failure:zero_rates | At the zero lower bound the short buckets barely move | SHY's and IEI's daily return sd inside against outside `zero_rates`; share of SHY auctions inside it | SHY sd inside under half the sd outside | — (descriptive) | descriptive |
| `dilution_bound` | failure:dilution | The ETF holds the whole bucket, the concession sits in the on-the-run issue | Not measurable from daily ETF closes; the check reports the $R^2$ of `etf_carries_the_auctioned_yield` as the upper bound on how much of an on-the-run yield move reaches the ETF | — | — (descriptive) | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who,
pressure and both trace rows hold and P7-1 or P7-2 has slope > 0 with one-sided $p \le 0.05$;
**not supported** if `auction_clears_cheap` is refuted and P7-2's slope is ≤ 0; otherwise
**inconclusive at this power**, read with `power_at_prior`. The recommendation (spec, conditioner,
narrow or close) follows in `eda.md` §8; the lead decides. This EDA writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, duplicates and sentinels of the five ETFs'
  returns and the four yields; the auction calendar's own audit (unique auctions, announcement ≤
  auction ≤ issue, offering > 0, bucket counts per year); the score's distribution per ETF, its ACF
  and the calendar (weekday, day of month) on which −1 and +1 fall.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first) with the auctions inside each event window counted; the score-nonzero share by regime
  (`qe_expanding`, `high_vol`, `zero_rates`, `rates_rising`, `post_2021`); auctions and offering per
  year (supply growth); the dealer share over time.
- **P8 redundancy** — required: `redundancy_ts` of each ETF's cycle score against a month-end flag
  (last 3 and first 2 sessions of each month: the IDEA-006 / turn-of-month window), FOMC, CPI and
  payroll release days (the lake macro calendar, as indicators for the next session), and Monday; the
  share of −1 and +1 sessions that are also macro-release sessions.
- **P2 linear relation (beta ± NW SE)** — used: `etf_carries_the_auctioned_yield` (each ETF on its
  CMT yield change).
- **P3 tails (exceedance correlation, tail beta)** — not used: the card is about a small mean shift
  inside a calendar window, not about co-movement in the tails.
- **P5 multi-asset rotation** — not used as a panel: the card is a time-series timing card read within
  each ETF; the level-neutral rotation among the five is P7-2.
- **P6 futures curve** — not used: no futures in this card.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `flow_positioning` (evidence `novel`), run through
`knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
`scope="time_series"`, `pooling="pooled_within"` (fixed effects per ETF, Driscoll-Kraay $t$), horizon
1 session, on the five ETFs SHY, IEI, IEF, TLT, TIP. Each is run once.

- P7-1: does the cycle score predict each Treasury ETF's next-session vol-scaled total return within the ETF (cycle score as defined above; returns $\tilde r$), horizon 1 sessions, time_series
- P7-2: does the cycle score predict each Treasury ETF's next-session level-neutral vol-scaled return (returns $\tilde r^{\,LN}$, the mean of the other Treasury ETFs removed), horizon 1 sessions, time_series
- P7-3: does P7-2 hold in the non-dealer era alone (score and returns from 2015-01-02 to 2021-12-31), horizon 1 sessions, time_series
