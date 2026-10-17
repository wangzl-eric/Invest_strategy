"""Flex history backfill: date windows, fd/td params, stop-on-error and resume.

No network and no real statements: the Flex client is a fake (the repo is public).
"""
import importlib.util
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.flex_query_client import FlexQueryError, _date_range_params

pytestmark = pytest.mark.unit

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "backfill_flex_history.py"
_spec = importlib.util.spec_from_file_location("backfill_flex_history", _SCRIPT)
backfill = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(backfill)

XML = '<FlexQueryResponse queryName="Synthetic" type="AF"></FlexQueryResponse>'


class TestDateRangeParams:
    def test_no_override(self):
        assert _date_range_params(None, None) == {}

    def test_formats_yyyymmdd(self):
        assert _date_range_params(date(2025, 1, 1), date(2025, 12, 31)) == {
            "fd": "20250101",
            "td": "20251231",
        }

    def test_both_required(self):
        with pytest.raises(ValueError):
            _date_range_params(date(2025, 1, 1), None)

    def test_reversed_range_rejected(self):
        with pytest.raises(ValueError):
            _date_range_params(date(2025, 2, 1), date(2025, 1, 1))

    def test_366_days_rejected(self):
        # 2024 is a leap year: Jan 1..Dec 31 is 366 days inclusive
        with pytest.raises(ValueError):
            _date_range_params(date(2024, 1, 1), date(2024, 12, 31))


class TestChunkWindows:
    def test_windows_cover_range_without_gaps_or_overlap(self):
        windows = backfill.chunk_windows(date(2024, 1, 1), date(2026, 10, 16))
        assert windows[0][0] == date(2024, 1, 1)
        assert windows[-1][1] == date(2026, 10, 16)
        for (_, prev_end), (next_start, _) in zip(windows, windows[1:]):
            assert (next_start - prev_end).days == 1
        for start, end in windows:
            assert _date_range_params(
                start, end
            )  # every window passes IBKR's 365-day cap

    def test_single_day(self):
        assert backfill.chunk_windows(date(2025, 3, 3), date(2025, 3, 3)) == [
            (date(2025, 3, 3), date(2025, 3, 3))
        ]

    def test_start_after_end_rejected(self):
        with pytest.raises(ValueError):
            backfill.chunk_windows(date(2025, 3, 4), date(2025, 3, 3))


class FakeClient:
    """Records each fetch; raises FlexQueryError on the call indexes in ``fail_on``."""

    def __init__(self, fail_on=()):
        self.calls = []
        self.fail_on = set(fail_on)

    async def fetch_statement(self, query_id, **kwargs):
        self.calls.append((kwargs["from_date"], kwargs["to_date"]))
        if len(self.calls) - 1 in self.fail_on:
            raise FlexQueryError("Too many failed attempts.", "1025")
        return SimpleNamespace(raw_xml=XML)


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Point the script at tmp_path and a fake client; skip DB import."""
    monkeypatch.setattr(backfill, "BACKFILL_DIR", tmp_path)
    monkeypatch.setattr(backfill.time, "sleep", lambda s: None)
    from core.config import settings

    monkeypatch.setattr(settings.flex_query, "token", "synthetic-token")
    client = FakeClient()
    import core.flex_query_client as fqc

    monkeypatch.setattr(fqc, "FlexQueryClient", lambda token: client)
    return SimpleNamespace(dir=tmp_path, client=client)


def _args(**overrides):
    base = dict(
        query_id="999",
        start=date(2024, 1, 1),
        end=date(2025, 6, 30),
        pause=0.0,
        dry_run=False,
        import_only=False,
        no_import=True,
        refetch=False,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


class TestRun:
    def test_fetches_each_window_once_and_saves_xml(self, env):
        assert backfill.run(_args()) == 0
        assert env.client.calls == backfill.chunk_windows(
            date(2024, 1, 1), date(2025, 6, 30)
        )
        saved = sorted(p.name for p in (env.dir / "999").iterdir())
        assert saved == ["20240101_20241230.xml", "20241231_20250630.xml"]

    def test_saved_windows_are_not_refetched(self, env):
        backfill.run(_args())
        env.client.calls.clear()
        assert backfill.run(_args()) == 0
        assert env.client.calls == []

    def test_flex_error_stops_without_retry_and_keeps_earlier_windows(self, env):
        env.client.fail_on = {1}
        assert backfill.run(_args()) == 1
        assert len(env.client.calls) == 2  # second window failed once, never retried
        saved = [p.name for p in (env.dir / "999").iterdir()]
        assert saved == ["20240101_20241230.xml"]
        # resume: only the missing window is fetched
        env.client.fail_on = set()
        env.client.calls.clear()
        assert backfill.run(_args()) == 0
        assert env.client.calls == [(date(2024, 12, 31), date(2025, 6, 30))]

    def test_dry_run_makes_no_calls(self, env):
        assert backfill.run(_args(dry_run=True)) == 0
        assert env.client.calls == []
        assert not (env.dir / "999").exists()
