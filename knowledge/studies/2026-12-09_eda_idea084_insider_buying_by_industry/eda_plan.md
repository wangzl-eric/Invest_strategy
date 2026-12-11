# EDA plan — IDEA-084 insiders buying across an industry flag it cheap

*Written 2026-12-09 (researcher event-flows, goal G89). Committed and pushed **before** any data run (DX42, design
§3a step 3), and before the SEC data is downloaded. Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look
reads the training period only, to 2021-12-31 (DX52). The EDA (G90) starts only after the owner signs off the SEC
data (data-verify rule 1).*

*Inputs.*
1. The SEC insider transactions data sets (Forms 3, 4 and 5 as filed, quarterly from 2006 Q1). Lake
   `official/positions/sec_insider/native` (built in G89, not yet signed off): tables `submission`,
   `reportingowner`, `nonderiv_trans`.
2. Each issuer's SIC code from EDGAR's company data, in the same dataset (table `issuer_sic`). It is today's
   code, not a dated history.
3. ETF daily total returns, lake yfinance `etf_bars`, for the 23 ETFs below and SPY.
4. Regime states from `alpha_research/signals/regimes.py`.

*What was already seen before this plan.* The SEC's data set page and its readme (tables, fields, transaction
codes, the quarterly posting rule), the universe config, and the hold map (counts only: all 23 carry the 30-day
hold). No insider filing, SIC code or ETF return has been read for this card.

**Fixed definitions (used by every row below).**

- *Universe, 23 ETFs.*
  - The 11 sectors: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, IYR, VOX.
  - The 12 industries: SMH, IGV, KBE, KIE, XBI, IHI, XHB, XRT, ITA, IYT, XOP, OIH.
  - KRE is left out because SIC cannot tell regional banks from the rest, so its score would equal KBE's. This
    changes the card's 24 to 23, decided here before any data.
- *Issuer to group.* `sic_map.yaml` in this folder, fixed with this plan. Each issuer has one sector and at most one
  industry, by its SIC code (first matching row wins). SPACs, ABS issuers and non-operating codes are excluded;
  unmapped codes are counted in P1 and dropped.
- *Filings counted.*
  - Form 4 originals only (`DOCUMENT_TYPE` = `4`). 4/A amendments and Forms 3 and 5 are counted in P1 and left out
    of the score: an amendment restates an earlier filing, and Form 5 is filed late.
  - A purchase event is an accession with at least one `NONDERIV_TRANS` row with `TRANS_CODE` = `P`,
    `TRANS_ACQUIRED_DISP_CD` = `A`, shares > 0 and price > 0. A sale event is the same with `S` and `D`.
  - At least one of the accession's reporting owners must have a relationship naming `OFFICER` or `DIRECTOR`. A
    filing by ten-percent owners alone does not count.
  - Grants (A), exercises (M, X, O, C), tax withholding (F), gifts (G) and every other code are left out of the
    score.
- *When a filing is known.* Its `FILING_DATE`. EDGAR dates a filing made after 17:30 ET on the next business
  day, but one made between the 16:00 close and 17:30 still carries that day's date. So a score at session $t$
  uses only filings with `FILING_DATE` on or before the session before $t$. The trade date is never used for
  timing.
