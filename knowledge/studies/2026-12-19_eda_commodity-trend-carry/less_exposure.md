# Addendum — is IDEA-105 a hedge, or only less exposure? (G178)

*2026-12-20 · researcher session spare-4 · train sandbox: no trial, no counted look, no simulated return, nothing from
2022 on · plan [less_exposure_plan.md](less_exposure_plan.md) committed first, d36b702f 2026-12-20T16:51:42+08:00;
script 830d6210 16:53; first run 16:55, rerun after one fix 16:58 · owner page [2026-12-20_IDEA-105_商品趋势加展期_复核.html](2026-12-20_IDEA-105_商品趋势加展期_复核.html)*

*Text changed the same day after the independent check G182 (PR #362): t and p by formula carry the conclusion, every resampled or
shifted-signal number is marked "not a basis" (DX155, DX156), no recorded number changed.*

> **Note 2026-12-21 (G197, [signoff_reread.md](signoff_reread.md)).** The numbers below use daily pysystemtrade prices and data to 2011-05. The sign-off (DX120) allows weekly and
> monthly returns before 2010-06 only. Read again inside it, the reading below does not change: t 1.9 against the beta match (was 2.6), 3.4 against bills (was 3.8), extra in
> down months +0.33%, t 0.8. The text below is unchanged.

**No hedge shape was seen. On 1994-2011 trend plus carry (TC) beat holding less of long-only (LO), mostly by earning more in every month.**

| window | TC, down months | LO, down months | gap (G163's rule) | TC − bills | TC − beta-matched LO | TC, all months |
|---|---|---|---|---|---|---|
| 1994-03..2011-05, pysystemtrade, 82 of 207 months (the verdict) | +1.42% | +0.27% | +1.15% | +1.42%, t 3.8 | +1.66%, t 2.6 | +0.86% |
| *post hoc, outside the verdict:* 2011-08..2021-12, CME, 34 of 125 months | −0.03% | −2.38% | +2.36% | −0.03%, t 0.0 | −0.48%, t −1.0 | 0.00% |
| *post hoc, outside the verdict:* same window, the 56 months the base book R1 lost money | −0.52% | −1.65% | +1.13% | −0.52%, t −1.2 | −0.09%, t −0.2 | 0.00% |

- **1994-2011: the gain is TC's own return.** LO did not lose in the proxy's down months, so bills instead of LO would have
  *lost* 0.27% a month there. None of the +1.15% is "less exposure".
- **The extra in down months cannot be told from zero:** +0.28% a month, t 1.0, 90% interval −0.19% to +0.76%. That is "not seen",
  not "shown absent". If the true extra were 0.28%, 355 months (30 years) would find it half the time and 974 (81 years) four times in
  five. At the plan's 0.5% it is 113 and 310. We have 207.
- **That reading is sensitive to a choice (post hoc).** With the 60/40 first scaled to 10% volatility, the extra is +0.38%, t 1.5,
  p 0.064, which would meet the first half of condition (d). The worst fifth is still below the second (+1.35% against +1.89%). The plan
  uses the unscaled 60/40, so the verdict does not move.
- **2011-2021 (post hoc): the gain is only the absence of LO,** and bills did as well. In R1's losing months TC lost money. R1 holds
  commodities itself, so its losing months favour falling commodities.
- **Condition (b), not luck of the recipe, has no real-data support yet.** It was met on shifted signals only. Whether such a control
  may be used is an open owner question (O4 in the charter reading page, PR #360).

So there is no basis for judging the card as a hedge; it should be judged as a source of return.

## Data read (declared as RESERVATIONS.yaml asks; this folder predates the rule)

| dataset | series | read from | read to | use |
|---|---|---|---|---|
| `pysystemtrade/futures_chain/pst/native` | 19 commodity roots, SP500, US10 | 1993-01-01 | 2011-05-31 | every return of the verdict |
| `databento/futures_chain/cme/1d`, `cme_ext/1d` | matching roots | 2010-06-01 | 2010-12-31 | cost units for the first window |
| same | G161's 23 commodity roots, ES, ZN | 2010-06-01 | 2021-12-31 | the post hoc row only |

No overlap with RES-001 to RES-004. The gate held: TC and LO rebuild to G163's saved series (largest daily gap 5e-8) and its rule
comes out as recorded (+1.147%, p 0.006). The seen window reproduces G163's recorded CME numbers too.

## 1. Exposure

- Beta to the 60/40, all months: TC −0.16 (t −1.7), LO +0.27 (t 2.9). Inside the down months: TC −0.23 (t −1.1), LO +0.52 (t 4.4).
- Holding less LO only reaches beta 0, so the beta match is **short 0.61 of LO**. TC had to beat that and all bills.
- TC is not a smaller long: gross notional 1.16 times LO's, net −0.09 against 1.07, net short on 52% of days.

## 2. TC against each LO-less

Errors by formula: Newey-West over calendar months, 5 lags (3 and 11 change no condition), with the size of the beta match treated as an
estimate. One-sided p. **Who computed what:** G182 (researcher session rf-team-g160-bond-state) first, from the saved series; then this
session from scratch with other code (`less_exposure_formula.py`). All 88 values both computed agree.

| version | size of LO | down months, full | without 2008 | 1994-2005 | all months | extra in down months (shape part) |
|---|---|---|---|---|---|---|
| **A, beta-matched** | −0.61 | +1.66%, t 2.6 | +1.42%, t 2.4 | +2.70%, t 1.8 | +1.38%, t 3.1 | +0.28%, t 1.0 |
| **B, bills** | 0 | +1.42%, t 3.8 | +1.26%, t 3.3 | +1.82%, t 4.5 | +0.86%, t 3.9 | +0.55%, t 1.8 |
| C, gross-matched | 1.16 | +1.10%, t 1.9 | +0.89%, t 1.6 | +1.29%, t 1.8 | +0.04%, t 0.1 | +1.07%, t 2.7 |
| D, net-matched | −0.08 | +1.45%, t 3.8 | +1.30%, t 3.3 | +1.93%, t 4.6 | +0.93%, t 4.1 | +0.52%, t 1.6 |
| E, down-beta-matched | −0.44 | +1.59%, t 3.6 | +1.24%, t 3.2 | +1.75%, t 3.9 | +1.23%, t 3.3 | +0.36%, t 0.8 |

The sizes of C and D are taken as known, so their errors leave that out.

Formula beside the bootstrap, for the numbers the conditions read:

| TC minus the baseline | value | t | p, formula | p, bootstrap (**not a basis**) |
|---|---|---|---|---|
| LO, down months (G163's rule) | +1.15% | 2.16 | 0.015 | 0.006 |
| A, down months | +1.66% | 2.58 | 0.005 | 0.005 |
| A, without 2008 | +1.42% | 2.37 | 0.009 | 0.007 |
| A, 1994-2005 | +2.70% | 1.81 | 0.035 | 0.073 |
| B, down months | +1.42% | 3.82 | <0.001 | <0.001 |
| B, without 2008 | +1.26% | 3.32 | <0.001 | <0.001 |
| A, extra in down months | +0.28% | 0.98 | 0.164 | 0.139 |
| B, extra in down months | +0.55% | 1.76 | 0.039 | 0.043 |
| A, curvature | 0.14 | 0.38 | 0.352 | 0.379 |

- Against A, 1.38 of the 1.66 points are there in every month. Only 0.28 is extra in down months.
- The extra against bills is mostly TC's small negative beta. Against a short of 0.16 of the 60/40 it falls to +0.13% (t 0.7).
- On 1994-2005 LO's beta is small (0.16), so the match takes short 1.34 LO and is unstable.

> The books in the table below are not brought to the same volatility; compare them by Sharpe only.

| alone, monthly | Sharpe | max drawdown | Calmar | Calmar without 2008 | Calmar 1994-2005 |
|---|---|---|---|---|---|
| TC | 0.89 | −12.5% | 0.81 | 0.75 | 0.86 |
| LO | 0.76 | −31.7% | 0.26 | 0.29 | 0.22 |
| A, short 0.61 LO | −0.91 | −69.5% | −0.09 | −0.10 | −0.11 |
| C, 1.16 LO | 0.76 | −35.9% | 0.26 | 0.30 | 0.22 |

## 3. Convexity: not seen

TC − A by quintile of the 60/40's month, worst to best: +1.40%, +1.89%, +0.78%, +0.92%, +1.89% (standard errors 0.53 to 0.71).
The curvature is $c$ = 0.14, t 0.4. The worst quintile is not above the second. With 42 months in it, this is "not seen", not "shown absent".

## 4. Placebo: 1,000 TC books with the signal moved in time (not a basis for the conclusion)

**Nothing in this section supports the conclusion** (DX155). It is kept as a record of what the plan ran.

| what is shifted | pass G163's rule | beat A and B | median gain over A | at or above TC's +1.66% | at or above TC's shape part |
|---|---|---|---|---|---|
| trend only, carry real | 9.0% | 41.6% | +0.58% | 2.0% | 27.4% |
| trend and carry | 0% | 8.2% | +0.07% | 0% | 7.6% |

Neighbouring offsets are alike (about 30 to 40 independent ones), so the shares are rough. What is lost with them: that the trend timing
is real, that about a third of the gain needs no trend, and that the protective part is ordinary. G182 proposes a replacement on real
data, not run: hold each market at TC's own average position and read what timing adds.

## 4b. G163's rule on fake hedges, real data

| in place of LO | window | gain over LO, down months | t | passes the old rule |
|---|---|---|---|---|
| bills | 1994-2011 | −0.27% | −0.6 | no |
| half of LO | 1994-2011 | −0.13% | −0.6 | no |
| short 60/40 at TC's beta (0.16) | 1994-2011 | +0.08% | 0.2 | no |
| short 60/40 at 10% volatility (1.07, post hoc) | 1994-2011 | +2.03% | 3.0 | **yes** |
| bills (post hoc) | 2011-2021 | +2.38% | 4.3 | **yes** |

So "holding less of LO does not pass the old rule" is true for 1994-2011 only, because LO made money in those down months. Against cash
the large short gains 2.30% in the down months (t 8.1) and loses 0.45% a month overall.

## 5. Inside the base-book proxy (204 months)

| commodity leg | Sharpe | max drawdown | Calmar | TC better on both, share of draws (**not a basis**) |
|---|---|---|---|---|
| TC (M-131) | 1.34 | −9.1% | 1.49 | |
| LO (M-130) | 1.09 | −21.3% | 0.58 | 88% |
| bills (M-136) | 0.90 | −14.6% | 0.62 | 94% |
| short 0.61 LO (M-137) | 0.40 | −33.9% | 0.10 | 100% |

One history, so no error can be given for drawdown or Calmar.

## 6. Conditions of the plan

| condition | at the run (bootstrap, shifted signals) | on numbers that may be used today |
|---|---|---|
| (a) beats A and B, full window and without 2008 | yes | **yes**, largest p by formula 0.009 |
| (b) top 10% of both placebos | yes | **cannot be read**, no real-data support yet |
| (c) better book on both measures | yes | **yes**, one history |
| (d) protective shape | no | **not seen** |

The run's verdict was "better than holding less, but as a source of return, not as a hedge". Its name needs (a), (b) and (c). Read
strictly today, with (b) open, the plan's own row is "cannot tell", and (b) is the missing condition. The formula errors were put in after
the results were known; they change neither (a) nor (d).

## 7. What this corrects

- **G163** (`eda.md`): "the hedge is mostly the removal of LO's equity beta" is wrong for 1994-2011. Dropping LO's beta explains 0.73 of the
  1.65-point difference between down and other months, and none of the +1.15% level in down months.
- **G174's page**: "the comparison arm often falls with stocks, so part of the result is mechanical" fits
  2011-2021 (post hoc), not 1994-2011.

## 8. Limits and process

- The same months picked the idea, so +1.66% is biased up and confirms nothing. This only rules on the "less exposure" reading.
- Betas use the whole window. The size −0.61 is itself loose, and the formula errors include that.
- **One fix after the first run.** The book table kept three empty opening months, which made the share-of-draws column read about 25% and
  Calmar slightly low. Fixed, rerun in full: no other number and no condition changed.
- **Post hoc, uncounted, outside the verdict:** the 2011-2021 rows and the 10%-volatility short (`less_exposure_posthoc.py`), and the
  formula errors with the rescaled 60/40 (`less_exposure_formula.py`).

Files: `less_exposure.py`, `less_exposure_posthoc.py`, `less_exposure_formula.py`, `build_less_exposure_page.py`; `results/less_exposure.json`,
`less_exposure_posthoc.json`, `less_exposure_formula.json`, `less_exposure_daily.csv.gz`, `less_exposure_placebo.csv`.
