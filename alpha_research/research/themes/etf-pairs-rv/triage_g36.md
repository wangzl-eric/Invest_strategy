# 2026-12-03: created by Claude (researcher etf-pairs-rv, plan goal G36, triage). Part (a), the groups, the
# split, the held-back pairs, the pairs left out and the earlier reads, is committed and pushed before any
# data read (review roster_change-4 F12, F13, F15). Later parts are added below it.
# 2026-12-03: G37 correction (review theme_stop-6 F1): G-miner moves to discovery; HYG–BKLN is the only held-back pair.

# Triage G36 — theme etf-pairs-rv (spread reversion between similar ETFs, long-only switch)

Lens: DX45 pilot lens (`docs/plans/2026-11-30_discovery_eda_design.md` section 8). Universe: the core pool
(`config/universe/core_etfs.yaml`, version 2). Screen form fixed in the theme file: one time-series spec per
candidate on the legs of disjoint pairs in the held-back groups, the switch (held leg 1, twin 0),
`rebalance_days: 22`, `primary_horizon: 21`, `gate_rules: 2`.

## (a) Groups, split and pairs — fixed before any data read

**Status of this part.** Written from the config, the IDEAS cards, the verdicts, the ledger rows the reviewer
quoted and the theme folders. No price, return, volatility or correlation was read for it.

### Groups

"Similar" is the same asset class and the same main driver. A pair differs on one dimension at a time.

| Group | Legs (core pool bucket) | Main driver |
|---|---|---|
| G-curve | SHY (ust_short), IEI (ust_belly), IEF (ust_intermediate), TLT (ust_long), ZROZ (ust_strips); neighbours TIP (tips), AGG (us_aggregate) | US rates, by duration |
| G-style | SPY (us_equity_large), IWM (us_equity_small), IJH (us_midcap), RSP (us_equal_weight), IWD (us_value), IWN (us_small_value), IWO (us_growth), QUAL (us_quality), USMV (us_min_vol), MTUM (us_momentum), SCHD (us_dividend) | US equity beta, split by size and style |
| G-country | EWU (uk), EWG (germany), EWQ (france), EWL (switzerland), EWI (italy), EWP (spain), VGK (europe_equity), EWJ (japan_equity), EWC (canada), EWA (australia) | developed-market equity beta and its currency |
| G-credit | LQD (ig_credit), HYG (hy_credit), BKLN (bank_loans), FLOT (floating_rate), CWB (convertibles), PFF (preferreds) | US corporate credit spread |
| G-metal | GLD (gold), SLV (silver), PPLT (platinum), PALL (palladium) | precious-metal price |
| G-miner | GDX (gold_miners), GDXJ (junior_gold_miners), SILJ (silver_miners) | precious-metal miners' equity; never paired with a metal |

**IWN is in** (review F13 (c)). IWD is large value and IWO small growth, so IWD–IWO differs on two dimensions
and is left out. IWN (small value) makes two one-dimension pairs: IWN–IWO (value against growth, both small)
and IWD–IWN (large against small, both value). COPX (copper_miners) is out of G-miner: its metal is copper,
and this session read it in G28.

### Volatility-ratio bound (review F11), fixed before data

A pair enters only if the ratio of its legs' stated risk measures is at most **2**, the larger over the
smaller. The measure is fixed per group from issuer or index figures, not from the lake:

- G-curve: effective duration.
- G-credit: spread duration where the issuer states it, otherwise effective duration.
- G-style, G-country, G-miner: equity beta to SPY (G-miner: beta to GDX).
- G-metal: there is no stated measure. The long-run volatility from published commodity references is used.

The figures below are from memory of issuer and index pages. They are **unverified** and get checked against
the issuer pages before G5's scan plan is final. A pair near the bound (1.8 to 2.2) is flagged.

