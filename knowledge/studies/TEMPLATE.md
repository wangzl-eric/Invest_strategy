# Study Template

The single template for a study under `knowledge/studies/<YYYY-MM-DD>_<topic>/`.
Copy it to that folder's `README.md` and fill it in as you go.

This is exploratory work — no rigor gates, no PSR/DSR, no PM review. Those belong to
`alpha_research/`. A study earns its way there via `reports/IDEAS.md`; see
"Next Steps" below.

---

## Registry entry (`study.yaml`, required)

Every dated study folder also carries a `study.yaml` (KNOW-4). It feeds the generated
`knowledge/studies/INDEX.md` and is checked by pre-commit (`check-study-registry`):

```yaml
id: YYYY-MM-DD_topic          # = folder name
date: YYYY-MM-DD              # = folder date prefix
title: Short title
question: The one question the study asks
status: active                # active | complete | archived
data_cutoff: 2025-09-30       # ≤ 2025-09-30 (fixed exploratory cutoff, DX42) ...
# cutoff_override: why        # ... unless this says why not
# kind: eda                   # an EDA folder (UP-21): needs card, eda_plan.md and eda.md
# card: IDEA-0NN              # the card this EDA serves (kind: eda only; also listed in ideas)
# kind: literature            # a literature review (G140): no data run; needs reading_list.md with scored sources
inputs:                       # at least one; exactly one of dataset / source each
  - name: SPY, TLT total returns
    dataset: yfinance/bars/etf_us/1d   # lake slug, must be in docs/data/ledger.jsonl
    series: [SPY, TLT]                 # codes it reads, or `all` (lake only); required from 2026-12-20 (G175)
    read_from: 1993-01-29              # first day the code reads, not the first day of the result; required too
    # read_to: 2021-12-31              # only when this input stops before data_cutoff
    # frequency: daily                 # daily | weekly | monthly ...; required from 2026-12-21 (G198) on a dataset whose
    #                                  # sign-off limits it (SIGNOFF_LIMITS.yaml); the return frequency the code reads
    check: signed-off                  # signed-off | verified (lake only) | spot-checked | unverified
  - name: ^VIX closes
    source: yfinance, pulled live      # a source with no market data (papers): read_from: none, no series
    series: [^VIX]
    read_from: 1990-01-02
    check: unverified
    note: optional caveat
report: report/index.html     # path in this folder, a URL, or null
ideas: [IDEA-001]             # IDEAS cards; each must link to ../studies/<id>/ and vice versa
# reviews: [IDEA-002]           # cards looked at again without editing them: their home pages list this study's page
verdict: ""                   # required once status is complete
next_step: ""                 # required unless archived; write "none" if there is none
# reservation_exception: EXC-001  # only with an exception the research lead listed in RESERVATIONS.yaml
# signoff_exception: SX-001       # only with an exception the research lead listed in SIGNOFF_LIMITS.yaml
```

**Two pages per card (G246, DX178; before it G224, DX173).** A card has an exploration page and a backtest page, and they
are different reports. A study of `kind: eda` that concludes (its `eda.md` states a recommendation) must leave the card's
**exploration page** (`日期_IDEA-编号_短名_数据探索.html`): a page of its own, or the page made from `eda.md` by
`python -m alpha_research.research_pack home pages --convert` (a Chinese front, then the English original in a fold). It is broader than the card: the
product and who is on the other side, the data, the return distribution and tails, the relation to stocks and rates, the
macro picture (NBER start, end and announcement dates), the checks tied to the card, what we learned. A recorded test
leaves the **backtest page** (`…_回测.html` or `…_筛选.html`): exactly the card's rule. Two pages of one kind need a
line in `alpha_research/research/card_reports.yaml`. The pre-commit hook `check-card-reports` (`home check --reports`)
refuses a commit without them. Guide: `docs/guides/research_home_page.md`.

**Chinese front (G284, 2026-12-23).** The owner reads Chinese, so a concluded exploration whose `eda.md` is in English
leaves `eda_zh.md` beside it. The page opens with it; the English follows in a fold, unchanged. Format:

```markdown
<!-- of: <first 12 hex of the SHA-256 of eda.md> -->
# IDEA-0NN 这张卡问的问题，写成一句话

结论：先说答案，一两句，带最要紧的那个数字和它的意思。

## 想法            who is on the other side, why it pays, when it fails
## 用了什么数据      what, from when to when, what was kept unseen
## 数据里看到了什么   one numbered finding per heading, the heading is the finding; a picture has 怎么看 and 说明什么 under it
## 每一环查得怎么样   the implication table in plain words, every row: 环节 | 应该看到 | 结果 | 关键数字
## 当时的建议       what the exploration recommended; the card's page has today's decision
```

Short sentences and ordinary words; every technical word gets its meaning where it first appears; no ticket numbers, no
row of bold labels, Chinese quotes (“ ”). The 结果 column says 成立, 不成立 or 说不清 and nothing else: whether the sentence
under 应该看到 is true in the data. For a failure condition 成立 therefore means that the failure shows. What was not looked
at is 说不清, with 没有看 in the last column. One line above the table says this to the reader. Every number is copied from
`eda.md` or `eda_results.json` (rounding and % or 基点 are fine): the check refuses one it cannot find there. A study with
exchange data (`inputs` in `study.yaml`) writes words only, no measured number, and calls the last column 实际看到. When
`eda.md` changes, read the front again and set `of:` to the hash the check prints. The pre-commit hook
`check-card-reports` refuses a concluded English exploration dated 2026-12-24 or later without it.

**Findings (G247, DX179).** A concluded exploration also leaves `findings.yaml` beside `eda.md`: 2 to 5 findings, each
one plain Chinese sentence with a number copied from `eda.md` (`zh`), plus `where` (the section), `product`, `driver`,
`who_pays`, `when` (before_stress / during_stress / after_stress / always), `evidence` (training_only / also_2022_2025 /
one_or_two_cases / contradicted_later) and `use` (stand_alone / condition / risk_warning / none). A finding the text does
not support is left out. `python -m knowledge.shared.findings check` validates every file; `study_registry check` refuses a
concluded exploration dated 2026-12-23 or later without one. The research home page's 发现库 (`/findings`) lists them all.

**Walkthrough notebook (G232).** A concluded EDA also leaves `eda.ipynb` (made by `python -m knowledge.shared.eda notebook
<folder>`; `eda run` / `eda fill` make it): a read-only notebook that shows every saved output, section by section, whatever
subfolder it sits in. `eda check` holds a concluded EDA whose notebook is missing or stale; pre-commit also refuses one
that leaves out a saved file or shows an older version of it (then: `eda notebook --force <folder>`). A study with
`explore_cells.py` (G257) gets its own exploration first in that notebook: cells that compute, with parameters the reader
can change. Example: `2026-12-16_eda_modular-book/`. Guide: `docs/guides/research_home_page.md`.

**Market explorations (G260).** An exploration of a whole market with no card behind it (`exploration_plan.md`) also leaves
a notebook: `explore_cells.py` (8 to 15 cells computing from the lake or saved runs, parameters in the first one, one plain
Chinese line above each chart) and the `eda.ipynb` that `python -m knowledge.shared.eda notebook <folder>` builds from it.
Where a number comes from CME settles the notebook is built with `--no-run` and committed without outputs, and its first
cell says that one Run All fills it. `study_registry check` refuses one dated 2026-12-23 or later without both. The home
page's market line and 发现库 link each notebook in JupyterLab.

**Reserved windows (G175).** [`RESERVATIONS.yaml`](RESERVATIONS.yaml) lists the years of each market held unread for one
future test. The check refuses a study dated 2026-12-20 or later whose dataset, series and years overlap one. Read other
years, or ask the research lead for an exception and cite its id. Fill in `series` and `read_from` with the plan, before
any data is read: the check sees what you declare, not what the code opens. Saved curves of another study count as a
`source` with that study's series and first day. The shared readers (`load_fred`, `load_regimes`) start at 1990-01-01
unless you pass `start=`, so a Treasury yield read with the default has `read_from: 1990-01-01` and is refused.

