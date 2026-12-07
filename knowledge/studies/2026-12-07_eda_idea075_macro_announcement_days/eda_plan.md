# EDA plan — IDEA-075 macro-announcement days pay the risk bearer

*Written 2026-12-07 (researcher afml-etf-meta, plan goal G67). Committed and pushed **before** any data
run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post
hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*

*Inputs.* (1) The macro release calendar, lake `official/events/us_macro/native` (FOMC from the Federal
Reserve's calendar pages, CPI and payrolls from the FRED release calendar; owner sign-off WARN
2026-11-03; from 2000-01). (2) Daily total returns of the 104 core ETFs (`config/universe/core_etfs.yaml`,
role core), lake yfinance `etf_bars`. (3) FRED `VIXCLS` and `DGS2` (PIT). (4) Treasury auction
calendar, lake `official/auctions/us_treasury/native` (owner sign-off WARN 2026-11-04), for redundancy
only. (5) Regime states from `alpha_research/signals/regimes.py`.

*What was already seen before this plan:* the event calendar's dates, kinds, scheduled flags and
release hours, and each ETF's first trading date, to count the breadth on the card (688 announcement
sessions and 53,740 announcement-day × ETF pairs to 2021-12-31). No ETF return, no VIX value, no yield
and no auction date has been read.

**Fixed definitions (used by every row below).**

- *Announcement session.* A session of the ETF panel on which a scheduled FOMC decision (the calendar's
  `scheduled` flag; the 16 unscheduled actions are left out), a CPI release or a payroll release falls.
  CPI and payrolls are released at 08:30 ET and FOMC decisions at 14:00 or 14:15 ET, all before the
  close, so the close-to-close return of that session contains the release. An event on a day the panel
  lacks moves to the next session.
- *Availability.* The schedule is published ahead of each year (FOMC) or months ahead (BLS release
  calendars), so whether session $t+1$ is an announcement session is known at the close of $t$. The
  lake stores the release time, not the date the schedule was published; this is a stated limit, not a
  measured one.
- *Announcement score.* For ETF $i$ and session $t$: $s_{i,t} = 1$ if session $t+1$ is an announcement
  session, $0$ otherwise; NaN where the ETF has no return at $t+1$ or no 63-session history at $t$.
- *FOMC score.* $s^{F}_{i,t} = 1$ if session $t+1$ is a scheduled FOMC session; NaN if it is a CPI or
  payroll session that is not an FOMC session (so the comparison is FOMC sessions against sessions with
  no announcement); 0 otherwise.
- *Vol-scaled return.* $\tilde r_{i,t+1} = r_{i,t+1}\,\dfrac{0.08/\sqrt{252}}{\hat\sigma_{i,t}}$, with
  $\hat\sigma_{i,t}$ the standard deviation of the 63 daily total returns up to and including $t$ (an 8%
  annual vol target, known at $t$).
- *Asset class.* From the `bucket` field of `core_etfs.yaml`: rates (ust_short, ust_belly,
  ust_intermediate, ust_long, ust_strips, tips, mbs, munis, us_aggregate), credit (ig_credit, hy_credit,
  em_debt_usd, em_local_debt, floating_rate, bank_loans, convertibles, preferreds), commodity (gold,
  silver, crude_oil, copper, agriculture, broad_commodity, natural_gas, wheat, platinum, palladium),
  equity (every other bucket): 77 equity, 10 commodity, 9 rates, 8 credit.
- *Prior effect, for the power and cost rows.* $\mu/\sigma = 0.04$ per announcement session (card
  prior).
- *Second moments only outside §4.* No descriptive row reads the mean ETF return on announcement
  sessions: they read standard deviations, correlations, VIX and yield changes. The mean is read only
  by the three P7 looks.

## 1. Economic chain

- **Who:** investors exposed to macro risk who will not carry a scheduled jump: they cut exposure or
  buy protection before the release (the payers); whoever holds the asset through the session bears the
  jump and is paid.
- **Pressure:** a scheduled release resolves a large block of macro uncertainty in one session, and it
  hits every asset at once, so the risk carried through the session is large and systematic (it cannot
  be diversified away across ETFs).
- **Trace:** uncertainty builds into the release and is resolved by it: implied volatility (VIX) rises
  in the session before an announcement and falls over the announcement session; the announcement
  session's return variance is higher than other sessions'.
