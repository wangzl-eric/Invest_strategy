# Paper Notes: Asvanunt & Richardson (2017) — The Credit Risk Premium

- **Source:** *Journal of Fixed Income* 26(3), Winter 2017, 6–24; open copy on AQR's site
- **Venue / type:** journal article by an asset manager (AQR) and a New York University professor
- **Read on:** 2026-12-13. **What was read:** the full article
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** corporate bonds paid a premium for credit risk of their own (the paper says 1.4% a year from 1936 to 2014) once the interest-rate part is taken out properly.
- **Decision it changes:** judge a credit fund against Treasuries of the same duration, never against "Treasuries" in general.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 4 |

_Rationale:_ careful question and long data; the main formula has an open problem, the house sells credit products, and the clean modern series is the weak one.

## Core focus & narrative
Earlier work found almost no credit premium in the long US data. The authors show why: long corporate bonds carry less
interest-rate risk than the government bonds they were compared with, so falling yields hid the credit return.

## Methodology & assumptions
- **Data / sample:** Ibbotson long corporate and government bonds, 1936-01 to 1988-07 (estimation from 1926); Barclays US investment-grade and high-yield indices with duration-matched excess returns, 1988-08 to 2014-12; credit default swap indices; European bonds from 1999.
- **Method:** estimate each series' rate duration by rolling 120-month regressions on the government yield change and the Baa–Aaa spread change, then subtract the duration-matched government return.
- **Key assumptions:** Ibbotson's long corporate bond is high grade; durations move slowly.
- **Alternative not taken:** the naive difference (corporate minus government), shown beside.

## Key math

$$R^{\mathrm{credit}}_t = R^{\mathrm{corp}}_t - \frac{\beta^{\mathrm{corp}}_t}{\beta^{\mathrm{govt}}_t} R^{\mathrm{govt}}_t$$

where $R^{\mathrm{corp}}$ and $R^{\mathrm{govt}}$ are the monthly total returns of the long corporate and long
government bonds and $\beta$ their estimated rate durations (averages 6.09 and 11.76 over 1936 to 1988, so the hedge
is only about half a government bond per corporate bond). Economically: what is left when the corporate bond is
matched with just enough government bond to carry the same rate risk.

**A problem in the formula as printed.** It uses total returns and does not subtract the bill return on the half that
is not hedged. With bills near 4% a year over 1936 to 1988 (our rough average), that half could supply most of the
1.80% the paper reports for those years. The text does not say whether the bill was taken out. The paper's own second
check is free of this: regress corporate excess return on government excess return, both over bills, and the
intercept is 0.11% a month, about 1.3% a year, $t$ 2.65. **Use that figure for 1936 to 1988.**

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is default risk paid beyond rate risk? | Mixing the two hides or inflates it |
| Observable proxy | Corporate return over matched government return | Wrong duration, wrong premium |
| Construction | Rolling regression durations, then index-provider key-rate durations | The second is cleaner |
| Test statistic & null | Mean and Sharpe ratio; regressions on equity and term factors | Intercept stays positive with equities in |
| Result | 1936–2014, the two sources spliced: 1.37% a year, Sharpe 0.37. The naive difference gives 0.07% | See the formula problem above: the first half may be too high |
| Interpretation | A separate credit premium exists | Its size depends on the period and the index |

## Evidence standard
- **In-sample vs OOS:** 1936 to 1988-07 gives 1.80% (0.51) by the formula and about 1.3% ($t$ 2.65) by the regression. After 1988 the clean investment-grade index gives only **0.50% (0.13)** and high yield 2.48% (0.26); the old series still shows 1.61% (0.33). Europe: 0.16 and 0.31.
- **Significance / trials:** the clean modern Sharpe of 0.13 over 26 years is $t$ about 0.7 (our arithmetic): on its own it proves nothing.
- **Robustness:** default swaps agree on sign. While the aggregate default rate falls the premium is 2.2% a year (0.48), while it rises 0.5% (0.12); the split is made at the same time as the return, so it describes and does not forecast.

## Economic mechanism
- **Type:** risk premium: default losses cluster in recessions, when holders can least afford them; plus pay for thin trading.
- **Why it should persist:** insurers and pension funds must hold investment grade and sell what is downgraded.

## Implementation reality
- **Costs / turnover:** index returns, no costs; funds such as LQD and HYG now hold this at low cost.
- **Capacity:** large. **Decay:** the modern investment-grade number is a third of the old one.

## What to watch (numbers, not adjectives)
- Investment grade 0.13 and high yield 0.26 since 1988: expect these, not 0.37.
- The premium disappears in the years when defaults rise.

## Practitioner mindset captured
- Take out the risk you are already paid for before you name a new premium.

## Connection to our platform (required)
- **Credit sleeve (`base_book_v1`: LQD, HYG, EMB)** — *validates* — long, held, same payer. But LQD and HYG are held **with** their duration, so the sleeve earns term and credit premium together; the rates sleeve already holds the first.
- **Equal risk inside the sleeve** — *consistent* — inverse volatility tilts to LQD, the one with the smallest credit premium.
- **Recorded screens** — *gap* — no screen of ours tested the credit premium itself; `credit_equity_wedge_idea017` was a value signal and failed.
- **IDEA-090 (stress volatility)** — *consistent* — LQD, HYG and EMB jump in volatility together in a run for cash, which is the bad state this premium pays for.

## Critique / anti-patterns
- **Regime-narrow evidence** — most of the $t$ comes before 1988, from one long-bond series. **House interest** — the authors sell the product.

## Competing perspectives
- **[giesecke2011](paper_notes_giesecke2011.md)** — different authors, data and century (1866–2008), and the same answer: spreads pay about twice the losses, some 0.8% a year.

## How to validate or challenge
Regress LQD excess returns on IEF and TLT since 2002 and read the intercept; expect about 0.5% a year with a wide error.

## What to do next (learning, not trading)
- [ ] If credit is ever judged alone, use the duration-matched return, not the fund's total return.
