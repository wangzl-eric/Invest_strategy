# EDA plan — IDEA-101 duration direction, long or short: trend plus the policy path

*Written 2026-12-16 by researcher session base-book-components (lead goal G150; the owner by voice on 2026-12-16).
First committed in 76804686 (13:34 SGT). **Amended the same day before any data run**, on three add-ons the lead relayed
from the owner (by voice). On the short leg: "做多做空都行…ETF 好像也有做空这个 duration 的 ETF 对吧？如果有的话，可以直接看那个 ETF".
On the window: "我们就用二零零八年以后测也行". On leverage: "不想要杠杆的".
DX144 removes any holding-period constraint. No data had been read when this version was written.*

*Commit this file **before** running any data (DX42). Anything added after the first data run goes into `eda.md`, marked
post hoc, never back into this plan.*

*Data: lake only, and **nothing after 2021-12-31 for any purpose** (training sandbox, DX136). This is stricter than the
template's 2025-09-30 cutoff. Every run is logged in `sandbox_log.jsonl`. The card says `confirmation: holdout_only`. A
P7 look reads the training period only (DX52) and is counted in the signal ledger.*

The literature behind this plan is [../2026-12-16_duration_strategies/review.md](../2026-12-16_duration_strategies/review.md).
Every rule below is fixed here, before any data is read: the window, lookbacks, thresholds, sizing, periods and lines.
None was chosen on our data.

## Guard (from the lead, G150; binding on every reading below)

A rule designed because it would have made money in 2022 is fitted to a known event. So:

- **Window.** The rules are designed and judged on **2008-01-01 to 2021-12-31** only, on real instruments (the owner's
  window). Nothing from 2022 on is read.
- **Across periods, not one.** A score counts as working only if it works across the window's **four rising-rate
  periods** (§0), not by being short in one of them. The line is in §5.
- **Before 2008: description only.** History built from FRED yields before 2008 appears only as a descriptive
  robustness table (§4b). It is never counted, and never used to choose a rule, lookback, threshold or weight.
- **Leverage.** Shorts are futures (ZN, ZB) or −1x inverse ETFs (TBX, TBF); never a 2x or 3x fund.
- **Final run.** 2022 onward is the single final run of a frozen design, on the owner's word (DX136). It is not part
  of this EDA.

## 0. Objects and definitions

**The test bond: IEF**, the 7-10 year Treasury ETF. It is read as total return from the signed-off yfinance bars.
- Its daily excess return is $r_t = r^{\text{IEF}}_t - \text{DTB3}_{t-1}/252$, with DTB3 read point in time through
  `knowledge.shared.eda.data.load_fred` (the `pit=True` default).
- $R_m$ compounds $r_t$ over month $m$'s sessions.
- IEF is the main object for three reasons: the base book holds it, it has a −1x fund (TBX), and it covers the whole
  window with the 12 months of lookback before 2008.

**Checks.** TLT (20+ year Treasury ETF) and ZN (CME 10-year note, 2010-06 on), with ZB beside TLT. Futures use the
held-contract returns of the signed-off settle chain.

**Volatility scaling.** Every stream that is compared or traded is scaled to 10% a year by $0.10/\hat\sigma_{63}$.
Here $\hat\sigma_{63}$ is the instrument's trailing 63-session volatility. It is set at each month-end and held for the
next month (ex ante).

