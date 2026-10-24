"""A8 Flex fetch hardening: one scheduled attempt, no retry loops.

No network: the Flex client and HTTP session are fakes. Synthetic data only.
"""
import asyncio
from contextlib import contextmanager
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import core.flex_fetch as ff
from core.config import FlexQueryDefinition, settings
from core.flex_query_client import FlexQueryClient, FlexQueryError
from core.models import Base, FlexFetchLog

pytestmark = pytest.mark.unit

# 08:30 HKT = 00:30 UTC (Hong Kong has no DST)
SLOT_TODAY = datetime(2026, 10, 23, 0, 30)
MORNING = datetime(2026, 10, 23, 1, 0)  # 09:00 HKT, after today's slot
QUERIES = [
    FlexQueryDefinition(id="111", name="A", type="activity"),
    FlexQueryDefinition(id="222", name="B", type="activity"),
]


def _run(coro):
    # A private loop: asyncio.run() would unset the global loop other tests use
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@pytest.fixture(autouse=True)
def schedule(monkeypatch):
    monkeypatch.setattr(settings.flex_query, "schedule_time_hkt", "08:30")
    monkeypatch.setattr(settings.flex_query, "scheduled_fetch_enabled", True)


@pytest.fixture
def db(monkeypatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)

    @contextmanager
    def _ctx():
        s = Session()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    monkeypatch.setattr("core.flex_fetch.get_db_context", _ctx)
    session = Session()
    yield session
    session.close()


def _log(db, started_at, status="success", trigger="manual", **kw):
    db.add(FlexFetchLog(trigger=trigger, started_at=started_at, status=status, **kw))
    db.commit()


class FakeClient:
    """fetch_statement returns a statement or raises, per query id."""

    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.calls = []

    async def fetch_statement(self, query_id, **_):
        self.calls.append(query_id)
        out = self.outcomes[query_id]
        if isinstance(out, Exception):
            raise out
        return out


def _statement(day=datetime(2026, 10, 22)):
    return SimpleNamespace(to_date=day, account_id="U0000000")


class TestSlots:
    def test_current_and_next_slot(self):
        assert ff.current_slot(MORNING) == SLOT_TODAY
        assert ff.next_slot(MORNING) == SLOT_TODAY + timedelta(days=1)
        # 07:00 HKT: before today's slot -> current is yesterday's
        early = datetime(2026, 10, 22, 23, 0)
        assert ff.current_slot(early) == SLOT_TODAY - timedelta(days=1)
        assert ff.next_slot(early) == SLOT_TODAY

    def test_failures_back_off_to_the_next_hkt_day(self):
        # Even at 07:00 HKT (before today's slot), back-off skips today's slot
        early = datetime(2026, 10, 22, 23, 0)
        assert ff.next_day_slot(early) == SLOT_TODAY + timedelta(days=1)

    def test_classify(self):
        assert ff.classify_error("1025", MORNING) == (
            "locked_out",
            SLOT_TODAY + timedelta(days=1),
        )
        assert ff.classify_error("1001", MORNING)[0] == "deferred"
        assert ff.classify_error("1018", MORNING)[0] == "deferred"
        assert ff.classify_error("1012", MORNING) == ("error", None)
        assert ff.classify_error(None, MORNING) == ("error", None)


