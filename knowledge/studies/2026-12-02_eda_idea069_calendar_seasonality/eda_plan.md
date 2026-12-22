# EDA plan — IDEA-069 Calendar seasons repeat across baskets

*Written 2026-12-02 (researcher etf-theme-xs, plan goal G17). Committed and pushed **before** any
data run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Not run under G18: the card's pass probability under the screen's actual rule is about 0.04,
under the lead's 0.10 line, so the EDA waits for the lead (it would run only on the lead's word).*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*
*Inputs: ETF bars (`ret` daily total return) for the 77 equity ETFs of the theme pool
(`config/universe/core_etfs.yaml`: every pick outside the bond and commodity buckets and the two
cash ETFs, the same set as IDEA-064, IDEA-066 and IDEA-068), SPY among them; regime states from
`alpha_research/signals/regimes.py`. Sample: month-ends from 2005-01, the first with names that
have 5 earlier years.*
*What was already seen before this plan (all on the card, none paired with a return ahead): the
month-end rank correlations of the score with 12-1 momentum and inverse volatility, its residual
share, its rank persistence at 1 and 12 months, its cross-sectional spread by period and the
breadth by year. IDEA-056's screen (ledger row 26) paired the same score with forward returns on
12 of these 77 names.*

**Signals under study.**

- *The score* $Z_{i,t}$: IDEA-056's `same_window_seasonality` unchanged — the mean log total
  return over the 21 sessions that followed the same date in each of up to 20 earlier years (lags
  of 252 sessions, at least 5), minus the ETF's own average 21-session log return over those years.
- *Placebo score* $Z^{o}_{i,t}$: the same construction on the windows 63 sessions earlier and later
  than the same date (other months of the year), averaged; it holds the same noise and drift
  without the calendar.
- *Groups:* country and region baskets (the single-country and regional picks) against the US
  sector, industry, theme, size and style baskets.
- *Comparison scores:* 12-1 momentum (`P.momentum_12_1` on the total-return index), inverse
  63-session volatility.

## 1. Economic chain

- **Who:** markets differ in when their calendar risks fall (fiscal year ends, dividend and
  earnings seasons, tax dates), and holders who leave a market in its risky stretch pay a premium
  to those who stay.
- **Pressure:** baskets' returns differ by month of the year by more than chance, in-sample.
- **Trace:** the calendar score is spread more than its no-calendar placebo, and more among
  country baskets than among US baskets that share one calendar.
- **Returns:** the score ranks next month's returns, and more so among the country and region
  baskets.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `month_effects_beyond_chance` | who | Baskets differ by month of the year by more than chance | Per basket, monthly total returns to 2021-12-31 minus the cross-sectional mean that month; a Kruskal-Wallis test across the 12 calendar months; share of baskets with $p < 0.05$ | share 10% or more | share 5% or less | descriptive |
| `calendar_score_beats_placebo` | pressure | The same-window score is spread more than the other-window placebo built from the same history | Per month-end, the cross-sectional standard deviation of $Z$ over that of $Z^{o}$; median over month-ends to 2025-09-30, with the share above 1 | median ratio 1.1 or more | median ratio 1.0 or less | descriptive |
| `countries_carry_more_calendar` | trace | Country and region baskets carry more of the calendar spread than US baskets | Mean absolute $Z$ per name, country and region group against the US group, over month-ends to 2025-09-30; difference with a Newey-West $t$ (lag 12) over month-ends | country minus US 0.2 pp or more, $t \ge 2$ | difference $\le 0$ | descriptive |
| `p7_score_rank_ic` | returns | The score ranks next month's total return (P7-1) | `predictive.run_look`: the month-end score $Z$ against the next 21-session total return, cross-sectional rank IC, training period only (to 2021-12-31) | mean rank IC positive, about 0.012 | mean rank IC $\le 0$ | predictive |
| `p7_score_rank_ic_countries` | returns | The effect sits where the source found it (P7-2) | `predictive.run_look`: the same score on the country and region baskets only, same target, training period only | mean rank IC positive and above P7-1 | mean rank IC $\le 0$ | predictive |
| `crash_swamps_the_season` | failure:equity_bear | In a crash the common move dwarfs the seasonal spread | Cross-sectional standard deviation of the next 21-session total return relative to that of $Z$, at `equity_bear` month-ends against the others (a ratio of spreads, no pairing of score and return) | ratio higher inside by 20% or more | not higher inside (difference $\le 0$) | descriptive |
| `noise_dwarfs_the_season` | failure:high_vol | In high volatility a month's noise dwarfs the seasonal spread | The same ratio inside `high_vol` against outside | ratio higher inside by 20% or more | not higher inside (difference $\le 0$) | descriptive |
| `us_baskets_share_one_calendar` | failure:not measurable | US baskets share one calendar, so their seasonal differences are small | The row `calendar_score_beats_placebo` for the US group alone against the country and region group alone | the US group's median ratio lower by 0.05 or more | the US group's ratio not lower (difference $\ge 0$): the condition does not bite here | descriptive |
| `season_fades_after_2021` | failure:post_2021 | The effect fades once published | The row `calendar_score_beats_placebo`: median ratio over `post_2021` month-ends to 2025-09-30 against the month-ends before | lower after by 0.05 or more | not lower after (difference $\ge 0$): the condition does not bite here | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who
row and the pressure row hold; **not supported** if both are refuted. The card is **settled without
a trial** if P7-1 is $\le 0$. A supported card still goes to `lead prior` with `n_trials` 15 before
any spec runs (the family `flow_positioning` holds four screens; this EDA's two looks add rows),
and only on a trial slot from the research lead; the screen must also beat the momentum_12_1
baseline's mean IC (about 0.024 in training on these ETFs), so the EDA reports P7-1 next to it.
This EDA writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, interior gaps and duplicates of the 77 ETFs'
  returns; names and earlier years per month-end; the distribution and ACF of the cross-sectional
  spread of $Z$ and $Z^{o}$.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first); the spread ratio of row 2 by regime (`equity_bear`, `high_vol`, `low_vol`, `vol_spike`,
  `post_2021`); 12-month rolling median of the ratio with CUSUM.
