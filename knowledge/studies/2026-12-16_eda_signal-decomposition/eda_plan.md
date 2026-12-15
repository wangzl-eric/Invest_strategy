# G141 plan: the base book split into independent signals (training years only)

<!-- 2026-12-16: created by researcher session spare-4 for the research lead's goal G141. Committed and pushed BEFORE any
data run of this study. Nothing after 2021-12-31 is read; 2022 to 2025-09 is not opened at all in this step. -->

*Decomposition only. No allocator, no weights fitted to returns, no trial, no ledger row. Sandbox under DX136: every run is a
line in [sandbox_log.jsonl](sandbox_log.jsonl).*

## 0. What the owner asked (speech transcripts, unchecked, relayed by the lead on 2026-12-16 about 00:50 and 00:55)

- "把目前已有的这个策略能拆分成独立的信号，能有这个明确的经济学意义的信号。"
- "我觉得我们应该把这个模型模块化，变成一个一个的，尽量能够比较独立的、垂直的，在这个向量空间里边儿尽量垂直的信号。然后呢，我们需要有一个优化器去决定什么时候听什么样的信号。"
- "我们还是依旧用样本内的数据去做拟合。"
- "最终我们的目标就是能让各自信号尽量垂直，并且有明确的经济学意义。并且在优化器 filter 一遍之后，最后产出的这个信号，或者是这个 return 能够高度拟合我们目前的底仓和候选收益曲线。这样我们就有一个明确的 principal component analysis。以后我们就可以沿用这个框架…其实无外乎就是我们这个 idea 还是这个 idea，但是我们用一种更系统化的方法去表达。"

This step: the signals, their common form, their train statistics, and the test that they rebuild the two books. The
allocator ("优化器") comes after this step and after G140's literature review.

## 1. The two books, as the code builds them (checked line by line on origin/main 490aef09)

**Recorded base book** `rp_trend_book_v1` (manifest `alpha_research/research/pool/rp_trend_book_v1/manifest.yaml`, runner
`alpha_research/backtests/runners/allocator_book.py`, allocator `alpha_research/portfolio/allocator.py`; train returns =
column `trend` of `2026-12-13_train_bench/results/daily.csv.gz`, equal to recorded run d8cba4eb within 1e-7):

1. 18 ETFs in five sleeves: equity SPY IWM EFA EEM EWJ; rates SHY IEF TLT; inflation TIP; credit LQD HYG EMB; commodity
   GLD SLV USO CPER DBA GSG. Cash SGOV once it trades, BIL before.
2. Inside a sleeve: weight ∝ 1/σ over 63 sessions, summing to 1.
3. Across sleeves: equal risk contribution (ERC) on a 252-session Ledoit-Wolf covariance of the sleeves' unit returns; each
   sleeve's share capped at 40% (with five equal budgets of 20% the cap never binds).
4. Book scale $k_t=\min(0.10/\hat\sigma_t,\ 1.5/\text{gross}_t)$ on the 252-session Ledoit-Wolf covariance of the ETFs, then
   at most 25% per ETF.
5. Trend score per ETF, $g_{i,t}=\mathrm{clip}(\overline{z}_{i,t},0,2)/2\in[0,1]$, the mean of the vol-normalised EWMAC
   (8, 16, 32, 64) and breakout (20 to 320) forecasts; multiplies each weight **after** steps 4's scale and cap, and what it cuts
   goes to cash (not levered back up).
6. Drawdown tiers on the book's own NAV, checked every close: half at -10%, flat at -20%; back to full above -5%; out 21
   sessions when flat, then half with 21 sessions of probation.
7. Month-end targets, filled at the next open, held at constant weights until the next target. IBKR Tiered on $100,000 and
   5 bp a side; borrowing at cash + 1.5% a year.

**Candidate** (G137, `2026-12-15_eda_best-book/candidate.md`, key `10|fixed|all|on`): the recorded rest (rates, inflation,
credit, commodity) from the same allocator, stocks as their own leg ($0.2427\times$ 1/σ weights, held to 40% of the risk
before the score), the trend score on all 18, then times a constant $K=3.66$, then the 25% and 1.5x caps **after** the
score, the VIX line, and the drawdown tiers.

**Where the lead's description differs from the code** (the lead asked to be corrected):

