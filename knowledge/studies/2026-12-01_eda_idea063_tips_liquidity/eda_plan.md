# EDA plan — IDEA-063 TIPS liquidity premium reverts

*Written 2026-12-01 (research autopilot run 24 am). Committed and pushed **before** any data run
(DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post
hoc, never back into this plan.*
*Data: lake only, cut at the exploratory cutoff 2025-09-30. FRED (point-in-time, keyed by
availability date): `T10YIE` 10-year breakeven, `DFII10` 10-year TIPS real yield, `DGS10` 10-year
nominal yield, `EXPINF10YR` Cleveland Fed model 10-year expected inflation (monthly, 30-day lag),
`VIXCLS`. ETF bars: TIP, IEF (daily total returns, both from 2003-12), USO (oil, from 2006-04).
Regime states from `alpha_research/signals/regimes.py`. Sample: 2004-01 to 2025-09-30; anything
that uses USO starts 2007-01.*
*`DFII10` and `EXPINF10YR` were ingested on 2026-11-30 (verification WARN, no FAIL) and await the
sign-off; every number that uses them is provisional until then.*
*What was already seen before this plan: the card's signal-alone check (run 21, the breakeven only:
seven cheap runs since 2004, four of them in oil collapses). No return has been paired with the
signal, and the two new series have not been looked at beyond their verification report.*

**Signals under study.**

- *The sketch signal* (the card): the breakeven gap $G_t = BE_t - \operatorname{median}_{5y}(BE)_t$,
  with $BE$ = `T10YIE`; a day is **cheap** when $G_t < -0.30$ pp. An **episode** is a run of cheap
  month-ends; runs separated by fewer than three months are one episode.
- *The liquidity part* (what the thesis names): $L_t = E_t - BE_t$, where $E$ = `EXPINF10YR` as
  available on day $t$. $L$ is high when TIPS are cheap against expected inflation. Its gap is
  $L_t - \operatorname{median}_{5y}(L)_t$.
- A known limit, stated before the data: $L$ is the liquidity premium **minus** the inflation risk
  premium **plus** the model's own error, and the model expectation is smooth, so a fast fall in the
  breakeven lands in $L$ almost by construction. That $L$ is high in cheap months is therefore not
  evidence. The evidence is *what $L$ moves with* (funding stress or oil) and *which yield moved*
  (the real yield rising or the nominal yield falling).

## 1. Economic chain

- **Who:** holders who must raise cash in a funding squeeze (leveraged relative-value funds, funds
  meeting redemptions) and dealers with full balance sheets. They pay; the unlevered holder who can
  wait is paid. So TIPS should be cheap *when funding is scarce*, not at random times.
- **Pressure:** they sell the bond that is harder to sell. In a squeeze the TIPS real yield should
  **rise** (TIPS sold) while the nominal yield falls or holds (flight to the liquid bond). An
  honest fall in expected inflation looks different: the nominal yield falls and the real yield
  does not rise.
- **Trace:** the liquidity part $L$ of the breakeven should move with funding stress (VIX), not
  with oil.