class TestPolicy:
    def test_first_scheduled_attempt_allowed(self, db):
        assert ff.check_allowed(db, "scheduled", MORNING).allowed

    def test_one_scheduled_attempt_per_morning(self, db):
        _log(db, SLOT_TODAY, status="error", trigger="scheduled")
        decision = ff.check_allowed(db, "scheduled", MORNING)
        assert not decision.allowed
        assert decision.retry_after == SLOT_TODAY + timedelta(days=1)
        # yesterday's attempt does not count for today
        assert ff.check_allowed(db, "scheduled", MORNING + timedelta(days=1)).allowed

    def test_manual_success_this_morning_skips_scheduled(self, db):
        _log(db, SLOT_TODAY + timedelta(minutes=5))
        assert not ff.check_allowed(db, "scheduled", MORNING).allowed

    def test_lockout_blocks_scheduled_and_manual(self, db):
        blocked = SLOT_TODAY + timedelta(days=1)
        _log(
            db,
            MORNING - timedelta(hours=3),
            status="locked_out",
            error_code="1025",
            blocked_until=blocked,
        )
        assert not ff.check_allowed(db, "manual", MORNING).allowed
        # a day later the slot itself is allowed again
        assert ff.check_allowed(db, "scheduled", blocked).allowed

    def test_force_overrides_lockout(self, db):
        _log(
            db,
            MORNING - timedelta(hours=3),
            status="locked_out",
            blocked_until=MORNING + timedelta(days=1),
        )
        assert ff.check_allowed(db, "manual", MORNING, force=True).allowed

    def test_deferred_blocks_scheduled_not_manual(self, db):
        _log(
            db,
            MORNING - timedelta(hours=1),
            status="deferred",
            error_code="1018",
            blocked_until=MORNING + timedelta(days=1),
        )
        assert not ff.check_allowed(db, "scheduled", MORNING).allowed
        assert ff.check_allowed(db, "manual", MORNING).allowed

    def test_manual_min_gap(self, db):
        _log(db, MORNING - timedelta(minutes=3))
        decision = ff.check_allowed(db, "manual", MORNING)
        assert not decision.allowed
        assert decision.retry_after == MORNING + timedelta(minutes=7)
        assert ff.check_allowed(db, "manual", MORNING + timedelta(minutes=8)).allowed

    def test_running_fetch_blocks_but_stale_one_does_not(self, db):
        _log(db, MORNING - timedelta(minutes=1), status="running")
        assert not ff.check_allowed(db, "manual", MORNING, force=True).allowed
        later = MORNING + timedelta(minutes=30)
        assert ff.check_allowed(db, "manual", later).allowed


class TestRunFetch:
    def test_success_imports_and_logs(self, db):
        client = FakeClient(
            {"111": _statement(), "222": _statement(datetime(2026, 10, 21))}
        )
        imported = []

        def import_fn(result):
            imported.append(result)
            return {"reconciliation": {"status": "ok"}}

        run = _run(
            ff.run_fetch(
                "manual",
                import_fn=import_fn,
                queries=QUERIES,
                token="t",
                client=client,
                now=MORNING,
            )
        )
        assert run.status == "success"
        assert client.calls == ["111", "222"]
        assert len(imported) == 2
        row = db.query(FlexFetchLog).one()
        assert (row.status, row.trigger, row.queries) == (
            "success",
            "manual",
            "111,222",
        )
        assert row.statement_to_date == datetime(2026, 10, 22)
        assert row.reconciliation_status == "ok"
        assert row.finished_at is not None

    def test_lockout_stops_the_run(self, db):
        client = FakeClient(
            {"111": FlexQueryError("locked", "1025"), "222": _statement()}
        )
        run = _run(
            ff.run_fetch(
                "scheduled", queries=QUERIES, token="t", client=client, now=MORNING
            )
        )
        assert run.status == "locked_out"
        assert client.calls == ["111"]  # no second request after an IBKR error
        row = db.query(FlexFetchLog).one()
        assert row.error_code == "1025"
        assert row.blocked_until == SLOT_TODAY + timedelta(days=1)
        # nothing goes out again until the next day's slot
        again = _run(
            ff.run_fetch(
                "manual",
                queries=QUERIES,
                token="t",
                client=client,
                now=MORNING + timedelta(hours=2),
            )
        )
        assert again.status == "blocked"
        assert client.calls == ["111"]

    def test_1018_defers_to_next_day(self, db):
        client = FakeClient(
            {"111": FlexQueryError("too many", "1018"), "222": _statement()}
        )
        run = _run(
            ff.run_fetch(
                "scheduled", queries=QUERIES, token="t", client=client, now=MORNING
            )
        )
        assert run.status == "deferred"
        assert run.blocked_until == SLOT_TODAY + timedelta(days=1)

    def test_network_error_is_not_retried(self, db):
        client = FakeClient({"111": ConnectionError("down"), "222": _statement()})
        run = _run(
            ff.run_fetch(
                "manual", queries=QUERIES, token="t", client=client, now=MORNING
            )
        )
        assert run.status == "error"
        assert client.calls == ["111"]
        assert db.query(FlexFetchLog).one().blocked_until is None

    def test_import_failure_is_recorded(self, db):
        client = FakeClient({"111": _statement(), "222": _statement()})

        def import_fn(_):
            raise ValueError("bad")

        run = _run(
            ff.run_fetch(
                "manual",
                import_fn=import_fn,
                queries=QUERIES,
                token="t",
                client=client,
                now=MORNING,
            )
        )
        assert run.status == "error"
        assert "Import failed" in run.message
        assert client.calls == ["111"]

    def test_blocked_run_sends_and_logs_nothing(self, db):
        _log(db, MORNING - timedelta(minutes=2))
        client = FakeClient({"111": _statement(), "222": _statement()})
        run = _run(
            ff.run_fetch(
                "manual", queries=QUERIES, token="t", client=client, now=MORNING
            )
        )
        assert run.status == "blocked"
        assert not run.sent_request
        assert client.calls == []
        assert db.query(FlexFetchLog).count() == 1

    def test_not_configured(self, db):
        run = _run(ff.run_fetch("manual", queries=QUERIES, token=""))
        assert run.status == "not_configured"

    def test_concurrent_call_is_busy(self, db):
        async def both():
            started = asyncio.Event()

            class SlowClient(FakeClient):
                async def fetch_statement(self, query_id, **kw):
                    started.set()
                    await asyncio.sleep(0.05)
                    return await super().fetch_statement(query_id, **kw)

            client = SlowClient({"111": _statement()})
            first = asyncio.ensure_future(
                ff.run_fetch(
                    "manual", queries=QUERIES[:1], token="t", client=client, now=MORNING
                )
            )
            await started.wait()
            second = await ff.run_fetch(
                "manual", queries=QUERIES[:1], token="t", client=client, force=True
            )
            return await first, second

        # the module lock must belong to this loop
        ff._lock = asyncio.Lock()
        first, second = _run(both())
        assert first.status == "success"
        assert second.status == "busy"

    def test_fetch_status(self, db):
        _log(db, MORNING - timedelta(days=1), statement_to_date=datetime(2026, 10, 21))
        _log(
            db,
            MORNING - timedelta(hours=1),
            status="locked_out",
            error_code="1025",
            blocked_until=MORNING + timedelta(days=1),
        )
        status = ff.fetch_status(db, MORNING)
        assert status["last_attempt"]["status"] == "locked_out"
        assert status["last_success"]["statement_to_date"] == datetime(2026, 10, 21)
        assert status["blocked_until"] == MORNING + timedelta(days=1)
        assert status["next_scheduled_at"] == SLOT_TODAY + timedelta(days=1)
        assert status["manual_allowed"] is False


