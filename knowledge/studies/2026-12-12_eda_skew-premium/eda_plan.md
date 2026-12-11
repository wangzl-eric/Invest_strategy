# EDA plan — IDEA-058, futures form: the skewness premium within asset class on the CME roots

*Written 2026-12-12 by researcher etf-pairs-rv (plan G104, theme futures-premia-2). Committed **before** any
data run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post hoc,
never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look
reads the training period only, to 2021-12-31 (DX52).*

The card's first EDA (2026-11-30, [folder](../2026-11-30_eda_idea058_neg_skew/)) read the ETF form: a skew
rank across 18 ETFs of five classes. Its pressure link (volume after up-jumps) and its returns link (same-window
skew against Sharpe) were refuted, and both triages closed the ETF form on breadth. The published premium is a
sort **within** each asset class on futures (Fernandez-Perez, Frijns, Fuertes & Miffre 2018 for commodities;
Baltas & Salinas 2019 for equity index, bond, currency and commodity futures). Since 2026-12-07 the lake holds 39
CME roots across the four classes, signed off, so this EDA reads the form the papers test.

## 0. Data, universe and the score (fixed before any data run)

**Inputs** (each signed off in `docs/data/DATA_TRACKER.md`):

| dataset | used for | sign-off |
|---|---|---|
| `databento/futures_chain/cme/1d` | settles, open interest of the original 15 non-micro roots | WARN, 2026-10-28 |
| `databento/futures_chain/cme_ext/1d` | the 23 extension roots (G56, DX88) | WARN, owner 2026-12-07 |
| `databento/futures_chain/cme_fx/1d` | the six currencies with serial months | WARN, owner 2026-12-07 |
| `official/positions/cftc_cot/native` (legacy report) | the who row only: small-trader positions of 10 commodities | WARN, owner 2026-12-07 |

**Not used: ICE** (`databento/futures_bars/ice/1d`, signed off 2026-12-08). Its sign-off scope reads "fit for
carry from two traded-cycle contracts on the same date; not for returns against settle-based series", and its
close is the last trade of the UTC day, not a settlement (ICE-KI-2). Skewness and forward returns are returns, and
a within-class rank would set ICE last-trade returns against CME settle returns. The ICE bars also start
2018-12-26, so a 252-session skew exists only from about 2019-12: 24 training months. No data is substituted.

**Universe: 38 roots** = G56's 39 roots with full history (`2026-12-07_cme_ext_breadth/results.json`, set
`d_all`) less ZQ. ZQ is the 30-day fed funds future, a money-market rate and not a government bond future;
Baltas & Salinas' bond class holds bond futures only.

**Four classes, as the papers group them** (the lake's own classes in brackets):

| class | roots | n |
|---|---|---|
| commodity | energy (CL, NG, HO, RB, BZ), metals (GC, SI, HG, PL, PA), agriculture (ZC, ZS, ZW, ZM, ZL, ZO, ZR), livestock (LE, HE, GF) | 20 |
| equity | ES, NQ, YM, EMD, NKD | 5 |
| rates | ZT, ZF, ZN, ZB, UB | 5 |
| fx | 6E, 6J, 6B, 6A, 6C, 6S, 6N, 6M | 8 |

Fernandez-Perez et al. sort all commodities together, and Baltas & Salinas treat commodities as one class, so the
lake's four commodity sectors are pooled. Whether the commodity rank is only a sector sort is checked
(`not_a_fixed_ordering`, P5).

**Returns.** Each root's daily return is `continuous_returns(build_continuous(prices, liquidity, spec))` from the
lake (`alpha_research/quant_data/futures/returns.py`): the simple return of the contract held overnight, defined on
roll days and through CL's negative settle of 2020-04-20, point in time. From 2010-06-01.

**Score (the published window).** Skewness of each root's daily **simple** returns over its own last 252
sessions (at least 230 returns), as the sample skewness of `pandas` `rolling.skew` (the adjusted Fisher–Pearson
coefficient), and the score is **minus** that skewness. The window is the papers' 12 months of daily returns:
Fernandez-Perez et al. (2018) sort commodities on skewness estimated from the past 12 months of daily futures
returns (working paper SSRN 2671165, as its own text is described in search excerpts; the full text could not be
fetched, a bot wall, and one later paper describes their skewness as built from monthly observations, so this is
not verified against the paper itself); Baltas & Salinas (2019) use daily returns over the last 12 months with
monthly rebalancing (secondary summaries; the paper's robustness varies the window). Simple returns, not the card's log returns: a log return is not
defined at CL's 2020-04-20 return (P1 reports that day and CL's skew with and without it).

**Within-class rank.** On each date, the score's rank inside its class, centred and scaled:
$w = (r - (n+1)/2)/(n-1)$, in $[-0.5, 0.5]$, for classes with at least 3 scored roots; a date counts only when at
least 20 roots are scored. This is the within-class rank of the carry EDA (IDEA-067, G66), so the two ranks
compare directly. Descriptive rows read month-ends (the last session of each month on the union calendar),
2011-06 to 2025-09.

**Overlap scores** (P8): carry = IDEA-067's score as the carry EDA built it (12-month mean of month-end carry
over trailing 252-session volatility; `2026-12-02_eda_cross_asset_carry/checks.py`), 12-month momentum (the
252-session compounded return), and trailing 252-session volatility, each ranked within class the same way.

