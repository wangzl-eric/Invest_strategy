# Close memo (结题书) — theme futures-premia

*Researcher `ml-lit-basis`, goal G71, 2026-12-08. The theme was opened 2026-12-07 on the owner's direction (DX92:
"期货持仓 → ETF", "39 个 CME 品种期限结构"). Check: `python -m alpha_research.lead deliverable --theme futures-premia
--level final`.*

*Note, 2026-12-24: the 0.20 pass-chance line that closed IDEA-067 here is history (abolished 2026-12-21, DX165). The card was
reopened on 2026-12-22, narrowed to currencies, and closed on 2026-12-23 after its one recorded run.*

**In one paragraph** (the close of 2026-12-08; its rule is history, abolished 2026-12-21, DX165). Both cards found
their mechanism in the data, and neither had a recorded test by then.

- IDEA-073 (hedging pressure from the COT): the chain holds, but the ranking is nearly a fixed tilt on 5.78 bets.
  The lead accepted "conditioner".
- IDEA-067 (carry on the CME roots): the carry ranking within asset class shows the chain's trace. The lead closed
  it on a computed pass chance (history: not a reason any more, DX165). It was reopened on 2026-12-22, narrowed to
  currencies, and closed on 2026-12-23 after its one recorded run: the screen's gates passed, but the condition
  written before the run did not (after costs it left less than a share position of the same beta).
- At this close no trial had been spent and nothing had been screened.
- The theme closed on its stop rule of that day, a card closes when its EDA shows no powered read in reach
  (history, DX165).
- What stays: the COT dataset, the within-class carry score, the ICE bars (pending sign-off), and two reopen
  paths.

## Question and thesis

Do futures risk premia that the literature documents, hedging pressure and carry, show up in data we hold, broadly
enough to test them with power?

- **IDEA-073.** Commercial hedgers pay speculators to take price risk (Keynes; Bessembinder 1992; De Roon, Nijman
  and Veld 2000; Basu and Miffre 2013). The payment should be largest where hedgers lean hardest. It fails when
  index or trend capital absorbs the hedging.
- **IDEA-067.** A futures contract with high carry earns more than one with low carry, because someone (a hedger, a
  funding user, a product book) must hold the other side of the curve (Koijen, Moskowitz, Pedersen and Vrugt 2018).
  It fails in volatility spikes, recessions, fast hiking and after publication.

## Cards

| card | goal | data | recommendation | lead | why |
|---|---|---|---|---|---|
| IDEA-073 | G61 | CFTC COT, ingested and verified WARN (PR #230; owner sign-off asked) | conditioner | accepted "conditioner" | hedgers net short in 7 of 10 commodities, speculators mirror them at −0.93, but the 14-market ranking has 1-month rank autocorrelation 0.99 and 12-month 0.85 on 5.78 bets |
| IDEA-067 | G64 | 39 CME roots (cme, cme_ext, cme_fx; DX88) | narrow | accepted "narrow" | the pooled score is 78% a ranking of asset classes; read 0.175 on G56's 10.37 bets |
| IDEA-067 | G66 | the same, within-class score on 31 roots | close | closed at 0.175 | trace holds (12-month rank autocorrelation 0.63, momentum overlap 0.25), but 13.44 bets × 173/257 months = 9.05 < 10.49 |

## What the data said

- **The mechanisms are there.**
  - Hedgers lean the way the theory says, and speculators take the other side week by week (IDEA-073).
  - Carry keeps its sign for long stretches: 17 of 32 roots keep one sign in 70% of months.
  - Carry turns over between roots within a class (IDEA-067).
- **The rankings move slowly.** Hedging pressure is mostly each market's long-run lean. Carry's ranking has 1-month
  rank autocorrelation 0.96 to 0.98. A slow ranking adds few independent monthly bets.
- **Breadth is the binding limit, and history length counts as much as names.** The power tables were simulated over
  257 non-overlapping months. Our futures history scores from 2011-05, 173 months to the cutoff. Read on the tables'
  terms, the within-class carry book's 13.44 bets are worth 9.05. G64's 0.250 came from a table that did not match
  this test, and it does not count (the IDEA-065 lesson again).
- **Pooled carry is a class bet.** 78% of the pooled carry score's spread was between asset classes: long the peso,
  fed funds and gasoline, short natural gas and the funding currencies. The source paper sorts within class; so
  does the narrowed card.

## What is kept

- **Data.**
  - CFTC COT (`official/positions/cftc_cot/native`): verified WARN, the owner's sign-off pending.
  - ICE daily bars (`databento/futures_bars/ice/1d`, G77, DATA-4): clean layer and verification, proposed WARN,
    the owner's sign-off pending. After the lead's volume-rank re-pull ($10.54, 2026-12-08), eight roots are
    carry-ready on every day (C, G, I, CC, CT, KC, SB, SO3). MFS, MME, R and Z are carry-ready only in the
    roll weeks (shares 0.16-0.72), because only their front contract trades outside them.
- **Code and studies.**
  - The within-class carry score `wc` in `knowledge/studies/2026-12-02_eda_cross_asset_carry/checks.py`.
  - The power-table rule: bets scaled to the table's 257 periods.
  - The two EDA folders.
- **IDEA-073 as a conditioner.** Its intended base was IDEA-067's carry, which is now closed. Until a base card
  exists, the conditioner has nothing to condition, so it waits as an input card with its evidence.
- **Lessons.** Read power from the table whose breadth matches the test, scaled to the test's own history. A
  descriptive check can pass while the test stays unpowered.

## Next

The theme reopens on either path. Neither is in hand today.

1. **ICE breadth.** After the owner signs off G77's data, the lead decides whether IDEA-067's power is read again
   with the ICE roots added. The volume-rank re-pull is bought ($10.54, 2026-12-08): eight ICE roots are
   carry-ready on every day (Euribor, SONIA, gasoil, London cocoa and the four US softs); the gilt, FTSE and MSCI
   minis only in the roll weeks. These are mostly non-US rates and commodities, the cross-sections the source
   paper sorts.
2. **More history.** At 13.44 bets the within-class book reaches the `theme104` line after about 201 scored months,
   about 28 more than today. That is 2028-01 at the earliest, and only if the exploratory cutoff moves, which is the
   owner's call.

Either way, a futures spec still needs a free live source (G9).
