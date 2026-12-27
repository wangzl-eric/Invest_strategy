# 2026-12-16: created by researcher ml-lit-basis (lead goal G140, owner by voice 2026-12-16 ~00:50 and ~00:55).

# How to decide how much to listen to each signal: a literature review of allocators (G140)

**What this is.** A review of books and papers on the "allocator" (the owner says 优化器): the rule that turns 5 to 10
economically defined signals into one book, and decides when to listen to which. No data run: every number below is
either what a source reports (page, section or table named) or my own arithmetic on stated inputs, marked as such.
One check on made-up numbers (no market data) is in `lw_target_check.py`.

**The owner's words** (speech transcripts, unchecked, relayed by the lead):

- "你可以帮我找找文献，比如说书籍，比如说 portfolio management 的一些书籍…给我做一个 literature review，看现在目前市面上或者是学术界、工业界都是怎么去做这个优化器的。"
- "把这个模型模块化，变成…尽量垂直的信号。然后呢，我们需要有一个优化器去决定什么时候听什么样的信号。"
- Addendum: "最终我们的目标就是能让各自信号尽量垂直，并且有明确的经济学意义。并且在优化器 filter 一遍之后，最后产出的这个信号，或者是这个 return 能够高度拟合我们目前的底仓和候选收益曲线…以后我们就可以沿用这个框架…这个 idea 还是这个 idea，但是我们用一种更系统化的方法去表达。"

## 1. Conclusion

With 5 to 10 signals and about 16 years of monthly-rebalanced training data, the literature says the allocator should
be **static and risk-based**: equal risk per signal (or per economic group of signals), correlations used but
shrunk, and any tilt toward the signals that did better shrunk hard toward zero. No source I checked shows a
dynamic "when to listen" rule (regime, valuation or performance timing of signal weights) that reliably beats a
static equal-risk mix out of sample after costs; the gains reported are small, rest on long samples or many
assets, and shrink or vanish in real-time tests. The one dynamic step with solid support is **risk-based**: scale
each signal by its own recent volatility, which equal-risk weighting on a rolling covariance already does.

*Note, 2026-12-24: the arguments below, in row 5 of section 2 and in section 7 from the size of gain our sample could show,
and the shuffled placebo of section 7, are history. Since 2026-12-21 neither a detection chance nor resampled data is a
ground for or against a test (DX155, DX165). The conclusion above rests on the papers.*

How sure: our own data cannot settle it either way. With 16.3 years, the standard error of a Sharpe ratio is about
$1/\sqrt{16.3} = 0.25$; even for two books that move together with correlation 0.9, the standard error of their
Sharpe difference is about 0.11, so a dynamic allocator would need a gain near 0.2 in Sharpe to stand out in the
training data, and the 3.75-year holdout cannot see a gain below about 0.45 (section 7).

| what | kind | made on | data to |
|---|---|---|---|
| Book passages (Grinold & Kahn 2000; Carver 2015; Ang 2014; Ilmanen 2011; López de Prado 2018; Grinold & Kahn 2019) | read from the owner's PDFs, pages cited | 2026-12-16 | n/a |
| Papers (sections 2 to 6) | read on the web by two checking agents and by me, URL and section cited, "abstract only" where so | 2026-12-16 | n/a |
| Standard errors, shrink factors, breadth arithmetic | my arithmetic on stated inputs | 2026-12-16 | n/a |
| Ledoit-Wolf target check | made-up sleeves, no market data (`lw_target_check.py`) | 2026-12-16 | n/a |


## 2. Key evidence

| # | Evidence | Number | Compared with | Source |
|---|---|---|---|---|
| 1 | Timing four documented premia with 11 predictors, a century of data, out of sample | Sharpe 1.48 → 1.51; breaks even at 1.8 bp per dollar traded | the static mix | Ilmanen et al. 2021, Table 4 |
| 2 | Learning a volatility-managed mix in real time, 103 strategies | lower certainty-equivalent return in 72 of 103 | the unmanaged strategy | Cederburg et al. 2020, pp. 96-97 |
| 3 | 37 futures, carry and six trend rules, expanding-window weights | equal weights 1.02, handcrafted 1.01, shrinkage 0.96, naive Markowitz 0.82 (out-of-sample Sharpe) | each other | Carver's blog test, Feb 2019 |
| 4 | Four asset classes 1978-2011, five-year windows | mean-variance Sharpe 0.07; equal weights 0.54; inverse volatility 0.65 | each other | Ang 2014, Table 3.14 |
| 5 | Years needed to tell a rule 0.25 Sharpe better than another | 45 years if uncorrelated, 10 at correlation 0.95 | our 16.3 years of train | Carver 2015, Table 6, p. 64 |

*How to read them.* Rows 1-4 are four independent ways of asking "does estimating more beat estimating less", on
premia, on vol-management, on trading rules and on asset classes; every one says no or almost nothing. Row 5 says
that even if a better allocator exists, our sample is too short to show it.

## 3. Answers to the lead's questions

**(1) Does any dynamic "when to listen" allocator reliably beat a static equal-risk combination of a handful of
signals, out of sample, after costs?** No, not reliably. The best real-time evidence on a handful of premia (Ilmanen
et al. 2021) is +0.03 Sharpe before costs, gone at 1.8 bp; real-time learning of a dynamic mix fails in 72 of 103
strategies (Cederburg et al. 2020); factor timing that looked strong (Haddad, Kozak, Santosh 2020) disappears under
recursive estimation (Nguyen 2024); the forecast-combination literature finds equal weights hard to beat for the
same reason (Timmermann 2006; Claeskens et al. 2016), and Rapach, Strauss and Zhou's combination gain is negative
for 1993-2020 (Denk and Löffler 2022). The exception is risk-based: volatility targeting raises Sharpe for equities
(0.40 to 0.48-0.51, net of costs; Harvey et al. 2018) and credit, not for bonds or commodities. Regime models (Ang and
Bekaert; Kritzman, Page, Turkington) report gains mostly from avoiding large losses, in short windows and without
costs.

