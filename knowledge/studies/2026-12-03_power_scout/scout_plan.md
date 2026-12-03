<!-- 2026-12-03: created by researcher ml-signal-demo, plan G42 (RF-TEAM power scout, DX56 re-task). Committed before any run. -->
# Power scout (G42): where is there power? Plan, fixed before any run

Kind: study, non-trial. No real-data predictive look: no score is ever paired with a real forward return.
Real data, to 2021-12-31, only shapes the simulated worlds (start dates, vol, correlation, breadth).

## 1. Candidates (one line each, written before any run)

Where they come from. The pool's unvalidated alpha cards that no closed theme has ruled out are IDEA-058
(negative skew) and IDEA-061 (hedging pressure). Both are closed at triage in their written form. IDEA-061 needs
CFTC data and a 25-root futures chain, neither in the lake, so it is not scouted. The DX45 pilot lens (same-class
spread reversion) was run as G36 and is closed. The other four lenses are published effects re-cut for breadth
(the 114 lake ETFs instead of a theme pool) or for more bets (a shorter horizon).

| id | lens | universe | horizon | card or source |
|---|---|---|---|---|
| L1 | cross-sectional 12-1 momentum | 114 lake ETFs | 21 sessions, monthly | Asness, Moskowitz & Pedersen (2013) |
| L2 | cross-sectional 5-day reversal | 114 lake ETFs | 5 sessions, weekly | Lehmann (1990); Moskowitz & Grinblatt (1999) |
| L3 | negative skew, ranked within asset class | 104 core ETFs, 6 classes | 21 sessions, monthly | IDEA-058 |
| L4 | futures carry, cross-sectional | 12 CME roots | 21 sessions, monthly | IDEA-067 |
| L5 | futures time-series 12-1 momentum | 12 CME roots | 21 sessions, monthly | Moskowitz, Ooi & Pedersen (2012) |
| L6 | nearness to the 52-week high, cross-sectional | 114 lake ETFs | 21 sessions, monthly | IDEA-064 |

The 12 roots: CL, NG, GC, SI, HG, ZC, ZS, ZW, ES, NQ, RTY, ZN. Left out: SDA, ZQ and SR3 (short-rate and dividend
roots with no carry in the published sense). Returns come from `continuous_returns(continuous(root))`, the FUT-KI-5
workaround. CME history starts 2010-06.

## 2. Each candidate: thesis, plausible IC, pipeline, baseline

The plausible strength is a rank IC at the lens's horizon. "Twice" is run as well. Figures marked *as recalled*
are from memory of the paper and must be read from the paper before any spec. They set a strength for a
simulation here, nothing more.

**L1 · cross-sectional momentum, 114 ETFs**
- *Thesis:* investors under-react to slow news about whole markets and sectors, so last year's winners keep
  winning for a few months (a mispricing).
- *Plausible IC:* **0.020**. Asness, Moskowitz & Pedersen (2013) report a gross Sharpe of roughly 0.5–0.6 for
  country-index and asset-class momentum on about 18–40 names (*as recalled*). $IC \approx SR/\sqrt{12N}$ gives
  0.035–0.04, halved for the time since publication (McLean & Pontiff 2016).
- *Pipeline:* score = 252-session return skipping the last 21. Rank across live names on the last session of each
  21-session block; forward 21-session return; monthly rank IC series.
- *Baseline:* the equal-weight book of the same live names.

**L2 · cross-sectional 5-day reversal, 114 ETFs**
- *Thesis:* liquidity providers absorb a week's one-sided flow and are paid as prices revert (a risk premium for
  providing liquidity).
- *Plausible IC:* **0.010**, our estimate. Weekly reversal is a single-stock effect (Lehmann 1990). Industry
  portfolios show one-month momentum, not reversal (Moskowitz & Grinblatt 1999, *as recalled*). At ETF level
  little is left.
- *Pipeline:* score = minus the 5-session return; rank every 5 sessions; forward 5-session return; weekly rank IC
  series.
- *Baseline:* the equal-weight book.

**L3 · negative skew within asset class, 104 core ETFs**
- *Thesis:* lottery-seeking buyers overpay for positively skewed assets, and holders who cannot sit through a drop
  must be paid to hold negatively skewed ones (both).
- *Plausible IC:* **0.015**. IDEA-058's written prior is about 0.03 per class at full in-sample strength, from
  Baltas & Salinas (2019) and Fernandez-Perez et al. (2018), halved for the time since publication.
- *Pipeline:* score = minus the skewness of 252-session daily log returns, ranked within each of the six asset
  classes of `checks.core_universe()` and then pooled. Monthly, 21 sessions.
- *Baseline:* the equal-weight book.

**L4 · futures carry, 12 roots**
- *Thesis:* the holder of a backwardated future is paid by hedgers for bearing price risk (a risk premium).
- *Plausible IC:* **0.020**. This is IDEA-067's written prior: Koijen et al. (2018) class Sharpe ratios, converted
  and halved.
