# EDA plan — IDEA-061 hedging pressure across the CME commodity futures

*Written 2026-12-12 (research team, researcher `drawdown-leaders`, goal G103). Committed and pushed **before** any
data run of this card (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked
post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. No P7 look (§4).*
*What was seen before this plan.* Metadata only, no position value and no return of this card: the column names of
the three COT tables; for each contract market code below, its market name, its first and last as-of date and its
number of weekly rows (BZ's market starts 2011-10-18; ZO has 916 weekly rows against 1,069 for the other 19;
the TFF table is futures only); the root lists of the three CME chains and the ICE chain. Known from earlier work and
used to set some thresholds below (so those rows are partly confirmatory for 10 of the 20 roots):
[IDEA-073](../2026-12-07_eda_idea073_cot_hedging_pressure/)'s EDA on the same COT data for 10 of these commodities
as ETFs (legacy commercials net short in 7 of 10 markets; speculators mirror them at −0.93; 12-month rank
autocorrelation of its score 0.85; legacy against producer-merchant correlation median 0.685, WTI −0.255, natural
gas 0.238); G56's [breadth read](../2026-12-07_cme_ext_breadth/) (these 20 roots: 8.58 effective bets on monthly
returns after removing the cross-sectional mean, 2010-07 to 2021-12); [IDEA-067](../2026-12-02_eda_cross_asset_carry/)'s
carry EDA; and the pass-probability table (§4).

**Inputs.**

- *Positions:* CFTC Commitments of Traders, futures only, `official/positions/cftc_cot/native` (ingested by G61,
  signed off WARN 2026-12-07): the disaggregated report (from 2006-06-13) for producer/merchant/processor/user
  ($PM$), swap dealer ($SD$), managed money ($MM$), other reportable and non-reportable positions; the legacy report
  (read from 2006-06) for the commercial class the published papers use; the traders-in-financial-futures report only
  for the breadth count.
- *The 20 roots and their COT markets (code checked against the market name in P1):* energy CL 067651, NG 023651,
  HO 022651, RB 111659, BZ 06765T; metals GC 088691, SI 084691, HG 085692, PL 076651, PA 075651; grains and
  oilseeds ZC 002602, ZS 005602, ZW 001602, ZM 026603, ZL 007601, ZO 004603, ZR 039601; livestock LE 057642,
  HE 054642, GF 061641. These are every CME commodity root in the lake with prices from 2010-06 (G56's
  commodity set). Four classes, as listed.
- *Prices:* held-contract daily returns and the `curve_features` carry of the 20 roots from
  `databento/futures_chain/cme/1d` (CL NG GC SI HG ZC ZS ZW; signed off WARN 2026-10-28) and `cme_ext/1d` (the
  other 12; signed off WARN 2026-12-07), point in time. Returns through `continuous_returns(build_continuous(...))`
  (the FUT-KI-5 workaround used by the IDEA-065 and IDEA-067 EDAs). ES (cme) for the equity beta in P8.
- *Breadth count only (not in the score):* KE (cme_ext, prices from 2013-12-17, COT 001612); the ICE US softs CC
  073732, KC 083731, SB 080732, CT 033661 (`databento/futures_bars/ice/1d`, from 2018-12-26, close is the last
  trade, signed off WARN 2026-12-08); the CME financial roots with a TFF market: equity ES NQ YM EMD NKD RTY,
  rates ZT ZF ZN ZB UB TN ZQ SR3, currencies 6E 6J 6B 6A 6C 6S 6N 6M.
- *Regimes:* `equity_bear`, `dollar_rally`, `post_2021`, `vol_spike`, `high_vol` from
  `alpha_research/signals/regimes.py`.

**Definitions fixed here.**

- *When a report can be used (point in time).* Positions are as of a Tuesday and published the Friday after
  (Monday in a holiday week). A report is used from the first session on or after its as-of date plus 7 calendar
  days. Release dates are not in the files, so two federal shutdowns, when reports came out weeks late, get a wide
  window on purpose: reports as of 2013-10-01 to 2013-11-19 are used from 2013-12-02, and reports as of 2018-12-25
  to 2019-03-12 from 2019-03-25. Both dates are later than any catch-up release; they are assumptions, not read
  from a source.
