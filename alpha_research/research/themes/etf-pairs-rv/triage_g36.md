# 2026-12-03: created by Claude (researcher etf-pairs-rv, plan goal G36, triage). Part (a), the groups, the
# split, the held-back pairs, the pairs left out and the earlier reads, is committed and pushed before any
# data read (review roster_change-4 F12, F13, F15). Later parts are added below it.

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
