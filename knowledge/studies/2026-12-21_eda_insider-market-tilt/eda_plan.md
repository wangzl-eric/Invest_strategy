# EDA plan — IDEA-112 aggregate insider buying as a monthly tilt of the equity sleeve (G229)

*Written 2026-12-21 by researcher session rf-team-g160-bond-state, before any data run (DX42). Anything added
after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive rows about the filings read to the exploratory cutoff 2025-09-30. Every row that reads a
market return, and every P7 look, reads the training period only, to 2021-12-31 (DX52), so the months from 2022 stay
unseen for a final run.*

## 0. Known before any run, disclosed

- **IDEA-084's EDA (G90, 2026-12-12)** read the same filings by month and by industry, and its close memo reports
  market-wide patterns:
  - the share of firms with officer or director buying rose from 0.25 (2008-09) to 0.34 (2008-12), and from 0.16
    (2020-02) to 0.30 (2020-03), peaking at 0.34 in 2020-05;
  - it averaged 0.26 in bear-market months against 0.19 otherwise, and 0.24 against 0.19 when volatility was high;
  - purchase filings thinned: 952 a month from 2022 to 2025-09 against 1,354 from 2006 to 2021;
  - 45% of officer and director sale filings that answer the 10b5-1 box name a plan, against 4% of purchases;
  - the top tenth of buying firms make 84% of the purchase dollars.
- Those patterns suggested this card. **2008 and 2020 therefore cannot count as evidence for it**: the decision rules
  in §6 are read with 2020 removed as well as with it, and the score's 36-month base starts after 2008 (§1).
- IDEA-084's EDA never set the market-wide share against a later market return (its look P7-3 was not run). No
  return of SPY has been read against an insider measure in this repo.
- **Published, checked against the papers** (card IDEA-112, evidence table), read before this plan was written:
  - Lakonishok & Lee (2001, full text) find the market-level effect at a **12-month horizon**, with "little
    explanatory power" at 3 months; it is marginal once the prior 24 months' return is controlled (Newey-West $t$
    2.09), and weak and not significant in large firms.
  - So the counted look reads **12 months** ahead, not 3, and reports the slope with that control. SPY is the large-firm
    half; IWM is shown beside it, not counted.
  - Every published US sample ends before 2006, except one post-2002 abstract (Malliouris et al., 2003 to 2017, a
    positive association). Our 2006 to 2021 data are post-publication and after the two-business-day filing rule.

## 1. Objects and definitions

- **Filings.** `official/positions/sec_insider/native` through `load_insider`, with IDEA-084's filters unchanged
  (its `checks.py`: `form4_rows`, `form4_filings`, `officer_director`, `qualifying`):
  - Form 4 originals (document type 4), non-derivative rows;
  - a **purchase** is code P, acquired, shares > 0 and price > 0; a **sale** is code S, disposed, same filters;
  - an event counts when at least one reporting owner is an officer or a director.
- **Dating.** Each filing is dated by its filing date **plus one session**: a filing made after the close is known
  at the next session.
- **Breadth.** At each month-end session $t$:
  $b_t = \dfrac{\#\{\text{issuers with} \ge 1 \text{ purchase filing dated in } (t - 3\text{ months}, t]\}}{\#\{\text{issuers with any Form 4 dated in } (t - 12\text{ months}, t]\}}$.
  - The sale breadth $b^S_t$ is built the same way with sale filings. It is read apart and is not in the score.
  - The first $b_t$ is at the end of 2006-12 (the data sets start in 2006 Q1; the denominator needs 12 months).
- **Score.** $s_t = \text{clip}\big((b_t - \bar b_{t})/\sigma_{b,t}, -2, 2\big)$, where $\bar b_t$ and
  $\sigma_{b,t}$ are the mean and standard deviation of the 36 month-end values $b_{t-35}, \dots, b_t$.
  - It compares the market's buying with its own past, the fix IDEA-084's close memo named.
  - The first score is at the end of 2009-11. Training scores run to 2021-12: **146 month ends**.
- **Multiplier.** $m_t = 1 + s_t/4$, from 0.5 to 1.5, mean near 1.
- **Holding period.** The weight set at month end $t$ is held from the close of session $t+1$ to the close of the
  session after the next month end. One session is skipped, so the engine's next-open fill is never ahead of the
  return.
- **Returns.** SPY's daily total return (`yfinance/bars/etf_us/1d`, `ret_total`) less cash (FRED DTB3 via
  `load_cash`), compounded over each holding period.
- **Books.**
  - The **constant hold**: SPY at weight 1.
  - The **tilt book**: SPY at weight $m_t$.
  - The **tilt's own return**: the tilt book minus the constant hold, $(m_t - 1)$ times SPY's excess return.
  - The **sleeve form** (shown, not judged): the same $m_t$ on the base book's equity sleeve (SPY, IWM, EFA, EEM, EWJ
    in proportion to one over their 63-session volatility, as in M-010).
