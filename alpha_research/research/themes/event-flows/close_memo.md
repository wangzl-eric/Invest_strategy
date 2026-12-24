<!-- 2026-12-08: created by Claude (researcher event-flows, plan goal G85, level final); the lead called the theme's stop on 2026-12-08. -->
# Close memo (结题书): theme event-flows

*Researcher `event-flows`, goal G85, 2026-12-08. The lead opened the theme on 2026-12-07 on the owner's direction
(DX92: event and mechanical flows in ETFs). Two researchers worked it: `event-flows`, and `afml-etf-meta` for IDEA-075
and IDEA-080. Check: `python -m alpha_research.lead deliverable --theme event-flows --level final`. No data run, look or
screen was made for this memo. Every number below comes from a file already in the repo, named where it is used.*

**In one paragraph.** The theme wrote eight cards and found five of the premia it looked for. None survived as a
trade.

- **ETF calendar cards (IDEA-074 to 077).**
  - IDEA-074 (Treasury auction cycle) was the theme's one trial. It failed its screen under rule set 3 (ledger
    row 46): IC 0.016, $t$ 2.07, BH $p$ 0.035. It lost on the baselines gate (joint alpha $t$ 0.46) and on the IC
    half-life gate (0.7 sessions).
  - IDEA-075 (macro announcement days) had three positive training looks but a cost-aware pass probability of
    0.00 at its prior, under both set 2 and set 3 (history: that line was abolished on 2026-12-21, DX165). What
    stands: the look says it earns 8.3 bp before costs on a day. A round trip costs about 9.5 bp in the median equity ETF at a 1,149 dollar order
    and about 4 bp in one liquid S&P 500 fund at 10,000 dollars or more, so cost alone does not decide it. Fed decision
    days earn about 21 bp, but that form was picked after three looks (close kept by the lead, 2026-12-23).
  - IDEA-076 (option-expiry week) and IDEA-077 (turn of the month) were not powered. Each spent one look later, on
    2026-12-22: IDEA-076 $t$ −0.49, IDEA-077 $t$ 1.82; neither is significant.
- **Options cards (IDEA-079 to 082).**
  - Four cards on E-mini and Treasury option chains found the implied-vol premium at the money. It was too small
    to clear costs after the equity beta. (Corrected 2026-12-24: IDEA-079's near-zero years after 2016 are mostly the one
    month of March 2020, not a premium that disappeared.)
- **Two structural findings.**
  - A premium that lives one session meets the IC half-life gate (≥ 1 session), and the larger the premium, the
    more surely it fails.
  - Daily switching on ETFs costs more than these premia pay, except at the 2 bp cost floor.
- **What stays.** The measured ETF cost table, the Treasury auction and macro calendars, the research options
  P&L scripts, and the reopen paths named below.

## Question and thesis

Do forced, calendar-driven flows in ETFs and index options leave a premium that a daily book can collect after
costs? The flows are known in advance: Treasury supply, scheduled macro releases, option expiries, month-end cash
needs and hedgers' demand for protection. Each card's thesis is on its IDEAS entry. In short:

- **Liquidity provision.** Somebody must absorb a known supply or a known hedge, and is paid a concession for
  holding the inventory (IDEA-074, IDEA-076, IDEA-077).
- **Event risk premium.** Holders of risk across a scheduled release are paid for bearing the jump (IDEA-075).
- **Variance risk premium.** Hedgers overpay for options, at the strike, across the term structure, or on the
  release day, and the seller earns the gap between implied and realised vol (IDEA-079, IDEA-080, IDEA-081,
  IDEA-082).

The cards share failure conditions:

- the flow is absorbed by a deeper buyer (non-dealer bidders at auctions; the Fed under `qe_expanding`);
- rate or equity news swamps a concession of one or two basis points (`high_vol`);
- the premium is realised in a crash. A short-vol book loses most in March 2020.

## Cards

