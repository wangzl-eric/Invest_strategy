# 2026-12-16: created by researcher ml-lit-basis (lead goal G140).

# Reading list: allocators across signals (G140)

Scores 1-5 on credibility (C), relevance to our case (R: 5-10 economic signals, ETFs, 16 years of daily train data,
month-end rebalancing) and actionability (A). Per CLAUDE.md, only sources with 3 or more on all three get a deep
read; the others are listed so nobody reads them again by accident.

How each was checked: **book** = read in the owner's PDF, page given; **verified** = full text read on the web;
**via replication** = method and numbers read in papers that reproduce it; **abstract only**; **not verified** =
search snippets or secondary summaries only. Checked 2026-12-16.

## Read first (in this order)

| # | Source | Why first | C | R | A | Checked |
|---|---|---|---|---|---|---|
| 1 | Carver, *Systematic Trading* (2015), ch. 3 (pp. 60-64), ch. 4 (pp. 70-88), ch. 8 (pp. 125-133), App. D (p. 297) | The closest practitioner answer to our exact problem: handcrafted weights by economic group, forecast diversification multiplier, how little a Sharpe estimate is worth (Table 6), in-sample optimisation 0.84 against 0.30 rolled out of sample | 4 | 5 | 5 | book |
| 2 | Ilmanen, Israel, Lee, Moskowitz, Thapar (2021), "How do factor premia vary over time? A century of evidence", JoIM 19(4) | The best test of "when to listen" on a handful of documented premia: Sharpe 1.48 static, 1.51 with out-of-sample timing, break-even 1.8 bp | 5 | 5 | 5 | verified |
| 3 | Grinold & Kahn, *Active Portfolio Management* (2nd ed., 2000), ch. 6 (pp. 147-160), ch. 10 (pp. 261-278), ch. 11 (pp. 295-308) | The algebra of combining correlated forecasts (pp. 268-271), the fundamental law and why timing has little breadth (p. 149), Bayesian shrinkage of an uncertain IC (Table 11.4, p. 308) | 5 | 5 | 4 | book |
| 4 | Cederburg, O'Doherty, Wang, Yan (2020), "On the performance of volatility-managed portfolios", JFE 138(1) | Learning a dynamic mix in real time fails in 72 of 103 strategies: our problem in miniature | 5 | 5 | 5 | verified |
| 5 | Ang, *Asset Management* (2014), ch. 3 section 5 (pp. 100-104), ch. 14 (pp. 442-490) | Horse race of weighting schemes (Table 3.14); factor investing: rebalance to risk weights first, timing last | 5 | 5 | 4 | book |
| 6 | Harvey et al. (2018), "The impact of volatility targeting", JPM 45(1) (Man AHL) | The one dynamic step with broad support: helps equities and credit, not bonds or commodities | 4 | 5 | 5 | verified |
| 7 | Two Sigma (2018), "Introducing the Two Sigma Factor Lens" | Template for orthogonal, labelled blocks by ordered residualisation | 4 | 5 | 5 | verified |
| 8 | Sharpe (1992), "Asset allocation: management style and performance measurement", JPM 18(2) | The replication check for a modular rebuild (constrained style regression, $R^2$) | 5 | 5 | 5 | verified |

## Deep read (3 or more on all three)

