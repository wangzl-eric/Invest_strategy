# Paper Notes: Baltussen, Swinkels & van Vliet (2021) — Global Factor Premiums

- **Source:** *Journal of Financial Economics* 142(3), December 2021, 1128–1154, DOI 10.1016/j.jfineco.2021.06.030
- **Venue / type:** journal article, authors at Robeco and Erasmus University
- **Read on:** 2026-03-28, re-checked 2026-12-13. **What was read:** the abstract and published summaries only
- **Surfaced in:** *Global Macro Trading* (Gliner); re-checked for the base book (`base_book_v1`, goal G125)
- **One-line claim:** of 24 factor premiums (six factors in four asset classes, 1800–2016) most survive on data nobody had used, with little loss of size.
- **Decision it changes:** gives trend and carry an independent, broad and mostly favourable out-of-sample verdict.

> **Correction, 2026-12-13.** The earlier version named the wrong journal, volume and DOI (*Review of Financial Studies*), four factors instead of six, "16 combinations", and gave Sharpe ratios of 0.3 to 0.9 that we cannot trace to the text. They are removed.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 4 | 3 |

_Rationale:_ top journal, explicit about multiple testing; no table read, so no number may be quoted from it.

## Core focus & narrative
Many published premiums vanish when one counts how many were tried. The authors take the known ones across equity
indices, bonds, currencies and commodities, apply strict limits for multiple testing to the published sample, and
then test them on new data back to 1800.

## Methodology & assumptions
- **Data / sample:** 1800–2016; factors: time-series momentum, cross-sectional momentum, value, carry, seasonality, betting against beta.
- **Method:** replication with $p$-values corrected for searching, then out-of-sample tests, then explanations by risk.

## Evidence standard
- **In-sample:** mixed once the search is counted.
- **Out of sample:** the large majority hold, with little decay. Published summaries name two weak spots: value in currencies and betting against beta outside equities.
- **Explanations:** largely unrelated to market, downside or macroeconomic risk.

## Economic mechanism
- **Type:** the authors find no risk story that fits, which leaves slow or constrained investors.

## Connection to our platform (required)
- **Trend and carry sleeves (`base_book_v1`)** — *validates* — independent of AQR, longer sample. It supports the direction of the evidence; the two studies we rely on for trend are read in full ([lemperiere2014](paper_notes_lemperiere2014.md) and the same house's bond paper, [baltussen_martens_penninga2021](paper_notes_baltussen_martens_penninga2021.md)).
- **Duration carry** — *careful* — its bond carry ranks countries; our sleeve times one country's curve.

### From the first reading (*Global Macro Trading*)
- Ch3: the longest robustness test available. Ch5: trend is not a modern artefact. Ch6: the systematic premia the book describes.

## Competing perspectives
- **[huang2020](paper_notes_huang2020.md)** on trend; **[thornton_valente2012](paper_notes_thornton_valente2012.md)** on the US curve.

## What to do next (learning, not trading)
- [ ] Read the out-of-sample table if a copy appears and add trend and bond carry figures here.
