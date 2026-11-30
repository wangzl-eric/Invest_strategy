"""Signal ledger — the quick screen's multiple-testing control (D9, D10).

Wraps ``core.models.SignalLedger``. Every screen writes one row; the FDR pass
reads the family back:

* **Trial identity is the spec hash.** Re-screening an identical spec (e.g.
  with a later research clock) is not a new trial: only the latest p-value of
  each distinct ``spec_hash`` enters the family's Benjamini–Hochberg pass.
* **The declared ``n_trials`` is a floor.** Variants tried before the ledger
  existed have no recorded p-value; they enter BH as p = 1, which is the
  conservative choice (it only ever raises the adjusted p).
* **EDA predictive looks count too.** A P7 look (verdict ``EDA_LOOK``) is one row
  with its p-value in the card's family, so it enters BH and n_trials like a screen.
* **The evidence tier is immutable.** The first row of a ``signal_id`` fixes
  it; a later screen declaring another tier is refused.

Session plumbing mirrors :class:`alpha_research.review.ledger.TrialLedger`.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from alpha_research.backtests.stats.multiple_testing import fdr_correction
from core.models import SignalLedger as SignalLedgerRow


#: Verdict of an EDA predictive look (P7, UP-21 / DX42): a counted trial in its family's
#: BH pass and n_trials, but not a screen — no card verdict, no pre-check, no research pack.
EDA_LOOK_VERDICT = "EDA_LOOK"


class EvidenceTierChanged(ValueError):
    """A screen declared a different evidence tier than the signal's first row."""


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

    def bh_adjust(
        self, family: str, spec_hash: str, p_value: float, n_trials_floor: int = 1
    ) -> Dict[str, Any]:
        """BH-adjusted p of this spec against every spec of its family."""
        pvals = self.family_pvalues(family)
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


__all__ = ["EvidenceTierChanged", "SignalLedger"]
