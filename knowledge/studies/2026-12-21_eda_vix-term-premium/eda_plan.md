# EDA plan — IDEA-108 VIX-futures term premium against the same-beta ES hold (G227)

*Written 2026-12-21 by researcher session rf-team-g160-bond-state, before any data run (DX42). Anything added
after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 look reads the
training period only, to 2021-12-31 (DX52). Data after 2025-09-30 is the holdout for a single final run.*
*Cboe's terms do not allow single VX settles to be published (as PR #309 found). Committed files and the owner's
page hold summary statistics only. Anything with settle-level values stays in the git-ignored `data/`.*

## 0. Known before any run, disclosed

- **IDEA-079 (post hoc, its `eda.md`).** The delta-hedged short one-month ES straddle earned +10.9 bp of notional a
  month net, all of it equity beta (alpha after the ES return −0.4 bp, beta 0.145). March 2020 cost 55 months of
  carry. This card is in the same family (`carry`), so that result is the prior: a short-volatility premium here
  has so far been beta.
- **PR #309 (IDEA-089 sandbox, not merged), read in its description on 2026-12-21.** Long VIX futures: the roll
  costs 33 bp a day outside the inverted-curve state and earns 7 bp a day inside it, while the futures price falls
  107 bp a day inside it. These are long-side numbers on an alarm calendar, not this card's construction. No other
  VX return has been read for this card.
- **The data checks (G117 verification, `docs/data/DATA_TRACKER.md`).**
  - VX-KI-1: the January 2014 contract has no settle on 20 sessions.
  - VX-KI-3: the settle was struck at 15:15 Chicago until 2020-10, at 15:00 after. On 2018-02-05 most of the day's
    move came in that last quarter hour.
- **SVXY changed leverage** from −1x to −0.5x after 2018-02-27 (`config/universe/signed_off_products.yaml`).
- **Published, checked against the papers (card IDEA-108, evidence table).**
  - Eraker & Wu (2017): the constant-maturity one-month VIX futures portfolio loses about 30% a year over
    2006–2013. Our sample starts in 2012, so it overlaps theirs by about two years. The gross short return is
    expected to be large; the question is the residual.
  - Simon & Campasano (2014): the basis forecasts futures returns, not the VIX, with an S&P hedge (2006–2011).
  - Cheng (2019): the premium falls when risk rises.
  - Augustin, Cheng & Van den Bergen (2021): ETP rebalancing fed the 2018-02-05 spike.

## 1. Objects and definitions

- **Contracts.** The monthly VX contracts of `cboe/futures_chain/vx/1d` only; weeklies are dropped (P1 shows how
  they are told apart). $T_i$ is the calendar days from session $t$ to contract $i$'s final settlement date.
  - Front month: the nearest monthly contract with $T_1 \ge 1$.
- **Constant-30-day short (CM30).** The weights $w_1 = \min(1, \max(0, (T_2-30)/(T_2-T_1)))$, $w_2 = 1 - w_1$ are
  fixed at the settle of $t-1$. The long return per unit of notional is
  $$r_t = \frac{\sum_i w_{i,t-1}\,(F_{i,t}-F_{i,t-1})}{\sum_i w_{i,t-1}\,F_{i,t-1}}$$
  and the short return is $r^{\text{short}}_t = -r_t$, an excess return (the collateral earns cash).
  - **符号说明:** $F_{i,t}$ is the settle of contract $i$ on session $t$; $w_{i,t-1}$ its weight known the day before.
  - A session missing a settle of a held contract (VX-KI-1) carries no return. P1 counts these sessions; no value is
    filled in.
- **ES leg.** The ES continuous front-contract excess return from
  `alpha_research.quant_data.futures.returns.futures_returns` on `databento/futures_chain/cme/1d`, settle to settle.
  The module's own roll rule is used and stated in P1.
- **Same-beta ES hold.** $\hat\beta_t$ is the OLS slope of $r^{\text{short}}$ on $r^{ES}$, with these choices:
  - Sums over **two sessions**, so that the 15-minute gap between the VX and ES settles before 2020-10 (VX-KI-3) does
    not bias it down.
  - A trailing window of 252 sessions (expanding from a minimum of 126), estimated through $t-1$.
  - The residual: $\alpha_t = r^{\text{short}}_t - \hat\beta_{t-1}\, r^{ES}_t$.
  - This is the card's yardstick: the short must earn something an ES position with the same market exposure does
    not.