**(2) The simplest-first ladder** is in section 3.1 (K = number of signals; counts for K = 7).

**(3) Honest test:** section 7 (rung 0 identity, a ladder and promotion rule fixed in advance, nested walk-forward
on train 2010-2021, a placebo for each dynamic rung, every rung a trial and every variant a sandbox entry, one
holdout run declared in advance as a breakdown check).

**(4) Our code:** section 8. Confirmed: ERC across sleeves (`allocator.py`), equal-weight combination (`ew_z`),
grouping by asset class (`class_risk_parity`), the vol-target scalar. Flagged: `combine.ic_weighted` keeps 50% of a
12-month IC tilt where Grinold and Kahn's shrinkage keeps about 3%; Ledoit-Wolf to a scaled identity biases the
lowest-volatility sleeve's weight down about 5% on made-up sleeves; mean-variance optimisers should stay out of
signal weighting.

**(5) Building blocks (addendum):** section 6. Keep the economic definitions, group by family, equal risk within and
across groups, residualise in a stated order only where two blocks overlap strongly, and use Sharpe's style
regression plus a nested identity rebuild as the replication check. PCA loses the labels; symmetric (Löwdin)
orthogonalisation is a diagnostic, not a definition.

### 3.1 The ladder

| Rung | Rule | Formula | Estimated from data (K = 7) | Out-of-sample evidence | Overfit risk, 16 y and 5-10 signals | Who uses it |
|---|---|---|---|---|---|---|
| 0 | Identity rebuild | blocks = recorded sleeves, allocator = recorded rule | 0 new | n/a: a check, must match the recorded returns | none | engine reconciliation practice |
| 1 | Equal risk per signal (inverse volatility) | $w_i \propto 1/\hat\sigma_i$ | 7 volatilities, 1 window (fixed) | Ang Table 3.14 best (0.65); Jain and Jain 2019 most robust | very low | Carver (within groups), most risk-parity books |
| 2 | Equal risk with correlations: ERC, or grouped equal risk (handcrafting), or HRP | ERC: $w_i(\Sigma w)_i = \frac{1}{K} w^\top\Sigma w$; handcraft: equal within and across economic groups | 7 vols + 21 correlations; the groups fixed by economics, not data | MRT 2010: ERC 0.67 against 0.27 for 1/n, global multi-asset 1995-2008; Carver: handcraft 1.01 ≈ equal 1.02 | low; covariance is estimated well at 252 days, Ledoit-Wolf gain only about 9% at $p/n \approx 0.05$ | our `allocator.py`; Bridgewater, AQR, Carver |
| 3 | Shrunk performance tilt (or Black-Litterman with rung 2 as prior) | $w_i = w_i^{(2)} [1 + s (\widehat{SR}_i - \overline{SR})]$, $s$ shrunk by $T IC^2/(1+T IC^2)$ or Carver's Table 12 | 7 Sharpes (or ICs) + 1 shrink fixed in advance | Timmermann: shrinking toward equal "often" helps; pysystemtrade's default shrinks Sharpes 90% to equal | medium: each Sharpe has SE 0.25 | pysystemtrade (shrinkage option), Grinold and Kahn |
| 4 | Risk-based dynamic: vol target on risky blocks; continuous drawdown floor on the book | $w_{i,t} = w_i \sigma_{tgt}/\hat\sigma_{i,t}$; $w_t \propto (W_t-\alpha M_t)/W_t$ | 1-2 per rule (window, target or floor) | Harvey et al. 2018: equities 0.40 → 0.48 net, credit up, bonds and commodities negligible; Grossman-Zhou is theory | low for vol target, medium for the floor (few drawdowns) | Man AHL, risk-parity managers; drawdown floors in CPPI-style products |
| 5 | Return-based conditional weights (regime, valuation, momentum of signals) | $w_{i,t} = w_i g_i(z_t;\theta_i)$ | 2-3 per conditioned signal: 14-21 for all seven | Ilmanen et al. 2021: +0.03 Sharpe, 1.8 bp break-even; ACII 2017 weak; HKS gone recursively | high | AQR-style "modest tilts"; ATP's counter-cyclical factor tilts (Ang p. 473) |
| 6 | ML or online allocator (meta-labeling, exponentiated gradient, universal portfolio) | classifier or $w_{t+1,i} \propto w_{t,i} e^{\eta r_{t,i}/w_t^\top r_t}$ | tens to hundreds | no peer-reviewed net-of-cost evidence for strategy allocation | very high: about 195 months x 7 autocorrelated labels | research only |

*Intuition for the ladder.* Each rung up estimates something harder: volatility (easy, it persists), correlation
(fairly easy), mean return (hard: SE 0.25 Sharpe per signal over 16 years), and the timing of mean return (hardest:
little breadth, a moving target). Climb only while the thing estimated is still estimable from our sample.

## 4. Static combination and signal combination

### 4.1 Equal weights and the estimation-error problem

- **DeMiguel, Garlappi, Uppal (2009, RFS 22(5)), "Optimal versus naive diversification."** 14 models on 7 datasets;
  none is consistently better than $1/N$ in Sharpe, certainty-equivalent or turnover; calibrated to US equities,
  sample mean-variance needs about 3,000 months for 25 assets and 6,000 for 50 to beat $1/N$ (published abstract).
  The 2005 working paper (read in full): estimation window 120 months; with 4 assets and 20% idiosyncratic
  volatility, mean-variance needs about 50 years; S&P sectors had mean-variance Sharpe 0.385 in sample against 0.188
  for $1/N$, and out of sample $1/N$ was best (0.188), with turnover 0.031 a month against 1.19 for mean-variance.
  Two cautions: the months figure is about rules that estimate **means**, not covariance-only rules; and "none is
  consistently better" is not "1/N is significantly better".
- **Kritzman, Page, Turkington (2010, FAJ 66(2)), "In defense of optimization."** $1/N$ wins because the means are
  estimated on short rolling samples; with long samples or sensible priors, optimised portfolios beat it (abstract;
  their gain comes from covariance and non-sample means). Consistent with the rest: use covariance, do not estimate
  means.
