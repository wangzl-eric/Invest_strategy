# EDA — IDEA-112 insiders across the market buy cheap: lean the equity sleeve

*2026-12-21 · researcher bond-state (G229) · filings read to 2025-09-30, market returns to 2021-12-31 (training); P7 looks to 2021-12-31 · plan: [eda_plan.md](eda_plan.md) (committed 23cca333 before any data run) · owner page: [2026-12-22_IDEA-112_全市场内部人买入_数据探索.html](2026-12-22_IDEA-112_全市场内部人买入_数据探索.html)*

## 1. Economic logic

The card: officers and directors who buy their own company's shares in the open market know their firm's prospects
and are paid when the market has priced them too low. When many of them buy at once, across the market, the market as
a whole is cheap; the base book's equity sleeve should then hold more stocks for the next twelve months. The
published market-level effect is twelve months long and marginal (Lakonishok & Lee 2001: NW t 2.09 with a prior
24-month control), and it is weak in large firms.

What the data say about the chain: the who and the pressure hold. Officers and directors file 80% of purchases, and
breadth rises after falls (Spearman −0.68 with SPY's prior six months). The trace holds as far as it was asked: the
score is not only the past price (−0.53, not below −0.8), and it is not a filer count. The returns link is weak:
the training gain of the tilt sits in three months, two of them in the Covid crash and rebound, which IDEA-084's EDA
had already seen.

## 2. Implications: results

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `buyers_are_insiders` | who | The purchases are deliberate bets by officers and directors, not plan trades | under half of qualifying purchase filings have an officer or director among the owners | holds — 80% of 377,777 purchase filings (2006 to 2025-09) have an officer or director among the owners (lowest year 71%); 10b5-1 box ticked on 4.2% of the 26,021 officer and director purchase filings that answer it (2023-04 to 2025-09) | purchase_filings 377777, share_od 0.801, share_od_min_year 0.711, share_od_by_year {2006: 0.8076, 2007: 0.8072, 2008: 0.7416, 2009: 0.7777, 2010: 0.796, 2011: 0.8304, 2012: 0.8413, 2013: 0.8342, 2014: 0.8258, 2015: 0.8201, 2016: 0.8005, 2017: 0.8106, 2018: 0.711, 2019: 0.7469, 2020: 0.861, 2021: 0.8459, 2022: 0.8361, 2023: 0.8189, 2024: 0.7942, 2025: 0.8122}, plan_share_2023_04_on 0.0421, plan_reported 26021 |
| `buying_follows_falls` | pressure | Insiders as a whole buy after the market falls | positive | holds — Spearman of b with SPY's return over the 63 sessions to t -0.49, over 126 sessions -0.68 (180 month ends, 2006-12 to 2021-12) | spearman_63 -0.492, spearman_126 -0.68, n 180 |
| `not_only_price` | trace | The score carries more than the past price | Spearman with SPY's trailing 6-month return below -0.8 (the score is a price signal) | holds — Spearman of s with SPY's trailing 126-session return -0.53, with its drawdown from the 252-session high -0.38 (145 month ends, 2009-11 to 2021-12) | spearman_126 -0.531, spearman_dd -0.375, n 145 |
| `not_a_filer_count` | trace | The score moves with buying, not with the number of filers | correlation with the numerator-only score under 0.5 | holds — correlation of s with the score on the purchasing issuers alone 0.97; a linear trend explains 21% of b's variance (2006-12 to 2025-09); filing issuers a year 5,207 to 7,849 | corr_s_num 0.97, trend_share 0.212, active_min 5207, active_max 7849 |
| `sales_mirror` | trace | Sales carry the opposite view, weaker | (descriptive) | holds — Spearman of b with the sale breadth -0.70; of the sale breadth with SPY's trailing 126-session return +0.54 (180 month ends to 2021-12) | spearman_b_bS -0.699, spearman_bS_126 0.536, n 180 |
| `episodes` | failure:vol_spike | In a crash buying jumps while volatility still rises, so the tilt adds risk at the wrong time | the tilt book's largest fall in training is deeper than the constant hold's by more than a fifth | holds — episodes, tilt vs hold: E1 -19.6% vs -17.8% (m 1.08), E2 -12.0% vs -11.7% (m 1.36), E3 -22.9% vs -19.2% (m 0.99), E4 -26.4% vs -33.4% (m 0.79); largest monthly-book fall in training -19.8% vs -24.0% (deeper by more than a fifth: False) | E1 {'m_mean': 1.0781560087767141, 'hold_pct': -17.845513708642194, 'tilt_pct': -19.593209049828186, 'hold_trough_pct': -17.90028926882542, 'tilt_trough_pct': -19.643831911807286}, E2 {'m_mean': 1.3572132997859674, 'hold_pct': -11.746972751301975, 'tilt_pct': -11.969040740395997, 'hold_trough_pct': -12.86269839754045, 'tilt_trough_pct': -15.740751511953698}, E3 {'m_mean': 0.9902165236064973, 'hold_pct': -19.17163829168643, 'tilt_pct': -22.941207434194304, 'hold_trough_pct': -19.8146972930056, 'tilt_trough_pct': -23.499463930333285}, E4 {'m_mean': 0.7934294851980978, 'hold_pct': -33.434928705494414, 'tilt_pct': -26.39472114144141, 'hold_trough_pct': -33.7476218550211, 'tilt_trough_pct': -26.70448862198983}, max_drawdown_train {'hold_pct': -23.968896829038034, 'tilt_pct': -19.778150149434282} |
| `early_in_bears` | failure:equity_bear | Insiders buy too early in a long fall | (it sizes the failure) | undecided — the tilt's own return, net 1x, in months starting in equity_bear: 7.421%/month over 1 months, rest 0.078% over 142; mean score in the state +0.69 | in {'months': 1, 'mean_month_pct': 7.420696336662129, 'sum_pct': 7.420696336662129}, out {'months': 142, 'mean_month_pct': 0.07773453570885654, 'sum_pct': 11.03830407065763}, mean_s_in 0.686 |
| `easy_money` | failure:qe_expanding | When easy money lifts everything, insiders' caution says nothing | (it sizes the failure) | undecided — the tilt's own return, net 1x, in qe_expanding months 0.114%/month over 63, rest 0.141% over 80 | in {'months': 63, 'mean_month_pct': 0.11383805849171943, 'sum_pct': 7.1717976849783245}, out {'months': 80, 'mean_month_pct': 0.14109003402926787, 'sum_pct': 11.28720272234143} |
| `measure_drift` | failure:post_2021 | The forms change what a filing holds, so the measure drifts | (descriptive) | undecided — 2022-01 to 2025-09 against 2010 to 2021: purchase filings a month 974 vs 1208; b 0.181 vs 0.202; mean score -0.37 vs -0.16 (no return read after 2021) | buy_filings_month {'pre': 1208.3819444444443, 'post': 974.4444444444445}, purchasing_issuers {'pre': 1181.201388888889, 'post': 1017.1111111111111}, filing_issuers {'pre': 5852.680555555556, 'post': 5593.355555555556}, b {'pre': 0.20168292455047931, 'post': 0.18134767710853497}, s {'pre': -0.16299690901417602, 'post': -0.36648493519007797} |
| `plan_trades` | failure:not measurable (10b5-1 before 2023) | Scheduled buying is not a view | (descriptive) | undecided — from 2023-07 month ends: 2.4% of purchasing issuers had a 10b5-1-flagged purchase; dropping them lowers b by 0.0040 on average (27 month ends) | share_flagged_issuers 0.0237, b_gap 0.00404, months 27 |
<!-- eda-checks:end -->

Notes on the table:
- `early_in_bears`: in training only one holding period starts in `equity_bear` (the month set at 2020-03-31, the
  April 2020 rebound); the other 11 bear month ends are in 2008-09, before the first score (2009-12). The state cannot
  be sized here.
- `episodes`: E4 is the only episode where the tilt fell less (m 0.79 going in: insiders had bought little after the
  2019 rally); in E1 and E3 it fell more by 1.8 and 3.7 points. The "deeper falls" line is not met.

## 3. Standard panels

All in `data/panels.json` (`run_panels.py`).

- **P1 signal and input audit:**
  - Purchasing issuers in a 3-month window: 1,711 (2007) to 2,030 (2008) to 1,003 (2021) and 892 (2024); filing
    issuers 7,741 (2007) to 5,254 (2020). $b_t$ moves between 0.15 and 0.34, mean 0.20.
  - The first score is 2009-12-31 (36 months of breadth); 190 month ends with a score to 2025-09.
  - Dating: counting filings to the session before t instead of t itself moves 0.9% of purchasing issuers on
    average (at most 3.1%).
  - SPY has no missing session 2006-2021. Holding periods: 143, the first 2010-01-04 to 2010-02-01, the last
    2021-11-01 to 2021-12-01.
- **P2 linear relation:** SPY's mean excess return over the 252 sessions after the skipped session, by score fifth
  (training, P7-1 rows): 12.2%, 14.2%, 14.4%, 16.1%, 18.0% from the lowest fifth to the highest. Monotone, but the
  rows overlap by eleven months and stand on about eleven independent years.
- **P3 tails:** the tilt's own monthly return has skew +2.24 and vol 4.6% a year. Worst months: 2018-11 −3.4%,
  2011-08 −2.9%, 2010-11 −1.7%. Best: the periods set at 2020-03 (+7.4%), 2020-02 (+5.3%), 2015-09 (+4.8%).
  Daily, 2010-01 to 2021-12: the tilt book 16.3% a year excess, vol 17.1%, largest fall −26.7%; SPY held 14.8%,
  16.9%, −33.7%.
- **P4 events, regimes and change over time:** month ends in each state, 2006-12 to 2021-12 (180):
  `equity_bear` 12, `vol_spike` 14, `qe_expanding` 77, `post_2021` 12. The score's autocorrelation is 0.74 at one
  month, 0.22 at three and −0.06 at twelve: it turns over in about a quarter, so the tilt trades about 0.11 of the
  sleeve a month (cost 0.03% a year at 2 bp).
- **P8 redundancy:** the tilt's own monthly return correlates +0.03 with SPY's excess return, −0.28 with SPY's
  trailing six months (it buys after falls), and −0.11 with the recorded base book M-010 (run d8cba4eb, 143 months).
  IDEA-052 has no saved series.

## 4. Failure conditions

- `vol_spike` (episodes): the tilt does not deepen the worst fall; it fell less in Covid and more in 2011 and 2018.
- `equity_bear`: one holding period in training; not measurable here.
- `qe_expanding`: +0.114% a month in the state against +0.141% outside: no difference.
- `post_2021` (measure drift): purchase filings fell from 1,208 to 974 a month, and the score averages −0.37 since
  2022, so the tilt would have held SPY at about 0.91 on average through the 2022-2025 rally (no return read).
- 10b5-1 (not measurable before 2023): 2.4% of purchasing issuers flagged since 2023-07; dropping them moves $b$ by
  0.004. Planned purchases are not what moves the score.

## 5. Spec choices

No spec is written (see 8). If the lead takes the narrowing: the buy-side-only tilt, monthly, on the base book's
equity sleeve (the sleeve form earned about the same as SPY's, table in 9), costs 2 bp a side, judged against the
constant sleeve on the unseen months only.

## 6. Economic case

Who and pressure held: insiders do buy, and they buy after falls. What is not shown is that their aggregate buying
knows more than the price fall itself in a way the market pays for over twelve months. Over 2010-2021 the evidence is
three months. An informed sceptic would say the score is a slow reversal signal that was lucky to be underweight
going into March 2020; the data cannot rule that out. The thesis predicts a positive slope; the sign is positive, the
size is not separable from 2020.

## 7. Predictive looks

Predictive looks: 2

Both through `run_look`, training only (to 2021-12-31), family `value`, evidence `novel`.

| look | question | statistic (training) | one-sided p / BH within family | ledger |
|---|---|---|---|---|
| P7-1 | does the score predict SPY's excess return over the next 252 sessions, after a skipped session | slope +0.0273 per unit of score, NW t 1.35 (lag 12), 132 month ends 2010-01 to 2020-12 | 0.089 / 0.267 | row 88 |
| P7-2 | does the tilt's own return, net of 1x costs, have a positive monthly mean | +0.129% a month, NW t 1.04 (lag 1), 143 months | 0.150 / 0.300 | row 89 |

Detail (shown, not judged; `data/p7_detail.json`):
- P7-1 with SPY's prior 24-month return as a second regressor: slope +0.0230, t 1.27. On IWM: +0.0436, t 1.29. At
  63 sessions: +0.0168, t 1.99. Without the windows touching 2020-02 to 2020-06: +0.0085, t 0.49. First half (to
  2015-12): −0.0045, t −0.21; second half: +0.0516, t 2.18.
- P7-2 gross +0.131% (t 1.05), 2x costs +0.127% (t 1.02); without 2020-02 to 2020-06 −0.002% (t −0.02); first half
  −0.013% (t −0.10), second half +0.277% (t 1.28). The five-ETF sleeve tilted the same way: +0.136% (t 1.18).

## 8. Conclusion

Recommendation: narrow
Reason: by the plan's §6, P7-1's t of 1.35 falls in the "otherwise" band (1.0 ≤ t < 1.65): narrow, with a failure
review before any close. None of the close lines is met: P7-1's t is above 1.0, P7-2's mean is positive, the score is
not a price signal, and only P7-2 changes sign without 2020 (the rule needs both). The failure review (9) shows that
the training gain is three months, two of them in the 2020 crash and rebound that IDEA-084 had seen, and that the
underweight side lost money. The narrowing it points to is a buy-side-only tilt. My reading for the lead: the
narrowed card rests on the same few rebounds, its only clean test is the holdout (2022-01 onward), and I would not
spend a trial on it before the lead weighs that; closing is a defensible call.
Concluded: 2026-12-21
Lead decision: close (lead, 2026-12-22). Recomputed from data/monthly.csv.gz: the tilt's net mean +0.129% a month (t 1.04, 143 months) is the 2020-02 to 2020-06 months (without them −0.002%, t −0.02), which IDEA-084's EDA had already seen; the first half is −0.013%. The buy-side-only narrowing comes from the failure review of the same months, so it would spend the holdout on a post hoc reading. The market-wide purchase breadth stays a research input (role conditioner, not traded).

## 9. Failure review

### Where it failed

The returns link. P7-1's t of 1.35 against the plan's 2.0 for a spec (1.0 for a close); P7-2's +0.129% a month at t
1.04 against 1.65. Both are positive, and neither is apart from 2020.

### Why, in the data

Case by case, on the recorded P7-2 series (143 holding periods, 2010-01 to 2021-12; a decomposition of that look, not
a new pairing):
- Three periods give 95% of the summed tilt return (+18.5% over the 143 months): the period set at 2020-03-31 (April
  2020, m 1.50, SPY +14.9%: +7.4%), at 2020-02-28 (March 2020, m 0.73, SPY −19.9%: +5.3%) and at 2015-09-30
  (October 2015, m 1.50, SPY +9.5%: +4.8%). Without them the mean is +0.007% a month, t 0.08.
- By year, net of costs: 2010 −4.1%, 2013 −2.0%, 2014 −3.5%, 2017 −3.7%, 2021 −4.8%: years of steady rallies, when
  insiders bought little (mean m 0.78 to 0.94) and the tilt held less of a rising market. Positive years: 2012
  +3.5%, 2015 +2.5%, 2019 +7.6%, 2020 +18.6%.
- Path into 2020: breadth fell from 0.217 (2019-10) to 0.172 (2020-02), so the score was −1.07 at the end of
  February: insiders had stopped buying after the 2019 rally, and the tilt was underweight into March by luck of
  timing, not by a view on Covid. In March breadth jumped to 0.301 and the score hit the +2 clip for three months,
  which earned the rebound.
- Sides: in the 52 periods with m > 1 the tilt made +28.8% in sum (SPY averaged +2.07% a month); in the 91 with
  m < 1 it lost −10.4% (SPY +0.68%). Holding less of the market when insiders are quiet costs money in a rising
  market; holding more after broad buying is where the return was.
- The episodes (§4 of the plan) tell the same story: m was 1.08 and 0.99 going into the 2011 and 2018 falls, so the
  tilt did not avoid them; only in 2020 was it underweight. No saved run exists for `/event-study` (an EDA book);
  the episodes table and the daily book in `data/book_daily.csv.gz` stand in for it.
- What tells the groups apart: the paying periods follow sharp falls, when broad buying is the market's own reversal
  as much as insiders' information. About eleven independent years and three paying episodes is too few to tell the
  two apart.

### Scope comparison

The choices the card fixed by assumption, on the same training periods and costs (all from recorded numbers):

| choice | the card's pick | alternative | result (training) |
|---|---|---|---|
| what is tilted | SPY | the base book's five-ETF equity sleeve (inverse-vol weights) | +0.129% vs +0.136% a month (t 1.04 vs 1.18) |
| market | SPY (large firms) | IWM (small firms, where the published effect lives) | P7-1 slope +0.027 (t 1.35) vs +0.044 (t 1.29) |
| horizon | 252 sessions | 63 sessions | t 1.35 vs 1.99 (rows overlap less at 63) |
| action | both sides (0.5 to 1.5) | only the side above one | +28.8% vs −10.4% summed from the two sides (decomposition, not a test) |
| control | none | SPY's prior 24 months as a regressor | t 1.35 vs 1.27 |

No alternative rescues the result outside 2020; the action row is the only one with a different shape.

### What to add

Derived after results; each would be a new card in family `value`, linked to IDEA-112:
1. **Buy-side only** (first): $m_t = 1 + \max(s_t, 0)/4$. Mechanism: purchases carry information and sales do not
   (Lakonishok & Lee; Seyhun); quiet insiders in a rally say nothing, so do not underweight. Who pays: sellers in a
   broad fall who are not informed. Data: in the lake. Caveat: its training gain is the same three rebounds, so the
   only fair test is the unseen months.
2. **Separate the insider signal from the price fall**: residualise the score on SPY's prior 6-month return and
   lean only on the part that is not reversal. This is the trace that would make the idea more than a reversal rule;
   it needs no new data, but its training read is a look and counts.
3. **Too few events is an honest answer**: three paying episodes in twelve years. The data that would change it is
   time: the 2022-2025 filings exist, but their returns are the holdout.
