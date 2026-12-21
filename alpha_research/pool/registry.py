"""Strategy pool registry: lifecycle state machine over StrategyPoolEntry.

Lifecycle: ``candidate -> paper -> live``; ``retired`` is reachable from any
state. Transitions are validated and audited in ``state_history_json``.

The registry takes an optional SQLAlchemy session (tests inject the
in-memory ``test_db`` fixture); without one it opens sessions against the
configured application database (``core.database``).

Usage::

    from alpha_research.pool.registry import PoolRegistry

    pool = PoolRegistry()
    pool.register(manifest, manifest_path="alpha_research/research/pool/x/manifest.yaml")
    pool.attach_run("sector_rotation_v1", run_id="ab12cd34", verdict="REVISE")
    pool.set_state("sector_rotation_v1", "paper", reason="passed rigor gates")
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional

import pandas as pd
from sqlalchemy.orm import Session

from core.models import StrategyPoolEntry

logger = logging.getLogger(__name__)

LIFECYCLE_STATES = ("candidate", "paper", "live", "retired")

# state -> allowed next states
_ALLOWED_TRANSITIONS: Dict[str, tuple] = {
    "candidate": ("paper", "retired"),
    "paper": ("live", "candidate", "retired"),  # can demote paper -> candidate
    "live": ("paper", "retired"),  # can demote live -> paper
    "retired": (),  # terminal
}


def _universe_of(entry: StrategyPoolEntry) -> Any:
    """The universe version the entry's manifest declares (G184).

    An unreadable manifest reads as version 1 here; ``_assert_tradable`` then refuses it.
    """
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.factory.config import load_factory_config
    from core.universe import UNIVERSE_RULES_V1

    try:
        version = load_manifest(entry.manifest_path).universe_rules
    except Exception:  # noqa: BLE001 — refused with its reason a few lines later
        return UNIVERSE_RULES_V1
    return load_factory_config().universe_rules(version)


def _assert_tradable(entry: StrategyPoolEntry, registry: Optional[Any]) -> None:
    """Fail-closed tradability precondition for paper/live (EXECUTION_PLAN v2 WP-0.1)."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from core.universe import TradableRegistry

    registry = registry or TradableRegistry.load(rules=_universe_of(entry))
    if not registry.available and registry.rules.version > 1:
        raise TransitionError("the committed core pool file is missing: cannot verify")
    if not registry.available:
        raise TransitionError(
            "local tradable list missing (config/local/tradable_instruments.yaml) — "
            "build it with scripts/build_tradable_registry.py before promoting"
        )
    try:
        manifest = load_manifest(entry.manifest_path)
    except Exception as exc:  # missing/invalid manifest -> cannot verify -> refuse
        raise TransitionError(
            f"cannot verify tradability: manifest unreadable ({exc})"
        ) from exc
    if manifest.research_only or manifest.futures_roots:  # UP-6, DX40: fail closed
        raise TransitionError(
            f"'{entry.strategy_id}' is a research-only book (research_only / "
            "futures_roots in its manifest): it stays at candidate until Phase 6"
        )
    check = registry.check(manifest.trade_universe)
    if not check.passed:
        raise TransitionError(
            f"'{entry.strategy_id}' trades non-tradable instruments: {check.not_tradable}"
        )
    from core.universe import HOLD_RULE_IN_ENGINE

    if check.hold_restricted and not HOLD_RULE_IN_ENGINE:
        raise TransitionError(
            f"'{entry.strategy_id}' trades {len(check.hold_restricted)} ETF(s) with the DX38 "
            "minimum hold, which the engine does not enforce yet — its replay may sell inside "
            "the hold"
        )


class TransitionError(ValueError):
    """Raised on an illegal lifecycle transition."""


