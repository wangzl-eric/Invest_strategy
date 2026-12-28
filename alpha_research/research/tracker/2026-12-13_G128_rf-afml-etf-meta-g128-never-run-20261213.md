---
section: Next Steps
---

### 2026-12-13 — RF-TEAM G128 patch: a spec that was never run no longer fails `research_pack check --all` (researcher afml-etf-meta)
- Why: a spec is committed before its pre-check (DX29), so three specs without a trial (`auction_cycle_ts_idea074`, `macro_announcement_ts_idea075`,
  `macro_announcement_ts_idea075_set3`) failed the check for want of stages, and audit check 5 with it. The research lead decided this patch on 2026-12-13.
- The rule: `--all` skips a signal or condition spec, by name, only when every trace of a run is absent: no pack file beside it, no run or dry-run folder and no
  ledger row under its id (whatever version of the spec), in a ledger that can be read and is not empty. Otherwise it is checked and a missing pack fails.
  Named on the command line, a spec is always checked.
- Proof on the real files: the three specs move from FAIL to SKIP and no other line changes. With the run folders hidden, the ledger empty, or both, the check
  has 0 OK and all 29 recorded tests fail; none is skipped.
- `alpha_research/audit/` is not touched, but audit check 5 counts what this command prints.
- Files: `alpha_research/research_pack/__main__.py`, `tests/unit/test_research_pack.py`, `docs/guides/research_pack.md`
- Status: PR open; merge is the lead's

dropped header line (its entry is kept): # 2026-12-13: RF-TEAM G128 patch (researcher afml-etf-meta) — `research_pack check --all` names and skips a spec that wa