| Lead's line | The code |
|---|---|
| "book-level volatility target" | Recorded: $k_t$ above, and the 1.5x gross limit binds, so it is in practice a gross target; after the score cut it runs at 2.6% volatility. Candidate: **no** time-varying book target; a constant $K$ on the allocator's targets (the rest keeps the allocator's own $k_t$ inside it) |
| "caps … measured after the trend score" | True for the candidate only. The recorded book caps **before** the score |
| "a VIX/VIX3M ≥ 1.10 switch from credit into IEF for 20 days" | Candidate only; the recorded book has no VIX line. Exact rule: an alarm is a close with VIX/VIX3M ≥ 1 (alarms 21 sessions apart); the switch fires at the first close ≥ 1.10 within ten sessions of it and lasts 20 sessions; IEF is bought at the 63-session volatility of the credit sold; only from 2008-06-06 |
| "month-end rebalance with a 25% band" | The training runs have **no** band: month-end targets are held at constant weights. The 25% band is screen rule set 3 and the native replay; in G137 it appears only in the weekly sizing variants |
| "net of the measured per-ETF costs the bench uses" | The bench uses the review's flat model (IBKR Tiered + 5 bp a side), not the per-ETF table of rule set 3. This study uses the bench's model so that the rebuild is like for like |
| "trend score multiplying each ETF (cut when it trends down)" | Right, and it is partial: a weak up-trend also cuts (score between 0 and 1) |

## 2. The candidate signals (written before any data run)

Two kinds, because they combine differently:
- **Return sources** hold a risk premium long. They add.
- **Risk overlays** act on positions that another signal holds (cut, switch, scale). Each is the return the action adds to
  what it acts on. They multiply into the book, and their stream only means something next to what they act on.

Common pieces: $u_{s,t}$ = the sleeve's 1/σ(63) weights at month-end $t$ (the book's own step 2); targets filled at the next
open; the bench's costs and cash; excess return over cash $e_t$.

### Return sources

| id | Signal | Construction | What it earns (thesis) | Fails when (proxy in `regimes.py`) | Literature: sign and size |
|---|---|---|---|---|---|
| EQ | 股票风险溢价 equity premium | $u$ over SPY IWM EFA EEM EWJ | Risk premium: holders bear losses in recessions and crashes, when marginal utility is high; investors who cannot sit through them pay the holder | Bear markets (`equity_bear`); stock-bond correlation positive does not hurt EQ itself | +; excess about 5 to 7% a year on stock indices, Sharpe 0.3 to 0.4 over a century (Dimson, Marsh, Staunton). Train: three of five funds are non-US, weaker: expect Sharpe 0.2 to 0.4 |
| TERM | 期限溢价 term premium | $u$ over SHY IEF TLT | Risk premium: holding duration bears inflation and rate-rise risk; in 2005-2021 also the hedge value of bonds in equity crashes | Rates rising (`rates_rising`); inflation shocks (`high_inflation`); stocks and bonds falling together (`stock_bond_corr_positive`) | +; intermediate Treasuries Sharpe 0.3 to 0.5 since 1980, helped by forty years of falling yields; ACM term premium near zero after 2011. Expect 0.4 to 0.7 in train (falling-yield tailwind) |
| TIPS | 实际利率 / 通胀挂钩 real-rate duration | TIP alone | Risk premium on real duration plus an inflation hedge: pays when real yields fall or breakevens rise | Real yields rising (`rates_rising`); deflation scares (2008: TIP fell with breakevens) | +; Sharpe 0.3 to 0.5 in 2005-2021. **Expected to correlate with TERM above 0.5: the plan's first merge question** |
| CREDIT | 信用溢价 credit premium | $u$ over LQD HYG EMB | Risk premium: default and liquidity risk that bites in recessions; banks and insurers with capital limits sell at the worst time | Credit breaks (`equity_bear`, `high_vol`); not measurable: a credit event without an equity signal first | +; credit excess over duration-matched Treasuries Sharpe 0.2 to 0.3 (Asvanunt and Richardson 2017). Held outright here, so it carries TERM and EQ exposure too: correlation with both expected |
| COMMOD | 商品期货溢价（原油、铜、农产品、综合商品） commodity futures premium | $u$ over USO CPER DBA GSG | Risk premium for bearing commodity price risk (hedging pressure, Keynes) and an inflation hedge; earned mostly through roll yield | Contango and supply gluts (not in `regimes.py`; proxy: none); `dollar_rally` | +, weak: long-only indices Sharpe 0.1 to 0.3 over decades (Gorton and Rouwenhorst 2006; Erb and Harvey 2006), negative over 2008-2020. Expect ≤ 0 in train |
| GOLD | 贵金属（黄金、白银） precious metals | $u$ over GLD SLV | Not a cash-flow premium: a hedge asset that pays when real rates fall, the dollar weakens or the system is in doubt; its holder accepts no yield for that | Real rates rising (`rates_rising`); `dollar_rally` | 0 to + as a premium; train 2005-2021 had gold from 430 to 1,800 dollars: expect Sharpe 0.3 to 0.5, called luck of the window, not a premium |

