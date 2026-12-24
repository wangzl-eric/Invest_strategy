# IDEA-105 read again inside the data sign-off (G197)

*2026-12-21 · researcher session spare-4 · plan [signoff_reread_plan.md](signoff_reread_plan.md) committed before any price was read for it, bd7b84c1
2026-12-21T01:24:18+08:00 · first run 01:26, reruns 01:30 and 01:31 with the same numbers · a re-read of recorded analyses: no trial, no counted look, nothing resampled or made up*

**G163's rule still passes, with less margin. G178's reading does not change. The base-book improvement mostly goes away.**

- **G163's rule.** In the stock-bond mix's down months TC (trend plus carry) beats LO (long-only) by 1.09% a month (p 0.033), and by 0.95% without 2008 (p 0.061).
  Trend alone, the form the sign-off's words plainly allow, passes narrowly: 0.99% (p 0.038) and 0.78% (p 0.089). In two of the six settings fixed
  in advance its p without 2008 is 0.106 and 0.107, which would fail. TC passes in all six.
- **G178.** TC still wins through its own return: 2.03% a month above the beta match (t 1.9, was 2.6) and 1.48% above bills (t 3.4, was 3.8). The extra
  protection in down months is still not seen: +0.33%, t 0.8 (was +0.28%, t 1.0).
- **Base-book proxy.** On the same months, the recorded swap from LO to TC took Sharpe from 1.05 to 1.30 and the max drawdown from −21.3% to −9.1%. Read
  monthly it takes them from 1.16 to 1.17 and from −17.4% to −15.3%. So a drawdown cut by more than half is seen only on daily data.
- **2000-09 to 2002-09.** TC no longer gained in the stock bear market: −6.0%, the same as LO. It was +4.9%.

A weaker t was expected and does not show that an old number was wrong. Monthly signals are slower, the volatility estimate is cruder and 17 months are gone.
This read cannot tell how much of a change comes from the stand-ins and how much from the daily data itself.

## 1. The sign-off and what went beyond it

`pysystemtrade/futures_chain/pst/native` · WARN · signed 2026-12-12 by the lead, by default under DX104; the owner may overturn it. Data ledger
(`docs/data/ledger.jsonl`, 2026-12-12T01:03:32Z):

> "Use is limited to weekly and monthly returns and to the history before our own CME data starts (2010-06); not for daily signals, not as a
> replacement for our CME settles (daily-change correlation 0.75-0.92, monthly 0.987-0.991)."

The DX120 row and `DATA_TRACKER.md` say the same. The check behind it: 14 PASS, 14 WARN, 0 FAIL. No history file exists.

| used by G163 (since 2026-12-19) and G178 (since 2026-12-20) | inside? |
|---|---|
| prices to 2011-05-31 | **no**, 12 months past the limit |
| daily prices for volatility, trend, the 63-session scaling, positions, daily growth, the three counted looks, daily state splits | **no** |
| SP500 and US10 daily to 2011-05 for the 60/40 label | **no**, both |
| daily prices against CME, 2010-06 to 2010-12, for the cost unit | **no**, both |
| the carry signal, a ratio of two contracts' prices on one day | **not named** by the sign-off |
| monthly returns to 2010-05 | yes |

`eda_plan.md` cites the sign-off and neither limit. That was my mistake, and neither the pre-data plan nor the later checks caught it.

## 2. Old beside new

190 months, 1994-08 to 2010-05, 77 of them down; recorded: 207 months, 1994-03 to 2011-05, 82 down. t and p by formula on both sides (Newey-West, 5 lags, one-sided).
"Stays" is the plan's rule: same sign and the same side of p 0.10. Rows without a p are judged by eye: direction first, then size.

