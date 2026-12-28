# EDA — IDEA-096 the base book split into independent signals, and whether they rebuild it (training years only)

> Which day: `high_vol` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- 2026-12-16: created by researcher session spare-4 (lead goal G141). Plan: eda_plan.md, committed and pushed first
(405a6601). Owner page in Chinese: 2026-12-16_IDEA-096_独立信号能否重建底仓_数据探索.html. Nothing after 2021-12-31 was read. -->

*Decomposition only: no allocator, no weights fitted to returns, no trial, no ledger row. Sandbox under DX136; every run is in
[sandbox_log.jsonl](sandbox_log.jsonl). Numbers below are from `results/decomposition.json` (signals.py) and
`results/diagnosis.json` (diagnose.py, post hoc).*

| what | kind | made on | data to |
|---|---|---|---|
| ten signals, planned rebuild, regressions, PCA (`signals.py`) | new run, training years, sandbox | 2026-12-16 | 2021-12-31 |
| diagnosis ladders, trend split, supported rebuild (`diagnose.py`) | new run, training years, **post hoc** | 2026-12-16 | 2021-12-31 |
| recorded book `rp_trend_book_v1` daily returns | re-read of saved returns (G134 bench, equal to run d8cba4eb within 1e-7) | 2026-12-14 | 2021-12-31 |
| candidate (G137) daily returns | re-read of saved returns (`candidate.csv.gz`) | 2026-12-15 | 2021-12-31 |

## 1. Conclusion

The book holds about **five to six independent bets**. Of the ten signals, five principal components explain 80% of the
variance and six explain 90%; the entropy of the eigenvalues gives 6.5 effective bets out of 10 (participation ratio 4.9). The
six premia alone need three components for 80% (4.5 effective bets out of 6): TERM and TIPS correlate at 0.70.

The ten signals are those of both books together: neither book times volatility and only the candidate has STRESS. The
recorded book itself acts through the six premia and TREND (its drawdown tiers never fired): 4.4 effective bets, 5.3
with TREND as timing only. (Added 2026-12-27: "five to six" is the figure for the ten signals, not for that book.)

The pre-registered reconstruction test **fails for both books** (daily R² 0.21 for the recorded book, −0.82 for the candidate,
line 0.90). The cause is the plan's mapping, not the signals. The plan put VOLT (volatility timing) into both books at full
weight, but neither book times volatility: the recorded book's 1.5x gross limit binds, and the candidate multiplies by a
constant. Without VOLT, **the six premia plus the trend cut at the book's own average sleeve sizes rebuild the recorded book at
R² 0.903** (monthly 0.901). The residual is −0.13% a year, 9% of the book's 1.51%. This reading is post hoc.

The candidate is rebuilt at R² 0.978 before its limits, once STRESS acts on credit **after** the trend score: on alarm days the
book still held only 29% of its credit. The 25% per-ETF and 1.5x gross limits, applied after the score, take R² to 0.68. With them the
book earns 2.85% a year less than the rebuild. That is the whole residual and not the price of the limits: counted from the step
with the 40% stock-risk cap, the per-ETF limit, the gross limit and the tiers take 1.17% (5.55% to 4.38%); the other 1.68% is
there before them, mostly the 1.5% a year above cash that the book pays on borrowed money (1.93 times the capital on average, so
about 1.4%) and the rebuild does not. (Corrected 2026-12-27: the text gave the whole residual to the limits.)

## 2. Key evidence

| number | value | compared with |
|---|---|---|
| components for 80% / 90% of the ten signals' variance | 5 / 6 | 10 if independent; 3 / 4 for the six premia alone |
| effective number of bets (exp entropy of eigenvalues) | 6.48 | 10 if independent; 7.31 with TREND written as timing only |
| recorded book, planned structural rebuild, daily R² | 0.21 | line 0.90 → **FAIL** |
| recorded book, premia + trend cut at average notional (post hoc) | 0.903, residual −0.13%/yr | line 0.90 and 25% of the mean (9%) |
| candidate, planned rebuild / before limits / with limits | −0.82 / 0.978 / 0.678 | line 0.90 → **FAIL** |
| free regression on the ten signals, R² | recorded 0.895, candidate 0.779 | the same story without structure |
| TREND's timing part (the cut minus holding the average score) | Sharpe −0.09; 2008 +2.3%, 2020-03 +1.0% | static part −2% to −4% a year per premium |

## 3. Method

