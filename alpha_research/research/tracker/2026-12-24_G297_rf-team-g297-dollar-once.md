### 2026-12-24 — G297: readers, release rules and checks for the three files of the dollar-trend test (researcher session dollar-data)
- What changed: preparation for IDEA-116 (the owner asked for one test). Release rules for `TWEX` (H.10, on its
  Wednesday) and `TWEXMTHY` (45 days from the month's first day) in `quant_data/pit.py`; a reader and ingest for
  Ken French's country file (five countries, local currency, monthly, all firms with book-to-market data); a verifier
  that prints counts and yes / no only. No file was downloaded, no real data read, no return computed; nothing is
  signed off. The country file's layout is assumed until the real file is opened.
- Files: `alpha_research/quant_data/{pit.py,connectors/ken_french_countries.py,pipelines/ingest_ken_french_countries.py,verify_ken_french_countries.py}`,
  `connectors/ken_french.py` (licence note), `tests/unit/{test_ken_french_countries.py,test_pit.py}`,
  `docs/guides/local_file_ingest.md`. CLAUDE.md was not changed (not allowed in this task).
- Status: COMPLETE (code); waiting for the owner's yes on the download

### 2026-12-24 — G297: IDEA-116 written before its first look: card, plan, code and reserved years (research-lead)
- What changed: the owner asked for one test of the dollar trend after the lead had advised against it. New card IDEA-116 (hold
  shares of five rich countries instead of US shares after a 13-week dollar fall), its two Chinese lines, and the dated
  correction on IDEA-051's screen line. The plan fixes one rule and at most two counted looks: look 1 on seen years (2006-05 to
  2021-12, 188 months) can only stop the work; look 2 (1979-01 to 1996-03, 207 months) counts. A look refuses to run without the
  lead's release line in the pushed plan. No return was computed, printed or plotted; the code ran on made-up numbers only.
- Two dates differ from the lead's note: look 1's first return month is 2006-05, not 2006-04 (the broad dollar index starts on
  2006-01-02), and the equation with controls has 195 months, not 207 (its twelve-month control starts in 1980-01).
- Reserved years: the older dollar indices are named in RES-003; EXC-001 (RES-003) and EXC-002 (RES-001) assign 1978-09 to 1996-03
  and the US stock return of 1979 to 1992 to this one test. Both notes say what later tests can no longer claim.
- Files: `knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/`, `knowledge/studies/RESERVATIONS.yaml`,
  `knowledge/studies/INDEX.md`, `knowledge/reports/IDEAS.md`, `alpha_research/research/{cards_zh,card_reasons_zh}.yaml`,
  `tests/unit/test_eda_idea116.py`
- Status: BLOCKED (waits for the lead's release of look 1, after the branch is pushed)

### 2026-12-24 — G297: second reader tried to break the plan of IDEA-116 before it is pushed (workflow agent)
- What changed: no rule, date, country or line of the test changed, and no look was run. The plan now says that the broad dollar
  index of look 1 was first published in February 2019, so its earlier values were not known at the time; names every difference
  found between look 1 and look 2 (the largest: look 1 holds the currency, look 2 hardly does); says what the 1.65 line means, where
  each choice came from, and that a changing market slope can add about 0.6 point a year to the gain. Two counts that the plan
  did not list (median spell, one-month spells) are no longer computed. A release now also freezes the release-date code, the error
  formula and the reader of the country file. The card has four more sources, most of them against the idea.
- Checked on made-up numbers: the switch of all 208 and 192 month-ends rebuilt by a walk through the calendar, no difference; the
  dollar value is 12 to 16 days old at the trade.
- Files: `knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/{eda_plan.md,rule.py,run_looks.py}`,
  `knowledge/reports/IDEAS.md`, `tests/unit/test_eda_idea116.py`
- Status: BLOCKED (waits for the lead's release of look 1, after the branch is pushed)

### 2026-12-24 — G297: IDEA-116 tested once and closed (workflow agent)
- Result of look 1, run once on the lead's release (signal ledger row 113; 188 months, 2006-05 to 2021-12): after a dollar fall the
  five rich countries' funds gained 1.41 points a year after costs over a fixed mix (b 0.515% a month, t 1.42, 95 months abroad,
  42 switches). The rule that ignores the dollar and asks who rose more over three months gained 1.57 (t 1.56, 78 months, 43
  switches). The plan needed both "above zero" and "better than the price rule"; the second fails, so the work stops.
- Close: a written rule kept, not a proof of no effect. Both t values are below 1.65 and the two rules are 0.16 point apart. Nothing
  is said about emerging markets or about 1979 to 1996. The price rule was the yardstick and is no finding. No strategy, no
  spec, no change to the base book. A later card counts 14 (12 versions of IDEA-051, its corrected re-read, this look).
- Look 2 was not opened and nothing was downloaded for it. EXC-001 and EXC-002 are taken out of `RESERVATIONS.yaml` unused; the
  years 1978-09 to 1996-03 stay reserved. `ingest_fred.py` leaves the two old dollar indices out unless they are named.
- A second person rebuilt look 1 from the plan alone: 1.408 and 1.572 after costs, t 1.42 and 1.56, same months, same verdict.
- Looked at after the result, no return in it: the two switches stood on the same side in 133 of 188 months (`switches.py`).
- Files: `knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/` (write-up with the failure review, Chinese page, notebook,
  findings), `knowledge/studies/{RESERVATIONS.yaml,INDEX.md}`, `knowledge/studies/2026-12-24_what_gets_in/` (dollar section),
  `knowledge/reports/IDEAS.md`, `alpha_research/research/card_reasons_zh.yaml`,
  `alpha_research/quant_data/pipelines/ingest_fred.py`, `tests/unit/test_fred_lake.py`, `docs/guides/local_file_ingest.md`
- Status: COMPLETE

### 2026-12-24 — G297: second person on the close of IDEA-116 (workflow agent)
- No look was run and no return computed; the result, the verdict and the plan files are unchanged. Every number of the write-up,
  card, reason, findings and page was compared with `look_one.json` and the second person's file, every published figure with the texts.
- Softened: the 1.41 points hold the currency's move (how much was not computed); the two switches are partly, not mostly, the same thing (133 of
  188 months alike, about 94 by accident); rates near zero were read for the US only.
- Corrected: the BIS names Japanese shares above all in the US sales of 1986, and Japan is not one of the five; the Bundesbank speaks of
  firms facing foreign competition, not exporters; the recomputation used the same cleaned files. Published figures without a text
  at hand (Curcuru, Rapach, Froot rows of the card) are out.
- The page's first screen now says what the fixed mix is, what the base book is and what happens next.
- Files: `knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/{eda.md,build_page.py,findings.yaml,eda.ipynb}` and the page,
  `knowledge/reports/IDEAS.md`
- Status: COMPLETE