- **Returns:** each ETF's vol-scaled return on announcement sessions is higher than on its other
  sessions (within the ETF, its drift removed); largest in equities, at FOMC sessions; smaller since
  2015.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `announcement_risk_is_large` | who | Announcement sessions carry more risk than other sessions, so there is a jump to be paid for carrying | Per asset class and event kind: the standard deviation of the vol-scaled return $\tilde r$ on announcement sessions over that on non-announcement sessions, 2000-01 to 2025-09, every ETF-session pooled within the class; bootstrap 95% band over dates (500 draws) | ratio 1.1 to 1.6 in rates for CPI and payrolls, above 1 in equity for FOMC and CPI | ratio below 1 in every class for every kind | descriptive |
| `news_is_systematic` | pressure | On announcement sessions the ETFs move together more, so the risk carried cannot be diversified away | The ETFs live on every session from 2006-01-03 to 2025-09-30 (fixed set): correlation matrix of $\tilde r$ on announcement sessions and on other sessions; share of variance of the first principal component and the participation ratio $(\sum\lambda)^2/\sum\lambda^2$ (effective number of independent ETFs); bootstrap band over dates (500 draws) | first-component share higher on announcement sessions by 0.03 or more | first-component share lower on announcement sessions, outside the band | descriptive |
| `vix_builds_and_resolves` | trace | Uncertainty builds before the release and is resolved by it | $\Delta \log$ VIXCLS over the announcement session ($t$ to $t+1$, $t+1$ an announcement session) and over the session before it, against all other sessions: mean difference with NW $t$ (lag 5), by kind, 2000-01 to 2025-09 | negative over the announcement session (FOMC at least, $t \le -2$); positive or zero over the session before | mean change over the announcement session $\ge 0$ for every kind | descriptive |
| `p7_1_all_announcements` | returns | The announcement score times each ETF's next-session vol-scaled return, within the ETF | P7-1 (§4) | slope > 0, IC about 0.013 | slope ≤ 0 | predictive |
| `p7_2_fomc` | returns | The same for scheduled FOMC sessions against sessions with no announcement | P7-2 (§4) | slope > 0, larger than P7-1's | slope ≤ 0 | predictive |
| `p7_3_since_2015` | failure:post_2021 | The all-announcement read in 2015–2021, after the drift is reported to have faded | P7-3 (§4) | slope > 0, smaller than P7-1's | — (a smaller or zero slope here is the failure condition, not a refutation of the chain) | predictive |
| `score_shape_and_costs` | returns | The score is tradable: few switches a year and an effect per session above round-trip costs | Share of sessions with score 1 per ETF (2000-01 to 2025-09); runs of consecutive announcement sessions; round trips a year. Break-even cost per side $= 0.5 \times 0.04 \times \hat\sigma_i$ in bp (the prior effect on the ETF's own median daily sd); count of ETFs whose break-even is above 1 bp a side, by class | 30 to 34 round trips a year; break-even above 1 bp a side for most equity ETFs, below it for most rates ETFs | break-even below 1 bp a side in every ETF | descriptive |
| `power_at_prior` | returns | The P7 reads can detect the prior effect | Synthetic: the real score; vol-scaled returns are whole real training dates (2000-01 to 2021-12) drawn at random with replacement (the cross-ETF correlation kept, the link to the score broken), each placed on a target date with that date's live-ETF mask; plus a planted $\mu = 0.04$ (in units of $\tilde r$'s daily sd) on announcement sessions; 200 draws; detection rate of P7-1's statistic (pooled within, Driscoll–Kraay) at one-sided $p \le 0.05$, and the same 200 draws without the plant for the null band | detection 0.5 or more | detection below 0.2 (the looks are spent on a test that cannot see the prior) | descriptive |
| `noise_in_high_vol` | failure:high_vol | Release-day noise swamps the premium when volatility is high | Raw daily return sd on announcement sessions inside and outside `high_vol`, per class; the prior effect in bp ($0.04\hat\sigma$) as a share of one announcement-session sd inside and outside | sd 1.5 to 2.5 times higher inside `high_vol` | — (descriptive; sizes the failure state) | descriptive |
| `fomc_news_at_zlb` | failure:zero_rates | At the zero lower bound FOMC decisions move short rates less | $\lvert\Delta\text{DGS2}\rvert$ on FOMC sessions over $\lvert\Delta\text{DGS2}\rvert$ on non-announcement sessions, inside and outside `zero_rates` (medians; bootstrap band over dates) | ratio lower inside `zero_rates` | — (descriptive) | descriptive |
| `bear_share` | failure:equity_bear | Part of the sample sits in equity bear markets, where the news resolves against the holder more often | Share of announcement sessions inside `equity_bear` and inside `high_vol`, 2000-01 to 2021-12 | 10% to 25% | — (descriptive; says how much of P7-1 sits in the failure state) | descriptive |
| `risk_by_class` | failure:asset_class | Whether the announcement risk reaches bonds, credit and commodities at all (no regime proxy marks it) | From `announcement_risk_is_large`: the class-by-kind table of sd ratios, and each class's share of the 53,740 announcement-day × ETF pairs | rates react to CPI and payrolls (ratio above 1.1), commodities least | — (descriptive) | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the pressure
and trace rows hold and P7-1 or P7-2 has slope > 0 with one-sided $p \le 0.05$; **not supported** if
`vix_builds_and_resolves` is refuted and P7-1's slope is ≤ 0, or if P7-1 and P7-2 both have slope ≤ 0;
otherwise **inconclusive at this power**, read with `power_at_prior`. The recommendation (spec,
conditioner, narrow or close) follows in `eda.md` §8; the lead decides. This EDA writes and runs no
spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, duplicates and sentinels of the 104 ETFs'
  returns (`panels.audit`); the calendar's own audit (unique dates per kind, scheduled and unscheduled
  FOMC, release hour, events per year, weekday and day of month of each kind, events moved to the next
  session); the score's share of 1 per ETF, its ACF, and the weekday on which announcement sessions
  fall.
