### 2026-12-22 — G243: two data sign-offs and the merge train of PRs 417, 420, 422 and 423 (research lead)
- Owner, by voice at about 09:53 SGT, signed off (WARN) the daily consensus snapshot `yfinance/estimates/earnings_watch/1d` and the 8 OECD monthly series of G160 (DE, GB, JP). Their words are in the ledger rows. `SIGNOFF_LIMITS.yaml`: SL-008 no longer excludes the 8 series, SL-011 added for the snapshot. CLAUDE.md still says "Not signed off" for the snapshot; it is left for the owner.
- The scheduled jobs' spool events up to 2026-12-22 folded into the data ledger.
- PRs 420 (G238), 422 (G240, IDEA-110 closed) and 423 (G241, design only) are merged into the branch of PR 417, so that one CI run covers all four. The owner's words cover 417 ("合并并安装") and 420 ("合并 420").
- `2026-12-22_g234_card_audit.md`: IDEA-058's t corrected to 1.91 (right lag), and the owner's answer on the 13 cards recorded.
- Files: docs/data/ledger.jsonl, docs/data/DATA_TRACKER.md, docs/guides/earnings_watch.md, knowledge/studies/SIGNOFF_LIMITS.yaml, tests/unit/test_signoff_limits.py, the audit file, notebooks regenerated, this entry.
- Status: COMPLETE
