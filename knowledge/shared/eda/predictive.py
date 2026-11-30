"""P7: a counted predictive look (design §2, DX42).

Any statistic of the target's returns after the signal date that is grouped or weighted
by the signal is a predictive look. It is allowed in an EDA, but each one:

- must be declared in the card's ``eda_plan.md`` under a ``P7`` heading, as a line
  ``- P7-<n>: <question>``, and the plan must be committed before the look runs;
- is written to the signal ledger as one row (verdict ``EDA_LOOK``, its own spec hash and
  one-sided p-value) in the card's family, so it enters that family's BH pass and
  ``n_trials`` like a screen — it does not use the weekly 3-screen budget;
- is capped at three per card, and the same look cannot be run twice.

The record of every look also goes to ``p7_looks.json`` in the EDA folder; ``eda.md``
section 7 lists them and :mod:`knowledge.shared.eda.gate` checks the count matches.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Literal, Optional

import numpy as np
import pandas as pd

from knowledge.shared.eda.data import check_clock, cut
from knowledge.shared.eda.stats import mean_nw, norm_sf, ols_hac, row_spearman

MAX_LOOKS = 3
LOOKS_FILE = "p7_looks.json"
_LOOK_RE = re.compile(r"^\s*[-*]\s*\**(P7-\d+)\**\s*[:：]\s*(.+?)\s*$")


class LookRefused(RuntimeError):
    """A predictive look that is not declared, not committed, repeated or over the cap."""


@dataclass(frozen=True)
class Look:
    card: str
    look_id: str  # P7-1 ...
    family: str  # the card's correlation family (where BH counts it)
    evidence_tier: str  # the card's tier
    horizon: int  # forward horizon in sessions
    question: str
    scope: Literal["cross_sectional", "time_series"] = "cross_sectional"

    @property
    def signal_id(self) -> str:
        return f"eda:{self.card}:{self.look_id}"

    def spec_hash(self) -> str:
        blob = json.dumps(asdict(self), sort_keys=True).encode()
        return hashlib.sha256(blob).hexdigest()


def declared_looks(plan_path: Path) -> Dict[str, str]:
    """``{look_id: question}`` from the ``P7`` section of ``eda_plan.md``."""
    looks: Dict[str, str] = {}
    inside = False
    for line in Path(plan_path).read_text().splitlines():
        if line.startswith("#"):
            inside = "P7" in line
            continue
        if inside:
            m = _LOOK_RE.match(line)
            if m:
                looks[m.group(1)] = m.group(2)
    return looks


def plan_committed(plan_path: Path) -> bool:
    """The plan is committed and has no uncommitted edits."""
    p = Path(plan_path).resolve()
    cwd = p.parent
    status = subprocess.run(
        ["git", "status", "--porcelain", "--", p.name],
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    log = subprocess.run(
        ["git", "log", "-1", "--format=%H", "--", p.name],
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    return (
        status.returncode == 0
        and not status.stdout.strip()
        and bool(log.stdout.strip())
    )


def card_looks(card: str, ledger=None) -> pd.DataFrame:
    """The P7 rows the ledger holds for ``card``."""
    from alpha_research.signals.ledger import EDA_LOOK_VERDICT, SignalLedger

    rows = (ledger or SignalLedger()).family_summary()
    if rows.empty:
        return rows
    mask = (rows["verdict"] == EDA_LOOK_VERDICT) & rows["signal_id"].str.startswith(
        f"eda:{card}:"
    )
    return rows[mask]


def forward_returns(returns: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Compounded return over sessions t+1 … t+h (trade at the next session)."""
    lr = np.log1p(returns)
    fwd = lr[::-1].rolling(horizon, min_periods=horizon).sum()[::-1].shift(-1)
    return np.expm1(fwd)


