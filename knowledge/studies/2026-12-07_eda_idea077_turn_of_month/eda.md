# EDA — IDEA-077 the turn of the month across the core ETFs

*2026-12-07, researcher event-flows, plan goal G73. Plan: `eda_plan.md` (committed and pushed before
any data run, 5545052). Checks: `checks.py` → `eda_results.json`; panels: `run_panels.py` →
`data/panels.json`, `eda_assets/`. Descriptive data to 2025-09-30; the power simulation reads
2006-2021 only; no P7 look was run in this EDA (§7); one was run on 2026-12-22 (ledger row 98).*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-077, reason in force: the gain of the look (t 1.82) is all from before 2011; from 2011 to 2021, at the same volatility, the book earns less than its baseline.

> Which day: `high_vol` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

## 1. Economic logic

Pension and benefit payers, funds meeting redemptions and companies paying coupons, dividends and
wages need cash on fixed dates at month-end. To have it, they sell securities before the settlement
deadline, whatever the price. Payroll deductions and plan contributions arrive at the turn and are
invested in its first days. Etula, Rinne, Suominen & Vaittinen (2020) find this cash cycle in
funding rates and in stock and bond yields, which rise just before month-end. The classic turn-of-month
return (Ariel 1987; Lakonishok & Smidt 1988; McConnell & Xu 2008) is the other half of it. The card
asks three things:
- whether equity ETFs return more over the last four sessions of a month and the first three of the
  next (the turn window, $T$) than over the four sessions before it (the pre-turn window, $P$);
- whether the chain behind it can be seen in free data;
- whether the effect survives the screen's next-open fill.

Han, Han & Tian (2025) report the classic window's effect gone after 2001, which is our whole sample.

What we could and could not see:
- The payer is a mix of institutions whose size no free source shows. The "who" link is read
  through the overnight funding rate (DFF).
- The contributions are not dated in any free history.
- SOFR is not in the lake, so the repo market's month-end spike, the sharpest trace, is out of reach.

## 2. Implications: results

| check | link | result | key numbers |
|---|---|---|---|
| `funding_rate_at_month_end` | who | undecided | DFF on the month's last four sessions minus its other sessions, outside `zero_rates`: +1.52 bp, $t$ 1.09 (201 turns); 2000-11 +0.61 ($t$ 0.28), 2012-21 +1.42 ($t$ 1.23), 2022-25.09 +3.89 ($t$ 1.25); inside `zero_rates` −1.27 bp (108 turns) |
| `turn_volume` | pressure | undecided | median equity ETF: volume in $T$ / other sessions 0.998 (47% of ETFs above 1); $P$ / other 0.95; $T$ by period 0.97, 1.02, 0.99 |
| `yields_rise_before_turn` | trace | undecided (right sign) | 10-year yield change per session over $P$ minus over $T$: +0.20 bp, $t$ 1.16 (308 turns): +0.03 bp a session in $P$, −0.18 bp in $T$; 2000-11 +0.31 ($t$ 1.10), 2012-21 −0.05 ($t$ −0.19), 2022-25.09 +0.52 ($t$ 1.11) |
| `vix_falls_at_turn` | trace | undecided | VIX log change per session, $T$ minus $P$: −0.05%, $t$ −0.19; 2000-11 −0.39% ($t$ −1.44), 2012-21 +0.17%, 2022-25.09 +0.42% |
| `p7_1_turn_open_to_open` | returns | not run (§7) | — |
| `p7_2_turn_close_to_close` | returns | not run (§7) | — |
| `p7_3_turn_window_alone` | returns | not run (§7) | — |
| `score_shape_and_costs` | returns | holds | +1 / 0 / −1 shares 33% / 48% / 19%; 24 position changes a year at 0.31 of a unit of notional each; prior gap 54.5 bp a year at the 8% target (145 bp at the high end); trading cost 37.6 bp a year at the flat 5 bp, 26.1 bp at the measured cost (median equity ETF 3.47 bp, 2000-2025), 26.1 bp at the measured cost with set 3's 2 bp floor |
| `power_at_prior` | returns | holds (as a check of the test; it shows the test is weak) | P7-1 detection 0.06 at $\delta = 0$, **0.185** at the prior 0.03, 0.685 at 0.08; P7-3 0.04 / 0.17 / 0.55; cost-aware book detection 0.065 (5 bp), 0.105 (measured) and 0.105 (measured, 2 bp floor) at the prior |
| `noise_to_gap` | failure:high_vol | holds | daily sd 2.2 times higher inside `high_vol` (270 against 121 bp); the prior gap is 1.5% of a daily sd inside, 3.3% outside; 19% of sessions |
| `bear_share_of_turns` | failure:equity_bear | undecided | 9.5% of $T$ sessions in `equity_bear` (base 9.7%); VIX falls more over $T$ than $P$ inside bear months (−0.30% a session) than outside (−0.03%), 26 turns |
| `zero_rates_funding` | failure:zero_rates | holds | 40% of training turns at zero rates; funding gap −1.27 bp inside against +1.52 outside; yield gap +0.14 bp ($t$ 0.45) inside against +0.24 ($t$ 1.12) outside |
| `settlement_and_era` | failure:post_2021 | holds | T+3 (212 turns): yield gap +0.21 bp ($t$ 0.95), VIX −0.19%; T+2 (80): −0.05 bp ($t$ −0.15); T+1 (16, from 2024-05-28): +1.36 bp ($t$ 3.08), VIX +2.4% ($t$ 1.8) |
| `contribution_timing_unobserved` | failure:pay_timing | not measurable | turn volume ratio 0.97 (2000-11) and 1.01 (2012-25.09), a rough bound only |
| `non_equity_classes` | failure:non_equity | holds | volume in $T$ / other: rates 1.11, credit 1.07, equity 1.00, commodity 0.99; $P$ / other 0.95 to 0.97 in every class |