- **Ang (2014), Table 3.14 (pp. 102-103).** Four asset classes, 1978-2011, monthly, five-year windows, shorts to
  −100%: mean-variance 0.07, market weights 0.41, equal weights 0.54, risk parity on variance 0.59, on volatility
  0.65, minimum variance 0.52, ERC 0.32, Kelly 0.54. (ERC here allowed shorts; see section 9.)

### 4.2 Risk-based weights: inverse volatility, ERC, HRP

*Intuition.* Equal money is not equal risk: a 3%-vol carry sleeve next to a 16%-vol equity sleeve contributes almost
nothing at equal money. Equal risk gives each a fair voice, and needs only risk estimates, which are far more precise
than return estimates.

- **Maillard, Roncalli, Teiletche (2010, JPM 36(4)), equal risk contribution.** Each position's risk contribution
  $x_i \cdot \partial\sigma(x)/\partial x_i$ is equal, long-only; ERC volatility lies between minimum variance and equal weights
  (section 3.4: $\sigma_{mv} \le \sigma_{erc} \le \sigma_{1/n}$); ERC equals the maximum-Sharpe portfolio only with a
  constant correlation and equal Sharpes (section 3.5). Backtests (section 4.2, monthly, one-year daily covariance,
  no costs): US sectors 1973-2008 Sharpe 0.62 (equal weights), 0.77 (min variance), 0.65 (ERC); global multi-asset 1995-2008
  0.27, 0.49, **0.67**. Verified (pre-print).
- **López de Prado (2016, JPM 42(4)), hierarchical risk parity; AFML ch. 16.** Cluster the correlation tree, then
  split risk top-down. Monte Carlo of 10 zero-mean series (520 observations, 260 lookback, rebalance every 22, 10,000
  runs): out-of-sample variance CLA 0.1157, inverse-variance 0.0928, HRP 0.0671. No real-data test in the paper;
  "outperform" means lower variance against an unconstrained minimum-variance CLA. Independent tests: Jain and Jain
  (2019, Risks 7(3)), NIFTY stocks: inverse volatility most robust, HRP in the middle, volatility gaps to ERC 0.1-0.9
  points; Pfitzinger and Katzke (2019): HRP beats inverse variance on risk-adjusted return across six equity
  universes, but minimum variance has the lowest volatility on real data and inverse variance trades less. For 5-10
  well-conditioned sleeves HRP ≈ inverse volatility ≈ ERC.