1. The recorded book and the candidate were read line by line in the code (`allocator_book.py`, `allocator.py`, the manifest,
   G137's `books.py`); the corrections to the lead's description are in section 10.
2. **Return sources** (six, they add): each sleeve held by the book's own rule, 1/σ(63) weights summing to 1, month-end
   decision, next-open fill, the bench's costs (IBKR Tiered on $100,000 + 5 bp a side). Excess over cash, times a constant
   $c_s$ to 10% volatility over the training years (a unit; leverage pays no extra spread, plan section 3).
3. **Risk overlays** (four, they multiply), each the return of "with the action" minus "without", acting on its 10%-volatility
   premium: TREND $=-c_s\sum_i u_{s,i}(1-g_i)r_i$ per sleeve, mean of six; STRESS on the bench's `deep` alarm (280 sessions);
   VOLT $=c_s\sum_i u_{s,i}(m_{s,t}-1)r_i$, $m$ = 1/σ(252) over its training mean, mean of six; DD = the book's tiers on the
   gated premia bundle at 10% volatility (constant 3.88, gross 2.36).
4. Window 2006-08-01 to 2021-12-31 (3,876 sessions), from the first day all six premia have returns.
5. Correlations (whole period, `high_vol` 709 days and `equity_drawdown` 611 days against the rest), PCA on the correlation
   matrix, pairs above 0.5, structural rebuild (plan 4.5a), OLS on the ten signals (4.5b), PCA regression (4.5c).

Correction before any page: the first run charged VOLT's leverage the 1.5% borrowing spread, which plan section 3 excludes.
VOLT now pays cash only. Both runs are in the log, and the verdict is FAIL in both (recorded R² 0.215 and 0.213).

## 4. The ten signals (training years, 10% volatility for premia, action units for overlays)

| signal | a year | vol | Sharpe | max DD | skew (m) | worst month | β SPY | 2008 | 2008-09..11 | 2020-03 |
|---|---|---|---|---|---|---|---|---|---|---|
| EQ equity premium | 3.6% | 10% | 0.36 | −31.2% | −0.71 | −8.7% | 0.48 | −18.1% | −15.7% | −6.3% |
| TERM term premium | 7.2% | 10% | 0.72 | −17.6% | 1.30 | −7.7% | −0.22 | +41.9% | +18.8% | +7.3% |
| TIPS real-rate duration | 5.9% | 10% | 0.59 | −23.2% | −0.39 | −13.0% | −0.09 | −2.8% | −17.6% | −3.2% |
| CREDIT credit premium | 6.3% | 10% | 0.63 | −36.4% | 0.11 | −16.7% | 0.24 | −8.8% | −23.2% | −13.7% |
| COMMOD commodity futures | −2.0% | 10% | −0.20 | −57.6% | −0.91 | −13.2% | 0.23 | −20.2% | −24.2% | −11.8% |
| GOLD precious metals | 3.4% | 10% | 0.34 | −29.5% | 0.01 | −8.2% | 0.07 | −2.0% | −3.9% | −2.6% |
| TREND trend cut | −2.4% | 4.3% | −0.56 | −39.3% | 1.99 | −6.5% | −0.11 | +4.2% | +12.3% | +4.3% |
| STRESS credit→IEF switch | 3.4% | 9.3% | 0.37 | −20.7% | 6.43 | −4.6% | −0.21 | +47.8% | +37.5% | +15.1% |
| VOLT volatility timing | −1.5% | 2.1% | −0.71 | −24.4% | −0.41 | −4.7% | −0.02 | −1.9% | +3.6% | −2.1% |
| DD drawdown rule | −0.8% | 2.2% | −0.39 | −14.4% | −3.08 | −3.7% | 0.00 | −3.3% | −1.5% | −3.0% |

Against the literature (plan section 2): signs as expected for EQ, TERM, TIPS, CREDIT, COMMOD (≤ 0) and GOLD. TERM sits at the
top of its range (the falling-yield tailwind). TREND as written is negative because it includes holding less of every premium.
VOLT is negative, where Moreira and Muir report positive. DD is slightly negative, as Kaminski and Lo predict without momentum.

## 5. Correlations, PCA and pairs

- Pairs above 0.5: TERM–TIPS 0.70 (the same real-duration bet: merge, or keep TIP orthogonalised on TERM, Sharpe 0.12);
  CREDIT–STRESS −0.61 (mechanical: STRESS sells credit); TREND with EQ −0.58, CREDIT −0.69, COMMOD −0.61, GOLD −0.56
  (mechanical: the cut is a short of the premia). Nothing is dropped for its returns.
- On VIX-above-25 days the correlation of TERM with CREDIT falls by 0.44 and with COMMOD by 0.25. EQ with COMMOD rises by 0.24.
  In stress the book leans harder on Treasuries for its diversification.
- PC1 (34%) is "holding risk" (all premia) against "insurance" (TREND, STRESS). PC2 (23%) is the rates axis (TERM, TIPS against
  EQ, COMMOD). PC3 (12%) is real assets (GOLD, COMMOD, STRESS against CREDIT, VOLT). PC4 and PC5 are DD and VOLT.
- As planned, the recorded book reaches R² 0.5 only at the ninth component and 0.895 at the tenth (1% of the variance),
  where TREND loads 0.82 with every premium positive. A book of gated premia written as "premium + its cut" is the small
  difference of two large opposite streams. With TREND as timing only (post hoc), the book is half explained by two
  components.

## 6. Reconstruction test: results

| book | rebuild | daily R² | monthly R² | tracking error | residual mean | verdict |
|---|---|---|---|---|---|---|
| recorded | planned (plan 4.5a) | 0.213 | −0.979 | 2.25% | +1.64% (book 1.51%) | **FAIL** |
| candidate | planned | −0.822 | −1.105 | 9.00% | +2.97% (book 4.38%) | **FAIL** |
| recorded | post hoc: premia + trend cut | 0.903 | 0.901 | 0.79% | −0.13% (9%) | would meet the line; not a verdict |
| candidate | post hoc: + STRESS on scored credit | 0.678 | 0.716 | — | −2.85% (65%) | below the line: the rebuild has no limits |

Statistical (4.5b): R² 0.895 (recorded) and 0.779 (candidate), with or without a constant; constants −0.1% a year (t −0.4)
and −0.2% (t −0.2). Residual Sharpe −0.11 and −0.05.

Attribution of the post hoc rebuild, a year: recorded 1.51% = EQ 0.97 + TERM 0.76 + TIPS 0.92 + CREDIT 1.20 + COMMOD −0.30 +
GOLD 0.38 + TREND −2.28 − residual 0.13. Candidate 4.38% = EQ 5.04 + TERM 2.79 + TIPS 3.36 + CREDIT 4.42 + COMMOD −1.04 + GOLD
1.39 + TREND −9.40 + STRESS 0.67 − residual 2.85.

## 7. Failure review

### Where it failed

At the structural link, by the first number of plan section 5. Daily R² was 0.21 and −0.82 against 0.90, and the residual
mean was larger than the recorded book's own mean.

### Why, in the data

- **VOLT is not in either book.** Adding it to the post hoc rebuild drops the recorded R² from 0.903 to 0.222. The recorded
  book's total notional before the score stays between 0.94 and 1.41 (gross binds); its sleeve sizes move with relative risk,
  not with absolute volatility.
- **STRESS multiplies the trend score.** On alarm days the candidate held 29% of its credit; STRESS on all credit lowers the
  no-limit R² from 0.978 to 0.67.
- **The candidate's limits come after the score.** Ladder R²: no limit 0.978; + stock risk ≤ 40% 0.962; + 25% per ETF 0.812;
  + 1.5x gross 0.728; + tiers 0.678. Without limits SHY was above 25% on 75% of days and TIP on 62%.
- **The plumbing holds.** The recorded book's own targets through the engine match its saved returns at R² 0.987 (cash in
  BIL against the cash rate, fills).

