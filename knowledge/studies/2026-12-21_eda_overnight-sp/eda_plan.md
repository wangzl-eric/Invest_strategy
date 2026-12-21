# EDA plan — IDEA-113 hold the S&P 500 only overnight (G231)

*Written 2026-12-21 by researcher session rf-team-g160-bond-state, before any data run (DX42). Anything added
after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive rows read to the exploratory cutoff 2025-09-30. A P7 look reads the training period
only, to 2021-12-31 (DX52). The final run's unseen window is 2025-10 onward (SPY is live).*

## 0. Known before any run, disclosed

- **The overnight and day split of the S&P over 2010 to 2021 has been read here already.**
  - The best-book EDA (`knowledge/studies/2026-12-15_eda_best-book/eda.md`, P1 and §9) reported that ES earned
    9.7% a year overnight and 4.6% in the day session from 2010 to 2021, and that the overnight part is about 36%
    of ES's daily variance.
  - The flow-features exploration (`knowledge/studies/2026-12-15_flow_features_exploration/`) used ES's overnight
    and day returns as inputs to a trend score over the same years.
  - So **any look on 2010 to 2021 is not fresh evidence.** It is recorded (P7-2) and cannot carry the
    recommendation alone.
- **SPY's opens before 2010 have not been read here** for any question. They are the first window P7-1 reads.
  Part of it is published: the papers on the card's evidence table cover US data from the 1990s to the 2000s, so
  1993 to 2009 is fresh for this repo, not for the literature.
- **Published, checked against the papers** (card IDEA-113, evidence table), read before this plan was written:
  - on the broad US market about 60% of the 1993 to 2013 premium came overnight, not all of it (Lou, Polk & Skouras);
  - in ES futures 1998 to 2020 the night earned 3.6% of 5.9% a year, and dealers absorbing closing imbalances are
    paid overnight, more after selloffs (Boyarchenko, Larsen & Whelan); over 1983 to 2020 the day earned more;
  - the same authors find the futures drift close to zero over 2021 to 2025, and the overnight ETFs closed.
  - So the plan reads the night after selloff days against rallies (`close_selling`), and the years after 2021
    descriptively (`crowded_now`), expecting the fade.
- **The verdict of any later test** rests on the final run's unseen months (2025-10 onward) and on the published
  record. The unseen window is short (about a year at the first final run), so on its own it can say little; the
  card says so.

## 1. Objects and definitions

- **Prices.** SPY from `yfinance/bars/etf_us/1d` only (one vendor, DX146): `open`, `close` (as traded; SPY has never
  split) and `ret_total` (with dividends), from 1993-02-01.
- **Dividends.** The cash dividend on an ex-date $t$ is $D_t = (1 + \text{ret\_total}_t)\,C_{t-1} - C_t$. A holder at
  the close of $t-1$ receives it, so it belongs to the overnight return.
- **Returns per session $t$:**
  - overnight: $r^N_t = (O_t + D_t)/C_{t-1} - 1$, from the close of $t-1$ to the open of $t$;
  - day: $r^D_t = C_t/O_t - 1$;
  - all day: $r^A_t = \text{ret\_total}_t$, close to close. $(1 + r^N_t)(1 + r^D_t) = 1 + r^A_t$ by construction.
  - **符号说明:** $O_t$, $C_t$ are SPY's open and close on session $t$; $D_t$ is the dividend that goes ex on $t$.
- **Cash.** FRED DTB3 via `load_cash`, accrued per session on the capital in use: the overnight book holds cash in
  the day session and the position overnight.
- **Books.**
  - **All-day hold:** SPY at weight 1, close to close.
  - **Overnight book at equal volatility:** weight $w_t = \min(2,\ \hat\sigma^A_{t-1}/\hat\sigma^N_{t-1})$ on
    $r^N_{t+1}$, where $\hat\sigma$ are the 63-session standard deviations of $r^A$ and $r^N$ through session $t-1$.
    The cap of 2 is the Reg T overnight limit for a margin account; the realised volatility is shown beside the
    all-day hold's.
  - **Overnight book at equal beta:** weight 1 on $r^N$ (shown).
  - **Day book:** weight 1 on $r^D$ (shown; the mirror image).
