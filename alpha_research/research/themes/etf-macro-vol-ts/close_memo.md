# 结题书 — theme etf-macro-vol-ts (ETF macro and volatility timing, time series)

<!-- 2026-12-03: written by researcher etf-macro-vol-ts, plan G27 (RF-TEAM). The lead called stop condition 2 on 2026-12-02 20:02; the reviewer cleared it (theme_stop-3, advice F1-F3, carried here). -->

**2026-12-24.** This theme was closed on 2026-12-03 on a computed detection chance: no chain reached a joint pass
probability of 0.20 in a Monte Carlo calculation. That rule was abolished on 2026-12-21 (DX165). So nothing was refuted
here: only scores were read, no chain was paired with a later return, and the chains are simply not tested. The research
lead (24 December 2026) does not reopen it now, because other directions come first. Reopening means a new card with its
own look. The pass probabilities and the "not powered" lines below are history. How much the scores move together across
the picks describes the scores and still holds. Results of earlier cards named below (IDEA-052, IDEA-049) come from their
own tests and are unchanged. IDEA-071, released here, was later written as another theme's card.

Outcome: **closed**. No card, no EDA, no spec, no screen and no recorded trial. One triage (G25, PR #185) measured the breadth of five candidate scores from the scores alone (no forward return read) and found no chain that reaches a pass probability of 0.20 (history: that rule was abolished on 2026-12-21, DX165). G26 (card IDEA-071) was skipped and IDEA-071 was never used.

## Question and thesis

Can a macro or volatility state time each of the theme pool's 104 picks against cash, one pick at a time, well enough to pass rule set 2's time-series screen? That screen asks for three things at once: the IC's BH-adjusted $p$ within the family's honest `n_trials`, a joint spanning alpha $t \ge 1.645$ against the equal-weight, inverse-volatility and 12-1 momentum books, and a non-overlapping $t \ge 1.282$.

The thesis is the theme's. When volatility jumps or funding tightens, leveraged, volatility-targeting and risk-parity holders and dealers with balance-sheet limits cut risk together. The patient buyer is paid a higher expected return afterwards. That is a risk premium for bearing crash risk when intermediaries cannot (time-varying risk premia; intermediary asset pricing). It fails when stress keeps compounding (`equity_bear`), when policy closes the gap at once (`qe_expanding`), and when the state is known only with a lag.

The binding question was breadth, not the thesis. The time-series IC scales each pick's score by its own RMS and does not demean it. A state that all picks share therefore counts as two or three picks, not 104 (VERDICT-014; review roster_change-1).

## Cards

The theme wrote no card. IDEA-071 was reserved for G26 and released unused.

| Chain (G25) | Nearest card | Final state | What stopped it |
|---|---|---|---|
| C2b: VIX spike × the pick's beta minus the pool's | IDEA-052 (FAIL, market-level form) | **Closed at triage, no trial**; dated line on IDEA-052; no conditioner role | About 8 independent picks (pairwise), on 18% of sessions. Joint pass probability about 0.01 at the prior IC 0.02–0.03 |
| C1: the pick's own distribution month (Hartzmark & Solomon 2013) | none | Dropped at triage | Quarterly calendars coincide ($m_{score}$ 0.44, about 4 picks). Creation and redemption pin an ETF to its NAV, so the prior IC is ≤ 0.01. About 0.01 |
| C3: 63-session breakeven change × the pick's breakeven beta | IDEA-016, IDEA-054 (macro_regime FAILs) | Dropped at triage | $m_{score}$ 0.56, about 3 picks; bar at `macro_regime` n 25. About 0.01 |
| C2: VIX spike × raw beta | IDEA-052 | Dropped at triage | $m_{score}$ 0.74 (shared): a market-timing book, which is IDEA-052 again |
| Own carry against cash | IDEA-049 (recorded PASS, never re-screened) | Not taken | $m_{score}$ 0.75 (0.84 on the 20 bond picks), positive 90–96% of the time. Under the unit-gross book it becomes a within-date tilt, the form IDEA-049's cross-sectional spec failed |

Stop condition 2 ("G25's triage finds no chain at 0.20") holds under either breadth reading.

## What the data said

Only scores were read: no predictive look and no ledger row.

- **Who trades (the forced sellers).** Not tested. No flow or positioning data was read.
- **Pressure across picks.** The score that moves pick by pick, C2b, is on only in rare states: 18.3% of sessions from 2012 to 2021, in 53 spells. Every score that is on every day moves together across picks: own volatility 0.93, carry 0.75, beta-scaled spike 0.74, breakeven × beta 0.56, distribution calendar 0.44.
- **Alignment (correction, review theme_stop-3 F1).** The theme's rule, $N_{eff} = N/(1+(N-1)\,m_{score}\,m_{return})$, multiplies two averages over pairs. The null variance of the time-series IC depends on the average over pairs of each pair's score moment times that pair's return moment. For C2b the two line up. On every spike the same high-beta group is long and the same low-beta group is short; each pick keeps its sign on 92% of spike dates. Those groups are also the picks whose returns move together. So C2b counts as **about 8 picks, not 39**, and is close to one high-minus-low-beta bet on the market after a spike. C3 counts as about 3 picks and C1 about 4. G25's report, the IDEA-052 line and the tracker first gave 39; all three are corrected.
- **Returns link.** Undecided. No chain was powered, so no trial was spent to test it.

| Score | $m_{score}$ | $N_{eff}$, theme rule | $N_{eff}$, pairwise | Joint pass probability at the written prior |
|---|---|---|---|---|
| own 63-day volatility (check against the reviewer's 0.94) | 0.93 | 2.9 | 2.4 | — |
| C2 spike × raw beta | 0.74 | 3.5 | 2.2 | about 0.01 |
| C3 breakeven × beta | 0.56 | 4.6 | 3.1 | about 0.01 |
| C1 distribution month | 0.44 | 5.8 | 3.9 | about 0.01 |
| C2b spike × relative beta | 0.04 | 38.8 | 7.7 | 0.02–0.05 at the rule's breadth; **0.01–0.02** pairwise |

Sources:
- $m_{score}$ and the rule's $N_{eff}$: G25, 97 picks, 2012–2021, scores only.
- Pairwise $N_{eff}$: the reviewer's read-only run (theme_stop-3 F1), which used forward-return moments without pairing them with scores. These figures were not recomputed here.
- Pass probabilities: Monte Carlo over the three legs. The scripts are kept outside the repo (DX21) in `~/.claude/research-lead/team/reports/etf-macro-vol-ts/G25_scripts/` (`mscore.py`, `carry.py`, `power.py`, `make_figures.py`, `output.txt`).

## What is kept

- **The $m_{score}$ table above, with both breadth readings.** It applies to any time-series score on this pool.
- **The lesson: a near-zero $m_{score}$ is not enough.** The score's sign pattern must also not follow the pool's return clusters. Read breadth as the mean over pairs of (score moment × return moment). The next theme's breadth rule, and the `lead breadth` tool proposed in PP-062, should use that form.
- **The sparse-score scaling.** A score that is zero outside its state carries information on that share of sessions only, so its expected $t$ scales by about $\sqrt{\text{on-share}}$. The lead accepted this on 2026-12-02. The reviewer notes the Newey-West leg may lose a little less (up to about 1.3×); not simulated.
- **C2b closed at triage, no conditioner role.** It would re-open only with about 12–15 times the 2012–2021 spike sample at IC 0.03, or a published spike-period IC near 0.11. Both are out of reach.
- **Datasets and tools.** None new. The scores use the theme pool's bars, the distributions implied by total minus price return (split artefacts cut at 20%, ETF-KI-3), and FRED VIXCLS, T10YIE and DTB3 (1-day PIT lags).

## Next

- Time-series timing of single picks on this pool is not powered under rule set 2. Shared states have no breadth. Pick-varying scores are either rare or aligned with the pool's return clusters. VERDICT-014's honest test, a cross-sectional or market-neutral form, was outside this theme.
- A next theme should read its power at hire with the pairwise breadth, from published priors halved, before any session is tasked (review theme_stop-3 F3).
- The theme record has no card, so `lead deliverable --level final` reads red on 'theme record'. The lead accepts that one item (PP-067).
