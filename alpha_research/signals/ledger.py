"""Signal ledger — the quick screen's multiple-testing control (D9, D10).

Wraps ``core.models.SignalLedger``. Every screen writes one row; the FDR pass
reads the family back:

* **Trial identity is the spec hash.** Only the latest p-value of each distinct
  ``spec_hash`` enters the family's Benjamini–Hochberg pass.
* **A recorded PASS is never screened again as a trial** (owner decision DX52,
  2026-12-01). A recorded screen or conditional test of a spec whose ledger verdict
  is PASS is refused (:meth:`SignalLedger.refuse_recorded_pass`), so its p-value
  stays as recorded. Running it at a later research clock is a diagnostic: one
  ``signal_diagnostics`` row of kind ``clock_rerun``, outside every BH family and
  trial count (``python -m alpha_research.signals clock-rerun <spec>``).
* **The declared ``n_trials`` is a floor.** Variants tried before the ledger
  existed have no recorded p-value; they enter BH as p = 1, which is the
  conservative choice (it only ever raises the adjusted p).
* **A card's own earlier tries count without lowering the bar (screen rule set 4,
  DX195).** Looks and tests of the same card are in the family like any other spec,
  but they enter BH with p = 1 when the spec being judged asks for it.
* **EDA predictive looks count too.** A P7 look (verdict ``EDA_LOOK``) is one row
  with its p-value in the card's family, so it enters BH and n_trials like a screen.
* **A row written after the fact says so (G200).** Only ``ledger-late``
  (:mod:`alpha_research.signals.late`) writes one: ``recorded_late`` is set, ``ran_at``
  and ``source_ref`` come from the run's committed record, ``created_at`` stays the
  moment of writing. It counts in its family from then on; no recorded value moves.
* **The evidence tier is immutable.** The first row of a ``signal_id`` fixes
  it; a later screen declaring another tier is refused.

Session plumbing mirrors :class:`alpha_research.review.ledger.TrialLedger`.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Iterable, Optional, Set

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from alpha_research.backtests.stats.multiple_testing import fdr_correction
from core.models import SignalLedger as SignalLedgerRow

log = logging.getLogger(__name__)

#: Verdict of an EDA predictive look (P7, UP-21 / DX42): a counted trial in its family's
#: BH pass and n_trials, but not a screen — no card verdict, no pre-check, no research pack.
EDA_LOOK_VERDICT = "EDA_LOOK"
PASS_VERDICT = "PASS"
#: How a card is named in a spec and in a ledger row (IDEAS.md: ``### IDEA-NNN``).
CARD_ID = re.compile(r"IDEA-(\d{3}|[1-9]\d{3,})")


class EvidenceTierChanged(ValueError):
    """A screen declared a different evidence tier than the signal's first row."""


class RecordedPass(ValueError):
    """A spec with a recorded PASS was about to be screened again as a trial (DX52)."""


def card_ids(idea_ids: Iterable[str]) -> Set[str]:
    """``idea_ids`` as a set; ValueError unless there is one or more and each is spelled
    ``IDEA-NNN``. Rule 4 of screen rule set 4 finds a card's own earlier tries by this
    name, so another spelling, two names in one string or no name would find none and
    let them lower the bar."""
    ids = [str(i).strip() for i in idea_ids]
    wrong = [i for i in ids if not CARD_ID.fullmatch(i)]
    if wrong or not ids:
        raise ValueError(
            "idea_ids must name the card, one IDEA-NNN per entry: "
            + (f"got {wrong}" if wrong else "it is empty")
        )
    return set(ids)


