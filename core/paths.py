"""Repository and shared-state paths.

Git worktrees are full checkouts without the gitignored state that lives in the
main checkout (``ibkr_analytics.db``, ``data_lake/``, ``data/backtest_runs/``,
``.env``). Resolving that state relative to the CWD or the worktree silently
gives each worktree its own empty DB — the trial ledger and pool then fragment.

``shared_root()`` returns the **main checkout** (the parent of the git common
dir) so every worktree reads and writes the same ledger, pool, lake and run
bundles. Override with the ``IBKR_SHARED_ROOT`` environment variable.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

SHARED_ROOT_ENV = "IBKR_SHARED_ROOT"


def repo_root() -> Path:
    """Root of the checkout this file lives in (a worktree or the main checkout)."""
    return Path(__file__).resolve().parents[1]


def _main_checkout(root: Path) -> Path:
    """Main checkout for ``root``: itself, or the parent of the git common dir.

    In a linked worktree ``.git`` is a file ``gitdir: <main>/.git/worktrees/<name>``;
    that directory's ``commondir`` file points at ``<main>/.git``.
    """
    dot_git = root / ".git"
    if not dot_git.is_file():
        return root
    try:
        line = dot_git.read_text().strip()
    except OSError:
        return root
    if not line.startswith("gitdir:"):
        return root
    gitdir = Path(line.split(":", 1)[1].strip())
    if not gitdir.is_absolute():
        gitdir = (root / gitdir).resolve()
    common = gitdir
    commondir_file = gitdir / "commondir"
    if commondir_file.is_file():
        common = (gitdir / commondir_file.read_text().strip()).resolve()
    return common.parent if common.name == ".git" else root


@lru_cache(maxsize=None)
def shared_root() -> Path:
    """Root holding shared, gitignored state (DB, lake, run bundles, .env)."""
    override = os.getenv(SHARED_ROOT_ENV)
    if override:
        return Path(override).expanduser().resolve()
    return _main_checkout(repo_root())


def shared_path(*parts: str) -> Path:
    """Path under :func:`shared_root`."""
    return shared_root().joinpath(*parts)


__all__ = ["SHARED_ROOT_ENV", "repo_root", "shared_root", "shared_path"]
