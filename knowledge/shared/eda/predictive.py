"""P7: a counted predictive look (design §2, DX42).

Any statistic of the target's returns after the signal date that is grouped or weighted
by the signal is a predictive look. It is allowed in an EDA, but each one:

- must be declared in the card's ``eda_plan.md`` under a ``P7`` heading, as a line
  ``- P7-<n>: <question>``, and the plan must be committed before the look runs;
- reads the training period only (owner decision DX52, 2026-12-01): the score and the
  returns are cut at the train end of the fixed split (2021-12-31,
  :func:`knowledge.shared.eda.data.train_end`) before the statistic is computed, so no
  label reaches past it. A later clock is refused and there is no override. The
  descriptive panels still read to the exploratory cutoff;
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

from knowledge.shared.eda.data import cut, train_end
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
    # time_series only: "single" reads one series; "pooled_within" reads a panel
    # (one column per asset) and measures timing within each asset (see statistic).
    pooling: Literal["single", "pooled_within"] = "single"

    @property
    def signal_id(self) -> str:
        return f"eda:{self.card}:{self.look_id}"

    def spec_hash(self) -> str:
        """Hash of the look's definition. ``pooling`` enters only when it is not the
        default, so the hashes of looks recorded before it existed do not move."""
        d = asdict(self)
        if d["pooling"] == "single":
            d.pop("pooling")
        blob = json.dumps(d, sort_keys=True).encode()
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


def look_clock(clock: Optional[str | pd.Timestamp] = None) -> pd.Timestamp:
    """The last date a P7 look reads: the train end by default, never later (DX52)."""
    limit = train_end()
    when = limit if clock is None else pd.Timestamp(clock).normalize()
    if when > limit:
        raise LookRefused(
            f"a P7 look reads the training period only, to {limit.date()} (DX52); "
            f"clock {when.date()} is later. The descriptive panels may read to the "
            "exploratory cutoff, a look that pairs the signal with later returns may not"
        )
    return when


def late_looks(rows: pd.DataFrame) -> pd.DataFrame:
    """The ledger looks that read data after the train end (DX52).

    ``run_look`` cannot write one; a row without a readable clock counts as late, since
    it cannot be shown to stop in time.
    """
    if rows.empty:
        return rows
    clocks = pd.to_datetime(rows["research_clock"], errors="coerce")
    return rows[(clocks.isna() | (clocks > train_end())).to_numpy()]


#: Recorded looks whose family differs from their card's, let stand: signal id -> (family in the ledger, why). A row
#: stays as it was recorded; a new entry needs the research lead's word.
KNOWN_FAMILY = {
    f"eda:IDEA-120:{look}": (
        "macro_regime",
        "2026-12-28: the program held the wrong word, found after the one run; no line of the plan uses it. Later "
        "ts_momentum tests count both looks in their own n_trials",
    )
    for look in ("P7-1", "P7-2")
}


def wrong_family(rows: pd.DataFrame, family: Optional[str]) -> pd.DataFrame:
    """The ledger looks recorded under another family than the card's ``family`` (known ones left out).

    The family decides with which tests a look's p-value is adjusted, so a wrong one hides it from its own family.
    """
    if rows.empty:
        return rows
    known = [
        KNOWN_FAMILY.get(sid, (None,))[0] == got
        for sid, got in zip(rows["signal_id"], rows["family"])
    ]
    return rows[(rows["family"] != family).to_numpy() & ~np.array(known, dtype=bool)]


def forward_returns(returns: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Compounded return over sessions t+1 … t+h (trade at the next session)."""
    lr = np.log1p(returns)
    fwd = lr[::-1].rolling(horizon, min_periods=horizon).sum()[::-1].shift(-1)
    return np.expm1(fwd)


def _n_columns(x: Any) -> int:
    return x.shape[1] if isinstance(x, pd.DataFrame) else 1


NW_LAG_RULE = (
    "rows: max(1, ceil(horizon / median gap in sessions between scored dates)), "
    "the gap counted on the returns index"
)


def nw_lag(horizon: int, scored: pd.Index, sessions: pd.Index) -> int:
    """The Newey-West lag in rows for a label of ``horizon`` sessions (G238).

    The rows of a look are its scored dates, not sessions. Two labels overlap when their
    dates are less than ``horizon`` sessions apart, so the lag is the horizon divided by
    the usual gap between scored dates, counted on the returns index. Daily scores have a
    gap of 1 and keep ``lag = horizon``; a month-end score with a 63-session horizon has a
    lag of 3, not 63.
    """
    pos = sessions.get_indexer(scored)
    pos = np.unique(pos[pos >= 0])
    gap = float(np.median(np.diff(pos))) if len(pos) > 1 else 1.0
    return max(1, int(np.ceil(horizon / gap)))


