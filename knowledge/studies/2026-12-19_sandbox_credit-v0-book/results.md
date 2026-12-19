# Results — G170: V0 inside the book, and an honest prior (IDEA-100)

*Run 2026-12-19, after plan.md (57d46ab1). Uncounted train sandbox (DX136): no return after 2021-12-31 was read; past it
only the session count. Page in Chinese: `v0_book.html`.*

## Verdict

**Recommend closing the card: premium real, too small for the holdout.** The central documented prior (Sharpe 0.19, net
of fund fees) gives P(t ≥ 2) = 0.056 over 2022-01-03..2026-11-27 (4.88 years), under the 10% line. Passing the line needs
a true Sharpe of 0.325. **The lead has to accept the source:** the longest history (investment grade, 1936-2014, 0.37)
gives 0.119, or 0.103 net of LQD's fee.

## 1. Book view, 2010-2021 (after R1's costs)

| arm | Sharpe | gain | line 2·SE | max DD | Calmar | 2011 | 2015-16 | 2020 |
|---|---|---|---|---|---|---|---|---|
| A, R1 (M-070) | 0.56 | | | −5.8% | 0.30 | +0.7% | −0.5% | −0.4% |
| with HC (M-117) | 0.67 | +0.11 | 0.31 | −4.4% | 0.53 | −0.0% | −0.5% | −2.3% |
| with V0 (M-125) | 0.66 | +0.10 | 0.30 | −5.3% | 0.48 | +0.9% | −0.6% | −2.3% |
| with V3 (M-126) | 0.67 | +0.11 | 0.30 | −4.5% | 0.53 | +0.4% | −0.5% | −2.3% |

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