def statistic(look: Look, score: pd.DataFrame, returns: pd.DataFrame) -> Dict[str, Any]:
    """The look's statistic: mean rank IC (cross-sectional) or the slope t of forward
    return on the score (time series), each with a Newey-West t (lag = horizon)."""
    fwd = forward_returns(returns, look.horizon)
    if look.scope == "cross_sectional":
        ic = row_spearman(score, fwd).dropna()
        r = mean_nw(ic, lags=look.horizon)
        return {"ic_mean": r["mean"], "t": r["t"], "n": r["n"]}
    s = score.iloc[:, 0] if isinstance(score, pd.DataFrame) else score
    f = fwd.iloc[:, 0] if isinstance(fwd, pd.DataFrame) else fwd
    d = pd.concat([s, f], axis=1).dropna()
    fit = ols_hac(
        d.iloc[:, 1].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 0]]),
        lags=look.horizon,
    )
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {
        "ic_mean": float(d.iloc[:, 0].corr(d.iloc[:, 1], method="spearman")),
        "slope": b,
        "t": b / se if se > 0 else float("nan"),
        "n": len(d),
    }


def run_look(
    look: Look,
    score: pd.DataFrame,
    returns: pd.DataFrame,
    *,
    plan_path: Path,
    ledger=None,
    clock: Optional[str | pd.Timestamp] = None,
    override: Optional[str] = None,
    record: bool = True,
    require_committed: bool = True,
) -> Dict[str, Any]:
    """Run one declared P7 look and (with ``record``) write it to the signal ledger."""
    from alpha_research.signals.ledger import EDA_LOOK_VERDICT, SignalLedger

    when = check_clock(clock, override)
    plan_path = Path(plan_path)
    declared = declared_looks(plan_path)
    if look.look_id not in declared:
        raise LookRefused(
            f"{look.look_id} is not declared in the P7 section of {plan_path}"
        )
    if require_committed and not plan_committed(plan_path):
        raise LookRefused(
            f"{plan_path} must be committed (and unmodified) before a P7 look"
        )
    ledger = ledger if ledger is not None else SignalLedger()
    if record:
        done = card_looks(look.card, ledger)
        if len(done) and look.spec_hash() in set(done["spec_hash"]):
            raise LookRefused(
                f"{look.signal_id} was already run; a look is never repeated"
            )
        if len(done) >= MAX_LOOKS:
            raise LookRefused(
                f"{look.card} already used its {MAX_LOOKS} predictive looks"
            )

    stat = statistic(look, cut(score, when), cut(returns, when))
    p = norm_sf(stat["t"]) if np.isfinite(stat["t"]) else float("nan")
    out: Dict[str, Any] = {
        **asdict(look),
        "signal_id": look.signal_id,
        "spec_hash": look.spec_hash(),
        "research_clock": str(when.date()),
        **stat,
        "p_value": p,
        "recorded": False,
    }
    if record:
        ledger.check_tier(look.signal_id, look.evidence_tier)
        bh = ledger.bh_adjust(look.family, look.spec_hash(), p)
        row = ledger.record(
            signal_id=look.signal_id,
            family=look.family,
            spec_hash=look.spec_hash(),
            evidence_tier=look.evidence_tier,
            primary_horizon=look.horizon,
            research_clock=str(when.date()),
            ic_mean=stat["ic_mean"],
            ic_tstat=stat["t"],
            p_value=p,
            bh_adjusted_p=bh["bh_adjusted_p"],
            n_family_specs=bh["n_family_specs"],
            verdict=EDA_LOOK_VERDICT,
            idea_ids=look.card,
        )
        out.update({"recorded": True, "ledger_id": row["id"], **bh})
        _append(plan_path.parent / LOOKS_FILE, out)
    return out


def _append(path: Path, rec: Dict[str, Any]) -> None:
    rows = json.loads(path.read_text()) if path.exists() else []
    rows.append(
        {
            k: (None if isinstance(v, float) and not np.isfinite(v) else v)
            for k, v in rec.items()
        }
    )
    path.write_text(json.dumps(rows, indent=2, default=str) + "\n")


__all__ = [
    "LOOKS_FILE",
    "Look",
    "LookRefused",
    "MAX_LOOKS",
    "card_looks",
    "declared_looks",
    "forward_returns",
    "plan_committed",
    "run_look",
    "statistic",
]
