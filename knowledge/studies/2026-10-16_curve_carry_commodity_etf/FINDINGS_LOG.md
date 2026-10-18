# Findings Log — Curve carry vs commodity ETFs

Lightweight running log (playground style). One dated entry per session.
Embargo: no data after 2025-03-25 was loaded in any entry below.

---

### 2026-10-16 — Pre-test of the Track B carry hypothesis (complete)

**Setup**
- Built `curve_carry.py`, which loads the signed-off Databento CME chain and yfinance ETF
  closes, both truncated and asserted at 2025-03-25 on session *and* availability date. Wrote
  and executed `notebooks/01_curve_carry_vs_etf.ipynb` (8 Plotly figures, 0 errors).
- Eight pairs: USO, USL (CL); UNG (NG); CPER (HG); CORN (ZC); SOYB (ZS); WEAT (ZW); GLD (GC,
  control). 1,361 ETF-months, rebalance 2010-06-30 → 2025-01-31, last outcome Feb 2025.
- Front/next picked by OI (FUT-KI-4), with OI joined as of its own T+1 availability. Curve
  excludes contracts near expiry (FUT-KI-3). Signal uses settles known strictly before the
  rebalance day.

**Data notes**
- Rank vs OI matters, as FUT-KI-4 warns. GC's naive rank-0/1 carry oscillates every month as
  serial months rotate through rank 0; the OI picker is smooth (notebook §2). The front contract
  equals rank 0 on 0% of GC/HG sessions and 58–72% elsewhere.
- Only 4 ranks are loaded for HG/GC/grains. When the active month is the last one loaded, the
  pair falls back to the eligible contract before it. HG's second point is an adjacent serial
  month 78% of the time.
- Corn's max-OI contract in summer is December (new crop), not the front. "Nearest active
  contract" is therefore the primary rule and "max OI" a variant.
- yfinance CPER has two one-day print errors (2014-12-04, 2015-02-02); both are nulled.

**Findings**
1. **Roll is predictable.** $C_t/12 \to R_{t+1}$: HAC t is 4.7–18.6 for all seven futures ETFs,
   rank IC is positive in all three sub-periods for all seven, and pooled ETF-FE slope is 1.07
   (CI 0.84–1.31). Per-ETF pass-through ranges from 0.83 (UNG) to 1.64 (USO). Values above 1
   reflect USO's early roll, its 2020 change, and the deferred holdings measured against a
   30-day spot proxy.
2. **GLD control passes.** GLD's roll component is t = −0.5 on GC carry. GC's own futures roll
   is t = 25, but GLD does not pay it.
3. **Returns are not predictable.** $C_t \to xr_{t+1}$: |t| < 1.6 for all eight ETFs, IC −0.12…
   +0.07, rank-IC signs mixed by sub-period (mostly negative 2010–19). Pooled ETF-FE β = −0.18,
   CI −0.73…0.38; $\beta = 1$ is rejected at t = −4.2. The spot proxy offsets the roll: β_spot is
   −0.96…−1.83 for the six non-copper futures ETFs, which is expectations-hypothesis behaviour.
4. **Variants**: 6 of 48 return tests reach |t| > 2, against ≈ 2.4 by chance.
   - USO/USL $\Delta C$ (t 3.1 / 4.9) is driven by Feb–Jun 2020; without that window both are t = 1.6.
   - UNG `carry_slope` −3.6, `d_carry` −2.8 and `carry_maxoi` −2.3 all have the *wrong* sign:
     NG backwardation follows spikes that mean-revert.
   - GLD `carry_rank` −2.5 is the serial-month artefact.
   - Picker robustness: α = 0.25 and `MIN_DTE + 10` leave the conclusions unchanged.
     `MIN_DTE + 10` is nearly identical, because at month-end the same contracts get picked.
5. **The long-only cross-section is flat.** Top-2 of six by carry: monthly rank IC 0.014
   (t = 0.36); top-2 minus equal weight −1.0% p.a. (t = −0.24).
6. **The naive timing rule is not timing.** Long if $C_t > 0$ beats buy-and-hold on CAGR for
   every commodity ETF, but it is invested only 8–38% of months during a commodity bear market.
   Against exposure-matched benchmarks: USO +3.4 pp, USL +2.0, WEAT +2.7 (12 long months),
   CPER +0.3, CORN −1.3, SOYB −0.7, UNG −12.2. Welch t on long-vs-flat months ranges −1.8…+1.5.
7. **The level effect is the real content.** Average roll component: UNG −2.2%/mo,
   WEAT −1.0%/mo, USO −0.8%/mo, CORN −0.4%/mo. These are close to average $C/12$
   (−2.1, −0.8, −0.4, −0.25). The curve is an accurate *cost* forecast, not a return forecast.

---

## Verdict — Track B idea card?

**No — not as posed.** Time-series curve carry does not predict next-month returns of the
matching commodity ETF, on any of the eight pairs, in the pooled panel, or in sub-periods. A
long-only six-ETF cross-section shows nothing either. The only robust relationship is carry →
roll drag, and that is close to an accounting identity. The spot path offsets it, so it does not
reach excess returns. The 95% CI on pooled pass-through (−0.73…0.38) rules out the
β ≈ 0.5–1 a tradable carry premium would need.

**Worth carrying forward, but not as a Track B idea card:**
- **Roll-drag forecast as a cost input** (Track A / WP-2.4-style cost model). Expected monthly
  roll ≈ $C_t/12$, with pass-through 0.8–1.6 by ETF and R² 0.04–0.83. It could inform vehicle
  choice (front-month USO vs 12-month USL in steep contango) or haircut trend positions in
  chronically contangoed ETFs such as UNG and WEAT. That is engineering, not alpha, so no
  `n_trials` budget is spent on it here.
- **If carry comes back, it needs a different design**: cross-sectional on a broad futures
  universe (20+ roots, beyond what is loaded today), with the ETF only as the execution leg.

**Main caveats** (details in README)
1. The ETF set is survivorship-selected, and its holdings differ from $F_1$/$F_2$: USO changed
   its contract mix in Apr-2020, the Teucrium funds hold deferred months, and CPER follows a
   curve-shape index.
2. The 30-day constant-maturity "spot" is a proxy, often extrapolated for grains, so the
   spot/roll split depends on it (the 60-day version agrees).
3. The curves are thin: 4 ranks for HG/GC/grains, and no 12-month seasonal-neutral carry for
   NG or grains.
4. The power is limited. Per-ETF SE(IC) ≈ 0.077, so small per-ETF effects are not excluded;
   the regressors are persistent (Stambaugh bias reported); and there are ≈ 84 return-target
   evaluations (see `trials_log.md`).
5. The window is 2010-06 → 2025-02 only (embargo): one commodity bust plus the 2021–22 boom.
   2020 H1 dominates the CL results.
6. Gross only. yfinance prices are unverified.

- Files: `curve_carry.py`, `notebooks/01_curve_carry_vs_etf.ipynb`, `README.md`,
  `trials_log.md`, `data/etf_adjclose_yf.csv`, `data/fred_DTB3.csv`
- Status: COMPLETE

<!-- Add new dated entries above this line as you research. -->