**Sign-off limits (G198).** A data sign-off can say what the dataset may be used for ("weekly and monthly returns, before
2010-06"). [`SIGNOFF_LIMITS.yaml`](SIGNOFF_LIMITS.yaml) holds those limits, copied only from the words of a recorded
sign-off row. The check refuses a study dated 2026-12-21 or later whose input on a listed dataset declares a `frequency`,
a window (`read_from` to `read_to`, else `data_cutoff`) or a `series` beyond them, and an input on a limited dataset that
declares no `frequency`. Read inside the limit, or ask the research lead for an exception and cite it as
`signoff_exception`. An older study is not asked to declare; it passes if its `data_cutoff` and series are inside the
limit, or the lead recorded a waiver. The check sees what you declare, not what the code opens. Plan:
`docs/plans/2026-12-21_signoff_limits_register_plan.md`.

```bash
python -m knowledge.shared.study_registry list            # all studies
python -m knowledge.shared.study_registry show <id>       # one study + the ledger's current input status
python -m knowledge.shared.study_registry check           # what pre-commit runs
python -m knowledge.shared.study_registry index           # re-render INDEX.md after editing a study.yaml
```

---

## Study Information

- **Date**: YYYY-MM-DD
- **Topic**: Brief description
- **Hypothesis**: The one claim this study is trying to support or kill
- **Status**: In Progress | Complete | Archived
- **Notebook**: Path to notebook file (if applicable)

---

## Motivation

Why is this worth a day? What made you curious — a paper, a report, a market move,
a contradiction between two things you believe? Link the source if there is one.

---

## Question

What specific question are you investigating?

Example: "How does SPY-TLT correlation change during high VIX periods?"

---

## Data

- **Assets**: SPY, TLT, GLD, etc.
- **Macro indicators**: VIX (VIXCLS), 10Y yield (DGS10), etc.
- **Period**: Start date to end date
- **Source**: `quant_data.api.get_data` (local Parquet first), FRED, yfinance
- **PIT**: macro series are publication-lag shifted by default — say so if you overrode it

---

## Methodology

1. Load price/macro data
2. Calculate returns/volatility/correlation
3. Split by regime (if applicable)
4. Visualize patterns
5. Compute statistics

---

## Observations

1. **Finding 1**: Description with supporting data
   - Example: "Correlation becomes more negative during VIX > 25 (-0.6 vs -0.3 in low vol)"
2. **Finding 2**: Description with supporting data
3. **Finding 3**: Description with supporting data

Surprises count double — write down what you did *not* expect.

---

## Visualizations

For a shareable report, use the study-dashboard template in `knowledge/shared/study_dashboard/`
(`TEMPLATE.md`): report CSVs written with an embargo check, a page skeleton with chart helpers, and
LaTeX formula drop-downs. Worked example: `2026-10-18_vix_cross_asset/`.

- `correlation_chart.html` — Rolling correlation over time
- `regime_comparison.html` — Statistics by regime
- `drawdown_chart.html` — Drawdown analysis

---

## Caveats

- Data quality issues
- Sample size limitations
- Regime definition choices
- Survivorship bias
- Look-ahead bias (if applicable)

---

## Files

```
<YYYY-MM-DD>_<topic>/
├── README.md          # this file
├── study.yaml         # registry entry (see above)
├── FINDINGS_LOG.md    # one line per session
├── notebooks/         # analysis notebooks
├── data/              # study-specific cached data
└── charts/            # exported visualizations
```

A reusable data module (e.g. `vol_data.py`) at the study root is fine and encouraged
once the same pulls repeat — see `2026-06-24_volatility_workstation/` for the shape.

---

## Next Steps

- [ ] Extend analysis to other equity indices
- [ ] Test stability across longer history (pre-2020)
- [ ] Compare to international markets
- [ ] Promote to `reports/IDEAS.md` if the claim survived
- [ ] Capture a durable claim into `brain/` (`/capture-finding`) or a domain KB

---

## References

- Related studies under `knowledge/studies/` or `knowledge/books/`
- Paper notes in `knowledge/papers/`, report digests in `knowledge/reports/`
- Concepts in `knowledge/brain/concepts/`
- External articles or papers

---

## Notes

- Interesting patterns noticed
- Questions raised
- Ideas for future studies
- Connections to other work