- **Costs.** $|m_t - m_{t-1}|$ times 2 bp per side, the floor of screen rule set 3 (SPY's measured spread is below
  it). 2x is shown.
- **符号说明:** $b_t$ is a share of issuers; $s_t$ is in standard deviations; $m_t$ multiplies a weight; $t$ is a
  month-end session.

## 2. Economic chain

- **Who:** officers and directors who buy their own firm's shares on the open market with their own money.
- **Pressure:** they buy after the market falls, when other investors sell on fear, redemptions or risk limits.
- **Trace:** the breadth of buying moves with the market's price of risk, beyond what past prices alone say, and
  its movements are not driven by changes in who files.
- **Returns:** months of unusually broad buying are followed by higher market returns; a sleeve tilted toward them
  earns more than the constant hold, without a deeper fall.

## 3. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `buyers_are_insiders` | who | The purchases are deliberate bets by officers and directors, not plan trades | Share of qualifying purchase filings by officers or directors, by year; share of purchase filings with the 10b5-1 box ticked, 2023 to 2025-09 | most purchase filings by officers or directors; a small 10b5-1 share | under half by officers or directors | descriptive |
| `buying_follows_falls` | pressure | Insiders as a whole buy after the market falls | Spearman of $b_t$ with SPY's return over the 3 and 6 months to $t$ (training) | negative | positive | descriptive |
| `not_only_price` | trace | The score carries more than the past price | Spearman of $s_t$ with SPY's trailing 6-month return and with SPY's drawdown from its 12-month high (training) | between −0.3 and −0.8 | below −0.8 (the score is a price signal) | descriptive |
| `not_a_filer_count` | trace | The score moves with buying, not with the number of filers | Correlation of $s_t$ with the same score built on the numerator alone (purchasing issuers); a linear trend's share of $b_t$'s variance, to 2025-09 | correlation above 0.7; trend share under half | correlation under 0.5 | descriptive |
| `sales_mirror` | trace | Sales carry the opposite view, weaker | Spearman of $b_t$ with $b^S_t$; $b^S_t$ against SPY's trailing 6-month return (training) | negative with each other; sales rise after gains | — | descriptive |
| P7-1 | returns | A high score is followed by a higher market return over the next 12 months | §5 | slope > 0 | §6 | predictive |
| P7-2 | returns | The tilt book earns more than the constant hold, net of costs | §5 | mean > 0 | §6 | predictive |
| `episodes` | failure: `vol_spike` | In a crash buying jumps while volatility still rises, so the tilt adds risk at the wrong time | §4 | — | §4 | descriptive |
| `early_in_bears` | failure: `equity_bear` | Insiders buy too early in a long fall | The tilt's own return and $s_t$ in months that start in `equity_bear`, against the rest (training) | negative in the state | (it sizes the failure) | descriptive |
| `easy_money` | failure: `qe_expanding` | When easy money lifts everything, insiders' caution says nothing | The tilt's own return in months that start in `qe_expanding`, against the rest (training) | smaller in the state | (it sizes the failure) | descriptive |
| `measure_drift` | failure: `post_2021` | The forms change what a filing holds, so the measure drifts | Filings a month, purchasing and filing issuers, $b_t$ and $s_t$, 2022 to 2025-09 against 2010 to 2021 (no return read after 2021) | the score stays centred; $b_t$ falls | — | descriptive |
| `plan_trades` | failure: not measurable (10b5-1 before 2023) | Scheduled buying is not a view | Share of purchase filings with the 10b5-1 box, 2023 to 2025-09, and the score built without them over those months | a small share; the score barely moves | — | descriptive |

## 4. Episodes: the tilt in falls

Each episode is read on the tilt book against the constant hold (training): the extra return of the tilt, and its
largest fall inside the window. The months are known falls, fixed here before any data:

| episode | window | why |
|---|---|---|
| E1 | 2011-07-22 to 2011-10-03 | the US downgrade and the euro crisis |
| E2 | 2015-08-17 to 2016-02-11 | the yuan devaluation and the oil collapse |
| E3 | 2018-09-20 to 2018-12-24 | the fourth-quarter fall |
| E4 | 2020-02-19 to 2020-03-23 | the Covid crash (seen in IDEA-084's EDA, so it sizes risk only) |

What decides (fixed now):
- **Deeper falls:** the tilt book's largest fall in training is deeper than the constant hold's by more than a
  fifth (for example −40% against −33%). Then the tilt adds risk where the book can least take it.
- **The 10% line** (DX160) belongs to the whole base book, not to this sleeve: the EDA reports the sleeve form's
  largest fall beside the constant sleeve's, and decides nothing on it.

## 5. P7 predictive looks (counted; at most 3)

**Setup for every look:**
- One signal-ledger row each, family `value`, evidence `novel`, card IDEA-112.
- Run through `knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31),
  `scope="time_series"`, `pooling="single"`, on month-end rows.

**The looks:**
- **P7-1:** the slope of SPY's excess return over the 252 sessions after the skipped session on $s_t$.
  - No forward return may pass 2021-12-31, so the rows run from 2009-11 to about 2020-12: about 134 month ends,
    eleven years of overlapping 12-month windows, so about eleven independent observations. The plan says so before
    any data: a true effect of the published size can easily fail to show here.
  - The returns overlap by eleven months, so the statistic is replaced for that call only by the slope with a
    Newey-West $t$ at lag 12 (in months), as in IDEA-109's looks.
  - It also reports: the slope with SPY's prior 24-month return as a second regressor (Lakonishok & Lee's control);
    the same slope on IWM (small firms, shown, not counted); the slope at 63 sessions; the slope without
    2020-02 to 2020-06; and the two halves (to 2015-12, from 2016-01).
- **P7-2:** the mean monthly return of the tilt's own return, $(m_t - 1)$ times SPY's excess return, net of 1x
  costs.
  - The statistic is replaced for that call only by the monthly mean and its Newey-West $t$ at lag 1.
  - It also reports gross and 2x costs, the same without 2020-02 to 2020-06, and the two halves.

- P7-1: does the 36-month z-score of the market-wide breadth of officer and director open-market purchases predict SPY's excess return over the next 252 sessions after a skipped session, on month-end rows, horizon 252 sessions, time_series
- P7-2: does the equity tilt (SPY at one plus the clipped score over four, minus SPY at one) earn a positive mean monthly return net of 1x costs over the training months, horizon 21 sessions, time_series

(The look line format says "sessions": for P7-2 the statistic is the monthly mean of a month-held position.)

## 6. What the EDA will recommend (fixed now; the lead decides)

**spec** (a conditioner test on the base book's equity sleeve), when all hold:
- P7-1's slope > 0 with $t \ge 2.0$ after the family's BH adjustment, and > 0 without 2020-02 to 2020-06;
- P7-2's mean > 0 with $t \ge 1.65$, and > 0 without 2020-02 to 2020-06;
- `not_only_price` not refuted;
- §4 "deeper falls" not met.

**close** when any of:
- P7-1's $t < 1.0$;
- P7-2's mean ≤ 0 net of 1x costs;
- `not_only_price` refuted: the score is a price signal, and the base book already has a trend gate and IDEA-052's
  spike buying to test that idea;
- the result exists only with 2020 (both looks' signs flip without 2020-02 to 2020-06).

**narrow** when:
- P7-1 has $1.65 \le t < 2.0$; or
- the edge lives in one state that a failure row names (for example only outside `equity_bear`). The narrowing is a
  new card.

**Otherwise** ($1.0 \le t < 1.65$): narrow, with a failure review before any close (G132).

## 7. Standard panels

- **P1 signal and input audit** (required):
  - filings a month, purchasing, selling and filing issuers a month, by year;
  - $b_t$, $b^S_t$ and $s_t$ over time, to 2025-09;
  - the share of issuers moved by the one-session dating lag;
  - SPY's missing sessions, and the holding periods' first and last sessions.
- **P2 linear relation** (used): the binned forward 252-session return of SPY by score fifth (training), shown beside
  P7-1.
- **P3 tails** (used): the tilt's own return, its five worst months, its skew; the tilt book's largest fall against
  the constant hold.
- **P4 events, regimes and change over time** (required):
  - the score over time with the episodes of §4;
  - every proxy of the thesis with months per state;
  - the score's autocorrelation at 1, 3 and 12 months.
- **P5 multi-asset rotation:** not used, one weight.
- **P6 futures curve:** not used, no futures.
- **P8 redundancy** (required): the correlation of the tilt's own monthly return (training) with:
  - SPY's excess return;
  - SPY's trailing 6-month return (a reversal or momentum read);
  - the recorded base book M-010's monthly return, if its saved series covers the months;
  - IDEA-052's spike-buying return, if a saved series exists.

## 8. Output and what is not done here

- **Output:**
  - `eda.md` (sections 1–8, and the failure review if the recommendation is close), `eda_results.json`,
    `p7_looks.json` if a look runs;
  - the owner's page: ONE HTML report in Chinese (DX167, DX173), with the tilt book's curve drawn by
    `knowledge.shared.book_chart` (models added to the lineage registry first).
- **Not done here:**
  - no spec, no screen, no trial beyond the counted looks;
  - no market return after 2021-12-31 is read; the filings are read to 2025-09-30;
  - nothing after 2025-09-30 is read.
