# Recorded strategies on the owner's two scales (G109)

*2026-12-12 · researcher afml-etf-meta · a re-read of recorded runs: no model re-run, no new parameter, no trial · data to 2025-09-30*

## Conclusion

At the owner's 10% max-drawdown line, no recorded strategy beats a plain 60/40 held over the same days.
- The best, the base book `rp_trend_book_v1`, earns +1.8% a year over cash, against +1.9% for the 60/40. It needs leverage to get there (k 1.44).
- Sector rotation has the best Sharpe of the strategies (0.74), but at the line it earns +3.1% against the 60/40's +3.8%.
- Every G55 machine-learning gate loses money over cash, and so does the weekly reversal book.

## Key evidence (same days, each stream scaled to a 10% max drawdown, excess return a year over cash)

| Stream | It | 60/40 | SPY |
|---|---|---|---|
| base book rp_trend_book_v1 (run d8cba4eb) | +1.8% (k 1.44, leverage) | +1.9% | +1.7% |
| sector_rotation_v1 (run 0f63c0e1) | +3.1% (k 0.26) | +3.8% | +3.7% |
| vol_conditioned_reversal_v1 (run 20d2ae78) | −0.8% (k 0.52) | +2.1% | +1.7% |
| G55 primary, tsmom at full size | +0.1% (k 0.18) | +2.4% | +1.9% |
| G55 model gates (8 streams) | −0.4% to −1.0% | +2.4% | +1.9% |

How to read k:
- k is how much of the stream you hold; the rest sits in cash.
- k 0.30 for the 60/40 (2002–2025) means holding 30% of it. That is what keeps its 2008 fall inside 10%, and it then earns +2.1% a year over cash.
- k above 1 is leverage. The base book at k 1.44 means gross up to about 2.2. That is past the usual 2x margin on ETFs, so it would need futures or portfolio margin (not checked).

## What we learned

