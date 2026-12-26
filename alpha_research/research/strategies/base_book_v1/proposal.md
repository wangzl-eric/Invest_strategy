<!-- 2026-12-12: created by researcher ml-lit-basis (lead goal G101, theme base-book, owner decision DX107). -->
<!-- 2026-12-12: G101 follow-up — the re-read adds the recorded review's walk-forward split (item 1 of section 3's changes). -->
<!-- 2026-12-13: where each number comes from; the thesis names the two kinds of "everything falls" apart; the 60/40 in the
re-read bears the book's costs; DX126 (a written pass probability before any run); section 3 now says what our own tests of
the trend and carry signals found, which the first version left out. No component, parameter or target changes. -->
<!-- 2026-12-13 (G125): the literature read and checked sleeve by sleeve (evidence_by_sleeve.md); the Sharpe range quoted
from memory in section 5 replaced by the papers' figures. No component, parameter or target changes. -->
<!-- 2026-12-13 (DX126, DX130, DX131): section 8, the pass probability written before any run: under 0.1% as drafted,
against a line of 10%, so the review is not run. The trial count is 29 (section 6), the review reads to 2025-09-30, and
section 3 says what dropping the trend gate cost on our years. The runner's cash rate is repaired (one line, found by
session etf-pairs-rv before any run; section 8, "Two repairs"). No component, parameter or target changes. -->
<!-- 2026-12-13 (G127): section 8 says that the chances it quotes for 1970 to 1992 leave out the alpha check, the hardest
one, and points to the plan for those years (base_book_1970_1992/plan.md). No component, parameter or target changes. -->
<!-- 2026-12-13 (DX135): rule A is withdrawn; on 1970 to 1992 the count starts at 1 with one run only (section 8). -->
# base_book_v1 — documented premia in one book (proposal)

**Status: proposal, draft manifest and runner; this spec has not been run.** Its written
chance to pass the review is under 0.1%; the line was 10% (DX126, DX130, section 8). Lead goal G101, theme base-book (DX107),
owner's drawdown line 10% (DX108). **Since 2026-12-21 (DX165) no computed pass chance decides whether a test is run, so
that reason is history: this book has not been tested, and nothing measured speaks for or against it.** Draft manifest: [`pool/base_book_v1/manifest.yaml`](../../pool/base_book_v1/manifest.yaml).
Runner: `alpha_research/backtests/runners/base_book.py` (tests on synthetic data: `tests/unit/test_base_book_runner.py`).
**Evidence check, 2026-12-13:** equity, rates, credit and trend are documented by two independent studies each;
inflation-linked bonds and the commodity sleeve, as built, are not, and Treasury carry is contested. The tier stays
`novel`, and three design changes wait for the lead before any run: [`evidence_by_sleeve.md`](evidence_by_sleeve.md).
Re-read of the recorded book this one replaces: [`reread/reread.md`](reread/reread.md). Note for the owner on a book-level
gate rule: [`gate_rule_note.md`](gate_rule_note.md).

| what | kind | made on | data to |
|---|---|---|---|
| `base_book_v1`, this design | design only, not run: no return of it exists | not run | not run |
| the book it replaces: `rp_trend_book_v1`, runs `d8cba4eb` and `cc1feaca` | re-read of saved daily returns, no new backtest | runs 2026-11-04, re-read 2026-12-13 | 2025-03-25 |
| the volatility target of 2.1% (section 5) | simulation at an assumed Sharpe of 0.5, no market data | 2026-12-12 | not applicable |
| our earlier tests of the trend and carry signals (section 3) | recorded runs | 2026-10-24 and 2026-11-01 | 2025-04-28 at the latest |
| the pass probability (section 8) | re-read of saved daily returns of recorded runs, no new backtest | 2026-12-13 | 2025-03-25 |

## 1. Thesis (DX16)

- *Economic rationale:* equity, duration, credit, inflation-linked and commodity holders each earn a premium for a
  different bad time; trend and carry are two more premia from the literature whose bad times differ again (carry, as
  built, is contested). Seven sleeves that
  aim at equal risk are meant to keep any one premium from dominating, so the loss in any single kind of crisis is a fraction of the
  60/40's, whose risk is about nine-tenths equity. Trend earns in slow bear markets, when the core loses.
