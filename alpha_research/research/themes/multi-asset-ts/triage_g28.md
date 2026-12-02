# 2026-12-02: created by Claude (researcher multi-asset-ts, plan goal G28): theme triage record.
# G28 triage: timing equity, duration, gold and copper (multi-asset-ts)

Researcher `multi-asset-ts`, plan goal G28 (kind triage), 2026-12-02. No card, no spec, no
screen, no trial. Scores only: no score was paired with a forward return (not a P7 look, DX42).
Numbers come from [`triage_g28.py`](triage_g28.py) and its output
[`triage_g28_output.json`](triage_g28_output.json) (lake through the PIT facade, clock 2025-09-30).

**Result.** No chain reaches a joint pass probability of 0.20. The best, the equity variance risk
premium (C2), reaches about 0.06 at its central prior IC of 0.05 and 0.13 at the top of its range
(0.07); it would need an IC of about 0.084 in its family. The widest chain (C1, one business-cycle
score on all six ETFs, $B \approx 64$) needs an IC of about 0.068 at the family's honest
$n = 25$; its prior is 0.02 to 0.04. G29 (IDEA-072) is skipped, and the theme meets its stop
condition 2 ("G28's triage finds no chain at 0.20").

## (a) Data table

ETF bars: `yfinance/bars/etf_us/1d`, re-ingested 2026-11-29, verify WARN with no FAIL, owner
sign-off WARN 2026-11-18. FRED: `fred/macro/global/native`, re-ingested 2026-11-29, verify WARN
with no FAIL, sign-off WARN 2026-12-01 (lead, DX44). Both sources are free and still publishing
(live). First and last dates read from the lake files on 2026-12-02.

| Series | Use | First in lake | Last in lake | Live source | PIT lag (`pit.py`) | Open data issues | Core pick |
|---|---|---|---|---|---|---|---|
| SPY | equity leg | 1993-01-29 | 2026-11-27 | yfinance | n/a (bars) | ETF-KI-3 (close not split-adjusted: features from `tr_index`) | yes, `us_equity_large` |
| TLT | duration leg | 2002-07-30 | 2026-11-27 | yfinance | n/a | ETF-KI-3 | yes, `ust_long` |
| IEF | duration leg | 2002-07-30 | 2026-11-27 | yfinance | n/a | ETF-KI-3 | yes, `ust_intermediate` (also a benchmark) |
| GLD | gold leg | 2004-11-18 | 2026-11-27 | yfinance | n/a | ETF-KI-3 | yes, `gold` |
| COPX | copper leg (miners) | 2010-04-20 | 2026-11-27 | yfinance | n/a | ETF-KI-3 | yes, `copper_miners` |
| CPER | copper leg (futures) | 2011-11-15 | 2026-11-27 | yfinance | n/a | ETF-KI-2 (bad print 2014-12-04), ETF-KI-3 | yes, `copper` |
| VIXCLS | VIX (C2) | 1990-01-02 | 2026-11-26 | FRED | 1 day | none | n/a |
| VXVCLS | VIX3M (not used: IDEA-047 closed) | 2007-12-04 | 2026-11-25 | FRED | 1 day | none | n/a |
| DGS10 | 10y yield (C1, IDEA-049 score) | 1962-01-02 | 2026-11-25 | FRED | 1 day | none | n/a |
| DGS5, DGS2 | curve knots (IDEA-049 score) | 1962 / 1976 | 2026-11-25 | FRED | 1 day | none | n/a |
| DGS30 | curve knot (IDEA-049 score) | 1977-02-15 | 2026-11-25 | FRED | 1 day | no 30y issue 2002–2006 | n/a |
| DTB3 | 3m bill (C1, cash) | 1954-01-04 | 2026-11-25 | FRED | 1 day | none | n/a |
| DFF | fed funds | 1954-07-01 | 2026-11-26 | FRED | 1 day | none | n/a |
| DFII10 | 10y real yield (C3) | 2003-01-02 | 2026-11-25 | FRED | 1 day | none | n/a |
| T10YIE | 10y breakeven | 2003-01-02 | 2026-11-27 | FRED | 1 day | none | n/a |
| BAA10Y | Baa minus 10y (C1) | 1986-01-02 | 2026-11-24 | FRED | 1 day | none | n/a |

Every series a chain uses has a lag in `pit.py`. No new dataset is needed. Hold status per name is
not written (Scope, Tradable): every chain is built as if all six carry the 30-day hold.