<!-- table:start -->
| study | figure | recorded (daily, to 2011-05) | monthly to 2010-05, TC | monthly, trend alone | judged |
|---|---|---|---|---|---|
| G163 | TC − LO in down months, whole window | +1.15%, t 2.2, p 0.015 | +1.09%, t 1.8, p 0.033 | +0.99%, t 1.8, p 0.038 | stays |
| G163 | the same without 2008 | +0.94%, t 1.9, p 0.032 | +0.95%, t 1.6, p 0.061 | +0.78%, t 1.3, p 0.089 | stays |
| G163 | the same, to 2005 (old: recorded months 1994-08 to 2005-12) | +1.44%, t 2.1, p 0.017 | +1.23%, t 1.6, p 0.060 | +0.95%, t 1.3, p 0.103 | TC stays; trend changes |
| G163 | TC − LO in all months | +0.15%, t 0.5, p 0.310 | +0.13%, t 0.4, p 0.353 | +0.15%, t 0.5, p 0.309 | stays |
| G163 | Sharpe / max drawdown / Calmar, TC | 0.89 / -12.5% / 0.81 | 0.83 / -16.3% / 0.58 | 0.82 / -16.4% / 0.59 | smaller |
| G163 | the same, LO | 0.76 / -31.7% / 0.26 | 0.68 / -29.8% / 0.26 | – | stays |
| G163 | base-book proxy with TC (old: same months, 1995-02 to 2010-05) | 1.30 / -9.1% / 1.42 | 1.17 / -15.3% / 0.88 | 1.19 / -13.8% / 1.00 | smaller |
| G163 | base-book proxy with LO (same months) | 1.05 / -21.3% / 0.56 | 1.16 / -17.4% / 0.79 | – | larger |
| G163 | 1997-07 to 1998-12, LO / arm | -25.1% / +29.4% | -23.1% / +29.8% | -23.1% / +22.1% | stays |
| G163 | 2000-09 to 2002-09, LO / arm | -6.2% / +4.9% | -6.0% / -6.0% | -6.0% / -7.8% | changes |
| G163 | 2008-07 to 2008-12, LO / arm | -20.7% / +8.6% | -16.2% / +5.7% | -16.2% / +1.9% | smaller |
| G163 | D's beta on SP500 | -0.27 (t -3.2) | -0.26 (t -2.9) | – | stays |
| G163 | worst tenth of 60/40 months, D | +2.56% | +2.69% | – | stays |
| G163 | D a year, inside / outside `equity_drawdown` | +5.4% / +0.5% | -2.3% / +3.0% | – | changes |
| G178 | TC − beta-matched LO, down months, whole window | +1.66%, t 2.6, p 0.005 | +2.03%, t 1.9, p 0.031 | +1.81%, t 1.6, p 0.049 | stays |
| G178 | TC − bills, down months, whole window | +1.42%, t 3.8, p &lt; 0.001 | +1.48%, t 3.4, p &lt; 0.001 | +1.37%, t 2.7, p 0.003 | stays |
| G178 | TC − beta-matched LO, down months, without 2008 | +1.42%, t 2.4, p 0.009 | +1.62%, t 2.0, p 0.023 | +1.35%, t 1.7, p 0.041 | stays |
| G178 | TC − bills, down months, without 2008 | +1.26%, t 3.3, p &lt; 0.001 | +1.27%, t 3.0, p 0.001 | +1.09%, t 2.6, p 0.005 | stays |
| G178 | extra in down months against the beta match, whole window | +0.28%, t 1.0, p 0.164 | +0.33%, t 0.8, p 0.211 | +0.27%, t 0.7, p 0.254 | stays |
| G178 | extra in down months against the beta match, without 2008 | +0.29%, t 1.2, p 0.113 | +0.25%, t 0.9, p 0.194 | +0.14%, t 0.5, p 0.300 | stays |
| G178 | the same, to 2005 | +0.74%, t 1.4, p 0.077 | +0.60%, t 1.2, p 0.115 | +0.45%, t 1.0, p 0.167 | changes |
| G178 | curvature against the beta match | +0.14, t 0.4 | -0.63, t -1.1 | -0.63, t -1.1 | changes |
| G178 | size of the beta match, × LO | -0.61 | -1.12 | -0.89 | larger |
| G178 | months to see the measured extra half the time / four times in five | 355 / 974 | 484 / 1329 | – | larger |
| G178 | book with bills / with the beta match, max drawdown | -14.6% / -33.9% | -22.3% / -55.0% | – | larger |
<!-- table:end -->

**How to read it:** compare the recorded column with TC, then look at trend alone, which is wholly inside the sign-off's words. **What it means:** the mean gaps
hardly moved; the t values fell, and the risk figures of the arms and the book moved most.

G178's plan conditions on the new numbers: (a) beats less exposure, met by TC and by trend alone; (c) helps the book, met; (d) protective shape, not met. (b), not luck
of the recipe, was read on shifted signals only and stays unread. So the strict verdict is still "cannot tell, (b) missing", and the working reading is still "a
source of return, no hedge shape seen".

**G163's section 2 checks:** commercials short with backwardation (median correlation −0.12), LO pays the roll in contango years (−2.9% a year, was −3.3%), carry is slow
(all roots above 0.6), returns continue (variance ratios 1.31, 1.30, 1.15), weak-trend years are poor (+0.3% against +14.6%), high inflation and dollar rallies do not
hurt: all as before. One flips: in stock drawdowns D is now lower than outside them. The gap is noise in both versions (t −0.3 on the recorded arms over the same
months, −0.6 on the monthly ones).

## 3. What moved it

TC against LO and its two comparisons. The first three rows use the saved daily arms.

