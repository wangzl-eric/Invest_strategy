# Study dashboard — template and checklist

Created 2026-10-19 from the VIX study (`knowledge/studies/2026-10-18_vix_cross_asset/`), which is the
worked example of everything below.

A study dashboard is the visual report of a **knowledge-space study**: exploratory, no rigor gates.
Formal strategies get the review pipeline's `02_BACKTEST_REPORT.md` / `03_PROFESSIONAL_REPORT.md`
instead (`python -m alpha_research.review`). The dashboard is published as a private claude.ai
**Dashboard** artifact. Its numbers come only from attached CSV files the study writes, so the
report can be rebuilt from the repo.

## What is in this folder

| File | What it is |
|---|---|
| `writer.py` | `ReportWriter`: writes the report CSVs in the three shapes the page reads, enforces the exploratory cutoff (no date after 2025-09-30, DX42) and the 8 MB file limit, and records `report_manifest.json` |
| `skeleton/index.html` | Page skeleton: styles, chart helpers, and an example of each section type, with `REPLACE` markers |
| `skeleton/formulas.html` | TeX source for the skeleton's two drop-downs |
| `render_formulas.js` + `package.json` | Pre-renders the TeX drop-downs to SVG (MathJax 3) and writes them into the page plus `math.js` |

## Workflow

1. **Analysis script(s)** in the study folder write their results to JSON, for example
   `vix_study.py` → `data/results.json`.
2. **`export_report.py`** turns the results into the report CSVs with `ReportWriter`, writing
   `data/report/*.csv` and `report_manifest.json`. Run it after every rerun of the analysis.
   - `facts`: long `table, key, field, value`, one row per number quoted in the text, a tile or a
     small table.
   - `series`: one row per date (`date`, `week` or `month` first), one column per line on a chart.
   - `table`: any tidy frame, key column first.
3. **Page**: copy `skeleton/` to `<study>/report/`. Then write sections (anatomy below), wire each
   chart in the `dash.onData` block, and delete the example sections.
4. **Formulas**: write each section's drop-down in `report/formulas.html` (`$$…$$` display,
   `\(…\)` inline). Then render, from this folder:
   ```bash
   npm install
   node render_formulas.js <study>/report/formulas.html <study>/report/index.html <study>/report/math.js
   ```
   `math.js` is generated, so don't commit it: render it again before publishing.
5. **Publish**: ask Claude to create a Dashboard artifact for the study. Give it:
   - the CSVs, attached as file datasets with `fixed: true`;
   - each dataset's title and description, copied from `report_manifest.json`;
   - `report/index.html` as `files/index.html` and `math.js` as `files/math.js`.

   Keep the dataset ids the page uses (`data-source="…"`).
6. **Record** the artifact link in the study `README.md`, and a dated entry in `FINDINGS_LOG.md`.

## Page anatomy — the ideas worth copying

- **Title and a one-sentence takeaway** that carries the key numbers as marks.
- **Four to six headline tiles**, each naming its window and giving a one-line definition.
- **"Where the data come from"**: one row per input, with these columns:
  - Data
  - Series
  - Origin: the vendor, and the route into the lake
  - Check status: *verified / not verified / not used*
  - Used for

  Include a row for the better source you did *not* use, and say why. Put the cutoff in the note
  above the table.
- **"Conventions used throughout"** drop-down: the return definition, annualisation, close-time
  mismatches, PIT handling of macro data, and "descriptive only".
- **One section per question.** Each section has:
  - a heading that **states the claim**, not the topic ("Treasuries stopped hedging after 2021",
    not "Stock-bond correlation");
  - two or three sentences with marked numbers;
  - one to four chart cards, each with a one-line note giving units, window and what a reference
    line means;
  - a **"Formulas and assumptions"** drop-down: formulas first, each labelled in words, then the
    assumptions, then the reference the method follows (book chapter, paper notes).
