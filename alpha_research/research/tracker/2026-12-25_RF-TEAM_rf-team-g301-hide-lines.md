### 2026-12-25 — RF-TEAM: RF-TEAM G301: lines of a compact chart can be hidden by a click on their name (researcher session rf-team-g301-hide-lines)
- The owner said that on the strategy basket page none of the time-series lines could be hidden: a compact chart without holdings has no Plotly legend, and the names over it were plain text.
- In such a chart with two lines or more each name (the part before 「：」) is now a button that hides its line in the growth and drawdown panels and brings it back; the choice survives a change of the start date, hiding the last line shows all, and the table keeps every book.
- Every other chart is byte for byte as before (compared before and after on made-up books); the look of the buttons is its own style block beside the shared one, so it does not reach the others.
- Files: knowledge/shared/book_chart.py, tests/unit/test_book_chart.py, docs/guides/research_home_page.md
- Status: COMPLETE
