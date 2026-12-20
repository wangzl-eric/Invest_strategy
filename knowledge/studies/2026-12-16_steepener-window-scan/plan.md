# Plan — steepener momentum: does any lookback window work? (G155)

*Written 2026-12-16 by researcher session base-book-components (lead goal G155), and committed before the scan runs. The owner read
the G148 steepener page and asked, by voice, whether a 21- or 30-day window might work. A negative result only means something if
no window works. This is a training sandbox (DX136): data to 2021-12-31 only, nothing counted, no verdict. Every run is logged in
`sandbox_log.jsonl`.*

## What is reused

- G148's construction (`../2026-12-16_eda_curve-steepener/checks.py`), run again from the lake with no new data:
  - the DV01-neutral FRED steepener (long 2-year, short 10-year, constant maturity), scaled to 10% volatility ex ante
    (0.10 over the trailing 63-session volatility, set at each month-end);
  - the slope $s = \text{DGS10} - \text{DGS2}$ and DFF, all point in time;
  - the ZT/ZN futures steepener (`futures_steepener`), scaled the same way.
- DX146: the FRED panel and the futures panel stay separate. Each is scanned on its own returns, and they are never spliced.
  The futures signal reads the FRED slope, which is an input and not a price.

## The grid (fixed now)

- **Lookback:** $L \in \{21, 42, 63, 84, 126, 189, 252\}$ sessions. 126 is G148's M-095.
- **Signal:** $S^L_m = \operatorname{sign}(s_m - s_{m-L})$ at each month-end $m$, held over the next month from the next session.
  This is the same timing as G148.
- **Periods:**
  - FRED full: from the first month in which every $L$ has a signal (expected 1977-07) to 2021-12. The common start keeps
    the seven variants on the same months.
  - FRED recent: 2010-06 to 2021-12.
  - Futures: 2010-10 to 2021-12, on the scaled ZT/ZN steepener.

## What is reported for each $L$ and each period

- **Returns:** Sharpe, $t = \text{Sharpe}\times\sqrt{\text{years}}$, annual return, max drawdown, Calmar, worst month.
- **Trading and beta:**
  - turnover: position changes a year, where a flip counts 2 and a step to or from 0 counts 1;
  - beta to IEF's monthly excess return, over 2002-08 to 2021-12, where IEF exists.
- **By state** (each state read at the previous session):
  - Sharpe on easing days (the 126-session change in DFF below −0.75) and on other days;
  - Sharpe on hiking-cycle days (the 126-session change above +0.75).
- **Gross and net:**
  - Net charges each position change on both legs' notional. Per unit of the 10%-vol steepener, the ZT leg's notional is
    $k/D_{ZT}$ and the ZN leg's is $k/D_{ZN}$.
  - The cost per unit of notional traded is the repo's own native futures terms (`FuturesTerms.from_spec`, UP-6/DX40): the
    fee per contract plus one tick of slippage, divided by the contract value. ZT: multiplier 2000, tick 1/256 point, fee
    2.25. ZN: multiplier 1000, tick 1/64 point, fee 2.25. Prices are taken as 108 (ZT) and 125 (ZN), stated and not
    fitted.
  - The FRED form is charged the same per-notional costs, as an approximation. Rescaling trades (the month-end change of
    $k$) and rolls are not charged; they are the same for every $L$.

## The luck line (fixed now)

- **Null:** for each $L$, random month-by-month signs from a two-state Markov chain whose monthly flip probability equals
  that variant's observed sign-change rate.
- **Statistic:** each draw makes seven such series, one per $L$, on the same steepener returns, and keeps the best of the
  seven Sharpes.
- **Line:** the 95th percentile of that best-of-seven Sharpe over 2,000 draws, computed separately for FRED full, FRED
  recent and futures (seed 155).
- **Placement:** each variant is also placed in the null distribution of a single variant with its own turnover.

## Reading rule (fixed now; the lead decides)

- **Plateau:** at least three adjacent windows of the grid have a gross Sharpe above the luck line in the FRED full period.
- **Spike:** one or two windows above the line, or several that are not adjacent.
- **None:** no window above the line.
- **Recommendation:**
  - A plateau leads to freezing the middle window of its longest run for a single 2022-onward run, which needs the
    owner's word, if that window's net Sharpe is above zero in both FRED recent and futures.
  - Otherwise the answer is a clean negative.
  - A spike is reported as consistent with luck.
- **Curves on the page:** M-094 (always steepener), M-095 ($L$ = 126) and the plateau's middle window if it is not 126. A
  new window gets a new M id in `alpha_research/research/lineage/models.yaml`, as a child of M-095.

## Not done

No data after 2021-12-31. No new data pulled. No other grid dimension: holding period, scaling and threshold stay as G148.
No counted look and no trial. No subagents.