- **Returns:** the gap closes over months, and the TIP-minus-IEF return is where it shows. Two
  things must then be true without looking at any forward return: $L$ itself reverts within the
  holding horizon, and the ETF pair actually moves with $L$ in the same window (the instrument
  carries the mechanism).

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `cheap_days_are_stress_days` | who | TIPS are cheap when funding is scarce | Share of days inside `vol_spike`, `high_vol`, `equity_drawdown` among (a) cheap days of the sketch signal and (b) days with the $L$ gap above $+0.30$ pp, against the share among all days (lift); month-end data for a block count | lift of 2 or more for `high_vol` on both | lift below 1.2 for `high_vol` on the $L$-gap days | descriptive |
| `real_yield_rises_in_the_fall` | pressure | When the breakeven collapses, it is the TIPS real yield rising, not only the nominal yield falling | Per episode: the 21-session window with the largest fall in $BE$; split it into $\Delta$`DGS10` and $\Delta$`DFII10` ($\Delta BE = \Delta$`DGS10` $- \Delta$`DFII10`). Pooled: on the 5% of days with the largest 21-session fall in $BE$, share with $\Delta_{21}$`DFII10` $> 0$ and the mean share of the fall that came from the real yield | real yield rose in the squeeze episodes (2008, 2020) and in at least half of all episodes; pooled share of the fall from the real yield 40% or more | the real yield rose in fewer than 2 episodes' worst window, or the pooled share from the real yield is under 20% | descriptive |
| `liquidity_part_tracks_stress_not_oil` | trace | $L$ moves with funding stress, not with oil | Month-end regression (HAC) of the $L$ gap on standardised VIX and standardised 126-session USO return, 2007-01 on; the same on monthly changes ($\Delta L$ on $\Delta$VIX and the 21-session USO return) | VIX loading positive with $t \ge 2$ and larger in absolute size than oil's, in levels and in changes | VIX $t < 2$ in changes, or oil's standardised loading at least as large as VIX's in both forms | descriptive |
| `liquidity_part_reverts` | returns | The liquidity part reverts within the holding horizon | Month-end $L$ gap: autocorrelation at 1, 6, 12 months, AR(1) half-life; per episode, months from the peak of the $L$ gap until it has halved | half-life 4–10 months; 12-month autocorrelation under 0.3; median time to halve under 9 months | 12-month autocorrelation 0.6 or more, or median time to halve over 12 months | descriptive |
| `pair_carries_the_liquidity_part` | returns | TIP minus IEF moves with $L$ in the same window, so the pair can earn the gap | Monthly regression (HAC), same window, of the TIP-minus-IEF total return on $\Delta L$, $\Delta E$ and $\Delta$`DGS10` | loading on $\Delta L$ about $-6$ to $-8$% per pp ($t > 5$), $R^2$ above 0.5 | $R^2$ under 0.2 or the loading on $\Delta L$ not negative | descriptive |
| `cheap_months_mostly_oil` | failure:inflation_news | Many cheap months are honest inflation news (oil collapses), not a liquidity discount | Each episode gets a label fixed here: **squeeze** if at least half its months are inside `high_vol` or `vol_spike` **and** the real yield rose in its worst window; **oil** if USO fell 25% or more over the 126 sessions to its worst month and it is not a squeeze; **other** otherwise. Share of cheap months by label | 40–60% of cheap months in oil episodes; squeeze episodes: 2008-09 and 2020 only | under 25% of cheap months in oil episodes (the failure does not bite). Over 50% settles the card without a trial, as the card says | descriptive |
| `gap_widens_before_it_closes` | failure:vol_spike | In a squeeze the gap keeps widening after it first looks cheap | Per episode: months from the first cheap month to the peak of the $L$ gap, and the peak divided by the first-month value | in squeeze episodes the peak comes 1 month or more after the start and is 1.5 times the first value or more | every squeeze episode peaks in its first month | descriptive |
| `duration_mismatch` | failure:rates_rising | A rise in yields moves TIP against IEF even with the breakeven unchanged | The $\Delta$`DGS10` loading from `pair_carries_the_liquidity_part`, read as the pair's return for a 50 bp rise in the nominal yield with $L$ and $E$ unchanged; the same regression inside and outside `rates_rising` | under 1% per 50 bp (durations close) | 1.5% or more per 50 bp (the mismatch is a first-order risk of the pair) | descriptive |
| `fed_buying_removes_the_discount` | failure:qe_expanding | When the Fed is buying, the discount closes from outside | Mean monthly change of the $L$ gap inside against outside `qe_expanding`, NW $t$ on the difference; the same within cheap months only | more negative inside by 2–5 bp a month | no difference ($\lvert t \rvert < 2$): no evidence the Fed's buying drives the closing | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who,
pressure and trace rows hold; **not supported** if two of those three are refuted; and the card is
**settled without a trial** if `cheap_months_mostly_oil` finds over 50% of cheap months in oil
episodes. A supported mechanism still goes to a written prior with a pass probability before any
spec; this EDA writes and runs none.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, missing structure, duplicates and sentinels
  of `T10YIE`, `DFII10`, `DGS10`, `EXPINF10YR`, TIP, IEF, USO; the identity
  `T10YIE` $=$ `DGS10` $-$ `DFII10` (a second-source check on the breakeven); the distribution, ACF
  and ADF of $G$ and of the $L$ gap; calendar effects of $\Delta L$.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first); the $L$ gap by regime (`vol_spike`, `high_vol`, `equity_drawdown`, `rates_rising`,
  `qe_expanding`, `high_inflation`, `post_2021`); 252-session rolling mean with CUSUM and mean
  breaks.