class FakeResponse:
    def __init__(self, text):
        self._text = text

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def raise_for_status(self):
        pass

    async def text(self):
        return self._text


class FakeSession:
    def __init__(self, bodies):
        self.bodies = list(bodies)
        self.calls = 0

    def get(self, url, params=None):
        self.calls += 1
        return FakeResponse(
            self.bodies.pop(0) if len(self.bodies) > 1 else self.bodies[0]
        )


def _status(status, code, msg="m"):
    return (
        f"<FlexStatementResponse timestamp='x'><Status>{status}</Status>"
        f"<ErrorCode>{code}</ErrorCode><ErrorMessage>{msg}</ErrorMessage>"
        "</FlexStatementResponse>"
    )


STATEMENT = (
    '<FlexQueryResponse queryName="S" type="AF"><FlexStatements count="1">'
    '<FlexStatement accountId="U0000000" fromDate="20261022" toDate="20261022" />'
    "</FlexStatements></FlexQueryResponse>"
)


class TestGetStatementPolling:
    @pytest.fixture(autouse=True)
    def no_wait(self, monkeypatch):
        monkeypatch.setattr(FlexQueryClient, "POLL_DELAY", 0)

    def _get(self, session):
        return _run(
            FlexQueryClient(token="t")._get_statement("ref", session, prefer_csv=False)
        )

    def test_polls_while_generating(self):
        session = FakeSession([_status("Warn", "1019"), STATEMENT])
        assert self._get(session) == STATEMENT
        assert session.calls == 2

    def test_polling_is_bounded(self):
        session = FakeSession([_status("Warn", "1019")])
        with pytest.raises(FlexQueryError) as exc:
            self._get(session)
        assert exc.value.error_code == "1019"
        assert session.calls == FlexQueryClient.POLL_ATTEMPTS
        # SendRequest + polls stay under IBKR's 10 requests a minute
        assert 1 + FlexQueryClient.POLL_ATTEMPTS <= 10

    @pytest.mark.parametrize(
        "status,code", [("Warn", "1018"), ("Fail", "1025"), ("Warn", "1001")]
    )
    def test_other_codes_raise_at_once(self, status, code):
        session = FakeSession([_status(status, code), STATEMENT])
        with pytest.raises(FlexQueryError) as exc:
            self._get(session)
        assert exc.value.error_code == code
        assert session.calls == 1

    @pytest.mark.parametrize("body", ["oops", "<html><body>error</body></html>"])
    def test_unrecognised_response_is_not_retried(self, body):
        session = FakeSession([body, STATEMENT])
        with pytest.raises(FlexQueryError):
            self._get(session)
        assert session.calls == 1


