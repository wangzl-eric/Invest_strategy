# Results — G170: V0 inside the book, and an honest prior (IDEA-100)

*Run 2026-12-19, after plan.md (57d46ab1). Uncounted train sandbox (DX136): no return after 2021-12-31 was read; past it
only the session count. Page in Chinese: `2026-12-19_IDEA-100_久期对冲信用利差_回测.html`.*

## Verdict

**Recommend closing the card: premium real, too small for the holdout.** The central documented prior (Sharpe 0.19, net
of fund fees) gives P(t ≥ 2) = 0.056 over 2022-01-03..2026-11-27 (4.88 years), under the 10% line. Passing the line needs
a true Sharpe of 0.325. **The lead has to accept the source:** the longest history (investment grade, 1936-2014, 0.37)
gives 0.119, or 0.103 net of LQD's fee.

**Lead decision, 2026-12-19 (DX54): IDEA-100 closed.** Premium real, too small for the holdout; book gain a third of the ladder line. The lead accepted the
1988-2014 source; the second ground holds at the 1936-2014 Sharpe too.

*Note, 2026-12-23: the first ground, the pass chance against a 10% line, is history; that line was abolished on 2026-12-21
(DX165). What still speaks against the card is measured: the book's Sharpe rises by 0.10 (0.56 to 0.66) against a line of
0.30, and the base book already earns this risk in its credit sleeve. The module alone reads differently by form: levered toward
a 10% volatility target it cannot be told from zero (EDA: t 0.65), while the plain pair V0 can (Sharpe 0.45, t 2.19 from 2003-08; 0.55,
t 2.31 from 2008-05), before counting that this form was picked after the fact. In the Covid fall of 2020 the end date decides:
from 19 February to 23 March the book with V0 lost 2.3% against 0.4% for R1, to 18 March 3.7% against 4.3%. The lead
confirmed the close on 2026-12-23 without the pass chance.*

## 1. Book view, 2010-2021 (after R1's costs)

> The books in the table below are not brought to the same volatility; compare them by Sharpe only.

| arm | Sharpe | gain | line 2·SE | max DD | Calmar | 2011 | 2015-16 | 2020 |
|---|---|---|---|---|---|---|---|---|
| A, R1 (M-070) | 0.56 | | | −5.8% | 0.30 | +0.7% | −0.5% | −0.4% |
| with HC (M-117) | 0.67 | +0.11 | 0.31 | −4.4% | 0.53 | −0.0% | −0.5% | −2.3% |
| with V0 (M-133) | 0.66 | +0.10 | 0.30 | −5.3% | 0.48 | +0.9% | −0.6% | −2.3% |
| with V3 (M-134) | 0.67 | +0.11 | 0.30 | −4.5% | 0.53 | +0.4% | −0.5% | −2.3% |

Checks: arm A equals G144's saved R1 to 5e-9 a day, B-HC equals G162's saved arm B to 5e-11. V0's stand-alone lead over
HC (0.55 against 0.23) is gone: the three books correlate 0.99 and hold the same average credit (0.41 of capital),
because R1's yearly inverse-volatility fit gives the calmer V0 a larger slot (0.15-0.49 against 0.11-0.20). That reading
is post hoc.

## 2. Prior and power

Source: Asvanunt and Richardson (2017), credit excess return over duration-matched Treasuries.

| prior | Sharpe | P |
|---|---|---|
| **central: ½ IG + ½ HY, 1988-2014 indices, correlation 0.7 (assumed), net of fund fees** | 0.19 | **0.056** |
| the same, gross of fees | 0.24 | 0.070 |
| IG alone, 1988-2014 | 0.13 | 0.043 |
| IG 1936-2014 (spliced by the authors: Ibbotson to 1988-07, then Barclays IG) | 0.37 | 0.119 |
| the same, net of LQD's fee | 0.33 | 0.103 |
| not a prior: V0 on the train years | 0.55 | 0.215 |
| not a prior: V0 on the LQD-only years | −0.07 | 0.016 |