- *What it earns:* **both**. Risk premia for the core and the carry sleeve: equity holders bear recession risk,
  duration holders inflation and rate risk (more of it, and better paid, when the curve is steep), credit holders
  default and liquidity risk, commodity holders the hedging pressure of producers. A mispricing for the trend sleeve:
  prices under-react to news and then over-extend as slow capital follows, so a 1-12 month trend persists until it
  turns (Hurst, Ooi & Pedersen 2017).
- *When it fails:*

  "Everything falls" comes in two kinds. They differ in speed, in cause and in what can see them, so they are two
  conditions with two proxies:

  | condition | what it looks like | sleeves hit | proxy |
  |---|---|---|---|
  | **a dash for cash**: holders sell whatever they can | stocks, credit, TIPS, gold and Treasuries fall together within days, faster than a monthly book or a 1-month trend can react (October 2008; 9 to 18 March 2020, when the old book lost about 7% in eight sessions) | all | `vol_spike` |
  | **a rate or inflation shock**: the discount rate rises | yields rise across the curve and everything with duration falls together by ordinary moves for weeks, with equity volatility quiet, before trend turns short (May and June 2013, 2022) | core rates, TIPS, credit, carry | `rates_rising` |
  | stocks and bonds move together for months, so the sleeves stop offsetting each other (2022) | smaller offsets, larger swings | core, carry | `stock_bond_corr_positive` |
  | a sharp rebound after a bear market whipsaws trend | trend is still short when prices turn | trend | `bear_rebound` |
  | the curve inverts, carry goes short duration, then yields fall into a recession | carry loses while bonds rally | carry | `curve_inverted` |

## 2. Why a book, not one more signal

A Sharpe ratio's t-statistic is about $t \approx SR\sqrt{T}$ with $T$ in years. Twenty years of a Sharpe-0.4 stream give
$t \approx 1.8$; the review's minimum backtest length for the recorded `rp_trend_book_v1` (Sharpe 0.52, 10 trials) was
10,732 sessions, about 43 years, against the 4,921 we have. One more signal cannot be confirmed on this data. The
premia below are mostly documented over a century or more in published studies (which sleeves are not:
[`evidence_by_sleeve.md`](evidence_by_sleeve.md)); the book combines them in advance and asks
of our twenty years only whether the combination behaves as the century says, on the owner's four measures (Sharpe,
max drawdown, Calmar, tail) against 60/40.

## 3. Components, fixed before any data

Every number is from a cited paper or a recorded spec. Nothing was tuned on this book's returns; none have been
computed.

| sleeve | holds | rule | parameters | source |
|---|---|---|---|---|
| core: equity, rates, inflation-linked, credit, commodity (5 sleeves) | SPY IWM EFA EEM EWJ · SHY IEF TLT · TIP · LQD HYG EMB · GLD SLV USO CPER DBA GSG | long only, equal risk per ETF inside a sleeve | 63-session vol | the recorded core of `rp_trend_book_v1`, unchanged; Asness, Frazzini & Pedersen (2012) |
| trend | the 18 core ETFs | per ETF $s = \tfrac13\sum_{k} \mathrm{sign}(r^{ex}_{t-k,t})$, $k$ = 1, 3, 12 months; weight $\propto s / \sigma$; long and short | 21, 63, 252 sessions; $\sigma$ EWMA, centre of mass 60 sessions | Hurst, Ooi & Pedersen (2017); vol as Moskowitz, Ooi & Pedersen (2012) |
| carry | SHY IEI IEF TLT ZROZ | per bucket $c = \big(y(M) - y(3m) + D (y(M) - y(M-1))\big)/D$ from the FRED curve; weight $\propto c / \sigma$; short when $c < 0$ | knots DTB3/DGS2/5/10/30, $[M, D]$ per ETF as recorded | the recorded PASS `duration_carry_ts_idea049` (spec `ac9aa96981da`, IC 0.223, NW t 2.64, BH p 0.021); Koijen, Moskowitz, Pedersen & Vrugt (2018) |