**Regimes** from `alpha_research/signals/regimes.py` via `load_regimes`: `vol_spike`, `equity_bear`, `post_2021`.
A month is "in" a state when more than half its sessions are; "with a day" when any session is.

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** buyers with a taste for lottery-like payoffs (small, often retail, traders) want the futures whose
  returns jump up now and then; holders who cannot sit through a sudden drop (drawdown-limited funds, hedgers)
  shed the futures that fall sharply now and then.
- **Pressure:** that demand bids up the positively skewed futures and leaves the negatively skewed ones cheap;
  new positions pile in after an upside jump.
- **Trace:** realised skewness is a lasting trait of each future inside its class (not one day's noise), and it
  is not carry, momentum or volatility under another name.
- **Returns:** inside each class, the futures with the most negative trailing skew earn more over the next month
  than those with the most positive skew.

## 2. Implications

One row at least per link and per failure condition of the thesis (four). `check` is the function name in
`checks.py`; `tier` is `descriptive` or `predictive` (a predictive row is a P7 look, §4). "Within-class
Spearman" means a Spearman correlation across the roots of each class with at least 3 names, pooled over the
classes on the date (both inputs centred within class), then the median over month-ends.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `small_traders_hold_positive_skew` | who | "If lottery buyers are behind it, small traders hold more of the positively skewed commodities" | COT legacy, the 10 commodities IDEA-073's EDA mapped (GC, SI, HG, PL, PA, CL, NG, ZC, ZS, ZW; same codes and old-code joins); non-reportable net long / open interest from the latest report whose as-of Tuesday + 7 days is on or before the month-end; each month-end, Spearman across the 10 of skewness (not minus) with that share; median over months, share of months above 0, NW t of the mean (lag 12). The same for non-commercials is reported, not tested | median +0.1 to +0.3 | median $\le 0$ | descriptive |
| `oi_grows_after_up_jumps` | pressure | "Buyers pile in after an upside jump: open interest grows more after up-jumps than after down-jumps" | All 38 roots. Jump day: return above $+3\sigma$ or below $-3\sigma$, $\sigma$ the trailing 252-session sd to the day before. Open interest = the sum over the root's contracts (liquidity view). Abnormal growth = $\log OI_{t+5} - \log OI_t$ less the root's median 5-session log change over the 252 sessions before $t-5$. Mean after up-jumps minus mean after down-jumps, pooled over roots; Welch $t$ | +0.5 to +3 percentage points | difference $\le 0$ | descriptive |
| `skew_is_a_lasting_trait` | trace | "Skew is a lasting trait of each future, so buyers can see and pay for it" | Within-class rank of the score at month-end $t$ against $t-12$ (non-overlapping 252-session windows): within-class Spearman, mean over pairs, NW t (lag 12); lags 1, 3, 6, 12, 24 reported (lags below 12 overlap mechanically) | 12-month mean 0.2–0.5 | 12-month mean $\le 0.1$ | descriptive |
| `skew_not_carry_or_momentum` | trace | "The score is skew, not carry, momentum or volatility under another name" (P8, P6) | Within-class Spearman of the score with carry (IDEA-067's score), 12-month momentum and 252-session volatility; and per month-end an OLS across roots of the score's within-class rank on the three within-class ranks: the residual share $1-R^2$, median over months | each $\lvert\text{median}\rvert < 0.3$; residual share $\ge 0.6$ | any $\lvert\text{median}\rvert \ge 0.5$, or residual share $< 0.4$ | descriptive |
| `within_class_bets` | returns | "The 38 roots hold enough separate bets inside their classes for a rank to work" | G56's weekly count (code of the carry EDA's `wc_bets`): weekly (W-WED) returns 2010-07-01 to 2021-12-31, z-scored per root, less the week's class mean; participation ratio of the covariance's eigenvalues. Reported with the power rule of §6 | 10–20 bets | under 5 | descriptive |
| `p7_within_class_ic` | returns | "Inside each class, the most negatively skewed futures earn more over the next month" (P7-1) | `predictive.run_look`: month-end within-class rank of the score against the next 21 sessions' within-class relative return (§4), cross-sectional rank IC, training period only (to 2021-12-31) | mean rank IC 0.010–0.020, positive | mean rank IC $\le 0$ | predictive |
| `p7_beyond_carry_momentum` | returns | "Part of it is not in carry or momentum, so it adds to the base book" (P7-2) | `predictive.run_look`: per month-end, the residual of an OLS across roots of the score's within-class rank on the within-class ranks of carry and 12-month momentum (with intercept; roots holding all three; at least 20), against the same forward return, training period only | mean rank IC positive, about half of P7-1's or more | mean rank IC $\le 0$ | predictive |
| `p7_commodities` | returns | "Among commodities alone, where the published evidence is strongest, the most negatively skewed earn more" (P7-3) | `predictive.run_look`: month-end rank of the score among the 20 commodity roots (at least 10 scored) against the next 21 sessions' return relative to the commodity mean, training period only | mean rank IC 0.015–0.030 | mean rank IC $\le 0$ | predictive |
| `negative_skew_is_crash_exposure` | failure:equity_bear | "The negatively skewed futures are the ones that fall with an equity crash, so the long side loses together in a bear market" (P3) | Each month-end, each root's tail beta to ES over its trailing 252 sessions: OLS slope of the root's return on ES's on the days ES's return is in its own lowest decile of the window (ES itself left out). Within-class Spearman of skewness (not minus) with that tail beta. Reported beside it: the 1-month within-class rank autocorrelation in `equity_bear` months against other months | median $-0.1$ to $-0.4$ | median $\ge 0$ | descriptive |
| `one_day_sets_the_skew` | failure:vol_spike | "In a volatility shock one day sets the trailing skew, so the ranking is noise" | Each root and month-end: the largest single day's share of $\sum \lvert r-\bar r\rvert^3$ over the trailing 252 sessions; the median over roots per month; mean inside months with a `vol_spike` day over mean outside. And the 1-month within-class rank autocorrelation inside against outside | share ratio $\ge 1.1$ and persistence lower inside | share ratio $< 1.1$ **and** persistence difference $\ge 0$ | descriptive |
| `dispersion_after_2021` | failure:post_2021 | "After publication the effect is traded away: the within-class spread of skew or its persistence falls" | Median over classes of the within-class interquartile range of the score, `post_2021` months over earlier months; the 12-month within-class rank autocorrelation after against before | a fall in either | the IQR ratio $\ge 1$ **and** the later 12-month persistence not lower (this only means no sign of arbitrage, not that a premium survives) | descriptive |
| `not_a_fixed_ordering` | failure:static_allocation | "The within-class ranking is not a fixed ordering, so a return would not be a static allocation" (thesis condition 4: a property of the signal, checked on the signal alone) | Share of the variance of the month-end within-class rank explained by each root's own mean rank (fixed per-root effect); inside commodities, the share explained by the four sector means is reported | fixed per-root share $< 0.5$ | fixed per-root share $\ge 0.5$ | descriptive |

## 3. Standard panels

- **P1 signal and input audit** — required: coverage per root (first return, first score, scored month-ends,
  sessions missing against the root's own span); the five largest absolute daily returns of each root with their
  dates and whether the date is a roll of the continuous series; CL's 2020-04-20 return and CL's skew with and
  without that day; the score's distribution per class.
- **P4 events, regimes and change over time** — required: the within-class interquartile range of the score by
  month and class; rank persistence by regime (rows `one_day_sets_the_skew`, `dispersion_after_2021`,
  `negative_skew_is_crash_exposure`); the score of each class around 2014-11 (oil), 2020-03 (COVID), 2020-04 (CL
  below zero) and 2022 (hiking).
- **P8 redundancy** — required: row `skew_not_carry_or_momentum` (carry, momentum, volatility).
- **P2 linear relation (beta ± NW SE)** — not used: a cross-sectional card has no single target series.
- **P3 tails (exceedance correlation, tail beta)** — used: the tail beta to ES of row
  `negative_skew_is_crash_exposure`.
- **P5 multi-asset rotation** — used (cross-sectional card): leader tenure (months a root stays in its class's top
  third of the score, median by class) and each commodity sector's share of the commodity top and bottom thirds
  against its share of names.
- **P6 futures curve** — used (futures card): the score against the curve is the carry overlap of row
  `skew_not_carry_or_momentum`, reported for the commodity class on its own as well (the theory of storage ties
  low inventories to both backwardation and upside spikes, so skew and carry may move together there).

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in the card's family (`defensive_vol`, evidence `novel`; BH and n_trials). A
look reads the training period only: the tool cuts the score and the returns at 2021-12-31 and refuses a later
clock (DX52). Scores are month-end rows from 2011-06; the forward return is the next 21 sessions'.

The return a look reads (written now, before any look): each root's daily return less the equal-weight mean of
its class's roots that traded that day, divided by the root's trailing 252-session daily standard deviation to
the day before, times 1% (so each root carries the same risk, as the papers combine class portfolios at equal
volatility, and a pooled rank is not ruled by the energy roots); a session the root did not trade counts 0 inside
its own span. P7-3 uses the commodity class only.

- P7-1: does minus the 252-session skewness, ranked within each of the four asset classes (commodity, equity, rates, fx) across the 38 CME roots, rank the next 21 sessions' within-class relative return (mean rank IC at month-ends), horizon 21 sessions, cross_sectional
- P7-2: does the part of that within-class skew rank not explained by the within-class carry rank (IDEA-067's score) and 12-month momentum rank rank the same forward return (mean rank IC at month-ends), horizon 21 sessions, cross_sectional
- P7-3: does minus the 252-session skewness ranked within the 20 commodity roots alone rank the next 21 sessions' return relative to the commodity mean (mean rank IC at month-ends), horizon 21 sessions, cross_sectional

A later spec's honest `n_trials` is at least 4 (three looks + itself).

## 5. Decision rules (written before any data run)

The recommendation in `eda.md` §8 follows these rules; a result outside the plan is post hoc and changes none.

1. **spec** — P7-1's mean rank IC $\ge 0.015$ and P7-2's $> 0$, and the power of §6 at the written prior is
   $\ge 0.20$ (or the card says what could raise it).
2. **narrow** (to the commodity class) — P7-1 below 0.015, P7-3 $\ge 0.015$, and the power of §6 for the
   commodity class alone $\ge 0.20$.
3. **close** — otherwise: either the effect is not in the training data at the prior's size, or it sits only in
   carry and momentum, which the base book already holds, or no form clears 0.20.
4. **conditioner** is not expected: a skew tilt inside the base book's sleeves would be its own card, and is
   proposed as one only if `negative_skew_is_crash_exposure` holds while the returns rows fail.

## 6. Prior and power

**Written prior (DX23).** (1) *Expected effect:* Baltas & Salinas (2019) report gross within-class long-short
Sharpe ratios of 0.39 (19 equity index futures), 0.44 (9 bond), 0.00 (9 currency) and 0.57 (24 commodity), as
given in secondary summaries; through $IC \approx SR/\sqrt{12N}$ that is a monthly IC of about 0.026, 0.042, 0 and
0.034. Fernandez-Perez et al. (2018) report about 8% a year long-short in commodities. Our classes are narrower
(5 equity, 5 rates, 8 fx, 20 commodity) and more alike (four US equity indices, five US Treasury tenors), our
sample (2011–2021 in training) runs partly past both papers' samples (Baltas & Salinas end in 2017;
Fernandez-Perez et al. were published in 2018), and published anomalies fade after publication (McLean & Pontiff
2016, about 58% on average). Our estimate: pooled within-class rank IC
0.010–0.020, central **0.015**; commodities alone 0.015–0.030. Full published strength is about 0.03.
(2) *Power:* the rule of the carry EDA (G66, G82), so the two cards compare: weekly within-class bets $b$ from
`within_class_bets`; $B_{eq} = b \times T_w / 257$, $T_w$ the scored month-ends to 2025-09 and 257 the
non-overlapping periods of the UP-26 tables; the table read is the largest of theme104 (10.49 bets), equity12
(5.14) and track_a (4.96) that $B_{eq}$ reaches. The power is `python -m alpha_research.lead power --test screen
--scope cross_sectional --universe <table> --ic 0.015 --n-trials 4` (rule set 3, current). Before any data
(2026-12-12): at IC 0.015 it is **0.059** on equity12 and **0.245** on theme104; at 0.03, 0.175 and 0.675. The
breadth decides between them. P7-1's own standard error gives a second read ($t$ expected at the prior =
$0.015 / SE$). (3) *One-sign check:* within-class ranks cancel each class's shared drift, and the forward return
of the looks is relative to the class mean. (4) *Prior art:* VERDICT-016 (small cross-sections), the card's two
triages and its first EDA (ETF form), IDEA-067's within-class carry EDA on the same roots (read 0.175, closed on
breadth), SCREEN-008 in family `defensive_vol`.

