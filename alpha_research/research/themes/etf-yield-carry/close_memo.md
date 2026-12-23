# Close memo (结题书) — theme etf-yield-carry

*Researcher `ml-lit-basis`, goal G88, 2026-12-09. The theme was opened 2026-12-09 on the owner's pick of the
direction "ETF 收益率 carry" (DX99). It had one card, IDEA-083 (G86 card, G87 EDA). Check: `python -m
alpha_research.lead deliverable --theme etf-yield-carry --level final`.*

**In one paragraph.** IDEA-083 asked whether a fund's distribution yield, ranked inside its asset class, is a carry
that pays for a risk. The data cover the pool and the dates are clean, but the chain holds in only one class. In
credit (8 funds) the high-yield side does carry more crash risk. In the two US equity classes (50 funds) it carries
less: there the yield ranks defensive and value funds against growth. In international equity it ranks payout
cultures and links to neither crash nor dollar risk. Against the screen's baselines the pass probability at the
card's written prior is 0.099, under the 0.20 line fixed before any data (history: the line was abolished on 2026-12-21, DX165). So no predictive look was spent and no
trial was used. The lead closed the card on 2026-12-09 (DX54), and with its only card closed and no new card
proposed, the theme stops on its own stop rule.

## Question and thesis

Is an ETF's trailing 12-month distribution yield, ranked inside its asset class, a carry signal with enough power
to screen on the 94 non-commodity theme ETFs?

- **Thesis (IDEA-083).** Carry is the return an asset earns if prices do not move (Koijen, Moskowitz, Pedersen and
  Vrugt 2018). For a fund, the distribution yield is that carry. Inside a class, the high-yield fund holds the
  riskier part of the class (lower-rated credit, longer duration, higher-payout markets), and the holder is paid for
  bearing that risk.
- **What it earns.** A risk premium: the crash and funding risk the high-yield side carries.
- **When it fails.** Seven conditions on the card: `vol_spike`, `equity_bear`, `dollar_rally`, `rates_rising`,
  `curve_inverted`, `post_2021`, and measurement (specials, capital gains, return of capital, TIPS accruals).

## Cards

| card | goal | data | recommendation | lead | why |
|---|---|---|---|---|---|
| IDEA-083 | G86 (card), G87 (EDA) | yfinance ETF bars and corporate actions (lake), FRED (PIT) | close | close (lead, 2026-12-09) | chain holds only in credit (8 funds, +0.43); in US equity high yield is the low-downside-beta side (−0.51, −0.30); pass probability 0.099 against the baselines (table alone 0.245) |

## What the data said

- **Coverage is not the limit.** All 104 theme ETFs have 12 months of history at 2021-12-31, so the theme's data
  stop condition (under half) does not bind. The median training month scores 78 funds, and every month from
  2017-12 scores 94.
- **The dates are ex-dates.** On 8,242 payments the as-traded close falls 0.97 times the payment on the date and
  0.03 times it the day before, so the yield at month-end uses only what was known then.
- **The yield is persistent.** The within-class rank correlation is 0.97 month to month and 0.74 a year apart.
- **The yield measures different things in different classes.**
  - Credit: the high-yield side (PFF, HYG, EMLC) has more downside beta to SPY (rank correlation +0.43, NW $t$ 5.6)
    and is the fallen side in bear markets (yield against drawdown −0.73 in `equity_bear` month-ends, −0.19
    otherwise). This is the carry the thesis means.
  - US broad and style, US sectors and themes: the high-yield side is utilities, real estate, staples, value and
    dividend funds, and its downside beta is lower (−0.51, $t$ −9.8; −0.30, $t$ −5.3). This is a low-beta and value
    tilt, a different premium.
  - International equity: payout culture (Australia, UK, Singapore high; Japan, Korea, Switzerland low), no link to
    downside beta (+0.02) and the wrong sign on dollar beta (+0.06).
  - Rates: duration (TLT and ZROZ high, SHY and IEI low), the term premium IDEA-049 already reads.
- **The read is under the line.** The screen's baselines (12-1 momentum and inverse volatility) score about 0.024
  on this pool. At the written prior of 0.015, with the table's run-to-run noise of 0.007, $\Phi((0.015 -
  0.024)/0.007) = 0.099$. The power table alone gives 0.245 at 10 trials, an upper reading.
- **The score is mostly new, with a low-volatility lean.** Against the two baselines and two earlier within-class
  scores, 81% of its cross-section is unexplained; its largest overlap is inverse volatility (+0.14).
- **The input is noisy.** The vendor folds capital-gains distributions into dividends (no capital-gains rows). Of
  249 payments over three times the fund's recent median, 55% fall in December; they touch over 10% of fund-months
  in the international, credit and sector-theme classes. TIP's yield swings with inflation accruals (6.96% at 2022
  year-end against a rates median of 2.31%).

## What is kept

- **Code.** The distribution-yield builder (`yield_frame` in
  `knowledge/studies/2026-12-09_eda_etf_yield_carry/checks.py`): trailing 12-month cash distributions restated per
  current share across splits, over the as-traded close, with the ex-date check (`pit_ex_date`) and the special and
  frequency flags. Any later card that needs a fund yield starts from it.
- **The EDA folder** with its plan, results, panels and figures.
- **Facts for later cards.**
  - Yields inside US equity are a low-beta and value ranking. A card that wants carry in equity funds cannot use
    the distribution yield as its measure.
  - The credit class does show the carry chain, but on 8 funds.
  - yfinance distributions mix income and capital gains.
- **Card.** IDEA-083 in the graveyard, with its EDA line and the lead's decision.

## Next

The theme reopens on either path below. Neither is in hand today.

1. **A higher prior.** Published fund-level evidence that a within-class distribution-yield rank earns a mean rank
   IC of 0.03 or more on a pool like this one.
2. **The baseline comparison for within-class specs.** The screen compares a within-class score with universe-wide
   baselines (PP-049, PP-090). The rule stands unchanged (DX96). A different rule for within-class specs would be an
   owner decision.

Data gaps, as found:

- **PP-134.** The corporate-actions dataset `yfinance/corporate_actions/etf_us/1d` was signed off WARN on
  2026-10-24, before the theme-pool symbols were added to it (2026-11-16 and 2026-11-29). The research-read guard
  checks sign-offs per dataset, so the EDA read distributions of symbols that no sign-off covered.
- **PP-135.** yfinance folds capital-gains distributions into dividends. No free source in the lake separates the
  two.
