# G169 results — volatility scaling of the hedged credit pair (IDEA-100)

*2026-12-19 · train sandbox, uncounted (DX136) · data to 2021-12-31 only · plan [plan.md](plan.md) committed and pushed
02:59:05 (6bd59268) before any data · runs [run.py](run.py) → [results/results.json](results/results.json); post hoc
[post_hoc_exposure.py](post_hoc_exposure.py) · log [sandbox_log.jsonl](sandbox_log.jsonl) · page [2026-12-19_IDEA-100_久期对冲信用利差_复核.html](2026-12-19_IDEA-100_久期对冲信用利差_复核.html)*

## Verdict (plan §4)

**Propose a frozen spec: V0, the unscaled hedged pair, for one counted 2022+ run; the lead decides whether it runs.**
V0 has Sharpe 0.55 on the decision sample (2008-05..2021-12), so $P=\Phi(0.55\sqrt{4}-2)=0.18\ge0.10$. The diagnosis names
the link it fixes: volatility targeting levers the pair 2.6-5.4 times V0's credit into each crash and cuts it after the two
largest, so the scaled module pays for the crash in full and misses the rebound, when the credit premium is paid. V3 (cap)
also passes ($P=0.13$) but is V0 with more estimated quantities and a lower Sharpe; the plan picks the simplest.

**Caveats the lead should weigh.** The idea that scaling hurts came from these data (G162's post-hoc table), so $P=0.18$ is
an upper reading; at half the train Sharpe (0.27) it is 0.07. Before 2008-05 (LQD alone) V0 had Sharpe -0.07. V0 is
still a crash-risk premium: -17.0% in the 2008 window, -18.4% in 2020, max drawdown -26.6%.

*Note, 2026-12-24: IDEA-100 was closed by the lead on 2026-12-19 and again on 2026-12-23, and no counted run followed. The
pass chances on this page (P) are history, that line was abolished on 2026-12-21 (DX165). The close rests on the book: the
Sharpe rises by 0.10 against a line of 0.30, and the book already earns this risk in its credit sleeve.*

## Step 0: the 2.31 is recomputed

V0 on 2008-05-01..2021-12-31, 164 months: Sharpe 0.547, NW t 2.307. G162 printed 0.547 / 2.31: reproduced. V1 equals
G162's HC to 0.0 a day.

## Variants on the decision sample (2008-05..2021-12, gross of costs)

| | rule | mean a year | vol | Sharpe | NW t | max DD | gross mean / max | turnover a year | P(t≥2), 4 years |
|---|---|---|---|---|---|---|---|---|---|
| V0 | ½ + ½ notional, no scale | +4.9% | 8.9% | **0.55** | **2.31** | -26.6% | 1.25 / 1.71 | 0.63 | **0.18** |
| V1 | equal risk σ63, pair to 10% (HC) | +4.1% | 18.2% | 0.23 | 0.88 | -51.0% | 4.06 / 11.6 | 8.95 | 0.06 |
| V2 | equal risk σ252, pair to 10% | +3.8% | 16.8% | 0.23 | 0.91 | -52.9% | 3.50 / 7.99 | 3.56 | 0.06 |
| V3 | V1, long notional ≤ 1 | +3.1% | 7.0% | 0.44 | 1.69 | -22.2% | 1.30 / 1.75 | 1.37 | 0.13 |
| VW | equal risk σ63, no scale (diagnostic) | +4.1% | 8.6% | 0.47 | 2.03 | -27.0% | 1.34 / 1.75 | 1.32 | 0.15 |

## Which link fails

- **D1 sample: part of the gap.** HC's 0.15 is on 2003-08..2021-12; on the common months V1 has 0.23. The LQD-only
  stretch 2003-08..2008-04 was poor for every variant (V0 -0.07, V1 -0.21). Sample explains about 0.08 of the 0.40 gap.
- **D2 weighting: small.** Equal risk without scaling (VW) 0.47 against equal notional (V0) 0.55.
- **D3 the estimate lags: not the cause.** Realised over predicted volatility next month: median 0.89 for V1. It is 0.64
  in the top fifth of predicted volatility, where volatility falls back after a spike. Realised was more than twice the
  prediction in 5.5% of months. The slower estimator (V2) is worse (median 0.75) and does not raise the Sharpe (0.23).
  Every estimator window from 21 to 504 sessions gives 0.23-0.35.
- **D4 leverage in calm: the cause.** V1's gross leverage averaged 4.1 times (max 11.6). At the start of the five crash
  windows it was 3.6, 4.3, 6.2, 7.2 and 5.5, against 1.2-1.35 for V0. Post hoc: V1 held 2.6-5.4 times V0's long credit
  going in, and 0.94 and 0.76 times over the six month-ends after 2008 and 2020. The cap neighbourhood is monotone: long
  cap 0.5 → Sharpe 0.45, 1.0 → 0.44, 1.5 → 0.39, 2.0 → 0.33, 3.0 → 0.25.
- **D5 the beta hedge: amplified by leverage.** Monthly beta on IEF in 2015-2021: V0 -0.07, V1 -0.46. HYG's hedge ratio
  is negative (it means holding IEF), and leverage multiplies that leak. The hedge window itself is not fragile: V0 with
  126 / 252 / 504 sessions has Sharpe 0.64 / 0.55 / 0.60, t 2.69 / 2.31 / 2.62.
- **D6 crash windows: where the gap lives.** Sum of log returns in the five windows: V0 -0.56, V1 -1.49; outside them
  V0 +1.17, V1 +1.83. V1 earns 1.6 times V0 in calm stretches but loses 2.7 times in the windows. Without the windows,
  Sharpe is 1.72 (V0) and 1.36 (V1).

Economic reading: the credit premium is largest right after spreads widen (Asvanunt and Richardson 2017). Volatility and
spreads rise together, so a constant-volatility rule cuts exposure when the premium is high, and raises it to 4-7 times
in calm stretches when spreads are tight. That is the case where volatility management fails: expected return rises with
risk. It should hold outside 2008-2021 as long as spreads and volatility co-move. This is a reading of one 14-year
sample, not a test.

## Proposed frozen spec (for the lead; not run)

- **Module:** at each month-end $m$, per fund $f\in\{LQD,HYG\}$: $h_{f,m}$ = OLS slope of daily $x_f$ on $x_{IEF}$ over
  the 252 sessions to $m$. Hold LQD and HYG at 50% of capital each, IEF at $-(0.5h_{LQD,m}+0.5h_{HYG,m})$, through month
  $m+1$. No volatility scaling, no leverage on the long side.
- **Data:** yfinance LQD, HYG, IEF total return; FRED DTB3 cash (point in time).
- **Test:** one run, 2022-01-03 to the last data date. NW t (3 lags) of the monthly mean excess return ≥ 2, gross of costs
  and short-borrow fees, with costs shown beside it (turnover 0.63 a year).
- **Power:** P = 0.18 at the train Sharpe 0.55 over 4 years; 0.07 at half of it.
- **Counted as:** one trial, family `credit`.
