# Addendum — is IDEA-105 a hedge, or only less exposure? (G178)

*2026-12-20 · researcher session spare-4 · train sandbox: no trial, no counted look, no simulated return, nothing from
2022 on · plan [less_exposure_plan.md](less_exposure_plan.md) committed first, d36b702f 2026-12-20T16:51:42+08:00;
script 830d6210 16:53; first run 16:55, rerun after one fix 16:58 · owner page [less_exposure.html](less_exposure.html)*

**Verdict, by the criteria fixed in the plan: better than holding less, but as a source of return, not as a hedge.**

| window | TC, down months | LO, down months | gap (G163's rule) | TC − bills | TC − beta-matched LO | TC, all months |
|---|---|---|---|---|---|---|
| 1994-03..2011-05, pysystemtrade, 82 of 207 months (the verdict) | +1.42% | +0.27% | +1.15% | +1.42%, p < 0.001 | +1.66%, p 0.005 | +0.86% |
| 2011-08..2021-12, CME, 34 of 125 months (post hoc, seen) | −0.03% | −2.38% | +2.36% | −0.03%, p 0.52 | −0.48%, p 0.85 | 0.00% |

- **1994-2011: the gain is TC's own return.** LO did not lose in the proxy's down months, so bills instead of LO would have
  *lost* 0.27% a month there. None of the +1.15% is "less exposure".
- **2011-2021: the gain is only the absence of LO.** TC made nothing, and bills did as well.
- **Neither window shows a payoff that grows with the fall.**

So the card should be judged as a source of return. On that count its last ten seen years averaged 0.00% a month.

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

| version | size of LO | down months, full | without 2008 | 1994-2005 | all months | extra in down months (shape part) |
|---|---|---|---|---|---|---|
| **A, beta-matched** | −0.61 | +1.66%, p 0.005 | +1.42%, p 0.008 | +2.70%, p 0.073 | +1.38% | +0.28%, p 0.139 |
| **B, bills** | 0 | +1.42%, p < 0.001 | +1.26%, p < 0.001 | +1.82%, p < 0.001 | +0.86% | +0.55%, p 0.043 |
| C, gross-matched | 1.16 | +1.11%, p 0.020 | +0.89%, p 0.037 | +1.29%, p 0.021 | +0.04% | +1.07%, p 0.001 |
| D, net-matched | −0.08 | +1.45%, p < 0.001 | +1.30%, p < 0.001 | +1.93%, p < 0.001 | +0.93% | +0.52%, p 0.062 |
| E, down-beta-matched | −0.44 | +1.59%, p 0.012 | +1.24%, p 0.010 | +1.75%, p 0.020 | +1.23% | +0.36%, p 0.234 |

- Against A, 1.38 of the 1.66 points are there in every month. Only 0.28 is extra in down months.
- The extra against bills is mostly TC's small negative beta. Against a short of 0.16 of the 60/40 it falls to +0.13% (p 0.34).
- On 1994-2005 LO's beta is small (0.16), so the match takes short 1.34 LO and is unstable.

| alone, monthly | Sharpe | max drawdown | Calmar | Calmar without 2008 | Calmar 1994-2005 |
|---|---|---|---|---|---|
| TC | 0.89 | −12.5% | 0.81 | 0.75 | 0.86 |
| LO | 0.76 | −31.7% | 0.26 | 0.29 | 0.22 |
| A, short 0.61 LO | −0.91 | −69.5% | −0.09 | −0.10 | −0.11 |
| C, 1.16 LO | 0.76 | −35.9% | 0.26 | 0.30 | 0.22 |

## 3. Convexity: not seen

TC − A by quintile of the 60/40's month, worst to best: +1.40%, +1.89%, +0.78%, +0.92%, +1.89% (standard errors 0.53 to 0.71).
The curvature is $c$ = 0.14, p 0.38. The worst quintile is not above the second. With 42 months in it, this is "not seen", not "shown absent".

## 4. Placebo: 1,000 TC books with the signal moved in time

| what is shifted | pass G163's rule | beat A and B | median gain over A | at or above TC's +1.66% | at or above TC's shape part |
|---|---|---|---|---|---|
| trend only, carry real | 9.0% | 41.6% | +0.58% | 2.0% | 27.4% |
| trend and carry | 0% | 8.2% | +0.07% | 0% | 7.6% |

The trend timing is real on this window. About a third of the gain needs no trend, and the protective part is ordinary. Neighbouring
offsets are alike (about 30 to 40 independent ones), so the shares are rough.

**G163's rule on fake hedges, real data:** bills for LO (p 0.68), half LO (same p) and a short 60/40 at TC's beta (p 0.41) do not
pass. A short of the 60/40 at 10% volatility does (+2.03%, p < 0.001; post hoc). So G176's simulated result holds for a large short, not for holding less LO.

## 5. Inside the base-book proxy (204 months)

| commodity leg | Sharpe | max drawdown | Calmar | TC better on both, share of draws |
|---|---|---|---|---|
| TC (M-131) | 1.34 | −9.1% | 1.49 | |
| LO (M-130) | 1.09 | −21.3% | 0.58 | 88% |
| bills (M-136) | 0.90 | −14.6% | 0.62 | 94% |
| short 0.61 LO (M-137) | 0.40 | −33.9% | 0.10 | 100% |

## 6. Conditions of the plan

(a) beats A and B on the full window and without 2008: **yes**. (b) top 10% of both placebos: **yes**. (c) better book on both measures:
**yes**. (d) protective shape: **no**.

## 7. What this corrects

- **G163** (`eda.md`): "the hedge is mostly the removal of LO's equity beta" is wrong for 1994-2011. Dropping LO's beta explains 0.74 of the
  1.65-point difference between down and other months, and none of the +1.15% level in down months.
- **G174's page**: "the comparison arm often falls with stocks, so part of the result is mechanical" holds for 2011-2021, not for 1994-2011.

## 8. Limits and process

- The same months picked the idea, so +1.66% is biased up and confirms nothing. This only rules on the "less exposure" reading.
- Betas use the whole window. The deciding p re-estimates the match in every draw; with the size fixed it is below 0.001.
- **One fix after the first run.** The book table kept three empty opening months, which made the share-of-draws column read about 25% and
  Calmar slightly low. Fixed, rerun in full: no other number and no condition changed.
- **Post hoc, uncounted, outside the verdict:** the 2011-2021 row and the 10%-volatility short (`less_exposure_posthoc.py`).

Files: `less_exposure.py`, `less_exposure_posthoc.py`, `build_less_exposure_page.py`; `results/less_exposure.json`,
`less_exposure_posthoc.json`, `less_exposure_daily.csv.gz`, `less_exposure_placebo.csv`.