| Leg | Measure (unverified) | Leg | Measure (unverified) |
|---|---|---|---|
| SHY | duration ≈ 1.9 | IEI | ≈ 4.4 |
| IEF | ≈ 7.2 | TLT | ≈ 16.5 |
| ZROZ | ≈ 27 | AGG, TIP | ≈ 6.0, ≈ 6.7 |
| LQD | duration ≈ 8.3 | FLOT | ≈ 0.1 |
| HYG | spread duration ≈ 3.2 | BKLN | spread duration ≈ 2 (loan maturities ≈ 4–5 y, repricing) |
| PFF | duration ≈ 4–5, equity beta ≈ 0.4 | CWB | equity beta ≈ 0.6–0.7 |
| GDXJ / GDX | beta ≈ 1.2–1.3 | SILJ / GDX | beta ≈ 1.3–1.5 |
| SLV / GLD | vol ≈ 1.8× | PALL / PPLT | vol ≈ 1.3× |

### Earlier reads of each group (review F12)

"Relative read" means an earlier test or EDA read the legs' returns against each other (a rank, a spread, a
reversal, a pair); "moment read" means only unconditional moments (volatility, correlation, drift) or a
timing score against cash.

| Group | Relative reads | Moment and timing reads | Read by this session |
|---|---|---|---|
| G-curve | IDEA-049 duration carry: TS **PASS** (ledger row 10, never re-screened, DX52) and XS FAIL (row 11) on SHY, IEI, IEF, TLT, ZROZ; IDEA-005 issuance mix XS FAIL (row 15); IDEA-050 (row 12, duration buckets); VERDICT-003 steepener/flattener; IDEA-063 EDA (TIP minus IEF, 2004-01 to 2025-09-30) | IDEA-058 (card closed at triage, no trial); G25 (etf-macro-vol-ts) and G31 (trend-meta-ts) on all 104 picks | **yes**: G28 read TLT and IEF moments to 2021 and 2025-09 |
| G-style | IDEA-055 and IDEA-056 XS FAIL on SPY, IWM, QUAL, USMV, IWD, IWN, IWO (VERDICT-016); IDEA-059 (SPY–IWM spread z-score lag-21 autocorrelation printed); IDEA-064 and IDEA-066 EDAs (77 equity ETFs, cross-sectional ranks) | G25, G31 | **yes**: G28 read SPY moments |
| G-country | IDEA-062 country long-term reversal XS FAIL (relative returns and reversal, the lens itself); IDEA-064 and IDEA-066 EDAs; IDEA-055, IDEA-056 (EWJ, VGK) | G25, G31 | no |
| G-credit | IDEA-017 (HYG against SPY, FAIL): HYG against equity, not against a credit leg. No read of two credit legs against each other was found | IDEA-058 (card closed at triage, no trial); G25, G31 | no |
| G-metal | none found within the group | IDEA-058 (card only); G25, G31 | **yes**: G28 read GLD moments |
| G-miner | none found within the group | G25, G31 | no (COPX, read in G28, is not in the group) |

Note on G25 and G31: the lead's message names "your own G25/G28 reads". G25 was the etf-macro-vol-ts
session's triage, not this session's. This session's reads are G28 and its G30 figures (SPY, TLT, IEF, GLD,
COPX, CPER). G25 and G31 read moments of every core pick, credit and miners included, so no group is
"never touched" in DX45's strict sense. The design's limitation note accepts that; the rule below uses
the stronger condition that matters for a confirm side: no relative read.

### Split rule, fixed before it was applied

A group is **held back** when all three hold:
1. no earlier test or EDA read two of its legs against each other (column "Relative reads" empty, or only a
   leg against something outside the group);
2. this session never read any of its legs;
3. it has at least one pair inside the volatility-ratio bound.

Every other group is a **discovery** group.

| Group | Rule 1 | Rule 2 | Rule 3 | Side |
|---|---|---|---|---|
| G-curve | fails (IDEA-049, VERDICT-003, IDEA-063 …) | fails (G28) | — | discovery |
| G-style | fails (IDEA-055/056/059/064/066) | fails (G28, SPY) | — | discovery |
| G-country | fails (IDEA-062, IDEA-064/066) | holds | — | discovery |
| G-credit | holds (IDEA-017 is HYG against SPY) | holds | holds (HYG–BKLN) | **held back** |
| G-metal | holds | fails (G28, GLD) | — | discovery |
| G-miner | holds | holds | holds (GDX–GDXJ) | **held back** |