Gold and silver are split from the other commodities because their thesis differs (a hedge, not a hedging-pressure premium)
and because the owner could not find metals on a chart that said only 商品 (2026-12-16).

### Risk overlays

| id | Signal | Construction | What it earns | Fails when | Literature |
|---|---|---|---|---|---|
| TREND | 趋势（跌势时减仓） trend cut | Per sleeve: return of $u_s\,g$ minus return of $u_s$, i.e. $-\sum_i u_{s,i}(1-g_i)r_i$ net of its own extra trades; TREND = mean over the six sleeves, each acting on its sleeve at 10% volatility | Insurance from time-series momentum: slow-moving capital and under-reaction make losses persist; the cut sells what has been falling and gives up part of the rebound | Sharp V-shaped rebounds (`bear_rebound`); fast one-day crashes before the score moves (`vol_spike` out of `low_vol`) | The long-short version earns Sharpe 0.7 to 1.0 on 58 futures (Moskowitz, Ooi, Pedersen 2012; Hurst, Ooi, Pedersen 2017). Ours is only the cut half on 18 ETFs: expect a small mean (Sharpe 0 to 0.4), positive skew, gains in 2008, losses in 2009 and 2020-04 |
| STRESS | 压力切换（信用换国债） stress switch | On the bench's `deep` alarm: return of the credit sleeve switched to IEF of the same 63-session volatility minus return of the credit sleeve held; acting on CREDIT at 10% volatility; zero outside alarms | Flight to quality: when the VIX curve inverts deeply, credit and Treasuries move apart for weeks; the rule sells the asset that forced sellers dump and holds the one they buy | Credit breaks without the VIX curve turning first (not measurable); false alarms that reverse within days | Sparse: a few alarms from 2008-06. On the recorded book the line added 1.3% a year from 2011, 0.4% without 2020 (G137). Expect + but few independent events |
| VOLT | 波动率择时 volatility timing | Per sleeve: return of $u_s\,m_{s,t}$ minus return of $u_s$, $m_{s,t}=(1/\hat\sigma_{s,t})$ divided by its training-period mean, $\hat\sigma$ the sleeve's 252-session volatility up to $t$ (the book's covariance window); VOLT = mean over six sleeves, each acting at 10% | Volatility clusters but expected returns do not rise as fast, so holding less when volatility is high raises the return per unit of risk | Volatility spikes that reverse fast (`vol_spike`): the book cuts after the fall and misses the rebound | Moreira and Muir 2017: + for equities (1/σ² sizing); Cederburg et al. 2020: not reliable out of sample. With 1/σ sizing the effect is smaller: expect Sharpe near 0, lower drawdowns |
| DD | 回撤规则（-10% 减半，-20% 清仓） drawdown rule | The book's tier rules applied to the equal-weight bundle of the six premia with the trend cut, scaled to 10% volatility; DD = return with the tiers minus without | Stop-loss pays only if losses persist (Kaminski and Lo 2014); also caps the owner's 10% line | Bounces right after the cut (`bear_rebound`); whipsaw costs | Expect a mean near 0 or below, a shorter left tail |

**Not signals** (stated so the residual can be named): ERC across sleeves and the 1/σ weights inside a sleeve are how the
premia are held (the allocator's job, not a bet); the 25% per-ETF cap, the 1.5x gross cap and the candidate's 40% stock-risk
limit are constraints. Their effect stays in the residual of section 4 and is named there.

## 3. The common form

- Every return source: excess return over cash, net of the bench's costs, at unit notional (weights sum to 1, no
  borrowing), times the constant $c_s$ that gives 10% volatility a year over the training years:
  $S_{s,t}=c_s\,e_{s,t}$. $c_s$ uses the training years' standard deviation; it is a unit, not a fit, and changes no
  Sharpe ratio, correlation or principal component. Leverage above 1 is stated (no extra borrowing cost is charged on it).