- **Basis (the timing input, P7-2/P7-3 only).** $b_t = \text{CM30}_t / \text{VIX}_t - 1$.
  - $\text{CM30}_t = \sum_i w_{i,t} F_{i,t}$.
  - VIX from `cboe/bars/vol_indices/1d`; the close of the same session $t$.
  - Positive $b$ is contango.
  - **Timing.** Since 2020-10 the VX settle (15:00 Chicago) comes 15 minutes before the VIX close (15:15). A position
    entered at month $m$'s last settle can therefore not use that day's VIX. The month-end score is read on the
    **second-to-last session** of month $m$, a full session before entry.
- **Months.** A month's return is the sum of its sessions' returns; for $\alpha$, $\hat\beta$ is updated daily inside
  the month.
  - The first full month with a beta is about 2012-11.
  - Training months: 2012-11 to 2021-12, about 110 months.
- **Costs.** VX 1x: 0.03 index points per contract traded (half a tick plus fees). ES 1x: 1 bp of notional traded.
  - Turnover: the daily weight changes, the expiry roll, and the daily change in the hedge.
  - 2x costs are shown, not judged.
- **SVXY (the ETF form).** The adjusted-close daily return from `yfinance/bars/vix_etp/1d`, judged the same way
  (its own $\hat\beta$ and $\alpha$). It is shown beside CM30 in every panel. It carries no look.

## 2. Economic chain

- **Who:**
  - Hedgers buy VIX futures for convexity against a volatility jump. They are dealers and their clients, asset
    managers, and long-volatility ETPs that roll front to second month every day by prospectus.
  - The short side is leveraged funds and short-volatility ETPs, with capital that loses in shocks.
- **Pressure:**
  - Long demand at the front of the curve exceeds what risk-bearing shorts supply at a price equal to the expected VIX.
  - The front futures sit above the VIX expected at expiry.
- **Trace:**
  - The curve is in contango most of the time.
  - Front futures fall toward the VIX as they near expiry, and steepest at the short end.
  - Hedgers hold the long side in the CFTC data.
- **Returns:**
  - A short CM30 earns a premium on average.
  - The part that matters is the residual after the same-beta ES hold.
  - The basis says when the premium is larger (Simon & Campasano; Johnson).

## 3. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_positions` | who | Hedgers hold the long side, speculators the short | CFTC Traders in Financial Futures, VIX futures: net positions of dealers, asset managers and leveraged funds in contracts and as a share of open interest, weekly, by year, 2012–2025-09. P1 first confirms the contract is in the lake's financial file; if it is not, the check reports "could not run" and nothing stands in (DX146) | dealers and asset managers net long, leveraged funds net short, in most weeks of most years | leveraged funds net long in more than half the weeks of 2012–2021 | descriptive |
| `contango_share` | pressure | Futures sit above the VIX most of the time | Share of sessions with $b_t > 0$, and with the second monthly contract above the front, by year | $b_t > 0$ in at least 70% of training sessions | $b_t > 0$ in under 55% of training sessions | descriptive |
| `roll_down_by_tenor` | trace | The curve is steepest at the short end, where the premium is collected | Mean of $F_i / \text{VIX} - 1$ by days to expiry (buckets 0–15, 15–30, 30–60, 60–90, 90+), sessions with $b_t > 0$ and $\le 0$ apart; prices only, no forward return | rising and concave in days to expiry in contango | flat or convex at the short end in contango | descriptive |
| P7-1 | returns | The short earns more than the same-beta ES hold | §5 | mean $\alpha$ > 0 | §6 | predictive |
| P7-2 | returns | The basis says when the residual premium is larger | §5 | slope > 0 | §6 | predictive |
| P7-3 | returns | Staying out when the curve is inverted beats the always-on short at the same average exposure (Cheng) | §5, run only if P7-1's mean is positive | gap > 0 | §6 | predictive |
| `beta_and_convexity` | returns | The hedge removes the linear part; what is left is short convexity | P2 and P3: same-day and two-session $\hat\beta$ by year; on the worst 5% of ES days, the short's mean loss against $\hat\beta$ times the ES loss | the short loses more than $\hat\beta \times$ ES on the worst ES days | (descriptive, no refutation: it sizes the residual's crash leg) | descriptive |
| `crash_size` | failure: `vol_spike` | The failure case, sized at a weight fixed now | §4 | — | §4 | descriptive |
| `premium_in_high_vol` | failure: `high_vol` | The residual premium is smaller or negative when the VIX is above 25 at the start of a month (Cheng) | Mean monthly $\alpha$ in months starting in `high_vol` against the rest, with counts; to 2025-09 | smaller, possibly negative | (it is a failure condition: the check sizes it; it refutes nothing) | descriptive |
| `calm_before_shock` | failure: `low_vol` | The large losses start from a calm, crowded state | For each episode in §4 and each session with a CM30 loss beyond 15%: was the VIX below 15 (`low_vol`) on any of the 21 sessions before? Also the mean 21-session forward $\alpha$ after a month-end in `low_vol` against the rest | most shocks start from `low_vol` | fewer than half of the episodes start from `low_vol` | descriptive |
| `hedge_in_drawdowns` | failure: `equity_drawdown` | In equity drawdowns, the ES hedge covers the beta part of the loss | Summed short return and summed $\alpha$ in `equity_drawdown` sessions; the share of the short's loss the hedge offsets | the hedge offsets most of it, the residual still loses | (sizes the residual; no refutation) | descriptive |
| `open_interest_around_shocks` | failure: not measurable (the ETP roll's size against open interest) | The ETP share of the long side cannot be measured without an ETP shares-outstanding history; what can be read is the open interest around the shocks | VX open interest summed over monthly contracts (the chain's own field) in the 63 sessions before and after E1, E2 and E3 | open interest rises into the calm before a shock and falls after it | (descriptive; it only shows what can be seen of the unmeasurable condition) | descriptive |
| `payers_leave` | failure: `post_2021` | The payers left after 2018 and 2021 | VIX-futures open interest (CFTC), the contango share and the mean $b_t$, by year to 2025-09 | open interest and contango lower after 2018, and again after 2021 | (descriptive) | descriptive |

