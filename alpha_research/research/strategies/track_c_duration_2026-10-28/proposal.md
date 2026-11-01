# 2026-11-01: created by Claude (Track C session) — adversarial review of the IDEA-049 quick-screen PASS; recommendation NO-GO.

# Track C — Treasury duration: adversarial review and proposal input

**Recommendation: NO-GO.** Do not spend a formal review on `duration_carry_ts_idea049`. It passed
the quick screen as written, and the pass stands in the ledger, but what passed is mostly bond drift,
and the expression an ETF account can hold does not beat IEF, the track's benchmark. The owner can
overrule this; nothing here is a promotion or a kill of the card.

Numbers below come from [`adversarial_diagnostics.py`](adversarial_diagnostics.py) and the screens'
`verdict.md`. Specs were committed before any run ([preregistration](preregistration.md), `96acde7`).
Sample 2003-01 to the embargo clock 2025-04-28 (2010-06 for ZQ).

## The three screens (family `rates_curve`, n_trials 5)

| Spec | Verdict | Primary | NW t | BH p | Beats baselines | Folds > 0 |
|---|---|---|---|---|---|---|
| `duration_carry_ts_idea049` (`ac9aa96981da`) | **PASS** | IC 0.223, 63d | 2.64 | 0.021 | yes (α t 0.82, 0.64, 1.93) | 4/5 |
| `duration_carry_xs_idea049` (`7b57ae7e7e19`) | FAIL | rank IC −0.064, 21d | −1.76 | 1.0 | no | 0/5 |
| `policy_path_zq_idea050` (`5baf309c2999`) | FAIL | IC 0.069, 63d | 0.58 | 0.70 | no | 2/5 |

## Hypothesis and mechanism

Holding duration is paid a term premium, and carry + roll-down is its visible part, so duration
should earn more when carry is high ([IDEA-049](../../../../knowledge/reports/IDEAS.md#idea-049)).
Who pays: borrowers funding long; who accepts too little: LDI, HQLA and reserve buyers, and the Fed
under QE.

## Contradicting evidence: claim → source → how much it hurts

1. **The IC is mostly drift.** The gate's t 2.64 tests IC > 0, and an always-long score passes that
   alone (IC 0.180, t 2.22). The signal's edge over it is 0.043, **NW t 0.74**; before 2021 it is
   0.015 (t 0.28). The baseline gate only asks for a higher IC and a positive α. → *Fatal for the
   claim of timing; the rank IC (0.151, t 1.90) keeps a weak pulse.*
2. **The tradable book does not beat the benchmark.** ETFs are long-only (D3), and the signal book
   is net short a bucket on 19% of days. Long/flat nets Sharpe **0.361 vs 0.365 for IEF buy-and-hold**
   (0.286 for equal weight); α vs IEF +0.50%/yr, **t 0.53**, β 1.08. It is flat on 9% of days: it is
   nearly IEF with a seldom-used switch. By era: 0.68 vs 0.76 (2003–12), 0.56 vs 0.51 (2013–20),
   −0.67 vs −0.63 (2021–25). → *Fatal for a Track C stream.*
3. **It would miss the formal gates.** Spanning α needs t ≥ 1.96 (joint t 1.51 here, 0.53 vs IEF).
   PSR(0) of the long/flat book is 0.956 (kurtosis 13.5) before any deflation; the `novel` DSR gate is
   0.95, so five trials take it below. → *A formal run would be spent to confirm this.*
4. **Few independent cycles.** The score has a 38-month half-life and changed sign 6 times in 22
   years on IEF; 5,551 daily ICs are a handful of curve cycles. Dropping 2011 alone halves the edge
   over EW (0.043 → 0.020). → *Serious: the t-stats overstate the evidence.*
5. **It faded.** IC 0.410 in the first half, 0.036 (t 0.5) in the second; 2017–20 IC 0.037 vs EW
   0.268, rank IC −0.151. Fama–Bliss (1987), Campbell–Shiller (1991) and Koijen et al. (2018) all
   predate or overlap the fade (IDEA-010). → *Serious.*
6. **The 2021 break is the mixed part.** Since 2021 the IC is −0.156 (t −0.98), better than always
   long (−0.325), with a rank IC of +0.279 (t 1.22): carry did flag the bad era. The gap (0.170,
   t 0.82) is not significant and long/flat still lost like IEF, because yields rose while carry was
   still positive and the inversion came too late. → *Weak support at best; one regime.*
7. **The cross-section contradicts the risk-premium story.** Ranking the same score across the ladder
   gives the wrong sign in all five folds. Part of that is duration drift (per-unit-duration carry
   favours the front end, the long end earned more); and SHY shows no timing at all (corr −0.001)
   though it is where carry per unit of risk is largest. → *Moderate.*
8. **Literature.** Out-of-sample work finds bond-return forecasts add little: Thornton & Valente
   (2012, RFS) find forward rates give no systematic economic value; Sarno, Schneider & Wagner (2016,
   JEF) find statistical but not economic gains over the expectations hypothesis. Bauer & Hamilton
   (2018, RFS) warn of small-sample distortions, though they keep the slope as a robust predictor —
   which fits a real, small effect. Gargano, Pettenuzzo & Timmermann report more economic value for
   real-time investors. → *Consistent with this result: a true statistical effect, too small to
   trade.* Searched the library, `VERDICTS.md` and the web; the "simpler explanation" here is the
   drift of the sample, not another factor.

**In its favour:** not an artefact. The result survives dropping the DGS30 years (IC 0.220 vs EW
0.190), the ZQ window (0.137 vs 0.091) and ±20% durations (0.222–0.224), and timing shows on four of
five buckets (corr 0.17–0.23).

## Data assessment

FRED (`signoff WARN`, FRED-KI-1/2 do not touch these series) and the ETF core pool are signed off;
total-return adjusted opens; PIT by availability date, ffill ≤ 5 sessions. **One open point:** the lake
has daily DGS30 values through 2002–06, when Treasury had suspended the 30-year; their provenance is
unchecked, and the sensitivity above shows they do not matter here. IEI enters in 2007 and ZROZ in
2009, so the early sample is three ETFs. Liquidity is no constraint at $100k; turnover 2.3×/yr at 5bp
costs about 0.1%/yr. No costs or integer sizing beyond that were tested.

## Construction and manifest, if overruled

Long/flat duration with idle cash in BIL (WP-2.3 `construct`), benchmark IEF, `n_trials` 5 as the
floor, evidence `novel`. The pre-committed rules would be the `factory_config.yaml` gates unchanged.

## What is left of Track C

- ZN trend was not screened: Track A's trend family already failed with SHY/IEF/TLT/TIP in it.
- IDEA-050's FAIL stops that line. The DGS2 − DFF proxy was only to run on a pass, so it stays unrun.
- Carry as a **conditioner** (does it lower duration in a book?) is the one untested use of the
  post-2021 result. That would be a new pre-registered trial, and the evidence for it is thin.
