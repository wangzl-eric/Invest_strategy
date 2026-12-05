"""Shared ML-backtest deliverable builder (G51; owner decisions DX69, DX79, DX85).

One builder turns a folder of saved outputs (schema ``ml_deliverable/1``) into the owner-facing page:

* kind ``pack`` — the DX69 backtest deliverable: stacked chart, statistics, key-event case studies;
* kind ``ml``   — the DX79 ML results page: model quality out of sample, the model-to-position derivation, the
  interactive stacked chart per underlying, then the DX69 statistics and case studies.

    python -m alpha_research.backtests.reporting.ml_deliverable validate <deliverable folder>
    python -m alpha_research.backtests.reporting.ml_deliverable build <deliverable folder> [--out PAGE]

Large inputs may stay out of git (G51b): a run's ``inputs_dir`` names a folder under the git-ignored
``data/ml_deliverables/``, and ``build`` writes ``inputs_manifest.json`` (file, rows, sha256) beside the page.

Schema and rules: ``docs/guides/ml_deliverable_builder.md``.
"""

from .intuition import IntuitionError
from .page import MAX_KB, BuildError, Built, build
from .schema import SCHEMA, Deliverable, Run, SchemaError, load_deliverable, load_run
from .stats import matched_book

__all__ = [
    "MAX_KB",
    "SCHEMA",
    "BuildError",
    "Built",
    "Deliverable",
    "IntuitionError",
    "Run",
    "SchemaError",
    "build",
    "load_deliverable",
    "load_run",
    "matched_book",
]