**Return moments.** The lead's figures re-measured (21-session forward total returns, uncentred,
return with return only): to 2021-12-31 SPY–TLT −0.24, SPY–IEF −0.23, TLT–IEF 0.92, SPY–COPX
0.64, SPY–CPER 0.38, COPX–CPER 0.77, with GLD in place of IAU (SPY–GLD 0.04, TLT–GLD 0.21,
IEF–GLD 0.28). They match the theme file within 0.04. Over the whole screen window to
2025-09-30 the stock–bond moments weaken to −0.13 and −0.12 (2022), which lowers breadth; the
breadth below uses the full-window moments, as the power reading asks.

## (b) Chains

Breadth per date $N_{eff,t} = N_t / (1 + (N_t - 1)\,\bar\rho_t)$, with $\bar\rho_t$ the mean over
the pairs live on date $t$ of (score moment × return moment); $B = \sum_t N_{eff,t} / 252$ from the
spec start to 2025-09-30. BH leg $\Phi(\mathrm{IC}/\mathrm{SE} - z)$, $\mathrm{SE} = c/\sqrt{B}$,
$c = 0.28$ to $0.30$, $z = \Phi^{-1}(1 - 0.067/n)$. Spanning leg: the IC left after the score's
overlap with the three baselines, $\mathrm{IC}\sqrt{1 - R^2}$ against $t \ge 1.645$, with
$R^2 = 1 - (1 - \mathrm{ew}^2)(1 - \rho_{mom}^2)(1 - \rho_{iv}^2)$ averaged over the assets
(ew = the score's uncentred mean over its RMS). Non-overlap leg $\Phi(\mathrm{IC}/\mathrm{SE} - 1.282)$,
a note only. The joint probability is at most the smallest leg. These legs are by hand and
unverified; the lead's planted run (F5) would decide a slot.

Honest $n$ per family: the signal ledger's largest `n_family_specs` on 2026-12-02 plus this spec:
`macro_regime` 24 → 25, `flow_positioning` 14 → 15, `rates_curve` 6 → 7.

### C1 Business-cycle risk premium (default and term spread), one score on all six

- **Chain.** Who: holders whose risk capacity falls in bad times (households near retirement,
  levered intermediaries, pension funds under funding rules). Pressure: when the business cycle
  turns down they demand more to hold any risky or long-dated asset. Trace: the default spread
  (Baa minus 10y) and the term spread (10y minus 3m bill) widen. Returns: equity and long bonds both
  earn more over the following months (Fama & French 1989; Keim & Stambaugh 1986).
- **Fails when.** The spread widens on default news that keeps compounding (2008) · `equity_bear`;
  QE compresses the term spread with no change in risk appetite · `qe_expanding`; the stock–bond
  correlation turns positive and one state cannot carry both · `stock_bond_corr_positive`; the
  forecasting power was a pre-1990 sample feature (Goyal & Welch 2008: term and default spread fail
  out of sample) · `post_2021` and the split by decade.
- **Score.** Mean of the z-scores of BAA10Y and DGS10 − DTB3 against their own trailing five years
  (1260 sessions, 756 minimum); the same score on all six ETFs; spec start 2003-01-02.
- **Moments and breadth.** Score moments 1.0 for every pair (one score). $B = 63.8$ (61.3 on the
  training window); $N_{eff}$ about 3.0 in the last year.
- **Prior IC 0.02–0.04 (central 0.03).** Fama & French (1989) report monthly in-sample $R^2$ of a
  few percent for stocks and bonds (a correlation near 0.1 at one month); halved to 0.05, and taken
  lower again because Goyal & Welch (2008) find both spreads fail out of sample for equity.
- **Spanning.** Above zero on 32% of days (16% on CPER, 24% on COPX: on the copper legs' shorter
  window the score sat mostly below zero), uncentred mean −0.35 to −0.71 of its RMS; correlation with inverse
  volatility −0.40 to −0.62 (high spreads come with high volatility); with the 12-1 return −0.37
  (SPY) to 0.34 (IEF); with IDEA-049's carry score 0.64 (TLT) and 0.66 (IEF). Baseline $R^2$ 0.48.
  Monthly sign flips 5–7%: fits the 30-day hold.
- **Pass probability (n 25, z 2.78).** IC needed for the BH leg at 0.20: 0.068–0.073. At the prior:
  BH 0.013 / 0.027 / 0.050, spanning 0.11 / 0.15 / 0.21: **joint ≤ 0.01–0.05.**
- **Copper legs alone** (13.8 CPER, 15.4 COPX asset-years): BH 0.02 at IC 0.05 for each; an IC of
  about 0.14 would be needed. Reported, not tested alone.

### C2 Equity variance risk premium (VIX² minus realised variance), on SPY and the copper legs

- **Chain.** Who: index option buyers who hedge crash risk (pension funds, structured-product
  desks, volatility-targeting funds) and dealers who sell them the hedge. Pressure: after a loss or
  a volatility jump, hedging demand rises and dealers' risk capacity falls, so implied variance sits
  far above the variance that follows. Trace: VIX² minus SPY's realised variance over the last 21
  sessions is high. Returns: the equity premium is high too, and SPY earns more over the following
  one to three months (Bollerslev, Tauchen & Zhou 2009). Copper miners and copper futures are risk
  assets with an equity beta (SPY–COPX 0.61), so they get the same score.
- **New evidence beyond the closed VIX tests.** The score is implied minus realised variance, not
  the VIX level (IDEA-047, VERDICT-002) and not the spike (IDEA-052). Its correlation with inverse
  volatility is 0.08 to 0.14, so it is not the realised-volatility scaling IDEA-057 closed.
- **Fails when.** A volatility shock keeps compounding and the high premium is paid in further
  losses (2008) · `equity_bear`; policy suppresses volatility and the premium shrinks · `qe_expanding`
  / `low_vol`; the predictability is a pre-2008 sample feature (later studies find it weaker) ·
  `post_2021`; the 21-session realised variance makes the score noisy month to month (flip rate
  below) · not a regime, measured.
- **Score.** VIX² − (SPY 21-session realised volatility, annualised, ×100)², as a z-score against
  its own trailing five years; on SPY, COPX and CPER; start 1995-01-03 (SPY needs 756 sessions of
  VRP history). The raw VRP is above zero on 85% of days (it would inherit SPY's drift); the z-score
  is above zero on 55%.
- **Moments and breadth.** Score moments 1.0 (one score on three assets). $B = 35.4$ (29.9 to 2021);
  SPY alone gives 29.6 asset-years, the copper pair adds about 6.
- **Prior IC 0.035–0.07 (central 0.05).** Bollerslev, Tauchen & Zhou (2009) report a quarterly
  $R^2$ near 7% on 1990–2007 and a smaller one-month $R^2$ (a correlation near 0.1 to 0.14 at one
  month, from memory of the paper: 未核实); halved to 0.05–0.07; the low end allows for weaker
  results after 2008.
- **Spanning.** Uncentred mean −0.02 to −0.09 of its RMS, correlation with the 12-1 return 0.11 to
  0.13 and with inverse volatility 0.08 to 0.14: baseline $R^2$ 0.03, the cleanest of the four.
  But 38–40% of monthly samples flip sign: a monthly book under the 30-day hold would trade on many
  months, and a smoother form (a longer realised window) would be another variant counted in $n$.
- **Pass probability (`flow_positioning`, n 15, z 2.61).** IC needed for the BH leg at 0.20:
  0.084–0.090. At the prior: BH 0.031 / 0.060 / 0.130, spanning 0.18 / 0.27 / 0.43: **joint
  ≤ 0.03–0.13.** In `defensive_vol` (n 8, z 2.29) the BH leg would be about 0.11 at IC 0.05 and
  0.21 at 0.07; the family is `flow_positioning` because the mechanism is IDEA-052's forced
  de-risking premium, and choosing the family by the bar it gives would not be honest.
- **Copper legs alone:** BH 0.03 at IC 0.05 each; about 0.13 needed.

### C3 Real-yield value of duration and gold

- **Chain.** Who: gold holders pay the real yield as their carry cost; duration holders earn it.
  Pressure: when the 10y real yield rises far above its recent average, gold's carry cost and the
  term premium are both high, and holders who must cut real-rate risk sell (leveraged real-money
  and ETF holders; the 2013 taper sale is the example). Trace: DFII10 minus its trailing three-year
  mean is high. Returns: TLT, IEF and GLD earn more afterwards as the real yield mean-reverts
  (Erb & Harvey 2013 tie the gold price level to the real yield; the predictive form is ours).
- **Fails when.** Real yields trend for years (2013, 2022) and the "high" yield keeps rising ·
  `rates_rising`; the hiking cycle drives the move · `hiking_cycle`; gold trades on crisis demand
  and central-bank buying, not the real rate (after 2022) · `post_2021`.
- **Score.** DFII10 minus its trailing 756-session mean, on TLT, IEF and GLD; start 2006-01-03.
- **Moments and breadth.** Score moments 1.0. $B = 30.3$ (24.7 to 2021); TLT–IEF 0.92 makes
  duration one bet.
- **Prior IC 0.01–0.03 (central 0.02).** Erb & Harvey (2013) show a contemporaneous link of the
  real gold price and real yields with weak forecasting power; no published predictive IC for this
  form.
- **Spanning.** Above zero on 53% of days, but correlation with the 12-1 return −0.58 (TLT),
  −0.60 (IEF), −0.24 (GLD): a rising real yield is a falling bond price, so the score is largely the
  reverse of duration momentum. Correlation with IDEA-049's carry score −0.58 (TLT), −0.53 (IEF).
  Baseline $R^2$ 0.27. Monthly flips 5%.
- **Pass probability (`rates_curve`, n 7, z 2.34).** IC needed for the BH leg at 0.20:
  0.076–0.082. At the prior: BH 0.016 / 0.026 / 0.040: **joint ≤ 0.02–0.04.**

### C4 Growth read off copper against gold, signed by asset

- **Chain.** Who: global manufacturers and commodity traders price expected growth into copper; gold
  is bought for safety. Pressure: when copper outruns gold, growth expectations are rising and
  allocators move from bonds and gold to equity and cyclicals over the following months. Trace: the
  63-session change of log(CPER / GLD) is positive. Returns: SPY, COPX and CPER earn more; TLT, IEF
  and GLD earn less (the score enters them with a minus sign). The evidence is practitioner
  commentary on the copper–gold ratio and the 10y yield; no published predictive test found.
- **Fails when.** Copper moves on Chinese supply or stockpiling, not global growth · not
  measurable with our data; the stock–bond correlation is positive (2022) and the signed legs stop
  hedging · `stock_bond_corr_positive`; it is time-series momentum of the copper/gold spread in
  disguise · spanning below.
- **Score.** 63-session log change of CPER / GLD (total return indices), +1 on SPY, COPX, CPER and
  −1 on TLT, IEF, GLD; start 2012-03-01 (CPER from 2011-11-15).
- **Moments and breadth.** Score moments ±1 (one score, signed). The signs turn the negative
  stock–bond return moment into a positive one, so $B = 38.2$ on only 13.6 years (23.7 to 2021).
- **Prior IC 0.01–0.02.** No paper; practitioner commentary is a ceiling.
- **Spanning.** Above zero on 44–56% of days; correlation with the 12-1 return 0.36 (CPER) and 0.44
  (COPX); baseline $R^2$ 0.11. 30% of monthly samples flip sign. Correlation with IDEA-049's carry
  −0.18 (TLT), −0.20 (IEF).
- **Pass probability (`macro_regime`, n 25).** IC needed at 0.20: 0.088–0.094. **Joint ≤ 0.01.**
- **Copper legs alone:** BH 0.02 at IC 0.05 each; about 0.15 needed.

## (c) Ranking

| Rank | Chain | Family, $n$ | $B$ | Prior IC | IC needed (BH 0.20) | Joint at prior (upper bound) | Main spanning risk |
|---|---|---|---|---|---|---|---|
| 1 | C2 equity VRP | `flow_positioning`, 15 | 35.4 | 0.035–0.07 | 0.084–0.090 | 0.03–0.13 | 38–40% monthly flips under the 30-day hold |
| 2 | C1 business-cycle spreads | `macro_regime`, 25 | 63.8 | 0.02–0.04 | 0.068–0.073 | 0.01–0.05 | inverse volatility (−0.5), IDEA-049 carry (0.65) |
| 3 | C3 real-yield value | `rates_curve`, 7 | 30.3 | 0.01–0.03 | 0.076–0.082 | 0.02–0.04 | reverse duration momentum (−0.6), IDEA-049 (−0.55) |
| 4 | C4 copper/gold growth | `macro_regime`, 25 | 38.2 | 0.01–0.02 | 0.088–0.094 | ≤ 0.01 | copper momentum (0.4), 13.6 years |

C2 ranks first because it has the strongest published evidence and the cleanest spanning, not the
widest breadth. None reaches 0.20, so assignment 2 (G29, IDEA-072) is skipped.

**What could raise the best chain's probability** (for the lead; none is a rescue of a run): a
longer equity history for the VRP (VIX back to 1990 is in the lake, SPY only from 1993; S&P 500
total-return data from before 1993 would be a new dataset); implied volatility for gold, bonds and
copper (GVZ, the MOVE index, not in the lake: GVZCLS is on FRED, free) so each asset gets its own
VRP and the breadth grows to the panel's; or the conditional form in the backup theme (the VRP or the
spreads as a gate on an equal-weight or inverse-volatility book of the six), which is judged on the
book, not on a standalone IC.