| card | goal | form | recommendation | lead | key numbers | looks / trials |
|---|---|---|---|---|---|---|
| IDEA-074 | G62, G65, G81, G84 | Treasury ETFs (IEI, IEF, TLT, TIP) long after an auction, flat before | spec | spec; screened under set 3: **FAIL** | EDA: P7-1 $t$ 6.71, P7-2 $t$ 6.14, P7-3 (2015-2021) $t$ 2.57. Power at the prior IC 0.03: 0.01 under set 2 at 5 bp, **0.37** under set 3. Screen: IC 0.0162 ($t$ 2.07), BH $p$ 0.035 pass, joint alpha $t$ 0.46 fail, half-life 0.7 fail, non-overlap $t$ 2.10 pass | looks 32-34; trial: ledger 46 |
| IDEA-075 | G67, G69, G83 | the 87 equity and commodity core ETFs (30 of them hold-free) on FOMC, CPI and payroll days | spec | spec, then **close** after G83's power read | EDA: P7-1 $t$ 2.36, P7-2 FOMC 0.18 sd ($t$ 2.86), P7-3 $t$ 1.87. Pass probability at the prior 0.04 sd: 0.00 under set 2 at 5 bp, 0.065 at 1 bp; 0.00 under set 3 (measured cost, median 4.83 bp) | looks 35-37; no trial |
| IDEA-076 | G72 | equity ETFs in option-expiry week | close | close | volume +5% in the week, but VIX $t$ −0.66 and vol ratio 1.02. Detection at the prior 0.13; quarterly design 0.12 (0.17 at the high end) | one look, 2026-12-22 |
| IDEA-077 | G73 | equity ETFs over the turn of the month | close | close | funding +1.5 bp ($t$ 1.09), yields $t$ 1.16, VIX $t$ −0.19, volume 0.998. Detection at the prior 0.185; turn window alone 0.17 | one look, 2026-12-22 |
| IDEA-079 | G76 | one-month ATM E-mini straddle, sold and delta-hedged | close | close | +10.9 bp a month net 1x ($t$ 1.15), +17.7 in 2010-2016, +0.2 in 2017-2021 (that gap is mostly March 2020). Alpha after the ES return −0.4 bp gross; skew −2.1; March 2020 = 55 months of carry; timing refuted (−7.7 bp, $t$ −1.45) | looks 38-40 |
| IDEA-080 | G78 | one-month ATM 30-year Treasury (OZB) straddle, delta-hedged | close | close | +5.4 bp a cycle gross ($t$ 1.24), −2.3 net 1x ($t$ −0.51); out-of-sample net −7.6; COVID = 58 cycles of gross carry; monthly P&L correlation 0.47 with IDEA-079 | looks 41-43 |
| IDEA-081 | G79 | front-against-back E-mini implied-vol calendar | close | close | front IV +0.9 vol points over realised (−0.3 since 2022; the realised-vol column has a known error, IV-KI-1, and the true gap is smaller); cost 10.2 bp a month against our own assumed gross alpha of about +5 bp (range 0 to +10); detection at the prior 0.000, at the high end 0.116 (history, DX165) | none: the trade itself was not tested |
| IDEA-082 | G80 | the E-mini straddle that expires on an NFP, CPI or FOMC day | close | close | release day priced +5.8 vol points over ordinary expiry days (82% of events). Alpha net 1x +3.56 bp ($t$ 0.96); versus ordinary days +6.57 bp ($t$ 1.45); 2017-2021 −0.6 bp; 2x costs +0.6 bp | looks 44-45 |

Notes on the table:

- IDEA-078 was reserved for the theme and released unused (G75). Its candidates were these three:
  - leveraged and inverse ETF rebalancing, blocked by data: it needs a dated daily AUM history;
  - the Russell reconstitution, with 22 June events on 4 co-moving ETFs;
  - quarter-end window dressing, power about 0.10.

  `memo_G75.md` holds the details.