- *Hedging pressure.* For root $i$ and report week $w$, from the disaggregated report:
  $HP_{i,w} = (PS_{i,w} - PL_{i,w}) / (PS_{i,w} + PL_{i,w})$, with $PS$ and $PL$ the producer/merchant short and
  long positions (all months). It runs from $-1$ (hedgers all long) to $+1$ (all short); positive means the hedgers
  are net short and should pay the longs. The card's sketch names this class; the legacy commercial class also
  holds swap dealers, which the thesis lists as a failure condition. $HP^{leg}_{i,w}$ is the same ratio from the
  legacy report's commercial positions, used only for comparison.
- *Net positions.* For each class $k \in \{PM, SD, MM, OR, NR\}$: $N^k_{i,w}$ = (long − short) / open interest.
  Spreading positions cancel; the five nets sum to zero.
- *Score.* $S_{i,t}$ = the mean of the 52 most recent usable weekly $HP_{i,w}$ at session $t$, the weeks counted on
  the calendar (364 days back from the latest usable report); missing when fewer than 46 of the 52 exist. The same
  rule as the card and IDEA-073. $S^{leg}$ is the same mean of $HP^{leg}$.
- *Month ends.* The last session of each calendar month on the union calendar of the 20 roots. A month end enters a
  cross-sectional row only with 15 or more scored roots.