- *Pipeline:* the score is a synthetic persistent series per root, because carry is not a function of returns.
  - Its monthly autocorrelation is 0.90, our assumption for annualised carry, written here before any data.
  - Rank across roots; monthly, 21 sessions.
- *Baseline:* the equal-weight long book of the 12 roots.

**L5 · futures time-series momentum, 12 roots**
- *Thesis:* trends in futures persist for months because hedging and slow capital lag news (both).
- *Plausible IC:* **0.030**, a per-root time-series IC.
  - Moskowitz, Ooi & Pedersen (2012) report a per-instrument time-series momentum Sharpe of about 0.3 to 2009
    (*as recalled*), so $IC \approx 0.3/\sqrt{12} \approx 0.09$.
  - Hurst, Ooi & Pedersen (2017) and trend-index returns after 2009 show the effect much weaker (*as recalled*),
    so we take a third.
- *Pipeline:* score = sign-preserving 252-session return skipping 21, divided by its own root's RMS, not demeaned
  across roots (time series). Pooled time-series IC: the correlation of score with forward 21-session return over
  every root and month.
- *Baseline:* always long, equal weight.

**L6 · nearness to the 52-week high, 114 ETFs**
- *Thesis:* investors anchor on the 52-week high and under-react to news that moves a price near it (a
  mispricing).
- *Plausible IC:* **0.018**. This is IDEA-064's written prior (George & Hwang 2004; Hong, Jordan & Liu; McLean &
  Pontiff fade).
- *Pipeline:* score = close / 252-session max close; rank; monthly, 21 sessions.
- *Baseline:* the equal-weight book.

## 3. The harness (same for all six)

**Worlds, shaped on real data to 2021-12-31 (descriptive only).**
- Per name, three facts are read: the first live date, the mean daily return and the daily vol.
- The pairwise correlation of daily returns is read as its top 5 principal components plus an idiosyncratic rest.
- Simulated returns = the factor model with t(5) shocks. A common GARCH(1,1) vol multiplier (α 0.08, β 0.90, the
  G39 values) makes vol cluster together.
- Names enter on their real first live date.
- The ETF and futures panels are shaped separately.

**Score.**
- For L1, L2, L3, L5 and L6 the score is the lens's own function of the world's own simulated prices.
- For L4 it is a synthetic AR(1) series per root (written above).

**Planting.**
- On each rebalance date, the lens's standardised score $z$ adds a drift to each name's next $h$ sessions.
- For a cross-sectional lens: $k \cdot z \cdot s_{xs}(h)/h$ a day. Here $s_{xs}(h)$ is the median cross-sectional
  standard deviation of $h$-session returns in the real data to 2021-12-31 (returns only).
- For a time-series lens: $k \cdot z \cdot \sigma_i\sqrt{h}/h$.
- Strength $k$ is 0, the plausible IC, and twice it.
- The realised mean IC of each strength is reported next to it as a calibration check.

**Test, the same rules for every lens (gate rule set 2 in shape, simplified).**
1. *IC test:* the mean rank IC (time series: pooled IC) over non-overlapping rebalance blocks, with a Newey–West
   $t$ (lag = 2).
2. *Book test:* the long-only top-third book of the score, equal weight, held $h$ sessions, against the baseline
   book. Spanning-alpha HAC $t$, lag $h$.
   - Futures lenses use a long-short book (futures can be shorted): long the top third, short the bottom third.
     L5 is long or short each root by the sign of its score.
   - Costs are left out: power is the question here, and costs only lower it.
3. *Bar, null-centred (lesson F1):* each test's bar is the 95th percentile of the same statistic in the lens's own
   strength-0 worlds. That is 200 strength-0 worlds per lens; the 20 of the power table are a subset.
4. *Pass:* both tests above their bars. Power = the share of the 20 worlds that pass, with a 95% Wilson interval.
   The IC test alone is reported too.

**Read.**
- A lens is *powered* at a power of 0.20 or more at its plausible IC.
- If one is, I ask the lead for an IDEA number before drafting its card and EDA plan, and run no data on it.
- If none is, the report says which breadth or horizon would get there. It uses $E[t] \approx
  IC\sqrt{T_{bets}\,N_{eff}}$, with $N_{eff}$ read from each world panel's eigenvalues.

## 4. Outputs and limits

- **Outputs:**
  - `power_table.csv`;
  - `figures/power_by_lens.png`, power at the plausible IC with intervals;
  - `report.md` in Chinese;
  - `scout.py`; study.yaml.
- **Not done:**
  - no real forward return paired with a score;
  - no data after 2021-12-31;
  - no screen, condition or review;
  - no pool, factory_config or gate change;
  - no paid data;
  - no Notion.
- **Known limits:**
  - one factor model with fixed GARCH settings;
  - planted effects are linear in rank and constant in time;
  - L4's score persistence is assumed;
  - the six ICs are our conversions, not measured.