## 7. What this EDA does not do

No recorded screen, condition test or review (no trial slot). No ICE data (§0). No data purchase. The card's
`blocked by:` line is updated: the within-class futures form is testable on the 38 CME roots in the lake; the
remaining gaps (equity and rate classes of 5 names each, history from 2010-06, CME histories frozen at
2026-10-23/26) are named there.

## 8. Amendment, 2026-12-12 (before any check ran and before any P7 look)

Read in the P1 audit of the calendar, before any statistic of the score or of returns after it was computed.
Nothing else in §0–§7 changes, and the three P7 questions stay as declared.

1. **Returns are indexed by their session.** The lake dates each continuous return by when its settle became
   available: most Friday settles carry the following Sunday's date, and over the 38 roots 1,375 sessions appear
   twice, the second copy a day later with a return of exactly zero. On that index the union calendar has about
   272 rows a year, so 21 rows would be about 19.6 sessions, and the zero copies would put false zero days into
   every skewness window. So each root's return is indexed by its session (the continuous series'
   `reference_date`), the rows of one session compounded (the copies add zero), as the IDEA-065 EDA and G56 do.
   The union calendar of sessions then has 250–254 rows a year, Monday to Friday, and "21 sessions" is exact. A
   score at session $t$ reads sessions up to $t$ and the look's return starts at $t+1$, the end-of-day convention
   of the ETF EDAs (a Friday settle is published by the Sunday).
2. **The look's return is risk-scaled first, then taken relative to its class.** §4 wrote the return as the
   root's return less the class mean, divided by the root's own volatility. That adds minus the class mean divided
   by the root's volatility to every root: in a month its class rises, a low-volatility root ranks low for that
   reason alone, noise unrelated to skew and tied to volatility, a neighbour of the score. The return a look reads
   is instead $x_i(s) = \big(z_i(s) - \overline{z}_{c}(s)\big) \times 1\%$, with
   $z_i(s) = r_i(s)/\sigma_i(s-1)$ ($\sigma_i$ the trailing 252-session standard deviation of the root's own daily
   returns to the session before) and $\overline{z}_{c}(s)$ the equal-weight mean of $z$ over the roots of the
   class that traded on $s$; a session the root did not trade counts 0 inside its own span. Each root then carries
   the same risk, as §4 intended.
