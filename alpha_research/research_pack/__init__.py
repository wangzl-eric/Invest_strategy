"""Research pack (WP-2.8, decision DX14): one run, two synced views.

Every test leaves **stages** (the saved output of each pipeline step) under its run
directory. From them come a replayable **notebook** (it imports the production code,
re-runs the pipeline step by step and asserts each step equals its saved stage) and a
**report** (spec, pre-registration, verdict, charts). Both carry the run's fingerprint;
``python -m alpha_research.research_pack check`` proves they agree with each other and
with the ledger.

* :mod:`.stages`   — the stage store, content hashes, the fingerprint.
* :mod:`.capture`  — write a screen's stages; replay a screen with no ledger row.
* :mod:`.plots`    — the charts both views use.
* :mod:`.notebook` — generate, execute and save the notebook.
* :mod:`.report`   — ``report.md`` from the stages.
* :mod:`.check`    — fingerprint and ledger agreement.
"""

from alpha_research.research_pack.stages import (
    STAGES,
    StageMismatch,
    StageStore,
    content_hash,
)

__all__ = ["STAGES", "StageMismatch", "StageStore", "content_hash"]
