# Zelin Investment Research
<!-- 2026-06-12: Added pointer to RESEARCH_PHILOSOPHY.md -->
<!-- 2026-10-23: WP-0.6 — agent-team workflow and gate table removed; pointers to v2 plan + factory_config.yaml -->

> **Start here:** [`RESEARCH_PHILOSOPHY.md`](./RESEARCH_PHILOSOPHY.md) (philosophy, rigor battery,
> lessons from rejected strategies), read with [`EXECUTION_PLAN.md`](../../EXECUTION_PLAN.md) v2
> (§3.5 research flow, decisions). Workflow mechanics:
> [`docs/guides/strategy_pool_workflow.md`](../../docs/guides/strategy_pool_workflow.md).
> History: one entry file per PR under [`tracker/`](./tracker/), and [`STRATEGY_TRACKER.md`](./STRATEGY_TRACKER.md),
> frozen on 2026-12-21 (G220). One chronological view: `make tracker`
> ([guide](../../docs/guides/research_tracker.md)).

## Research flow

Idea card (`knowledge/reports/IDEAS.md`) → quick screen → proposal + adversarial review →
formal review (`python -m alpha_research.review run <manifest>`) → final run → owner promotion
(`python -m alpha_research.pool promote ...`). The review renders verdicts; only the owner promotes.

The persona agent team (Marco, Elena, Dev, PM, Cerebro) and its agent-deck orchestration were
retired in WP-0.6; their definitions are archived under
[`docs/archive/agent_team/`](../../docs/archive/agent_team/).

## Gates

Every promotion gate, kill threshold and risk limit lives in
[`factory/factory_config.yaml`](./factory/factory_config.yaml) — the one gate table. Owner-only;
manifests may tighten gates, never loosen them. Do not restate the numbers elsewhere.

## Directory structure

```
alpha_research/research/
  README.md                     # This file
  RESEARCH_PHILOSOPHY.md        # Methodology and lessons
  STRATEGY_TRACKER.md           # Research history to 2026-12-21, frozen (G220; hash pinned)
  tracker/                      # Research history since: one entry file per PR (<date>_<item>_<branch>.md)
  external_ideas.md             # Academic papers, Kaggle insights
  pm_review.md                  # Legacy PM verdicts
  factory/
    factory_config.yaml         # Gates, kill thresholds, WIP and risk limits
    hypothesis_queue.yaml       # Queue of hypotheses awaiting a quick screen
  pool/<strategy_id>/manifest.yaml   # Git-versioned strategy manifests (pool registration unit)
  strategies/{name}_{date}_{verdict}/  # Per-strategy proposals, notebooks and reviews
  graveyard/                    # Retired / killed strategies and why
  framework_audit/              # Historical framework audits
  market_intelligence_reports/  # Dated market notes
```

## Capital policy

Capital ramp, drawdown tiers and per-strategy risk caps are `risk_limits` in
[`factory/factory_config.yaml`](./factory/factory_config.yaml); promotion from paper to live is
gated by `gates.paper_to_live` there.
