<!-- 2026-12-07: created by Claude (researcher event-flows, plan goal G75); the lead's decision (A) of 2026-12-07: a theme memo, not the close memo (结题书). The theme stays open. -->
# Event-flows theme memo, G75 (2026-12-07)

**In one line:** the theme has two cards with specs waiting for screen rule set 3. Two cards were closed at the EDA. None of the three untested candidates is worth a card now: one is blocked by data, and two have too few events for a powered read. IDEA-078 is released unused.

*Note, 2026-12-24: the pass chances and the 0.20 line below are history (abolished 2026-12-21, DX165). IDEA-074 was screened at measured
costs on 2026-12-08 and failed; IDEA-075 to 077 are closed. The reasons in force stand on the cards.*

## 1. What the four cards found

| Card | Event | Where it stands | Key number, in plain words |
|---|---|---|---|
| [IDEA-074](../../../../knowledge/reports/IDEAS.md#idea-074) | Treasury auction cycle | Spec written (`signals/auction_cycle_ts_idea074/signal.yaml`), waiting for set 3 | P7-1 $t$ 6.71: Treasury ETFs return more after an auction than before it, far beyond chance on training data to 2021. But the simulated pass probability at the screen's flat 5 bp is 0.01: trading costs eat the gap, which is why it waits for set 3's measured costs. |
| [IDEA-075](../../../../knowledge/reports/IDEAS.md#idea-075) | Scheduled macro announcement days | Spec written (`signals/macro_announcement_ts_idea075/signal.yaml`), waiting for set 3 | P7-2 FOMC 0.18 sd, $t$ 2.86: on FOMC days an ETF earns about a fifth of its usual daily swing more than on other days. The simulated pass probability at 5 bp is 0.00: the same cost wall. |
| [IDEA-076](../../../../knowledge/reports/IDEAS.md#idea-076) | Option-expiration week | Closed at the EDA (lead, 2026-12-07) | Power 0.13: if the effect is as large as our prior, the test would find it 13 times in 100, under the 0.20 line. No look was spent. |
| [IDEA-077](../../../../knowledge/reports/IDEAS.md#idea-077) | Turn of the month (cash cycle) | Closed at the EDA (lead, 2026-12-07) | Power 0.185: 18.5 times in 100. No step of the chain held, for example the funding rate rises only 1.5 bp into the turn ($t$ 1.09, noise). No look was spent. |

## 2. Why each remaining candidate stops

**(c) Leveraged and inverse ETF rebalancing: blocked by data.**
- **Dataset needed:** a dated daily history of shares outstanding or assets (AUM) for every US leveraged and inverse ETF, closed funds included. The levered funds' daily buying or selling is $L(L-1) \times \text{AUM} \times r$; without AUM the score is only the day's own return, a one-day reversal factor (no proxy, by rule). It is already on IDEA-059's data-needs list (DX37).
- **Candidate free source:** ProShares lists "Historical NAVs (.csv)". Its page does not name the fields or say whether closed funds are included, and the download needs the owner's OK. Direxion's site refuses automated reads. This goes on Saturday's data-needs list.
- **Timing problem even with data:** the funds trade in the last hour, and the reported reversal lands at the next open. Our screen fills at the next open, so the open-to-open label would miss most of it.

**(d) Russell reconstitution: too few events.** 22 June reconstitutions in training (2000–2021), on 4 ETFs that move together (IWM, IWN, IWO, IWD). In plain words: 22 draws, a few days a year. The S&P quarterly rebalance always falls on the third Friday, inside IDEA-076's expiration weeks, so it adds nothing new. Russell's December reconstitution starts only in 2026.

**(b2) Quarter-end window dressing: underpowered.** The best design of the three: quarter-to-date losers among the 77 equity ETFs rebound in the first sessions of the next quarter, read against ordinary month-ends as the control. It is a cross-section, so it is not IDEA-006's stock-against-bond drift, IDEA-056/069's past-year seasonality, or IDEA-077's long-only turn. But:
- The window covers about 8% of sessions (5 sessions × 4 quarter-ends out of 252), so the pooled IC is about $\sqrt{0.08} \approx 0.28$ times the in-window IC. A signal that is on only one session in twelve shows a little over a quarter of its strength across all sessions.
- In-window IC 0.03 → pooled 0.0085 → lead power about 0.10 (UP-26 rule set 2 table, theme104 cross-section, n_trials 14). The test would find a real effect of that size about one time in ten.
- Reaching 0.20 needs an in-window IC of about 0.06, about twice the usual one-day reversal IC among ETFs.
- He, Ng & Wang (2004, Journal of Business 77(3), 493–509, "Quarterly trading patterns of financial institutions"; abstract read, authors and pages from the Crossref record of DOI 10.1086/386527): banks, life insurers, mutual funds and external managers sell their losers more in the fourth quarter than in the first three. So the real events are about 22 year-ends, not 88 quarter-ends.

## 3. What stays open

IDEA-074 and IDEA-075 are written again under `gate_rules: 3` as new specs, each a new counted trial, once set 3 is the current screen rule set. Its code is merged (UP-29, #242); the config change that makes it current waits for the owner's word (`factory_config.yaml` still says `current: 2`). Until then the theme has no trial to run and no candidate to card.

## 4. IDEA-078

Released unused. No card was written; the next event-flows card takes the next free ID.

*No data run and no download for this memo. Power numbers come from the lead's power table (`python -m alpha_research.lead power`) and session-date counts only.*
