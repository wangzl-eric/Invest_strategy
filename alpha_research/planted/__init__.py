"""UP-8 planted-signal harness: can our screen and review detect an edge of known size?

SIMULATED DATA ONLY. The harness simulates ETF price panels shaped like our universes
(fat tails, volatility clustering, cross-correlation fitted to lake moments before the
embargo cutoff), plants a known expected-return signal of chosen strength, and runs it
through the real quick screen, conditional gate and review in a sandbox. Its outputs are
never trials: ids start ``sim_`` and tickers ``SIM_``, the signal ledger, the trial ledger
and the strategy pool refuse them (``marker.py``), and nothing is written where the
research index looks.

Modules: ``market`` (fit + simulator), ``universes``, ``plant`` (signal + calibration),
``signals`` / ``runner`` (the planted signal as signal_fn and weights entrypoint),
``harness`` (sandboxed screen / condition / review / P&L check), ``study`` (the Monte
Carlo grid and summary). CLI: ``python -m alpha_research.planted``.
"""