class PoolRegistry:
    """CRUD + lifecycle management for the strategy pool."""

    def __init__(self, session: Optional[Session] = None):
        self._session = session

    # ------------------------------------------------------------------
    # Session plumbing
    # ------------------------------------------------------------------

    def _get_session(self) -> tuple[Session, bool]:
        """Return (session, owns_session)."""
        if self._session is not None:
            return self._session, False
        from core.database import SessionLocal, init_db

        init_db()
        return SessionLocal(), True

    def _run(self, fn):
        session, owns = self._get_session()
        try:
            result = fn(session)
            session.commit()
            return result
        except Exception:
            session.rollback()
            raise
        finally:
            if owns:
                session.close()

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(
        self,
        manifest: "Any",
        *,
        manifest_path: str,
        reason: str = "initial registration",
    ) -> Dict[str, Any]:
        """Register (or refresh) a strategy from its manifest.

        Re-registering an existing strategy updates name/track/manifest_path
        but never resets its lifecycle state.
        """
        from alpha_research.planted.marker import refuse_simulated

        refuse_simulated(
            "the strategy pool",
            manifest.strategy_id,
            *(getattr(manifest, "universe", None) or []),
        )

        def _op(session: Session) -> Dict[str, Any]:
            entry = (
                session.query(StrategyPoolEntry)
                .filter_by(strategy_id=manifest.strategy_id)
                .one_or_none()
            )
            if entry is None:
                entry = StrategyPoolEntry(
                    strategy_id=manifest.strategy_id,
                    name=manifest.name,
                    track=manifest.track.value
                    if hasattr(manifest.track, "value")
                    else str(manifest.track),
                    state="candidate",
                    manifest_path=manifest_path,
                    state_history_json=json.dumps(
                        [_history_event("candidate", reason)]
                    ),
                )
                session.add(entry)
                logger.info(
                    "Registered strategy '%s' as candidate", manifest.strategy_id
                )
            else:
                entry.name = manifest.name
                entry.track = (
                    manifest.track.value
                    if hasattr(manifest.track, "value")
                    else str(manifest.track)
                )
                entry.manifest_path = manifest_path
                logger.info("Refreshed registration for '%s'", manifest.strategy_id)
            session.flush()
            return _to_dict(entry)

        return self._run(_op)

    def attach_run(
        self, strategy_id: str, *, run_id: str, verdict: str = ""
    ) -> Dict[str, Any]:
        """Record the latest review run for a strategy."""

        def _op(session: Session) -> Dict[str, Any]:
            entry = self._get_entry(session, strategy_id)
            entry.latest_run_id = run_id
            entry.latest_verdict = verdict
            session.flush()
            return _to_dict(entry)

        return self._run(_op)

    def update_health(self, strategy_id: str, health: Dict[str, Any]) -> Dict[str, Any]:
        """Merge health metrics (monitoring jobs, Phase 4)."""

        def _op(session: Session) -> Dict[str, Any]:
            entry = self._get_entry(session, strategy_id)
            current = json.loads(entry.health_json or "{}")
            current.update(health)
            entry.health_json = json.dumps(current)
            session.flush()
            return _to_dict(entry)

        return self._run(_op)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def set_state(
        self,
        strategy_id: str,
        new_state: str,
        *,
        reason: str,
        tradable_registry: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Transition a strategy's lifecycle state (validated + audited).

        Moving to ``paper`` or ``live`` requires every traded instrument in the
        strategy's manifest to be on the local tradable list (fail closed when
        the list or the manifest is missing).
        """
        if new_state not in LIFECYCLE_STATES:
            raise TransitionError(
                f"unknown state '{new_state}' (valid: {LIFECYCLE_STATES})"
            )

        def _op(session: Session) -> Dict[str, Any]:
            entry = self._get_entry(session, strategy_id)
            allowed = _ALLOWED_TRANSITIONS.get(entry.state, ())
            if new_state not in allowed:
                raise TransitionError(
                    f"illegal transition {entry.state} -> {new_state} for "
                    f"'{strategy_id}' (allowed: {allowed or 'none — terminal state'})"
                )
            if new_state in ("paper", "live"):
                _assert_tradable(entry, tradable_registry)
            history = json.loads(entry.state_history_json or "[]")
            history.append(_history_event(new_state, reason))
            entry.state = new_state
            entry.state_history_json = json.dumps(history)
            session.flush()
            logger.info("'%s' -> %s (%s)", strategy_id, new_state, reason)
            return _to_dict(entry)

        return self._run(_op)

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get(self, strategy_id: str) -> Dict[str, Any]:
        def _op(session: Session) -> Dict[str, Any]:
            return _to_dict(self._get_entry(session, strategy_id))

        return self._run(_op)

    def list_entries(
        self, state: Optional[str] = None, *, active_only: bool = False
    ) -> pd.DataFrame:
        """List pool entries as a DataFrame (newest first).

        ``active_only`` filters to non-retired strategies — the set used by
        the review pipeline's correlation gate.
        """

        def _op(session: Session) -> pd.DataFrame:
            q = session.query(StrategyPoolEntry)
            if state is not None:
                q = q.filter_by(state=state)
            if active_only:
                q = q.filter(StrategyPoolEntry.state != "retired")
            rows = [_to_dict(e) for e in q.order_by(StrategyPoolEntry.id.desc()).all()]
            return pd.DataFrame(rows)

        return self._run(_op)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _get_entry(session: Session, strategy_id: str) -> StrategyPoolEntry:
        entry = (
            session.query(StrategyPoolEntry)
            .filter_by(strategy_id=strategy_id)
            .one_or_none()
        )
        if entry is None:
            raise KeyError(f"strategy '{strategy_id}' is not registered in the pool")
        return entry


def _history_event(state: str, reason: str) -> Dict[str, str]:
    return {
        "state": state,
        "at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "reason": reason,
    }


def _to_dict(entry: StrategyPoolEntry) -> Dict[str, Any]:
    return {
        "strategy_id": entry.strategy_id,
        "name": entry.name,
        "track": entry.track,
        "state": entry.state,
        "manifest_path": entry.manifest_path,
        "latest_run_id": entry.latest_run_id,
        "latest_verdict": entry.latest_verdict,
        "state_history": json.loads(entry.state_history_json or "[]"),
        "health": json.loads(entry.health_json or "{}"),
        "registered_at": entry.registered_at.isoformat()
        if entry.registered_at
        else None,
    }


__all__ = ["PoolRegistry", "TransitionError", "LIFECYCLE_STATES"]
