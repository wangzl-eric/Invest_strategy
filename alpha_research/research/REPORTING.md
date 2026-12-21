# Reporting charter

<!-- 2026-12-21: drafted by the researcher session of G194 (DX166). Checked by scripts/check_methodology.py, not wired into pre-commit. -->

**Draft, not in force.** The owner reads it first. Until then the rules it replaces hold as they stand. What was replaced, and where each rule went, is in `docs/plans/2026-12-21_reporting_mapping.csv`.

This file says how a result is told. How a result is obtained is in `alpha_research/research/METHODOLOGY.md`, and where the two meet, that file decides; steps, commands and file layouts are in the guides. Decide a new case from the principles. Write a new line only when no principle decides it, and then replace or merge an old one. Each line ends with the decision it came from and the check that enforces it, or **no check**.

- `[cfg: key]` points to a value in `alpha_research/research/factory/factory_config.yaml`; `[no key: name]` marks a value that has none.
- `open: Q1` marks a line that waits for the owner's answer in `docs/plans/2026-12-21_reporting_reading.md`.

## Principles

**R1. Give the reader the answer first, in their language, on one page.**
*Why:* The reader is technical and short of time. What is not on the first page is not read, and a result that has to be dug out is a result not delivered.
*Case:* The parameter-sensitivity page opens with its answer: no flag lit on either book, but equal weights keep 61% and 96% of the Sharpe ratio, so the flag proves nothing. Two numbers carry the page.

**R2. Say what a thing is and why it should pay before you say how it did.**
*Why:* A performance number cannot be judged by someone who does not know what was held, by what rule, and what it does in a crash.
*Case:* A report once gave the base book's results and not its rule. The reader could not tell what was being judged.

**R3. Every number says where it comes from, and what was not checked says so.**
*Why:* An old run, a re-read and a new run look the same on paper. A simulated number looks like a real one.
*Case:* A page gave an average gross exposure of 0.47 for 2006 to 2021. It was the figure of the whole run, to March 2025; to 2021 it is 0.50. The label was wrong, not the number.

**R4. Under every chart and table, say how to read it and what this result means.**
*Why:* A title says what is drawn. It does not say where to look, what good and bad would look like, or what the result leaves open.
*Case:* On 2026-12-21 the repo held 59 HTML pages, templates not counted. On 10 of them some line said how to read something; on none did a chart carry both lines.

**R5. Explain every symbol and every method with a real number, on every page that uses it.**
*Why:* A formula or a test name that is not understood stops the reader, and everything after it is taken on trust.
*Case:* Two pages on the steepener used return symbols with marks nobody had defined. Both were given symbol tables afterwards, and a page without one is now refused.

**R6. Show a result beside what it has to beat, on the same scale.**
*Why:* A curve alone always looks like something. Only the gap to what anyone could hold, at the same risk, says what the work added.
*Case:* The sector book's Sharpe ratio of 0.85 looks good alone. Equal weights give 0.82, and what is left after the market is 0.26 with an error of 0.33.

**R7. A failed result is explained, not announced.**
*Why:* "It does not work" hides which setting, which link and which years failed, and so also what to try next.
*Case:* "The six-month window failed" and "no window works" are different results. The steepener scan showed 0.51 at 63 sessions and about zero from 126 up, and that is what its page had to say.

## Every page for the owner (OP)

- **OP-1** Order: the conclusion and how sure it is; where the numbers come from; the few numbers that carry it, each beside its comparison; what was learned, also from a fail; other patterns, marked "observed, not tested", changing no verdict and no setting; the next step and what it needs. Then the method, then the detail. Short paragraphs, plain words, readable on a phone. *(DX113, DX122 · **no check**)*
- **OP-2** The page is HTML, for one look across pages. Everything the reader sees is in Simplified Chinese, hover text and buttons included; a ticker carries its Chinese label, and a sleeve name lists what it holds. Sections, charts and tables are numbered in page order under a contents box and cited by number. *(DX167 · **no check**)*
- **OP-3** A table directly under the conclusion gives, for each source of numbers: what, kind (recorded run, re-read, new run, design not run), made on, data to. A re-read names its run; where old and new mix, each sentence names its row, in email and chat too. A design not run or an old report says so first. Sandbox runs are counted; simulated or resampled numbers are labelled. *(DX122, DX136, DX155 · **no check**)*
- **OP-4** "怎么做的" stands before the first chart: the steps, the cases and how many, each input and why, how it was fitted and checked against what. A non-standard method gets one worked example, start to finish. *(no decision row · **no check**)*
- **OP-5** Before any curve: what the book holds, its weights as formulas, the intuition of each part, whether it makes economic sense, and what it does in a crash. A book is named by what it is, after its registry id, with the same name and colour everywhere. *(DX118 · check: `python -m alpha_research.lineage check` and `python -m knowledge.shared.book_chart check`, on names only)*
- **OP-6** Right under every formula stands a "符号说明" table: 符号, 读法, 意思, 单位, 例子 from the saved run. It covers every superscript, subscript, operator and range. *(no decision row · check: `python -m knowledge.shared.book_chart check`, at pre-commit only)*
- **OP-7** Every result carries both its EDA and its return curve. The curve is drawn with `knowledge/shared/book_chart.py`: one interactive figure of growth, drawdown and holdings, daily, a start date moving all panels and the table, each book described, with SPY, the 60/40, and the training and validation years. *(DX113, DX122 · check: `python -m knowledge.shared.book_chart check`, at pre-commit only; it does not look for the benchmarks · open: Q2, Q3)*
- **OP-8** Under each chart and table stand two lines, "怎么看：" and "说明什么：". One scale per chart, with its own table under it. The axis says in words what it is, and linear or log. An assumptions line gives costs, fills, rebalancing, what data a weight may use, and how each benchmark is built. Markers say what they mark and how many were left out. *(DX122, DX166 · **no check**)*
- **OP-9** Books are judged on the Sharpe ratio, given once, with maximum drawdown, Calmar and the tail (beta, crash legs, skew, worst month), against a baseline matched in exposure and beta, at the same volatility [cfg: objective.target_portfolio_vol] and the same maximum drawdown [no key: book.max_drawdown]. A scaled line says it is after the fact, and whether its leverage is reachable. *(DX118, DX160, DX162 · **no check**)*
- **OP-10** An event is drawn only with `python -m alpha_research.backtests.reporting.event_study`, the window tight around it. The review of the worst stretches gives, for each, prices, holdings, loss by holding, the economic reading, and what the rule did in the other stretches. *(DX122, DX123 · check: `tests/unit/test_event_study.py` fixes the format; a chart drawn by hand is not detected)*