- **A null or benchmark on every test chart**: a band from simulated null paths, the model constant,
  buy-and-hold. A result is only shown against what it would look like by chance or under the
  simple model.
- **Method and limits** at the end: overlapping windows, eras chosen by eye, the sample start forced
  by the shortest series, unverified inputs, and no significance tests.

## Rules

- **Every number on the page comes from a dataset.** Numbers in the text are marks
  (`data-source`, `data-field`, `data-where`, optional `data-fmt` with a d3 format). There are no
  literals in markup or arrays in scripts. Method constants such as 21 sessions or the 95th
  percentile are fine.
- **Embargo**: exploratory data stop at 2025-09-30 (owner decision DX42; 2025-03-25 before 2026-11-30). `ReportWriter` raises
  `EmbargoError` on any later date, including period-end labels: a `W-FRI` or month-end resample
  labels the last bucket after the data, so pass labels through `clip_period_labels`.
- **The repo is public**: no account data, no absolute local paths, no credentials in the page, the
  CSVs or the TeX.
- **Size limits**: 256 KB per page file (`index.html`, `math.js`), so split the drop-downs across two
  math files if the renderer warns; 8 MB per CSV.
- **Unverified inputs** (for example yfinance index closes) are labelled as such in the sources
  table and used as signals only.

## Idea study pages (2026-10-25)

Every card in the idea pool also gets a study page in this format, generated on request rather
than published: `idea/page.html` is this skeleton's `<style>` block and chart helpers copied
verbatim (a test keeps them in sync), plus two local stand-ins for the Dashboard runtime — the
theme variables and a `dash` shim over datasets embedded in the page. d3 and MathJax load from a
CDN, so the formulas drop-downs render live instead of through `render_formulas.js`.

- **Data:** `alpha_research.ideas.study.idea_study(id)` — the card and entry sections from
  `IDEAS.md`, every quick screen's `signal_eval.json` and every conditional test's
  `condition_eval.json` that names the idea, in the `facts` / table shapes above.
- **Page:** `dashboard/backend/idea_study_page.py` renders it with the anatomy above (claim
  headings, marked numbers, chart cards with their baseline, a formulas drop-down per section,
  method and limits) and serves it at `GET /api/ideas/{IDEA-NNN}/study`.
- **Entry point:** the dashboard's 💡 Ideas tab — the Study column and the detail panel link to
  each page. Pages are always current: they read the pool and the screen outputs on each request.

Use the full workflow above (CSVs, Dashboard artifact) for a study you want to keep and share;
the idea pages are the always-live view of the funnel.

## Chart helpers in the skeleton

All of them size from the container width and draw tooltips that stay inside the card.

| Helper | Draws |
|---|---|
| `lineChart(el, rows, series, {refs, yDomain, yFmt, height})` | lines over dates (`date` / `week` / `month` column) |
| `xyChart(el, rows, {x, xLog, series, band, refs, xTicks, xFmt, yFmt, vFmt, xLabel})` | lines over a numeric x, an optional shaded null band, dashed or dotted series |
| `barChart(el, cats, groups, value, {unit, yFmt})` | grouped vertical bars |
| `fillTable(table, rows, cols)` | table body; negative cells in the danger colour |
| `fillFacts(id, rows)` | every mark on a facts dataset, formatted by `data-fmt` |
| `legend(el, items)` | swatch legend |

## Before publishing

- [ ] `export_report.py` ran after the last analysis run; `report_manifest.json` is current.
- [ ] Every number in the text is a mark, and every mark has a matching row.
- [ ] The sources table lists every input with its check status, plus what was not used.
- [ ] Every section heading states a claim; every test chart shows its null or benchmark.
- [ ] Every section has a "Formulas and assumptions" drop-down; `render_formulas.js` reports
      0 TeX errors.
- [ ] Method and limits name the weak points: overlap, eras chosen by eye, sample start, inputs that
      aren't verified.
- [ ] Nothing in the page, the CSVs or the TeX holds an absolute local path or account data.