**The three scores** (the card's sketch). Each is set at month-end $m$ and held over the next month.

1. **Trend:** $S^{\text{tr}}_m = \tfrac12\operatorname{sign}(R_{m-11:m}) + \tfrac12\operatorname{sign}(R_m)$, the
   signs of IEF's 12-month and 1-month excess returns (Moskowitz, Ooi and Pedersen 2012; Sihvonen 2024).
   - It takes the values $-1$, $0$ and $+1$.
   - The lookbacks are the papers'; they are not searched.
2. **Policy path:** with $g_m = y^2_m - \text{DFF}_m$ in percent (FRED DGS2 and DFF, point in time):
   - $S^{\text{pp}}_m = -1$ if $g_m > 0.50$: the 2-year prices about two hikes or more.
   - $S^{\text{pp}}_m = +1$ if $g_m < -0.25$: it prices at least one cut.
   - $S^{\text{pp}}_m = 0$ otherwise.
   - The thresholds count 25 bp moves and are fixed now. P1 reports how often each state occurs; that report is not
     used to change them.
3. **Inflation:** with $\pi_m$ the CPI's 12-month change (CPIAUCSL, point in time), $S^{\text{inf}}_m = -1$ if
   $\pi_m > 4\%$ and $\pi_m > \pi_{m-6}$, else $0$.
   - The 4% is the `high_inflation` line of `regimes.py`.
   - In this window the score can be $-1$ only in 2008 and 2021, so it is read as a description (§5).

**Combined direction:** $D_m = \tfrac13(S^{\text{tr}}_m + S^{\text{pp}}_m + S^{\text{inf}}_m)$, in $[-1, +\tfrac23]$.
- It is the share of the scaled bond held: long when positive, short when negative.
- The weights are equal and fixed now.

**The short leg in ETFs: a synthetic −1x fund.** TBX (−1x the 7-10 year index, from 2011-04) and TBF (−1x the 20+ year
index, from 2009-08) are not in the lake. The EDA builds each one from its long fund's daily total return:
$$r^{\text{inv}}_t = -\,r^{\text{long}}_t + 2\,\frac{\text{DTB3}_{t-1}}{252} - \frac{f}{252},$$
so the synthetic fund's excess return over bills is minus the long fund's excess return, minus the fee $f/252$.
- **Why the bill rate appears twice.** The fund earns the bill rate on its collateral, and again on the proceeds of the
  short it holds through swaps. That is why the formula is not "−1 × the long return minus financing": that form would
  subtract the bill rate where the fund in fact earns it.
- **Left out.** The swap spread the fund pays is not known, which flatters the synthetic short a little. §6 shows the
  result again with an extra 0.50% a year of cost.
- **Fee.** $f$ is the expense ratio, taken as 0.95% a year for both funds until the prospectus figure is read when the
  data are pulled.
- **Daily reset.** A −1x fund resets every day; building the series day by day reproduces that exactly.
- **Data need.** TBX and TBF are a data need for any final run in the ETF form: pull, verification and owner sign-off
  (the card's `blocked by:` line).
- **Futures.** ZN and ZB stay the main instrument; their short side needs nothing more.

**States.** From `alpha_research/signals/regimes.py` at clock 2021-12-31: `rates_rising`, `hiking_cycle`,
`zero_rates`, `high_inflation`, `equity_drawdown`, `stock_bond_corr_positive`.

**The four rising-rate periods in the window** (named by the lead; month bounds fixed now from the published record of
each episode, not from our data):

| period | from | to | what it was |
|---|---|---|---|
| R-1 | 2009-01 | 2009-12 | the 10-year's rebound from its crisis low |
| R-2 | 2013-05 | 2013-12 | the taper tantrum |
| R-3 | 2016-07 | 2016-12 | the rebound from the post-Brexit low into the December 2016 hike |
| R-4 | 2017-09 | 2018-10 | the hiking cycle's long-end rise |

**Fewer episodes.** The window's 168 months hold four rising periods, against six in 1977-2021. So each period-level
count is a description of four cases. The months outside the periods carry the whipsaw and carry costs of a short side,
and are read beside them.

## 1. Economic chain

- **Who.**
  - Holders who roll at the priced rate, and forecasters anchored on today's policy rate (Cieslak 2018).
  - Pension and insurance holders of long bonds, who keep them for liability matching and sell late.
  - When inflation is high and rising, every holder: they lose the hedge that made a low term premium worth taking.
- **Pressure.**
  - News about the policy path and inflation is priced over weeks, not at once.
  - The 2-year moves before the Fed, and the 10-year follows.
  - Selling for lost hedge value comes in waves.
- **Trace.**
  - Bond excess returns are positively autocorrelated at 1 to 12 months.
  - A wide 2-year over fed funds comes before hikes and before rising 10-year yields.
  - The stock-bond correlation is positive in high and rising inflation.
- **Returns.** A position long or short the scaled bond, by each score, earns more than always long over the next month,
  and does so in most of the four rising periods, not in one.

## 2. Implications

All rows read 2008-01 to 2021-12 unless a row says otherwise. Descriptive rows describe yields, the policy rate and the
unsigned bond; they do not use a score's forward returns. Rows of tier `predictive` are the P7 looks (§4).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `instruments_agree` | trace (input audit) | IEF, TLT and the futures move together, and the synthetic short mirrors its fund | daily correlation of IEF's excess return with ZN's held-contract return (2010-06 on) and with TLT's; the synthetic TBX and TBF against their long funds (−1 by construction, checked) | IEF with ZN ≥ 0.90 | below 0.80 (then ZN is not a check of IEF) | descriptive |
| `return_autocorrelation` | trace | bond excess returns trend over months | variance ratios $VR_k = \operatorname{Var}(R_{m-k+1:m}) / k\operatorname{Var}(R_m)$ for $k$ = 3, 6, 12, monthly IEF, with the Lo-MacKinlay heteroskedasticity-robust z | $VR_{12} > 1$ | $VR_{12} \le 1$ | descriptive |
| `two_year_leads_hikes` | pressure | a wide 2-year over fed funds comes before hikes | at each month-end with $g_m > 0.50$, the change in DFF over the next 12 months; $g$ in the 6 months before the first hike of 2015-12 | DFF rises in most months with $g > 0.50$; $g$ above 0.50 before the 2015-12 hike | DFF falls on average after $g > 0.50$ | descriptive |
| `ten_year_follows_two` | trace | the 10-year keeps repricing after the 2-year has moved | correlation of the 3-month change in $g$ with the next 3-month change in DGS10, non-overlapping, Newey-West SE | positive | ≤ 0 | descriptive |
| `inflation_turns_correlation` | who | in high and rising inflation, duration stops hedging stocks (the holders lose the hedge) | 63-session correlation of IEF's excess return with SPY's, on months with $S^{\text{inf}} = -1$ and on others | positive in those months, negative in the others | not higher in those months | descriptive |
| `rising_periods_unsigned` | returns (context) | always long loses in the four periods | the scaled bond's return in each period of §0, and in the months outside them | negative in most of the four; positive outside | — (context for the per-period table) | descriptive |
| `whipsaw_years` | failure: range-bound years | the trend loses in trendless years | sign changes of $S^{\text{tr}}$ a year; the unsigned bond's absolute 12-month return in those years | more flips where the absolute 12-month return is small | — (a count) | descriptive |
| `policy_turns` | failure: policy reversal (not in `regimes.py`) | the trend score lags the turns | turns of the sign of the 126-session DFF change (ignoring changes within ±0.25), 2008-2021 (a handful: the 2008 cuts, the 2015 lift-off, the 2019 cuts, 2020); months until $S^{\text{tr}}$ changes sign after each | a lag of 1 to 6 months | — (a count) | descriptive |
| `zlb_silences_policy` | failure: `zero_rates` | at the zero bound the policy score is mostly 0 | share of `zero_rates` months with $S^{\text{pp}} = 0$ | above 0.8 | below 0.5 | descriptive |
| `crash_cost_of_short` | failure: `equity_drawdown` | a short side loses in equity crashes | the unsigned bond's mean daily return on `equity_drawdown` days; how often each score is short on those days (2008-09 to 2009-03, 2020-03 among them) | positive bond return on those days; the scores short on few of them | — (a cost to state) | descriptive |
| `conundrum` | failure: `hiking_cycle` | in a hiking cycle the 10-year may not follow | the 10-year's yield change over each `hiking_cycle` stretch against DFF's change (2016-2018) | ratio well below 1 | — (context) | descriptive |
| P7-1 | returns | the trend score predicts the next month | §4 | IC > 0 | IC ≤ 0 | predictive |
| P7-2 | returns | the policy-path score predicts the next month | §4 | IC > 0 | IC ≤ 0 | predictive |
| P7-3 | returns | the inflation score predicts the next month | §4 | IC > 0 | IC ≤ 0 | predictive |

## 3. Standard panels

- **P1 signal and input audit**, required:
  - coverage and gaps of IEF, TLT, SPY, DGS2, DTB3, DFF and CPIAUCSL; the PIT shift applied (CPI's publication lag);
  - ZN and ZB held-contract roll dates and settle gaps (known issues of the dataset);
  - each score's history: share long, short and flat; sign changes a year; longest run; the share of months with
    $D_m < 0$.
- **P4 events, regimes and change over time**, required:
  - the 10-year yield, DFF, $g_m$ and each score through the four rising-rate periods and the 2015-12 first hike;
  - the failure rows above;
  - **the per-period table** (§4a);
  - the scaled bond and each score's stream, cumulative.
- **P8 redundancy**, required:
  - correlation of $S^{\text{tr}}$ with the base book's trend score on IEF (G143 streams), and of each score with the
    others;
  - correlation of each score's stream with IDEA-049's duration-carry score and with the always-long bond;
  - correlation of $D_m$'s stream with SPY.
- **P2 linear relation (beta ± NW SE)**: used, in `ten_year_follows_two` and for each score's stream on SPY and on the
  always-long bond.
- **P3 tails**: used. Each score's stream in the worst 10% of equity months against the rest: what a short side costs
  as a hedge (the `crash_cost_of_short` row).
- **P5 multi-asset rotation**: not used. One bond, a time-series card.
- **P6 futures curve**: used. ZN's calendar spread as its roll yield, beside the bill-financed carry of IEF, to state
  the carry a short side pays.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `ts_momentum` (the seventh to the ninth rows of that family).
- **Returns:** IEF's excess return, scaled to 10% volatility.
- **Window:** scores from 2008-01 to 2021-11, returns to 2021-12-31.
- **Timing:** the score is set at month-end $m$; the return is the next 21 sessions.

- P7-1: does $S^{\text{tr}}_m$ predict the scaled bond's next-month excess return, horizon 21 sessions, time_series
- P7-2: does $S^{\text{pp}}_m$ predict the scaled bond's next-month excess return, horizon 21 sessions, time_series
- P7-3: does $S^{\text{inf}}_m$ predict the scaled bond's next-month excess return, horizon 21 sessions, time_series

**Overlap with IDEA-050.** The policy-path look reads the same forecast error as IDEA-050's recorded FAIL (rates_curve,
the ZQ strip, 2010 on). It is counted here as a new look, and `eda.md` reports both families' counts beside it.

**Power with one bond and 168 months.** The power is low, and `eda.md` states these numbers next to each look:
- A true IC of 0.05 gives an expected t of about $0.05\sqrt{168} \approx 0.65$, so P7-1 reaches a Newey-West t of 1.0
  only about a third of the time.
- The equity12 power table on the card (0.575) pools twelve assets, so it overstates the power here.
- P7-2 is weaker still: the policy score is flat at the zero bound (2008-12 to 2015-12), about half the window.
- P7-3 is $-1$ in few months.

### 4a. The per-period table (part of each look; adds no look)

The table splits each look's own stream $S_m R_{m+1}$, and the combined $D_m R_{m+1}$, by the four rising-rate periods
and by the months outside them. Per period it shows:
- the stream's return;
- always long's return;
- the difference between the two;
- the share of the period's months that the score was short.

It splits returns the looks already read; it is not a further look.

### 4b. Before 2008: descriptive robustness only (not counted, not used to choose)

For context, the same three scores are computed on a 10-year constant-maturity bond built from FRED yields, from the
first month the data allow to 2007-12. Its daily excess return is
$$r_t = \frac{y^{10}_{t-1} - y^{3m}_{t-1}}{252} - D(10, y^{10}_{t-1})\,\Delta y^{10}_t,$$
where $D(n, y) = \frac{1}{y}\big(1 - (1 + y/2)^{-2n}\big)$ is a par bond's duration, and DFF stands in for $y^{3m}$
before DTB3 starts.
- **Shown:** each score's stream against always long, in the earlier rising periods (1977-01 to 1981-09, 1993-10 to
  1994-11, 1998-10 to 2000-01, 2004-06 to 2006-06) and outside them.
- **What it can say:** only whether the window's reading looks like the earlier record.
- **What it is not:** a ledger row, or anything §5 reads.

## 5. What the EDA will recommend (fixed now; the lead decides)

**The guard's line, per score.** A score *works across the rising periods* only if both hold:
- (a) its stream beats always long in at least 3 of the 4 periods;
- (b) the sum of its gains over always long across the four stays positive with its best period left out.

A score that passes only through one period is reported as "one event" and does not count.

$S^{\text{inf}}$ can be short only in 2008 and 2021, neither inside a rising period, so it cannot meet the line in this
window. It is reported on its IC, and kept in $D_m$ only as the card's sketch states.

- **`spec`**, when all three hold:
  - P7-1 has IC > 0 with a Newey-West t of at least 1.0;
  - $S^{\text{tr}}$ passes the guard's line;
  - `instruments_agree` holds (IEF with ZN ≥ 0.90).

  The spec is then the card's sketch, unchanged: $D_m$ if P7-2 has IC > 0 and passes the guard's line and P7-3 has
  IC > 0; otherwise the trend score alone (the others dropped, not re-tuned).
- **`narrow`**: P7-1 fails but P7-2 has IC > 0 with a Newey-West t of at least 1.0 and passes the guard's line. The
  spec is then that score alone.
- **`close`**: no score has IC > 0 with a Newey-West t of at least 1.0 and passes the guard's line. A close goes through
  the failure review (G132) before the card is closed.

With four rising periods, every count is a description, not a test. `eda.md` reports the number of periods (4) next to
every count.

## 6. The book-level check (sandbox, 2010-2021; run once after the looks, whatever they show)

The check uses the DURATION family of IDEA-096's **R1** book: inverse volatility per family over five families, as built
in `../2026-12-16_ladder-r1-r2-r4/ladder.py`, walk-forward test years 2010 to 2021. The family is run in three forms:

- **(a) long only, as recorded:** the family at its inverse-volatility weight, with the book's trend gate (which cuts to
  zero);