def pooled_within(score: pd.DataFrame, fwd: pd.DataFrame, lags: int) -> Dict[str, Any]:
    """Pooled within-asset slope of forward return on the score, Driscoll-Kraay t.

    Score and forward return are demeaned within each asset (fixed effects), so each
    asset's drift and any static tilt between assets stay out: only timing counts.
    The slope is pooled over all asset-dates. Its standard error is Driscoll-Kraay:
    the score x residual moments are summed across assets on each date, and that date
    series gets a Newey-West (Bartlett) long-run variance with ``lags`` rows (see
    :func:`nw_lag`: the horizon when the rows are sessions), which covers both same-day correlation across assets and overlapping horizons.
    ``ic_mean`` is the mean over assets of each asset's own Spearman correlation.
    """
    cols = [c for c in score.columns if c in fwd.columns]
    x = score[cols].astype(float)
    y = fwd.reindex(index=x.index)[cols].astype(float)
    both = x.notna() & y.notna()
    x, y = x.where(both), y.where(both)
    xd, yd = x - x.mean(), y - y.mean()
    sxx = float((xd**2).sum().sum())
    n = int(both.to_numpy().sum())
    used = [c for c in cols if both[c].sum() >= 3]
    ics = [x[c].corr(y[c], method="spearman") for c in used]
    out = {
        "ic_mean": float(np.nanmean(ics)) if ics else float("nan"),
        "slope": float("nan"),
        "t": float("nan"),
        "n": n,
        "n_dates": int(both.any(axis=1).sum()),
        "n_etfs": len(used),
    }
    if sxx <= 0 or n < 3:
        return out
    beta = float((xd * yd).sum().sum()) / sxx
    h = (xd * (yd - beta * xd)).sum(axis=1, min_count=1).dropna().to_numpy()
    T = len(h)  # dates
    S = float(h @ h)
    for lag in range(1, min(int(lags), T - 1) + 1):
        S += 2.0 * (1.0 - lag / (lags + 1.0)) * float(h[lag:] @ h[:-lag])
    se = np.sqrt(max(S, 0.0)) / sxx
    out.update({"slope": beta, "t": beta / se if se > 0 else float("nan")})
    return out


def statistic(look: Look, score: pd.DataFrame, returns: pd.DataFrame) -> Dict[str, Any]:
    """The look's statistic: mean rank IC (cross-sectional) or the slope t of forward
    return on the score (time series), each with a Newey-West t. The lag is in rows of
    the scored dates (:func:`nw_lag`), returned as ``nw_lag``.

    A time-series look reads one series unless it declares ``pooling="pooled_within"``;
    a panel with more than one column is refused otherwise (it used to be read as its
    first column without a word)."""
    fwd = forward_returns(returns, look.horizon)
    if look.scope == "cross_sectional" and look.pooling != "single":
        raise LookRefused(
            f"{look.signal_id}: pooling applies to time-series looks only"
        )
    if look.scope == "cross_sectional":
        ic = row_spearman(score, fwd).dropna()
        lag = nw_lag(look.horizon, ic.index, returns.index)
        r = mean_nw(ic, lags=lag)
        return {"ic_mean": r["mean"], "t": r["t"], "n": r["n"], "nw_lag": lag}
    if look.pooling == "pooled_within":
        if not (isinstance(score, pd.DataFrame) and isinstance(fwd, pd.DataFrame)):
            raise LookRefused(
                f"{look.signal_id}: a pooled look needs a panel (one column per asset)"
            )
        cols = [c for c in score.columns if c in fwd.columns]
        both = score[cols].notna() & fwd.reindex(index=score.index)[cols].notna()
        lag = nw_lag(look.horizon, score.index[both.any(axis=1)], returns.index)
        return {**pooled_within(score, fwd, lag), "nw_lag": lag}
    if _n_columns(score) > 1 or _n_columns(fwd) > 1:
        raise LookRefused(
            f"{look.signal_id}: a time-series look reads one series; this panel has "
            f"{max(_n_columns(score), _n_columns(fwd))} columns. Declare "
            "pooling='pooled_within' to measure timing within each asset"
        )
    s = score.iloc[:, 0] if isinstance(score, pd.DataFrame) else score
    f = fwd.iloc[:, 0] if isinstance(fwd, pd.DataFrame) else fwd
    d = pd.concat([s, f], axis=1).dropna()
    lag = nw_lag(look.horizon, d.index, returns.index)
    fit = ols_hac(
        d.iloc[:, 1].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 0]]),
        lags=lag,
    )
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {
        "ic_mean": float(d.iloc[:, 0].corr(d.iloc[:, 1], method="spearman")),
        "slope": b,
        "t": b / se if se > 0 else float("nan"),
        "n": len(d),
        "nw_lag": lag,
    }


def run_look(
    look: Look,
    score: pd.DataFrame,
    returns: pd.DataFrame,
    *,
    plan_path: Path,
    ledger=None,
    clock: Optional[str | pd.Timestamp] = None,
    record: bool = True,
    require_committed: bool = True,
) -> Dict[str, Any]:
    """Run one declared P7 look and (with ``record``) write it to the signal ledger.

    ``score`` and ``returns`` may hold later dates: both are cut at the look's clock,
    the train end unless an earlier ``clock`` is given (DX52). Recorded or dry, a look
    never reads past it.
    """
    from alpha_research.signals.ledger import EDA_LOOK_VERDICT, SignalLedger

    when = look_clock(clock)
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

    score, returns = cut(score, when), cut(returns, when)
    if not len(score) or not len(returns):
        raise LookRefused(
            f"{look.signal_id} has no data on or before {when.date()}: a P7 look reads "
            "the training period only (DX52), so this card has none to run"
        )
    stat = statistic(look, score, returns)
    p = norm_sf(stat["t"]) if np.isfinite(stat["t"]) else float("nan")
    out: Dict[str, Any] = {
        **asdict(look),
        "signal_id": look.signal_id,
        "spec_hash": look.spec_hash(),
        "research_clock": str(when.date()),
        "sample": "train",
        "train_end": str(train_end().date()),
        **stat,
        # a study's own statistic has its own lag and returns no nw_lag
        **({"nw_lag_rule": NW_LAG_RULE} if "nw_lag" in stat else {}),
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
    "NW_LAG_RULE",
    "card_looks",
    "declared_looks",
    "forward_returns",
    "late_looks",
    "look_clock",
    "nw_lag",
    "plan_committed",
    "pooled_within",
    "run_look",
    "statistic",
]