| step | D in down months | TC − beta match | TC − bills | extra | size of the match | LO Sharpe |
|---|---|---|---|---|---|---|
| recorded, to 2011-05 | +1.15%, t 2.2 | t 2.6 | t 3.8 | +0.28%, t 1.0 | −0.61 | 0.76 |
| cut at 2010-05 | +1.19%, t 2.2 | t 2.2 | t 3.8 | +0.33%, t 1.0 | −0.90 | 0.64 |
| the new months only (from 1994-08) | +1.25%, t 2.2 | t 2.2 | t 3.9 | +0.31%, t 0.9 | −0.98 | 0.65 |
| monthly arms | +1.09%, t 1.8 | t 1.9 | t 3.4 | +0.33%, t 0.8 | −1.12 | 0.68 |

- **The 12 months past the limit carried half the fall in G178's t 2.6.** They raised LO's beta to the 60/40 (0.25 without them, 0.30 with them), which made the match smaller.
- **The other half is the monthly arms.** They follow the recorded ones with a correlation of 0.93 (LO) and 0.86 (TC).
- G163's gap does not depend on those 12 months.

## 4. What cannot be re-read

These claims rest only on data outside the sign-off:
- D in the 10 sessions after a volatility spike (+0.54%), the share of days TC is net short (52%), turnover and cost of daily trading (1.32% a year);
- the counted looks P7-1 to P7-3 (t 2.07, 1.61, 2.36 at the right lag; 2.48, 2.14, 3.15 as first recorded; G238). An uncounted monthly version gives t 2.50, 1.53 and 2.58;
- anything from 2010-06 to 2011-05, including the "2010-01 to 2011-05 rebound" episode;
- the recorded bootstrap p's and shifted-signal shares, which are no basis since DX155 anyway.

## 5. Notes on the run

- **One change to the plan.** The plan read the month's last session. SP500 has no price on the last one of 1999-05 and SOYOIL none on that of 2001-05, and the first run stopped there.
  Prices now use the same tolerance the plan gave to carry: the latest of the last six sessions. It touches 2 of 4,357 rows and was made before any result was printed.
- **A defect of the recorded engine, kept here.** `eda_plan.md` says a root without a carry price for five sessions trades on trend alone. The engine of G161 and G163
  instead keeps the last smoothed carry, because a pandas `ewm` mean carries its value over gaps. About 4% of live root-days, 6.1% of root-months here. Dropping carry in
  those months (post hoc) gives D +1.14%, t 1.9, p 0.026: no reading changes.
- Post hoc, in `signoff_reread_posthoc.py`: the recorded books and state splits on the same months, the recorded gap to 2005, and the defect above.

## 6. Other uses of these files

Found by searching the repo and every `study.yaml` on main at 67456a84, and one open PR.