class SignalLedger:
    def __init__(self, session: Optional[Session] = None):
        self._session = session

    def _run(self, fn):
        if self._session is not None:
            session, owns = self._session, False
        else:
            from core.database import SessionLocal, init_db

            init_db()
            session, owns = SessionLocal(), True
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
    def check_tier(self, signal_id: str, evidence_tier: str) -> None:
        def _op(session: Session) -> None:
            first = (
                session.query(SignalLedgerRow)
                .filter_by(signal_id=signal_id)
                .order_by(SignalLedgerRow.id)
                .first()
            )
            if first is not None and first.evidence_tier != evidence_tier:
                raise EvidenceTierChanged(
                    f"{signal_id} was first screened as '{first.evidence_tier}'; "
                    f"the tier cannot change to '{evidence_tier}'"
                )

        self._run(_op)

    def latest(self, spec_hash: str) -> Optional[Dict[str, Any]]:
        """The newest ledger row of one spec, or None when it was never recorded."""

        def _op(session: Session) -> Optional[Dict[str, Any]]:
            row = (
                session.query(SignalLedgerRow)
                .filter_by(spec_hash=spec_hash)
                .order_by(SignalLedgerRow.id.desc())
                .first()
            )
            if row is None:
                return None
            cols = [c.name for c in SignalLedgerRow.__table__.columns]
            return {c: getattr(row, c) for c in cols}

        return self._run(_op)

    def refuse_recorded_pass(self, spec_hash: str, name: str) -> None:
        """Raise :class:`RecordedPass` when the spec's recorded verdict is PASS (DX52)."""
        row = self.latest(spec_hash)
        if row is not None and row["verdict"] == PASS_VERDICT:
            raise RecordedPass(
                f"{name} has a recorded PASS (signal ledger row {row['id']}, research "
                f"clock {row['research_clock']}). A recorded PASS is never screened again "
                "as a trial: its p-value stays as recorded (owner decision DX52). To see "
                "how it holds at a later clock, run the diagnostic, which is never a "
                "trial: python -m alpha_research.signals clock-rerun <spec>"
            )

    def family_pvalues(self, family: str) -> pd.Series:
        """Latest p-value per distinct spec in ``family`` (index = spec_hash)."""

        def _op(session: Session) -> pd.Series:
            rows = (
                session.query(SignalLedgerRow)
                .filter_by(family=family)
                .order_by(SignalLedgerRow.id)
                .all()
            )
            latest = {r.spec_hash: r.p_value for r in rows}
            return pd.Series(latest, dtype=float)

        return self._run(_op)

    def specs_naming(self, family: str, idea_ids: Iterable[str]) -> Set[str]:
        """The specs of ``family`` with a row (a screen or a look) that names one of
        ``idea_ids``. Refuses ids that could not match a row (:func:`card_ids`)."""
        wanted = card_ids(idea_ids)

        def _op(session: Session) -> Set[str]:
            rows = session.query(SignalLedgerRow).filter_by(family=family).all()
            return {
                r.spec_hash
                for r in rows
                if wanted & {i.strip() for i in (r.idea_ids or "").split(",")}
            }

        return self._run(_op)

    def bh_adjust(
        self,
        family: str,
        spec_hash: str,
        p_value: float,
        n_trials_floor: int = 1,
        *,
        count_only_ids: Optional[Iterable[str]] = None,
    ) -> Dict[str, Any]:
        """BH-adjusted p of this spec against every spec of its family.

        ``count_only_ids`` (screen rule set 4, DX195): the spec's idea ids. Every other
        spec of the family with a row naming one of them is an earlier try of the same
        card: it enters with p = 1, so it counts as a test and never lowers the bar.
        None (every earlier set): each spec enters with its recorded p.
        """
        pvals = self.family_pvalues(family)
        own: Set[str] = set()
        if count_only_ids is not None:
            own = self.specs_naming(family, count_only_ids) - {spec_hash}
            for other in own:
                pvals[other] = 1.0
        pvals[spec_hash] = 1.0 if p_value is None or np.isnan(p_value) else p_value
        pvals = pvals.fillna(1.0)
        padding = max(0, int(n_trials_floor) - len(pvals))
        values = np.concatenate([pvals.to_numpy(), np.ones(padding)])
        _, adjusted = fdr_correction(values)
        pos = list(pvals.index).index(spec_hash)
        return {
            "bh_adjusted_p": float(adjusted[pos]),
            "n_family_specs": int(len(values)),
            "n_ledger_specs": int(len(pvals)),
            "n_declared_padding": padding,
            **({"n_own_count_only": len(own)} if count_only_ids is not None else {}),
        }

    def record(self, **fields: Any) -> Dict[str, Any]:
        from alpha_research.planted.marker import refuse_simulated

        refuse_simulated(
            "the signal ledger", fields.get("signal_id"), fields.get("family")
        )

        def _op(session: Session) -> Dict[str, Any]:
            row = SignalLedgerRow(
                **{
                    k: (None if isinstance(v, float) and np.isnan(v) else v)
                    for k, v in fields.items()
                }
            )
            session.add(row)
            session.flush()
            return {"id": row.id, "spec_hash": row.spec_hash, "verdict": row.verdict}

        return self._run(_op)

    def record_diagnostic(self, **fields: Any) -> Dict[str, Any]:
        """One ``signal_diagnostics`` row (UP-23): auditable, never a trial."""
        from alpha_research.planted.marker import refuse_simulated
        from core.models import SignalDiagnostic

        refuse_simulated(
            "the signal diagnostics log", fields.get("signal_id"), fields.get("family")
        )

        def _op(session: Session) -> Dict[str, Any]:
            row = SignalDiagnostic(
                **{
                    k: (None if isinstance(v, float) and np.isnan(v) else v)
                    for k, v in fields.items()
                }
            )
            session.add(row)
            session.flush()
            return {"id": row.id, "kind": row.kind}

        return self._run(_op)

    def diagnostics(self, spec_hash: Optional[str] = None) -> pd.DataFrame:
        """``signal_diagnostics`` rows (newest first), optionally for one spec."""
        from core.models import SignalDiagnostic

        def _op(session: Session) -> pd.DataFrame:
            q = session.query(SignalDiagnostic)
            if spec_hash is not None:
                q = q.filter_by(spec_hash=spec_hash)
            rows = q.order_by(SignalDiagnostic.id.desc()).all()
            cols = [c.name for c in SignalDiagnostic.__table__.columns]
            return pd.DataFrame([{c: getattr(r, c) for c in cols} for r in rows])

        return self._run(_op)

    def family_summary(self, family: Optional[str] = None) -> pd.DataFrame:
        """Rows (newest first), optionally for one family — for the digest/CLI."""

        def _op(session: Session) -> pd.DataFrame:
            q = session.query(SignalLedgerRow)
            if family is not None:
                q = q.filter_by(family=family)
            rows = q.order_by(SignalLedgerRow.id.desc()).all()
            cols = [c.name for c in SignalLedgerRow.__table__.columns]
            return pd.DataFrame([{c: getattr(r, c) for c in cols} for r in rows])

        return self._run(_op)


def recorded_pass_guard(
    ledger: SignalLedger, spec_hash: str, name: str
) -> Optional[str]:
    """Run before a recorded screen or conditional test spends anything (DX52).

    Raises :class:`RecordedPass` when the spec's recorded verdict is PASS. When the ledger
    cannot be read it returns the error instead of raising: the caller then records
    nothing, since a trial that cannot be checked against the ledger is not counted.
    """
    try:
        ledger.refuse_recorded_pass(spec_hash, name)
    except RecordedPass:
        raise
    except Exception as exc:  # noqa: BLE001 — a broken ledger must not crash the run
        error = f"{type(exc).__name__}: {exc}"
        log.error("signal ledger unavailable for the recorded-PASS check: %s", error)
        return error
    return None


__all__ = [
    "CARD_ID",
    "EDA_LOOK_VERDICT",
    "EvidenceTierChanged",
    "PASS_VERDICT",
    "RecordedPass",
    "SignalLedger",
    "card_ids",
    "recorded_pass_guard",
]
