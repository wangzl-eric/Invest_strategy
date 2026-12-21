# Research tracker entries (G220, DX172)

One file per PR: `<YYYY-MM-DD>_<ITEM>_<branch>.md`, holding that PR's dated entries in the old format. The history up to
2026-12-21 is the frozen `../STRATEGY_TRACKER.md`. A PR edits only its own file here, so no two PRs conflict on the
tracker.

```bash
python -m alpha_research.research_tracker new G220 --session bond-state --title "what this PR does"   # start the file
make tracker                                       # one chronological view -> data/research_tracker/ (not committed)
python -m alpha_research.research_tracker check    # pre-commit, the unit suite and audit check 7 run it
```

Guide: [`docs/guides/research_tracker.md`](../../../docs/guides/research_tracker.md).