- *Returns.* Daily held-contract returns; a monthly return compounds them and needs 15 days.
- *Carry rank (IDEA-067's definition).* The root's `curve_features` carry (annualised log gap between the first two
  legs) at each month end with 15 or more sessions in the month; its 12-month mean (10 of 12 needed) divided by
  the 252-session volatility of the root's returns (230 needed); ranked within class and centred. PL and PA are in
  metals here (IDEA-067 left them out).
- *Momentum.* 12-1: the compounded return from 252 to 21 sessions before the month end, on the root's own sessions.
  *Volatility:* 252-session standard deviation × $\sqrt{252}$. *Beta:* 252-session beta to ES's held-contract
  return.
- *Effective bets.* $(\sum \lambda)^2 / \sum \lambda^2$, $\lambda$ the eigenvalues of the correlation matrix of
  monthly returns, raw and after removing each month's cross-sectional mean.
- *Months and regimes.* A month is in a regime state when more than half of its sessions are.

## 1. Economic chain

- **Who:** producers and merchants who must fix the price of output they will sell (miners, farmers, refiners,
  merchants holding inventory) are net short futures in most commodities, whatever the expected return.
- **Pressure:** someone must hold the long they shed: speculators (managed money) or swap dealers laying off index
  investors' longs. They hold it only if paid, and the capital willing to do so is limited and leaves in crashes.
- **Trace:** the lean shows in the COT positions (hedgers short, speculators and swap dealers long, changes
  absorbed by them), in the curve (more backwardation where hedgers lean short), and it is not just last year's
  price, the carry rank or momentum read again.
- **Returns:** across commodity futures, the roots whose hedgers lean hardest short should earn more over the next
  month. Whether 20 roots from 2010 can show that is the breadth and power question (§4); this plan reads no forward
  return.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `physical_hedgers_are_net_short` | who | Producers who sell output forward make the producer-merchant class net short in most commodities most of the time | Share of report weeks 2006-06 to 2025-09 with $HP > 0$, per root (20) | 14 or more of 20 roots net short in 60% or more of weeks | fewer than 10 of 20 reach 60% | descriptive |
| `speculators_and_swap_dealers_absorb_hedging` | pressure | The hedgers' changes are taken by managed money and swap dealers, not by small or other traders | Per root, on weekly changes 2006-06 to 2025-09: absorbed share $\beta = \mathrm{cov}(-\Delta N^{PM}, \Delta N^{MM} + \Delta N^{SD}) / \mathrm{var}(\Delta N^{PM})$; median over 20; the correlations with $\Delta N^{MM}$ and $\Delta N^{SD}$ reported apart | median 0.7 or more | median under 0.5 | descriptive |
| `speculative_capital_leaves_in_crashes` | pressure | The capital that takes the long is limited and leaves in a crash | Pooled over 20 roots, change of $MM$ long over open interest across the 4 report weeks after a week holding a `vol_spike` session, against all other 4-week changes, 2006-06 to 2025-09 | lower by 0.01 or more after spikes | after-spike mean change no lower than the rest | descriptive |
| `lean_moves_across_roots` | pressure | The lean is not a fixed ordering of roots; otherwise a sort on it cannot be told from any other fixed trait of the roots | Month ends 2007-06 to 2025-09: 12-month rank autocorrelation of $S$ (mean over months); share of the variance of month-end ranks that lies between roots (each root's mean rank) | 12-month autocorrelation under 0.8 and between-root share under 0.7 | 12-month autocorrelation 0.9 or more, or between-root share 0.85 or more | descriptive |
| `lean_goes_with_the_curve` | trace | Net-short hedging comes with backwardation, without being carry read again | Month ends 2010-07 to 2025-09: cross-sectional rank correlation of $S$ with the month-end `carry`, median over months | between 0.1 and 0.6 | median 0 or below (no link), or 0.7 or above (carry read again) | descriptive |
| `lean_is_not_last_years_price` | trace | The lean comes from the hedgers' business, not from last year's price move (the Gorton-Hayashi-Rouwenhorst objection) | Month ends 2011-06 to 2025-09: cross-sectional rank correlation of $S$ with the root's return over the last 252 sessions, median over months | between −0.3 and 0.4 | absolute median 0.5 or more | descriptive |
| `lean_is_not_carry_or_momentum` | trace | The lean is information the base book's carry and trend ranks do not already hold | Month ends 2011-06 to 2025-09: `redundancy` of $S$ against IDEA-067's carry rank and 12-1 momentum; residual share (median over months) | residual share 0.6 or more | residual share under 0.4 | descriptive |
| `twenty_roots_are_enough_bets` | returns | The returns the score must rank are independent enough | Effective bets of the 20 roots' monthly returns after removing the cross-sectional mean, 2010-07 to 2021-12 (to 2025-09 reported); no score used | 8 or more | under 5 | descriptive |
| `lean_is_not_a_class_label` | returns | The sort ranks roots, not four asset classes (a class bet holds at most three bets) | Month ends 2007-06 to 2025-09: share of the cross-sectional variance of $S$'s ranks explained by the class labels, median over months; share of month ends whose top 7 hold 5 or more roots of one class | median under 0.5 | median 0.7 or more | descriptive |
| `producers_and_legacy_commercials_agree` | failure:commercial_mix | The legacy commercial class (the papers' hedgers) measures the same lean as the producer-merchant class | Per root, correlation of weekly $HP^{leg}$ with $HP$, 2006-06 to 2025-09; median over 20 and the number under 0.3; month-end rank correlation of $S^{leg}$ with $S$, median | median 0.7 or more and rank correlation 0.8 or more | median under 0.5, or 5 or more roots under 0.3 | descriptive |
| `lean_shrinks_after_2021` | failure:post_2021 | More index and trend capital absorbs hedging cheaply, so the leans narrow | Median cross-sectional standard deviation of $S$ in `post_2021` months (to 2025-09) over 2007-06 to 2020-12 months; $MM$ gross share of open interest before and after reported | ratio under 1.0 | ratio 1.0 or more | descriptive |
| `roots_fall_together_in_bear` | failure:equity_bear | In an equity bear market commodities fall together and the cross-section has less to sort | Mean pairwise correlation of the 20 roots' daily returns, 2010-06 to 2025-09, inside `equity_bear` months against outside | higher by 0.10 or more inside | difference under 0.05 | descriptive |
| `roots_fall_together_in_dollar_rally` | failure:dollar_rally | A dollar rally pushes dollar-priced commodities together whatever the hedging | The same correlation inside `dollar_rally` months against outside | higher by 0.05 or more inside | difference 0 or below | descriptive |

How the EDA's verdict on the card is read (fixed here):

- The mechanism is **supported** if `physical_hedgers_are_net_short` and `speculators_and_swap_dealers_absorb_hedging`
  hold and at least two of the three trace rows hold; **not supported** if either of those two is refuted, or
  `lean_is_not_carry_or_momentum` is refuted.
- The cross-section is **too thin** if `lean_moves_across_roots`, `twenty_roots_are_enough_bets` or
  `lean_is_not_a_class_label` is refuted.
- The published evidence **does not transfer** to the producer-merchant score if
  `producers_and_legacy_commercials_agree` is refuted.
- The other failure rows say when the cross-section has less to sort; they inform a conditioner and do not decide
  the verdict.

The recommendation to the lead (fixed here; the first that applies):

1. **narrow** — the who or pressure row is refuted over all 20 roots, but both hold within one class of five or more
   roots (60% of weeks net short in four of five roots or more, and absorbed share 0.7 or more): the card narrows to
   that class.
2. **close** — the mechanism is not supported, or the cross-section is too thin.
3. **spec** — supported, not too thin, and the pass probability re-read at the measured bets (§4) is 0.20 or more.
4. **conditioner** — supported and `lean_is_not_carry_or_momentum` holds, but the pass probability is under 0.20: the
   lean is kept as an input to the base book's commodity sleeve (a tilt or a gate), to be tested as a conditional
   test only when a slot and a conditional power read of 0.20 or more allow.
5. Anything else (rows undecided) — **close**, naming the undecided rows.

## 3. Standard panels

- **P1 signal and input audit** — required: COT coverage per root (weeks, gaps, duplicates, code and name
  continuity, the open-interest identity of the five classes); the 20 roots' price coverage, missing structure and
  sentinels; distribution, ACF and ADF of $HP$ and $S$; each root's score start; the breadth table (every lake root
  with both a COT market and prices, and from when).
- **P4 events, regimes and change over time** — required: the owner's event list on the cross-sectional mean and
  standard deviation of $S$ (anchors as in `events.yaml`); the cross-sectional standard deviation of $S$ by regime;
  252-session rolling mean and mean breaks of each root's $HP$.
- **P8 redundancy** — required: `redundancy` of $S$ against IDEA-067's carry rank, 12-1 momentum, 252-session
  volatility and the beta to ES, at month ends, with and without class dummies.
- **P2 linear relation** — not used: a regression of returns on $S$ over the same window says nothing about the
  premium, and a forward one is a predictive look.
- **P3 tails** — not used: the failure rows read the stress states directly.
- **P5 multi-asset rotation** — used (cross-sectional card): the 20 roots ranked by their past 21-session return,
  never by $S$: cross-sectional dispersion, rank persistence, leader tenure, rotation cycle of the tercile spread,
  PCA stability of the monthly returns.
- **P6 futures curve** — used (futures card): each root's month-end `carry`, the share of month ends in
  backwardation, for `lean_goes_with_the_curve` and the carry rank.

## 4. P7 predictive looks (counted; at most 3)

- none

Reason, from numbers fixed before any data: a look reads 2010-07 to 2021-12, 138 month ends. A rank correlation
across 20 names has a standard deviation of at least $1/\sqrt{19} = 0.229$ per date (more when the roots move
together), so the mean has a standard error of at least $0.229/\sqrt{138} = 0.0195$. At the card's expected IC of
0.015 the expected $t$ is at most 0.77, and at the papers' in-sample size (about 0.03) at most 1.54; a one-sided 5%
test would find the card's effect at most 19% of the time, before the BH adjustment in family `carry` (9 rows).
A look could not tell the expected effect from zero, and it would add a row to family `carry`.

**Power read (fixed here).** The pass probability of a screen of the card's sort, from the table of the current
rule set 3 at the card's written prior (IC 0.015, n_trials 12, cross-sectional), before any data: equity12 0.059,
track_a 0.171, theme104 0.245 (all overstated: n_trials 12 is past the studied 7). After the data, the measured
effective bets (`twenty_roots_are_enough_bets`, train window, after removing the cross-sectional mean) pick the
universe by G56's rule: at or below track_a's 4.96, track_a; between equity12's 5.14 and theme104's 10.49, the
smaller of their two probabilities; at or above 10.49, theme104. The same read at IC 0.03 is reported for context
and decides nothing.

## 5. Not covered

- Forward returns of the sort: no look (§4). What the lean would add to the base book's Sharpe, maximum drawdown,
  Calmar and tail is a book test; its gate rule is the owner's (DX107/DX108). This EDA reports only the rank overlap
  with carry and momentum.
- The short-horizon side of the same market (speculators paying hedgers for liquidity when they trade, Kang,
  Rouwenhorst and Tang 2020) is another payer and another card.
- Inventories (Gorton, Hayashi and Rouwenhorst's control) are not in the lake.
- KE, the four ICE softs and the financial roots enter the breadth count only: KE and the softs start too late for
  the training window, and the financial reports have no class of producers selling output forward.
- Prices before 2010-06 (the papers' samples) are not in the lake for these roots.