**Correction, 2026-12-03 (G37, review theme_stop-6 F1).** The G-miner row of the earlier-reads table is
wrong. The IDEA-064 EDA (`knowledge/studies/2026-12-01_eda_idea064_52w_high/`) and the IDEA-066 EDA
(`knowledge/studies/2026-12-02_eda_idea066_bear_gate_momentum/`) ranked GDX, GDXJ and SILJ against each
other inside their 77-ETF cross-sectional panels. The G-style and G-country rows already count those same
EDAs as relative reads, so the G-miner row must too. The corrected rows, which the split protocol carries
from here on:

| Group | Relative reads | Rule 1 | Side |
|---|---|---|---|
| G-miner | IDEA-064 and IDEA-066 EDAs (GDX, GDXJ, SILJ ranked in the 77-ETF panels) | fails | **discovery** |
| G-credit | none within the group (IDEA-017 is HYG against SPY) | holds | **held back** |

So **HYG–BKLN is the only held-back pair**. GDX–GDXJ is discovery data and must not be used as unread
confirm-side data by a later theme. Part (e) below was run on both pairs; G37 re-ran it on HYG–BKLN
alone (part (f)). The rule itself is unchanged; the error was in applying rule 1 to one row.

### Disjoint pairs of the held-back groups (the screen's universe)

| Pair | Dimension that differs | Ratio (unverified) | Why this pair |
|---|---|---|---|
| HYG–BKLN | fixed-rate bonds against floating-rate loans, both below investment grade | ≈ 1.6 | same driver (sub-IG credit spread); the one credit pair inside the bound with one dimension |
| GDX–GDXJ | large against junior gold miners | ≈ 1.25 | same metal; size is the one dimension |

Each leg is in one pair. The screen's universe is these 4 legs, 2 pairs.

### Pairs left out, with the reason

| Pair or leg | Reason |
|---|---|
| SPY–IWM, TIP–IEF | out of scope (Prior work: IDEA-059 printed the SPY–IWM statistic; IDEA-063's EDA fitted TIP minus IEF) |
| IWD–IWO | two dimensions (size and style) |
| SHY–IEI (≈ 2.3), IEF–TLT (≈ 2.3), SHY with any longer leg | duration ratio above 2 |
| LQD–FLOT (≈ 80) | duration ratio far above 2 |
| LQD, PFF, CWB, FLOT in G-credit | no partner with the same main driver inside the bound: LQD is an IG duration bond (its duration twin AGG sits in G-curve, a discovery group, so pairing it would read discovery data for the confirm side); PFF carries bank-capital and call risk; CWB is equity-driven (an embedded option); FLOT is IG floating, and its only floating twin BKLN is taken by HYG–BKLN, where the credit driver matches |
| HYG–LQD | two dimensions (rating and duration), ratio ≈ 2.6 |
| SILJ | the third miner: GDX–SILJ and GDXJ–SILJ change the metal as well as the size, and each leg sits in at most one pair |
| COPX, any metal–miner pair | out of scope (copper; cross asset class) |
| VGK with a euro-area country | VGK holds the country, so the spread is part of one basket against the whole |

### Discovery pairs (for G5's scan, read to 2025-09-30, slow route)

Inside the bound, one dimension each, legs may repeat (the scan counts each pair as a test):

- G-curve: IEI–IEF, TLT–ZROZ, AGG–IEF (MBS and credit against Treasuries at like duration). A curve pair
  loads on duration carry, which is IDEA-049's recorded PASS; any curve candidate states family
  `rates_curve` and is compared with IDEA-049's book before a card (review F12).
- G-style: IWN–IWO, IWD–IWN, SPY–RSP, SPY–IJH, IJH–IWM, SPY–QUAL, SPY–USMV, SPY–MTUM, SPY–SCHD.
- G-country: EWG–EWQ, EWI–EWP, EWU–EWL, EWC–EWA.
- G-metal: GLD–SLV (≈ 1.8, flagged near the bound), PPLT–PALL.

That is 18 discovery pairs. G-style's prior is one-month continuation, not reversal (IDEA-059's written
prior), and G-country's is IDEA-062's wrong-sign reversal.

