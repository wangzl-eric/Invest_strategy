# EDA plan — IDEA-110 Fallen angels instead of broad high yield

*Written 2026-12-21 by researcher session rf-team-g162-credit-hedge (goal G225). Committed **before** any data of the
funds below was read (DX42, design §3a step 3): when this plan was written, no price or return of ANGL, FALN, HYBB, SHYG,
VCSH or IGSB had been ingested, and none of HYG, LQD or IEF had been read for this card. Anything added after the first
data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look reads the
training period only, to 2021-12-31 (DX52). The six new funds are read only after the owner signs off their verification.*

## 0. What is tested, what it is held against

The card swaps the fund that holds the base book's high-yield credit: ANGL (fallen-angel index, from 2012-04-10; FALN,
a second index, from 2016-06-14) instead of HYG. The claim is not that ANGL beats HYG, which a plain BB tilt or a longer
duration could do, but that **the excess that is left after those two is concentrated in the two years after a wave of
downgrades**, when forced sellers have just dumped bonds into the fallen-angel index. The two rival explanations are
named now, before any data:

- **BB tilt** (Frazzini and Pedersen 2014, Table 7 Panel B: the Ba bucket has the highest alpha of the rating buckets):
  the fallen-angel funds hold 73-85% BB bonds against HYG's 60%. A BB tilt pays steadily, not in waves.
- **Duration**: FALN's effective duration is 4.38 years against HYG's 3.13 (issuer pages, 2026-12-17); the excess then
  moves with Treasuries.

## 1. Economic chain

- **Who:** insurers (a jump in the NAIC capital charge when a bond leaves investment grade), investment-grade index funds
  (they drop the bond at the month-end after the cut) and investment-grade-only mandates sell; the high-yield buyers are
  fewer and want a discount; ANGL's and FALN's indexes buy the bond at that same month-end and keep it with no time limit.
- **Pressure:** a block of supply in the months of a downgrade wave, unrelated to the issuers' value. Two waves fall inside
  ANGL's training years, fixed now from public reports as remembered (not re-checked against a list of downgrades, which
  is paid) and not from any data: **W1, 2015-12 to 2016-03** (energy and
  metals issuers cut as oil fell), **W2, 2020-02 to 2020-05** (Kraft Heinz in February, then Ford, Occidental and others in
  March to May). A wave is dated by the month its downgrades began.
- **Trace:** the fallen-angel fund falls by more than its controls explain in the wave months (it is buying what the
  sellers dump) and recovers by more in the following months: a V in its residual return.
- **Returns:** a positive residual over HYG, LQD and IEF in the 24 months after a wave starts, larger than in the other
  months. In the base book: a better return per unit of risk for the credit sleeve, measured against HYG at the same
  volatility.

## 2. The rule and the controls, fixed before any data

- **Monthly returns.** Total returns from the lake's forward total-return index (`load_etf_panel`), summed over each
  calendar month's sessions, over 3-month bills (DTB3, `load_cash`). Month ends 2012-05 to 2025-09 for ANGL, 2016-07 to
  2025-09 for FALN, 2020-11 to 2025-09 for HYBB.
- **Residual.** $e_t = r^{FA}_t - (\alpha + \beta_H\, r^{HYG}_t + \beta_L\, r^{LQD}_t + \beta_I\, r^{IEF}_t)$, one OLS fit
  per fund on its own months **to 2021-12 only**, then applied unchanged to 2022-2025-09. HYG and LQD bracket the rating
  (a BB fund sits between them), IEF takes the duration difference. The coefficients are reported, not tuned.
- **Wave clock.** $w_t = +1$ in the 24 months after the start month of W1 or W2 (2016-01 to 2017-12, 2020-03 to 2022-02),
  $-1$ otherwise. The 24 months follow Ben Dor and Xu's horizon as described second-hand (not read: see `citations.md`);
  12 months is the one sensitivity, reported beside it in `eda.md`, never a look.
