"""Shared-root resolution: every git worktree shares the main checkout's state."""

from pathlib import Path

import pytest

from core import paths


@pytest.fixture(autouse=True)
def _clear_cache(monkeypatch):
    monkeypatch.delenv(paths.SHARED_ROOT_ENV, raising=False)
    paths.shared_root.cache_clear()
    yield
    paths.shared_root.cache_clear()


def test_main_checkout_is_its_own_root(tmp_path):
    (tmp_path / ".git").mkdir()
    assert paths._main_checkout(tmp_path) == tmp_path


def test_worktree_resolves_to_main_checkout(tmp_path):
    main = tmp_path / "main"
    gitdir = main / ".git" / "worktrees" / "wt"
    gitdir.mkdir(parents=True)
    (gitdir / "commondir").write_text("../..\n")
    wt = tmp_path / "wt"
    wt.mkdir()
    (wt / ".git").write_text(f"gitdir: {gitdir}\n")
    assert paths._main_checkout(wt) == main.resolve()


def test_relative_gitdir_is_resolved(tmp_path):
    main = tmp_path / "main"
    gitdir = main / ".git" / "worktrees" / "wt"
    gitdir.mkdir(parents=True)
    (gitdir / "commondir").write_text("../..")
    wt = main / ".claude" / "worktrees" / "wt"
    wt.mkdir(parents=True)
    (wt / ".git").write_text("gitdir: ../../../.git/worktrees/wt")
    assert paths._main_checkout(wt) == main.resolve()


def test_no_git_falls_back_to_root(tmp_path):
    assert paths._main_checkout(tmp_path) == tmp_path


def test_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv(paths.SHARED_ROOT_ENV, str(tmp_path))
    assert paths.shared_root() == tmp_path.resolve()
    assert paths.shared_path("x.db") == tmp_path.resolve() / "x.db"


def test_this_checkout_shares_the_main_db():
    from core.config import settings

    assert (
        settings.database.url == f"sqlite:///{paths.shared_path('ibkr_analytics.db')}"
    )
    assert Path(settings.database.url.removeprefix("sqlite:///")).is_absolute()
