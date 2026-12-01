"""Screen diagnostics that are never trials (UP-23, owner decision DX43).

* :mod:`placebo` — real gate IC vs a placebo that keeps the score's structure.
* :mod:`family` — the family's effective number of tests and the RAS bound.
* :mod:`shifted` — the screen's test on five shifted sub-windows.
* :mod:`run` — runs all three on a saved screen and records them in
  ``signal_diagnostics`` (``python -m alpha_research.signals diagnose``).
* :mod:`clock_rerun` — a recorded PASS at a later research clock (owner decision DX52):
  one ``signal_diagnostics`` row, the recorded verdict and p-value unchanged
  (``python -m alpha_research.signals clock-rerun``).
"""

from alpha_research.signals.diagnostics.run import (
    diagnose_screen_run,
    render_diagnostics,
)

# ``clock_rerun`` is imported from its module, never re-exported here: a function of the
# same name on the package would hide the module.
__all__ = ["diagnose_screen_run", "render_diagnostics"]