- **Why the long history is not the centre:** half of V0 is high yield; the pre-1988 bonds were long-dated, high-grade and
  not investable; the same investment-grade series has 0.13 once it is an investable index.
- **The choice was not blind:** plan §3 fixed the centre before the calculation, but the rough P of each candidate had been
  worked out while the plan was written.
- **In the book:** over 4.88 years the line is 0.46. The train gain (+0.10) gives P 0.058, the gain scaled to the prior
  (+0.03) gives 0.032.

## 3. Spec path: nothing written, nothing run

- `signal.yaml` (screen rule set 3) does not fit: it scores by IC, and V0's weights are constant, so it has no score.
- `condition.yaml` does not fit: it tests a gate on a base book, and replacing a module of R1 is not a gate. R1 is not a
  `construct` either; its code lives in the G141 and G144 study folders.
- The path that fits is a pool `manifest.yaml` (review rule set 2, costs included), which needs R1 and V0 written as one
  weights-contract runner. That is new code, not worth writing if the card closes.
- So there is no `lead prior` file: it needs a spec. The prior is in `results/prior.json`. G169's "NW t ≥ 2 gross" is dropped.

## 4. V3's Sharpe, 0.44 or 0.471

Both are right. G169 reports Sharpe from daily returns (V3 0.437); from monthly returns it is 0.471. The other variants
move less: V0 0.547 / 0.549, V1 0.228 / 0.238, V2 0.228 / 0.240.

## 5. Failure review (G132; from saved G162, G169 and G170 results, no new run)

### Where it failed

Two lines, neither passed. **Power:** P(t ≥ 2) 0.056 against 0.10. **Book gain:** +0.10 Sharpe against 0.30. The links of
the chain did not break: the pair earns a positive return on the train years (V0 Sharpe 0.55, t 2.31) and the hedge removes
the level of rates (G162: beta −0.07). The size of the premium is the weak point.

### Why, in the data

- **The premium is paid outside crashes and largely given back in them.** V0 in the five windows: 2008 −17.0%, 2011 −5.4%,
  2015-16 −6.6%, 2018 Q4 −5.0%, 2020 −18.4%. Without them its Sharpe is 1.72; with them 0.55. Five crashes is too few to
  time them.
- **The sample that looked good starts after the calm.** V0's Sharpe is −0.07 on the LQD-only years 2003-08..2008-04.
- **In the book the gain comes from a few years.** The V0 book's yearly return minus R1's: 2012 +3.3 points, 2017 +2.3,
  2016 +1.9, 2010 +1.0; 2014 −0.9, 2020 −0.2; the other six between 0 and +0.7. Ten positive years of twelve still do not add up to 2 SE.
- **Too few years.** At Sharpe 0.19, P reaches 0.10 only after about 15 years, against 4.88 in the holdout.

### Scope comparison

The choice fixed by assumption was how the pair is sized. The same years under the alternatives:

| sizing | alone, 2008-05..2021-12, Sharpe (gross) | in R1, 2010-2021, gain (net) | 2020 window in R1 |
|---|---|---|---|
| HC: 10% volatility target | 0.23 | +0.11 | −2.3% |
| **V0: half and half, no scaling** | 0.55 | +0.10 | −2.3% |
| V3: scaled, long side capped at 1x | 0.44 | +0.11 | −2.3% |

Sizing matters alone and not in the book. No version comes near the 0.30 line, so the close does not rest on picking V0.

### What to add

No refined hypothesis is proposed for this module now: a better rule cannot repair a holdout of 4.88 years. Two things
would change the picture, both untested. (1) **Longer data:** duration-matched credit index returns from 1988, one vendor
end to end (DX146), would give a test with enough years; not in the lake. (2) **A fixed slot in the book,** so that R1's
inverse-volatility fit does not enlarge the calm pair; it faces the same short holdout, so it needs (1) first.
