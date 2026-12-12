# EDA plan — IDEA-088 option structure

*Written 2026-12-12 (researcher afml-etf-meta, theme option-structure, goal G102). Commit this file
**before** running any data (DX42, design §3a step 3). Anything added after the first data run goes
into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only, plus one committed file of an earlier EDA (named below). Descriptive panels and
checks read to the exploratory cutoff 2025-09-30. A P7 predictive look reads the training period
only, to 2021-12-31 (DX52); this plan runs none (§4).*

The question is the owner's: spot moves first and VIX jumps after, so both are late. Does the option
chain move first? This EDA times each chain measure against the spot fall and against VIX, fall by
fall, from 2010-06 (the first ES option session in the lake) to 2025-09-30. It also asks how much of
the chain is already in VIX and realized volatility, and how many independent falls the sample holds.

## 0. Definitions (fixed here, before any data)

**Timing.** Every value is placed at the session it becomes known, and an alarm at session $t$ uses
only values placed on or before $t$:
- SPY and IEF adjusted closes (the EDA loader, yfinance): at the session they describe.
- ES implied-vol features (`iv_cm`, built from settles): at their availability `date`.
- VIX and VIX3M (FRED `VIXCLS`, `VXVCLS`, through `load_fred`, point-in-time): one session after
  the session they describe (the lake's publication lag). This handicaps VIX by one session, so
  the vol yardstick also uses the ES 30-day at-the-money implied vol, placed like the skew (below).
- ES and OZB open interest and cleared volume: at the first session on or after their availability
  time (CME publishes them the next morning), read with the reader's point-in-time anchors
  `open_interest` and `cleared_volume`.
- The OZB front-expiry implied vol and risk reversal from IDEA-080's committed
  `knowledge/studies/2026-12-08_eda_idea080_treasury_vrp/data/daily_vol.csv` (one row per session,
  2010-07-01 to 2025-09-30): one session after the session they describe.

**Measures (eight, the whole candidate list).** Higher means more stress for every measure.

| id | definition | source |
|---|---|---|
| `es_skew` | `skew_30` $= (\sigma_{25p} - \sigma_{25c}) / \sigma_{atm}$ at 30 days constant maturity | `iv_cm` |
| `es_term` | `atm_iv_30 / atm_iv_90` (the 30/90-day at-the-money vol ratio; above 1 is an inverted curve) | `iv_cm` |
| `es_pc_oi` | total put open interest over total call open interest, all strikes and live expiries | ES chain |
| `es_pc_vol` | put cleared volume over call cleared volume, each summed over the last 5 sessions | ES chain |
| `es_otm_put` | 5-session cleared volume of puts with $K/F \le 0.95$ and 1 to 90 days to expiry, over the 5-session cleared volume of all options with 1 to 90 days to expiry; $F$ is that session's forward for that expiry in `iv_expiry` (rows without a forward are dropped and counted in P1) | ES chain + `iv_expiry` |
| `ozb_pc_oi` | total put over total call open interest, all OZB strikes and live expiries | OZB chain |
| `ozb_pc_vol` | OZB put over call cleared volume, each summed over the last 5 sessions | OZB chain |
| `ozb_skew` | $-\text{rr25}/\sigma_{atm}$ of the front OZB expiry (at least 7 days left): the put wing over the call wing in units of at-the-money vol | IDEA-080's daily file |

The ES chain measures read the option parents `ES`, `EW`, `EW1`, `EW2` and `EW4`, which are all
listed from 2010-06 or 2010-07. `EW3` (from 2016-02) and the Monday to Thursday weeklies (`E1A` to
`E5D`, from 2016-09 on) are left out, so that a listing date cannot step the ratios. P1 reports
their share of ES-complex volume by year.

**Standardisation and alarms.**
- $z_t = (x_t - \bar x)/s_x$ over the trailing 252 sessions to $t$, with at least 126.
- A measure is in alarm at $z_t \ge 1.5$.
- An alarm onset is a session in alarm after at least 21 sessions out of alarm.
- One threshold for every measure; it is not searched.

**Yardsticks (the coincident reads).**
- The **VIX alarm** is the first alarm of either VIX or the ES 30-day at-the-money implied vol
  (`atm_iv_30`), each z-scored the same way. This is the stricter yardstick, because it removes
  VIX's one-session handicap.
- SPY realized vol is $\sqrt{252}$ times the sd of SPY's last 21 daily log returns.
- VIX/VIX3M is the recorded IDEA-047 gate input, used in P8.
- On the bond side, the **bond vol alarm** is the first alarm of either the OZB front at-the-money
  implied vol or IEF's 21-session realized vol.

**Falls (the unit).**
- **SPY:** a zigzag on SPY adjusted closes at 10%, from 2010-06-07 to 2025-09-30. A peak $P$ is the
  highest close before the close falls 10% below it. The trough $T$ is the lowest close before the
  close next rises 10% above it.
- **IEF:** the same zigzag at 5%.
- A fall whose window starts before the first z-score is listed with its lead as "no data".

**Reads per fall and measure.**
- **Spot alarm:** the first session in $[P, T]$ with a close at or below $0.95 \times$ the close at
  $P$ (bonds: $0.975$).
- **Measure alarm $A$:** the first session in alarm in $[P - 63, T]$. With no alarm in the window,
  the measure "missed" and counts as last.
- **Lead over spot:** sessions from $A$ to the spot alarm, positive when the measure is first. Lead
  over VIX is defined the same way, and ties count as not first.
- **Lead over the peak:** sessions from $A$ to $P$, reported beside the others; it is not a decision
  read.
- **Fall still ahead at $A$:** $(c_A - c_T)/(c_P - c_T)$ on closes. It is 1 when $A \le P$ and 0
  when the measure missed.
- **False alarms:** alarm onsets outside every window $[P - 63, T + 21]$, per year of sessions
  outside those windows.
- **Fast crashes:** 2018-01-26 to 2018-02-08, 2020-02-19 to 2020-03-23 and 2025-02-19 to 2025-04-08.
  These are the three of IDEA-087's six inside the option sample. They are named by their dates, and
  a fall the zigzag does not find is reported as such.
- **Independent episodes:** falls whose windows $[P - 63, T]$ overlap, or lie within 126 sessions of
  each other, form one cluster.
- **"In most"** means more than half; a tie is not most (the tie rule of G93).

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** index hedgers (pension and insurance books, long-only managers, vol-target and risk-parity
  overlays) buy ES puts to protect equity. Dealers sell them and carry the short-put inventory.
- **Pressure:** when hedgers fear a fall, they buy more puts. That raises put prices relative to calls
  (skew), put open interest and put volume, most of all out of the money, and it lifts short-dated
  vol over long-dated.
- **Trace:** the chain's measures alarm before SPY's fall is visible (the spot alarm) and before the
  VIX alarm. On the bond side, OZB put demand alarms before IEF falls and before bond vol.
- **Returns:** a large part of each SPY fall is still ahead when the chain alarms, and the chain is
  quiet enough outside falls that a conditioner gives up little in calm years.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `put_side_dominates` | who | Standing hedgers are net long index puts: ES put open interest exceeds call open interest | `es_pc_oi` raw, median by year | above 1 in most years | at or below 1 in most years | descriptive |
| `demand_moves_price` | pressure | Put buying raises put prices: when put/call volume rises, skew rises with it | correlation of 5-session changes in `es_pc_vol` z and `es_skew` z, sampled every 5th session, with a Newey-West $t$ (lag 4) | positive | at or below 0 | descriptive |
| `lead_es_skew` | trace | `es_skew` alarms before the spot alarm and before the VIX alarm | lead table over the SPY falls | first on both in most falls | not first on both in most falls | descriptive |
| `lead_es_term` | trace | `es_term` alarms before the spot alarm and before the VIX alarm | as above | as above | as above | descriptive |
| `lead_es_pc_oi` | trace | `es_pc_oi` alarms before the spot alarm and before the VIX alarm | as above | as above | as above | descriptive |
| `lead_es_pc_vol` | trace | `es_pc_vol` alarms before the spot alarm and before the VIX alarm | as above | as above | as above | descriptive |
| `lead_es_otm_put` | trace | `es_otm_put` alarms before the spot alarm and before the VIX alarm | as above | as above | as above | descriptive |
| `lead_ozb_pc_oi` | trace | `ozb_pc_oi` alarms before IEF's spot alarm and before the bond vol alarm | lead table over the IEF falls | first on both in most falls | not first on both in most falls | descriptive |
| `lead_ozb_pc_vol` | trace | `ozb_pc_vol` alarms before IEF's spot alarm and before the bond vol alarm | as above | as above | as above | descriptive |
| `lead_ozb_skew` | trace | `ozb_skew` alarms before IEF's spot alarm and before the bond vol alarm | as above | as above | as above | descriptive |
| `beyond_vix_rv` | trace | The chain carries something VIX and realized vol do not | for each measure, the larger of its correlations with VIX z and with SPY realized-vol z (ES measures), or with OZB vol z and IEF realized-vol z (OZB measures), as an absolute value; the $R^2$ of its z on both | below 0.8 for most measures | at or above 0.8 for most measures (the earlier gates' trap: `rv_stress` read −0.88 with the vol scale) | descriptive |
| `fall_ahead_at_alarm` | returns | When a measure alarms, most of the fall is still ahead, so a conditioner could avoid it | median share of each SPY fall still ahead at the alarm, per ES measure | at least 0.5 for some measure | below 0.5 for every ES measure | descriptive |
| `false_alarms` | returns | The chain is quiet outside falls: no more alarm onsets a year than the VIX alarm | onsets a year outside the fall windows, per measure, against the VIX alarm's | at most the VIX alarm's rate | more than twice the VIX alarm's rate for most measures | descriptive |
| `episode_count` | returns | The sample holds enough independent falls and crisis months to test a conditioner | count of SPY and IEF falls, clusters, the 60/40's worst 10% of months from 2010-07 to 2025-09, and the power at the written prior | — (reported) | — | descriptive |
| `fail_fear_premium` | failure:bear_rebound | The alarm stays on into the rebound, so a conditioner misses the recovery | per ES measure, the share of the 63 sessions after each trough still in alarm, and SPY's return over those sessions | in alarm for a minority of the rebound | in alarm for most of the rebound in most falls (the failure holds) | descriptive |
| `fail_fast_crash` | failure:vol_spike | In fast crashes from calm the chain is late too | lead over spot in each of the three fast crashes, per ES measure | some measure first in at least 2 of 3 | every measure late or missing in at least 2 of 3 (the failure holds) | descriptive |
| `fail_calm_noise` | failure:low_vol | Alarms in calm markets are noise | per measure, alarm onsets a year in `low_vol` sessions and in the other sessions | — (reported) | — | descriptive |
| `fail_option_mix` | failure:post_2021 | After 2021 the volume measures mean something else (weekly and zero-day options took volume) | per measure, the lead and false-alarm rate in falls up to 2021 and after; the left-out parents' share of ES-complex volume by year | similar before and after | the lead turns from first to last after 2021 for most measures (the failure holds) | descriptive |
| `fail_dealer_hedging` | failure:dealer_hedging | Dealers hedge their short puts in the futures at once, so the chain cannot lead (not measurable: no dealer positions, no signed option volume) | Not measured; the EDA names the gap | — | — | descriptive |

The fifth failure condition on the card is dealers hedging their short puts in the futures at once,
so the chain cannot lead. It is not measurable here: the lake holds no dealer positions and no
signed (buy or sell) option volume.

*2026-12-12, after the data run:* the row `fail_dealer_hedging` above was added to the table. Before
any data, the plan stated this condition only in the paragraph above, and `eda check` counts
`failure:` rows in the table. The row adds no test, as for IDEA-087's `fail_crowding`.

## 3. Standard panels

- **P1 signal and input audit** — required: the coverage, missing share and distribution of each
  measure, raw and as z; the rows dropped for lack of a forward; the left-out parents' share of
  ES-complex volume by year; a figure of each measure's z over time.
- **P4 events, regimes and change over time** — required: each measure's mean z by regime
  (`vol_spike`, `low_vol`, `high_vol`, `bear_rebound`, `post_2021`) and by period (2010–2016,
  2017–2021, 2022–2025-09). The figure is the average path of each measure's z from $P - 63$ to
  $T + 21$ over the SPY falls, beside the VIX z and SPY's drawdown.
- **P8 redundancy** — required: the correlation matrix of the measures' z with VIX z, ES at-the-money
  implied-vol z, SPY realized-vol z, VIX/VIX3M z and each other (levels, daily, 2011 on), and the
  $R^2$ of each measure's z on VIX z and SPY realized-vol z.
- **P2 linear relation (beta ± NW SE)** — not used: the question is timing within falls, not a linear
  beta on returns.
- **P3 tails (exceedance correlation, tail beta)** — not used: the tail question is the fall-by-fall
  read itself.
- **P5 multi-asset rotation** — not used: a time-series card, not a cross-sectional one.
- **P6 futures curve** — not used: no futures curve enters; the option term ratio is a measure here.

The conditioner's yardstick book is the 60/40 (SPY/IEF). `rp_trend_book_v1` is a backtest output, not
lake data. Its own drawdowns are not read here and are left to a recorded condition test.

## 4. P7 predictive looks (counted; at most 3)

None. Every candidate look is far under power 0.20 at the written prior, so the EDA spends no trial:
- The card's crisis-month read has $n$ = 18 and `n_trials` 8, with power 0.023 at $d$ 0.10.
- A time-series look of a measure's z on the 60/40's next 21 sessions over the training period has
  about 130 non-overlapping months. At $|IC|$ 0.05 its power is 0.034 (at BH $p \le 0.067/8$).

The lead read above is descriptive, fall by fall, like the timing reads of the IDEA-086 and IDEA-087
EDAs.

- none

## 5. Output

- `eda.md`, filled from `eda_results.json` with `python -m knowledge.shared.eda fill`.
- `data/measures.csv`: daily measures, their z and the yardsticks.
- `data/falls.csv` and `data/leads.csv`: the SPY and IEF falls and the per-fall, per-measure reads.
- `eda_assets/`: the event-study figure, the lead table and the z paths.
- `build_measures.py` builds the measure file from the lake; `checks.py` holds one `@eda_check` per
  row of §2; `run_panels.py` holds P1, P4 and P8.