**Intuition, one line each (DX85).**
- *Funding rate at month-end.* If payers scramble for cash on the last days of the month, the
  overnight rate should tick up then. It is 1.5 bp higher, against noise of the same size
  ($t$ 1.09), and only when rates are above zero.
- *Turn volume.* If cash-needers sell and contributors buy, the ETFs should trade more in the window.
  Equity ETFs trade the same (0.998). Bond ETFs trade 11% more, but the month-end 2-, 5- and
  7-year auctions and the bond-index month-end extension fall in the same days (§3, P8), so this is
  not proof of the cash cycle.
- *Yields before the turn.* Selling to raise cash should push the 10-year yield up in $P$ and let it
  fall back in $T$. It does, by 0.2 bp a session, which is inside its noise ($t$ 1.16).
- *VIX at the turn.* Inflows should calm the market. VIX moves the same in $T$ and $P$ ($t$ −0.19).
- *Power at the prior.* With the effect we expect, a test that flags at 5% flags it 18.5 times in
  100 runs. With no effect it flags 6 times. With the old, full-sample effect it would flag 68 times.

## 3. Standard panels

- **P1.**
  - 309 month turns from 2000-01 to 2025-09, 9 to 12 a year (2025 stops in September).
  - Months have 15 to 23 sessions, and the last session falls on the 26th to the 31st.
  - $T$ has seven sessions at every turn except the sample's first (3) and last (4); $P$ always has
    four.
  - The $+1$ state covers days 1-3 of the month (all of them), 37% of days 4-7 and 89% of days
    25-31. The $-1$ state covers 95% of days 22-24 and 32% of days 15-21.
  - No duplicate return rows. The audit's zero-return days (for example 21 for SPY, 483 for SHY)
    are ordinary flat sessions, not sentinels.
  - DFF, DGS10 and VIXCLS cover 2000-01-03 to 2025-09-29 (DGS10 misses 46 bond-market holidays, no
    gap longer than one session).
  - The score's ACF is the calendar's: lag 1 0.72, lag 5 −0.23, lag 21 0.75.
- **P4.**
  - The $+1$ and $-1$ shares are the same inside and outside every regime: `high_vol` 20% / 18%
    against a base of 19%; `equity_bear` 8.5% / 8.6% / 8.9%; `zero_rates` 35%; `post_2021` 18%. So
    the score carries no regime tilt.
  - Every owner event but two (Lehman, the first 2022 hike) has a turn within 14 days, as any
    monthly calendar would.
  - The equity turn volume ratio by year moves between 0.85 (2008) and 1.07 (2002, 2003, 2019) with
    no trend (`eda_assets/turn_volume_by_year.png`).
  - The average VIX and 10-year yield path by session from the turn is in
    `eda_assets/vix_yield_around_turn.png`.
