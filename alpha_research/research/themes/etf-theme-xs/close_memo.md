# 结题书 — theme etf-theme-xs (theme ETF cross-section)

<!-- 2026-12-02: written by researcher etf-theme-xs, plan G23 (RF-TEAM). Stacked on wangzl-eric/Invest_strategy#182. The lead called stop condition 2 on 2026-12-02 08:44; the reviewer cleared it (theme_stop-2, advice F1-F4 carried here). -->

*Note, 2026-12-24: the pass chances and the 0.20 line below are history (abolished 2026-12-21, DX165). Where a card or the triage
stopped on them alone, the idea was not tested then; what each card says today is in `knowledge/reports/IDEAS.md`.*

Outcome: **closed**. No spec, no screen, no recorded trial was spent in this theme. Five cards were written. Two EDAs were run, with four counted predictive looks (signal ledger rows 28-31, all EDA looks in family `xs_momentum`). One triage of the whole pool was done.

## Question and thesis

Can the theme pool's 77 equity ETFs (every pick outside the bond, commodity and cash buckets), ranked against each other once a month, give a score that earns more than the 12-1 momentum rank already does? The screen's cross-sectional rule (set-1 baseline rule kept in rule set 2) asks that a new score beat the equal-weight, inverse-volatility and 12-1 momentum baselines on mean rank IC, with spanning alpha $t > 0$ and the family's BH cut. So every route had to be either a better ranking than momentum or a gate that removes momentum's bad months:

- **attention and anchoring** (IDEA-064): investors anchor on the 52-week high, so baskets near it under-react to good news. A mispricing.
- **a bear-state gate on momentum** (IDEA-066): after a long market loss the momentum winners are low-beta, so the rank crashes when the market rebounds. Switching it off removes a risk the rank did not mean to carry.
- **cross-predictability** (IDEA-068): specialist holders react to news only when it shows in their own basket, so a basket lags its most correlated baskets. A mispricing.
- **seasonality** (IDEA-069): demand for a basket recurs in the same calendar month (Keloharju, Linnainmaa & Nyberg 2016). A risk premium paid in recurring months, or a mispricing.
- **factor momentum** (IDEA-070): the momentum spread itself has momentum, so a losing month for the spread is a pause signal.

## Cards

| Card | Final state | What stopped it |
|---|---|---|
| IDEA-064 baskets-near-their-high-keep-rising | EDA done (#173). Researcher recommended close; **closed by the lead** after the EDA (2026-12-02) | Nearness ranked next month (rank IC +0.023, $t$ 1.23), but the part beyond 12-1 momentum is +0.004 ($t$ 0.24); power of that increment 0.06 |
| IDEA-066 basket-momentum-goes-flat-after-a-two-year-loss | EDA done (#175). Researcher recommended conditioner; **closed by the lead** after the EDA (2026-12-02). **Re-open condition:** enough bear-state month-ends after 2025-09-30 for `lead power` ≥ 0.20 | The effect (−0.053 inside, +0.043 outside) rests on two bear spells, 2002-03 and 2008-10; after 2021 the gate is on at one month-end, none in the holdout. No test now can tell it from noise |
| IDEA-068 linked-baskets-lead-the-laggard | Card and EDA plan (#176); EDA not run. **Parked** | Raw `lead power` 0.189 even with no baseline rule; far under 0.10 under the rule in force (the score must also beat momentum's 0.024). An owner question on the cross-sectional baseline rule is open (PP-049) |
| IDEA-069 calendar-seasons-repeat-across-baskets | Card and EDA plan (#180); **closed at triage, no trial** | Pass probability about 0.04 under BH in `flow_positioning` at n 15 (needs $t \approx 2.6$); raw power 0.151 |
| IDEA-070 basket-momentum-pauses-after-a-losing-month | Card and EDA plan (#181); **closed at triage, no trial** | Condition-test power about 0.07 at the prior delta IC 0.002 |

Stop condition 2 (no card reaches 0.20 `lead power` at the theme's breadth after two attempts) holds: IDEA-068 0.189, IDEA-069 0.151, IDEA-070 0.074, three in a row. IDEA-064 and IDEA-066 reached 0.20 only on paper, before their EDAs.

## What the data said

- **12-1 momentum is the only recorded positive rank IC on this pool**: about 0.024 over training month-ends (ledger rows 30/31, weighted by month count). Every alpha card had to beat it, and none had a prior above it.
- **IDEA-064 (EDA, two looks).** The 52-week high is a real trading point: dollar volume jumps 15% on a fresh high ($t$ 10.5). But across ETFs, nearness is half a momentum sort and half a low-volatility sort; beyond momentum it adds +0.004.
- **IDEA-066 (EDA, two looks).** Momentum's rank IC turns negative after a two-year SPY loss (−0.053, $t$ −1.12, first stated −2.15, 46 month-ends) and is +0.043 ($t$ 1.78, first stated 2.26, 193 month-ends) elsewhere; gating adds about 0.010. The beta gap between winners and losers is small (0.12).
- **G21 triage of the pool (#182).** No chain testable on the 77 ETFs, cross-sectional or conditional, reaches a pass probability of 0.20 under its rule. The closest open chain is **residual 12-1 momentum** (Blitz, Huij & Martens 2011; no card): simulated **0.21-0.29**, an **upper bound before the inverse-volatility baseline, spanning and non-overlap tests**, judged under 0.20 by hand. `lead power` on raw IC reads 0.41-0.49 for it, which is not the rule in force. A later card on it needs a full-rule power estimate of 0.20 or more.
- **The IDEA-070 look (lead's ruling, 2026-12-02).** The lag-1 autocorrelation of the training-period momentum spread (0.14), printed before the prior, pairs the gate's input with next month's spread, so it counts as one look in the `xs_momentum` family for any later spec that uses a factor-momentum gate on 12-1 momentum. The same sentence is on the IDEA-070 card.
- **Data finding.** The theme pool's lake `close` is not split-adjusted (yfinance `auto_adjust=False` by design; returns come from `ret_total`), so price-level features carry split jumps: 35 ETF-days on 31 ETFs. Recorded in the data tracker as **ETF-KI-3** (`yfinance/bars/etf_us/1d`, ref the IDEA-064 EDA). The IDEA-064 EDA split-adjusted before either look.

## What is kept

1. **IDEA-066's gate**, closed with a written re-open condition (above). Its EDA and plan stay as written.
2. **IDEA-068's EDA plan**, parked: it can run as written if the owner's answer on the baseline rule (PP-049) changes the bar.
3. **Residual momentum** as the theme's closest open chain, with the figure and the condition above.
4. **The IDEA-070 look** as one `xs_momentum` look for a later factor-momentum gate.
5. **ETF-KI-3**, the unadjusted close.
6. An observation for the owner: because look row 31 (p 0.012) sits in `xs_momentum`, BH within that family is lenient; a near-copy of momentum would clear the BH cut about one time in five. The baselines and spanning, not BH, are what hold such a copy back.

## Next

- Nothing is queued in this theme. `theme.yaml` is `closed`, outcome `closed`.
- PRs: merged #170, #173, #175, #176; open #180 (IDEA-069), #181 (IDEA-070), #182 (G21 triage) and this one (G23), stacked in that order.
- A later cross-sectional theme on these ETFs should start from three facts: momentum's 0.024 is the bar; the pool has about 63 names on average in training (77 from 2018), so an increment under 0.01 cannot be powered; and rare-state gates re-read the same two crisis spells.
- Before a card on a mechanism that already has a FAIL in the ledger (as IDEA-069 had through IDEA-056), name the new evidence that could change the result first (reviewer F4).