- **Same volatility.** Where ANGL and HYG are compared as holdings, HYG is scaled to ANGL's volatility over the same
  months, read once over 2012-05 to 2021-12. No rolling scaling (it would add a vol-timing rule to the comparison).
- **Index change.** ANGL's index became the 10% constrained ICE index on 2020-02-28 (H0CF; the unconstrained H0FA before).
  Reported in P4; not used to cut the sample.
- **The Fed's corporate credit facility.** On 2020-04-09 the Fed's secondary-market facility was widened to recent fallen
  angels and to high-yield ETFs, and it bought until 2020-12-31: a price-insensitive buyer in W2's recovery. The W2
  window is reported with and without 2020-04 to 2020-12 (descriptive; the look keeps the declared clock).

## 3. Implications

`check` is the function name in `checks.py`; `tier` is `descriptive` or `predictive` (a predictive row is a P7 look, §5).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `seller_on_record` | who | the forced seller is documented outside our data | the papers in `citations.md` (Ellul and others 2011; Dick-Nielsen and Rossi 2019), against Ambrose, Cai and Helwege 2012 | a named seller under a rule | — (not testable with free data: no free series of downgrades or insurer trades) | descriptive |
| `wave_drawdown` | pressure | in W1 and W2 the fallen-angel fund falls by more than HYG, LQD and IEF explain | $e_t$ summed over each wave's months, ANGL (both waves) and FALN (W2) | negative in both waves | zero or positive in both | descriptive |
| `wave_v_shape` | trace | the residual falls into the wave and recovers after it | cumulative $e_t$ from 6 months before to 24 months after each wave start, ANGL and FALN | a V: below zero at the wave's end, back above the pre-wave level within 24 months | no fall, or a fall that never recovers | descriptive |
| `steady_or_wave` | returns | the residual is larger after waves than in other months (the forced-sale claim), not the same everywhere (the BB-tilt claim) | mean $e_t$ in $w_t=+1$ months against $w_t=-1$ months, 2012-05 to 2025-09 | larger after waves | equal, or larger outside the waves: then the excess is a steady tilt | descriptive |
| P7-1, P7-2, P7-3 | returns | the wave clock predicts next month's excess (§5) | §5 | slope > 0 | slope ≤ 0 | predictive |
| `bb_tilt_rival` | failure: BB tilt | ANGL earns more than a BB-only fund at the same duration | ANGL against HYBB, 2020-11 to 2025-09, monthly, with IEF for the duration difference | a positive difference | ANGL ≈ HYBB: the excess is the BB tilt. Only after W2, and only 59 months | descriptive |
| `duration_part` | failure: `rates_rising` | the excess over HYG is not just longer duration losing in rate rises | $e_t$ and the raw ANGL − HYG difference in `rates_rising` months against the rest; 2022 shown on its own | the residual about the same in both | the residual is negative in rate rises: the IEF control is too weak | descriptive |
| `fed_buyer` | failure: `qe_expanding` | W2's recovery is not only the Fed's buying | the post-wave residual of W1 (no official buyer) against W2's, and W2's with 2020-04 to 2020-12 left out | positive after W1 as well | positive only in W2, and gone without the Fed's months | descriptive |
| `deep_recession` | failure: `equity_bear` | in equity bear markets the fallen-angel fund does not fall far below HYG on defaults | $e_t$ and the drawdown of ANGL against HYG (same volatility) in `equity_bear` months | a residual near zero | a large negative residual that does not recover | descriptive |
| `old_angels` | failure: dilution | the effect survives the funds holding old fallen angels | — | — | not measurable: no free history of the funds' holdings by downgrade date | descriptive |
| `cost_and_liquidity` | implementation | the fund can be held in the book's size | expense ratios (ANGL 0.25%, FALN 0.25%, HYG 0.49%), median daily dollar volume, 2024-10 to 2025-09 | ample for the book's size | median daily dollar volume below 50 times the sleeve's position | descriptive |