## 4. The failure case: sized before any return is read

The lead asked for the failure on 2018-02-05 and in 2020-03 to be sized in this plan.

**The stress weight, fixed now.** $w^* = 0.10$. That is the short CM30 notional, per unit of book, at which a
one-session doubling of the CM30 price (+100%) costs exactly 10% of the book, the owner's drawdown line (DX160).
- A doubling is a round stress, chosen before any settle is read. It is not fitted to 2018 or 2020.
- SVXY at the same exposure: 0.10 of the book while it was −1x (to 2018-02-27), 0.20 at −0.5x.

**Episodes**, read at $w^*$, for the short CM30 unhedged, hedged ($\alpha$) and SVXY:

| episode | window | why |
|---|---|---|
| E1 | 2018-02-05, one session; and 2018-02-01 to 2018-02-09 | the ETP feedback day (Augustin, Cheng & Van den Bergen); the 15:15 settle (VX-KI-3) |
| E2 | 2020-02-21 to 2020-04-30, from the last close before the fall to the short's trough inside the window | the largest equity crash in the sample |
| E3 | 2015-08-18 to 2015-08-31 | the third training shock |
| E4 | 2024-08-01 to 2024-08-09 | after the training period, before the exploratory cutoff: descriptive only |

**For each episode, recorded:**
- the loss as % of the book at $w^*$;
- the worst single session;
- the loss as a number of months of carry, the training mean monthly short return (from P7-1's run, so this column
  is filled in after P7-1);
- the hedged loss beside it. On 2018-02-05 before 2020-10, the ES settle came 15 minutes before VX's, so the
  hedged one-session number is also shown with the two-session window.

**What it decides (fixed now):**
- **Not survivable at $w^*$:** E2's or E1's unhedged loss at $w^*$ is more than 10% of the book. The stress weight
  was then not a stress.
  - The plan's answer is a smaller weight, set at the episode's own size and labelled post hoc.
  - The sleeve is judged at that weight in the line below.
- **Not worth a sleeve:** at the weight that survives (normally $w^*$), the expected residual return
  $12 \times \overline{\alpha} \times w$ net of 1x costs is under 0.5% of the book a year.
  - $\overline{\alpha}$ is P7-1's mean monthly residual.
  - A survivable size then earns too little to matter, whatever P7-1's $t$.

## 5. P7 predictive looks (counted; at most 3)

