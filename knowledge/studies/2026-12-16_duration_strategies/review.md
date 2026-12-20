# 2026-12-16: created by researcher session spare-4 (lead goal G147, owner by voice 2026-12-16).

# Treasury strategies that are not outright duration: a literature review (G147)

**Question.** The owner does not want the base book to hold Treasuries as outright duration. The proposal is to trade
the curve instead: "如果一直在降息…国债的 curve 很可能是从 inverted 到 normal…build 一个 momentum signal on
steepening". This review asks what academic and practitioner work says about Treasury strategies that do not hold the level
of rates, and which of them we can test.

**Kind.** Literature only: no market data were read. Sources, scores and how each was checked are in
[reading_list.md](reading_list.md). Formulas use $\ldots$ for inline math.

## The answer in five findings

1. **Treasury momentum is real, but it sits mostly in the level of rates, not the slope.**
   - Sihvonen (2024) finds that last month's Treasury return predicts next month's. The effect lasts one month and
     survives costs. It comes from the level factor and is not spanned by today's yields.
   - Momentum in the slope has thinner support. Durham (2013) runs duration-neutral momentum along the curve, 1996-2013:
     the long-only version earns up to 120 bp a year at an information ratio of 0.79. Newfound (2019) is gross of costs,
     scanned lookbacks of 1 to 14 months, and finds 4 to 8 months best for a duration-neutral 2s10s portfolio.
   - So the steepener-momentum idea is plausible but not documented. IDEA-097 is carded as `novel` evidence, and it
     must stand on its own trial.