- **P8 redundancy** — required: `redundancy` of $Z$ against 12-1 momentum, inverse volatility and
  252-session beta to SPY.
- **P2 linear relation** — not used: the card is a cross-sectional rank with no market-level
  relation to read.
- **P3 tails** — not used: the thesis names no tail.
- **P5 multi-asset rotation** — used: `rank_persistence` of $Z$ at 1 and 12 months (a calendar score
  turns over monthly and repeats yearly). `tercile_spread` is not used on forward returns: that
  would be a predictive look beyond the two declared.
- **P6 futures curve** — not used: ETFs only.

## 4. P7 predictive looks (counted; at most 3)

- P7-1: does the month-end same-window seasonality score (the mean log return over the same 21-session window in up to 20 earlier years, net of the ETF's own average) across the theme pool's 77 equity ETFs predict the next month's total return, mean rank IC, horizon 21 sessions, cross_sectional
- P7-2: does the same score predict the next month's total return among the country and region baskets only, mean rank IC, horizon 21 sessions, cross_sectional

Two looks, not three: each is a row in family `flow_positioning`, which already holds four screens,
and each lowers a later screen's power.

## 5. Not covered

- The underlying indexes' longer histories (decades before the ETFs launched) are not in the lake;
  with 5 to 20 earlier years per score, the training sample starts in 2005 with 32 names.
- Which calendar event drives which month is not identified; the who row shows only that months
  differ.
- The score as an addition to the momentum rank, rather than as a standalone rank, is a different
  test and is not read here.

## Amendment 2026-12-22 (G269, before any data run)

*Committed and pushed before any data of this study was read. The nine rows, the two looks, their order and the reading
rule stand, except where an item below says otherwise.*

1. **The pass-chance lines no longer apply** (DX165): "Not run under G18" in the header and the `lead prior` step in §2.
   The EDA runs on the research lead's word (goal G269). No spec is written or run. P7-1 at or below zero settles the card
   without a trial.
2. **t-values** of the looks use the corrected Newey-West lag in rows (G238).
3. If P7-1 is above zero it is read beside 12-1 momentum's mean IC of about 0.024 on the same funds: a cross-sectional
   screen has to beat that.
4. **Reads of a later return.** The recorded P7-1 series may be taken apart once into 2005-2012, 2013-2016 and 2017-2021.
   P7-2 is its own declared look. No other read of a later return, no best-month table by fund beyond row 1, no curve.
   Rows 6 and 7 read the *spread* of next-month returns, without pairing it to the score, as declared above.
5. **Two rows as written would pass with no calendar at all.** Shown on made-up prices ([code_test.py](code_test.py): 77
   names, countries more volatile, no month differs from another):

   | made-up case | row 2 ratio as written | row 2 corrected | row 3 as written | row 3 net | rank IC | noise units squared |
   |---|--:|--:|--:|--:|--:|--:|
   | no calendar | 1.41 | 0.98 | +0.50 pp | -0.01 pp | +0.002 | 0.96 |
   | a calendar of 1% a month | 1.44 | 1.00 | +0.37 pp | -0.02 pp | +0.088 | 1.38 |

   - Rows 2, 8 and 9 are judged on the score's spread over the **mean of the two placebos' own spreads**. The wording
     "averaged" meant the spread of the average of two placebo windows, which is smaller than one score's spread by
     arithmetic.
   - Row 3 is judged on country minus US **net of the same difference on the placebo** scores: countries are more
     volatile, so their scores are larger with or without a calendar.
   - Both as-written numbers are reported beside the judged ones.
   - **What these rows still cannot see:** a calendar present in every month is also present in the other-month windows.
     The second line above shows it: the ratio and the net difference stay where they were. So a refuted row 2, 3, 8 or 9
     is **not** evidence that there is no calendar. The rank IC of the looks can see one.
6. **One descriptive number added, with no verdict:** the mean square of the score in units of its own noise (the fund's
   21-session volatility over the square root of its years). Near 1 means no calendar; above 1 means months differ.
7. **Definitions fixed now.** Groups as in G266: US 40 (style, sectors, industries), countries and regions 26; the 11
   global theme funds are in neither group and in everything else. Row 1: funds with 60 or more monthly returns to
   2021-12-31, each fund's first partial month left out, all lake history. Rows 2 and 3: month-ends 2005-01 to 2025-09
   with at least 5 names per group. Rows 6 and 7: the median over month-ends of the spread of the next 21-session return
   over the spread of the score, inside the regime against outside. A placebo uses the years in which its own window is
   observed, at least 5.
8. **Drift, a stated limit.** The score steps back in blocks of 252 sessions and a year has about 251.7, so the oldest
   windows sit some days away from the same calendar date. It is measured once and reported; the score is not changed.
