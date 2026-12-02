# 2026-12-03: created by researcher trend-meta-ts, plan G31 (RF-TEAM triage). No card, no trial.

# G31 triage: trend meta-labeling on the core ETFs

The theme's lens is to skip a long trend trade when the trend's own state, the cross-asset
state or a filtered market state says a turn is near. This triage is done before any card, scan
or fit. It covers the data (a), the market-group split (b), the economic chain (c), the draft
scan design (d) and a hand power read (e).

In this assignment no score, feature or label is paired with a forward return, on either side.
Every number comes from [`triage_g31.py`](triage_g31.py):

- The split run (`--sims 0`) writes [`triage_g31_split.json`](triage_g31_split.json) and the data
  table [`triage_g31_split_data_table.csv`](triage_g31_split_data_table.csv). It was committed and
  pushed before (d) was written.
- The full run writes `triage_g31.json`.

Run it from the repo root with `DATA_LAKE_ROOT` set:
`PYTHONPATH=. python alpha_research/research/themes/trend-meta-ts/triage_g31.py <out.json> --sims N`

## (a) Data

- **Universe:** the 104 names with role `core` in `config/universe/core_etfs.yaml` (version 2). The
  2 cash names are cash.
- **Source:** the lake's yfinance daily bars, `tr_index` field (total return), read through
  `load_bundle` at research clock 2025-09-30. Cash is DTB3 through the bundle (PIT).
- **Per-name table:** [`triage_g31_split_data_table.csv`](triage_g31_split_data_table.csv) gives each
  name's bucket, asset class, first total-return date, years of history to 2021-12-31, whether the
  scan can use it, and known issues.

| Asset class (from the bucket) | Names | First TR date, earliest to latest |
|---|---|---|
| US equity (broad, style, size) | 11 | 1993-01-29 to 2013-07-18 |
| International equity (regions, countries) | 26 | 1996-03-18 to 2015-09-17 |
| Sectors and themes | 40 | 1998-12-22 to 2016-09-13 |
| Rates (Treasuries, TIPS, MBS, munis, aggregate) | 9 | 2002-07-30 to 2009-11-04 |
| Credit (IG, HY, EM debt, loans, converts, preferreds) | 8 | 2002-07-30 to 2011-06-17 |
| Commodities | 10 | 2004-11-18 to 2011-11-15 |

- **What the scan can use: 103 of 104 names.** The rule is a first total-return date on or before
  2015-12-31. That leaves one year of warm-up for the 12-1 trend rule and at least five years of
  labels to 2021-12-31: five purged folds of about a year each, against a 63-session embargo. BOTZ
  (first date 2016-09-13) is out. 40 names start by 2003-01-02 and 77 by 2008-12-31, so the early
  panel is thin and mostly equity.
- **Known issues:**
  - **ETF-KI-2:** CPER's bad print on 2014-12-04 is in the total-return index too. It moves any
    trend or volatility feature of CPER for up to a year. The scan masks that day and the next
    one before computing features (a written choice, not tuned).
  - **ETF-KI-3:** 35 names have 1 to 4 days where the as-traded close jumps on a split. Features
    and labels use the total-return index only, so these days do not touch them. No price-level
    feature on `close` is allowed.
- **Minimum hold.** The config's minimum hold for names off the local exempt list is 30 calendar
  days. Per the theme scope, it is treated as binding for every name: barriers become active
  only after it. No list of names is used or written.

## (b) Market-group split (rule 3)

**Rule, written before the split was computed:**

- **Returns:** non-overlapping 21-session total returns of the 103 usable names, to 2021-12-31.
- **Clustering:** single linkage on 1 − correlation, cut at a correlation of 0.80. Any two names
  whose 21-session returns correlate above 0.80 end up in one cluster. Each cluster goes wholly to
  one side, so every cross-side pair correlates at or below 0.80.
- **Placement:** clusters in descending size. Each cluster goes to the side holding fewer names of
  its dominant asset class, then to the side with fewer names, then to discovery.
- This step pairs returns only with returns. It is not a P7 look.

**Why single linkage.** The first draft used average linkage at the same cut. It gave 48 clusters,
but the highest cross-side correlation was 0.90 (XLK and IGV; IWD and EFA 0.89). With pairs that
close, the confirm side is not untouched. Single linkage gives up balance to keep every
cross-side pair at or below 0.80. Equities form one block in 21-session returns: single linkage
puts 63 names in one cluster at 0.80 and 48 at 0.85. So an equity-balanced split cannot have a
low cross-side correlation.

**Result: 26 clusters.**

- Discovery has 69 names: the 63-name equity cluster, plus USO and GSG, TIP, MUB, WEAT, PPLT.
- Confirm has 34 names:
  - the Treasury and IG cluster: SHY, IEI, IEF, TLT, ZROZ, LQD, MBB, AGG;
  - the gold and silver cluster: GLD, SLV, GDX, GDXJ, SILJ;
  - the energy cluster: XLE, XOP, OIH, AMLP;
  - single names: INDA, DBA, UNG, XLU, VOX, XBI, URA, ICLN, LIT, KWEB, VNM, KSA, EIDO, FLOT, BKLN,
    PFF, PALL.

| | Discovery | Confirm |
|---|---|---|
| Names | 69 | 34 |
| US equity / intl equity / sectors and themes | 11 / 22 / 25 | 0 / 4 / 14 |
| Rates / credit / commodities | 2 / 4 / 5 | 7 / 4 / 5 |
| Highest cross-side corr of 21-session returns | 0.798 (SPY and VOX) | |
| Mean cross-side corr | 0.277 | |

So the per-asset confirmation tests the lens on different markets from those it was found on:
bonds, precious metals, energy and single country or theme names. Rule 3 states this as the
purpose of the split ("the same lens in more than one market").

**Equal-date breadth, pairwise rule.**

- $N_{\text{eff},t} = N_t / (1 + (N_t - 1)\,\bar\rho_t)$.
- $\bar\rho_t$ is the mean over the pairs alive at $t$ of the product of two moments: the score
  moment of Y's 1/0 form and the return moment of the forward excess total return at the horizon.
  Both are uncentred, and each series is scaled by its own RMS.
- $B = T^2 / (252 \sum_t 1/N_{\text{eff},t})$, in asset-years.
- The moments are computed one at a time, so no score is paired with a return.

| Window | h | T (years) | mean pair product | $N_\text{eff}$ mean / last | B |
|---|---|---|---|---|---|
| Discovery side, to 2021-12-31 | 63 | 27.8 | 0.519 | 1.68 / 1.90 | 44.9 |
| Confirm side, to 2025-09-30 (per-asset route) | 63 | 25.4 | 0.173 | 4.16 / 5.06 | 88.6 |
| Confirm side, 2022-01-01 to 2025-09-30 (time row) | 63 | 3.5 | 0.138 | 6.13 | 21.3 |
| Discovery side, to 2021-12-31 | 21 | 27.8 | 0.510 | 1.71 / 1.93 | 45.7 |
| Confirm side, to 2025-09-30 | 21 | 25.6 | 0.183 | 3.98 / 4.83 | 86.9 |
| Confirm side, time row | 21 | 3.6 | 0.162 | 5.35 | 19.5 |

The discovery side is broad in names but narrow in bets: 69 names give about 2 independent picks a
date, because the 1/0 trend scores and the equity returns move together. The confirm side has
half the names and about 2.5 times the independent picks.

## (c) Economic chain

*(next commit)*

## (d) Draft scan design

*(next commit)*

## (e) Power read

*(next commit)*
