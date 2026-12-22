# Market Study Playground

**Purpose:** Interactive learning and exploration environment for studying markets without formal research rigor requirements.

> ## → Start at [`brain/`](brain/README.md)
>
> The **second brain** is where reading is condensed into reusable thought. Everything else in the
> playground produces *source-faithful* notes (L1); the brain holds the *transferable* atoms (L2) those
> notes collapse into, and links back to them:
>
> | | | |
> |---|---|---|
> | **Mechanisms** — what to trade, who pays | 46 atoms | [`reports/IDEAS.md`](reports/IDEAS.md) |
> | **Concepts** — the machinery beneath them | 10 atoms | [`brain/concepts/`](brain/concepts/) |
> | **Verdicts** — what we tried and what happened | 13 records | [`brain/VERDICTS.md`](brain/VERDICTS.md) |
> | **Inbox** — your own raw thoughts, unpolished | live | [`brain/INBOX.md`](brain/INBOX.md) |
>
> Nothing in the brain replaces its source. Run `python3 scripts/check_brain_integrity.py` after edits.

## What is the Playground?

The playground is a **separate space** from the formal research workflow (`research/`) where you can:
- Explore market data interactively
- Test ideas quickly without statistical gates
- Learn quantitative techniques through tutorials
- Generate hypotheses for future research
- Study market relationships and regimes

## Key Differences from Research Workflow

| Aspect | Formal research (`alpha_research/`) | Knowledge tree (`knowledge/`) |
|--------|----------------------|---------------------------|
| **Purpose** | Production strategies | Learning & exploration |
| **Rigor** | Gates in `factory_config.yaml`, owner promotion | No gates, no formal review |
| **Output** | Strategy folders, verdicts | Study folders, observations |
| **Backtest** | Mandatory (one-call review) | Optional (visualization focus) |
| **Timeline** | Multi-round review (days/weeks) | Single session (hours) |
| **Documentation** | tracker entry file (`alpha_research/research/tracker/`) | Lightweight `studies/<topic>/README.md` |

## Quick Start

```bash
# Activate environment
conda activate ibkr-analytics
export PYTHONPATH=.

# Launch Jupyter
jupyter lab

# Open a tutorial notebook
knowledge/tutorials/00_getting_started.ipynb
```

## Directory Structure

```
knowledge/
├── README.md                    # This file
├── QUICK_REFERENCE.md          # Cheat sheet for common tasks
├── GET_STARTED_QUICK.md        # Quick start workflow
├── FIELDS.md                   # RETIRED taxonomy — kept for reference
├── brain/                      # Concept/verdict KB (indexed, pre-commit guarded)
├── domains/                    # KNOWLEDGE_{FX,EQUITY,MACRO,VOL}.md
├── papers/                     # Paper notes + INDEX.md
├── reports/                    # Report library + IDEAS.md (the idea pool)
├── books/                      # Book chapter notes, one folder per book
├── studies/                    # ← your own investigations live here
│   ├── TEMPLATE.md            # the single study template
│   └── <YYYY-MM-DD>_<topic>/
├── fields/                     # Field primers only (README.md per field)
├── sources/                    # Source PDFs
├── shared/                     # viz_helpers.py + notebook templates + study_dashboard/ (report template)
├── tutorials/                  # Numbered platform tutorials (00-08)
└── skills/                     # market-study (not harness-loaded)
```

## Where work goes

| What you are doing | Where it goes |
|---|---|
| Reading a paper / report / book | `papers/`, `reports/`, `books/` |
| **Your own investigation** | **`studies/<YYYY-MM-DD>_<topic>/`** |
| A claim that survived the work | `brain/` (concepts, verdicts) or `domains/` |
| An idea queued for formal rigor | `reports/IDEAS.md` |
| Rigor-gated, promotable strategy | `alpha_research/` (leaves this tree) |

**`fields/` is retired** (2026-08-18) — see [FIELDS.md](FIELDS.md). The nine field
`README.md` files remain as useful primers (key questions, data sources per field),
but do not file new work there. Topic organisation now derives from content:
`domain:` frontmatter in `brain/concepts/` and the mechanism families in
`reports/IDEAS.md`.

The nine field primers under `fields/` list key questions and data sources per field
(volatility, momentum, carry, macro, correlation, options, fx, crypto, portfolio).
Read them for orientation; file the work itself in `studies/`.

## Leveraging Existing Infrastructure

The knowledge tree reuses your existing components:

### Data Access
- **alpha_research/quant_data/** - `api.get_data()`, lake, connectors (yfinance, FRED, Databento, Binance, akshare)
- **core/market_data_store.py** - Parquet data lake
- **core/market_data_service.py** - FRED macro data
- **shared/viz_helpers.py** - Reusable plotting functions
- **shared/study_dashboard/** - Study report template: CSV writer with embargo check, dashboard page skeleton, LaTeX renderer (`TEMPLATE.md`)

### Skills (`.claude/skills/`)
- **data_fetcher** - Pull market data
- **read-to-learn** / **read-industrial-report** - Study papers, books and practitioner reports
- **explain-mechanism** - Desk-level explanation of an instrument or convention
- **frontend-design** (Anthropic) / **visualization** (Atlassian) - Look of pages, and interactive Plotly charts. Our own rules stand at the top of each and win; source and licence in each folder's `SOURCE.md`

### Existing Notebooks
The playground complements (not replaces) existing tutorials:
- `tutorials/04_signal_research.ipynb` - Signal development

## Mechanism Q&A

```bash
# Explain a market instrument, spread, or convention (desk register)
/explain-mechanism "how does the cross-currency basis actually work?"
```

The Tutor / Explorer / Cerebro / Dev agent-deck team was retired in WP-0.6 (definitions archived
under `docs/archive/agent_team/`).

## Starting a New Study

```bash
# 1. Create the study folder (date-prefixed, topic-named)
mkdir -p knowledge/studies/2026-09-04_my_study/{notebooks,data}

# 2. Copy the single template
cp knowledge/studies/TEMPLATE.md knowledge/studies/2026-09-04_my_study/README.md

# 3. Skim the relevant field primer for key questions and data sources
cat knowledge/fields/volatility/README.md

# 4. Start analyzing
jupyter lab
```

See [GET_STARTED_QUICK.md](GET_STARTED_QUICK.md) for detailed workflow.

## Graduating to Research

When a playground study shows promise:

1. **Review prior verdicts** - Check `brain/VERDICTS.md` and the relevant `domains/KNOWLEDGE_*.md`
2. **Check data requirements** - Verify data quality meets research standards (`docs/guides/data_verification_sop.md`)
3. **Capture an IDEAS card** - `reports/IDEAS.md`
4. **Follow the formal path** - `docs/guides/strategy_pool_workflow.md` (proposal → weights-contract runner → manifest → review → pool)

## Common Tasks

See [QUICK_REFERENCE.md](QUICK_REFERENCE.md) for detailed reference on:
- Loading market data
- Creating visualizations
- Computing correlations
- Identifying regimes
- Mechanism Q&A

See [GET_STARTED_QUICK.md](GET_STARTED_QUICK.md) for quick start workflow and common analysis patterns.

## Getting Help

- **Mechanism Q&A**: `/explain-mechanism "your question"`
- **Documentation**: See QUICK_REFERENCE.md
- **Existing tutorials**: Check `tutorials/`
- **Research workflow**: See `alpha_research/research/README.md`