| Source | C | R | A | Checked | One line |
|---|---|---|---|---|---|
| DeMiguel, Garlappi & Uppal (2009), "Optimal versus naive diversification", RFS 22(5) | 5 | 5 | 4 | abstract + working paper | Equal weights beat 14 optimisers out of sample; estimation error swamps the gain unless the window is very long |
| Maillard, Roncalli & Teiletche (2010), "Equally-weighted risk contribution portfolios", JPM 36(4) | 4 | 5 | 5 | pre-print | ERC sits between minimum variance and equal weights; needs only the covariance, which is what our allocator uses |
| López de Prado (2016), "Building diversified portfolios that outperform out of sample", JPM 42(4); with Jain & Jain (2019) and Pfitzinger & Katzke (2019) | 3 | 3 | 4 | paper + independent tests | HRP avoids inverting the covariance; independent tests find it close to inverse vol or ERC, no clear edge |
| Ledoit & Wolf (2003, 2004a, 2004b), covariance shrinkage | 5 | 3 | 5 | working papers | Shrink the sample covariance toward a target; the target choice matters for ERC on sleeves of unequal vol |
| Timmermann (2006), "Forecast combinations", Handbook of Economic Forecasting ch. 4 | 5 | 5 | 4 | 2005 version | Equal weights are hard to beat; estimated weights win only with long samples and stable relations |
| Claeskens, Magnus, Vasnev & Wang (2016), "The forecast combination puzzle: a simple theoretical explanation", IJF 32(3) | 4 | 4 | 3 | paper | Estimated weights add variance and bias; that cost explains why equal weights win |
| Rapach, Strauss & Zhou (2010), "Out-of-sample equity premium prediction", RFS 23(2) | 4 | 3 | 3 | not read; Denk & Löffler (2022) read | Simple mean combination worked to 2005; the replication finds it negative over 1993-2020 |
| Kritzman, Page & Turkington (2010), "In defense of optimization: the fallacy of 1/N", FAJ 66(2) | 4 | 4 | 3 | abstract | Optimisation beats 1/N when expected returns come from long-run priors, not short windows |
| Carver, pysystemtrade and the qoppac blog (handcrafting, FDM) | 4 | 5 | 5 | code + blog | Equal weights, handcraft and shrinkage within 0.06 Sharpe; Markowitz 0.20 lower; the FDM rule we would copy |
| Grinold & Kahn, *Advances in Active Portfolio Management* (2019), ch. 9 "Signal weighting" (pp. 170-201) | 5 | 4 | 3 | book | Signal weights as a mix of source portfolios, set by predicted IRs, correlations, signal decay and trading rate; slow signals gain weight once costs count |
| Ilmanen, *Expected Returns* (2011), ch. 11-12 (p. 250) | 5 | 4 | 3 | book | Style timing "a highly inexact science"; the premia themselves are the source of return |
| López de Prado, *Advances in Financial Machine Learning* (2018), ch. 16 (HRP), ch. 3.6 (meta-labeling) | 4 | 4 | 3 | book (sections; the ebook has no page numbers) | HRP lowers out-of-sample variance in his simulations; meta-labeling sizes bets of a primary model |
| Asness, Frazzini, Pedersen (2012), "Leverage aversion and risk parity", FAJ 68(1) | 4 | 5 | 5 | verified | Risk parity Sharpe 0.53 against 0.40 for 60/40, US 1926-2010; significant alone only in the US and Japan |
| Bridgewater (2012), "The All Weather Story" | 3 | 5 | 4 | verified | Equal risk across four growth-inflation environments, no forecasting |
| Moreira & Muir (2017), "Volatility-managed portfolios", JF 72(4) | 5 | 4 | 3 | verified | Spanning alphas (market 4.86%/y), costs tested only on the market |
| Kritzman, Page, Turkington (2012), "Regime shifts", FAJ 68(3) | 4 | 4 | 3 | abstract only | Markov regimes beat static out of sample, mainly by avoiding large losses; numbers not seen |
| Grossman & Zhou (1993), "Optimal investment strategies for controlling drawdowns", Math Finance 3(3) | 5 | 4 | 4 | abstract only | Exposure proportional to the distance to a floor on the running maximum |
| Barroso & Detzel (2021), JFE 140(3) | 5 | 4 | 4 | abstract only | After costs, vol management of non-market factors earns nothing |
| Idzorek & Kowara (2013), "Factor-based vs asset-class-based asset allocation", FAJ 69(3) | 5 | 5 | 4 | abstract only | Relabelling into factors adds no return by itself |
| Bender, Briand, Nielsen, Stefek (2010), "Portfolio of risk premia: a new approach to diversification", JPM 36(2) | 4 | 5 | 4 | abstract only | Equal-weighted 11 premia against 60/40 (MSCI) |
| Asness, Chandra, Ilmanen, Israel (2017), "Contrarian factor timing is deceptively difficult", JPM 43(5) | 4 | 5 | 4 | abstract only | Value timing is a hidden value bet; weak inside a multi-style book |
| Klein & Chow (2013), "Orthogonalized factors and systematic risk decomposition", QREF 53(2) | 3 | 5 | 5 | abstract; property via Cao & Chen (NUS RMI 2022) | Symmetric orthogonalisation, closest uncorrelated version of each factor |
| MSCI Multi-Asset Class Factor Model (factsheet) | 4 | 4 | 3 | verified (factsheet) | Tiered factor groups; orthogonalisation not described |
| Isichenko, *Quantitative Portfolio Management* (2021), ch. 3 "Forecast combining" | 4 | 4 | 3 | table of contents only (O'Reilly) | Sections on mean-variance combination of forecasts, combining features vs forecasts, alpha pool management |

## Listed, not read deeply (a score below 3)

| Source | C | R | A | Checked | Why not |
|---|---|---|---|---|---|
| Michaud (1998) resampled efficiency; Scherer (2002); Markowitz & Usmen (2003) | 3 | 2 | 2 | abstracts | Still needs expected returns; resampling averages the estimation error, it does not remove it |
| Black & Litterman (1992); He & Litterman (1999) | 4 | 2 | 2 | abstract + known text | Built around a market-cap equilibrium; our signals have no such prior, so the views would carry everything |
| Chaves, Hsu, Li & Shakernia (2011), "Risk parity portfolio vs. other asset allocation heuristic portfolios", JOI 20(1) | 4 | 3 | 3 | not verified | Scores 3 or more but the paper was not checked, so it is not counted as a deep read: risk parity close to equal weights |
| Clarke, de Silva & Thorley (2006, 2011), minimum variance | 4 | 2 | 2 | abstracts | Minimum variance piles into the lowest-vol sleeve; wrong tool for 5-10 premia |
| Haddad, Kozak, Santosh (2020), "Factor timing", RFS 33(5); Nguyen (2024); Neuhierl et al. (2023) | 5 | 3 | 2 | via replication | Needs dozens of anomaly portfolios; vanishes under recursive estimation (Nguyen) |
| Ang & Bekaert (2002 RFS; 2004 FAJ) | 4-5 | 3 | 2 | WP verified / abstract | One 15-year out-of-sample window, no costs, edge from the last five years |
| Arnott, Beck, Kalesnik, West (2016), Research Affiliates | 3 | 3 | 2 | not verified | No costs, no out-of-sample split |
| Cover (1991), "Universal portfolios"; Helmbold et al. (1998), exponentiated gradient; Li & Hoi (2014) survey | 4-5 | 2 | 1-2 | verified / abstract | Guarantees against the best fixed mix in hindsight; no net-of-cost evidence |
| Joubert (2022) and Meyer, Barziy, Joubert (2023), meta-labeling, JFDS | 2 | 3 | 3 | not verified | No peer-reviewed evidence of better strategy allocation after costs |
| Liu, Tang, Zhou (2019), JPM | 3 | 4 | 3 | not verified (snippet) | Look-ahead in Moreira-Muir's constant; not read |
| Page & Taborsky (2011), JPM | 3 | 4 | 3 | not verified | Factor correlations more stable than asset-class ones; not read |
| Greenberg, Babu, Ang (2016), "Factors to assets", JPM | 4 | 5 | 4 | not verified (citations only) | Read next if we map factor targets to ETFs |
| Meucci, Santangelo, Deguest (2015), "Risk budgeting and diversification based on optimised uncorrelated factors", Risk | 4 | 4 | 4 | abstract only (paywalled) | Minimum-torsion bets; read if we need an effective-number-of-bets diagnostic |
| Paleologo, *Advanced Portfolio Management* (2021) | 4 | 2 | 3 | table of contents only | Written for fundamental stock pickers (factor risk, stop-loss policy) |
| Roncalli, *Introduction to Risk Parity and Budgeting* (2013) | 5 | 4 | 3 | table of contents only | The reference for risk budgeting algebra; our ERC code already cites its solver (Griveau-Billion, Richard, Roncalli 2013) |
| Multi-manager "pod" allocation (press, forums) | 1 | 3 | 2 | not verified | Capital cut at about 5% drawdown and pods shut at 7.5-10% are folklore; no firm or academic source |

Not checked at all (named in the assignment, no copy reached): Qian, Hua & Sorensen, *Quantitative Equity Portfolio
Management* (2007); Paleologo, *The Elements of Quantitative Investing* (2025); Carver, *Advanced Futures Trading
Strategies* (2023); Meucci, *Risk and Asset Allocation* (2005); Kritzman's books; Ilmanen, *Investing Amid Low
Expected Returns* (2022). The owner's folder has Chincarini & Kim's *Quantitative Equity Portfolio Management* (2nd
ed.), not Qian, Hua & Sorensen.
