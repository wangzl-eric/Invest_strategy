# Close memo — theme etf-pairs-rv (spread reversion between similar ETFs, long-only switch)

<!-- 2026-12-03: written by researcher etf-pairs-rv, plan G37 (RF-TEAM). The theme met its stop condition 1 after G36 (wangzl-eric/Invest_strategy#192); the reviewer cleared the stop (theme_stop-6, advice F1-F4; F1-F3 are carried here and in triage_g36.md). -->

**2026-12-24.** This theme was closed on 2026-12-03 on a computed detection chance: a joint pass rate of 0.025 to 0.085
on made-up paths, against 0.20. That rule was abolished on 2026-12-21 (DX165), and made-up markets are no evidence
(DX155). So nothing was refuted: no score was paired with a later return on real data, and the switch is simply not
tested. The research lead (24 December 2026) does not reopen it now, because other directions come first. Reopening means
a new card with its own look. The pass rates, the re-open bar and the conditions under "Next" below are history. What was
read on real data still stands: at the close only HYG–BKLN was a pair nobody had compared, and the moments of the
discovery pairs.

Outcome: **closed**. No card, no spec, no screen, no counted predictive look and no recorded trial was
spent in this theme. One triage (G36) fixed the groups and the split before any data read, read
unconditional moments of the discovery pairs only, and measured the power of the screen form on
synthetic paths run through the screen's own code (history: made-up paths are no evidence, DX155). G37 corrected the split and re-ran the power read on
the one clean held-back pair.

## Question and thesis

Can a long-only switch between two similar ETFs (hold the leg that cheapened against its twin, rebalance
every 22 sessions) pass the screen's time-series rule (rule set 2: spanning joint alpha $t \ge 1.645$, BH
$p \le 0.067$ at the honest n, non-overlap $t \ge 1.282$, IC half-life $\ge 22$ sessions), judged on pairs
nobody has read against each other?

Thesis (from the theme file and `triage_g36.md` part (c)): the earner is a **mispricing** paid by holders
who need liquidity. Loan-fund redemptions, high-yield fund outflows or an index event push one leg below
its twin. The creation and redemption arbitrage does not close a spread between two different baskets, so
the spread can stay open for weeks, and the switch earns its reversion. It fails when:

1. the spread holds a factor that trends (credit: the fixed-against-floating rate leg, proxy
   `rates_rising` / `hiking_cycle`);
2. correlation breaks in a crisis (`vol_spike`, `high_vol`);
3. costs and the 22-session hold eat a reversion that is faster than the hold (not a regime; measured as a
   cost on the path).

## Cards

None. No card was drafted or reserved; no screen-form spec was written. The theme record (`theme.yaml`)
lists no cards; the lead accepted that red line in the final check in advance (PP-067).

Related cards and verdicts read during triage, none re-tested: IDEA-017 (HYG against SPY), IDEA-049
(duration carry, TS PASS, never re-screened, DX52), IDEA-005, IDEA-050, IDEA-055, IDEA-056, IDEA-059,
IDEA-062, IDEA-063, IDEA-064, IDEA-066, VERDICT-003, VERDICT-014, VERDICT-016, VERDICT-017.

## What the data said

Nothing about returns: by design no score was paired with a forward return on real data. What was
measured is whether the screen can tell a real effect from noise on the held-back side.

**The split (corrected in G37, review theme_stop-6 F1).** Six groups; a group is held back only if no
earlier test or EDA read two of its legs against each other, this session never read it, and it has a
pair inside the volatility-ratio bound of 2. G36 held back credit and miners. That was wrong for the
miners: the IDEA-064 and IDEA-066 EDAs ranked GDX, GDXJ and SILJ in their 77-ETF panels. G-miner moves to
discovery, and **HYG–BKLN is the only held-back pair**.

**Power on the held-back side** (`triage_g36_output.json`, keys `power` and `power_credit_only`; screen
code `evaluate()` + `screen_checks()` on 200 synthetic paths per setting, n 1):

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