- All cards are now closed. IDEA-074 is `screened-fail`. IDEA-075 moves to graveyard in this PR. The other six
  were already in graveyard.
- Spent: one recorded screen (ledger 46) and 14 predictive looks (ledger rows 32-45).

## What the data said

- **The mechanisms are mostly real.**
  - Dealers carry 23% to 39% of each Treasury bucket's auctions.
  - Auctions clear above the previous day's market in three of four tenors (IDEA-074).
  - VIX falls over every kind of announcement session, FOMC $t$ −3.6 (IDEA-075).
  - Index puts outnumber calls about two to one (IDEA-079).
  - The release-day option is priced richer than an ordinary day's on 82% of events (IDEA-082).
- **The premia are small, and they shrank after the mid-2010s.**
  - The auction concession about halved from 2002-2014 to 2015-2025, in every tenor (IDEA-074 EDA,
    `auction_concession.png`).
  - The dealer share fell from 46% (2008-2014) to 21% (2015-2025).
  - The screen's IC was +0.022 in training (2002-2021) and −0.011 in validation (2022-2025).
  - Every option card kept its gross edge only before 2017. IDEA-082's edge sits in 2010-2011 alone.
- **A one-session premium fails the half-life gate by construction.**
  - The screen gate asks the IC at lag 1 to keep at least half its lag-0 value. When a premium lives on one known
    session, the lag-1 score points at an ordinary session.
  - IDEA-074's IC fell from 0.016 at lag 0 to 0.0045 at lag 1 and −0.011 at lag 2: half-life 0.7.
  - The rate at which IDEA-075's set-3 simulation passed the half-life gate falls as the planted premium grows:
    0.585 at zero, 0.49 at the prior (0.04 sd), 0.095 at 0.12 sd, 0.01 at 0.18 sd. The median half-life falls
    from 1.29 to 0.60 sessions.
  - At 0.12 sd, pass probability is 0.025 with the gate and 0.53 without it
    (`signals/macro_announcement_ts_idea075_set3/power_check.json`).
- **Daily switching costs about what the premia pay.**
  - IDEA-074: at a flat 5 bp a side the pass probability was 0.01. Under set 3 (each ETF's measured cost with a
    2 bp floor, plus the 25% no-trade band) it was 0.37.
  - In the screen the band cut turnover from 98.2 to 87.3 a year. The book's Sharpe was 0.52 gross, 0.19 net at
    1x and −0.15 on the 2x line.
  - IDEA-075's 87 ETFs measure a median 4.83 bp, none at the floor. The book pays 125 bp a year under set 3
    (250 bp on the 2x line), against 237 bp at a flat 5 bp without the band. The band halves the turnover and the
    timing bet together, so the pass probability stays 0.00 at the prior.
  - The option cards pay the same toll. IDEA-081's calendar costs 10.2 bp a month against our own assumed gross
    alpha of about +5 bp (range 0 to +10).
    IDEA-080 keeps 2.6% of the premium before costs and pays about 3.6% in costs. IDEA-082 keeps +6.4 bp gross
    and +3.5 bp net per event.
  - IDEA-077 is the exception: its score covers costs, and the effect's size stops it.
- **Short-vol tails are the trade.**
  - IDEA-079: skew −2.1, a 15% drawdown of notional, March 2020 worth 55 months of carry.
  - IDEA-080 lost in the same crashes, with monthly P&L correlation 0.47 to IDEA-079.
- **The thesis fail test turned against IDEA-074.**
  - The IC is larger when VIX is above 25 (0.069 against 0.005) and while the Fed buys (0.036 against 0.007).
  - The thesis said both regimes should weaken it (`signals/auction_cycle_ts_idea074_rs3/failtest.md`).

## What is kept

- **Data and tables.**
  - The measured per-ETF screen cost table (G70, `alpha_research/backtests/costs/tables/etf_screen_costs_20261207.csv`),
    now set 3's cost model.
  - The Treasury auction results and calendar, and the macro release calendar (FOMC, CPI, payroll) in the lake.