- **P8 overlap (the lead's question).** Against the equity score's common value. $R^2$ of the score on
  all of these is 0.56, nearly all from IDEA-006's window: this card is IDEA-006's month-end
  calendar widened and given a pre-turn short side, not a new calendar. Figure:
  `eda_assets/p8_overlap.png`.

  | other card's calendar | correlation with the score | share of $+1$ sessions in it | share of $-1$ sessions in it | other sessions | reading |
  |---|---|---|---|---|---|
  | IDEA-006 month-end window (last 3 and first 2 sessions) | 0.68 | 71% (5 of $T$'s 7 sessions by construction) | 0% | 0% | — |
  | IDEA-075 announcement sessions | 0.01 | 9% | 5% | 18% | payroll on 4.9% of $T$ sessions, CPI on 0.1% of $T$ and 2.8% of $P$, FOMC on 4.1% / 2.5% / 2.8% |
  | IDEA-074 auction windows, any bucket | 0.13 | 96% | 85% | 89% | uninformative as a market-wide flag |
  | IDEA-074 auction windows, short buckets (SHY, IEI) | 0.20, 0.31 | 79%, 81% | 54%, 55% | — | the month-end 2- and 5-year auctions fall in $T$; this is the likely source of the rates ETFs' turn volume |
  | IDEA-076 expiration week | −0.32 | 0% | 33% | — | — |
  | IDEA-076 week after | −0.20 | 29% | 64% | — | this card's pre-turn window is mostly IDEA-076's week after, and both cards bet on weakness there |
- **Hold counts (DX38, counts only).** A seven-session book could hold only the 20 free equity ETFs.

  | class | trade freely | carry the 30-day hold |
  |---|---|---|
  | equity | 20 | 57 |
  | rates | 9 | 0 |
  | credit | 5 | 3 |
  | commodity | 10 | 0 |

## 4. Failure conditions

- `high_vol`: noise doubles (2.2 times), so the prior gap is half as visible inside; 19% of
  sessions.
- `equity_bear`: the thesis expects the turn to fail in bear markets. The one trace we can read
  points the other way, on 26 turns: VIX falls more over $T$ than $P$ in bear months (−0.30% a
  session).
- `zero_rates`: as the thesis says, the funding and yield gaps are both smaller at zero rates: −1.27
  bp against +1.52 bp, and +0.14 bp against +0.24 bp. This covers 40% of training turns, which
  dilutes any read.
- `post_2021` and settlement: under T+2 (2017-09 to 2024-05) the yield trace is gone (−0.05 bp). It
  reappears under T+1 (+1.36 bp, $t$ 3.08), but on 16 turns, a period too short to read. The
  practitioner tally's decay in the last decade matches the T+2 era.
- `pay_timing`: not measurable from free data.
- `non_equity`: bond ETFs trade more in the turn window (1.11 rates, 1.07 credit), equity and
  commodity ETFs do not. This is the class the cash-cycle paper finds yields move in, but the
  Treasury auction calendar overlaps it.

## 5. Spec choices

None proposed. If the card were reopened with a powered design, these would be the choices:
- the 20 free equity ETFs;
- the open-to-open label (the screen's fill);
- IDEA-006's month-end window as the baseline the turn window must beat;
- IDEA-076's week after as a control for the pre-turn window.

## 6. Prior and power

The card's written prior: a gap of 0.03 daily sd between $T$ and $P$ (3 bp a day above other days in
$T$, 1 bp below in $P$), IC about 0.011. Lead power was 0.316 at n_trials 14 (the table overstates
past 7 trials).

The EDA's own read uses this score's shape on the 45 equity ETFs live through 2006-2021 (3,994
dates). Whole dates were shuffled with a planted gap, 200 draws each:

| planted gap $\delta$ (daily sd) | P7-1 detection (median $t$) | P7-3 detection | cost-aware book, flat 5 bp (set 2, in force): detection / median net gap a year | measured costs: detection / median net gap a year | measured costs, 2 bp floor (set 3's cost, DX95): detection / median net gap a year |
|---|---|---|---|---|---|
| 0 | 0.06 (−0.06) | 0.04 | 0.015 / −40.7 bp | 0.02 / −28.9 bp | 0.02 / −29.9 bp |
| 0.03 (prior) | **0.185** (0.87) | 0.17 | 0.065 / +25.5 bp | 0.105 / +37.4 bp | 0.105 / +36.3 bp |
| 0.08 (high end) | 0.685 (2.04) | 0.55 | 0.39 / +111.4 bp | 0.435 / +123.2 bp | 0.435 / +122.2 bp |

*Intuition.*
- The book holds equity ETFs a third of the time and must beat the same average exposure held every
  day. It changes position 24 times a year, trading about 0.32 of a unit of notional each time.
- So the flat 5 bp costs about 38 bp a year, and the measured costs (median 2.8 bp over 2006-2021
  for these ETFs) about 26 bp a year. That is the $\delta = 0$ row, net of noise.
- The prior gap earns about 55 bp a year by arithmetic. Unlike IDEA-076, the score's gap at the
  prior covers its costs at both rules (+25 and +37 bp a year net).
- What fails is detection. With 200 draws, 0.185 carries a standard error of about 0.03, so it is
  within one standard error of the 0.20 line. It is still below the line the plan fixed before the
  data.
- Rule set 3's cost (DX95: each ETF's measured cost with a 2 bp floor) raises the book's detection
  from 0.065 to 0.105, still far from 0.20. The floor costs about 1 bp a year here, since few of
  these 45 liquid equity ETFs are measured below 2 bp. Set 3's no-trade band (25% of an equal slot)
  is not modelled; its effect on power comes from UP-29's power table. The cost rule is not what limits this card; the size of the effect
  after its documented decay is.

## 7. Predictive looks

Predictive looks: 1 (P7-1, run 2026-12-22, see the addendum below)

As of 2026-12-07 none of the three declared looks was run. The plan fixed the rule before any data: the looks run
only if `power_at_prior` shows P7-1 detecting the prior at least 0.20 of the time. It shows 0.185,
and the second design the plan declares, the turn window alone (P7-3), shows 0.17. The trace rows
the looks would rest on did not hold either:
- funding $t$ 1.09;
- yields $t$ 1.16;
- VIX $t$ −0.19;
- no extra equity volume.

A look at this power adds a row to the `flow_positioning` family, which IDEA-074 and IDEA-075 specs
are corrected against, for a read that misses the prior effect four times in five. The three looks
stay declared in the plan, unspent. If the lead wants them run, `run_looks.py P7-1` (and P7-2, P7-3)
records them.

*Post hoc notes (after the first data run, 2026-12-07; none changes a plan definition).*
1. FRED rows are moved back to the day observed by one calendar day, the exact inverse of the PIT
   lag in `quant_data/pit.py`. IDEA-076's helper steps back one business day, which put the
   calendar-daily DFF's Saturday, Sunday and Monday rows all on Friday and failed. VIXCLS and DGS10
   read the same either way.
2. Whether the trace survives the next-open fill (P7-1 against P7-2) was not answered with data,
   since no look ran. By construction the turn calendar is known years ahead, so the book can be
   open at the window's first open; the open-to-open label shifts one overnight in seven.
3. The measured cost in `score_shape_and_costs` is the median over 2000-2025 (3.47 bp), wider than
   G70's 2025 equity median (2.19 bp), because early years carry wider modelled spreads.
4. The third cost rule (measured cost with a 2 bp floor, rule set 3's cost, owner decision DX95 of
   17:00) was added after the first data run at the lead's request. The rerun reproduces every
   earlier number exactly (the cost rules do not touch the random draws) and adds that column.

*Addendum 2026-12-22 (G242, owner "按建议"; written after the paragraph above, which stands as it was).* **Its book numbers are corrected in the Correction below (a cost charged twice); P7-1 and the ledger row stand.** The pass-chance line that kept the looks unrun is abolished (DX165), so P7-1 was run once, on the training period, as `eda_plan.md` §4 wrote it (plan addendum of the same date, committed before any return was read): slope 0.000147, $t$ = 1.82 (Newey-West lag 1 rows), one-sided $p$ = 0.035, BH-adjusted 0.065, 5539 dates, 77 ETFs; signal-ledger row 98, a counted look (not a trial). P7-2 and P7-3 stay unrun, so the card has used one of its three looks. The same plan's cost-aware book (`power_at_prior` (b)) is drawn on the card's page as 探索里的示意组合，不是回测报告 (an illustration inside the exploration, not the card's backtest report): net of G70 measured cost it earns +47.5 bp a year against the same ETFs held at the same average exposure (NW $t$ 0.73; gross +127.9 bp, $t$ 1.97). The recorded verdict is not changed by this note; the lead kept the close on the corrected numbers (2026-12-22).

## 7a. Correction of 2026-12-22 (G242, found in the lead's review of PR #424)

The December text above and the addendum stand as written; this section records two coding errors and what they change. The saved December files are kept; the re-run is in `correction_2026-12-22/correction.json`, made by `scripts/g242_correct.py`.

**Error 1, the cost (the G242 illustration book).** A window was charged four one-way trades instead of two (an entry and an exit counted once from the row before and again from the row after). The cost is 40.3 bp a year, not 80.4. P7-1 itself (ledger row 98, slope 1.47e-04, $t$ 1.82) is not affected: it does not use the book.

| the illustration book (探索里的示意组合，不是回测报告) | addendum (cost twice) | corrected |
|---|---|---|
| cost a year | 80.4 bp | 40.3 bp |
| net gap to the same-exposure baseline a year | +47.5 bp ($t$ 0.73) | +87.6 bp ($t$ 1.35) |
| gross gap a year | +127.9 bp ($t$ 1.97) | +127.9 bp ($t$ 1.97) |
| years with a positive gap (of 23) | 11 | 11 |

**By half (a description after the fact, not a look, not counted).** 2000 to 2010: +209.9 bp a year ($t$ 2.39); 2011 to 2021: -37.1 bp a year ($t$ -0.39). These gaps compare two books of unequal volatility (3.57% a year against 2.12%), so part of them is only the larger risk. *Added 2026-12-24, from the same saved daily returns (`curve/daily_returns.csv.gz`), each book scaled to 10% volatility inside the window read:* over the whole period the window book earns 0.19% a year more than the baseline ($t$ 0.10), in 2000 to 2010 3.8% more ($t$ 1.39), in 2011 to 2021 3.2% less ($t$ -1.14). At equal risk there is no gain over the whole period, and neither half is clear of zero; the first half was better than the second. A fading effect is one of the card's own failure conditions (the settlement and era row, `settlement_and_era`), and the owner should see this next to the full-period +87.6 bp.

**Error 2, IDEA-076's calendar, in this card's P8.** The P8 rows "IDEA-076 expiration week" and "IDEA-076 week after" borrow IDEA-076's expiration calendar, which was wrong in 45 of 309 months (see IDEA-076 §7a). Re-run on the right calendar:

| P8 row | old | new |
|---|---|---|
| correlation of the score with IDEA-076 expiration week | -0.32 | -0.24 |
| correlation with IDEA-076 week after | -0.20 | -0.36 |
| share of $-1$ sessions in the expiration week | 33% | 21% |
| share of $+1$ sessions in the week after | 29% | 20% |
| share of $-1$ sessions in the week after | 64% | 75% |
| $R^2$ of the score on all calendars | 0.56 | 0.59 |

Status: `redundancy` (P8) is a panel, not an implication row, so no status changes. The reading "this card's pre-turn window is mostly IDEA-076's week after, and both cards bet on weakness there" stands, and is stronger (75% of the $-1$ sessions, not 64%).

## 8. Conclusion

Recommendation: close
Reason: No link of the chain holds on free data: the month-end funding rate is 1.5 bp higher ($t$ 1.09), equity ETFs trade no more in the turn window (0.998), the 10-year yield rises before the turn and falls in it by only 0.2 bp a session ($t$ 1.16), and VIX does not move ($t$ −0.19). At the card's decayed prior the P7-1 statistic detects the effect 18.5 times in 100 and the turn window alone 17, below the plan's 0.20 line, so no look was spent then (history: that line was abolished on 2026-12-21, DX165; the look was run on 2026-12-22, $t$ 1.82, below 2, section 7a); the score covers its costs at both the flat 5 bp and G70's measured costs, and at rule set 3's measured cost with a 2 bp floor, so it is the effect's size, not cost, that stops it.
Concluded: 2026-12-07
Lead decision: close (lead, 2026-12-07)

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

**Close memo.** IDEA-077 closes because the turn-of-month effect, after the decay the literature
documents, is too small to tell from noise with 264 training turns that every ETF shares. At the old
full-sample size (0.08 daily sd, about 10 bp a day) the same test would detect it 69 times in 100,
so the card does not fail on design but on the prior. The lead can read the prior higher and spend
the looks; this EDA does not recommend it, since no trace link supports a larger effect.

What would reopen it:
- **A sharper "who" trace.** SOFR or tri-party repo rates (free from the New York Fed from 2018, not
  in the lake) show the month-end cash squeeze directly. A spike that varies month to month would
  turn the calendar dummy into a measured pressure.
- **Daily ETF shares outstanding** (paid) to see month-end creations and redemptions.

The overlap with IDEA-006 (0.68) and IDEA-076 (the week after) means any reopening reads against
those two first.