- *Buying breadth.* At each month-end session $t$ (the last trading session of the month), for group $g$:
  $$b_{g,t} = \frac{\#\{\text{issuers in } g \text{ with a purchase event filed in the 3 months to } t\}}
  {\#\{\text{issuers in } g \text{ with any Form 4 filed in the 12 months to } t\}}$$
  It is undefined when the denominator is under 10.
- *Selling breadth.* $q_{g,t}$, the same with sale events. It is read apart and is not in the score.
- *Score.* The centred cross-sectional rank of $b_{g,t}$ across the ETFs with a value at $t$.
- *Returns.* Each ETF's total return over the next 21 sessions after $t$. The score at $t$ uses filings up to the
  session before.
- *Baselines named here.*
  - 12-1 momentum: the ETF's return from 252 to 21 sessions before $t$.
  - Industry short-term reversal: minus the ETF's return over the 21 sessions to $t$. Insiders buy after falls, so
    the score must not be reversal under another name.
  - The three screen baselines.
- *Prior effect, for the power row.* A cross-sectional rank IC of 0.03 a month (card prior).

## 1. Economic chain

- **Who:** officers and directors, who know their own firms best and buy with their own money under disclosure
  and trading-window limits. The payer is the investor who sold the industry down.
- **Pressure:** when an industry is priced below what its managers think, insiders across many of its firms buy at
  the same time. The breadth of buying across the industry rises above what independent firm-level noise would
  give.
- **Trace:** the buying breadth differs across industries more than chance allows. It rises after an industry has
  fallen, because the buyers are contrarian. Purchases are a small, deliberate share of all insider transactions,
  while sales are frequent and mostly liquidity.
- **Returns:** ETFs whose industries show broad insider buying beat the others over the next month. Sales carry
  little of that. The read must beat 12-1 momentum and must not be one-month industry reversal.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `buyers_are_officers_directors` | who | If the buying is insiders' informed bet, officers and directors file most open-market purchases | share of purchase accessions (code P, Form 4) with an officer or director among the owners, by year, 2006-2025-09 | ≥ 60% | < 40% | descriptive |
| `purchases_are_deliberate` | who | Open-market purchases are rare next to grants, exercises and sales | share of `P` among Form 4 non-derivative rows, and the count ratio of purchase to sale events, by year | P under 10% of rows; sale events outnumber purchase events | P over 25% of rows | descriptive |
| `breadth_beyond_chance` | pressure | Insider buying clusters by industry rather than falling on firms at random | each month, the cross-sectional sd of $b_{g,t}$ over the 11 sectors against the sd a binomial draw at the pooled rate gives with each group's denominator; median ratio over months | median ratio ≥ 1.5 | median ratio < 1.1 | descriptive |
| `buying_follows_falls` | trace | Insiders buy after the industry falls (contrarian) | pooled Spearman correlation of $b_{g,t}$ with the ETF's trailing 63-session return, within ETF (each ETF's own mean removed) | negative, ≤ −0.10 | ≥ 0 | descriptive |
| `selling_is_routine` | trace | Sales are frequent and less tied to prices | the same correlation for $q_{g,t}$; the month-to-month rank autocorrelation of $b$ and of $q$ | $q$'s correlation with past returns positive or near zero; $q$ more persistent than $b$ | — (description) | descriptive |
| `not_reversal_not_momentum` | returns (redundancy) | The score is not one-month reversal or 12-1 momentum renamed | pooled Spearman correlation of the score with industry reversal and with 12-1 momentum, month-end panel | both \|ρ\| ≤ 0.5 | either \|ρ\| > 0.7 (then the card is the baseline renamed: recommend close or narrow) | descriptive |
| `effective_breadth_and_power` | returns (power) | The test can tell the prior from noise | effective number of bets from the 23 ETFs' monthly-return correlation over training, $N_{\text{eff}} = (\sum\lambda)^2/\sum\lambda^2$; `lead power` at IC 0.03, n_trials 6, rule set 3, on the table at or below $N_{\text{eff}}$ (`equity12` under 18, `track_a` at 18 or more) | ≥ 0.20 | < 0.20 (no look is run; second attempt or close, theme stop rule) | descriptive |
| P7-1 | returns | Broad insider buying ranks next-month ETF returns | §4 | IC ≈ 0.03 | IC ≤ 0 | predictive |
| P7-2 | returns | Selling breadth carries little | §4 | IC ≈ 0, smaller than P7-1's | — | predictive |
| P7-3 | returns (secondary, market level) | Aggregate insider buying predicts the broad market | §4 | positive | ≤ 0 | predictive |
| `bear_buying` | failure:`equity_bear` | In bear markets insiders buy everywhere, early | mean $b$ and its cross-sectional sd in `equity_bear` months against the rest | level up, dispersion not up | — (description; the return side is not read outside P7) | descriptive |
| `spike_collapses_spread` | failure:`vol_spike` | A crash makes every industry buy, so the rank loses its spread | cross-sectional sd of $b$ relative to its mean, `vol_spike` months against the rest | lower in spikes | — (description) | descriptive |
| `planned_trades_share` | failure: 10b5-1 (not measurable in training) | Scheduled trades are not views | share of purchase events whose submission carries the 10b5-1 flag, 2023-2025-09 only | small (under 20%) | — (description; no flag before 2023) | descriptive |
| `small_firm_concentration` | failure: small firms vs cap-weighted ETF (not measurable as a regime) | Industry buying sits in small firms | per group and month, the share of purchase value (shares × price) from the top 10% of buying issuers by value, and the median purchase value | described | — (description) | descriptive |
| `published_fade` | failure:`post_2021` | The effect fades once crowded | P1 counts only: purchase events and breadth per year after 2021 against before | described | — (return side outside training is not read) | descriptive |

## 3. Standard panels

- **P1 signal and input audit** (required).
  - Rows, accessions and issuers per quarter.
  - Duplicate accession keys and 4/A, Form 3 and Form 5 shares.
  - Filing lag (filing date minus trade date) by year, and the share over two business days.
  - Missing and unmapped SIC codes by group.
  - Active issuers per group per month: the minimum, the median, and the months under 10.
  - The score's coverage per ETF, its distribution, and its month-to-month rank autocorrelation.
  - Sentinel prices and shares (zero, negative, absurd).
- **P4 events, regimes and change over time** (required).
  - Buying and selling breadth per year.
  - The owner's event list (anchors verified first), with the breadth around each event (2008-09, 2020-03).
  - Mean breadth and its cross-sectional spread by regime: `equity_bear`, `vol_spike`, `high_vol`, `post_2021`.
  - The effective breadth $N_{\text{eff}}$.
- **P8 redundancy** (required).
  - The score against 12-1 momentum, industry one-month reversal, and IDEA-072's within-class momentum rank
    where its classes cover these ETFs.
  - Selling breadth against buying breadth.
- **P5 multi-asset rotation** (used). The score's top and bottom thirds by month: which groups they hold and how
  often each group sits in each. This is the cross-sectional card's rotation view, descriptive only.
- **P2 linear relation** (not used). The card is a rank across groups, not a beta.
- **P3 tails** (not used). The tail read of a cross-sectional rank is the book's, at a screen.
- **P6 futures curve** (not used). There are no futures.

## 4. P7 predictive looks (counted; at most 3)

How every look is run:

- Each look is one signal-ledger row in family `value` (evidence `novel`), run through
  `knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31).
- Scores are sampled at month-end sessions; the horizon is 21 sessions.
- The run rule is fixed here: the looks run only if `effective_breadth_and_power` reads ≥ 0.20 at the prior.
  Otherwise none is run, and the card goes to its second attempt or closes by the theme's stop rule.
- Each look is run once.

- P7-1: does the buying-breadth score $b_{g,t}$ rank the 23 ETFs' next 21-session total returns, horizon 21 sessions, cross_sectional
- P7-2: does the selling-breadth score $q_{g,t}$ rank the same returns (read apart from buying; the thesis expects little), horizon 21 sessions, cross_sectional
- P7-3: does aggregate buying breadth (purchase-event issuers over active issuers across every mapped issuer, 3 months to $t$) predict SPY's next 63-session total return, horizon 63 sessions, time_series