- **P4 events, regimes and change over time** — required: the owner's event list
  (`knowledge/shared/eda/events.yaml`, anchors verified first) with the announcement sessions inside
  each event window counted; the announcement-session share by regime (`high_vol`, `zero_rates`,
  `equity_bear`, `hiking_cycle`, `qe_expanding`, `post_2021`); announcement sessions per year by kind;
  the yearly ratio of announcement-session sd to other-session sd of the equity class (a second moment,
  over time).
- **P8 redundancy** — required, on the date-level score (the same for every ETF):
  `redundancy_ts` of the announcement score and the FOMC score against a month-end flag (the last 3
  and first 2 sessions of each month: the IDEA-006 / turn-of-month window), IDEA-074's auction windows
  (a flag for each of IDEA-074's five Treasury ETFs: the next return falls in the 5 sessions up to and
  including an auction of its bucket, or in the 5 after it; IDEA-074's own definitions, coupon auctions
  above $100mn, announced on or before $t$), an option-expiry flag (the third Friday of each month),
  Monday and Friday; the share of announcement sessions that also fall in each (month-end; each
  Treasury ETF's pre-auction and post-auction window); the overlap of the three kinds with each other.
- **P2 linear relation (beta ± NW SE)** — not used: the card is a calendar timing effect, not a
  relation to a driver series.
- **P3 tails (exceedance correlation, tail beta)** — not used: the systematic part is read by
  `news_is_systematic` on whole announcement sessions, not in the tails.
- **P5 multi-asset rotation** — not used: the card is a time-series timing card read within each ETF;
  the cross-ETF structure is `news_is_systematic`.
- **P6 futures curve** — not used: no futures in this card.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `flow_positioning` (evidence `novel`), run through
`knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
`scope="time_series"`, `pooling="pooled_within"` (fixed effects per ETF, Driscoll–Kraay $t$), horizon
1 session, on the 104 core ETFs (each from its 64th session). Each is run once.

- P7-1: does the announcement score (scheduled FOMC, CPI and payroll sessions) predict each core ETF's next-session vol-scaled total return within the ETF, horizon 1 sessions, time_series
- P7-2: does the FOMC score (scheduled FOMC sessions against sessions with no announcement; CPI and payroll sessions left out) predict each core ETF's next-session vol-scaled total return within the ETF, horizon 1 sessions, time_series
- P7-3: does P7-1 hold in 2015-2021 alone (score and returns from 2015-01-02 to 2021-12-31), horizon 1 sessions, time_series