## 4. Standard panels

- **P1 signal and input audit** — required. Coverage, first session (= inception), gaps of each fund; ANGL, FALN, HYBB, HYG
  growth of $1 over bills on one chart; the residual $e_t$ through time with W1 and W2 shaded.
- **P2 linear relation** — used: the residual regression of §2 per fund, coefficients and $\alpha$ with Newey-West
  standard errors (lag 3), train fit 2012-05 to 2021-12, and the same fit read to 2025-09-30 for comparison.
- **P3 tails** — used: the owner judges a sleeve on drawdown and tails, not on Sharpe alone. Worst month, maximum
  drawdown and the beta to SPY in SPY's worst 10% of months, ANGL against HYG at the same volatility.
- **P4 events, regimes and change over time** — required. W1, W2, the index change of 2020-02-28, the Fed facility
  (2020-03-23 announced for investment grade, 2020-04-09 widened, ended 2020-12-31); the residual by period (2012-2015,
  2016-2017, 2018-2019, 2020-2021, 2022-2025-09) and by `equity_bear`, `rates_rising`, `qe_expanding`.
- **P8 redundancy** — required. Correlation of $e_t$ with SPY, LQD, IEF and with the base book's credit sleeve (LQD, HYG,
  EMB equal weight) over bills; overlap with the static spread premium closed in IDEA-100 (HYG hedged by IEF).
- **P5 multi-asset rotation** — not used: one fund against another, not a cross-section.
- **P6 futures curve** — not used: no futures.

SHYG, VCSH and IGSB are ingested with the six funds (the lead's list for G225 and G226) but **are not read by this EDA**;
they belong to the credit-ladder part of G226.

## 5. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in the card's family `credit`. A look reads the training period only: the tool cuts
the score and the returns at 2021-12-31 and refuses a later clock (DX52).

**Score.** The last trading day of month $t$ carries the wave clock $w_{t+1}$ of the coming month ($+1$ in the 24 months
after a wave start, $-1$ otherwise; known in advance, since the wave dates are fixed in §1 from the public record); other
days are blank. The forward return is the next 21 sessions, so the slope is half the difference in mean excess return
between post-wave months and the rest, with a Newey-West t (lag 21).

- P7-1: is ANGL's total return minus HYG's larger in the 24 months after a downgrade wave, month ends 2012-04 to 2021-11, horizon 21 sessions, time_series
- P7-2: is ANGL's residual after HYG, LQD and IEF (§2, fit to 2021-12) larger in the 24 months after a downgrade wave, month ends 2012-04 to 2021-11, horizon 21 sessions, time_series
- P7-3: is FALN's total return minus HYG's larger in the 24 months after a downgrade wave, month ends 2016-06 to 2021-11 (W2 only), horizon 21 sessions, time_series

Order: P7-1, P7-2, P7-3, each run once whatever the one before shows. No look is added after a result. Two waves (one for
FALN) are few independent cases: a slope of the expected sign is read as consistent with the claim, not as proof, and the
eda.md says so.

## 6. Data windows (declared in `study.yaml`)

| Input | Frequency | Read from | Read to | Status |
|---|---|---|---|---|
| `yfinance/bars/etf_us/1d`: ANGL, FALN, HYBB (and SHYG, VCSH, IGSB, not read here) | daily | each fund's first session | 2025-09-30 (descriptive), 2021-12-31 (looks) | unverified: ingested and verified in G225, waits for the owner's sign-off; nothing read before it |
| `yfinance/bars/etf_us/1d`: HYG, LQD, IEF, EMB, SPY | daily | 2012-04-01 | same | signed off |
| `fred/macro/global/native`: DTB3 (cash), DGS10, CPIAUCSL, WALCL (regime proxies) | daily / monthly / weekly | 2011-01-01 | same | signed off |

One vendor per series end to end (DX146): every fund from yfinance alone. No window in `RESERVATIONS.yaml` is read.