- **Costs, per side** (fixed now):
  - **1x: 0.5 bp a side.** SPY fills in the closing and opening auctions: half of the measured 0.25 bp spread of the
    screen cost table (0.125 bp), commission and auction fees of about 0.1 bp, and room for impact at our size.
  - **The screen's floor: 2 bp a side** (screen rule set 3). Two trades a day at the floor cost 4 bp a day, about
    10% a year. Shown beside 1x in every row; §6 says what it decides.
  - ES, for the data check only: half a tick (0.125 point) plus $1.50 a contract, a side.
- **Training sample.** 1993-02-01 (SPY's first full month) to 2021-12-31, split at 2009-12-31 / 2010-01-01.

## 2. Economic chain

- **Who:** two kinds of payer are named on the card, each with its own trace:
  - those who will not hold stocks while the market is shut, and pay a premium to the holder of gap risk;
  - buyers at the open (attention-driven, mostly individuals) and sellers into the close, whose pressure pushes the
    open up and the price down through the day.
- **Pressure:** the premium for gap risk is paid each night; the order-flow pressure is largest after days that drew
  attention.
- **Trace:** the S&P's return comes mostly overnight; after high-attention days the overnight return is higher and
  the next day's return lower.
- **Returns:** holding SPY only overnight earns at least the all-day hold's return at the same volatility, net of
  two trades a day.

## 3. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `night_and_day` | who | Most of the S&P's return comes overnight | Mean $r^N$ and $r^D$ a year, their volatility and Sharpe, 1993-02 to 2025-09, by decade and by year | overnight mean above day mean in most decades | day mean above overnight mean in 1993 to 2009 | descriptive |
| `gap_risk_paid` | who | The overnight return is a premium for gap risk | Mean $r^N$ by fifth of the trailing 63-session overnight volatility (to 2025-09) | higher where gap risk is higher | lower in the top fifth than the bottom | descriptive |
| `attention_at_open` | pressure | Buying at the open after attention-drawing days lifts the night and costs the day | Mean $r^N_{t+1}$ and $r^D_{t+1}$ after the top tenth of days by $\lvert r^A_t\rvert$ and by volume against the trailing 63 sessions, against the rest | night higher and day lower after them | night lower after them | descriptive |
| `close_selling` | pressure | Dealers who absorb selling into the close are paid overnight, more after selloffs (Boyarchenko, Larsen & Whelan) | Mean $r^N_{t+1}$ after the bottom tenth of days by $r^D_t$ against after the top tenth, and Spearman of $r^D_t$ with $r^N_{t+1}$, by decade | higher after selloffs; negative correlation | lower after selloffs in most decades | descriptive |
| `open_print_quality` | trace | The open prices are real prints | Per year: sessions with $O_t$ outside $[L_t, H_t]$, sessions with $O_t = C_{t-1}$, missing opens | under 1% a year | over 1% in a year: that year is dropped from every return row (§5); **amended 2026-12-22 (§3a): only missing opens and opens outside the range count** | descriptive |
| `es_check` | trace | The SPY split is not a vendor artefact | ES `overnight_return` and `day_return` from the flow table (one vendor, Databento) against SPY's, 2010-06 to 2021: correlation and the mean gap; a separate data check, never mixed with SPY (DX146) | correlation above 0.9 overnight | under 0.8 | descriptive |
| P7-1 | returns | The overnight book beats the all-day hold at equal volatility, in the years no study here has read | §5 | mean > 0 | §6 | predictive |
| P7-2 | returns | The same in 2010 to 2021, already seen | §5 | mean > 0 | §6 | predictive |
| `gap_crashes` | failure: `vol_spike` | Gap risk is realised: nights of crashes | §4 | — | §4 | descriptive |
| `bear_nights` | failure: `equity_bear` | In a long fall the nights stop paying | Overnight book against the all-day hold in sessions that start in `equity_bear`, against the rest (training) | (it sizes the failure) | — | descriptive |
| `crowded_now` | failure: `post_2021` | Published and traded, the overnight premium shrinks (the published futures drift was about zero in 2021 to 2025) | Mean $r^N$, $r^D$ and the book's edge 2022-01 to 2025-09 against 1993 to 2021 (descriptive, no look) | smaller after 2021 | — | descriptive |
| `retail_attention` | failure: not measurable (who buys at the open) | If the payer is the attention-driven buyer, the night pays only while attention lasts | The `attention_at_open` gap by decade, as the only trace of it; the lake has no retail flow data | a stable gap | — | descriptive |
| `closing_imbalance` | failure: not measurable (closing imbalance) | If the closing order imbalance is small, dealers need little pay and the night stops paying | No imbalance data in the lake; the only trace is `close_selling` (the night after selloff days against rallies), reported again here (post hoc, §3b) | — | — | descriptive |

## 3a. Amendment of 2026-12-22: the open-print rule (lead decision, before any return was read)

- **What was seen first.** The audit of SPY's opens (prices only, no return read) was run on 2026-12-21 under the
  rule of §3 `open_print_quality`. Opens outside the day's high and low: none in any year. Missing opens: none. Opens
  equal to the previous close: 14% of sessions in 1993, 2% to 10% in 1994 to 2001, 0% to 3% after, 4% and 5% in 2016
  and 2017. Under the rule as written, 14 years would be dropped, 12 of them in P7-1's window, leaving 5 of 17: P7-1
  could not run.
- **Why the rule was wrong.** SPY traded in sixty-fourths and thirty-seconds of a dollar until 2001 (the prints sit on
  that grid). With a tick of 3 to 6 cents against an overnight move of a few ticks, an open exactly at the previous
  close is a real print on a good share of days.
- **The new rule** (authorized by the research lead on 2026-12-22, option B): a year is dropped from every return
  row of §5 only when over 1% of its sessions have a missing open or an open outside the day's high and low. Opens
  equal to the previous close are counted and reported, never dropped.
- **Expected against observed** (the lead's line 1). Per year, the check reports beside the observed share of opens
  equal to the previous close the share expected from the tick and the overnight move, roughly
  $\text{tick} / (2.5 \times \text{sd of } O_t - C_{t-1} \text{ in dollars})$. The tick of a year is the coarsest of
  1/8, 1/16, 1/32, 1/64 dollar and 1 cent on which at least 90% of that year's opens and closes sit. A year is flagged
  (reported, not dropped) when the observed share is more than twice the expected one and above 1%.
- **Why keeping such days is conservative** (the lead's line 2). If an open is stale, it was printed at the previous
  close, so that session's overnight return is set to zero and its whole move goes to the day. That biases the test
  against the overnight premium: keeping those days can only make the overnight book look worse than it was.
- The looks of §5 and every other row run unchanged otherwise. This section is committed before any return is read.

## 3b. Post-hoc addition of 2026-12-22 (after the data run; adds no data and decides nothing)

- The card's thesis names five failure conditions; the table of §3 as committed tested four. The fifth, "the closing
  order imbalance is small, so dealers need little pay" (not measurable), had no row. The EDA gate found the gap
  after the data run.
- The row `closing_imbalance` is added above so the plan matches the thesis. It reads no new data: it repeats the
  `close_selling` numbers, computed under that row's committed definition, as the only trace of the imbalance. It
  enters no rule of §6. This breaks this plan's header rule (post-hoc material goes to `eda.md`), and is disclosed
  here and in `eda.md`; the research lead may revert it.

## 4. Episodes: gap risk at the equal-volatility weight

Each episode is read on the overnight book at its weight $w_t$ (capped at 2), net of 1x costs, as a percentage of
the book, against the all-day hold over the same window:

| episode | window | why |
|---|---|---|
| G1 | 1997-10-24 to 1997-10-31 | the Asian crisis, 27 October |
| G2 | 2001-09-10 to 2001-09-21 | the reopening after the four-day closure |
| G3 | 2008-09-26 to 2008-11-21 | the Lehman months |
| G4 | 2011-08-01 to 2011-08-12 | the US downgrade weekend |
| G5 | 2015-08-20 to 2015-08-26 | the 24 August open |
| G6 | 2018-02-01 to 2018-02-09 | the volatility unwind |
| G7 | 2020-02-21 to 2020-03-23 | the Covid crash, with nights of limit-down futures |

What decides (fixed now):
- **Fails the 10% line** (DX160): any one episode's loss at the equal-volatility weight is more than 10% of the book
  *and* more than the all-day hold lost in the same window. The all-day hold's own loss is shown beside it: an S&P
  sleeve at this volatility fails the line on its own in 2008 and 2020, so only the extra loss is the card's.
- **Not worth a sleeve:** the training mean edge over the all-day hold, net of 1x costs, is under 0.5% a year.

## 5. P7 predictive looks (counted; at most 3)

**Setup for every look:**
- One signal-ledger row each, family `flow_positioning`, evidence `novel`, card IDEA-113.
- Run through `knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31),
  `scope="time_series"`, `pooling="single"`. The statistic is replaced for each call only by the monthly mean of
  the edge and its Newey-West $t$ at lag 1, as in IDEA-109's looks.
- The **edge** in month $m$ is the overnight book's return at equal volatility, net of 1x costs, minus the all-day
  hold's return, both in excess of cash, summed over the month's sessions.
- Years that `open_print_quality` drops are left out of both looks. A look runs only if at least 10 years remain;
  otherwise it is not run and not counted. Nothing stands in.

**The looks:**
- **P7-1:** the mean monthly edge, 1993-02 to 2009-12.
  - It also reports gross and at the 2 bp floor, the equal-beta book, and the two decades (to 1999, from 2000).
- **P7-2:** the same, 2010-01 to 2021-12 (seen; §0).
  - It also reports gross and at the 2 bp floor, the equal-beta book, and the period without 2020.

- P7-1: does holding SPY only overnight at the all-day hold's volatility, net of 0.5 bp a side, earn a positive mean monthly edge over the all-day hold, 1993-02 to 2009-12, horizon 21 sessions, time_series
- P7-2: does holding SPY only overnight at the all-day hold's volatility, net of 0.5 bp a side, earn a positive mean monthly edge over the all-day hold, 2010-01 to 2021-12, horizon 21 sessions, time_series

(The look line format says "sessions": the statistic is the monthly mean of a daily book.)

## 6. What the EDA will recommend (fixed now; the lead decides)

**spec**, when all hold:
- P7-1's mean > 0 with $t \ge 1.65$ (the window not read here);
- P7-2's mean > 0 (any $t$; seen data, its sign must agree);
- the edge is positive at the 2 bp floor in P7-1;
- §4 passes both lines.

**close** when any of:
- P7-1's mean ≤ 0 net of 1x costs;
- P7-1 and P7-2 have opposite signs with both $\lvert t\rvert \ge 1$;
- §4 "not worth a sleeve".

**narrow** when:
- the edge is positive at 1x but not at the 2 bp floor. The floor is the owner's (screen rule set 3); whether an
  auction fill is costed below it is the owner's word, not the EDA's. The card stays open for that word; or
- the edge lives in one state that a failure row names (for example only outside `equity_bear`). The narrowing is a
  new card.

**Otherwise** ($0 < $ P7-1's $t < 1.65$): narrow, with a failure review before any close (G132).

## 7. Standard panels

- **P1 signal and input audit** (required): `open_print_quality`; SPY's first session and missing sessions;
  dividends per year against the ex-dates; the weight $w_t$ over time and the sessions it is capped.
- **P2 linear relation** (used): the overnight book's beta to SPY's all-day return and to the next day's return.
- **P3 tails** (used): the worst 10 nights and the worst 10 days; skew of $r^N$, $r^D$, $r^A$; the overnight book's
  largest fall against the all-day hold's at equal volatility.
- **P4 events, regimes and change over time** (required): the cumulative night and day over time; the episodes of
  §4; every proxy of the thesis with sessions per state; the edge by year.
- **P5 multi-asset rotation:** not used.
- **P6 futures curve:** not used; ES enters only as `es_check`.
- **P8 redundancy** (required): the correlation of the edge's monthly return (training) with SPY's excess return,
  with the recorded base book M-010's monthly return if its saved series covers the months, and with the month's
  change in VIX (whether the edge is a short-volatility return).

## 8. Output and what is not done here

- **Output:**
  - `eda.md` (sections 1–8, and the failure review if the recommendation is close), `eda_results.json`,
    `p7_looks.json` if a look runs;
  - the owner's page: ONE HTML report in Chinese (DX167, DX173), with the curves drawn by
    `knowledge.shared.book_chart` (models added to the lineage registry first).
- **Not done here:**
  - no spec, no screen, no trial beyond the counted looks;
  - no change to the review engine's fill (`execution.convention: t+1_open`); the EDA computes close-to-open
    returns from the bars and needs no engine change;
  - nothing after 2025-09-30 is read; no data before 1993-02 (RES-001 reserves US stocks to 1992).