- **(b) trend, long or short:** the family's weight multiplied by $S^{\text{tr}}_m$, in place of the gate;
- **(c) combined, long or short:** the family's weight multiplied by $D_m$, in place of the gate.

**How a short is held.**
- When the sign is negative, the IEF part of the family is held as the synthetic TBX and the TLT part as the synthetic
  TBF. Each keeps its risk share of the family's inverse-volatility split.
- Before TBX starts (2011-04), the same synthetic formula is used on IEF.
- SHY and TIP are set to zero while the family is short, since no −1x fund of either is in use.

**Unchanged.** Everything else in the book: the other families, the overlays, the 1.5x gross limit, the volatility
target and the next-open execution. There is no holding-period rule (DX144).

**Reported for each form, 2010 to 2021:**
- Sharpe, CAGR, max drawdown, Calmar, monthly skew and beta to SPY;
- the family's return in R-2 (2013), R-3 (2016-H2) and R-4 (2017-18);
- the book's return in March 2020 and in its three worst drawdowns (the event-study skill), where a short duration family
  loses its hedge;
- forms (b) and (c) again with the synthetic short's cost 0.50% a year higher.

Each form is one sandbox entry, not counted as a trial (DX136). This check does not choose any form for 2022 on.

## 7. What is not done here

- No data from 2022 or later, for any purpose.
- No counted use of history before 2008.
- No search over lookbacks, thresholds or weights.
- No leveraged funds.
- No new data: TBX and TBF are a later pull, on the owner's sign-off.
- No spec, screen or review.
- No subagents.

