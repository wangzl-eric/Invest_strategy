"""Every recorded backtest once more, with today's method (G311).

    python -m alpha_research.research_pack rerun-all [--only ID ...] [--out DIR] [--workers N] [--fresh]
    python -m alpha_research.research_pack rerun-all --explain ID [--out DIR]

The tests are read from the record: every ``signal_ledger`` row with verdict PASS or FAIL (screens and
conditional tests) and every formal review whose saved folder holds its target weights. Each test gets
three columns, same signal, parameters, window and research clock:

``recorded``  the numbers as they stand in the saved run;
``again``     today's code and data under the rule set the test was recorded with (shows drift);
``now``       the saved signal and data under the current rule sets, all rules together, or
              "refused before the test" with the reason.

``now`` is never a verdict: it says whether every gate would pass today (``gates_today``), and which would
not. It is ``comparable`` only when the saved data and signal give the record back under the recorded rules.
A review's recorded and ``again`` columns carry two fields: ``gate_verdict`` (gates and kills alone) and
``verdict`` (after the engine's limits: tradability, research-only, forced). A row whose outcome differs
in ``again`` or in ``now`` is for the owner.

Nothing is recorded: no ledger or pool row, no stages, no report version, no card. The ledger is opened
read-only, and the only files written are under ``--out``. One JSON per test, so an interrupted run goes
on where it stopped. The exit code is 1 when a test could not run.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import glob
import hashlib
import json
import math
import os
import sqlite3
import time
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    Iterator,
    List,
    Optional,
    Sequence,
    Tuple,
)

import numpy as np
import pandas as pd

from alpha_research.backtests.stats.decay_analysis import correlation_with_existing
from alpha_research.research_pack.rerun import _leaves
from core.paths import repo_root, shared_path

REL_TOL, ABS_TOL = 1e-6, 1e-9
REFUSED = "refused before the test"
# one field per test: how many ETFs its recorded book holds short. A fact, not a gate.
SHORT_FIELD = "not_a_gate_etfs_held_short"

# Specs and cards that are never opened or evaluated here (G311 plan), with the reason.
NEVER_SPECS = {
    "auction_cycle_ts_idea074": "never ran: its version _rs3 is the recorded test",
    "macro_announcement_ts_idea075": "never ran",
    "macro_announcement_ts_idea075_set3": "never ran",
    "fomc_days_ts_idea075": "never ran",
}
NEVER_IDEAS = {
    i: "set aside by the G311 plan"
    for i in ("IDEA-061", "IDEA-065", "IDEA-066", "IDEA-105", "IDEA-116", "IDEA-117")
}
# Each of these had one run: every column starts from its saved signal stages, never from raw data.
SAVED_STAGE_IDEAS = {"IDEA-017", "IDEA-051", "IDEA-067", "IDEA-070"}
# Numbers that rest on CME or Cboe settles stay in the private output.
VENDOR_IDEAS = {"IDEA-050", "IDEA-053", "IDEA-067"}
VENDOR_INPUTS = ("futures", "option", "vix", "vol_ind")
VENDOR_PATHS = ("databento", "cboe", "/cme")
# screen() and condition() write these; evaluate() and evaluate_book() never make them.
RECORD_ONLY = (
    "precheck",
    "native_replay",
    "universe_rules",
    "would_refuse",
    "kept_apart",
    "diagnostics",
    "paper_red_flags",
)
# A recorded spec is never edited, so the switch that rule set 4 asks for is declared here, as G300 did.
SWITCHES = {
    "momentum_after_gain_xs_idea070": {
        "ungated": {"fn": "xsmom_12_1", "params": {"lookback": 252, "skip": 21}},
        "why": "only while winners have just beaten losers",
    }
}
# --explain: screen rule fields that only make sense together are switched off together.
SCREEN_GROUPS = {
    "joint alpha for a time-series spec (set 2)": (
        "time_series_baseline_rule",
        "time_series_spanning_min_tstat",
        "time_series_bh_adjusted_p_max",
    ),
    "IC t estimator (set 2)": ("ic_tstat_method",),
    "non-overlapping t gate (set 2)": ("nonoverlap_tstat_min",),
    "no-trade band (set 3)": ("no_trade_band",),
    "measured costs (set 3)": (
        "cost_model",
        "cost_floor_bps",
        "cost_missing_bps",
        "cost_stress_multiple",
    ),
    "cash per session (set 4)": ("cash_accrual",),
    "the switch against its ungated score (set 4)": (
        "switch_rule",
        "switch_spanning_min_tstat",
    ),
    "a zero target sold in full (set 4)": ("zero_target",),
    "the card's own tries count only (set 4)": ("own_tries",),
}
G300_SCREEN_FIELDS = (
    "cash_accrual",
    "switch_rule",
    "switch_spanning_min_tstat",
    "zero_target",
    "own_tries",
)

SCREEN_META = {
    "checks",
    "embargo_cutoff",
    "evidence_tier",
    "family",
    "fdr",
    "idea_ids",
    "ledger",
    "screened_at",
    "verdict",
    "provenance",
    "restored",
}
CONDITION_META = SCREEN_META | {
    "condition_id",
    "mode",
    "base_kind",
    "base",
    "conditioner",
    "spec_hash",
    "n_trials_declared",
    "research_clock",
}


@dataclasses.dataclass(frozen=True)
class Roots:
    """Where the record is read from. Tests point every entry at made-up data."""

    db: Path
    signal_runs: Path
    backtest_runs: Path
    specs: Path
    conditions: Path

    @classmethod
    def default(cls) -> "Roots":
        from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT
        from alpha_research.signals.store import signal_runs_root

        research = repo_root() / "alpha_research" / "research"
        return cls(
            db=shared_path("ibkr_analytics.db"),
            signal_runs=Path(signal_runs_root()),
            backtest_runs=Path(DEFAULT_RUN_ROOT),
            specs=research / "signals",
            conditions=research / "conditions",
        )


@dataclasses.dataclass
class Case:
    """One recorded test."""

    name: str
    kind: str  # "screen" | "condition" | "review"
    ideas: List[str]
    folder: Path
    spec_hash: str
    clock: Optional[str]
    spec_path: Optional[Path] = None
    row: Optional[Dict[str, Any]] = None  # its ledger row


# ---------------------------------------------------------------------------
# The record, read-only
# ---------------------------------------------------------------------------


def query(db: Path, sql: str, args: Sequence[Any] = ()) -> List[Dict[str, Any]]:
    con = sqlite3.connect(f"{Path(db).resolve().as_uri()}?mode=ro", uri=True)
    try:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(sql, list(args))]
    finally:
        con.close()


def _ids(text: Optional[str]) -> List[str]:
    return [i.strip() for i in (text or "").split(",") if i.strip()]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def _screen_spec_path(roots: Roots, signal_id: str) -> Tuple[str, Path]:
    cond = roots.conditions / signal_id / "condition.yaml"
    if cond.exists():
        return "condition", cond
    return "screen", roots.specs / signal_id / "signal.yaml"


def list_cases(roots: Roots) -> Tuple[List[Case], List[str]]:
    """Every recorded test, and what of the record is not run, each with its reason."""
    cases: List[Case] = []
    left: List[str] = []
    latest: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in query(
        roots.db,
        "select * from signal_ledger where verdict in ('PASS','FAIL') order by id",
    ):
        latest[(row["signal_id"], row["spec_hash"])] = row
    specs_of = Counter(signal_id for signal_id, _ in latest)
    for row in sorted(latest.values(), key=lambda r: r["id"]):
        signal_id, ideas = row["signal_id"], _ids(row.get("idea_ids"))
        name = signal_id if specs_of[signal_id] == 1 else f"{signal_id}@{row['id']}"
        never = NEVER_SPECS.get(signal_id) or next(
            (NEVER_IDEAS[i] for i in ideas if i in NEVER_IDEAS), None
        )
        if never:
            left.append(f"{name}: {never}")
            continue
        kind, spec_path = _screen_spec_path(roots, signal_id)
        cases.append(
            Case(
                name=name,
                kind=kind,
                ideas=ideas,
                folder=roots.signal_runs / signal_id / row["spec_hash"],
                spec_hash=row["spec_hash"],
                clock=str(row.get("research_clock"))[:10],
                spec_path=spec_path,
                row=row,
            )
        )
    cases += _reviews(roots, left)
    return cases, left


def _reviews(roots: Roots, left: List[str]) -> List[Case]:
    try:
        rows = query(roots.db, "select * from experiment_ledger order by id")
    except sqlite3.OperationalError:
        rows = []
    by_run = {r["run_id"]: r for r in rows}
    cases = []
    folders = (
        sorted(roots.backtest_runs.iterdir()) if roots.backtest_runs.is_dir() else []
    )
    for run in folders:
        if not (run / "manifest_snapshot.yaml").exists():
            continue
        saved = run / "stages" / "03_scores" / "target_weights.parquet"
        if not (saved.exists() or (run / "weights.parquet").exists()):
            left.append(
                f"review {run.name}: no saved target weights, so there is nothing to compare or rebuild"
            )
            continue
        row = by_run.get(run.name)
        lineage = _json(run / "data_lineage.json")
        cases.append(
            Case(
                name=run.name,
                kind="review",
                ideas=_ids((row or {}).get("idea_ids")),
                folder=run,
                spec_hash=_sha(run / "manifest_snapshot.yaml"),
                clock=(lineage or {}).get("window", {}).get("research_end"),
                row=row,
            )
        )
    for row in rows:
        run_id = str(row.get("run_id"))
        if not (roots.backtest_runs / run_id / "manifest_snapshot.yaml").exists():
            what = (
                "a study run, not a formal review"
                if run_id.startswith("late")
                else "no saved run folder"
            )
            left.append(f"experiment row {row.get('id')} ({run_id}): {what}")
    return cases


def _json(path: Path) -> Any:
    return json.loads(path.read_text()) if path.exists() else None


def spec_hash_now(case: Case) -> str:
    """The hash of the spec file as it is today (a review: of its saved manifest)."""
    if case.kind == "review":
        return _sha(case.folder / "manifest_snapshot.yaml")
    try:
        if case.kind == "screen":
            from alpha_research.signals.spec import load_signal_manifest

            return load_signal_manifest(case.spec_path).spec_hash()
        from alpha_research.signals.condition import load_condition_spec

        return load_condition_spec(case.spec_path).spec_hash()
    except Exception:  # the column that needs the spec reports the error
        return "unreadable:" + _sha(Path(case.spec_path))


# ---------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------


def same(recorded: Any, again: Any) -> bool:
    """Equal within a relative 1e-6 (absolute 1e-9 near zero)."""
    if isinstance(recorded, bool) or isinstance(again, bool):
        return recorded == again
    if isinstance(recorded, (int, float)) and isinstance(again, (int, float)):
        a, b = float(recorded), float(again)
        if math.isnan(a) or math.isnan(b):
            return math.isnan(a) and math.isnan(b)
        if math.isinf(a) or math.isinf(b):
            return a == b
        return abs(a - b) <= max(ABS_TOL, REL_TOL * abs(a))
    return recorded == again


def compare(recorded: Any, again: Any) -> List[Dict[str, Any]]:
    """Every number (or flag) of ``recorded`` that ``again`` does not give back."""
    a, b = _leaves(recorded), _leaves(again)
    return [
        {"name": k, "recorded": v, "again": b.get(k)}
        for k, v in a.items()
        if not (k in b and same(v, b[k])) and not (k not in b and v is None)
    ]


def drawdown_at_10_vol(returns: Optional[pd.Series]) -> Optional[float]:
    """Deepest fall of the daily net returns scaled to 10% annual volatility (no financing)."""
    if returns is None:
        return None
    r = returns.astype(float).dropna()
    vol = float(r.std() * np.sqrt(252)) if len(r) > 1 else 0.0
    if not vol > 0:
        return None
    wealth = (1.0 + r * (0.10 / vol)).cumprod()
    return float((wealth / wealth.cummax().clip(lower=1.0) - 1.0).min())


def _plain(obj: Any) -> Any:
    """JSON types only."""

    def default(o: Any) -> Any:
        if isinstance(o, pd.Timestamp):
            return str(o.date())
        if isinstance(o, (pd.Series, pd.DataFrame)):
            return None
        if hasattr(o, "item"):
            return o.item()
        return str(o)

    return json.loads(json.dumps(obj, default=default))


def column(
    *,
    rule_set: Optional[int],
    net_sharpe: Optional[float] = None,
    statistic: Optional[Dict[str, Any]] = None,
    gates: Optional[Dict[str, Any]] = None,
    verdict: Optional[str] = None,
    gate_verdict: Optional[str] = None,
    returns: Optional[pd.Series] = None,
    status: str = "ok",
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    return _plain(
        {
            "status": status,
            "reason": reason,
            "rule_set": rule_set,
            "net_sharpe": net_sharpe,
            "statistic": statistic,
            "gates": gates,
            "verdict": verdict,
            "gate_verdict": gate_verdict,
            "max_drawdown_at_10_vol": drawdown_at_10_vol(returns),
        }
    )


def refused(rule_set: Optional[int], why: str) -> Dict[str, Any]:
    return column(rule_set=rule_set, status="refused", verdict=REFUSED, reason=why)


def _verdict(checks: Dict[str, Any]) -> str:
    return "PASS" if all(c["passed"] for c in checks.values()) else "FAIL"


def _outcome(col: Dict[str, Any]) -> Tuple[Any, Any]:
    return col.get("gate_verdict"), col.get("verdict")


def as_today(
    col: Dict[str, Any],
    recorded: Optional[Dict[str, Any]] = None,
    limits: Sequence[str] = (),
) -> Dict[str, Any]:
    """A ``now`` column. What would happen today is neither a pass nor a fail (the G311
    plan), so it holds no verdict word: the gates that would not pass are named instead.
    ``limits`` are what stands outside the gates (a review's tradability and the like).
    """
    known = bool(recorded) and recorded.get("status") == "ok"
    if col["status"] == "refused":
        return {
            **col,
            "not_a_verdict": True,
            "outcome_differs": True if known else None,
        }
    failed = [k for k, g in (col.get("gates") or {}).items() if not g.get("passed")]
    return {
        **col,
        "verdict": None,
        "gate_verdict": None,
        "not_a_verdict": True,
        "gates_today": "not all pass" if failed else "all pass",
        "failed_gates": failed,
        "limits": list(limits),
        "outcome_differs": _outcome(col) != _outcome(recorded) if known else None,
    }


def mark_comparable(
    col: Dict[str, Any],
    moved: Optional[List[Dict[str, Any]]],
    caveats: Sequence[str] = (),
) -> None:
    """``moved``: what the saved data and signal do not give back under the recorded rules.
    Any such number, or a missing input, means ``now`` does not show the rules alone."""
    why = list(caveats)
    if moved is None:
        why.append("the recorded numbers could not be read")
    else:
        col["control"] = {"reproduces_record": not moved, "moved": _plain(moved)}
        if moved:
            why.append(
                "the saved data and signal do not give the record back under the recorded "
                f"rules ({len(moved)} numbers, listed under control)"
            )
    col["comparable"] = not why
    if why:
        text = "not comparable: " + "; ".join(why)
        col["reason"] = "; ".join(x for x in (col.get("reason"), text) if x)


def stage_differences(
    folder: Path, stage: str, name: str, mine: Any
) -> List[Dict[str, Any]]:
    """The recomputed frame against the saved one: one line when they are not the same."""
    from alpha_research.research_pack.stages import StageStore

    store = StageStore(folder)
    if mine is None or not any(e["name"] == name for e in store.entries(stage)):
        return []
    return frame_differences(f"{stage}/{name}", store.get(stage, name), mine)


def frame_differences(label: str, saved: Any, mine: Any) -> List[Dict[str, Any]]:
    a, b = (
        x.to_frame("value") if isinstance(x, pd.Series) else x for x in (saved, mine)
    )

    def line(text: str) -> List[Dict[str, Any]]:
        return [{"name": label, "recorded": "the saved frame", "again": text}]

    if not (a.index.equals(b.index) and list(a.columns) == list(b.columns)):
        return line(f"other rows or columns: {b.shape} against {a.shape}")
    x, y = a.to_numpy(float), b.to_numpy(float)
    near = np.isclose(y, x, rtol=REL_TOL, atol=ABS_TOL, equal_nan=True)
    bad = int((~near).any(axis=1).sum())
    return line(f"{bad} of {len(a)} rows differ") if bad else []


def family_bh(
    roots: Roots,
    case: Case,
    p: Optional[float],
    floor: int,
    count_only_ids: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """``SignalLedger.bh_adjust`` over the family as it stood when the run was recorded."""
    from alpha_research.signals.ledger import fdr_correction

    rows = query(
        roots.db,
        "select spec_hash, p_value, idea_ids from signal_ledger where family = ? and id < ? order by id",
        (case.row["family"], case.row["id"]),
    )
    wanted = set(count_only_ids or ())
    family: Dict[str, float] = {}
    own = set()
    for r in rows:
        family[r["spec_hash"]] = 1.0 if r["p_value"] is None else r["p_value"]
        if wanted & set(_ids(r["idea_ids"])):
            own.add(r["spec_hash"])
    own.discard(case.spec_hash)
    for h in own:
        family[h] = 1.0
    family[case.spec_hash] = 1.0 if p is None or math.isnan(p) else p
    values = list(family.values()) + [1.0] * max(0, int(floor) - len(family))
    _, adjusted = fdr_correction(np.array(values, dtype=float))
    return {
        "available": True,
        "bh_adjusted_p": float(adjusted[list(family).index(case.spec_hash)]),
        "n_family_specs": len(values),
    }


@contextlib.contextmanager
def track_reads() -> Iterator[set]:
    """Collect the parquet files read while the block runs (lake scans and saved frames)."""
    from alpha_research.quant_data import lake

    seen: set = set()
    scan, read = lake._scan, pd.read_parquet

    def _scan(globs: Sequence[str], **kw: Any) -> pd.DataFrame:
        for pattern in globs:
            seen.update(glob.glob(str(pattern)))
        return scan(globs, **kw)

    def _read(path: Any, *a: Any, **kw: Any) -> pd.DataFrame:
        if isinstance(path, (str, os.PathLike)):
            seen.add(os.fspath(path))
        return read(path, *a, **kw)

    lake._scan, pd.read_parquet = _scan, _read
    try:
        yield seen
    finally:
        lake._scan, pd.read_parquet = scan, read


def _file_rows(paths: Iterable[str]) -> List[Dict[str, Any]]:
    out = []
    for p in sorted(set(paths)):
        if os.path.exists(p):
            st = os.stat(p)
            when = datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
            out.append({"path": p, "size": st.st_size, "mtime": when})
    return out


def _saved_bundle(folder: Path):
    """The data the recorded run read, from its saved ``01_data`` stage."""
    from alpha_research.research_pack.stages import StageStore
    from alpha_research.signals.bundle import SignalBundle

    store = StageStore(folder)
    data: Dict[str, Dict[str, Any]] = {}
    for e in store.entries("01_data"):
        kind, field = e["name"].split(".", 1)
        data.setdefault(kind, {})[field] = store.get("01_data", e["name"])
    return SignalBundle(research_clock=store.manifest()["research_clock"], data=data)


def _saved_series(folder: Path, name: str, col: str) -> Optional[pd.Series]:
    path = folder / "stages" / "05_portfolio" / f"{name}.parquet"
    if not path.exists():
        return None
    frame = pd.read_parquet(path)
    return frame[col] if col in frame.columns else frame.iloc[:, 0]


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------


def etfs_held_short(books: Sequence[pd.DataFrame], futures: Sequence[str] = ()) -> int:
    """How many ETFs the recorded target books hold short at any time. A fact about the
    book, not a gate: today's universe rules take ETFs long only. Futures are not counted.
    Judged by the review engine's own check under today's universe rules; a count, never
    the names."""
    from alpha_research.factory.config import load_factory_config
    from alpha_research.review.pipeline import _apply_compliance
    from core.universe import TradableRegistry

    config = load_factory_config()
    rules = config.universe_rules(config.universe_version())
    registry = TradableRegistry.load(rules=rules)
    held_as_futures = SimpleNamespace(futures_roots=list(futures))
    short: set = set()
    for book in books:
        result = _apply_compliance(
            {"verdict": None}, book, registry, held_as_futures  # type: ignore[arg-type]
        )
        short |= set(result["compliance"].get("short_etfs", []))
    return len(short)


class ScreenTest:
    def __init__(self, case: Case, roots: Roots):
        self.case, self.roots = case, roots
        self.not_compared: List[str] = []
        self._kept: Optional[Tuple[Any, ...]] = None

    def caveats(self) -> List[str]:
        return []

    @property
    def manifest(self):
        """The manifest that ran (saved beside the run)."""
        from alpha_research.signals.spec import SignalManifest

        spec = json.loads((self.case.folder / "spec.json").read_text())
        m = SignalManifest.model_validate(spec.get("manifest", spec))
        if m.spec_hash() != self.case.spec_hash:
            raise ValueError(
                f"the saved spec of {self.case.name} does not give the recorded hash"
            )
        return m

    def info(self) -> Dict[str, Any]:
        m = self.manifest
        return {"rule_set": m.gate_rules, "inputs": [i.kind for i in m.inputs]}

    @staticmethod
    def _column(
        battery: Dict[str, Any],
        fdr: Dict[str, Any],
        checks,
        verdict,
        rule_set: int,
        returns,
    ):
        p = battery.get("primary") or {}
        joint = battery.get("spanning_vs_baselines") or {}
        return column(
            rule_set=rule_set,
            net_sharpe=battery["portfolios"]["signal"]["net"]["sharpe"],
            statistic={
                "name": "mean IC",
                "value": p.get("mean"),
                "t": p.get("tstat"),
                "p": p.get("p_one_sided"),
                "p_adjusted": fdr.get("bh_adjusted_p"),
                "joint_alpha_t": joint.get("alpha_tstat"),
                "equal_weight_net_sharpe": (
                    battery["portfolios"].get("equal_weight_long") or {}
                ).get("sharpe"),
            },
            gates=checks,
            verdict=verdict,
            gate_verdict=verdict,
            returns=returns,
        )

    @staticmethod
    def _record(battery, fdr, checks, verdict) -> Dict[str, Any]:
        return {
            "battery": battery,
            "fdr": {k: fdr.get(k) for k in ("bh_adjusted_p", "n_family_specs")},
            "checks": checks,
            "verdict": verdict,
        }

    def recorded(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        saved = json.loads((self.case.folder / "signal_eval.json").read_text())
        battery = {
            k: v for k, v in saved.items() if k not in SCREEN_META | set(RECORD_ONLY)
        }
        self.not_compared = [
            f"battery.{k}" for k in RECORD_ONLY if saved.get(k) is not None
        ]
        returns = _saved_series(self.case.folder, "portfolio_signal", "net")
        col = self._column(
            battery,
            saved["fdr"],
            saved["checks"],
            saved["verdict"],
            self.manifest.gate_rules,
            returns,
        )
        return col, self._record(
            battery, saved["fdr"], saved["checks"], saved["verdict"]
        )

    def _evaluate(self, manifest, bundle, scores, rules, cfg):
        """One battery and its checks under ``rules``, the family as at the recording."""
        from alpha_research.signals.evaluate import evaluate
        from alpha_research.signals.screen import screen_checks

        frames: Dict[str, Any] = {}
        battery = _plain(
            evaluate(manifest, bundle, scores, rules=rules, capture=frames.__setitem__)
        )
        ids = manifest.idea_ids if rules.own_tries == "count_only" else None
        fdr = family_bh(
            self.roots,
            self.case,
            (battery.get("primary") or {}).get("p_one_sided"),
            manifest.n_trials,
            ids,
        )
        shim = SimpleNamespace(
            screen_rules=lambda version: rules,
            quick_screen_p_max=cfg.quick_screen_p_max,
            quick_screen_baselines=cfg.quick_screen_baselines,
        )
        checks = _plain(screen_checks(manifest, battery, fdr, shim))
        return battery, fdr, checks, frames["portfolio_signal"]

    def _as_recorded(self):
        """The saved data and scores under the recorded rule set, computed once."""
        if self._kept is None:
            from alpha_research.factory.config import load_factory_config
            from alpha_research.research_pack.stages import StageStore
            from alpha_research.signals.evaluate import screen_rules_for

            m = self.manifest
            scores = StageStore(self.case.folder).get("03_scores", "scores")
            self._kept = self._evaluate(
                m,
                _saved_bundle(self.case.folder),
                scores,
                screen_rules_for(m),
                load_factory_config(),
            )
        return self._kept

    def control(self, theirs: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Do the saved data and scores, which ``now`` reads, give the record back?"""
        battery, fdr, checks, frame = self._as_recorded()
        mine = self._record(battery, fdr, checks, _verdict(checks))
        return compare(theirs, mine) + stage_differences(
            self.case.folder, "05_portfolio", "portfolio_signal", frame
        )

    def again(self) -> Tuple[Dict[str, Any], Dict[str, Any], str]:
        from alpha_research.research_pack.rerun import _replay

        if SAVED_STAGE_IDEAS & set(self.case.ideas):
            m = self.manifest
            battery, fdr, checks, frame = self._as_recorded()
            returns = frame["net"]
            how = "from the saved signal stages (one run only), so a data revision does not show"
        else:
            r = _replay(self.case.spec_path)
            if r["spec_hash"] != self.case.spec_hash:
                raise ValueError("the spec file no longer gives the recorded hash")
            m, battery = self.manifest, _plain(r["battery"])
            fdr = family_bh(
                self.roots, self.case, r["p"], r["n_trials"], r.get("count_only_ids")
            )
            checks = _plain(r["checks"](fdr))
            returns = next(v for s, n, v in r["items"] if n == "portfolio_signal")[
                "net"
            ]
            how = "from raw data"
        verdict = _verdict(checks)
        col = self._column(battery, fdr, checks, verdict, m.gate_rules, returns)
        col["reason"] = how
        return col, self._record(battery, fdr, checks, verdict), how

    def etfs_held_short(self) -> int:
        """In the signal's book: the scores' positions, held between rebalances."""
        from alpha_research.research_pack.stages import StageStore
        from alpha_research.signals.evaluate import held, positions, screen_rules_for

        m = self.manifest
        universe = list(m.target_universe)
        scores = StageStore(self.case.folder).get("03_scores", "scores")
        exact_zero = screen_rules_for(m).zero_target == "full_exit"
        book = positions(
            scores.reindex(columns=universe), m.scope, m.kind, exact_zero=exact_zero
        )
        futures = universe if m.asset_class == "futures" else []
        return etfs_held_short([held(book, m.rebalance_days)], futures)

    def _now_inputs(self):
        from alpha_research.factory.config import load_factory_config
        from alpha_research.research_pack.stages import StageStore
        from alpha_research.signals.spec import SignalManifest

        m, cfg = self.manifest, load_factory_config()
        version = cfg.screen_rules_version()
        update: Dict[str, Any] = {"gate_rules": version}
        if self.case.name in SWITCHES:
            declared = SignalManifest.model_validate(
                {
                    **m.model_dump(exclude_unset=True),
                    "gate_rules": version,
                    "switch": SWITCHES[self.case.name],
                }
            )
            update["switch"] = declared.switch
        scores = StageStore(self.case.folder).get("03_scores", "scores")
        return (
            m.model_copy(update=update),
            _saved_bundle(self.case.folder),
            scores,
            cfg,
            version,
        )

    def now(self) -> Tuple[Dict[str, Any], List[str]]:
        from alpha_research.signals.evaluate import require_traded_prices
        from alpha_research.signals.screen import (
            require_card_named,
            require_switch_declared,
        )

        m, bundle, scores, cfg, version = self._now_inputs()
        rules = cfg.screen_rules(version)
        try:
            require_card_named(m, rules)
            require_traded_prices(m, bundle)
            require_switch_declared(m, rules, bundle, scores)
        except ValueError as exc:
            return refused(version, str(exc)), []
        battery, fdr, checks, frame = self._evaluate(m, bundle, scores, rules, cfg)
        col = self._column(
            battery, fdr, checks, _verdict(checks), version, frame["net"]
        )
        return col, []

    def explain(self) -> List[Dict[str, Any]]:
        """``now`` with each single difference from the recorded rule set switched off."""
        from alpha_research.signals.evaluate import screen_rules_for

        m, bundle, scores, cfg, version = self._now_inputs()
        new, old = cfg.screen_rules(version), screen_rules_for(self.manifest)
        differ = [
            f.name
            for f in dataclasses.fields(new)
            if f.name != "version" and getattr(new, f.name) != getattr(old, f.name)
        ]
        variants = [("now, nothing switched off", ())]
        grouped = set()
        for label, names in SCREEN_GROUPS.items():
            hit = tuple(n for n in names if n in differ)
            grouped.update(hit)
            if hit:
                variants.append((f"without {label}", hit))
        variants += [(f"without {n}", (n,)) for n in differ if n not in grouped]
        g300 = tuple(n for n in differ if n in G300_SCREEN_FIELDS)
        variants.append(
            (
                "recorded set plus only the G300 rules",
                tuple(n for n in differ if n not in g300),
            )
        )
        out = []
        for label, names in variants:
            rules = dataclasses.replace(new, **{n: getattr(old, n) for n in names})
            if label.startswith(
                "recorded set plus"
            ):  # G300 added its rules to the recorded set
                rules = dataclasses.replace(old, **{n: getattr(new, n) for n in g300})
            mm = (
                m
                if rules.switch_rule is not None
                else m.model_copy(update={"switch": None})
            )
            try:
                battery, fdr, checks, frame = self._evaluate(
                    mm, bundle, scores, rules, cfg
                )
                col = as_today(
                    self._column(
                        battery,
                        fdr,
                        checks,
                        _verdict(checks),
                        rules.version,
                        frame["net"],
                    )
                )
            except Exception:
                col = column(
                    rule_set=rules.version, status="error", reason=_last_line()
                )
            out.append({"variant": label, "switched_off": list(names), **col})
        return out


# ---------------------------------------------------------------------------
# Conditional tests (they declare no rule set)
# ---------------------------------------------------------------------------


class ConditionTest:
    def __init__(self, case: Case, roots: Roots):
        self.case, self.roots = case, roots
        self.not_compared: List[str] = []
        self._kept: Optional[Tuple[Any, ...]] = None

    def caveats(self) -> List[str]:
        return []

    @property
    def spec(self):
        from alpha_research.signals.condition import load_condition_spec

        spec = load_condition_spec(self.case.spec_path)
        if spec.spec_hash() != self.case.spec_hash:
            raise ValueError("the spec file no longer gives the recorded hash")
        return spec

    def info(self) -> Dict[str, Any]:
        store = self.case.folder / "stages" / "manifest.json"
        entries = (_json(store) or {}).get("entries", [])
        return {
            "rule_set": None,
            "inputs": [
                e["name"].split(".")[0] for e in entries if e["stage"] == "01_data"
            ],
        }

    @staticmethod
    def _column(battery, fdr, checks, verdict, returns):
        p = battery["primary"]
        return column(
            rule_set=None,
            net_sharpe=((battery.get("raw") or {}).get("gated") or {}).get("sharpe"),
            statistic={
                "name": str(p.get("metric", "gated minus ungated")),
                "value": p.get("delta"),
                "t": p.get("tstat"),
                "p": p.get("p_one_sided"),
                "p_adjusted": fdr.get("bh_adjusted_p"),
            },
            gates=checks,
            verdict=verdict,
            gate_verdict=verdict,
            returns=returns,
        )

    def recorded(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        saved = json.loads((self.case.folder / "condition_eval.json").read_text())
        battery = {
            k: v for k, v in saved.items() if k not in CONDITION_META | set(RECORD_ONLY)
        }
        self.not_compared = [
            f"battery.{k}" for k in RECORD_ONLY if saved.get(k) is not None
        ]
        returns = _saved_series(self.case.folder, "returns_gated", "value")
        col = self._column(
            battery, saved["fdr"], saved["checks"], saved["verdict"], returns
        )
        return col, ScreenTest._record(
            battery, saved["fdr"], saved["checks"], saved["verdict"]
        )

    def _judge(self, battery, n_trials, returns):
        from alpha_research.signals.condition import condition_checks

        fdr = family_bh(
            self.roots, self.case, battery["primary"].get("p_one_sided"), n_trials
        )
        checks = _plain(condition_checks(battery["primary"], fdr))
        verdict = _verdict(checks)
        return (
            self._column(battery, fdr, checks, verdict, returns),
            ScreenTest._record(battery, fdr, checks, verdict),
        )

    def again(self) -> Tuple[Dict[str, Any], Dict[str, Any], str]:
        if SAVED_STAGE_IDEAS & set(self.case.ideas):
            col, record = self._saved()
            how = "from the saved data (one run only), so a data revision does not show"
        else:
            from alpha_research.research_pack.rerun import _replay

            r = _replay(self.case.spec_path)
            returns = next((v for s, n, v in r["items"] if n == "returns_gated"), None)
            col, record = self._judge(_plain(r["battery"]), r["n_trials"], returns)
            how = "from raw data"
        col["reason"] = how
        return col, record, how

    def _saved(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Today's code on the saved data, computed once."""
        if self._kept is None:
            from alpha_research.signals.condition import evaluate_book

            spec, parts = self.spec, {}
            battery = _plain(
                evaluate_book(spec, _saved_bundle(self.case.folder), parts=parts)
            )
            returns = parts["backtests"]["results"]["gated"].daily_returns
            self._kept = (*self._judge(battery, spec.n_trials, returns), returns)
        col, record, _ = self._kept
        return dict(col), record

    def control(self, theirs: Dict[str, Any]) -> List[Dict[str, Any]]:
        """The numbers only: the checks are today's rules, which ``now`` is there to show."""
        record = self._saved()[1]
        parts = ("battery", "fdr")
        return compare(
            {k: theirs[k] for k in parts}, {k: record[k] for k in parts}
        ) + stage_differences(
            self.case.folder, "05_portfolio", "returns_gated", self._kept[2]
        )

    def etfs_held_short(self) -> int:
        """In either saved book, with the gate and without it."""
        from alpha_research.research_pack.stages import StageStore

        store = StageStore(self.case.folder)
        names = ("weights_gated", "weights_ungated")
        return etfs_held_short([store.get("03_scores", n) for n in names])

    def now(self) -> Tuple[Dict[str, Any], List[str]]:
        col = self._saved()[0]
        col[
            "reason"
        ] = "a conditional test declares no rule set: today's checks on the saved data"
        return col, []

    def explain(self) -> List[Dict[str, Any]]:
        return [
            {
                "variant": "a conditional test declares no rule set: nothing to switch off"
            }
        ]


# ---------------------------------------------------------------------------
# Formal reviews
# ---------------------------------------------------------------------------


class _Rules:
    """The factory config with one review rule set replaced (--explain)."""

    def __init__(self, config, rules):
        self._config, self._rules = config, rules

    def review_rules(self, version: int):
        return self._rules

    def __getattr__(self, name: str) -> Any:
        return getattr(self._config, name)


def _indexed(frame: pd.DataFrame) -> pd.DataFrame:
    if "date" in frame.columns:
        frame = frame.set_index("date")
    frame.index = pd.to_datetime(frame.index)
    return frame


class ReviewTest:
    def __init__(self, case: Case, roots: Roots, price_loader=None, macro_loader=None):
        self.case, self.roots = case, roots
        self.price_loader, self.macro_loader = price_loader, macro_loader
        self.not_compared: List[str] = []
        self.pool_unnamed: List[str] = []

    @property
    def manifest(self):
        from alpha_research.backtests.strategies.manifest import load_manifest

        return load_manifest(self.case.folder / "manifest_snapshot.yaml")

    def info(self) -> Dict[str, Any]:
        m = self.manifest
        return {
            "rule_set": int(getattr(m, "gate_rules", 1) or 1),
            "inputs": [r.kind for r in getattr(m, "data_requirements", [])],
            "idea": m.strategy_id,
        }

    @staticmethod
    def _column(metrics, spanning, table, verdict, gate_verdict, rule_set, returns):
        gates = dict(table["gates"])
        for name, k in table["kills"].items():
            gates[f"kill: {name}"] = {**k, "passed": not k.get("breached")}
        return column(
            rule_set=rule_set,
            net_sharpe=metrics.get("sharpe_ratio"),
            statistic={
                "name": "annual alpha over the benchmarks",
                "value": (spanning or {}).get("alpha_annual"),
                "t": (spanning or {}).get("alpha_tstat"),
                "p": None,  # a review records no p-value: PSR and DSR are among its gates
                "p_adjusted": None,
                "equal_weight_net_sharpe": metrics.get("baseline_sharpe_ratio"),
            },
            gates=gates,
            verdict=verdict,
            gate_verdict=gate_verdict,
            returns=returns,
        )

    def recorded(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        from alpha_research.research_pack.review_pack import gate_table

        run = self.case.folder
        metrics, gates = _json(run / "metrics.json"), _json(run / "gates.json")
        # the review's verdict, and what gates and kills alone said before any limit
        verdict = (self.case.row or {}).get("verdict") or gates.get("verdict")
        gate_verdict = gates.get("gate_verdict") or gates.get("verdict")
        table = gate_table({"kills": {}, **gates, "verdict": gate_verdict})
        returns = None
        if (run / "daily_returns.parquet").exists():
            returns = _indexed(pd.read_parquet(run / "daily_returns.parquet")).iloc[
                :, 0
            ]
        col = self._column(
            metrics,
            _json(run / "spanning.json"),
            table,
            verdict,
            gate_verdict,
            self.info()["rule_set"],
            returns,
        )
        record = {"metrics": metrics, "gates": table, "verdict": verdict}
        battery = _json(run / "stats_battery.json")
        if battery:
            record["battery"] = battery
        return col, record

    def _pool_streams(self) -> Dict[str, pd.Series]:
        """The pool returns of the recorded alpha test, each from the run the record names.

        A record holds no run id. It holds the correlation of its daily returns with each
        pool strategy (``correlations.json``): the saved earlier run that gives that number
        back is the one the review used. No such run, or two different ones: the strategy
        is left out, and ``pool_unnamed`` and the column's reason say so. A record with no
        alpha test names no run for any pool strategy it lists.
        """
        folder = self.case.folder
        alpha_test = _json(folder / "spanning.json")
        names = (alpha_test or {}).get("regressors", [])
        named = (_json(folder / "correlations.json") or {}).get("pairwise") or {}
        out: Dict[str, pd.Series] = {}
        self.pool_unnamed = [] if alpha_test else sorted(named)
        for sid in (n.split(":", 1)[1] for n in names if n.startswith("pool:")):
            mine = _indexed(pd.read_parquet(folder / "daily_returns.parquet")).iloc[
                :, 0
            ]
            rows = query(
                self.roots.db,
                "select run_id from experiment_ledger where strategy_id = ? and created_at < ? "
                "order by created_at",
                (sid, (self.case.row or {}).get("created_at", "")),
            )
            found: List[pd.Series] = []
            for row in rows:
                path = (
                    self.roots.backtest_runs / row["run_id"] / "daily_returns.parquet"
                )
                if not path.exists():
                    continue
                other = _indexed(pd.read_parquet(path)).iloc[:, 0]
                # the engine's own correlation (review.pipeline._pool_correlations)
                corr = correlation_with_existing(mine, {sid: other})
                if same(named.get(sid), float(corr.loc["new_strategy", sid])):
                    if not any(other.equals(f) for f in found):
                        found.append(other)
            if len(found) == 1:
                out[sid] = found[0]
            else:
                self.pool_unnamed.append(sid)
        return out

    def pool_note(self) -> Optional[str]:
        """What the column says when the record does not name the pool run."""
        if not self.pool_unnamed:
            return None
        return (
            "the record names no one saved run of the pool strategy "
            f"{', '.join(self.pool_unnamed)}: the alpha is computed without it"
        )

    def window_info(self) -> Dict[str, Any]:
        start, end = self._window()
        note = None
        if not (self.case.folder / "data_lineage.json").exists():
            note = (
                "no data_lineage.json: the manifest's start and the last saved daily "
                "return. The run predates the research clock."
            )
        return {"start": start, "end": end, "note": note}

    def _window(self) -> Tuple[str, str]:
        lineage = _json(self.case.folder / "data_lineage.json")
        if lineage:
            return lineage["window"]["start"], lineage["window"]["research_end"]
        saved = _indexed(pd.read_parquet(self.case.folder / "daily_returns.parquet"))
        return str(self.manifest.backtest_start), str(saved.index.max().date())

    def _limits(
        self, manifest, config, weights, gate_verdict: str, forced: Sequence[str]
    ) -> Tuple[str, List[str]]:
        """The engine's verdict after what stands outside the gates, as ``run_review``
        orders it: tradability and research-only, then forced. Counts only, no names."""
        from alpha_research.review import pipeline as P
        from core.universe import HOLD_RULE_IN_ENGINE

        result = P._apply_compliance(
            {"verdict": gate_verdict},
            weights,
            P.review_registry(manifest, config),
            manifest,
        )
        check, verdict = result["compliance"], result["verdict"]
        limits = []
        if check.get("not_tradable"):
            n = len(check["not_tradable"])
            limits.append(f"instruments held that are not tradable: {n}")
        if check.get("short_etfs"):
            limits.append(f"ETFs held short: {len(check['short_etfs'])}")
        if check.get("passed") is None:
            limits.append("tradability could not be checked: no list")
        if check.get("hold_restricted") and not HOLD_RULE_IN_ENGINE:
            limits.append("a minimum hold that the engine does not enforce")
        if getattr(manifest, "research_only", False):
            limits.append("a research-only book")
        if forced:
            limits.extend(forced)
            if verdict not in ("NON_TRADABLE", "PROVISIONAL"):
                verdict = "FORCED"
        return verdict, limits

    def _judge(
        self, manifest, config, prices, rf, weights, up, forced: Sequence[str] = ()
    ) -> Dict[str, Any]:
        """The review engine's own steps on one set of prices and weights. No files, no pool."""
        from alpha_research.research_pack.review_pack import (
            _paper_kill_input,
            gate_table,
        )
        from alpha_research.review import pipeline as P
        from alpha_research.review.engine import run_weights_backtest
        from alpha_research.review.replay import run_replays

        run = self.case.folder
        cash = (
            {}
            if rf is None
            else {"cash_rate": rf, "financing_spread": config.financing_spread()}
        )
        shift, _, open_px, engine_kw = P.execution_setup(
            manifest, config, prices, up, cash
        )
        vectorized = run_weights_backtest(weights, up, **engine_kw(1.0))
        primary, _, _ = run_replays(
            weights,
            up,
            vectorized,
            config=config,
            cost_id=engine_kw.cost_model,
            bps=manifest.cost_model.bps,
            shift_bars=shift,
            open_prices=open_px,
            rf_daily=rf,
        )
        excess = (
            primary.excess_returns
            if primary.excess_returns is not None
            else primary.daily_returns
        )
        trial = _json(run / "trial_ledger.json")
        if trial is None:
            raise FileNotFoundError(
                f"{self.case.name} has no trial_ledger.json: the number of trials the "
                "review deflated by is unknown"
            )
        battery = P.stats_battery(
            excess,
            manifest,
            primary.metrics["sharpe_ratio"],
            n_trials_effective=trial.get("n_trials_effective") or manifest.n_trials,
            config=config,
        )
        cost_rows = P.cost_sensitivity(weights, up, manifest, engine_kw=engine_kw)
        rules = config.review_rules(int(getattr(manifest, "gate_rules", 1) or 1))
        baseline = P.review_equal_weight(
            rules, weights, up, manifest.rebalance.frequency, engine_kw(1.0)
        )
        bench = None
        if manifest.benchmark and manifest.benchmark in prices.columns:
            bench = (
                prices[manifest.benchmark].ffill().pct_change(fill_method=None).dropna()
            )
        spanning = P._spanning(excess, bench, baseline, self._pool_streams(), rf)
        drawdown = None
        if rules.drawdown_rule == "relative_long_only":
            drawdown = P.review_drawdown(
                manifest, config, weights, primary, baseline, bench
            )
        gates = P.evaluate_gates(
            manifest,
            battery,
            cost_rows,
            _json(run / "correlations.json"),
            metrics=primary.metrics,
            config=config,
            spanning=spanning,
            paper=_paper_kill_input(run, primary),
            drawdown=drawdown,
        )
        metrics = {
            **primary.metrics,
            "baseline_sharpe_ratio": baseline.metrics["sharpe_ratio"],
            "vectorized_sharpe_ratio": vectorized.metrics["sharpe_ratio"],
        }
        table = _plain(gate_table(gates))
        verdict, limits = self._limits(
            manifest, config, weights, table["verdict_from_gates"], forced
        )
        return {
            "metrics": _plain(metrics),
            "spanning": _plain(spanning),
            "table": table,
            "verdict": verdict,
            "limits": limits,
            "battery": _plain(battery),
            "returns": primary.daily_returns,
        }

    def _result_column(self, r: Dict[str, Any], rule_set: int) -> Dict[str, Any]:
        return self._column(
            r["metrics"],
            r["spanning"],
            r["table"],
            r["verdict"],
            r["table"]["verdict_from_gates"],
            rule_set,
            r["returns"],
        )

    @staticmethod
    def _record(r: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "metrics": r["metrics"],
            "gates": r["table"],
            "battery": r["battery"],
            "verdict": r["verdict"],
        }

    def recomputed_only(self, theirs: Dict[str, Any], mine: Dict[str, Any]):
        """A review saves more metrics than the replayed steps make: leave those out and
        list them."""
        out, skipped = dict(theirs), []
        for part in ("metrics", "battery"):
            if part in theirs:
                have = mine.get(part) or {}
                skipped += [
                    f"{part}.{k}" for k in sorted(set(theirs[part]) - set(have))
                ]
                out[part] = {k: v for k, v in theirs[part].items() if k in have}
        self.not_compared = skipped
        return out

    def again(self) -> Tuple[Dict[str, Any], Dict[str, Any], str]:
        from alpha_research.factory.config import load_factory_config
        from alpha_research.quant_data.qc import run_price_qc
        from alpha_research.review import pipeline as P

        manifest, config = self.manifest, load_factory_config()
        start, end = self._window()
        data = P.load_review_data(
            manifest,
            config,
            start=start,
            end=end,
            price_loader=self.price_loader or P.default_price_loader,
            macro_loader=self.macro_loader or P.default_macro_loader,
        )
        prices = data["prices"]
        forced = []
        if data["missing_inputs"]:
            n = len(data["missing_inputs"])
            forced.append(f"forced: declared inputs returned no data: {n}")
        if run_price_qc(
            prices,
            start=start,
            end=str(prices.index.max().date()),
            inception=prices.attrs.get("inception"),
        ).failed:
            forced.append("forced: the data QC fails")
        weights, up, _ = P.review_weights(manifest, prices, data["macro"])
        r = self._judge(manifest, config, prices, data["rf_daily"], weights, up, forced)
        col = self._result_column(r, self.info()["rule_set"])
        # an alpha test the record holds: say it when its pool run cannot be told
        tested = (self.case.folder / "spanning.json").exists()
        note = self.pool_note() if tested else None
        col["reason"] = "; ".join(x for x in ("from raw data", note) if x)
        col["limits"] = r["limits"]
        return col, self._record(r), "from raw data"

    def _delay_bars(self) -> int:
        """Bars between a target and the position of a run that saved no open prices."""
        from alpha_research.backtests.strategies.manifest import ExecutionConvention

        m = self.manifest
        if m.futures_roots:
            return ExecutionConvention.T1_CLOSE.shift_bars
        return m.rebalance.execution_convention.shift_bars

    def _open_fills(self) -> bool:
        from alpha_research.backtests.strategies.manifest import ExecutionConvention

        m = self.manifest
        convention = m.rebalance.execution_convention
        return not m.futures_roots and convention is ExecutionConvention.T1_OPEN

    def caveats(self) -> List[str]:
        """What the recorded run did not save, so the saved inputs cannot stand for it."""
        prices, rf, _, _ = self._saved_inputs()
        out = []
        if self._open_fills() and prices.attrs.get("open") is None:
            out.append("no open prices were saved: fills approximated by a 2-bar shift")
        if rf is None:
            out.append("no cash rate was saved")
        self._pool_streams()
        if self.pool_unnamed:
            out.append(self.pool_note())
        return out

    def _forced_of_record(self) -> List[str]:
        n = len(
            (_json(self.case.folder / "gates.json") or {}).get("forced_reasons", [])
        )
        if not n:
            return []
        return [f"forced in the recorded run, on the same saved data: {n}"]

    def control(self, theirs: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Do the saved prices and weights, which ``now`` reads, give the record back?
        Under the recorded rule set; the limits are today's and are left out."""
        from alpha_research.factory.config import load_factory_config

        prices, rf, weights, up = self._saved_inputs()
        r = self._judge(self.manifest, load_factory_config(), prices, rf, weights, up)
        mine = self._record(r)
        theirs = self.recomputed_only(theirs, mine)
        parts = [k for k in ("metrics", "gates", "battery") if k in theirs]
        moved = compare({k: theirs[k] for k in parts}, {k: mine[k] for k in parts})
        path = self.case.folder / "daily_returns.parquet"
        if path.exists():
            saved = _indexed(pd.read_parquet(path)).iloc[:, 0].rename("value")
            moved += frame_differences(
                "daily_returns.parquet", saved, r["returns"].rename("value")
            )
        return moved

    def _saved_inputs(self):
        """The prices, cash rate and target weights the recorded review saved. A review
        with no stages saved only the positions, which already carry the execution
        delay: the targets are those positions taken back by the delay."""
        run = self.case.folder
        staged = (run / "stages" / "01_data").is_dir()
        base = run / "stages" / "01_data" if staged else run
        prices = _indexed(pd.read_parquet(base / "prices.parquet"))
        rf = None
        if staged:
            if self._open_fills() and not (base / "opens.parquet").exists():
                raise FileNotFoundError(
                    f"{self.case.name} fills at the next open and saved stages without "
                    "opens.parquet"
                )
            if (base / "opens.parquet").exists():
                prices.attrs["open"] = _indexed(pd.read_parquet(base / "opens.parquet"))
            frame = _indexed(pd.read_parquet(base / "rf_daily.parquet"))
            rf = frame.iloc[:, 0]
            weights = pd.read_parquet(
                run / "stages" / "03_scores" / "target_weights.parquet"
            )
        else:
            held = _indexed(pd.read_parquet(run / "weights.parquet"))
            weights = held.reindex(prices.index).shift(-self._delay_bars())
        up = prices[[c for c in self.manifest.universe if c in prices.columns]]
        return prices, rf, _indexed(weights), up

    def etfs_held_short(self) -> int:
        """In the saved target weights."""
        weights = self._saved_inputs()[2]
        return etfs_held_short([weights], self.manifest.futures_roots)

    def _today_manifest(self, config):
        """The recorded manifest under today's gate rules and today's universe rules."""
        return self.manifest.model_copy(
            update={
                "gate_rules": config.review_rules_version(),
                "universe_rules": config.universe_version(),
            }
        )

    def now(self) -> Tuple[Dict[str, Any], List[str]]:
        from alpha_research.factory.config import load_factory_config

        config = load_factory_config()
        version = config.review_rules_version()
        manifest = self._today_manifest(config)
        prices, rf, weights, up = self._saved_inputs()
        r = self._judge(
            manifest, config, prices, rf, weights, up, self._forced_of_record()
        )
        col = self._result_column(r, version)
        col["reason"] = "saved prices and target weights"
        return col, r["limits"]

    def explain(self) -> List[Dict[str, Any]]:
        from alpha_research.factory.config import load_factory_config

        config = load_factory_config()
        version = config.review_rules_version()
        new = config.review_rules(version)
        old = config.review_rules(self.info()["rule_set"])
        manifest = self._today_manifest(config)
        prices, rf, weights, up = self._saved_inputs()
        differ = [
            f.name
            for f in dataclasses.fields(new)
            if f.name != "version" and getattr(new, f.name) != getattr(old, f.name)
        ]
        dd = tuple(
            n
            for n in differ
            if n in ("drawdown_rule", "drawdown_reference", "max_excess_drawdown")
        )
        variants = [("now, nothing switched off", new, ())]
        groups = [("the relative drawdown rule", dd)] + [
            (n, (n,)) for n in differ if n not in dd
        ]
        for label, names in groups:
            if names:
                rules = dataclasses.replace(new, **{n: getattr(old, n) for n in names})
                variants.append((f"without {label}", rules, names))
        if "equal_weight_baseline" in differ:
            rules = dataclasses.replace(
                old, equal_weight_baseline=new.equal_weight_baseline
            )
            keep = tuple(n for n in differ if n != "equal_weight_baseline")
            variants.append(("recorded set plus only the G300 rule", rules, keep))
        out = []
        for label, rules, names in variants:
            try:
                r = self._judge(
                    manifest,
                    _Rules(config, rules),
                    prices,
                    rf,
                    weights,
                    up,
                    self._forced_of_record(),
                )
                col = as_today(
                    self._result_column(r, rules.version), limits=r["limits"]
                )
            except Exception:
                col = column(
                    rule_set=rules.version, status="error", reason=_last_line()
                )
            out.append({"variant": label, "switched_off": list(names), **col})
        return out


TESTS: Dict[str, Callable[[Case, Roots], Any]] = {
    "screen": ScreenTest,
    "condition": ConditionTest,
    "review": ReviewTest,
}


# ---------------------------------------------------------------------------
# One test, one file
# ---------------------------------------------------------------------------


def _last_line() -> str:
    return traceback.format_exc().strip().splitlines()[-1]


def _write(path: Path, payload: Any) -> None:
    """In one step: a half-written file is never taken for a finished one."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1, sort_keys=False) + "\n")
    os.replace(tmp, path)


def record_stamp(case: Case) -> str:
    """One hash of what a result was made from and git does not carry: the saved run's
    files, its ledger row and the local tradable list."""
    from core import universe

    h = hashlib.sha256(json.dumps(case.row, sort_keys=True, default=str).encode())
    files = sorted(p for p in case.folder.rglob("*") if p.is_file())
    for path in [*files, Path(universe.LOCAL_LIST_PATH)]:
        h.update(f"{path.name}:{_sha(path)}".encode())
    return h.hexdigest()


def _blank(
    case: Case, commit: Dict[str, Any], spec_now: str, stamp: str
) -> Dict[str, Any]:
    return {
        "test": case.name,
        "kind": case.kind,
        "idea": case.ideas,
        "ledger_row": (case.row or {}).get("id"),
        "recorded_rule_set": None,
        "clock": case.clock,
        "window": None,
        "vendor": bool(VENDOR_IDEAS & set(case.ideas)),
        SHORT_FIELD: None,
        "spec_hash": spec_now,
        "inputs_stamp": stamp,
        "code": commit,
        "columns": {},
        "again_how": None,
        "differs_from_record": [],
        "not_compared": [],
        "for_owner": False,
        "for_owner_why": [],
        "data_files": [],
        "seconds": None,
        "error": None,
    }


def run_case(
    case: Case, roots: Roots, out: Path, commit: Dict[str, Any], spec_now: str
) -> Dict[str, Any]:
    started = time.time()
    record = _blank(case, commit, spec_now, record_stamp(case))
    columns = record["columns"]

    def step(label: str, fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception:
            line = f"{label}: {_last_line()}"
            columns.setdefault(
                label, column(rule_set=None, status="error", reason=line)
            )
            record["error"] = record["error"] or line

    with track_reads() as files:
        kept: Dict[str, Any] = {}

        def load() -> None:
            test = kept["test"] = TESTS[case.kind](case, roots)
            info = test.info()
            record["recorded_rule_set"] = info["rule_set"]
            if info.get("idea") and not record["idea"]:
                record["idea"] = [info["idea"]]
            if any(str(k).startswith(VENDOR_INPUTS) for k in info["inputs"]):
                record["vendor"] = True
            if case.spec_path and (case.spec_path.parent / "WITHHELD.md").exists():
                record["vendor"] = True
            if case.kind == "review":
                record["window"] = test.window_info()

        def recorded() -> None:
            columns["recorded"], kept["record"] = kept["test"].recorded()
            record["not_compared"] = list(kept["test"].not_compared)

        def again() -> None:
            col, mine, record["again_how"] = kept["test"].again()
            columns["again"] = col
            theirs = kept.get("record")
            if theirs is None:
                return
            if case.kind == "review":  # only what the replay recomputes is compared
                theirs = kept["test"].recomputed_only(theirs, mine)
                record["not_compared"] = list(kept["test"].not_compared)
            record["differs_from_record"] = compare(theirs, mine)

        def now() -> None:
            record[SHORT_FIELD] = kept["test"].etfs_held_short()
            col, limits = kept["test"].now()
            col = as_today(col, columns.get("recorded"), limits)
            col.update(comparable=False, control=None)  # until the control has run
            columns["now"] = col
            theirs = kept.get("record")
            moved = None if theirs is None else kept["test"].control(theirs)
            mark_comparable(col, moved, kept["test"].caveats())

        step("load", load)
        if "test" in kept:
            columns.pop("load", None)
            step("recorded", recorded)
            step("again", again)
            step("now", now)
    paths = set(files)
    for name in (
        "signal_eval.json",
        "condition_eval.json",
        "spec.json",
        "metrics.json",
        "gates.json",
    ):
        paths.add(str(case.folder / name))
    record["data_files"] = _file_rows(paths)
    if any(v in f["path"].lower() for f in record["data_files"] for v in VENDOR_PATHS):
        record["vendor"] = True
    theirs = columns.get("recorded") or {}
    mine = columns.get("again") or {}
    why = record["for_owner_why"]
    if theirs.get("status") == "ok" and mine.get("status") == "ok":
        if _outcome(mine) != _outcome(theirs):
            why.append("again")
    if (columns.get("now") or {}).get("outcome_differs"):
        why.append("now")
    record["for_owner"] = bool(why)
    record["seconds"] = round(time.time() - started, 1)
    record = _plain(record)
    _write(out / f"{case.name}.json", record)
    return record


def _saved_result(out: Path, case: Case) -> Optional[Dict[str, Any]]:
    try:
        return json.loads((out / f"{case.name}.json").read_text())
    except (OSError, ValueError):
        return None


def _current(
    saved: Dict[str, Any], case: Case, commit: Dict[str, Any], spec_now: str
) -> bool:
    """Made by this code, from this spec and record, on files that have not changed."""
    code = saved.get("code") or {}
    if code.get("dirty") or commit.get("dirty"):
        return False
    if not commit.get("commit") or code.get("commit") != commit.get("commit"):
        return False
    if saved.get("spec_hash") != spec_now:
        return False
    if saved.get("inputs_stamp") != record_stamp(case):
        return False
    return all(_file_rows([f["path"]]) == [f] for f in saved.get("data_files") or [])


def finished(
    out: Path, case: Case, commit: Dict[str, Any], spec_now: str
) -> Optional[Dict[str, Any]]:
    """The saved result, when it is current and ran through."""
    saved = _saved_result(out, case)
    if not saved or saved.get("error"):
        return None
    return saved if _current(saved, case, commit, spec_now) else None


def _word(col: Optional[Dict[str, Any]]) -> str:
    verdict, gates = (col or {}).get("verdict") or "-", (col or {}).get("gate_verdict")
    return f"{verdict} (gates {gates})" if gates and gates != verdict else verdict


def _today_words(col: Optional[Dict[str, Any]]) -> str:
    """The ``now`` column in words that cannot be read as a verdict."""
    col = col or {}
    if col.get("status") == "refused":
        text = REFUSED
    elif col.get("status") == "ok":
        all_pass = col.get("gates_today") == "all pass"
        text = "gates would all pass" if all_pass else "gates would not all pass"
        if col.get("limits"):
            text += ", and a limit outside the gates applies"
        text += " (not a verdict)"
    else:
        return "did not run"
    return text + (" [not comparable]" if col.get("comparable") is False else "")


def line(record: Dict[str, Any], kept: bool = False) -> str:
    """One printed line: words and counts only, no number of the test."""
    cols = record.get("columns", {})
    text = (
        f"{record['test']} [{record['kind']}] recorded={_word(cols.get('recorded'))} "
        f"again={_word(cols.get('again'))} "
        f"differs={len(record.get('differs_from_record', []))}"
    )
    text += f" {record.get('seconds')}s" + (" (kept)" if kept else "")
    text += f" | now: {_today_words(cols.get('now'))}"
    if record.get("for_owner"):
        text += f" FOR THE OWNER ({', '.join(record['for_owner_why'])})"
    if record.get("error"):
        error = record["error"]
        text += " ERROR " + (
            error.split(":")[0] if record.get("vendor") else error[:200]
        )
    return text


def summarize(
    out: Path,
    cases: Sequence[Case],
    left: Sequence[str],
    commit: Dict[str, Any],
    spec_now: Dict[str, str],
    written: Iterable[str] = (),
) -> Dict[str, Any]:
    """``summary.json``, built from the single files only. A file counts when this run
    wrote it, or when it is current (``_current``): any other is ``stale``."""
    written = set(written)
    rows, errors, not_run, stale, done = [], [], [], [], []
    for case in cases:
        head = {"test": case.name, "kind": case.kind}
        r = _saved_result(out, case)
        if r is None:
            rows.append({**head, "not_run": True})
            not_run.append(case.name)
            continue
        if case.name not in written and not _current(
            r, case, commit, spec_now[case.name]
        ):
            rows.append({**head, "stale": True, "code": r.get("code")})
            stale.append(case.name)
            continue
        (errors if r.get("error") else done).append(case.name)
        keys = (
            "idea",
            "ledger_row",
            "recorded_rule_set",
            "clock",
            "window",
            "vendor",
            SHORT_FIELD,
            "for_owner",
            "for_owner_why",
            "seconds",
            "error",
            "code",
            "columns",
        )
        rows.append(
            {
                **head,
                **{k: r.get(k) for k in keys},
                "n_differs_from_record": len(r.get("differs_from_record", [])),
            }
        )
    good = [r for r in rows if r["test"] in done]
    summary = {
        "code": commit,
        "tolerance": {"relative": REL_TOL, "absolute": ABS_TOL},
        "listed": len(cases),
        "done": len(done),
        "could_not_run": [
            r["test"] for r in rows if r["test"] in {*errors, *not_run, *stale}
        ],
        "errors": errors,
        "not_run": not_run,
        "stale": stale,
        "for_owner": [r["test"] for r in good if r["for_owner"]],
        "not_comparable": [
            r["test"]
            for r in good
            if (r["columns"].get("now") or {}).get("comparable") is False
        ],
        "differs_from_record": [r["test"] for r in good if r["n_differs_from_record"]],
        "left_out": list(left),
        "rows": rows,
    }
    _write(out / "summary.json", summary)
    return summary


def require_outside_record(out: Path, roots: Roots) -> None:
    """Refuse an ``--out`` inside the record, a spec folder or the data lake."""
    here = Path(out).resolve()
    barred = [roots.signal_runs, roots.backtest_runs, roots.specs, roots.conditions]
    for base in (repo_root(), shared_path()):
        barred += [
            base / "data_lake",
            base / "data" / "signal_runs",
            base / "data" / "backtest_runs",
            base / "alpha_research" / "research",
        ]
    for folder in (Path(b).resolve() for b in barred):
        if here == folder or folder in here.parents:
            raise ValueError(
                f"--out {out} lies inside {folder}: choose a folder of its own"
            )


def _select(cases: List[Case], only: Optional[Sequence[str]]) -> List[Case]:
    if not only:
        return cases
    unknown = [i for i in only if not any(i == c.name or i in c.ideas for c in cases)]
    if unknown:
        raise ValueError(f"no recorded test called {', '.join(unknown)}")
    return [c for c in cases if c.name in only or set(c.ideas) & set(only)]


def run(
    out: Path,
    *,
    only: Optional[Sequence[str]] = None,
    workers: int = 1,
    fresh: bool = False,
    roots: Optional[Roots] = None,
    commit: Optional[Dict[str, Any]] = None,
    echo: Callable[[str], None] = print,
) -> int:
    from alpha_research.research_pack.stages import code_commit

    roots = roots or Roots.default()
    commit = commit or code_commit()
    cases, left = list_cases(roots)
    chosen = _select(cases, only)
    out = Path(out)
    require_outside_record(out, roots)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").unlink(missing_ok=True)  # a killed run leaves none behind
    errors = 0
    todo = []
    hashes = {c.name: spec_hash_now(c) for c in cases}
    written = []
    for case in chosen:
        saved = None if fresh else finished(out, case, commit, hashes[case.name])
        if saved:
            echo(line(saved, kept=True))
        else:
            todo.append((case, hashes[case.name]))

    def results() -> Iterator[Dict[str, Any]]:
        if workers <= 1:
            for case, spec_now in todo:
                yield run_case(case, roots, out, commit, spec_now)
            return
        with ProcessPoolExecutor(max_workers=workers) as pool:
            jobs = {pool.submit(run_case, c, roots, out, commit, s): c for c, s in todo}
            for job in as_completed(jobs):
                try:
                    yield job.result()
                except Exception:  # the worker itself died: say so in its file
                    case = jobs[job]
                    spec_now = hashes[case.name]
                    record = _blank(case, commit, spec_now, record_stamp(case))
                    record["error"] = f"worker died: {_last_line()}"
                    _write(out / f"{case.name}.json", record)
                    yield record

    for record in results():
        written.append(record["test"])
        errors += bool(record.get("error"))
        echo(line(record))
    summary = summarize(out, cases, left, commit, hashes, written)
    echo(
        f"{summary['done']} of {summary['listed']} listed tests saved in {out}; "
        f"for the owner {len(summary['for_owner'])}, "
        f"not comparable {len(summary['not_comparable'])}, "
        f"could not run {len(summary['could_not_run'])} "
        f"(errors {len(summary['errors'])}, not run {len(summary['not_run'])}, "
        f"stale {len(summary['stale'])}), left out {len(left)}"
    )
    return 1 if errors else 0


def explain(
    out: Path,
    name: str,
    *,
    roots: Optional[Roots] = None,
    echo: Callable[[str], None] = print,
) -> int:
    """One test's ``now`` column again with each difference of its rule set switched off."""
    from alpha_research.research_pack.stages import code_commit

    roots = roots or Roots.default()
    cases = _select(list_cases(roots)[0], [name])
    out = Path(out)
    require_outside_record(out, roots)
    out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for case in cases:
        try:
            variants = TESTS[case.kind](case, roots).explain()
        except Exception:
            echo(f"{case.name}: ERROR {_last_line()}")
            failed += 1
            continue
        _write(
            out / f"{case.name}.explain.json",
            {"test": case.name, "code": code_commit(), "variants": variants},
        )
        for v in variants:
            failed += v.get("status") == "error"
            said = _today_words(v) if v.get("status") else v.get("reason") or ""
            if v.get("status") == "error":
                said = v.get("reason")
            echo(f"{case.name}: {v['variant']}: {said}")
    return 1 if failed else 0


def main(args: argparse.Namespace) -> int:
    out = args.out or repo_root() / "data" / "rerun_all"
    try:
        if args.explain:
            return explain(out, args.explain)
        return run(out, only=args.only, workers=args.workers, fresh=args.fresh)
    except ValueError as exc:
        print(f"rerun-all: {exc}")
        return 2
