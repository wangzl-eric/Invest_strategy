### 2026-12-24 — G272: step 4: a first page of what waits, what is new and what runs; five entries; a search for a card (researcher session page-design)
- Why: the owner finds the pages hard to read and to get around (DX183). The old first screen had tiles, a board with a column per stage and no list of new pages, and nine tabs.
- What changed: the nine tabs became 今天, 卡片, 团队, 规则, with 策略篮子 and 发现 beside 卡片. 今天 has one row per question with a button that copies the lead's recommended reply (it records nothing), the report pages of the last 7 days from git and the reports folder, and the cards in hand with their two report doors. 卡片 shows the same cards as 封面, 清单 or 主题; 团队 holds the week's trial and PR counts, effort and sources. A search takes a card's number or name (`/find`), on every page the server draws and on saved report pages. 发现 has drop-down filters that stay on screen and groups by use. Old tab addresses still open where their content went. No number, verdict or lead's box changed.
- Friends' edition: its findings list is the same new view; it has no copy buttons and no copy script.
- Files: `alpha_research/research_pack/home/{page,state,reports,server,findings_view,friends,layer,basket}.py`, `knowledge/shared/page_look.py`, `docs/guides/research_home_page.md`, `tests/unit/test_research_home.py`, `tests/unit/test_findings_library.py`
- Not done: a real phone, Safari, and the friends' site as published online.
- Status: COMPLETE (step 4; not yet merged)

### 2026-12-24 — G272: step 4 after the lead looked at it (researcher session page-design)
- Why: the lead checked the pictures at 1440 and 375 and asked for four changes, and for two things on the cards: which years a replay number covers, and a start date that reads year first.
- What changed: the lists of 今天 lost their two reading lines and gained one line beside the first copy button; each row of 正在推进 has its state beside the name and flows into columns on a wide window; a card's own question has its copy button on 今天; the pool line uses the one word list; a reason that quotes 回放 says which months the replay covers, from the run's `native.json`; the shared chart's start date is a text box read year first (`BookChartCore.day`). No number, verdict or lead's box changed. The phone's top bar leaves room for one more entry: another branch adds 研报探索 after 发现.
- The chart change reaches every page built with `book_chart` from now on; saved pages are not rebuilt.
- Files: `alpha_research/research_pack/home/{page,curves,pipeline,state}.py`, `knowledge/shared/book_chart.py`, `docs/guides/research_home_page.md`, `tests/unit/test_research_home.py`, `tests/unit/test_book_chart.py`
- Status: COMPLETE (not yet merged)

### 2026-12-24 — G272: step 4 takes main in (480, 483, 484), and a reader's points (researcher session page-design)
- Why: main moved while step 4 waited. The lead asked to merge it in and to fix what a reader had raised on the plain-words page, where cheap.
- Merge: the card page keeps main's two-column head and its one result word; the menu keeps main's rule (研报探索 only where its folder exists) with 发现 as the label of the findings entry; 研报探索 has the same search box as the other server pages. Main's full-width rules are unchanged and step 4's lines sit on top of them.
- A reader's points: the line of IDEA-096 names the two things that wait; a recorded decision word "proceed" reads 继续研究; a finding marked 可单独成策略 on a card that has ended without a pass reads 卡已结束，没做成策略 (display only, the findings files keep their word); the number of things that wait comes from one function, shown in the 今天 heading and beside the count of waiting cards; one written mark reason lost an internal goal number. Overview tiles without a result word no longer exist (step 4 removed them).
- Found in the pictures and fixed: the merge had drawn the key to the two labels twice under 封面 (the gallery's own is now left out inside 卡片; the friends' gallery keeps it), and with every fold open a long file path made the card page of IDEA-070 scroll sideways on a phone (the fold's links now wrap; main has the same).
- No number, verdict or lead's box changed. The basket page was not touched.
- Files: `alpha_research/research_pack/home/{page,findings_view,layer,reading}.py`, `alpha_research/research/{card_reasons_zh,words_zh}.yaml`, `docs/guides/research_home_page.md`, `tests/unit/test_research_home.py`, `tests/unit/test_findings_library.py`, `tests/unit/test_home_reading.py`
- Status: COMPLETE (not yet merged)
