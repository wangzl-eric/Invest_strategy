"""Shared ML-backtest deliverable builder (G51; owner decisions DX69, DX79, DX85).

One builder turns a folder of saved outputs (schema ``ml_deliverable/1``) into the owner-facing page:

* kind ``pack`` — the DX69 backtest deliverable: stacked chart, statistics, key-event case studies;
* kind ``ml``   — the DX79 ML results page: model quality out of sample, the model-to-position derivation, the
  interactive stacked chart per underlying, then the DX69 statistics and case studies.

    python -m alpha_research.backtests.reporting.ml_deliverable validate <deliverable folder>
    python -m alpha_research.backtests.reporting.ml_deliverable build <deliverable folder> [--out PAGE]

Large inputs may stay out of git (G51b): a run's ``inputs_dir`` names a folder under the git-ignored
``data/ml_deliverables/``, and ``build`` writes ``inputs_manifest.json`` (file, rows, sha256) beside the page.

The page's curves are packed (G51c, :mod:`.pack`): each value rounded to a step the page states, coded as whole steps,
gzipped and written as base-85 text; one underlying is inflated when it is selected. At G55's size (104 ETFs, two
labels, five books, every model output at weekly points) the page is about 6,900 KB against the 10,000 KB cap.

In the per-underlying view each model output reads on the axis of its scale (G51d): probabilities and the bet size
0 to 1, direction -1/0/+1, annual volatility in %, each sub-panel with its intuition line. ``daily.csv.gz`` is
written with no gzip time (``schema.GZIP``), so a folder rebuilt from the same data keeps its input hash.

Every page says where its numbers come from (G51e): ``deliverable.json`` ``data_source`` is ``real`` (the page cites
rows of the study's look log in ``look``; a navy banner names them, their commits and data cutoffs) or ``synthetic``
(title, a red banner and a watermark on every chart say 【假数据·不是研究结果】). Every section, table and chart is
labelled 真实运行 (``real``) or 模拟对照（尺子，不是结果） (``control``, drawn gray); a study declares the basis of its
own tables in the spec. :func:`.page.check_page` reads the marks back for ``validate`` and the lead's check. G49's
and G50's pages of 2026-12-04 and G50's two tear sheets, made before the builder, are not rebuilt:
:func:`.legacy.mark` adds the real-run mark to them as whole new lines (``mark-old``), and the lead's check accepts it
for those four files only.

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
