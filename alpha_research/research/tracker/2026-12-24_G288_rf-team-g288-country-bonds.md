### 2026-12-24 — G288: exploration of IDEA-098, countries' bonds against each other: narrow (researcher session explore-098)
- What changed: EDA of the carry-only version. Plan committed before any data (663c0dfd); 17 checks, two of them post hoc; Chinese page, walkthrough notebook, findings.
- Result: steepest minus flattest third 1.63 points at the median (nine countries, 1986-12 to 2021-12); rank correlation 0.95 after one month, 0.63 after twelve; US steep and Japan flat together in 90% of months in 2009-2018. Seven comparable countries: 82% of yield moves common, about 7.9 times capital in bonds for 10% volatility (2002-2021).
- Data finding: the Swiss and Japanese 10-year series (OECD through FRED) behave as month-end readings, not monthly averages. The data tracker calls them averages; a data note is proposed to the lead, none written here.
- Recommendation: narrow to AU CA DE FR GB SE US. The declared look (P7-1) was not run; no ledger row. Card status unchanged.
- Files: `knowledge/studies/2026-12-24_eda_country-bond-carry/`, `knowledge/reports/IDEAS.md` (eda line), `alpha_research/research/card_reasons_zh.yaml`, `knowledge/studies/INDEX.md`
- Second reader (same day): recomputed the page's conclusion numbers from the raw files with separate code, all match. Three post-hoc checks added. Corrected: the US loss in months when stocks and Treasuries both fell (-0.48%) is an identity (-0.45% when stocks rose; -0.07% when the mean of the seven picks the months); same fault in the credit-spread chart (BAA10Y holds the US ten-year; Baa minus Aaa gives 0.26% instead of 0.85%). The seven countries still make a standing US-against-Australia position in 61% of months in 2002-2021.
- P7-1 left unrun on purpose: the country set changed after the data, and the nine-country version fails its own approximation test (Japan 0.68).
- Status: COMPLETE

