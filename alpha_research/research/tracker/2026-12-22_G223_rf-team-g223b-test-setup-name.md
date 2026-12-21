### 2026-12-22 — G223: pytest 3.10 ran the home agent test's setup helper; renamed (research lead)
- The Python 3.10 suite on main went red after #405 (issue #413): `TestResearchHomeAgent.setup(home, checkout, ...)` is a
  helper, but pytest 7.4 on 3.10 calls a method named `setup` as nose-style setup, so all six tests errored. pytest 9 on
  3.12 no longer does, so the PR's 3.12 shards passed. Renamed it `run_setup`; the file passes on both (56 tests each).
- Files: tests/unit/test_earnings_watch.py
- Status: COMPLETE