class TestApiAndScheduler:
    @pytest.fixture
    def configured(self, monkeypatch):
        monkeypatch.setattr(settings.flex_query, "token", "t")
        monkeypatch.setattr(
            settings.flex_query,
            "queries",
            [{"id": "111", "name": "A", "type": "activity"}],
        )

    def test_fetch_all_reports_429_during_lockout(self, db, configured):
        from dashboard.backend.api.routes import fetch_all_flex_query_reports

        _log(
            db,
            datetime.utcnow() - timedelta(minutes=30),
            status="locked_out",
            error_code="1025",
            blocked_until=datetime.utcnow() + timedelta(hours=12),
        )
        ff._lock = asyncio.Lock()
        with pytest.raises(HTTPException) as exc:
            _run(fetch_all_flex_query_reports(auto_import=True, force=False))
        assert exc.value.status_code == 429
        assert "1025" in exc.value.detail

    def test_status_endpoint(self, db):
        from dashboard.backend.api.data_health_routes import get_flex_fetch_status

        _log(
            db, datetime(2026, 10, 22, 0, 31), statement_to_date=datetime(2026, 10, 21)
        )
        out = _run(get_flex_fetch_status(current_user=None, db=db))
        assert out["last_attempt"]["started_at"] == "2026-10-22T00:31:00Z"
        assert out["last_attempt"]["started_at_hkt"] == "2026-10-22 08:31 HKT"
        assert out["last_attempt"]["statement_to_date"] == "2026-10-21"
        assert out["next_scheduled_at"].endswith("Z")
        assert out["next_scheduled_hkt"].endswith("08:30 HKT")

    def test_scheduler_respects_settings(self, monkeypatch):
        from dashboard.backend import flex_scheduler

        monkeypatch.setattr(settings.flex_query, "scheduled_fetch_enabled", False)
        assert flex_scheduler.start_flex_scheduler() is False
        monkeypatch.setattr(settings.flex_query, "scheduled_fetch_enabled", True)
        monkeypatch.setattr(settings.flex_query, "token", "")
        assert flex_scheduler.start_flex_scheduler() is False

    def test_scheduled_job_uses_the_policy(self, monkeypatch):
        from dashboard.backend import flex_scheduler

        seen = {}

        async def fake_run_fetch(trigger, **kw):
            seen["trigger"] = trigger
            seen["import_fn"] = kw.get("import_fn")
            return ff.FetchRun("blocked", "already ran")

        monkeypatch.setattr(flex_scheduler, "run_fetch", fake_run_fetch)
        _run(flex_scheduler.scheduled_flex_fetch())
        assert seen["trigger"] == "scheduled"
        assert seen["import_fn"] is flex_scheduler.import_flex_query_result


def test_header_badge_text():
    from dashboard.frontend.components.data_health import (
        build_data_health_layout,
        flex_fetch_badge_text,
    )

    ok = {
        "last_attempt": {"status": "success", "started_at_hkt": "2026-10-23 08:30 HKT"},
        "next_scheduled_hkt": "2026-10-24 08:30 HKT",
        "scheduled_enabled": True,
        "manual_allowed": True,
    }
    assert (
        flex_fetch_badge_text(ok)
        == "Flex ✓ 2026-10-23 08:30 HKT · next 2026-10-24 08:30 HKT"
    )
    locked = {
        "last_attempt": {
            "status": "locked_out",
            "error_code": "1025",
            "started_at_hkt": "2026-10-23 08:30 HKT",
        },
        "blocked_until": "2026-10-24T00:30:00Z",
        "manual_allowed": False,
        "scheduled_enabled": False,
    }
    assert (
        flex_fetch_badge_text(locked)
        == "Flex ✗ locked out 1025 2026-10-23 08:30 HKT · blocked"
    )
    assert flex_fetch_badge_text({}) == ""
    assert "LOCKED OUT" in str(
        build_data_health_layout({}, {**locked, "manual_reason": "x"})
    )
