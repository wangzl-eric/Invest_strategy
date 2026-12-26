# 结题书 — theme trend-meta-ts (trend meta-labeling, time series)

<!-- 2026-12-03: written by researcher trend-meta-ts, plan G35 (RF-TEAM). The theme stopped at G31 under stop condition 1; the reviewer cleared the stop (theme_stop-5, advice F1-F7, carried here). -->

**2026-12-24.** This theme was closed on 2026-12-03 on a computed detection chance: a power read of 0.03 against 0.20,
with a standard error taken from made-up paths. That rule was abolished on 2026-12-21 (DX165), and made-up markets are no
evidence (DX155). So nothing was refuted: no score was ever paired with a later return, and the idea is simply not
tested. The research lead (24 December 2026) does not reopen it now, because other directions come first. Reopening means
a new card with its own look. The pass chances, the re-open bar on $L$ and the re-open routes below are history. The
drift break-even arithmetic (VERDICT-017) is not a detection chance and still applies. IDEA-071, released here, was later
written as another theme's card.

Outcome: **closed**. The theme wrote no card and ran no EDA, scan, screen or recorded trial. Its one goal was the G31 triage (PR #189), which measured the data, the market-group split, breadth and the SE. No score, feature or label was paired with a forward return. The power read came out at 0.03, against a bar of 0.20 (history: that rule was abolished on 2026-12-21, DX165). G32 (EDA) and G33 (scan build) were dropped, and IDEA-071 was released.

## Question and thesis

The question: can a meta-label skip the long cells of a fixed trend rule on the 104 core ETFs well enough to pass rule set 2's conditional screen? The rule is Y: 12-1 excess total return > 0 → long, else cash. The meta-label would use the trend's own state, the cross-asset state, or a Kalman-filtered market state. The screen is `signals condition` delta_ic on the signal base, family `ts_momentum`, BH-adjusted at the honest n.

The thesis (triage (c)): a trend follower holding a long is paid for carrying the trend. At a turning point it pays the contrarian and the dealer who take the other side. If a turn shows in the fast trend and in volatility before the slow rule flips, skipping those long cells keeps the premium with fewer losses. It fails in these cases:
- turns from news with no warning (`vol_spike`);
- trend droughts (unmeasurable ex ante);
- strong drift regimes (`low_vol`, `qe_expanding`);
- bear rebounds (`bear_rebound`; no long cell exists there);
- rate turns on the bond-heavy confirm side (`rates_rising`, `hiking_cycle`).

The binding fact was drift, not the thesis. On a long-only book a skip gate gives up the drift of every cell it skips (VERDICT-014). So it starts below zero:

$$\Delta IC = IC_u\,(\sqrt{p}\,(1+L) - 1)$$

Here $p$ is the keep share and $L$ is the lift of the kept long cells over the average long cell.

## Cards

The theme wrote no card.

| Card | Final state | Its own read |
|---|---|---|
| IDEA-071 (reserved for the single pre-registered skip feature, a1) | **Released unused.** It has no card in `knowledge/reports/IDEAS.md`: the number was reserved and never written, so no card note is needed. A later theme that writes it should copy this row onto the card | Keep share 0.604 (discovery side, scores only), so break-even $L = 1/\sqrt{0.604} - 1 = 0.287$. At the halved prior $L$ 0.214 its $\Delta IC$ is −0.0071 (at $IC_u$ 0.126), and its pass probability is **0.006 per-asset, 0.008 date-level, 0.017 time row**. Without halving ($L$ 0.429): 0.157 / 0.103 / 0.039. It is below 0.20 on every route, with or without halving. **SE caveat:** these use the SEs measured at $p$ 0.7; skipping more probably widens the SE, which lowers the read further. The date mean carries 0.408 of the flag's variance, so much of it is a date-level gate. It was also skipped once before, in G26 (etf-macro-vol-ts) |

## What the data said

Only the data, the scores and unconditional moments were read. There was no predictive look, no ledger row and no trial.

- **Data (a).** 103 of the 104 core names are usable (BOTZ starts 2016-09-13). Features and labels use `tr_index` only (ETF-KI-3). CPER's 2014-12-04 print is masked (ETF-KI-2). HY OAS starts only 2023-11-28 in the lake; that is the known FRED-KI-1, not a new finding, and BAA10Y replaces it.
- **Split (b).** Single linkage at return correlation 0.80 gives 26 clusters. Discovery gets the 63-name equity block plus 6 others (69 names); confirm gets Treasuries and IG, gold and silver, energy and 17 singletons (34 names). The highest cross-side correlation is 0.798 (SPY–VOX) and the mean is 0.277. Average linkage left a cross-side pair at 0.90, which is why single linkage was used.
- **Breadth, pairwise rule, h 63.** Discovery 44.9 asset-years ($\bar N_{eff}$ 1.68), confirm 88.6 (4.16), confirm time row 2022 to 2025-09 21.3 (6.13).
- **Who pays, pressure, trace.** Not tested. The chain was written down, but no score was paired with a return.
- **Power read (e).** Drift-only $IC_u$ (1/0, h 63) is 0.126 on the confirm side. The true SE of $\Delta IC$ from synthetic paths is 0.0139 per-asset and 0.0187 date-level. The BH bar at honest n 9 is z 2.008. At the halved prior $L$ 0.214 the pass probability is **0.031 / 0.029 / 0.025**. It is still 0.088 at n 4.
- **What part (e) read on the confirm side (correction, review theme_stop-5 F5).** The triage said the confirm group was "never read before the screen". Part (e) did read its unconditional moments:
  - breadth, from each name's return moments;
  - the drift-only $IC_u$, from each name's mean and RMS of forward returns;
  - the synthetic paths' daily means, volatilities and correlations.

  No score was paired with a return, so this is not leakage. But a re-open must count it as a look at the confirm side's moments. `triage_g31.md` (d) now says so.

## What is kept

All of these are on main under `alpha_research/research/themes/trend-meta-ts/`.

| Item | Where | Use |
|---|---|---|
| The 69/34 market-group split (single linkage 0.80, max cross-side 0.798), committed before the scan design | `triage_g31_split.json` → `b_split` (clusters, discovery, confirm, breadth); per-name table `triage_g31_split_data_table.csv`; rule and reasons in `triage_g31.md` (b) | Any later time-series theme on the core ETFs can reuse it rather than re-split, so it spends no new look at the split |
| VIX burst list (>30, PIT, gap 63: 14 bursts, 10 discovery, 3 confirm, 1 dropped) and the macro event list (10 discovery dates, 5 confirm dates) | `triage_g31_split.json` → `rule4_vix_bursts_over_30` (gaps 5, 21, 63); `triage_g31.md` (d), "Burst rule and macro-event list" | Date-level episode counts for any state gate |
| SE calibration on synthetic paths (300, seed 20261203) | `triage_g31.json` → `e_power_inputs.synthetic`; `triage_g31.md` (e); script `triage_g31.py` | Rule 5's factor $\sqrt{2(1-\sqrt{p})}$ = 0.572 overstates the SE (true 0.27–0.36 of SE($IC_u$)). At h 63 in a 1/0 form, $c$ is 0.49, not 0.287. Newey-West runs about 20% low |
| **The drift break-even rule** | `knowledge/brain/VERDICTS.md` VERDICT-017, beside VERDICT-014 | A long-only skip gate must first beat the drift it gives up. Break-even $L = 1/\sqrt{p} - 1$: **0.195 at $p$ 0.7**, 0.287 at $p$ 0.604. Skipped cells may earn at most $1/(1+\sqrt{p})$ of the average long cell (0.54 at $p$ 0.7). Read this before any skip or trim gate on a long-only book |

The figure script for the share report is kept outside the repo (DX21), in `~/.claude/research-lead/team/reports/trend-meta-ts/G35_scripts/` (`make_figures.py`, `output.txt`). It reads only the committed JSON and the (e) table.

## Next

**The prior $L$ is unverified (review F1).** No note in the repo gives $L$ for a long-only skip gate. Goulding, Harvey & Mazzoleni ("Momentum turning points") is the one named source, and it has not been read or noted here. This close does not read it, and it reads no confirm-side data and spends no trial.

**Re-open bar, in the paper's unit (F1, F2).** The theme would re-open on **a verified paper $L$ of about 0.70 before halving (0.35 after), per-asset route.** In the paper's unit, that means:
- take the long trend positions held while the fast and the slow trend disagree (fast down, slow still up: the cells a skip gate would drop);
- their average return must be about **−0.63 times** the average long trend position's return, over the same assets and period;
- if the paper's disagree states cover a share $1-q$ of long positions other than 0.3, convert with $L = (1 - (1-q)\,x)/q - 1$, where $x$ is the skipped-to-average return ratio. Then re-read the break-even at that $q$.

A paper showing only that skipped positions earn nothing ($x$ = 0, $L$ 0.43, halved 0.21) does not re-open it. The read at that $L$ is the 0.03 above.

**Three re-open routes, in order of cost:**

1. **A verified paper $L$.** Write a checked note on Goulding, Harvey & Mazzoleni (or another source) in `knowledge/papers/` giving $x$ in the unit above. Re-open only if $x \le -0.63$ at $q$ ≈ 0.7.
2. **Futures shorts.** Blocked on FUT-KI-5 and a live source. A short turns a skip into a bet on the turn, which removes the drift term from the break-even.
3. **Switch to a similar ETF instead of cash (DX45 section 3; review F4).** In a switch, the shared drift of the two legs cancels, so no drift term enters the break-even. **It does not fit a trend meta-label as built.**
   - A meta-label on A's own trend says A is near a turn. A similar B (correlation ≥ 0.80) is then near the same turn, so switching keeps the exposure the gate wanted to drop.
   - The information a switch needs is about the spread A − B: a relative trend or a spread reversion. That is the DX45 pilot lens, a different idea in a different family, not this theme's skip gate.
   - **What its power read would need** if a theme takes it up:
     - pairs of similar ETFs, fixed before any look (the split's clusters give them; on the confirm side only 3 clusters have partners: 8 Treasury/IG names, 5 gold/silver, 4 energy; the 17 singletons have none);
     - breadth counted after pairing, by the pairwise rule on spread returns (spreads in one cluster share legs, so the 8-name rates ladder is a few pairs, not 7);
     - a prior IC for the spread score with no drift term, halved;
     - the honest n in its own family.

**For the lead.** After this close no researcher on this session holds a research goal (review F6; the lead's call). The theme record has no card, so `lead deliverable --level final` reads red on 'theme record'. The lead accepts that one item (PP-067).
