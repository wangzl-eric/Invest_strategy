"""IDEA-070 (G274) dry run of the spec's scores: dates, shapes, funds per day, share of days on, turnover.

No label, return, IC or curve is built here. `python <this file>` from the repo root.
"""

from pathlib import Path

from alpha_research.signals.bundle import bundle_for
from alpha_research.signals.evaluate import held, positions, turnover_stats
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.screen import embargo_cutoff
from alpha_research.signals.spec import load_signal_manifest

m = load_signal_manifest(Path(__file__).with_name("signal.yaml"))
bundle = bundle_for(m, research_clock=embargo_cutoff())
scores = compute_scores(m, bundle)
start = m.params["first_score"]
s = scores.loc[start:]
n = s.notna().sum(axis=1)
on = n > 0
book = held(positions(scores, m.scope, m.kind), m.rebalance_days).loc[start:]
in_book = book.abs().sum(axis=1) > 0


def turnover(x):
    t = turnover_stats(x, m.scope, m.kind, m.rebalance_days)
    return f"{t['annual_turnover']:.1f}"


print("spec", m.spec_hash())
print("frame", scores.shape, scores.index[0].date(), "to", scores.index[-1].date())
print("first and last scored day", s[on].index[0].date(), s[on].index[-1].date())
print(
    "| period | sessions | days on | share on | 5-day book invested | funds per day on: min / median / max |"
)
print("|---|--:|--:|--:|--:|---|")
for label, a, b in (
    ("2001-02 to 2021", start, "2021-12-31"),
    ("2022 to 2025-09", "2022-01-01", "2025-09-30"),
    ("all", start, "2025-09-30"),
):
    k = n.loc[a:b]
    live = k[k > 0]
    print(
        f"| {label} | {len(k)} | {len(live)} | {len(live) / len(k):.1%} | {in_book.loc[a:b].mean():.1%} "
        f"| {int(live.min())} / {int(live.median())} / {int(live.max())} |"
    )
print(
    "annual turnover, unit-gross long-short book at 5 sessions, from first_score:",
    turnover(s),
)
print("annual turnover as the screen computes it (all loaded rows):", turnover(scores))
