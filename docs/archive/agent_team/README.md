# Archived: persona agent team (retired 2026-10-23, WP-0.6)

EXECUTION_PLAN.md v2 retired the persona agent team and its agent-deck orchestration. The
files below are kept for history only; nothing in the repo loads them any more.

| Path | What it was |
|---|---|
| `claude_agents/` | Former `.claude/agents/*.md` — Claude subagents (Marco, Elena, Dev, PM, Data, Cerebro, kb-curator) |
| `knowledge_agents/` | Former `knowledge/agents/*.md` — playground team (Conductor, Tutor, Explorer, Cerebro, Dev) |
| `scripts/` | Former `scripts/{launch,cleanup,show,sync}_*` agent-deck launchers for both teams |
| `RESEARCH_TEAM_MODELS.md`, `PLAYGROUND_TEAM_MODELS.md` | Per-role model defaults and override points |

Paths inside these files refer to the pre-archive layout and are not maintained. Other docs
archived in the same work package sit one level up: `../PROJECT_DOCUMENTATION.md`,
`../BACKTEST_ENGINE_GUIDE.md` (Backtrader engine), `../data_backtest_report_pipeline.md`,
`../strategy_research_template.ipynb` (builder / walk-forward notebook template) and
`../AUTO_LEARNING_SETUP.md` (hooks removed in WP-0.0).

Current process: `CLAUDE.md`, `EXECUTION_PLAN.md` v2 §3.5 and
`docs/guides/strategy_pool_workflow.md`. Gates: `alpha_research/research/factory/factory_config.yaml`.