### Failure conditions and their proxies (review F13 (d))

1. **The spread holds a real factor that trends.** HYG–BKLN: the rate leg (fixed against floating) trends with
   rates, proxy `rates_rising` / `hiking_cycle`. GDX–GDXJ: the size and leverage factor inside miners trends
   with the gold price; `regimes.py` has no gold or miner-size proxy, and the only measure of the trend is
   the spread itself, which would be the score, so it cannot be measured apart from it. (Discovery groups:
   curve `rates_rising` / `rates_falling`, country `dollar_rally`, style none, for the same reason as the
   miners.)
2. **Correlations break in a crisis and spreads jump.** Proxy `vol_spike` and `high_vol` (VIX). For credit,
   the ETF discount to NAV in stress is the trace; NAV data is not in the lake.
3. **Switching costs eat the edge, and the 22-session hold caps the switches.** Not a market state, so no
   `regimes.py` proxy. It is measured directly: the paths charge both legs' costs per switch and count the
   switches; the screen's spanning alpha is net of both legs' costs.

## (b) Data and the discovery moments

- Source: lake `yfinance/bars/etf_us/1d`, field `tr_index`, through the signal bundle (clock 2025-09-30).
  Verify WARN 2026-11-29 (owner sign-off WARN 2026-11-18); ETF-KI-2 and ETF-KI-3 known. Live source: the
  same free daily pull.
- Read: the 26 legs of the 18 discovery pairs only. Counted moments: annual volatility, the volatility
  ratio, the daily return correlation and the spread's volatility. No drift, half-life, variance ratio,
  ADF, Hurst or autocorrelation was read. No held-back leg (HYG, BKLN, GDX, GDXJ) was loaded; their
  numbers below are named priors.
- Split days (review F14): 10 leg-days where the close-to-close return and the `tr_index` return differ by
  more than 20% (ETF-KI-3, splits in `close`), and **0** moves above 50% in `tr_index`. Spreads are built
  from `tr_index`, and G5's tool must do the same.
- Script [`triage_g36.py`](triage_g36.py), output [`triage_g36_output.json`](triage_g36_output.json).

| Pair | From | Years | Vol (a / b) | Ratio | Corr | Spread vol |
|---|---|---|---|---|---|---|
| IEI–IEF | 2007-01 | 18.7 | 0.041 / 0.070 | 1.69 | 0.94 | 0.034 |
| TLT–ZROZ | 2009-11 | 15.9 | 0.151 / 0.235 | 1.55 | 0.97 | 0.095 |
| AGG–IEF | 2003-09 | 22.0 | 0.052 / 0.068 | 1.30 | 0.77 | 0.044 |
| IWN–IWO | 2000-07 | 25.1 | 0.239 / 0.252 | 1.05 | 0.91 | 0.105 |
| IWD–IWN | 2000-07 | 25.1 | 0.192 / 0.239 | 1.24 | 0.90 | 0.108 |
| SPY–RSP | 2003-05 | 22.4 | 0.187 / 0.200 | 1.07 | 0.96 | 0.056 |
| SPY–IJH | 2000-05 | 25.3 | 0.193 / 0.217 | 1.12 | 0.92 | 0.084 |
| IJH–IWM | 2000-05 | 25.3 | 0.217 / 0.241 | 1.11 | 0.96 | 0.072 |
| SPY–QUAL | 2013-07 | 12.2 | 0.172 / 0.174 | 1.01 | 0.98 | 0.033 |
| SPY–USMV | 2011-10 | 13.9 | 0.169 / 0.137 | 1.24 | 0.90 | 0.075 |
| SPY–MTUM | 2013-04 | 12.4 | 0.172 / 0.196 | 1.14 | 0.90 | 0.085 |
| SPY–SCHD | 2011-10 | 13.9 | 0.169 / 0.156 | 1.08 | 0.90 | 0.073 |
| EWG–EWQ | 1996-03 | 29.5 | 0.254 / 0.248 | 1.03 | 0.89 | 0.119 |
| EWI–EWP | 1996-03 | 29.5 | 0.271 / 0.267 | 1.02 | 0.84 | 0.153 |
| EWU–EWL | 1996-03 | 29.5 | 0.226 / 0.210 | 1.08 | 0.73 | 0.160 |
| EWC–EWA | 1996-03 | 29.5 | 0.223 / 0.264 | 1.19 | 0.68 | 0.197 |
| GLD–SLV | 2006-05 | 19.4 | 0.177 / 0.313 | 1.77 | 0.79 | 0.204 |
| PPLT–PALL | 2010-01 | 15.7 | 0.236 / 0.337 | 1.43 | 0.59 | 0.274 |