- **Code and studies.**
  - The eight EDA folders under `knowledge/studies/2026-12-0{7,8}_eda_idea07*` and `_idea08*`, each with
    `eda.md` §8.
  - The research options P&L scripts, settle to settle with tick costs:
    - `straddles.py` (IDEA-079);
    - the OZB version (IDEA-080);
    - `calendars.py` (IDEA-081);
    - `event_straddles.py` (IDEA-082).

    They are research tools, not an engine.
  - The recorded screen and research pack of `auction_cycle_ts_idea074_rs3`, and the two unrun specs of IDEA-075
    with their power files.
- **What would reopen each card.** Each path below needs data, a lower cost, or a rule change. Rules are the
  owner's.

  | card | what would reopen it |
  |---|---|
  | IDEA-074 | Not this spec: a recorded FAIL is never screened again (DX52). A new card would need a price for the on-the-run issue rather than the ETF's whole maturity bucket (not free). Even then, the validation read (−0.011) and the falling dealer share point the other way. |
  | IDEA-075 | At the 2 bp floor, pass at the prior is 0.03 with the half-life gate and 0.145 without it. At FOMC alone (prior 0.08 sd), the floor without the gate gives 0.59. Each path needs both lower costs and a different half-life rule, and both are the owner's. |
  | IDEA-076 | Option open interest by holder type, to size the monthly hedge flow, or a single-stock universe. Neither is free. |
  | IDEA-077 | A dataset that measures month-end cash needs directly. None of the chain's links held on free data; cost is not the obstacle. |
  | IDEA-079 | A new card on the 25-delta put wing, where the risk-reversal premium sits. Or ES against ZB implied vol, now that OZB is signed off. Both need an options P&L model in the native engine. |
  | IDEA-080 | The OZB put wing (2022 and 2023-03 are its out-of-training test), or a ZB-against-ES implied-vol spread (score correlation 0.53). Both need the options P&L model. |
  | IDEA-081 | Lower costs alone do not reopen it. Since 2022 the cost is lower (4.3 bp a month), but the front month is no longer priced above the volatility just realised. It reopens if that gap returns to about two points with a reason. |
  | IDEA-082 | The options P&L model and a different half-life rule for a one-session premium. The lead named both blockers before the EDA. Its third look stays unspent. |

- **What the theme learned about one-session premia and daily switching.**
  - Under the current screen gates, a premium that is earned on one dated session and then gone cannot pass,
    however large it is: the stronger it is, the lower its half-life (IDEA-075's simulation, IDEA-074's screen).
  - A daily book of event premia pays 2 to 5 bp per side on every switch. The premia found here are 1 to 4 bp per
    event on ETFs and a few bp per event on options. Only the 2 bp floor, with the band, brought one card
    (IDEA-074) to a powered test, and the test came out negative in validation.

## Next

- **Nothing in this theme is ready for a trial.** The theme closes with no open card.
- **Owner-level questions the theme surfaced** (facts only; the decisions are the owner's):
  - The IC half-life gate (≥ 1 session) rejects one-session event premia by construction. IDEA-075's simulation
    shows the size of that effect.
  - The native engine has no options P&L model. IDEA-020 and IDEA-045, and IDEA-079 to IDEA-082 here, all
    need one before any screen.
- **Data that would reopen a path**, for the weekly data-needs list (DX37):
  - a dated daily AUM or shares-outstanding history for leveraged and inverse ETFs, closed funds included
    (memo_G75 candidate (c); the ProShares CSV download needs the owner's OK);
  - option open interest by holder type (IDEA-076).
- **New cards that other themes could pick up**, each a new counted trial:
  - the delta-hedged 25-delta put wing on ES or OZB (from IDEA-079 and IDEA-080);
  - the ZB-against-ES implied-vol spread.
