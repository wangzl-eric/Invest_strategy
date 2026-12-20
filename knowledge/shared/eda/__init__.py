"""EDA step before the quick screen (UP-21, owner decision DX42).

Design: ``docs/plans/2026-11-19_eda_step_design.md``. Modules:

- :mod:`~knowledge.shared.eda.data` — lake-only loaders, cut at the exploratory cutoff, and
  the train end a P7 look stops at (DX52);
- :mod:`~knowledge.shared.eda.blank_rows` — finds scripts that put a several-series FRED
  frame on trading days with blanks left in it (G129);
- :mod:`~knowledge.shared.eda.panels` — standard panels P1–P6 and P8 (descriptive, free);
- :mod:`~knowledge.shared.eda.predictive` — P7, the counted predictive look (signal ledger,
  training period only);
- :mod:`~knowledge.shared.eda.checks` — ``@eda_check`` for a card's own analyses;
- :mod:`~knowledge.shared.eda.report` — the implication table of ``eda.md``;
- :mod:`~knowledge.shared.eda.events` — the owner's event list;
- :mod:`~knowledge.shared.eda.gate` — spec-check item 7 ``eda``;
- :mod:`~knowledge.shared.eda.scaffold` — a new EDA folder.

CLI: ``python -m knowledge.shared.eda --help``.
"""