**What our own tests say about the two added sleeves** (recorded runs; the first version of this proposal cited only the
pass). Neither premium is confirmed on our data. They are in the book because published studies describe them over
decades and many markets, not because our screens found them. Read against the papers (2026-12-13), that holds for trend.
For carry it holds between countries and asset classes; timing one country's bonds, which is what this sleeve does, has
one study for it and one against.

| signal | recorded test | what it found |
|---|---|---|
| trend, three screens on the 18 ETFs (12-month return, moving averages, breakouts) | 2026-10-24: all three **FAIL** | the signals do rank returns (IC 0.04 to 0.06, two of the three significant at 5%), but none beats simply holding the ETFs at equal weight |
| trend as a gate on an equal-risk book of five stock ETFs | 2026-10-24: **PASS** | in the 60/40's worst months the gated book lost 0.89% a month instead of 1.59% at the same volatility (t 2.53), with the same Sharpe; this is the gate the recorded book used |
| Treasury carry over time (the rule used here) | 2026-11-01: **PASS**, then a **no-go** at its adversarial review | IC 0.223 (t 2.64), but always holding duration already gives 0.180; the timing adds 0.043 (t 0.74). The first half of the sample reads 0.41, the second 0.04. Long or flat, it earns a Sharpe of 0.36, the same as holding IEF |
| Treasury carry across maturities | 2026-11-01: **FAIL** | rank IC -0.064; not used here |

**Combination.** The seven sleeves go to the WP-5.1 allocator unchanged: equal risk contribution (Maillard, Roncalli
& Teiletche 2010) on a Ledoit-Wolf covariance of the sleeves' returns over 252 sessions, each sleeve's share at most
40%; netted into one ETF book; ex-ante volatility targeted (section 5), gross at most 1.5, each ETF at most 25%; the
factory drawdown tiers (-10% halve, -20% flatten) with the owner's re-entry rules of 2026-11-04; idle money in
SGOV (BIL before SGOV traded). Monthly, executed at the next open, IBKR Tiered plus 5 bps.

**Equal risk per sleeve, not per component.** ERC across the seven sleeves aims at one vote for each premium, about a
seventh of the risk each; it is the allocator's default and adds no parameter. The 25% cap per ETF acts after that step, so
the real shares would not be equal. They are not known, because the book has not been run. The alternative, a third each to core,
trend and carry, would put a third of the book's risk on one duration-timing signal across five highly correlated
bond ETFs.

**What changed from `rp_trend_book_v1`, and why.**
1. The trend *gate* is gone. It scaled the core by $\mathrm{clip}(z, 0, 2)/2$, so the book held about half its
   target in cash and realised 2.5% volatility against a 10% target, and it could only cut, never earn from a
   downtrend. Trend is now its own sleeve that can be short, as in the published rule. The recorded book's edge was
   the 2008 crash: before the later sub-periods of the recorded review its Sharpe was 0.75 against 0.43 for
   60/40, inside them (2013-06-28 to 2025-03-24) 0.34 against 0.74 (re-read of a recorded run,
   [`reread/reread.md`](reread/reread.md)). A cash-heavy gate earns little in calm markets; the trend and carry
   sleeves are there to earn in them. **What this costs on our own years (2026-12-13):** in study G120's
   rebuild (2005-09 to 2025-03) the old book has a Sharpe of 0.49. Taking the gate out leaves 0.34. Keeping the gate and
   sizing to 2.1% volatility (section 5) also leaves 0.34. This book's core does both and has 0.30. The whole loss, 0.19
   with an error of 0.18, is within luck; still, the papers and the drawdown rule, not our data, are the reasons for
   both changes.
2. Two premium sleeves, trend and duration carry, join the five asset-class sleeves.
3. The volatility target comes from the owner's drawdown line (section 5), not from the factory's 10% ceiling.

## 4. Left out, and why