Every discovery pair's measured volatility ratio is inside the bound of 2 fixed in part (a). GLD–SLV
(1.77) is the nearest to it. IEI–IEF and TLT–ZROZ are inside the bound but are duration bets of 1.6× and
1.55×, the case review F11 warns about: on the curve the switch is mostly a duration switch.

## (c) Economic chain per group

Common link: a holder who needs liquidity, rebalances, tax-loss swaps between two similar funds or tracks
an index event trades one leg; outside stress, creation and redemption pin each ETF to its basket, so
the pressure has to show in the baskets; the cheap leg earns the reversal while the switch holds it. Who
pays is the liquidity-demanding holder. It persists because the legs' baskets differ, so creation and
redemption cannot close the spread, and capacity is small.

| Group | Basket-level pressure (who) | Trace in the spread that separates pressure from news | Switch's return | Failure 1 (trending factor) | Failure 2 |
|---|---|---|---|---|---|
| G-credit (held back) | retail loan-fund flows (BKLN outflows 2014–2015, 2018 Q4, 2020-03) and HY fund outflows in sell-offs; dealers' balance sheet limits | ETF discount to NAV and a flow print in the leg that cheapens (NAV not in the lake); the spread reverting with no change in the rate path | holds the leg whose spread to its twin widened on flow, earns the convergence | rate path (fixed vs floating): `rates_rising`, `hiking_cycle` | `vol_spike`, `high_vol` |
| G-miner (held back) | GDXJ's index rebalances and its size against its holdings' float (2013 reconstitution); retail flows chasing gold | a jump in the GDXJ–GDX spread on index-event dates with no matching gold move | holds the leg cheapened by the event | junior leverage to gold: no `regimes.py` proxy, the trend is the spread itself | `vol_spike`, `high_vol` |
| G-curve (discovery) | LDI and reserve buyers at the long end, bill supply at the short end | spread moves with auction or refunding dates, not with the rate path | holds the cheap tenor, which is the higher-carry one: IDEA-049's edge | `rates_rising` / `rates_falling` | `vol_spike` |
| G-style (discovery) | index reconstitution (June Russell), factor fund flows | spread jumps at reconstitution dates | holds the leg the event cheapened | value/growth and size cycles: no proxy; IDEA-059's prior says one-month continuation | `vol_spike` |
| G-country (discovery) | country-fund flows and benchmark changes | spread moves not matched by the currency | holds the cheap country | currency: `dollar_rally` (USD-wide only) | `vol_spike` |
| G-metal (discovery) | industrial demand for silver, platinum, palladium against gold's monetary demand | ratio moves with no change in industrial output | holds the cheap metal | growth cycle: no proxy | `vol_spike` |

Failure 3 (costs and the hold cap) is not a state; it is measured on the paths and in the screen's net
spanning alpha (part (a)).