### 2026-12-24 — G288: the one look of IDEA-098 on seven countries: the test met its line, recommendation proceed (workflow agent look-098)
- What changed: the lead released one look. Section 4a of the plan (seven countries, everything else as declared) and `run_looks.py` were committed before the run (f2826940); the code was tested on made-up numbers only. Run once, ledger row 112.
- Result: mean monthly rank correlation 0.067, t 2.82, one-sided p 0.0024, 419 months, returns 1987-02 to 2021-12; without the US 0.076, t 3.05. None of the four refutation rules fired. Steepest two minus flattest two: 0.206 points of yield a year per year of duration, Sharpe 0.39, before costs; carry 0.246, later yield changes -0.040.
- Against it: 2013-2021 lost 0.07 a year before costs (carry 0.10), 2020 alone 0.83; months with the US not the steepest have t 1.05. The first is read after the fact from the saved series, not a new run.
- Recommendation: proceed one step, to one pre-committed test on real futures prices for AU CA DE FR GB US after the futures data exist; not in a book. Card status unchanged, no lead decision written.
- Data: note on `fred/macro/global/native` that the Swiss and Japanese ten-year series are month-end readings. Studies that use one of the two and were not changed: `2026-12-19_sandbox_bond-state` (Japan's bond return), `2026-12-19_sandbox_triple-barrier-insurance` (one feature), `2026-12-19_eda_inflation-state-insurance` (Japan through the first; Switzerland only checked).
- Files: `knowledge/studies/2026-12-24_eda_country-bond-carry/` (eda_plan.md section 4a, run_looks.py, p7_looks.json, p7_detail.json, checks.py, eda.md, page, notebook, findings, study.yaml), `knowledge/reports/IDEAS.md` (eda line), `alpha_research/research/card_reasons_zh.yaml`, `docs/data/ledger.jsonl`, `docs/data/DATA_TRACKER.md`, `knowledge/studies/INDEX.md`
- Status: COMPLETE

### 2026-12-24 — G288: second reading of the one look of IDEA-098: numbers all match, the reading changed (workflow agent, second pair of eyes)
- Order checked: plan section 4a and `run_looks.py` committed 09:07:07 (f2826940), ledger row 112 written 09:08:45 (+0800), both files unchanged since.
- Recomputed from the raw files with separate code (`second_reading.py`): all 17 declared lines, the split, the money line and its five worst months match, largest difference 1.3e-06. No new look, no ledger row.
- Corrected reading: the positive number is the carry itself. The rank correlation with the later yield change alone is -0.004; carry adds +0.094 and yields -0.037 to the correlation with the return. The test shows that yields did not take the whole carry back (money t 2.0), not that steepness predicts bonds. The give-back of 16% has an error of 0.10 on 0.246.
- Tried to break it (post hoc): not a fixed place (0.015 of 0.206 a year), not the US (0.022); months long US and short Australia are 42% of the months and 54% of the gain; the 13 years of rising yields earned 0.077, the 22 of falling yields 0.282, but by month the order is reversed.
- Recommendation kept at proceed, priority lowered: no data bought for this card alone. No lead decision written.
- Data note: the list of studies that use the Swiss and Japanese ten-year yields was checked against origin/main and all unmerged branches; no result on main changes.
- Files: `second_reading.py`, `second_reading.json`, `build_page.py`, page, `eda.md`, `explore_cells.py`, `eda.ipynb`, `findings.yaml`, `study.yaml` in the study folder, `knowledge/reports/IDEAS.md` (eda line), `alpha_research/research/card_reasons_zh.yaml`, `knowledge/studies/INDEX.md`
- Status: COMPLETE

### 2026-12-24 — G288: IDEA-098 parked by the lead, and the size of the position corrected (workflow agent, the lead's decision)
- Decision recorded: parked. The look met its line, but the positive number is the carry itself. One last step, a pre-committed test on real futures prices of six countries after costs, waits until those data are in the lake for another reason; closed if not positive after costs. No data bought for this card alone, nothing enters a book.
- Corrected from the saved monthly series (`p7_detail.json`, no new run): bonds needed for 10% volatility a year, long plus short, are 4.7 times capital over 1987-02 to 2021-12 (volatility 4.3% with one capital on each side) and 9.0 times over 2013-2021 (2.2%). "About 8 times" is the number of 2002-2021 (7.9 averaged over every split, 8.0 for the steepest two minus flattest two) and had been set beside the 35-year return without its period.
- Card status stays `unvalidated`; blocked by futures prices of the six countries after 2010-05.
- Files: `eda.md`, `build_page.py`, page, `explore_cells.py`, `eda.ipynb`, `findings.yaml`, `study.yaml` in the study folder, `knowledge/reports/IDEAS.md` (eda and triage lines), `alpha_research/research/card_reasons_zh.yaml`, `knowledge/studies/INDEX.md`
- Status: COMPLETE

### 2026-12-24 — G288: third reading of the IDEA-098 page as a newcomer: numbers hold, wording lowered (workflow agent, fresh reader)
- Recomputed from the saved monthly series (`p7_detail.json`, no new look, nothing after 2021): bonds for 10% volatility 4.7 times capital over 1987-02 to 2021-12 and 9.0 over 2013-2021, carry 2.0% and yields -0.3% a year, carry of 2013-2021 a fifth of 1987-1992, -0.6% a year over 2013-2021. All match.
- Claims lowered: "the 35 years are real" became "earned a little in total, evidence not strong"; the money t of 2.0 now stands in the lead box and the conclusion; long US against short Australia (42% of the months, 54% of the gain) is in the conclusion; who pays is worded as an explanation the data cannot show; the card's "Ours: none" became "Ours: weak".
- Plain definitions added for steep curve, carry, volatility, skew and kurtosis. The exchange of the US ten-year future corrected (Chicago Board of Trade), from general knowledge, not checked online.
- Notebook: the two text cells that quote `eda.md` were refreshed; no cell was executed, the outputs are those saved at 11:25 (same code, same data files).
- Files: `build_page.py`, page, `eda.md`, `eda.ipynb` in the study folder, `knowledge/reports/IDEAS.md` (evidence line), `alpha_research/research/card_reasons_zh.yaml`
- Status: COMPLETE