- Every overlay is given in two units: its **action unit** (as above: acting on 10%-volatility premia; this is how it adds
  to a book), and a 10%-volatility version for the correlation matrix and the PCA. Its own volatility in action units is
  reported.
- Positions of every signal are saved (month-end targets).
- Window: the first close every return source has a return, to 2021-12-31. ETFs listed later join their sleeve when they
  have 63 returns (the sleeve's own 1/σ rule). Every frame passes the bench's `locked()` check.

## 4. What is read on training data (to 2021-12-31 only)

1. Each signal: return a year, volatility, Sharpe, max drawdown, Calmar, skew, worst month, beta to SPY and to 60/40; returns
   in 2008 (calendar year), 2008-09 to 2008-11, 2015-08, 2018-Q4 and 2020-03.
2. Correlation matrix of the ten signals, daily: whole period; stress days (`high_vol`, VIX above 25) against the rest;
   second split `equity_drawdown`.
3. PCA on the correlation matrix: variance per component, components for 80% and 90%, the loadings, a plain reading of each
   leading component. **Effective number of bets**, headline: $\exp(-\sum_k p_k\ln p_k)$ with $p_k=\lambda_k/\sum\lambda$
   (entropy of the eigenvalues); beside it the participation ratio $(\sum\lambda)^2/\sum\lambda^2$ and Meucci's number for
   the equal-risk mix of the signals.
4. Every pair above 0.5 in absolute daily correlation: is it the same economic bet? The later signal in the order of
   section 2 is regressed on the earlier one over the training years; its residual ("orthogonalised") is shown with its own
   Sharpe. A merge or an orthogonalisation is proposed; nothing is dropped for its returns.
5. **Reconstruction test** (added by the lead at 00:55 on the owner's words above) on both books, recorded and candidate:
   - (a) **Structural.** Each book is rebuilt from the signals with constants taken from the book's own rules, never from
     its returns: the weight on each premium = the book's average notional in that sleeve before the trend score (from its
     targets); the same constant on that sleeve's trend and volatility-timing pieces; STRESS on the candidate with the
     candidate's average credit notional; the drawdown tiers applied to the rebuilt book's own NAV (the rule itself, not a
     stream). Reported: R² on daily and on monthly excess returns, tracking error a year, correlation, growth curves of the
     book and its rebuild overlaid, a daily-difference panel.
   - (b) **Statistical.** Each book's daily excess returns regressed on the ten signals (no constant, and with one): R², the
     loadings, the residual's Sharpe and max drawdown, and what the residual is.
   - (c) **PCA view.** Each book regressed on the principal components: R² by component, plain reading.
   - **Attribution.** From (a): each signal's share of the book's mean excess return (constant × the signal's mean) and of
     its variance (constant × covariance with the book ÷ the book's variance), and what is left.

## 5. Pass line, fixed now: "the framework expresses the same idea"

For **each** book, on structural rebuild (a):
1. **R² ≥ 0.90 on daily excess returns.** Daily, because the signals hold the same ETFs as the book and the book's targets
   change only at month-ends, so a faithful rebuild moves with the book every day; monthly R² is also shown but has only
   about 196 points and hides day-level gaps. 0.90 means the tracking error is at most 32% of the book's volatility.
2. **The residual's mean is at most 25% of the book's mean excess return, in absolute value.** R² can be high while the
   return drifts apart; this line says the signals also explain the money.

If a book fails: say which link is missing (a signal not on the list, an interaction such as the gate acting on a
time-varying sleeve size, a cap or limit) with numbers from the residual, and propose the fix. **No signal is retuned to
raise R²**; the ten definitions above stay as written. Any extra cut of the data after the results is marked post hoc.

## 6. Guards

- Clock: the bench's `CLOCK` (2021-12-31) and `locked()` on every frame; 2022 onward is not loaded at all.
- Sandbox (DX136): one log line per run with what changed, what was read and the number. Not a trial; the card that follows
  carries `confirmation: holdout_only`.
- Owner page: Chinese, numbered figures and tables, provenance table, the stacked return figure of REPORT_STYLE (by hand:
  `knowledge.shared.book_chart` is not on main yet, PR #317), a Chinese label per ticker.