- Over the prior's spread IC range (0 to 0.06, Gatev et al. 2006, Do & Faff 2010, Avellaneda & Lee
  2010), HYG–BKLN alone passes all four bars 0.025–0.085 of the time; the two-pair book of G36 passed
  0.05–0.10. Neither reaches 0.20.
- **Re-open bar (review F2).** Run on HYG–BKLN alone, the joint rate reaches 0.20 only at half-life 22, between the run
  points IC 0.100 (0.155) and 0.141 (0.260). A straight line between those two runs gives a spread IC of
  about **0.12** (n 1 and n 3 alike). At half-life 63 and 126 the model cannot reach 0.20 at all: the
  spread share hits its cap at achieved IC 0.086 (rate 0.11) and 0.052 (rate 0.07). So G36's 0.09–0.105
  was too low for the clean side. The re-open bar is a spread IC of about 0.12 **and** reversion close to
  the 22-session hold.
- The spanning bar binds. It is the only bar that cancels the shared drift of the two legs, and its $t$
  rises slowly with the IC because one pair gives about 170 switch dates at the 22-session hold, fewer
  independent ones with a 126-session lookback.

**Drift and tooling, implied by the priors on synthetic paths (review F3).** The held-back legs' moments
were never read; the drift and volatility in `triage_g36.py` (`PRIORS`) are written from memory. The
figures below hold only under those priors:

- The trailing-mean score holds the higher-drift leg 0.48 of the time (credit), so its drift term against
  a 50/50 book is about −0.02% a year, and "always hold the higher-drift leg" would earn +0.5% a year over
  50/50 (miners, now discovery: 0.43, −0.14%, +1.0%).
- On null paths the undemeaned IC has a mean of 0.033 (two pairs) and 0.066 (HYG–BKLN alone), so the BH
  bar passes on 0.33 and 0.47 of null paths and the half-life bar on 0.72 and 0.83 (most paths never
  halve, which the code reads as a pass; PP-074). Only the joint null rate does not depend on the priors:
  0.05 for two pairs, 0.025 for one.

**Discovery moments** (18 pairs, `tr_index`, to 2025-09-30): every pair sits inside the vol-ratio bound;
GLD–SLV is closest (1.77). These are moments only.

## What is kept

- The groups, the corrected earlier-reads rows and the split rule:
  `alpha_research/research/themes/etf-pairs-rv/triage_g36.md` part (a) with the 2026-12-03 correction.
  A later theme must treat GDX–GDXJ as discovery data, not as an unread confirm side.
- The 18 discovery pairs and their moments: part (a) "Discovery pairs" and part (b); data in
  `triage_g36_output.json` (`discovery_moments`).
- The scan plan for the scan tool (G5): part (d). Still valid as a design; no candidate it finds can be
  judged with power on the one held-back pair.
- The power harness: `triage_g36.py` (`--part power --pairs credit --ics ...`) runs the screen's own
  code on synthetic pair paths. Reusable for any switch or spread spec before its trial.
- The tooling finding PP-074 (rule set 2's IC-side bars pass on drift for long-flat specs), with the G37
  note that its rates are implied by the priors.
- The lens verdict: VERDICT-018 in `knowledge/brain/VERDICTS.md`.
- Figures: `figures/power_curve.png`, `figures/null_bars.png`, `figures/discovery_pairs.png`.

## Next

- No re-open unless a named source gives a spread IC at or above the re-open bar above (about 0.12 with reversion near 22 sessions) **and** a second
  clean held-back pair exists (a group nobody has read against itself). Both are needed: one pair caps
  breadth.
- A screen form judged on the pair's relative return (not the switch's alpha over the legs) would change
  what a result means; that is owner-only and was not proposed.
- For the lead (review F4): this is the fourth theme in a row to stop at triage. The power harness here
  and the lead's own screen-form power read can rank the next theme before it is assigned.