- **Ledoit and Wolf (2003 JEF; 2004 JPM; 2004 JMVA).** Shrink the sample covariance toward a structured target
  (market model, constant correlation, or scaled identity). Gains are large when the number of assets is large
  against the sample: 909-1,314 stocks, minimum-variance volatility 9.55% shrunk against 12.37% sample (2003, Table 1);
  a simulated manager's information ratio 0.97 → 1.24 at 30 stocks (2004 JPM, Table 2). The asymptotic gain
  (JMVA, section 4.2) is $\frac{p/n}{p/n+\alpha^2}$; with $p=10$ sleeves and $n \approx 190$ months, $p/n \approx
  0.05$ and the gain is small (the checker's arithmetic, about 9% for $\alpha^2 = 1/2$).

### 4.3 Repairs of mean-variance: resampling, Black-Litterman

- **Michaud resampling.** Average the optimal weights over resampled inputs. The only performance figure found
  (Markowitz-Usmen 2003: resampling won all 30 simulated cases, by 57 bp on average) comes from the vendor's own
  newsletter; Scherer (2002, FAJ) argues resampling can force dominated, volatile assets in; Harvey, Liechty, Liechty
  (2008, JIM) find proper Bayes wins (abstracts only). Low relevance: it repairs a mean-variance problem we should
  not be solving.
- **Black and Litterman (1992, FAJ 48(5)); He and Litterman (1999).** Prior $\mu \sim N(\mu_0, \tau V)$ backed out of
  market weights, views $P\mu = Q - \varepsilon$, $\varepsilon \sim N(0,\Omega)$, posterior
  $$\mu_{BL} = \big[(\tau V)^{-1} + P^\top\Omega^{-1}P\big]^{-1}\big[(\tau V)^{-1}\mu_0 + P^\top\Omega^{-1}Q\big]$$
  (read through Chen, Da, Schaumburg 2015, not the originals). The optimal book is the prior plus view portfolios,
  each weighted by its confidence. There is no market-cap equilibrium for signal sleeves, but the idea transfers:
  prior = equal risk (rung 2), views = Sharpe views with honest uncertainty, which is rung 3 in Bayesian dress.

### 4.4 Combining forecasts

- **Grinold and Kahn, Active Portfolio Management (2000), ch. 10, pp. 268-271.** The refined forecast is
  volatility x IC x score. For two forecasts with correlation $\rho$, the combined IC is
  $$IC_{comb}^2 = \frac{IC_1^2 + IC_2^2 - 2\rho IC_1 IC_2}{1-\rho^2},$$
  so uncorrelated forecasts add in squares. Their example: three signals with equal IC, two of them highly correlated,
  get weights that count the uncorrelated one as much as the correlated pair together (p. 271): **this is
  handcrafting in one sentence.** Ch. 11 (pp. 305-308): an IC estimated with error should be shrunk by
  $T IC^2/(1+T IC^2)$; Table 11.4: IC 0.05 over 120 months keeps 0.23, over 240 months 0.38. For us (195 months):
  IC 0.05 keeps 0.33, IC 0.10 keeps 0.66 (my arithmetic). Ch. 6 (p. 147): $IR = IC\sqrt{BR}$; p. 278: move from the
  simple to the complicated, and test a sophisticated method on random data and on planted data first.
- **Grinold and Kahn, Advances in Active Portfolio Management (2019), ch. 9 "Signal weighting" (pp. 170-201).**
  Each signal is a source portfolio; the weights depend on predicted IRs, correlations, each signal's decay rate and
  the trading rate. Once costs count, slow signals gain weight against fast ones. Static, forward-looking, cost-aware:
  not timing.
- **Timmermann (2006, Handbook of Economic Forecasting, ch. 4).** Equal weights are optimal when forecast error
  variances are equal and pairwise correlations equal (section 2.4); estimating weights adds parameter error, so
  "seemingly suboptimal" equal weights often win (section 3); the case for equal weights depends on error-variance
  ratios not far from one (section 7.1), so vol-normalise first; trimming the worst and shrinking toward equal help
  (sections 7.3-7.4). Read in the 2005 working-paper version.
- **Smith and Wallis (2009, OBES 71(3))** (abstract): the "forecast combination puzzle" is finite-sample error in the
  estimated weights. **Claeskens, Magnus, Vasnev, Wang (2016, IJF 32(3))** (read): once weights are estimated, the
  combination is biased and noisier; "there is no guarantee" it beats equal weights.
- **Rapach, Strauss, Zhou (2010, RFS 23(2)).** Mean combination of 15 equity-premium predictors; full text not read.
  Denk and Löffler (2022, EFMA; read): with the same design extended to 2020, the gains come from 1965-1992, and
  for **1993-2020 every combination has a negative out-of-sample $R^2$ and a negative utility gain**.
- **Isichenko, Quantitative Portfolio Management (2021), ch. 3 "Forecast combining"** (table of contents only):
  mean-variance combination of forecasts, combining features against combining forecasts, dimensionality reduction,
  alpha pool management.

### 4.5 Carver: handcrafting, the diversification multiplier, and how little a Sharpe is worth

- **Systematic Trading (2015).** Forecast weights are portfolio weights over trading rules, positive, summing to one
  (ch. 8, p. 126). Handcrafting: group similar rules, equal weights within and across groups (Table 8, p. 79; example
  Table 17, p. 128). Combined forecasts shrink in scale, so multiply by the forecast diversification multiplier
  $$FDM = \frac{1}{\sqrt{w^\top H w}},$$
  $H$ the forecast correlations with negatives floored at zero (Appendix D, p. 297), capped at 2.5 (p. 132). Two rules
  at correlation 0.5 give 1.15, uncorrelated 1.41 (p. 129); for us, seven signals at average correlation 0.2 give
  1.78 (my arithmetic). In-sample handcrafting gave Sharpe 0.54 against 0.52 for rolling bootstrapping; single-period
  optimisation gave 0.84 in sample and 0.30 rolled out of sample (pp. 84-85). Sharpe adjustments to handcrafted
  weights are small unless the difference is certain, e.g. costs (Table 12, p. 86). Telling rules apart takes decades
  (Table 6, p. 64).
- **pysystemtrade** (docs `backtesting.md`, code, `defaults.yaml`; read by the checker). Weight methods
  equal_weights, one_period, shrinkage, handcraft; **the default is handcraft**; bootstrapping, called "recommended" in
  older text, is "no longer implemented". Shrinkage pulls Sharpes 90% and correlations 50% toward equal by default.
  Fitting uses an expanding window ("in sample (never!)"), weekly data, correlations floored at zero. The FDM is
  $\min(1/\sqrt{w^\top H w}, 2.5)$, smoothed by an EWMA of 125 business days. Costs: rules whose cost exceeds a
  Sharpe ceiling are dropped (0.13 a year on Carver's blog), and weights can be tilted down by each rule's cost.
- **Carver's own out-of-sample test** (blog, February 2019; 37 futures, carry and six EWMAC rules, expanding window):
  naive Markowitz 0.82, shrinkage 0.96, bootstrap 0.97, handcrafting 1.01, **equal weights 1.02**; handcraft against
  equal, t = 0.19. The method's author found his own method no better than equal weights inside a group of similar
  rules; its value is in structure (groups, caps, costs), not in beating equal weights.

## 5. When to listen: conditional allocation

The question the owner asks: can a rule decide, month by month, to listen more to one signal and less to another,
and earn more than a static mix? The literature splits it into return-based timing (predict which signal will earn
more) and risk-based timing (scale a signal by how risky it is right now). The two have very different evidence.

### 5.1 Return-based timing of factors and strategies

*Intuition.* A timing rule is one more forecast, and it has very little breadth: with 7 signals rebalanced monthly
there are at most $7 \times 12 = 84$ timing bets a year, fewer if one driver (say, a recession indicator) moves them
all. By Grinold and Kahn's fundamental law, $IR = IC\sqrt{BR}$, a timing signal with IC 0.05 earns at best
$0.05 \times \sqrt{84} = 0.46$ if every bet were independent, and $0.05 \times \sqrt{12} = 0.17$ if one driver sets
them all (my arithmetic; the law is Active Portfolio Management ch. 6, p. 147, and its market-timing example on
p. 149 needs an IC of 0.25 for an IR of 0.5 with four bets a year).

- **Ilmanen, Israel, Lee, Moskowitz, Thapar (2021, JoIM 19(4)), "How do factor premia vary over time? A century of
  evidence."** Four factors (value, momentum, carry, defensive) in six asset classes, about a century; 11 timing
  predictors (value spread, factor momentum, volatility, business cycle, inflation, CAPE, VIX and others); z-scores on
  an expanding window with at least 10 years. Out of sample the full timing model has an information ratio of 0.31
  (0.89 with look-ahead); unconstrained regressions give a negative out-of-sample timing alpha. Their Table 4: the
  static multi-factor book has Sharpe 1.48; adding the out-of-sample timing gives 1.51, and the timing breaks even at
  1.8 bp of cost per dollar traded, while turnover per dollar rises from 4.4 to 7.0-7.9. The authors judge that real
  costs likely exceed that (sections 4.3-4.4, pp. 37-42). **This is the closest study to our problem** (a handful of
  documented premia, one book), and its answer is: a century of data, many predictors, and the gain is 0.03 Sharpe
  before costs.
- **Asness, Chandra, Ilmanen, Israel (2017, JPM 43(5)), "Contrarian factor timing is deceptively difficult."** Timing
  styles by their value spread looks good alone, but the timing signal is itself a value bet; inside a book that
  already holds value it is "a weak addition" and can cut diversification (abstract page; PDF not opened). Lesson for
  us: any "listen more to X now" rule must be tested as alpha over the static weight of the signals it secretly
  loads on.
- **Haddad, Kozak, Santosh (2020, RFS 33(5)), "Factor timing."** Times the first five principal components of 50
  anomaly portfolios with their book-to-market; reported out-of-sample $R^2$ about 1% for factors (about 4% a month
  for the most predictable components). The out-of-sample design is one split of the sample in two halves. Nguyen
  (2024) reproduces it, then shows it disappears under recursive or rolling estimation: the timing portfolio's Sharpe
  is lower than static across 9 predictors. Neuhierl et al. (2023, 300+ factors) find a median out-of-sample $R^2$ near
  0.75%. Read through the two replications; the NBER PDF was blocked. It needs a wide cross-section of anomalies and
  does not transfer to 5-10 signals.
- **Arnott, Beck, Kalesnik, West (2016, Research Affiliates).** Valuation timing of smart-beta factors, 1977-2016;
  costs and shorting costs ignored, no out-of-sample split (secondary summary only; the PDFs were blocked). A
  sales-side counterpoint, scored low.
- **Books.** Ilmanen (Expected Returns, 2011, p. 250) calls style timing "a highly inexact science" after a chapter
  of evidence for the premia themselves. Ang (Asset Management, 2014, ch. 14, p. 465) orders it: pick a set of risk
  weights and rebalance first; only then add valuation timing, because predictability "is very small".
- **Regime switching.** Ang and Bekaert (2004, FAJ; working paper read): out of sample 1985-2000 an all-equity regime
  model had Sharpe 1.07 against 0.90 without regimes (Table 5B), but the edge comes from the last five years, a
  levered version goes bankrupt in 1987 for some settings, and costs are not counted (section 5, p. 16). Kritzman,
  Page, Turkington (2012, FAJ 68(3), corrected in 68(5)): Markov-switching regimes on turbulence, inflation and
  growth beat static out of sample, "especially" in avoiding large losses (abstract only; numbers and costs not
  seen). A two-state Markov model needs several regime changes to estimate; 16 years hold perhaps three to five
  equity stress episodes, so its transition probabilities rest on a handful of events.

### 5.2 Risk-based timing: volatility scaling

*Intuition.* Volatility clusters: a month that starts calm usually stays calmer than one that starts in a storm, so
cutting exposure when recent volatility is high keeps risk roughly constant. This forecasts risk, which is far easier
than forecasting return (Grinold and Kahn ch. 10, p. 276, show a return forecast with IC 0.10 moves an 18% volatility
forecast only to 17.91%).

- **Moreira and Muir (2017, JF 72(4)).** Scale each factor by $c / \widehat{RV}_{t-1}$. Spanning alphas (Table I,
  % a year): market 4.86, momentum 12.51, BAB 5.67, HML 1.97, SMB −0.58. Costs tested only for the market: alpha 4.86%
  falls to 3.63% at 14 bp and breaks even at 56 bp (Table IV). The constant $c$ uses the full sample.
- **Cederburg, O'Doherty, Wang, Yan (2020, JFE 138(1)).** 103 strategies (9 factors, 94 anomalies). A real-time
  investor who learns how much of the managed and unmanaged versions to hold ends with a lower certainty-equivalent
  return in 72 of 103; for the market Sharpe 0.42 managed against 0.46 unmanaged; gains survive only for momentum,
  ROE and BAB; no costs deducted (pp. 96-97). **The same learn-the-mix-in-real-time problem as ours, and it mostly
  fails.**
- **Barroso and Detzel (2021, JFE 140(3)).** After costs, volatility management of non-market factors earns no
  abnormal return; the market survives (abstract only).
- **Harvey, Hoyle, Korgaonkar, Rattray, Sargaison, Van Hemert (2018, JPM 45(1)), Man AHL, "The impact of volatility
  targeting."** 60+ assets, daily from 1926. US equities Sharpe 0.40 rises to 0.48-0.51; net of costs 0.4766 against
  0.4831 gross. Gains for equities, credit, 60/40 and risk parity; "negligible" for bonds, FX and commodities; left
  tails shrink consistently. **The best-documented dynamic step, and it is a risk rule applied to the book or to
  risky sleeves, not a signal selector.**
- Liu, Tang, Zhou (2019, JPM) argue Moreira-Muir has look-ahead through the full-sample constant (snippet only, not
  verified).

### 5.3 Drawdown control

Grossman and Zhou (1993, Math Finance 3(3)): with a floor at a fixed fraction of the running maximum of wealth, the
optimal risky exposure is proportional to the distance to the floor,
$$w_t \propto \frac{W_t - \alpha M_t}{W_t}, \qquad M_t = \max_{s \le t} W_s .$$
Theory only, no costs (abstract read). Intuition: at a 10% floor, a book 4% below its high may run only 60% of its
full risk, and at 9% below only 10%. It is continuous where our drawdown tiers are steps (halve at −10%, flatten at
−20%); G120 found the tiers neutral on our data. A continuous rule trades more and has the known path cost of
portfolio insurance (it sells after falls), so it is a risk-limit tool for the owner's 10% line, not a return source.

### 5.4 Machine-learning allocators and online learning

- **Meta-labeling** (López de Prado, AFML ch. 3.6): a primary model sets the side, a secondary model decides whether
  to take the bet and how big. As an allocator across 5-10 sleeves it would be a classifier on monthly sleeve returns:
  about 195 months x 7 sleeves of overlapping, autocorrelated labels. I found no peer-reviewed out-of-sample evidence
  that it allocates across strategies better than a static mix; the published examples (Joubert 2022, JFDS; Hudson &
  Thames blogs) report precision and accuracy on single futures, not book Sharpe after costs (not verified, scored
  low).
- **Online learning.** Cover (1991): the universal portfolio reaches, asymptotically, the growth of the best constant
  rebalanced mix chosen in hindsight. Helmbold, Schapire, Singer, Warmuth (1998): exponentiated gradient,
  $w_{t+1,i} \propto w_{t,i}\exp(\eta r_{t,i}/w_t^\top r_t)$, beat the best stock on 22 years of NYSE data, costs not
  mentioned. Li and Hoi's survey (2014, ACM CSUR) treats costs as an open challenge (section 5.2) and reports no
  net-of-cost superiority. The guarantees are about matching the best fixed mix in hindsight; with few sleeves and
  noisy monthly returns, "the best fixed mix in hindsight" is itself close to equal risk.

## 6. Orthogonal, economically labelled building blocks (the lead's addendum)

The owner wants each signal "尽量垂直" with a clear economic meaning, then an allocator, and the result should
reproduce the base book and the candidate's return curves, so the same idea is expressed more systematically.

### 6.1 Who builds books this way

- **Bridgewater, "The All Weather Story" (2012, p. 5).** Four boxes, growth and inflation each rising or falling
  against expectations; "the key was to put equal risk on each scenario"; leverage lifts low-risk assets to stock-like
  risk; no forecasting, no performance numbers. The building blocks are economic environments, and the allocator is
  equal risk.
- **AQR: Asness, Frazzini, Pedersen (2012, FAJ 68(1)), "Leverage aversion and risk parity."** US 1926-2010 risk
  parity Sharpe 0.53 against 0.40 for 60/40 (alpha 3.76%, t = 3.33, Table 2); 1973-2010 0.61 against 0.43; across 11
  countries 1986-2010 risk parity beats 60/40 everywhere but is significant alone only in the US and Japan (Table 3).
  Gross of costs, needs leverage.
- **MSCI: Bender, Briand, Nielsen, Stefek (2010, JPM 36(2)).** The real title is "Portfolio of risk premia: a new
  approach to diversification" (not "Portfolio of risks"): an equal-weighted mix of 11 risk premia against 60/40
  (abstract only). MSCI's multi-asset factor model is tiered (9 factor groups, 25 premia, then finer tiers;
  factsheet); it does not say how factors are made orthogonal.
- **Two Sigma Factor Lens (2018, sections III, pp. 4-6).** Orthogonal by **ordered residualisation**: Equity and
  Interest Rates are taken as they are; Credit is the residual of corporate-bond indexes on Rates and Equity, and
  Commodities likewise; secondary factors (foreign currency, emerging markets, short volatility, local inflation) are
  residuals on the four core factors. Rolling three years of daily data, five-day returns. The order follows a
  liquidity hierarchy: the most liquid market risks first, everything later is "what is left".
- **BlackRock: Greenberg, Babu, Ang (2016, JPM), "Factors to assets."** Maps a target factor exposure (growth, real
  rates, inflation, credit, emerging markets, commodity) to asset weights by time-series regressions (found only as
  citations; not verified).
- **Idzorek and Kowara (2013, FAJ 69(3)).** With a one-to-one map between factors and asset classes, factor-based and
  asset-class-based mean-variance give the same optimum; claims that one is better come from unlike comparisons
  (abstract only). **Relabelling our book into blocks adds no return by itself**; any gain must come from better
  inputs or a better allocator, and that is what has to be tested.

### 6.2 How to make blocks orthogonal, and what each method costs in meaning

Let $F$ be the $T \times K$ matrix of block returns (standardised), with correlation $\Sigma$.

| Method | Formula | Economic meaning kept? | Order-dependent? |
|---|---|---|---|
| Principal components | $F V$, $V$ the eigenvectors of $\Sigma$ | No: the first component is usually "everything moves together", later ones are contrasts with no name | No |
| Gram-Schmidt / ordered residuals (Two Sigma) | $\tilde f_k = f_k - \sum_{j<k} \beta_{kj}\tilde f_j$ | The first block keeps its meaning fully; later blocks become "what is left after the earlier ones" | Yes: the order is an economic choice |
| Symmetric (Löwdin) orthogonalisation, Klein and Chow (2013) | $\tilde F = F \Sigma^{-1/2}$ | Mostly: each new block is the closest (least squares) uncorrelated version of its original | No |
| Minimum-torsion bets, Meucci, Santangelo, Deguest (2015, Risk; abstract only) | $\tilde F = F t$, $t$ chosen so $\tilde F$ is uncorrelated and tracks $F$ as closely as possible | Mostly, the same idea as Löwdin with a tracking objective | No |

*Intuition.* PCA answers "what are the independent directions in the data", and those directions have no economic
labels. Ordered residuals answer "what does credit add once I already hold equity and bonds", which keeps a story but
makes the answer depend on who goes first. Symmetric orthogonalisation treats every block equally and moves each one
as little as possible: Cao and Chen (NUS RMI 2022, section 3.1) report correlations of 0.9 or more between original
and orthogonalised factors except where two inputs were already close (Financials at 0.69, because it correlated
0.65 with HML). Klein and Chow's own abstract warns the new factors "may diverge significantly" when inputs are
highly correlated (abstract only).

A practical warning: orthogonalising changes what each signal *is*, so the allocator would then be weighting new
objects with new names. For 5-10 signals defined by
economics (trend, carry, equity premium, duration, inflation, credit), I would not orthogonalise the signals
themselves. I would (a) measure their correlations on train; (b) where two exceed about 0.5, either merge them into
one economic group or residualise the later one on the earlier in a stated economic order, as Two Sigma does; and
(c) let the allocator use the correlations (ERC or grouped equal risk), which handles the overlap without renaming
anything.

### 6.3 Checking that a modular rebuild still reproduces the book

- **Returns-based style analysis, Sharpe (1992, JPM 18(2)).** Regress a fund's returns on asset-class returns with
  weights between 0 and 1 that sum to 1, minimising tracking variance:
  $$\min_{w} \mathrm{Var}\left(r_t^{book} - \sum_k w_k f_{k,t}\right) \text{ subject to } w_k \ge 0, \sum_k w_k = 1,$$
  and read $R^2 = 1 - \mathrm{Var}(\text{residual})/\mathrm{Var}(r^{book})$ as the share explained by "style".
  Fidelity Magellan had $R^2$ above 97%, most fund types 88-90%; for benchmarking, the weights are estimated on the
  prior 60 months so the test is out of sample (section read on Sharpe's site). For us: regress the recorded base book
  and the candidate on the new blocks, on train only.
- **Nesting (practice, and our own engine reconciliation).** The cleaner check: the new framework should contain the
  old book as one setting. With the blocks defined as the old sleeves and the allocator set to the old rule (ERC on
  Ledoit-Wolf, the same caps and vol target), the rebuild must reproduce the recorded daily returns to rounding, the
  same way `engine_reconciliation.json` checks the engine. Only after that identity holds does one change one thing
  at a time, so every difference in the curve is owned by a named change.

**A tension to name for the owner.** "高度拟合我们目前的底仓和候选收益曲线" and "an allocator that decides when to
listen" pull apart: an allocator chosen to reproduce the old curve inherits the old weights and adds nothing, and an
allocator tuned until it matches a curve is fitted to that curve. So the replication is a check that the blocks span
the book (high $R^2$, the nested identity), not the allocator's objective. The allocator is judged against the static
rebuild, not against how close it stays to the old curve.

### 6.4 Which fits our case

For 5 to 10 economically defined signals: **economic blocks kept as defined, grouped by economic family, equal risk
within and across groups (Bridgewater, AQR, Carver's handcrafting), ordered residualisation only where two blocks
overlap strongly (Two Sigma), and Sharpe's style regression plus the nested identity as the replication check.**
PCA is out (no labels). Löwdin is a good diagnostic (how far is each block from being independent) but a poor
definition of a signal.

## 7. How to test the allocator honestly

The allocator is a model like any other: choosing among allocators is a selection, and every rung tried is a trial.

**7.1 What our data can tell apart (my arithmetic).** For two books with daily returns over $T$ years, the standard
error of the difference of their annual Sharpe ratios is about
$$\mathrm{SE}(\widehat{SR}_A - \widehat{SR}_B) \approx \sqrt{\frac{2(1-\rho)}{T}},$$
ignoring the small $SR^2/2$ terms (the large-sample approximation of Lo 2002, which Carver cites on p. 63, applied to the paired difference). Intuition: two allocators that
hold nearly the same book are easy to compare, because their luck is shared; two unrelated ones need decades.

| correlation of the two books' returns | SE, train 2005-09 to 2021-12 (16.3 y) | SE, holdout 2022-01 to 2025-09 (3.75 y) |
|---|---|---|
| 0.0 | 0.35 | 0.73 |
| 0.5 | 0.25 | 0.52 |
| 0.8 | 0.16 | 0.33 |
| 0.9 | 0.11 | 0.23 |
| 0.95 | 0.08 | 0.16 |

Carver's simulation says the same (Systematic Trading, Table 6, p. 64): telling a Sharpe-0.3 rule from one 0.25 better
takes 45 years if they are uncorrelated and 10 years at correlation 0.95. A dynamic allocator usually holds a book
correlated about 0.9 or more with its static parent, so in train it must beat it by about 0.2 Sharpe to clear two
standard errors; the study closest to our problem finds a real-time timing gain of only 0.03, before costs (Ilmanen et
al. 2021), far below that. Ang and Bekaert (2004) report 0.17 out of sample, also below it, before costs and with the
edge from the last five years (section 5.1). *(Corrected 2026-12-27: this called 0.03 the literature's best gain.)*
**The holdout cannot confirm a timing gain at all**; it can only catch a disaster. *(History, 2026-12-24: how large a gain our
sample could show is no reason since DX165, 2026-12-21. The reasons in force are the cited out-of-sample results.)*

**7.2 The design.**

1. **Rung 0, the identity.** The modular framework, with blocks = the recorded sleeves and the allocator = the
   recorded rule, reproduces the recorded base book's daily returns (and the candidate's) on train to rounding. No
   allocator choice is made before this holds.
2. **Fix the ladder and the decision rule before any rung is run** (in the study plan, committed): the rungs, each
   rung's fixed parameters, and the rule "move up a rung only if the paired Sharpe gain over the rung below, read in
   the outer walk-forward, is at least 2 standard errors of the paired difference, and maximum drawdown and Calmar are
   not worse" (the owner's rule that books are judged on Sharpe with drawdown and Calmar, not Sharpe alone).
3. **Nested walk-forward on train only.** Outer loop: expanding window, refit every year, test the next year,
   2010 to 2021 (twelve outer years; 2005-09 to 2009 is the first estimation window, which includes 2008 so the first
   risk estimates have seen a crisis). Inner loop: any parameter a rung estimates (a shrink intensity, a window, a
   regime threshold) is chosen only on data before the outer test year, by the same inner walk-forward. The outer
   results of all rungs are kept, not only the winner's.
4. **Placebo for every dynamic rung.** Run the same dynamic rule with its conditioning variable replaced by a
   shuffled or block-bootstrapped copy (keeping its persistence). The real rung's gain is read against the placebo's
   distribution: this catches gains that come from the rule's extra turnover, leverage or leaning on the drift
   (the same lesson as the team's side-matched controls, DX98).
5. **Count honestly.** Each rung is one trial; each variant of a rung run on train is a sandbox entry (DX136) logged
   in `sandbox_log.jsonl`; the chosen allocator's deflated Sharpe uses the total count. With the train sandbox rule,
   the verdict is read only on 2022-01-01 onward.
6. **One run on the holdout, 2022-01 to 2025-09**, of the chosen rung against rung 1 (static equal risk), with the
   power written first: at correlation 0.9 the paired standard error is 0.23, so the holdout is stated in advance as
   a check against a breakdown (drawdown beyond the owner's line, a sign flip), not as proof of a gain.

## 8. What this says about our own code (question 4)

| Code | What it does | Literature | Verdict |
|---|---|---|---|
| `alpha_research/portfolio/allocator.py` (`erc_weights`, `cap_budgets`, `allocate`) | ERC across sleeves on a Ledoit-Wolf covariance, each sleeve's risk share capped at 40%, then vol target, then drawdown tiers | Maillard, Roncalli, Teiletche (2010); Ang Table 3.14; Carver ch. 4; Bridgewater; Asness, Frazzini, Pedersen (2012) | **Confirmed** as the right rung-1 allocator. One nuance from Ang's horse race (1978-2011, four asset classes, five-year windows, shorts to −100% allowed): ERC had Sharpe 0.32 against 0.65 for plain inverse volatility, while the long-only versions differ less in the other sources; our ERC is long-only, so the nuance is about shorts, not a reason to switch |
| `allocator.ledoit_wolf` | scikit-learn's Ledoit-Wolf (2004), shrinking the **covariance** toward a scaled identity | Ledoit and Wolf's own targets; shrinking the correlation matrix is the usual fix when variances differ a lot | **Flag, small.** On made-up sleeves with vols from 3% to 16% (`lw_target_check.py`, 300 draws of 252 days), shrinkage is only 0.028 on average, yet the lowest-vol sleeve's ERC weight comes out 5% below its true value; shrinking the correlation matrix and scaling back has no such bias and slightly lower error (0.049 against 0.058). With 7 sleeves and 252 days, the sample covariance does as well as either (0.051). Worth a one-line change in a later build goal, not a re-run of recorded specs |
| `combine.ic_weighted` (composite runner, `combine.method: ic_weighted`) | weights ∝ trailing 252-day IC, negatives set to 0, then 50% toward equal | Grinold and Kahn Table 11.4: keep $T IC^2/(1+T IC^2)$ of an estimated tilt; forecast-combination puzzle | **Contradicted on its default.** With about 12 months of IC history and IC 0.05, the Bayesian rule keeps 3% of the tilt; the code keeps 50%. Setting negative ICs to zero is a hard switch that adds turnover. Use `ew_z` (equal weights) unless a spec justifies more; no pool strategy uses `ic_weighted` today (it is selectable in composite manifests) |
| `combine.ew_z` | equal-weighted average of scale-normalised signals | Forecast combination puzzle; Carver's equal forecast weights within a group | **Confirmed** |
| `construct.scale_to_portfolio_vol` | one scalar per date so ex-ante vol hits the target, gross capped | Carver's diversification multiplier $1/\sqrt{w^\top H w}$, capped at 2.5, negative correlations floored at 0 (pp. 132, 297) | **Confirmed in spirit.** Carver floors negative correlations at 0 so the multiplier cannot explode; ours caps gross at `gross_max` instead, which is a cruder guard of the same thing |
| `construct.class_risk_parity` | equal risk per asset class, split equally within | Carver's handcrafting (group first, equal weights within and across groups, Table 8, p. 79) | **Confirmed**: this is handcrafting with one grouping level |
| `optimizer.mean_variance_optimize`, `advanced_analytics.markowitz_optimize` | sample mean-variance | DeMiguel, Garlappi, Uppal (2009); Ang Table 3.14 (Sharpe 0.07); Carver pp. 84-85 (0.84 in sample, 0.30 rolled out of sample) | **Do not use for signal weights** with our sample: no strategy uses them today (only the dashboard's analytics API calls them), and they should stay out of the allocator ladder except as a shrunk prior-plus-views rung (Black-Litterman, `black_litterman_optimize`) |
| `allocator` drawdown tiers (−10% halve, −20% flatten) | step rule on the book's own NAV | Grossman and Zhou (1993): continuous, exposure ∝ distance to the floor | **Consistent with G120** (tiers neutral on our data). A continuous floor rule is the textbook form for the owner's 10% line; it is a risk tool with a path cost, to be judged on drawdown, not Sharpe |
| `base_book_v1` manifest | static ERC over seven premium sleeves; the "when to listen" lives inside the trend sleeve, not in the allocator | The whole of section 4 | **Confirmed**: the literature puts timing inside a signal (trend is itself a time-varying exposure) and keeps the allocator static |

## 9. What we learned, other patterns, next

**What we learned.** The allocator that the literature trusts is plain: equal risk, with shrinkage. The gains of
anything cleverer mostly vanish once the parameters are estimated in real time and costs are paid. Our binding
constraint is the sample, not the method: 16 years cannot tell a 0.1 Sharpe difference. So the allocator's job is to
be **stable and explainable** (how much risk each block carries and why), not to add return. This narrows the
design to rungs 1 to 4 and rules out building an ML allocator.

**Other patterns seen on the way (observed, not tested).**
- In Ang's horse race ERC with shorts allowed had Sharpe 0.32 against 0.65 for inverse volatility; long-only ERC in
  Maillard, Roncalli, Teiletche was the best of three on global multi-asset. Implementation details (shorts, window)
  move these results as much as the method's name does.
- Harvey et al. (2018) find volatility targeting helps equities and credit, not bonds or commodities. Vol-targeting
  the duration and commodity blocks of our book separately might only add trading.
- pysystemtrade ships `cost_multiplier: 2.0, apply_cost_weight: False` in its defaults, while Carver's blog prefers
  the reverse (the checker's reading): even the reference implementation's defaults and its author's practice differ.
- Rapach, Strauss, Zhou's combination gain lives in 1965-1992 (Denk and Löffler): a second example, after HKS, of a
  combination or timing result that holds in one half of a sample and not the other.

**What I would do next.**
1. When G141's signals exist: rung 0 (the identity rebuild and Sharpe's style regression on train). Needs a slot
   from the lead; no trial.
2. Write the study plan for rungs 1 to 4 with the promotion rule and the placebos (train only, sandbox log), commit
   it, then run.
3. A small build goal for two code points: `ic_weighted` shrinkage tied to the IC history length, and Ledoit-Wolf on
   the correlation matrix in `allocator.ledoit_wolf`. Neither changes a recorded spec's replay unless a spec opts in.

## 10. Sources

Every source, its score and how it was checked: `reading_list.md`. Owner page in Chinese: `allocator_review.html`.