| premium | why not in v1 | what it would take |
|---|---|---|
| futures carry within asset class (IDEA-067's construction) | a futures book is research-only and can never be promoted (UP-6, DX40); the CME chain is frozen at the 2026-10-23 session, so the carry input has no live source; the weights contract passes ETF prices, not curves | the owner's data decision on a live futures feed, then a research-only sister book `base_book_v1_fut`, a new counted spec |
| the within-class rank on the Treasury ladder | its recorded screen failed: `duration_carry_xs_idea049`, rank IC -0.064 | — (the time-series form that passed is in v1) |
| value across asset classes | no point-in-time valuation inputs for the ETFs in the lake (yield gaps, CAPE, PPP) | a data request on the weekly list (DX37) |
| defensive / low risk (betting against beta) | needs single stocks or many leveraged ETFs; US single-stock data is not in scope | — |
| FX trend and FX carry | no currency ETFs in the recorded universe; adding instruments is a new spec | a later spec with the currency ETFs |
| credit and equity carry | no free point-in-time spread or dividend-yield inputs in the lake | a data request |
| the volatility premium | options are out of this book's scope | — |

## 5. The target-volatility rule, written before it is applied

**Rule.** Let $\rho$ be the ratio of maximum drawdown to annualised volatility of the book's daily returns over a
history $T$ sessions long. The target volatility is

$$\sigma_{target} = \frac{0.10}{\rho_{95}}$$

where $\rho_{95}$ is the larger of two estimates of the 95th percentile of $\rho$ over $T$ sessions:

- **(a) bootstrap:** 10,000 stationary-bootstrap paths (Politis & Romano 1994; mean block 63 sessions; seed 20261212)
  of the book's own daily returns, dates drawn jointly with the cash rate. Each path has $T$ sessions and is scaled to
  3% volatility before its drawdown is read.
- **(b) normal walk:** 10,000 paths of i.i.d. normal daily returns at the book's Sharpe (net, excess of cash), $T$
  sessions, the same seed.

**How the margin is set.** It is an output, not a choice: margin $= 1 - \rho_{hist}/\rho_{95}$, the gap between the
history's own ratio and the 95th percentile. (a) keeps the book's fat tails and crisis clusters, but it can only
rearrange the history it was given. In the recorded book, the 6-18 March 2020 cluster sets the drawdown in most paths,
and (a) never builds a multi-year slump the history lacks. (b) builds those slumps, with thin tails. The larger of the
two guards against both. Two caveats: a backtest's Sharpe is biased upward, so (b) at the measured Sharpe understates
the risk; and the factory's -10% halve tier remains a backstop live.

**Which history.**
- *Before this book has one:* (b) at a prior Sharpe of 0.5. This is the recorded `rp_trend_book_v1`'s 0.52 and the
  60/40's 0.60 in the same window, and it is what the long studies report for stocks and bonds at equal risk: 0.52 before
  costs (Asness et al. 2012) and 0.50 after trading costs, without borrowing (Anderson et al. 2012), both 1926-2010. The
  first version quoted "0.7-1.0" from memory; no study we have read since reports that for a held, diversified book. It gives
  $\rho_{95} = 4.63$ and a target of 2.16%, rounded down to **2.1%, the manifest's `vol_target`**. It is fixed
  before any return of this book was computed. *Note, 2026-12-24:* this size comes from simulated paths at an assumed
  Sharpe of 0.5. Since DX155 made-up paths no longer decide, so it must be set again from real history before any run.
- *After the review:* the rule is re-applied to the review's daily returns, up to the research clock. If it gives less
  than 2.1%, the paper size scales down. If more, the size stays: no leverage on a backtest result. Either way the
  manifest does not change; this is sizing, not a new spec.

**The 95% level is the owner's choice.** It sets leverage, which is a risk limit. 95% is my recommended default.
What each level costs, from (b), over a history as long as ours (4,921 sessions):

| book Sharpe | target vol at 50% / 80% / 95% | excess return a year at 95% |
|---|---|---|
| 0.3 | 3.08% / 2.28% / 1.70% | 0.51% |
| 0.5 | 3.71% / 2.83% / 2.16% | 1.08% |
| 0.7 | 4.30% / 3.37% / 2.62% | 1.83% |
| 1.0 | 5.16% / 4.14% / 3.29% | 3.29% |

So the owner's 10% line at 95% confidence means a book of about 2-3% volatility. Over cash it earns about one point
a year at a Sharpe of 0.5, and three at a Sharpe of 1.0. The base book's purpose is the higher Sharpe; the line itself
(DX108) is the owner's.

**Applied to the recorded runs, as an illustration** ([`reread/reread.md`](reread/reread.md) section 8; a re-read of a
recorded run):

| | $\rho$ history | (a) $\rho_{95}$ | (b) $\rho_{95}$ | target vol | margin | excess a year at target |
|---|---|---|---|---|---|---|
| rp_trend_book_v1 (d8cba4eb) | 2.81 | 3.20 | 4.55 | 2.20% | 38% | 1.14% |
| 60/40 | 3.08 | 3.63 | 4.22 | 2.37% | 27% | 1.42% |

## 6. n_trials = 29 (the count is the owner's to confirm)

| trials | count | why counted |
|---|---|---|
| `rp_trend_book_v1`'s declared trials: 2 book specs (gross 1.5 and 1.0), 3 `ts_momentum` screens (tsmom_12_1, ewmac_multi, breakout_multi), 3 risk-parity conditional tests (trend, VIX-term, RV-stress gates), 1 overlay study, 1 ERC re-specification | 10 | this book reuses that core and was designed after seeing those results |
| IDEA-049's recorded screens: `duration_carry_ts_idea049` (PASS) and `duration_carry_xs_idea049` (FAIL) | 2 | the carry sleeve is the screen that passed, chosen after both were seen |
| this spec | 1 | |
| the 16 on/off variants of the old book's four components (study G120, 2026-12-13) | 16 | one of them is this book's core (the five sleeves at a 2.1% target, no gate), and their results were read before this spec was final; the lead set the count on 2026-12-13, it was 13 before |

Not counted: IDEA-067's power reads (no look, no trial, and the sleeve is not in v1); the tail-hedge EDAs on the 60/40
(IDEA-085, IDEA-086, IDEA-087), whose looks sit in the ledger under their own cards and test hedges of the 60/40, not
this book; the G98 condition spec, which has not run. **Evidence tier:** `novel` in the draft. `documented` (DSR gate
0.80 instead of 0.95) needs the owner's agreement and paper notes for at least two independent studies of each
mechanism. The notes are written (2026-12-13, G125) and the answer is no for the book as drafted: four sleeves meet the
definition, three do not. Table, reasons and the changes that would meet it: [`evidence_by_sleeve.md`](evidence_by_sleeve.md).

## 7. What the review run will show, when the lead gives it a slot

The one-call review of the manifest (rule set 2) reports:
- the integer-share replay;
- the vol-matched 60/40 (`benchmark_portfolio`);
- the DX93 raw Sharpe beside the same-beta SPY hold.

To that I will add the four measures, read from the run's daily returns exactly as in [`reread/reread.md`](reread/reread.md):
- Sharpe;
- max drawdown, raw and at the 60/40's volatility;
- Calmar, on CAGR and on excess return;
- tail: every SPY drawdown of 10% or more, skew, SPY beta, and the 60/40's worst-decile months.

Under rule set 2 the likely verdict is a gate failure on DSR or minimum backtest length, for the reason in section 2.
That is why the owner note proposed a book-level rule. The owner chose one (rule A, DX117) and withdrew it on 2026-12-13
(DX135). The review is a counted trial and is not run here. It waits for a written pass probability of at least 10% under the rule that will judge it (DX126; 20% until DX130, 2026-12-13; history since 2026-12-21, DX165). Section 8
is that calculation, and the answer is no.

## 8. The pass probability, written before any run (DX126)

**Under 0.1% as drafted; at most 0.4% if the book earned the documented tier. The line is 10%, so the review is not run.** (History since
2026-12-21, DX165: no computed pass chance decides a run.)
The review would read the same years our recorded tests already cover, and each part of this book has a recorded return
there. Added at the book's risk shares they give a Sharpe of about 0.44, give or take 0.10. The review asks 0.88. Changing
the design does not help on these years: the best of the 16 variants of study G120 has 0.55.

![Where the book would land against the Sharpe each rule asks for, and the chance to pass if the years were new](prior/prior.png)

Interactive page, in Chinese: [`prior/prior.html`](prior/prior.html). Script and numbers: [`prior/prior.py`](prior/prior.py),
[`prior/prior_read.json`](prior/prior_read.json). The prior itself: [`prior.json`](../../pool/base_book_v1/prior.json).

| rule that would judge it | asks | the parts give | chance to pass |
|---|---|---|---|
| **today's review, novel, 29 trials (as drafted)** | Sharpe 0.88 | 0.44 ± 0.10 | **under 0.1%** |
| the review with DX131's length rule (rule set 4, current since 2026-12-13), documented, 29 trials | Sharpe 0.70 | same | at most 0.4% |
| the same, documented, 13 trials | Sharpe 0.62 | same | at most 0.4% (4% before the 2022 check) |
| one standard (proposal of G121), documented, 29 trials | alpha t 2.5 over equal weight, SPY and IEF | 0.8 | 0.8% |
| rule A (DX117, withdrawn on 2026-12-13, DX135) | no loss in the 60/40's worst tenth of months | -0.5% a month | about 0 |

**How it is worked out.** Two questions sound alike.

1. *If the years were new, how often would a book with a true Sharpe of, say, 0.5 pass?* Cut the recorded days into 21-day
   blocks, reshuffle them 10,000 times, move the mean to the chosen Sharpe, and count the passes. This is how the lead,
   G121 and G124 read it, and the script repeats their numbers: PSR, DSR and length at 13 documented trials give 28.9% at a
   Sharpe of 0.5 (G124 28.9%, the lead 30.8%); with the alpha and 2022 checks added it is 22% (G121 22%). With the days
   of this book's parts instead, and the Sharpe drawn around the 0.50 of section 5 (give or take 0.10), all checks pass
   17% of the time as a documented book with 29 trials and 7% as drafted.
2. *What will this run show?* The years are not new. The run would cover 2005-09 to today, and the parts' returns there
   are known. This is the question that decides whether a run is worth a trial:

| part | share of the risk | stands in for it | Sharpe, all years | to 2021 | from 2022 |
|---|---|---|---|---|---|
| five asset-class sleeves | 5/7 | the same sleeves at the same 2.1% target, no gate (study G120) | 0.30 | 0.47 | -0.56 |
| trend | 1/7 | the mean of the three recorded trend screens on the same 18 ETFs | 0.24 | 0.28 | 0.01 |
| duration carry | 1/7 | the recorded screen itself | 0.34 | 0.48 | -0.52 |
| **the book** | 1 | the three added, plus 0.03 for the integer-share replay | **0.44** | 0.63 | -0.57 |

With weekly correlations of 0.1 to 0.2 between the parts, risk shares of 5, 1 and 1 sevenths become volatility weights
$x$ of 0.80, 0.33 and 0.28, and the book's Sharpe is $\sum_i x_i S_i$.

- **The error.** Two streams that share a fraction $\rho$ of their moves have Sharpes that differ by about
  $\sqrt{2(1-\rho)/T}$ over $T$ years. At $\rho = 0.9$ that is 0.10 over 19.5 years. The one pair of builds we have on
  record shares 0.99. At 0.75 the chance stays under 5% in every tier.
- **The 2022 check** is the harder one. The review asks the Sharpe from 2022 on to be at least half of the one before. Four
  of the seven sleeves hold bonds outright, and all four lost when yields rose. The trend sleeve alone would have needed a
  Sharpe of 2.7 from 2022 on.
- **The trend sleeve** is the part least like its stand-in: the screens did not size each ETF by its volatility. It would
  need 1.0 over the twenty years to lift the book to the documented bar. Our three versions had 0.17 to 0.24; Hurst, Ooi &
  Pedersen (2017) report 0.76 for 1880-2016.
- **The changes of section 3 in [`evidence_by_sleeve.md`](evidence_by_sleeve.md)** (TIPS into the rates sleeve, carry out)
  would read 0.37 by the same arithmetic. They rest on the evidence, not on a better number.

**What can change the answer: years we have not looked at.** The idea can be checked on 1970 to 1992, 23 years that
include the rising rates of the 1970s, the bad time this book fears most. The signal ledger, the EDAs and the studies were
searched on 2026-12-13: none used a stock or a Treasury return from before 1993. Read on PSR, DSR and length in the
documented tier:

| true Sharpe | 1970 to 1992 alone, 1 trial counted | pooled with the recent years, 29 | 1970 to 1992 alone, 29 |
|---|---|---|---|
| 0.3 | 56% | 16% | 5% |
| 0.4 | 74% | 31% | 12% |
| 0.5 | 87% | 49% | 24% |

The review's own functions, run on 3,000 simulated samples of 23 years, say the same: 57%, 73% and 85% with one trial
counted, 7%, 16% and 28% with 29 ([`check_untouched_years.py`](prior/check_untouched_years.py)).

**These chances leave out the hardest check (added 2026-12-13, goal G127).** The review also asks the book to beat stocks and
an equal-weight mix of its own markets (alpha t at least 1.96). With that check in, the frozen simplified book passes 38% of
the time counted from 1 and 24% from 29 if the papers' numbers hold in full, and 12% and 5% if three quarters of them
do. Plan, design and simulation: [`base_book_1970_1992/plan.md`](../base_book_1970_1992/plan.md). Not run.

The years 1993 to 2005 are partly used. Three screens and the tail-hedge studies read SPY from 1993, other screens read
country ETFs from 1996, the remaining stock ETFs from their listings and Treasury ETFs from 2002. No book of this kind was
tried there, so those years can be shown beside the verdict but not called unseen. With them the sample is 35 years, and
one counted trial passes 69%, 86% and 95% of the time. Crude futures were read from 1985 (the curve-sign replication), so
the simpler book leaves crude out. IDEA-092 reads the 10-year Treasury from 1963 to 2002; its first look was held back until
this book's design had been frozen.

On these years the count starts again at 1, with one run only (the owner, 2026-12-13, DX135). Treasury yields from 1962, bills
from 1954, farm futures and silver from 1970, gold from 1975 and S&P 500 futures from 1982 are in the lake (the futures are
signed off for weekly and monthly returns only). US stock returns before 1982 are not: the French library has them free
(DX114). Credit, TIPS and emerging markets have no clean history there, so this would be a simpler book: stocks,
Treasuries, commodities, trend. The papers were written on those years too, so it would test how we build the book, not
give fresh proof of the premia. It needs its own plan and its own spec.

**Limits.** This reading uses up the same years as a run would: a design changed because of it counts one more trial each
time. It stops at 2025-03-25 like every number it is compared with; a run today would read to 2025-09-30, which lowers the
bars by 0.01 and lifts the core by 0.02. The alpha check (t 1.6 on the parts against 1.96 asked) and the cost checks are
not multiplied in, so "at most" is meant.

**Two repairs that must be in place before this book is ever run.** Neither changes a number on this page, because every
number here comes from recorded returns of other runs.

1. *Cash in the trend sleeve, repaired here on 2026-12-13.* The sleeve asks whether an ETF beat cash over 1, 3 and 12
   months. The runner divided the yearly bill rate by 360 but added it only once per session, 252 times a year, so at a
   5% rate cash earned 3.6%. A fund that made 4% in a year would have counted as rising when it had lost to cash. It now
   divides by 252, like the review, and a test with a known answer holds it.
2. *The allocator (G126).* Without its repair 21 monthly rebalances would be skipped.

## References

- Anderson, R. M., Bianchi, S. W., & Goldberg, L. R. (2012). Will my risk parity strategy outperform? *Financial Analysts Journal*, 68(6), 75-93.
- Asness, C., Frazzini, A., & Pedersen, L. H. (2012). Leverage aversion and risk parity. *Financial Analysts Journal*, 68(1), 47-59.
- Hurst, B., Ooi, Y. H., & Pedersen, L. H. (2017). A century of evidence on trend-following investing. *Journal of Portfolio Management*, 44(1), 15-29.
- Koijen, R. S. J., Moskowitz, T. J., Pedersen, L. H., & Vrugt, E. B. (2018). Carry. *Journal of Financial Economics*, 127(2), 197-225.
- Ledoit, O., & Wolf, M. (2004). A well-conditioned estimator for large-dimensional covariance matrices. *Journal of Multivariate Analysis*, 88(2), 365-411.
- Maillard, S., Roncalli, T., & Teiletche, J. (2010). The properties of equally weighted risk contribution portfolios. *Journal of Portfolio Management*, 36(4), 60-70.
- Moskowitz, T. J., Ooi, Y. H., & Pedersen, L. H. (2012). Time series momentum. *Journal of Financial Economics*, 104(2), 228-250.
- Politis, D. N., & Romano, J. P. (1994). The stationary bootstrap. *Journal of the American Statistical Association*, 89(428), 1303-1313.