| use | what it read | inside? |
|---|---|---|
| **IDEA-093 EDA** (G131, `2026-12-13_eda_liquidity_gate`) | daily returns of SP500, US5, US10, US20, gold, copper, crude and the dollar, 1993 to 2021 | **no**, both limits. Used for the older label, a comparison of signs and the count of squeezes before 2008; the closing verdict comes from ETFs |
| **Commodity curves** (G145, `2026-12-16_commodity-curves`) | sugar, coffee, cocoa and cotton, daily returns and carry, 2010-06 to 2021-12 | **no**, both limits |
| **CTA EDA** (G161, `2026-12-16_eda_managed-futures`) | daily returns 2010-06 to 2021-12 against CME | **no** by the wording; a data-quality comparison that feeds no result |
| **G177** (`2026-12-20_simulation_calibration`) | weekly returns 1993 to 2021 | weekly yes, **dates no**; it also uses IDEA-105's saved months |
| **IDEA-089 VIX sandbox** (open PR #309) | VIX futures, Friday to Friday, 2008-01 to 2010 | weekly yes; one of ten trades ends 2010-06-18, **past the limit** |
| **G176 rule on risk roles**, G171's test plan, G174's power table, G182's checks | IDEA-105's saved daily arms or months; G176 also rebuilds the 60/40 daily to 2011-05 | **no**, inherited from IDEA-105 |
| **G127** (1970-1992 design, not run) | Friday bars, to 1992, with a side window to 2005 | yes |
| **Ken French check** (`verify_ken_french`) | monthly, to 2010-05 | yes; its code enforces the limit |
| **VIX check** (`verify_cboe`) | VIX contract prices against Cboe | a data check, not a research use |
| G141/G151 data inventory, G174 window inventory, `RESERVATIONS.yaml` | names and dates only | no return read |

## 7. What each other study must do

From reading the records only; nothing was rerun. "Must do" was a proposal to the lead.
*2026-12-21, on the lead's word:* each study now has a dated note at its top saying this, with no number or verdict changed. G145's is in its `plan.md`, not on its page. PR #309 has a review comment.

| study | rests on the outside part | does not rest on it | must do |
|---|---|---|---|
| **IDEA-093 EDA** (G131) | the one squeeze counted in 1993-2007; the check that the older signs match the full ones (50%, "these years cannot be used"); the chances to pass with 1993-2007 added | the verdict, close; the 4 squeezes of 2008-2021 and 3 of 2022-2025; both looks; the alarm and scope tables. All from ETFs, VIX and FRED | a dated note on those three items. Not using 1993-2007 stands anyway: a daily label there is outside the sign-off |
| **Commodity curves** (G145) | the curves of sugar, coffee, cocoa and cotton; DBA's split into price (+2.8% a year) and roll (−4.0%), where they carry 41% of the fitted weights | the USO, CPER and GSG splits; DBA's total of −1.1% a year, which is the fund's own return; "contango and near-zero bills" as a whole | a dated note beside DBA's split and the four softs. CME has no softs and our ICE data starts in 2018-12, so the split cannot be redone for 2010-2018 |
| **G177**, own read of the files (weekly, 1993-2021) | the measured volatilities and correlations behind the simulated ranges; the commodity streams among the 81 five-year windows (23 of 81 reached t 2); the three-market trend demonstration | the count of which decisions used resampling; the 2 of 23 windows after publication (stock factors only); the tuning example (ETFs) | a dated note. The three items were already marked background, or no basis since DX155 |
| **G177**, through IDEA-105's months | its formula p of 0.014 and 0.029 and the 9.7% upper bound on the chance to pass | "same answer as the resampled p": both sides used the same months | point to G197's 0.033 and 0.061. The answer, under 0.10, is the same |
| **PR #309** VIX sandbox | one of ten early trades (sold 2010-06-18), inside the side account of 2008 to 2021 (+0.15% a year) | the answer, not better: it comes from the VIX ETF from 2011 and our own VIX futures from 2012 | drop or mark that one trade before the PR merges. The other nine are weekly and before 2010-06 |
| **G171** test plan | the prior, half of +1.15%; half of the volatility used for the 5.8% | the decision not to run. Half of the re-read gap is +0.55%, not +0.57%, so the prior effect gets no larger | a dated note; the plan is frozen and not run |
| **G174** test windows | every chance to pass for IDEA-105 (5.6%, 8.7%) and for the "general hedge", which borrow its months; the 27% for a weekly slope test | the list of unread windows, the register of reserved windows, IDEA-100's column, and the advice to join an old window to a new one | a dated note on the chance table |
| **G176** no "hedge confirmed" label | the short of the 60/40 in 1994-2011 (+2.30%, t 8.1); TC's 1994-2011 rows; the three-part book (−9.1%, Calmar 1.49) | the advice itself. Down months are picked by their loss, so a short must gain in them whatever the data; the 2011-2021 rows use CME | point TC's rows and the book row to G197: −15.3% and 0.88 |
| **G182** check of G178 and G176 | it confirms numbers that are themselves outside | that they reproduce, that the plan came first, and the text corrections | a dated line: "reproduces" did not mean "inside the sign-off". The check did not test that |

**No closing verdict in this table depends on the outside part.** What does depend on it: one count, one fund's split, and the 1994-2011 numbers that came from IDEA-105.

## 8. For the owner

*Decided by the lead on 2026-12-21: the sign-off is kept, not widened, because daily changes agree with CME at only 0.75 to 0.92. IDEA-105 leaves the base-book v2 list.
The owner may overturn both.*

> IDEA-105's two pages (since 2026-12-19 and 2026-12-20) used the pysystemtrade futures data beyond what was signed off: daily prices instead of weekly or monthly returns,
> and 12 extra months, 2010-06 to 2011-05. Read again on month-end prices to 2010-05, the main finding holds but is thinner (p 0.033 instead of 0.015; without 2008 0.061
> instead of 0.032), the "not a hedge, a source of return" reading is unchanged, and the claim that the sleeve cuts the base book's drawdown by more than half mostly goes away
> (−17.4% to −15.3% instead of −21.3% to −9.1%). There are two ways forward. Keep to the sign-off, so that only the re-read numbers count. Or widen it to daily data and to
> 2011-05. The evidence on file for that, 2010-06 to 2024-03 against CME: daily changes correlate 0.75 (S&P 500), 0.83 (crude), 0.87 (gold), 0.91 (corn) and 0.92 (10-year),
> weekly 0.96 to 0.98, monthly 0.96 to 0.99. The rows are snapshots taken during the day, not settlement prices, which is why daily agrees least. Before 2010 there is nothing
> to check them against.

Files: `signoff_reread.py`, `signoff_reread_posthoc.py`, `signoff_note.py` (the table above and the boxes on both pages), `results/signoff_reread.json`,
`results/signoff_reread_posthoc.json`, `results/signoff_reread_monthly.csv`.