## (d) Scan plan for G5's tool (discovery groups only, to 2025-09-30, slow route)

- Inputs: log(`tr_index`_A / `tr_index`_B) of the 18 discovery pairs in part (a), each from its later
  leg's first date. Split days in the inputs are counted and must be 0.
- Statistics (DX45 section 4): OU half-life by AR(1) on the log spread; variance ratio at 22, 63 and 126
  sessions; ADF on the spread and Engle–Granger on the two log prices; Hurst exponent; spread return
  autocorrelation at lag 21 inside and outside `vol_spike`; lead–lag of the two legs at 1 to 5 sessions.
- Half-life range: 22 sessions at the low end (the hold) and 126 at the high end. The upper end is the
  prior's: at 126 the held-back pairs' 15 years give about 30 half-lives, and the switch still gets a
  new decision every 22 sessions.
- Tests counted: 18, one per pair. The primary statistic is the ADF p of the log spread; the others are
  diagnostics and are not counted.
- Candidate rule, applied in this order:
  1. half-life in [22, 126] and ADF p ≤ 0.05 / 18;
  2. half-life in range in both halves of the pair's discovery window;
  3. the expected reversion over 22 sessions at the measured half-life and spread volatility is at least
     twice the round trip of a switch (both legs, 5 bps one way each, the screen's cost);
  4. a long-only switch exists (true for every pair here).
  At most 3 candidates, ranked by ADF p. Each needs a DX16 story to become a card; otherwise it goes to
  `knowledge/brain/INBOX.md`.
- Each candidate is judged by the Screen-form spec on the held-back pairs HYG–BKLN and GDX–GDXJ, with its
  lookback set from its discovery half-life (twice the half-life, at least 63). Family
  `mean_reversion` (0 ledger rows), so the honest n is 1 for the first spec and up to 3. A curve candidate
  declares `rates_curve` instead (4 rows, IDEA-049's PASS among them) and is compared with IDEA-049's
  book first (review F12).

## (e) Hand power read of the Screen-form spec (stop condition 1)

**Method.** No held-back data is read. Each path simulates the four held-back legs, 2009-11-10 to 2025-09-30,
from the named priors below, with each pair counted from its later leg's launch. The cheap-leg switch is
scored (hold the leg below its 126-session trailing mean of log(`tr_index`_A / `tr_index`_B)). The
screen's own battery `evaluate()` and its pass conditions `screen_checks()` (rule set 2, 5 bps one way,
`rebalance_days: 22`, `primary_horizon: 21`, family `mean_reversion`) then judge the path. Each bar is in
its own unit (review F9): the joint spanning alpha $t \ge 1.645$; the BH $p \le 0.067$ on the
undemeaned IC's one-sided $p$ at the honest n (n 1: $p$ itself; n 3: $3p$, the case where this spec has
the smallest $p$ of three); the non-overlap $t \ge 1.282$; the IC half-life $\ge 22$ sessions. **The
headline is the joint pass rate of all four**, 100 paths per setting.

**Named priors for the held-back legs (annual; unverified, from memory; never from the lake).**

| Leg | Vol | Excess drift | Launch | Source |
|---|---|---|---|---|
| HYG | 0.085 | 0.025 | 2007-04 | HY credit premium net of defaults about 2–3% (Ilmanen 2011, *Expected Returns*) |
| BKLN | 0.060 | 0.015 | 2011-03 | loan premium after the 0.65% fee |
| GDX | 0.38 | 0.00 | 2006-05 | gold miners lagged gold over 2006–2025 |
| GDXJ | 0.46 | −0.02 | 2009-11 | juniors below the majors |

Correlations: HYG–BKLN 0.60, GDX–GDXJ 0.92, credit against miners about 0.2.

**Prior effect (spread IC).** The effect is the one-month IC of the cheap-leg score (+1 or −1) on the
legs' relative return, set by the OU share of the spread's idiosyncratic variance (`omega` in the output).
The low / central / high values are 0.00 / 0.03 / 0.06, drawn from these sources (all unverified):