**Setup for every look:**
- One signal-ledger row each, family `carry`, evidence `novel`, card IDEA-108.
- Run through `knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
  `scope="time_series"`, `pooling="single"`, horizon 1 (one month).
- Monthly series are indexed on the last session of month $m$. The score $s_m$ is dated there, read from the session before (§1, Timing). Month $m+1$'s
  return is placed at the last session of month $m+1$. `forward_returns` pairs them, and the clock cut keeps only
  months that ended by 2021-12-31.

**Statistic:**
- P7-1 and P7-3 are means, as IDEA-079's P7-1 and P7-3 were. Each goes through the same `run_look` (declared,
  committed, counted once, cut at the clock, recorded) with the statistic replaced for that call only by the mean of
  its monthly series and its Newey-West $t$ (lag 1).
- P7-2 is the tool's own slope with its Newey-West $t$.

**Every look also reports:**
- gross, 1x and 2x costs;
- the two halves of the training period (to 2016-12, from 2017-01);
- the training period with E1 and E2's months left out, to show how much depends on the crashes; shown, not judged.

The recorded statistic is the 1x one on the whole training period.

- P7-1: does a short constant-30-day VIX futures position, held every session, earn a positive mean monthly return after the same-beta ES hold (two-session trailing beta), net of 1x costs, over the training months, horizon 1 months, time_series
- P7-2: does the VIX futures basis at the end of a month (constant-30-day future over the VIX, minus one) predict the next month's residual return of the short constant-30-day VIX futures position after the same-beta ES hold, net of 1x costs, horizon 1 months, time_series
- P7-3: does the timed short (held only in months that start with the constant-30-day future above the VIX) earn more than the always-on short scaled to the same average exposure, month by month, on residual returns after the same-beta ES hold, net of 1x costs, horizon 1 months, time_series

**When P7-3 runs.** Only if P7-1's mean is positive. Timing a residual that is not there is not a question; then P7-3
stays unspent and is not counted.

## 6. What the EDA will recommend (fixed now; the lead decides)

**spec** (the always-on short, or the timed one if P7-3 says so), when all four hold:
- P7-1's mean > 0 with $t \ge 2.0$ after the family's BH adjustment;
- §4 neither "not survivable" nor "not worth a sleeve";
- `contango_share` not refuted;
- no failure condition makes the residual negative over the training period on its own.

If P7-3's gap is positive with $t \ge 1.65$, the spec is the timed form. That is a new spec and its own trial.

**close** when any of:
- P7-1's mean ≤ 0, or its $t < 1.0$: the premium is beta, as in IDEA-079;
- §4 says "not worth a sleeve";
- `contango_share` refuted.

**narrow** when:
- P7-1 has $1.65 \le t < 2.0$; or
- P7-1 passes but a failure condition dominates, for example `premium_in_high_vol` or `calm_before_shock` explain
  most of the losses. Then the narrowing is the state the evidence names, written as a new card.

**Otherwise** ($1.0 \le t < 1.65$): narrow, with a failure review before any close (G132).

## 7. Standard panels

- **P1 signal and input audit** (required):
  - VX monthly contracts per session and how weeklies are told apart;
  - the sessions missing a held settle (VX-KI-1);
  - $T_1$, $T_2$ and the weights over time;
  - the ES roll rule;
  - VIX against VX trading days;
  - SVXY's leverage change at 2018-02-27;
  - the CFTC VIX contract code and its weeks.
- **P2 linear relation** (used): $\hat\beta$ same-day against two-session, by year and before/after 2020-10
  (VX-KI-3).
- **P3 tails** (used, the core): skew, the worst 10 sessions, the exceedance correlation with ES, and the tail beta
  on the worst 5% of ES days.
- **P4 events, regimes and change over time** (required):
  - the CM30 curve state over time;
  - the episodes of §4;
  - every regime proxy named in the thesis, with sessions per state.
- **P5 multi-asset rotation:** not used, a single position.
- **P6 futures curve** (required, a futures card):
  - the VX curve F1–F4 against the VIX;
  - the contango share;
  - roll-down by tenor (`roll_down_by_tenor`);
  - inversion episodes.
- **P8 redundancy** (required): the correlation of the monthly residual with:
  - the ES excess return (near zero by construction);
  - IDEA-079's monthly straddle P&L (its saved table, training months it covers);
  - the Ken French market factor;
  - SVXY's residual.

## 8. Output and what is not done here

- **Output:**
  - `eda.md` (sections 1–8, and the close memo if the recommendation is close), `eda_results.json`, `p7_looks.json`
    if a look runs;
  - the owner's page: ONE HTML report in Chinese (DX167, DX173), built from the saved results and holding summary
    statistics only (Cboe's terms).
- **Not done here:**
  - no spec, no screen, no trial beyond the counted looks;
  - nothing after 2025-09-30 is read;
  - no VX settle is published.