2. **"Cuts turn the inverted curve back to normal" is a regularity in commentary, not a tested trading rule.**
   - Practitioners report that every cut cycle of the last 35 years steepened at some point (WisdomTree). ING's look at
     four cycles (1994-2015) finds the steepening starts **when cuts become imminent, not at the last hike**.
   - Cieslak (2018) gives the mechanism: forecasts of the short rate err most in easing cycles. Investors expect rates
     too high, so the front end rallies more than was priced.
   - Our own test of the priced path as a duration signal ([IDEA-050](../../reports/IDEAS.md#idea-050)) failed: IC
     0.069, Newey-West t 0.58. That card held duration, not the slope; a steepener isolates the front-end part of the
     same error.
3. **Term-premium forecasts are strong in sample and weak for an investor out of sample.**
   - In sample: Cochrane-Piazzesi reaches R² 44%. Ludvigson-Ng, Cieslak-Povala and ACM are also strong.
   - For an investor out of sample: Thornton & Valente (2012) find forward-rate models do not beat a no-predictability
     benchmark, and they worsen over time. Bauer & Hamilton (2018) show the macro predictors shrink after small-sample
     corrections.
   - Our [IDEA-049](../../reports/IDEAS.md#idea-049) matches this. Its PASS (IC 0.223) sat next to 0.180 for always
     holding duration, and it went no-go. No card.
4. **Carry and roll-down are the robust piece, and for a steepener they cut both ways.**
   - Koijen et al. (2018) find carry predicts global bond returns in level and in slope (10y-2y), and nearly all the
     slope-carry profit is in its timing (99%).
   - For a DV01-neutral steepener (long the 2-year, short the 10-year), the carry is roughly the gap in yield-per-DV01
     between the legs. Roll-down per unit of duration is usually largest at the front, so a steepener tends to earn
     carry on a normal curve and pay it on an inverted one.
   - The owner's entry point, an inverted curve before the first cut, is exactly when the steepener has negative carry.
     Momentum and carry pull against each other there; the EDA plan measures it (§2, `carry_when_inverted`).
5. **The base book's duration module rode a policy tailwind.**
   - Hillenbrand (2025) finds the fall in long yields since 1989 happened in the 3-day windows around FOMC meetings.
   - Our duration module's training-year Sharpe (TERM 0.72, G141) and its 45% share of risk are largely that one
     30-year move. That confirms the owner's worry.
   - A DV01-neutral curve trade removes the level, and with it the tailwind. Expect a lower stand-alone Sharpe than
     TERM's. Its value would be a return stream that does not lose when all rates rise together (2022) and that has low
     correlation to stocks and credit.

**Cards.**
- **[IDEA-097](../../reports/IDEAS.md#idea-097)**, as asked: Treasury curve steepener momentum, DV01-neutral, as a
  replacement for outright duration.
- **[IDEA-098](../../reports/IDEAS.md#idea-098)**, the one further idea that scores 3 or more on all three: carry and
  momentum across government bond futures of several countries, duration-neutral (Koijen et al. 2018, C5 R4 A4; Asness
  et al. 2013; Brooks-Moskowitz 2017).
- **Not carded:**
  - Sihvonen's one-month momentum (C4 R4 A4). It times outright duration, which the owner wants out of the book. It
    returns if a duration module stays.
  - Butterflies: no momentum (Newfound), and mean reversion only in an unpublished working paper (C2).
  - Term-premium forecasting: A2 (see finding 3).

## Strategy by strategy

### 1. Momentum in the slope (steepener and flattener timing)

- **Claim.** Changes in the 2s10s slope trend over months, so a DV01-neutral position in the slope's recent direction
  earns a premium.
- **Evidence.**
  - **Durham (2013), FRBNY SR 657.** US Treasury total returns by duration bucket, Dec 1996 to Jul 2013.
    - Long-only and duration-neutral: up to 120 bp a year, information ratio 0.79.
    - Long-short, with no duration: 207 bp, information ratio 1.01.
    - Positive skew; the loadings on broad risk factors are, if anything, favourable.
    - Partly explained by affine-model term premia: beta below 1, alpha positive.
    - Low trading costs assumed; no hold-out period stated in the abstract.
  - **Newfound (2019).** 2y, 5y and 10y futures, 10% volatility target.
    - Slope momentum works, with intermediate lookbacks (4 to 8 months) better than short or long ones.
    - Level momentum loses to holding, and curvature shows no edge.
    - Gross of costs; 14 lookbacks shown.
    - Their slope portfolio is short the 2-year and long the 10-year futures: long the long end in price, which is a
      flattener in yield. Time-series momentum is symmetric in sign, so this does not change the test.
  - **Sihvonen (2024)** reports momentum all along the curve, but driven by the level factor: a fall in yields after a Fed
    cut or a release tends to continue for a month.
- **Out of sample, net of costs.**
  - Durham: in sample; costs low.
  - Newfound: in sample; gross; lookback mined.
  - Sihvonen: net of reasonable costs, by the author's statement.
- **Scores.** Durham C4 R5 A4; Newfound C3 R5 A5; Sihvonen C4 R4 A4.
- **For us.** The data are in the lake:
  - CME ZT, ZF, ZN, ZB and UB from 2010-06, signed off WARN;
  - pysystemtrade US2, US5, US10 and US20 back-adjusted futures, signed off WARN;
  - FRED DGS2, DGS5, DGS10, DGS30 and DTB3, signed off WARN.

  Before 2010 a constant-maturity steepener can be built from FRED yields: per unit of DV01,
  $r^{\text{steep}}_t \approx (\Delta y^{10}_t - \Delta y^{2}_t) + \text{carry}_t$. One lookback is fixed in advance at 6
  months (the middle of Newfound's 4-8). → **IDEA-097.**
- **Base book.** Neither confirms nor contradicts the duration module directly. It offers a replacement with no level
  exposure.

### 2. Curve carry and roll-down

- **Claim.** A bond's carry plus roll-down (what it earns if the curve does not move) predicts its return. For a slope
  position, the slope carry predicts the slope's return.
- **Evidence.** Koijen, Moskowitz, Pedersen & Vrugt (2018):
  - carry predicts returns in global bonds and US Treasuries, in time series and across assets;
  - in global bonds both level carry and slope carry (10y-2y) work;
  - the dynamic part earns 86% (level) and 99% (slope) of the profits;
  - none of the risk stories (global recession, liquidity, volatility) fully explains carry.

  Ilmanen (*Expected Returns*, ch. 9; our notes) uses $T10Y3M$ and $T10Y2Y$ as carry proxies.
- **Out of sample, net of costs.** Long samples, many countries, after publication. Costs in futures are small.
- **Scores.** C5 R4 A4.
- **For us.**
  - Our [IDEA-049](../../reports/IDEAS.md#idea-049) tested US duration carry over time. It passed (IC 0.223), but
    always holding scored 0.180, so in a falling-rate era carry looked like holding. Its cross-sectional form across the
    curve failed.
  - Slope carry is the carry leg of IDEA-097. It is positive on a steep curve and negative when inverted, so IDEA-097's
    failure conditions use `curve_inverted`.
  - Across countries the carry-and-momentum book is IDEA-098.
- **Base book.** Confirms that part of the duration module's return was visible carry. It was largest in 2009-2014,
  when the curve was steep.

### 3. Butterflies (curvature, neutral to level and slope)

- **Claim.** The 2s5s10s fly is mean-reverting, so trade it back to its fitted level, PCA-neutral.
- **Evidence.**
  - Our Darbyshire notebook fits an Ornstein-Uhlenbeck process to the 2s5s10s fly.
  - An SMU working paper finds mean-reversion trades profitable before costs; it was not opened, and no publication
    was found.
  - Newfound finds no momentum in curvature.
- **Scores.** C2 R3 A3.
- **For us.** No card. Curvature is a small, noisy factor; costs on three legs matter, and the evidence is weak.
- **Base book.** Nothing.

### 4. Term-premium forecasting (Cochrane-Piazzesi, Ludvigson-Ng, ACM)

- **Claim.** Forward rates (the tent factor), macro factors, the cycle factor or an affine term premium forecast
  one-year excess bond returns.
- **Evidence.**
  - Cochrane & Piazzesi (2005): R² up to 44% in sample, with no out-of-sample test in the paper (our note).
  - Ludvigson & Ng (2009): macro factors add to forward rates; they claim out-of-sample power.
  - Cieslak & Povala (2015): cycle factor up to 50% in sample and 30% out of sample (working paper).
  - Adrian, Crump & Moench (2013): five principal components, better out of sample than CP (2008).
  - Gargano, Pettenuzzo & Timmermann (2019): gains after estimation error.
  - Against them, Thornton & Valente (2012): no economic value for an investor out of sample, and worse over time.
  - Bauer & Hamilton (2018): with small-sample-robust tests, the evidence that macro data add to the curve is much
    weaker.
- **Scores.** C5, R3, A2 to 3. The data (real-time macro vintages, ACM) are not in our lake, and the investor
  evidence is negative.
- **For us.** No card. The ACM term premium could later serve as a descriptive state (is the long end paid?), not as a
  timing signal.
- **Base book.** Contradicts using a term-premium model to size the duration module. The only gain would be in sample.

### 5. Bond momentum and value across countries

- **Claim.** Government bonds of developed countries show time-series and cross-sectional momentum, and value (a real
  yield), as other asset classes do.
- **Evidence.**
  - Moskowitz, Ooi & Pedersen (2012): bond futures in 58 instruments, 12-month time-series momentum.
  - Asness, Moskowitz & Pedersen (2013): value and momentum in 10 countries' bonds, 1982-2011 (not opened).
  - Brooks & Moskowitz (2017): value subsumes level; momentum and carry capture slope and curvature (abstract).
- **Scores.** C3 to C5, R3 to R4, A3 to A4.
- **For us.** pysystemtrade holds back-adjusted bond futures for several countries (signed off WARN, DX120), so a
  duration-neutral cross-country book (long high-carry and rising-trend bonds, short the others) is testable on history.
  Non-US government bond futures can be traded (owner, DX143, 2026-12-16). One blocker remains: pysystemtrade ends
  2024-03, so a live daily source is needed (Eurex, OSE, Montreal, KRX; the signed-off ICE pull has the long gilt only).

  → **IDEA-098.**
- **Base book.** The base book's duration is all US. A cross-country spread diversifies the policy cycle of one central
  bank.

### 6. The FOMC cycle and the policy path

- **Claim.**
  - The policy path moves yields in FOMC windows (Hillenbrand 2025).
  - Short-rate forecasts under-predict easing (Cieslak 2018).
  - Equities, but not Treasuries, drift up before FOMC meetings (Lucca & Moench 2015; a 2026 draft disputes the
    Treasury half).
- **Evidence.**
  - Hillenbrand: the whole secular decline since 1989 is in 3-day FOMC windows.
  - Cieslak: forecast errors are largest in easing; the real-rate error is 80% of the 1-year variance.
  - Lucca & Moench: no pre-FOMC drift in Treasuries or money-market futures.
- **Scores.** C5, R4 to R5, A2 to A3.
- **For us.** This is the economic chain of IDEA-097: the slope trends because the front end follows a policy cycle that
  markets under-predict. Our ZQ test (IDEA-050) did not find it in a duration signal. The steepener is the cleaner
  expression, because it removes the long end's term premium, which moves for other reasons.
- **Base book.** **Confirms the owner's worry.** The duration module's training-year return is mostly the policy-driven
  secular decline (Hillenbrand), which has no reason to repeat.

### 7. The forward-rate bias

- **Claim.** When the curve is steep, long yields do not rise as the expectations hypothesis says, so long bonds earn
  more than the forward rates imply. This is the bond version of carry.
- **Evidence.** Fama & Bliss (1987); Campbell & Shiller (1991); nested in Cochrane-Piazzesi (our notes).
- **Scores.** C5 R3 A3.
- **For us.** Same as section 2. It is IDEA-049's mechanism, and the slope-carry leg of IDEA-097.
- **Base book.** Confirms that holding duration on a steep curve earned carry. It says nothing about inverted curves,
  where the same logic is a cost.

## What contradicts or confirms the base book's duration module

| Claim about the module (45% of risk in duration, G141/G143) | Literature | Reads as |
|---|---|---|
| The term premium paid it 2006-2021 | Hillenbrand (2025): the whole decline since 1989 is in FOMC windows; ACM: the term premium was near zero or negative in much of 2012-2021 | **contradicts**: it was a falling policy path, not a premium |
| Holding duration when carry is high pays | Koijen et al. (2018); Fama-Bliss; IDEA-049 PASS | confirms for carry, but out of sample the timing adds little over holding (Thornton-Valente; IDEA-049's 0.180 baseline) |
| Duration hedges equity crashes | (not this review's subject; IDEA-001) | the hedge depends on the stock-bond correlation, positive in 2022 |
| Trend on bonds protects | Sihvonen: momentum is short (1 month); MOP: 12-month TSMOM on bond futures | partial: the base book's trend score uses long lookbacks; the documented bond momentum is short |

## Sources

Full scores and how each was checked: [reading_list.md](reading_list.md). Web pages read on 2026-12-16:
- [Durham (2013), FRBNY Staff Report 657](https://www.newyorkfed.org/research/staff_reports/sr657.html)
- [Sihvonen (2024), VoxEU column](https://cepr.org/voxeu/columns/yield-curve-momentum-implications-theory-and-practice)
- [Hoffstein (2019), Newfound Research](https://blog.thinknewfound.com/2019/10/yield-curve-trades-with-trend-and-momentum/)
- [Koijen et al. (2018), RePEc](https://econpapers.repec.org/RePEc:eee:jfinec:v:127:y:2018:i:2:p:197-225)
- [Cieslak (2018), RePEc](https://ideas.repec.org/a/oup/rfinst/v31y2018i9p3265-3306..html)
- [Hillenbrand (2025), RePEc](https://ideas.repec.org/a/oup/rfinst/v38y2025i4p981-1013..html)
- [Bauer & Hamilton (2018), RePEc](https://econpapers.repec.org/RePEc:oup:rfinst:v:31:y:2018:i:2:p:399-448.)
- [Thornton & Valente (2012), RePEc](https://ideas.repec.org/a/oup/rfinst/v25y2012i10p3141-3168.html)
- [Adrian, Crump & Moench (2013), FRBNY SR 340](https://www.newyorkfed.org/research/staff_reports/sr340.html)
- [Cieslak & Povala (2015), RePEc](https://ideas.repec.org/a/oup/rfinst/v28y2015i10p2859-2901..html)
- [Gargano, Pettenuzzo & Timmermann (2019), RePEc](https://ideas.repec.org/a/inm/ormnsc/v65y2019i2p508-540.html)
- [Lucca & Moench, FRBNY SR 512](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr512.html)