## EDA report (EA)

- **EA-1** It shows the table of implications with the reading of each link, and the standard panels. An idea with no sandbox run and no recorded test has no return curve: show the baseline it will be judged against, and the power. *(DX113, DX136 · check: `python -m knowledge.shared.eda check`, on the EDA folder · open: Q8)*

## Screen and review report (SR)

- **SR-1** Tools write it from saved stages; nobody edits it. After the verdict it opens with the raw Sharpe ratio against cash, return and maximum drawdown, beside SPY held at the same beta, and then the book against the 60/40 at the same volatility. It says that closed ETFs are missing. *(DX14, DX26, DX93 · check: `python -m alpha_research.research_pack check`, at pre-commit only; the order is not checked · open: Q1)*

## Fail and close (FC)

- **FC-1** After the conclusion, three headed sections: where it failed; why, in the data and with outside evidence; what to add: refined hypotheses ranked, each with mechanism, rough prior and data needed, or why there are none. A close names the parameter values tested and shows their neighbours, in sample beside out of sample, before calling an idea dead. *(DX136, DX137, DX155 · check: the EDA check, from IDEA-094; nothing after a screen or a review)*
- **FC-2** A theme ends with a closing memo and a plain-language Chinese report of the path taken. *(DX54 · check: `python -m alpha_research.lead deliverable`)*

## ML page (ML)

- **ML-1** One page from the shared builder, from saved outputs only, as `docs/guides/ml_deliverable_builder.md` sets out: model quality, from the model to the position, the stacked chart at actual positions, statistics, event cases. Each quality number stands in sample beside out of sample. Each table says whether it is a real read or a control. *(DX69, DX79, DX97 · check: `python -m alpha_research.lead deliverable` · open: Q3)*

## The lead's box (LB)

- **LB-1** Under the title stands "主管的读法", dated: the verdict, what matters most, what the charts say together with their numbers, corrections of anything said earlier, what the lead re-ran and did not, what comes next, what waits on the owner. Only the lead writes it; the researcher leaves the place free. *(no decision row · **no check**)*
- **LB-2** The lead holds each page against this file before the owner sees it and sends back one with a part missing. A page that passes is opened on the owner's desktop and sent, a copy kept in the reports folder, and the research index refreshed. Its message says what it is, the verdict and where to look first, and does not retell the page. *(no decision row · **no check**)*

## Daily email (EM)

- **EM-1** The lead sends one research email a day; nobody else sends any. Body: the conclusion of each workstream, what waits on the owner, what was decided and by whom. Attached: final reports only, and one file of the day's observations. What cannot wait goes as a one-line push notification. *(DX53, DX129 · **no check** · open: Q4)*

## Session report and reply (SE)

- **SE-1** A researcher's last message opens with the fixed Chinese lines of the team manual: what and its state, the result, what is needed. Then the numbers with their files, the observations, and what could not be confirmed. *(DX54, DX55 · **no check**)*
- **SE-2** A reply uses the language of the owner's last message, answers the question asked first, links every output, and ends on one decision with a recommended default. A choice that sets the owner's own risk or money gets its options and their consequences in numbers, and no recommendation, because the assistant gives no personal investment advice. *(no decision row · **no check**)*

## What never appears (NO)

- **NO-1** Account data, credentials, the compliance list, local paths, text from sell-side reports. A report page says nothing personal about the owner and names a decision by its id, not by the owner's words; a data sign-off still records the owner's exact words in the data ledger. *(no decision row · check: pre-commit looks for secrets; nothing looks for the rest)*
