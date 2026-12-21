# AGENTS.md

Pointer file for coding agents. The detailed, maintained guidance lives in `CLAUDE.md`
(architecture, layering, look-ahead rules, tracking rules) and `EXECUTION_PLAN.md`
(roadmap, decisions, conventions in §2). Read those before changing anything.

## What this repo is

IBKR portfolio analytics and a quantitative research factory: `core/` (shared
infrastructure), `alpha_research/` (data, review pipeline, strategy pool, execution),
`dashboard/` (FastAPI + Dash app) and `knowledge/` (study notes). Layering: `core` imports
nothing internal; `alpha_research` imports `core`; `dashboard` may import both.

## Project management (Notion) — read first

Goals, priorities, owner decisions and progress live in the owner's Notion "PA Investment — Project Hub"
(https://app.notion.com/p/40004b45ecf38194bb98f74957bc80a7). Before work, read the Work Item for your task
(IDs like `WP-1.2`, `DASH-A7`) and its project page; owner edits there override older docs. Keep it in sync
as described in CLAUDE.md "Project Management (Notion)". If you cannot reach Notion, report that in your
result instead of guessing.

## Environment

```bash
conda activate ibkr-analytics   # Python 3.12 (Miniforge, arm64); fallback: the Anaconda 3.10 env, docs/guides/python_env.md
export PYTHONPATH=.             # required; run everything from the repo root
make test && make lint          # all tests under tests/; flake8 + black --check
```

## Review and pool CLI

```bash
python -m alpha_research.review run alpha_research/research/pool/<id>/manifest.yaml
python -m alpha_research.review report <run_id> --out <strategy_folder>
python -m alpha_research.review report-pro <run_id> --out <strategy_folder>
python -m alpha_research.pool list
python -m alpha_research.pool show <strategy_id>
python -m alpha_research.pool promote <strategy_id> --to paper --reason "..."
```

## Rules that are easy to get wrong

- Gates, kill thresholds and risk limits live only in
  `alpha_research/research/factory/factory_config.yaml`. They are owner-only: never edit
  them, and never restate their numbers in another file — point to the config instead.
- Promotion is a human decision. Strategy entrypoints return unshifted target weights (the
  review engine applies the execution shift); macro/FRED data is point-in-time by default.
- Public repo: never commit account data, credentials or compliance-list contents.
