# Part C: what the literature says about pass chances made on simulated data (G177)

*2026-12-20, researcher session rf-team-g160-bond-state. Scores: credibility / relevance / actionability, 1 to 5. "Read" says what I had
open, not what I remember. Text was extracted from the PDFs, so some formulas were unreadable; where that matters it is said.*

## 1. The answer in four lines

1. **The effect size decides the pass chance, and it must come from outside the test** (Gelman and Carlin). Nothing here says a better return
   generator repairs a wrong effect size.
2. **A published number shrinks.** 97 stock predictors earned 26% less after their sample ended and 58% less after publication (McLean and
   Pontiff). Small Sharpe ratios deserve more than a 50% cut, large ones less (Harvey and Liu).
3. **More simulated histories do not add information.** They reproduce the assumptions more precisely (Cetingoz and Lehalle).
4. **The dependence over time matters for the test.** With fat tails and dependence a nominal 5% Sharpe test rejects up to 14.5% of the time;
   a block bootstrap brings it back to about 5% (Ledoit and Wolf).

## 2. Source by source

| source | read | scores | what it says, with its number | what it changes here |
|---|---|---|---|---|
| Gelman and Carlin (2014), *Beyond Power Calculations*, Perspectives on Psychological Science 9(6) | sections on design analysis, Figures 1 and 2; examples skimmed | 5 / 5 / 5 | Use a plausible effect from external information, and try several. An effect 1 standard error from zero has 17% power, 0.65 has 10%. Below 50% power significant estimates exaggerate; below 10% they often have the wrong sign. | **Type M**: how many times too large a passing estimate is. **Type S**: how often a pass has the wrong sign. Near our 10% line both are large, so a pass there says little about size. Report both beside the pass chance. |
| McLean and Pontiff (2016), Journal of Finance 71(1) | abstract, introduction, data section, Table I text | 5 / 5 / 5 | 97 predictors: 0.582% a month in sample, 0.402% after the sample, 0.264% after publication. So −26% and −58%. Stronger in-sample predictors decay more. | Measured cut for single-stock long-short portfolios. Part B measures ours on factors and asset classes. The 26% is an upper bound on pure selection bias, they say. |
| Harvey and Liu (2015), *Backtesting*, Journal of Portfolio Management | method, Exhibits 2 and 3 text, program example | 5 / 5 / 4 | Sharpe 0.75 on 20 years after 200 tests becomes 0.32. The cut is above 50% when the Sharpe is under 0.4 and at most 25% when it is over 1.0. | Our priors (0.19 for IDEA-100, 0.26 to 0.38 for G127's premia) are all in the "cut more than half" zone if many were tried. One flat shrink for every source is wrong. |
| Harvey, Liu and Zhu (2016), *…and the Cross-Section of Expected Returns* | **search summary only**; the NBER copy refused the download | 5 / 4 / 3 | A new factor needs t above 3.0; Harvey and Liu (2015) cite it for at least 316 factors. | Background for the same point. Not used for any number. |
| Bailey, Borwein, López de Prado and Zhu (2014), *Pseudo-Mathematics and Financial Charlatanism* | theorem 3.1, sections 3 and 4; section 6 skimmed | 4 / 4 / 4 | With 5 years of data, 45 independent tries are enough to expect a best Sharpe of 1.0 from nothing. Necessary length is below $2\ln N / E[\max]^2$. | Already in our length gate. It also applies to the choice of a prior: picking the best of several candidate sources is itself a search. |
| Bailey and López de Prado (2014), *The Deflated Sharpe Ratio* | text of the argument and the example; formulas unreadable in the copy | 4 / 4 / 4 | Corrects a Sharpe ratio for the number of tries and for skew and fat tails. Their investor turns down a Sharpe of 2.5 on five years of daily data. | Already a gate (DSR). Our simulator must therefore produce realistic skew and tails, or the gate is never really tested. |
| López de Prado (2018), AFML chapters 11 to 13 | all of 11, 12.1 to 12.2 and 12.5, 13.1 to 13.5 and 13.7 (the owner's copy) | 4 / 5 / 4 | Ch. 11: a backtest is for discarding models, and simulated scenarios are harder to overfit than one history. Ch. 12: many paths instead of one. Ch. 13: estimate a process (Ornstein-Uhlenbeck) from history, simulate 100,000 paths, choose the stop and target on them. | See section 3: his synthetic data answer another question than ours. |
| Politis and White (2004) and the correction, Patton, Politis and White (2009), Econometric Reviews | theorem 3.1 to 3.3 text; correction in full | 5 / 4 / 4 | Best block length grows with the cube root of the sample and is read from the autocorrelations. After the correction the fixed-block (circular) version needs 76% of the stationary one's error. | Our block lengths (6 months, 26 weeks) were picked by hand. They should come from this rule and be shown at half and double. |
| Politis and Romano (1994), *The Stationary Bootstrap* | **not read**; only as described in Politis and White | 5 / 3 / 3 | Blocks of random length, so the resampled series is stationary. | A fine default; not better than fixed blocks (line above). |
| Ledoit and Wolf (2008), Journal of Empirical Finance 15 | method and the simulation table | 5 / 5 / 5 | Nominal 5% tests of a Sharpe difference: classic test 10.7% with fat tails, 14.5% with fat tails and dependence; HAC 6.7% and 7.9%; block bootstrap 5.0% and 5.1%. | Our spanning-alpha gate uses HAC. Expect it to pass a little too often, as our own runs check. |
| Hansen (2003), *Asymptotic Tests of Composite Hypotheses*, Brown WP 2003-09 (the theory behind his SPA test) | abstract, introduction | 5 / 3 / 2 | White's reality check loses power when poor, irrelevant models are added to the comparison; standardising and dropping them repairs it. | Only relevant when we choose the best of many variants. A pre-committed single test, as here, does not need it. |
| White (2000), *A Reality Check for Data Snooping* | **not read**; only through Hansen | 5 / 3 / 2 | Tests whether the best of many models beats a benchmark. | As above. |
| Guidolin and Timmermann (2005), *Term Structure of Risk*, St. Louis Fed WP 2005-001 | abstract, introduction, results text | 4 / 4 / 3 | Same data, different simulators: the 1% loss of a 50/50 stock-bond mix over 24 months runs from 8% to 28%. Bootstrap best at the 5% level, regime switching at 1%. | Simulators differ most in long-horizon tails. That is our drawdown gate, not our Sharpe or alpha gates. |
| Cetingoz and Lehalle (2025), *Synthetic Data for Portfolios*, arXiv 2501.03993 | abstract, sections 1 and 2, corollary text | 3 / 5 / 4 | Generating many more points than were observed brings the statistic to the model's value, not the true one. Errors in low-variance directions are magnified, which hurts long-short books most. | The strongest argument against reading "2,000 histories" as evidence. Argues against a neural generator for us. |

## 3. Why "backtesting on synthetic data" in AFML is not what we do

- **His use.** The signal is given. The question is how to exit. He estimates how prices revert from history and picks the stop and target on
  simulated paths, so the choice does not chase one lucky history.
- **Our use.** The strategy is fixed. We ask how likely it is to pass a test on years nobody has seen.
- **The same weak point.** Both take the process from past data. His answer is only as good as the estimated speed of reversion, ours only as
  good as the assumed Sharpe ratio. Chapter 13 does not test what happens when that estimate is wrong.
- **What carries over.** Chapter 11's rule that a simulation is there to discard, not to bless. A low pass chance is a good reason not to run a
  test. A high one is not evidence that the idea works.

## 4. Do richer simulators help?

| simulator | adds | does not add | use for us |
|---|---|---|---|
| Formula (normal returns) | speed, no counting error | tails, clustering, several gates at once | a single t-test, as a check on any simulation |
| Parametric with fat tails and clustering | known truth: we choose the Sharpe ratio, so false passes can be counted | anything about the size of the premium | default when the window has never been read |
| Block bootstrap of past returns | real tails and co-movement without a model | bad times that are not in the sample; crises longer than a block | when there is long, allowed history |
| Regime switching, GARCH | long bad stretches, so wider drawdowns | the premium; more parameters to guess | when the drawdown gate is the one that decides |
| Neural generators (GAN) | shapes hard to write down | information beyond the sample; weakest in exactly the long-short directions | no |

## 5. Not covered

- I did not find a study that checks simulated pass chances of trading strategies against what then happened. Part B does it on our own data. One search is not proof that none exists.
- Kelly and others on how often published factors replicate point the other way from McLean and Pontiff; not read for this study.

## Sources

[Gelman and Carlin](https://sites.stat.columbia.edu/gelman/research/published/PPS551642_REV2.pdf) ·
[McLean and Pontiff](https://www.gwern.net/doc/economics/2016-mclean.pdf) ·
[Harvey and Liu](https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF) ·
[Harvey, Liu and Zhu](https://www.nber.org/papers/w20592) ·
[Bailey et al.](https://carmamaths.org/jon/backtest.pdf) ·
[Deflated Sharpe](https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf) ·
[Politis and White](https://bashtage.github.io/kevinsheppard.com/files/teaching/mfe/advanced-econometrics/Politiswhite.pdf) ·
[Patton, Politis and White](https://public.econ.duke.edu/~ap172/Patton_Politis_White_2009.pdf) ·
[Ledoit and Wolf](https://www.econ.uzh.ch/dam/jcr:ffffffff-935a-b0d6-0000-00007214c2bc/jef_2008pdf.pdf) ·
[Hansen](https://economics.brown.edu/sites/g/files/dprerj726/files/papers/2003-9_paper.pdf) ·
[Guidolin and Timmermann](https://fraser.stlouisfed.org//docs/publications/frbsl_wp/2005-001.pdf) ·
[Cetingoz and Lehalle](https://arxiv.org/pdf/2501.03993)