## 8. Amendment G156 (2026-12-16 ~21:40, before any data): the overlay on R1's DURATION module

*Written by base-book-components on the lead's goal G156, and committed and pushed before any data is read. The owner said
by voice that the base book already holds duration, and that the layer should choose smartly between long and short:
"让它很聪明的去 pick up 到底是应该多还是应该空"; then "同意…现在就开始". This section replaces §6 where the two differ.
§0 to §5 are unchanged: the three looks run first, exactly as planned.*

**Base book.**
- R1 from G144 (`../2026-12-16_ladder-r1-r2-r4/`), rebuilt on the same code path (`ladder.py`'s month-end targets, then
  the bench's daily loop with the drawdown tiers and the VIX `deep` alarm), over the test years 2010-01 to 2021-12.
- **Identity check before any overlay:** the rebuild must match `results/ladder_daily.csv.gz` column R1, with a daily
  difference below 1e-10. If it does not, the run stops.
- **R-1 (2009):** read from the same rules' separate 2008-01..2009-12 run, as in G144. Its 2008 weights are fitted on 2007.

**The overlay** acts on the four DURATION ETFs (SHY, IEF, TLT, TIP) at each month-end target date:
- **Where it acts.** After R1's level and gross limit, so the rest of the book keeps R1's weights and nothing is
  re-levered. The overlay replaces R1's trend gate on those four ETFs only. The gate is in [0, 1], so it would block
  every short. It also already carries a trend; keeping both would count trend twice.
- **The score.** $D_m$ of §0, unchanged: IEF's 12-month and 1-month signs, the policy path and inflation, equal weights.
  It is the value at the latest month-end on or before the target date.
- **Design A (long/flat):** multiplier $s^A = 1$ if $D_m > 0$, else $0$.
- **Design B (long/short):** multiplier $s^B = \operatorname{sign}(D_m) \in \{-1, 0, 1\}$.
- **Size is R1's.** The score chooses the direction only. $D$ is in $[-1, \tfrac23]$, so a multiplier of $D$ itself would
  hold at most two-thirds of R1's duration and mostly one-third. That would mix a size cut with the direction.

**How a short is held (DX146, one vendor).**
- When $s^B = -1$, IEF's and TLT's weights are held, at the same absolute size, as long positions in synthetic −1x
  funds. These are built from the same yfinance total-return series by §0's formula, with a fee of 0.95% a year.
- SHY and TIP are zero while short.
- There are no futures and no TBF/TBX data.
- **Stress:** B is run again with a fee of 1.45% a year (+0.50%).
- Costs, the gross limit, the tiers and the alarm are the bench's, unchanged.

**Leverage.** The overlaid books are shown as run. Each is also shown scaled by one constant to R1's realised volatility
over 2010-2021. That scaling is ex post and for display only, so a lower-risk book does not read as a worse one.

**Read for R1, A and B** (and B at the stress fee):
- **Excess over cash:** Sharpe and $t = \text{Sharpe}\sqrt{12}$, max drawdown, Calmar, worst month, monthly skew, and the
  mean of the worst 1% of days.
- **Rising-rate periods:** the book's return in R-1 to R-4 of §0.
- **Losing months:** the book's return in the months where R1's DURATION ETFs lost money, meaning the sum over the four
  of the held weight times the excess return was below 0.
- **Bond-bull stretches**, which show what the overlay gives up. The bounds are fixed now from the published record:
  - 2010-04 to 2010-08;
  - 2011-04 to 2012-07;
  - 2014-01 to 2016-07;
  - 2018-11 to 2020-07.

**Parameter neighbourhood** (RESEARCHER.md, owner 2026-12-16):
- **Grid:** the trend score's long lookback is 12 months; the neighbours are 6, 9, 15 and 18. The 1-month part, the
  policy score and the inflation score stay fixed.
- **Runs:** A and B are run at each lookback on the full book. These runs are sandbox, logged, uncounted, and
  descriptive only.
- **Luck line:** on the fast path (month-end weights held a month times excess returns, no tiers), random direction
  series replace $D$. Each is a two-state Markov chain with the flip rate of its lookback's $\operatorname{sign}(D)$, with
  500 draws and seed 156.
  - Statistic: the best Sharpe gain over R1 out of the five lookbacks.
  - Line: its 95th percentile.
  - The reading is a plateau, a spike or nothing, as in G155.

**Recommendation rule** (fixed now; the lead decides).
- **Spec**, when all hold for A or for B at the fixed 12-month lookback:
  - Calmar and max drawdown both better than R1's;
  - a Sharpe no lower than R1's by more than one SE;
  - the guard: ahead of R1 in at least 3 of the 4 rising periods, and still ahead in sum with the best period left out.
- **SE** is the paired SE of G144, $\sqrt{2(1-\rho)/12}$, with $\rho$ the daily correlation with R1. For $\rho$ = 0.9 it is
  0.13.
- **Otherwise:** close, or narrow to the part that holds, after the failure review (G132).
- **Power, stated now:**
  - Four rising periods, three of them inside the test years.
  - Twelve years, so a Sharpe gain of 0.13 is one SE.
  - The overlay changes one module of five, about a fifth of the book's risk under inverse volatility. Its effect on the
    book is diluted to about that share.

**Counting.** The three P7 looks of §4 are the only counted rows. The book runs, the stress runs and the neighbourhood are
sandbox entries (DX136), with `"trial": false`.
