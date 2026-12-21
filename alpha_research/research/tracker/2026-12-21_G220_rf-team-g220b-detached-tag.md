### 2026-12-21 — G220: migrate-branch and new refuse a detached HEAD without --tag (researcher session rf-team-g160-bond-state)
- The lead's follow-up after #398 merged: in a detached checkout git names the branch `HEAD`, so both commands named the file `..._head.md` (it happened on #388; the lead renamed it in 1d718031). Two detached runs on the same day and item would also pick the same name.
- Now both refuse with "no branch name (detached HEAD): pass --tag <the PR's branch name>"; `--tag` keeps only its last segment, so `claude/rf-team-g7-work` gives `rf-team-g7-work`.
- Files: `alpha_research/research_tracker/{migrate,__main__}.py`, `tests/unit/test_research_tracker.py` (two tests), `docs/guides/research_tracker.md`, this file.
- Status: COMPLETE (PR open; no merge by the researcher)