- Gatev, Goetzmann & Rouwenhorst (2006): daily matched-stock pairs, with profits falling after 1990.
- Do & Faff (2010): near zero after costs after 2002.
- Avellaneda & Lee (2010): ETF-residual reversion has mean-reversion times under about 30 days. Those
  are faster than this theme's 22-session hold allows.
- Against reversal: one-month continuation in industry and style spreads (Moskowitz & Grinblatt 1999,
  IDEA-059's written prior), and IDEA-062's recorded wrong-sign country reversal (IC −0.047, $t$ −3.13).

The half-life is set to 22, 63 and 126 sessions, the scan plan's range.

**Result** (`triage_g36_output.json`, key `power.settings`).

| Half-life | Spread IC | Joint, n 1 | Joint, n 3 | Spanning $t$ bar | IC (BH, n 1) | Non-overlap | Half-life bar | Spanning $t$ mean (sd) |
|---|---|---|---|---|---|---|---|---|
| any | 0.00 (null) | 0.05 | 0.02 | 0.06 | 0.33 | 0.38 | 0.72 | −0.20 (1.08) |
| 22 | 0.03 | 0.08 | 0.07 | 0.09 | 0.41 | 0.45 | 0.75 | 0.13 (1.05) |
| 22 | 0.06 | 0.09 | 0.07 | 0.10 | 0.45 | 0.51 | 0.75 | 0.37 (1.05) |
| 63 | 0.03 | 0.06 | 0.05 | 0.07 | 0.38 | 0.44 | 0.75 | 0.13 (1.08) |
| 63 | 0.06 | 0.10 | 0.08 | 0.13 | 0.45 | 0.50 | 0.79 | 0.48 (1.08) |
| 126 | 0.03 | 0.06 | 0.05 | 0.06 | 0.40 | 0.42 | 0.78 | 0.20 (1.03) |
| 126 | 0.06* | 0.09 | 0.06 | 0.10 | 0.43 | 0.52 | 0.81 | 0.30 (1.04) |

\* At half-life 126 the OU share reaches its cap of 0.95, so the achieved spread IC is 0.052 (credit) and
0.041 (miners), not 0.06.

**Reading.**
- **The joint pass rate is at most 0.10** at every setting, against a false-pass rate of 0.05 under
  the null. Stop condition 1 holds: the Screen-form spec on the held-back groups does not reach 0.20 at
  the prior's effect, not even at its top.
- **The spanning bar binds.** Its $t$ rises by about 0.5 from the null to the top of the prior, with a
  path-to-path sd of 1.05. A joint rate of 0.20 needs a mean near $1.645 - 0.84 = 0.80$. A straight
  line through the rows gives a spread IC of about 0.09 (half-life 63) to 0.105 (half-life 22). That is
  an extrapolation, not a run.
- **The IC bars carry drift (review F10).** Under the null, the undemeaned IC has a mean of 0.033 because
  HYG and BKLN earn a positive excess return. So the BH bar passes on 33% of null paths and the
  half-life bar on 72% (on 58% of paths no lag halves the IC, which the code reads as a pass). Only the
  spanning regression cancels the shared drift, and it is the bar that fails.
- **Breadth.** Two disjoint pairs, nearly independent (prior correlation about 0.2): about 14.6 years
  for credit (from 2011-03) and 15.9 for miners (from 2009-11). That is about 170 and 180 switch dates
  at the 22-session hold. A 126-session lookback makes neighbouring decisions overlap, so the
  independent decisions are fewer.
- **Drift term and the "always hold the higher-drift leg" book (review F11).** The share of time the
  switch holds the higher-drift leg is 0.48 for credit and 0.43 for miners on the paths. As F11
  expected, the trailing-mean score leans to the lower-drift leg. Against each pair's 50/50 book, the
  switch's drift term $(2q-1)(\mu_A-\mu_B)/2$ is −0.02% a year for credit and −0.14% for miners. The
  "always hold the higher-drift leg" book earns $|\mu_A-\mu_B|/2$ over the 50/50 book: +0.5% a year
  for credit and +1.0% for miners. So under these priors the switch starts behind that book.

| Held-back pair | Vol ratio (prior) | Drift gap (prior) | Time share of the higher-drift leg (paths) | Switch drift term | Always-higher-drift book over 50/50 |
|---|---|---|---|---|---|
| HYG–BKLN | 1.42 | +1.0% (HYG) | 0.48 | −0.02% / yr | +0.5% / yr |
| GDX–GDXJ | 1.21 | +2.0% (GDX) | 0.43 | −0.14% / yr | +1.0% / yr |

**What could raise it.** Each of these goes in the theme's next decision; none is a rescue of a run:

1. More held-back pairs. That needs more groups held back, and every other group fails the split rule
   of part (a).
2. A score with a much larger effect. A spread IC near 0.10 is above every named source.
3. A screen form judged on the pair's relative return. That changes what a result means, so it is
   owner-only.

## (f) G37: power on HYG–BKLN alone and the re-open bar (review theme_stop-6 F1, F2)

Same harness (`triage_g36.py --part power --pairs credit --ics 0,0.06,0.10,0.15,0.20,0.25 --sims 200`),
synthetic paths only, no held-back leg read. Output key `power_credit_only` in `triage_g36_output.json`.

| Half-life (sessions) | Spread IC asked | Spread IC achieved | Joint rate n 1 | Joint rate n 3 | Spanning $t$ mean (sd) |
|---|---|---|---|---|---|
| any | 0 (null) | −0.007 | 0.025 | 0.010 | −0.29 (0.99) |
| 22 | 0.06 | 0.060 | 0.085 | 0.055 | 0.41 (0.94) |
| 22 | 0.10 | 0.100 | 0.155 | 0.140 | 0.81 (0.91) |
| 22 | 0.15 and up | 0.141 (cap) | 0.260 | 0.245 | 1.24 (0.87) |
| 63 | 0.06 | 0.060 | 0.085 | 0.060 | 0.37 (0.88) |
| 63 | 0.10 and up | 0.086 (cap) | 0.110 | 0.110 | 0.64 (0.87) |
| 126 | 0.06 and up | 0.052 (cap) | 0.070 | 0.060 | 0.26 (0.89) |

"Cap" means the spread share of the synthetic path hit its 0.95 ceiling, so a higher IC could not be built
at that half-life.

- Over the prior's IC range (0 to 0.06) the joint pass rate is **0.025–0.085**, under the two-pair 0.05–0.10.
- **Re-open bar (F2):** Run on HYG–BKLN alone, the joint rate reaches 0.20 only at half-life 22, between the run
  points IC 0.100 (0.155) and 0.141 (0.260). A straight line between those two runs gives a spread IC of
  about **0.12** (n 1 and n 3 alike). At half-life 63 and 126 the model cannot reach 0.20 at all: the
  spread share hits its cap at achieved IC 0.086 (rate 0.11) and 0.052 (rate 0.07). So G36's 0.09–0.105
  was too low for the clean side. The re-open bar is a spread IC of about 0.12 **and** reversion close to
  the 22-session hold.
- Drift and tooling rates are **implied by the priors** (F3): with HYG–BKLN alone the null IC mean is
  0.066, the BH bar passes on 0.47 of null paths and the half-life bar on 0.83. The time share of the
  higher-drift leg is 0.47. Only the joint null rate (0.025) does not depend on the priors.

## Result

*Corrected 2026-12-03 (G37):* the held-back side is HYG–BKLN alone; its joint rate is 0.025–0.085 (part (f)).

Stop condition 1 is met. The Screen-form spec on HYG–BKLN and GDX–GDXJ reaches a joint pass rate of
0.05–0.10 over the prior's range: under 0.20 at every half-life and effect. The theme's lead decides
whether G5 (the scan tooling) still runs. A scan would find candidates on the discovery groups, but no
candidate could be judged with power on this held-back side.