- A 10% max-drawdown line is set by one or two episodes (2008, March 2020). Anything with equity beta is cut to a fifth or a third of its size (SPY k 0.17, 60/40 k 0.30). After that cut, a 60/40 still earns about 2% a year over cash.
- The base book is the only stream that is not equity beta (SPY beta 0.02 against the 60/40's 0.54), and it matches the 60/40 at the line. It does not beat it: its own worst leg at 10% volatility is −25.9%.
- The machine-learning gates of G55 do not help. Every gate is below the ungated primary at both scales. The primary itself earns about cash (Sharpe 0.04).
- Not to try again: comparing books on Sharpe alone. Sector rotation's 0.74 beats the 60/40's 0.66 over the full window, yet it earns less at the drawdown line on the same days, because its drawdown is deeper for its volatility.

## Other patterns seen in the data (observed, not tested)

- The base book runs at about 2.5% volatility, although its manifest targets 10% (k 4.03 to reach 10%). Its gross cap (1.5) binds; the gross-1.0 variant runs at about 1.8% (k 5.63).
- In the figure, the base book's deepest fall at 10% volatility is the March 2020 crash: a fast crash that a monthly trend gate meets late.
- Sector rotation's SPY beta is 0.91: it is mostly the market.

## What next

- Details if the lead asks:
  - the worst three crash legs per stream;
  - the IDEA-086 condition test once PR 275 merges (its saved returns are on its branch);
  - every stream over one common window.
- Not here:
  - G52, G59 and G63 saved no daily strategy returns (their folders hold model fits, calendars and event files). Putting them on these scales would need a re-run, which this re-read does not do.

## What each stream is

- **Base book `rp_trend_book_v1`.**
  - Construction: five sleeves (equity SPY IWM EFA EEM EWJ; rates SHY IEF TLT; inflation TIP; credit LQD HYG EMB; commodities GLD SLV USO CPER DBA GSG).
    - Within a sleeve, weights are proportional to $1/\sigma_{63}$.
    - Across sleeves, risk parity on a 252-day Ledoit-Wolf covariance.
    - Each ETF is scaled by a trend gate (EWMAC 8–64 days and breakouts 20–320 days).
    - Aimed at 10% volatility with gross up to 1.5 (the declared variant: 1.0), at most 25% per ETF, drawdown tiers, monthly rebalance.
  - Intuition: equal risk across five premia, cutting whatever has fallen for months. In a fast crash the monthly gate is late.
- **`sector_rotation_v1`.**
  - Construction: US sector ETFs, monthly. Weights tilt (scale 0.6) toward 6-month momentum that skips the last month, 3-month relative strength and a 3-month macro read. At most 20% per sector; 5 bp cost.
  - Intuition: leading sectors keep leading for a while. In a crash it holds equities and falls with the market.
- **`vol_conditioned_reversal_v1`.**
  - Construction: US sector ETFs, weekly. Long the 5-day losers and short the 5-day winners in proportion to their z-scores; dollar-neutral, gross 1.0, at most 20% per name.
  - It trades only when VIX is above its trailing 60-day median.
  - Intuition: short-term overreaction reverses when liquidity is scarce. Here it lost money (Sharpe −0.30).
- **G55 primary and gates.**
  - The primary is time-series momentum on the core ETFs at full size: long or short each ETF by its own trend.
  - M1 is a classifier (logistic or gradient-boosted trees, HGB) that predicts whether a trade's return over cash (cash label) or over the asset's drift (drift label) first hits its upper or lower barrier. It keeps only the trades it favours.
  - M2 sizes the kept trades by the predicted probability.
  - Walk-forward out-of-sample, 2006–2021.
  - Intuition: skip the trades likely to fail. Here every gate did worse than the primary.
- **Baselines.** The 60/40 is 60% SPY and 40% IEF, total return, rebalanced each month end, no costs. SPY is total return. Cash is the 3-month T-bill (DTB3).

## Method, in plain words

- **Scaling.** A stream $r$ with cash $c$ becomes $c + k\,(r - c)$: you hold $k$ of the stream and the rest earns cash. This changes the size of the bet, not its Sharpe.
- **10% volatility.** $k$ makes the volatility of $r - c$ equal 10% a year. Example: the 60/40's excess return moves about 10.6% a year, so $k$ is 0.94.
- **10% max drawdown.** $k$ is found by bisection so that the scaled stream's worst peak-to-trough fall is exactly 10%. Example: the 60/40 needs $k$ 0.30.
- **Excess return a year.** The compound annual return of the scaled stream minus that of cash over the same days. Leverage loses a little to volatility drag; this measure includes that loss.
- **Calmar.** The scaled stream's compound annual return divided by its max drawdown.
- **Sharpe.** The mean daily return over cash divided by its standard deviation, times $\sqrt{252}$. It is the same at every $k$, so it is reported once.
- **SPY beta.** The slope of the stream's daily return on SPY's: 0.91 means it moves about 0.9% for each 1% move in SPY.
- **Labels.** Every stream is a re-read of a recorded run.
  - Pool runs: daily net returns as saved.
  - G55: the saved daily book return (column `__total`). Whether that column is after costs was not checked (未核实).
  - `vol_conditioned_reversal_v1` has no pool entry; this is its newest recorded run.

![The recorded streams and the baselines at 10% volatility, drawdowns under them; the dashed line marks the train end 2021-12-31](two_scales.png)

## Full table

Each stream over its own days. The last two columns hold the 60/40 and SPY over the same days, each scaled to a 10% max drawdown.

| Stream | Source | Days | Sharpe | SPY beta | 10% vol: k | excess/yr | max DD | Calmar | 10% max DD: k | excess/yr | same days, 10% max DD: 60/40 | SPY |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rp_trend_book_v1, gross up to 1.5 (current manifest) | run d8cba4eb (the pool's latest run), net | 2005-09-01 to 2025-03-25 | 0.52 | 0.02 | 4.03 | +4.9% | -25.9% | 0.25 | 1.44 (leverage) | +1.8% | +1.9% | +1.7% |
| rp_trend_book_v1, gross up to 1.0 (declared variant) | run cc1feaca (recorded run), net | 2005-09-01 to 2025-03-25 | 0.48 | 0.01 | 5.63 | +4.4% | -25.7% | 0.23 | 2.03 (leverage) | +1.7% | +1.9% | +1.7% |
| sector_rotation_v1 | run 0f63c0e1 (the pool's latest run), net | 2012-08-01 to 2025-09-30 | 0.74 | 0.91 | 0.63 | +7.2% | -23.1% | 0.38 | 0.26 | +3.1% | +3.8% | +3.7% |
| vol_conditioned_reversal_v1 | run 20d2ae78 (newest recorded run; no pool entry), net | 1999-05-03 to 2025-03-25 | -0.30 | 0.05 | 2.12 | -3.5% | -46.8% | -0.03 | 0.52 | -0.8% | +2.1% | +1.7% |
| G55 primary: tsmom at full size | G55 daily file (l_cash), book return | 2006-01-04 to 2021-12-31 | 0.04 | -0.26 | 0.69 | -0.1% | -35.7% | 0.03 | 0.18 | +0.1% | +2.4% | +1.9% |
| G55 cash label: M1 logistic | G55 daily file (l_cash), book return | 2006-01-04 to 2021-12-31 | -0.43 | 0.22 | 1.01 | -4.8% | -69.0% | -0.05 | 0.15 | -0.7% | +2.4% | +1.9% |
| G55 cash label: M1+M2 logistic | G55 daily file (l_cash), book return | 2006-01-04 to 2021-12-31 | -0.17 | 0.04 | 5.35 | -2.2% | -53.6% | -0.02 | 1.14 (leverage) | -0.4% | +2.4% | +1.9% |
| G55 cash label: M1 HGB | G55 daily file (l_cash), book return | 2006-01-04 to 2021-12-31 | -0.26 | 0.17 | 1.01 | -3.0% | -50.2% | -0.04 | 0.23 | -0.6% | +2.4% | +1.9% |
| G55 cash label: M1+M2 HGB | G55 daily file (l_cash), book return | 2006-01-04 to 2021-12-31 | -0.20 | 0.08 | 3.05 | -2.5% | -44.7% | -0.03 | 0.76 | -0.5% | +2.4% | +1.9% |
| G55 drift label: M1 logistic | G55 daily file (l_drift), book return | 2006-01-04 to 2021-12-31 | -0.52 | 0.12 | 1.00 | -5.6% | -70.8% | -0.06 | 0.14 | -0.7% | +2.4% | +1.9% |
| G55 drift label: M1+M2 logistic | G55 daily file (l_drift), book return | 2006-01-04 to 2021-12-31 | -0.76 | 0.01 | 10.92 | -7.9% | -77.9% | -0.09 | 1.32 (leverage) | -0.9% | +2.4% | +1.9% |
| G55 drift label: M1 HGB | G55 daily file (l_drift), book return | 2006-01-04 to 2021-12-31 | -0.58 | 0.07 | 1.01 | -6.1% | -62.5% | -0.08 | 0.17 | -1.0% | +2.4% | +1.9% |
| G55 drift label: M1+M2 HGB | G55 daily file (l_drift), book return | 2006-01-04 to 2021-12-31 | -0.42 | 0.06 | 3.18 | -4.6% | -53.2% | -0.07 | 0.72 | -1.0% | +2.4% | +1.9% |
| 60/40 (baseline) | baseline, no costs | 2002-08-02 to 2025-09-30 | 0.66 | 0.54 | 0.94 | +6.4% | -30.8% | 0.26 | 0.30 | +2.1% | — | — |
| SPY (baseline) | baseline, no costs | 2002-07-31 to 2025-09-30 | 0.56 | 1.00 | 0.53 | +5.3% | -32.1% | 0.22 | 0.17 | +1.8% | — | — |