### What to add

1. **Write the modules in an orthogonal form** (prior: high that it passes the same 0.90 line on the recorded book; it
   reached 0.903 post hoc). Premia held at their average trend score. TREND as timing only. STRESS acting on scored credit.
   TERM and TIPS merged or TIPS orthogonalised. DD as a book-level rule on the combined NAV. VOLT a separate candidate
   module, at weight zero for both books. Data: none new.
2. **Treat the limits as the allocator's constraints, not signals** (they take the candidate's R² from 0.96 to 0.68). The allocator of G140
   must carry the 25% per-ETF and 1.5x gross limits explicitly. Rough prior: R² near 0.98 when the rebuild applies them to
   rebuilt weights.
3. **Trend timing as its own question**: in training it is about zero (Sharpe −0.09), positive only on commodities (0.38).
   This is too few independent crises to tell insurance value from luck. Its value is in 2008 (+2.3%) and 2020-03 (+1.0%) at
   ~2% a year of foregone premia.

Predictive looks: 0 (no P7 look was run: this study decomposes a recorded book on training years and predicts nothing; the
signal ledger has no row for IDEA-096).

## 8. Conclusion

Recommendation: narrow
Reason: The book's idea is expressible as six premia and three rules, and on the recorded book the premia with the trend cut at its own sleeve sizes rebuild 90% of its daily variance; the pre-registered test failed because the plan put volatility timing in both books and wrote the stress switch as acting on all credit, and the candidate's limits after the score are constraints that the rebuild must carry. The next step is the same test, training years only, with the modules in the orthogonal form of section 7 and the limits as constraints, before G140's allocator is designed.
Concluded: 2026-12-16
Lead decision: narrow (lead, 2026-12-22), as recommended; overtaken by the modular-book EDA (`../2026-12-16_eda_modular-book/eda.md`), which carries the card's decision.

2026-12-16 (lead): the EDA gate for IDEA-096 is not waived; it moves to the next step, whose R0 + ladder plan, written before any data, carries the economic chain (who, pressure, trace, returns) and the card's five failure conditions.