- **P8 redundancy** — required: `redundancy_ts` of the $L$ gap against the sketch signal $G$, VIX,
  the 126-session USO return, the 63-session change of `DGS10` and the level of `DFII10`.
- **P2 linear relation** — used: the two regressions above (`liquidity_part_tracks_stress_not_oil`,
  `pair_carries_the_liquidity_part`), each with a rolling-window stability read.
- **P3 tails** — not used: the stress link is read by regime share and by episode, and six or seven
  episodes are too few for an exceedance correlation.
- **P5 multi-asset rotation** — not used: two bonds, not a cross-section.
- **P6 futures curve** — not used: ETFs and yields only.

## 4. P7 predictive looks (counted; at most 3)

- none

Reason: the card's prior counts about six independent episodes (expected $t$ about 1.2 against a
family bar near 2.5). A counted look could not decide anything on that sample and would add a
trial to family `rates_curve`. The returns link is checked without forward returns: whether $L$
reverts on its own, and whether the pair moves with $L$ in the same window.

## 5. Not covered

- TIPS trading volume against nominal Treasuries (New York Fed primary-dealer statistics) is still
  not in the lake, so the pressure link is read from yields, not from volume. It stays on the
  card's `blocked by:` line.
- Inflation swaps (the cleanest split, Fleckenstein, Longstaff & Lustig 2014) are not a free
  series.

## Amendment 2026-12-22 (lead, before the new data run)

Lead's plan G268, written here by researcher session rf-team-g160-bond-state before the new data were read. The lead's
plan carries a few numbers from the lead's own quick run of the same day; they are checks on the run, not part of the
rules.

1. **The nine rows stay as recorded** and are not run again with other rules. **No look at a later return**, no screen,
   no curve. What TIP minus IEF did after a cheap month is not computed.
2. **Added, descriptive only,** reading to 2025-09-30. Monthly change = last observation of the month against the last of
   the month before. Same-month regression = a fund's monthly total return on the change of the real yield and the change
   of the breakeven, with an intercept, Newey-West 3 lags. Periods 2005-2013, 2014-2021, 2022 to 2025-09.
   1. Nominal, real and breakeven ten-year yields, recessions and cheap months marked.
   2. TIP's return by calendar year beside that year's CPI inflation, split into the part from the real yield (slope times
      change) and the rest.
   3. The fund's monthly payout (total return less price return) against the CPI change 0 to 4 months before. The bonds
      are tied to the unadjusted CPI; the lake holds the seasonally adjusted one only.
   4. Daily and monthly distributions of TIP, IEF and TIP minus IEF, with and without 2008-09 to 2008-12 and 2020-03.
   5. `tail_beta` and `exceedance_corr` of TIP and IEF against SPY; 2008-10 and 2020-03.
   6. The two squeezes day by day (2008-09 to 2009-06, 2020-02 to 2020-06).
   7. The six cheap stretches: which of the two yields moved.
   8. Breakeven, real and nominal yield from 12 months before to 12 months after the start and end of the two recessions,
      with the NBER announcement dates.
   9. Breakeven against CPI inflation of the past 12 months and against EXPINF10YR, by period.
   10. Mean absolute daily move of the real yield and the breakeven on CPI, payrolls and scheduled FOMC days against
       other days. Sizes only: no direction and no fund's return on those days (IDEA-075 is still open).
   11. Same-month loadings of GLD, SPY, TLT, HYG, EEM, USO on the two changes, by period.
3. **Limits to state:** two squeezes in 22 years; no dealer positions and no TIPS trading volume in the lake;
   EXPINF10YR is a model. No VIX line by day on the page: SPY's 21-session realised volatility stands in.
