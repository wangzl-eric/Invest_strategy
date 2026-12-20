"""Pre-trial spec check, "Check A" of UP-15 (decision DX29, 2026-11-11).

A second agent with a fresh context reads the spec, the signal function it names and the
IDEAS card, works through a fixed checklist (``CHECKLIST``) and writes ``precheck.json``
beside the spec. A **recorded** quick screen or conditional screen refuses to run unless
that file says ``clear`` for the spec as it is now:

* ``spec_hash`` equals the spec's current ``spec_hash()`` (what it computes and how it
  is judged);
* ``n_trials`` equals the spec's declared ``n_trials`` (outside the spec hash, but the
  checker judged it);
* ``spec_sha256`` equals the sha256 of the spec file's bytes when the run is started from
  a file, so any later edit (thesis, header) needs a new check.

On ``hold`` the trial is not spent. The checker's authority is "hold, never rewrite": it
never edits a spec, re-runs a test or changes a verdict; a corrected spec is a new spec
(and the variant counts in ``n_trials``). Unrecorded dry runs (``record=False``) need no
pre-check.

    python -m alpha_research.signals precheck write <spec> --findings findings.json
    python -m alpha_research.signals precheck show <spec>

``write`` computes the hash, sha256 and commit itself (the checker never types them),
derives ``clear`` / ``hold`` from the findings, and refuses ``clear`` for a spec that is
not committed, unmodified and pushed. The procedure is ``.claude/skills/spec-check``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

SCHEMA_VERSION = 3
PRECHECK_FILE = "precheck.json"
# The fixed checklist (uplift plan §8.6). Every item must be answered in every pre-check. A file
# keeps the list of the schema it was written under.
CHECKLIST_V1 = (
    "look_ahead",  # PIT inputs, truncation test covers the function, nothing pre-shifted
    "n_trials",  # family's specs in the ledger + variants named + forks
    "thesis_match",  # horizon, ts/xs, universe, baseline, one-sign check vs the thesis
    "prior_power",  # a written prior with its source and a power estimate
    "live_sources",  # live / frozen status of each input, frozen ones listed
    "committed",  # spec committed, unmodified and pushed
)
# Schema 2 (UP-21, DX42, 2026-11-30): item 7 ``eda`` — the card's EDA exists, its plan was
# committed first, it covers the chain and failure conditions, and its P7 looks are counted
# (``python -m knowledge.shared.eda check <card> --spec <spec>``; ``ok`` with "not required"
# for cards before IDEA-063 and for method cards). Schema-1 files keep the six items.
CHECKLIST_V2 = CHECKLIST_V1 + ("eda",)
# Schema 3 (DX165, 2026-12-21): the computed pass chance is abolished. Item 4 is the economic
# case: the thesis is specific enough to be wrong, the chain who -> pressure -> trace -> returns
# is written, and the checker says in one line whether an informed sceptic would call it
# economically supported. "no" is a hold.
CHECKLIST = tuple(
    "economic_case" if item == "prior_power" else item for item in CHECKLIST_V2
)
_SUPPORTED = re.compile(r"\bEconomically supported: (yes|no)\b", re.I)
_REASON_MIN = 10  # letters after the answer; only tells a reason from none at all
# From the decision on, a check under an older schema (no economic case) clears nothing.
# The recorded ones were written before it (the last on 2026-12-10).
ECONOMIC_CASE_SINCE = datetime(2026, 12, 20, 16, 0, tzinfo=timezone.utc)  # 12-21 SGT


def checklist_for(schema_version: int) -> tuple:
    """The items a pre-check of this schema version must answer."""
    if schema_version < 2:
        return CHECKLIST_V1
    return CHECKLIST_V2 if schema_version < 3 else CHECKLIST


class PrecheckError(RuntimeError):
    """Base: a recorded trial without a valid ``clear`` pre-check."""


class PrecheckMissing(PrecheckError):
    """No pre-check exists for the spec."""


class PrecheckRefused(PrecheckError):
    """A pre-check exists but does not clear the spec as it is now."""


class Finding(BaseModel):
    item: Literal[CHECKLIST + ("prior_power",)]  # type: ignore[valid-type]
    result: Literal["ok", "note", "hold"]
    detail: str

    @field_validator("detail")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError(
                "a finding needs a detail (what was checked, what was found)"
            )
        return v.strip()

    @model_validator(mode="after")
    def _economic_case_is_answered(self) -> "Finding":
        if self.item != "economic_case":
            return self
        answers = {a.lower() for a in _SUPPORTED.findall(self.detail)}
        if len(answers) != 1:
            raise ValueError(
                "economic_case answers one line: 'Economically supported: yes' or "
                "'Economically supported: no', with the reason (DX165)"
            )
        reason = self.detail[_SUPPORTED.search(self.detail).end() :]  # type: ignore[union-attr]
        if len(re.findall(r"\w", reason)) < _REASON_MIN:
            raise ValueError(
                "economic_case gives the reason after its answer: who has a reason to "
                "keep paying, or why nobody has (DX165)"
            )
        if answers == {"no"} and self.result != "hold":
            raise ValueError("'Economically supported: no' is a hold (DX165)")
        return self


class Precheck(BaseModel):
    schema_version: int = SCHEMA_VERSION
    spec_path: str = ""  # repo-relative where known
    spec_kind: Literal["signal", "condition"]
    spec_id: str
    spec_hash: str
    spec_sha256: str = ""  # bytes of the spec file the checker read
    n_trials: int
    commit: str
    pushed: bool
    checker_session: str
    checked_at: str
    status: Literal["clear", "hold"]
    findings: List[Finding] = Field(default_factory=list)

    @model_validator(mode="after")
    def _consistent(self) -> "Precheck":
        answered = {f.item for f in self.findings}
        missing = [i for i in checklist_for(self.schema_version) if i not in answered]
        if missing:
            raise ValueError(f"checklist items without a finding: {missing}")
        extra = sorted(answered - set(checklist_for(self.schema_version)))
        if extra:
            raise ValueError(
                f"not on the checklist of schema {self.schema_version}: {extra}"
            )
        holds = [f.item for f in self.findings if f.result == "hold"]
        if self.status == "clear" and holds:
            raise ValueError(f"status 'clear' with hold findings: {holds}")
        if self.status == "hold" and not holds:
            raise ValueError("status 'hold' needs at least one hold finding")
        if not self.checker_session.strip():
            raise ValueError("checker_session must not be empty")
        return self

    @property
    def holds(self) -> List[Finding]:
        return [f for f in self.findings if f.result == "hold"]


# ---------------------------------------------------------------------------
# Spec identity
# ---------------------------------------------------------------------------


def precheck_path(spec_path: Union[str, Path]) -> Path:
    """``precheck.json`` beside the spec."""
    return Path(spec_path).parent / PRECHECK_FILE


def file_sha256(path: Union[str, Path]) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_spec(spec_path: Union[str, Path]):
    """A ``signal.yaml`` → SignalManifest, a ``condition.yaml`` → ConditionSpec."""
    raw = yaml.safe_load(Path(spec_path).read_text()) or {}
    if isinstance(raw, dict) and "condition_id" in raw:
        from alpha_research.signals.condition import load_condition_spec

        return load_condition_spec(spec_path)
    from alpha_research.signals.spec import load_signal_manifest

    return load_signal_manifest(spec_path)


def spec_identity(
    spec: Any, spec_path: Optional[Union[str, Path]] = None
) -> Dict[str, Any]:
    """Kind, id, spec hash, n_trials (and file sha256 when the path is known)."""
    is_condition = hasattr(spec, "condition_id")
    ident = {
        "spec_kind": "condition" if is_condition else "signal",
        "spec_id": spec.condition_id if is_condition else spec.signal_id,
        "spec_hash": spec.spec_hash(),
        "n_trials": spec.n_trials,
        "spec_sha256": file_sha256(spec_path) if spec_path is not None else "",
    }
    return ident


def make_precheck(
    spec: Any,
    findings: List[Union[Finding, Dict[str, Any]]],
    *,
    checker_session: str,
    commit: str,
    pushed: bool,
    spec_path: Optional[Union[str, Path]] = None,
    checked_at: Optional[str] = None,
) -> Precheck:
    """Build (and validate) a pre-check; status is ``hold`` iff any finding holds."""
    found = [
        f if isinstance(f, Finding) else Finding.model_validate(f) for f in findings
    ]
    status = "hold" if any(f.result == "hold" for f in found) else "clear"
    return Precheck(
        spec_path=_rel(spec_path) if spec_path is not None else "",
        commit=commit,
        pushed=pushed,
        checker_session=checker_session,
        checked_at=checked_at
        or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        status=status,
        findings=found,
        **spec_identity(spec, spec_path),
    )


def load_precheck(path: Union[str, Path]) -> Precheck:
    path = Path(path)
    if not path.exists():
        raise PrecheckMissing(f"no pre-check at {path}")
    try:
        return Precheck.model_validate_json(path.read_text())
    except ValueError as exc:
        raise PrecheckRefused(f"{path} is not a valid pre-check: {exc}") from None


# ---------------------------------------------------------------------------
# The gate
# ---------------------------------------------------------------------------


def _before_economic_case(checked_at: str) -> bool:
    """True for a check made before DX165. A date that cannot be read is not before it."""
    try:
        when = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when < ECONOMIC_CASE_SINCE


def require_clear(
    spec: Any,
    *,
    spec_path: Optional[Union[str, Path]] = None,
    precheck: Optional[Union[Precheck, str, Path]] = None,
) -> Precheck:
    """Return the ``clear`` pre-check for ``spec`` as it is now, or raise PrecheckError.

    ``precheck`` (an object or a path) overrides the file beside ``spec_path``. A spec
    passed in memory, with neither, cannot be checked and is refused.
    """
    if precheck is None:
        if spec_path is None:
            raise PrecheckMissing(
                "a recorded trial of an in-memory spec needs precheck= (or run it from its "
                "file, with precheck.json beside it)"
            )
        precheck = precheck_path(spec_path)
    pc = precheck if isinstance(precheck, Precheck) else load_precheck(precheck)
    ident = spec_identity(spec, spec_path)
    name = f"{ident['spec_kind']} {ident['spec_id']}"
    if pc.status != "clear":
        reasons = "; ".join(f"{f.item}: {f.detail}" for f in pc.holds)
        raise PrecheckRefused(
            f"{name}: the pre-check is on hold ({reasons}). The trial is not spent; a "
            "corrected spec is a new spec and needs its own pre-check"
        )
    if pc.schema_version < 3 and not _before_economic_case(pc.checked_at):
        raise PrecheckRefused(
            f"{name}: the pre-check has schema {pc.schema_version}, without the economic "
            f"case, and is dated {pc.checked_at or '-'}; since DX165 (2026-12-21) a check "
            "answers it. Write a new one"
        )
    if pc.spec_hash != ident["spec_hash"]:
        raise PrecheckRefused(
            f"{name}: the pre-check cleared spec {pc.spec_hash[:12]}, but the spec is now "
            f"{ident['spec_hash'][:12]}; a changed spec needs a new pre-check"
        )
    if pc.n_trials != ident["n_trials"]:
        raise PrecheckRefused(
            f"{name}: the pre-check cleared n_trials {pc.n_trials}, the spec now declares "
            f"{ident['n_trials']}; re-check it"
        )
    if spec_path is not None and pc.spec_sha256 != ident["spec_sha256"]:
        raise PrecheckRefused(
            f"{name}: the spec file changed after its pre-check (sha256 "
            f"{pc.spec_sha256[:12] or '-'} → {ident['spec_sha256'][:12]}); re-check it"
        )
    return pc


# ---------------------------------------------------------------------------
# Writing (the checker's only output)
# ---------------------------------------------------------------------------


def _git(*args: str) -> subprocess.CompletedProcess:
    from core.paths import repo_root

    return subprocess.run(
        ["git", *args], cwd=repo_root(), capture_output=True, text=True
    )


def _rel(path: Union[str, Path]) -> str:
    from core.paths import repo_root

    p = Path(path).resolve()
    try:
        return str(p.relative_to(repo_root().resolve()))
    except ValueError:
        return str(p)


def is_pushed(commit: str) -> bool:
    """True when a remote-tracking branch contains ``commit``."""
    out = _git("branch", "-r", "--contains", commit)
    return out.returncode == 0 and bool(out.stdout.strip())


def default_checker_session() -> str:
    host = os.environ.get("CLAUDE_CODE_SESSION_ID", "local")
    return f"{host}/spec-check-{uuid.uuid4().hex[:12]}"


def write_precheck(
    spec_path: Union[str, Path],
    findings: List[Union[Finding, Dict[str, Any]]],
    *,
    checker_session: Optional[str] = None,
) -> Path:
    """Write ``precheck.json`` beside the spec; never touches the spec itself.

    A ``clear`` needs the spec (and a condition's base ``signal.yaml``) committed,
    unmodified and pushed; otherwise the call raises and nothing is written. A ``hold``
    is written whatever the git state, so the record of a stopped trial survives.
    """
    from alpha_research.signals.condition import SpecNotCommitted, committed

    spec_path = Path(spec_path)
    spec = load_spec(spec_path)
    try:
        info = committed(spec_path)
        commit, pushed = info["commit"], is_pushed(info["commit"])
        if hasattr(spec, "condition_id") and spec.base.kind == "signal":
            base = committed(spec.base.manifest)
            pushed = pushed and is_pushed(base["commit"])
        git_error = None
    except SpecNotCommitted as exc:
        commit, pushed, git_error = "", False, str(exc)
    pc = make_precheck(
        spec,
        findings,
        checker_session=checker_session or default_checker_session(),
        commit=commit,
        pushed=pushed,
        spec_path=spec_path,
    )
    if pc.status == "clear" and git_error:
        raise PrecheckRefused(f"cannot clear: {git_error}")
    if pc.status == "clear" and not pushed:
        raise PrecheckRefused(
            "cannot clear: the spec's commit is not on any remote branch; push it first "
            "(the push is the pre-registration record, DX18)"
        )
    out = precheck_path(spec_path)
    out.write_text(json.dumps(pc.model_dump(mode="json"), indent=2) + "\n")
    return out


def describe(spec_path: Union[str, Path]) -> str:
    """One line per fact: does the pre-check beside the spec clear it now?"""
    spec = load_spec(spec_path)
    path = precheck_path(spec_path)
    try:
        pc = require_clear(spec, spec_path=spec_path)
    except PrecheckError as exc:
        return f"NOT CLEAR  {exc}"
    return (
        f"CLEAR  {pc.spec_kind} {pc.spec_id} spec {pc.spec_hash[:12]} n_trials {pc.n_trials} "
        f"checked {pc.checked_at} by {pc.checker_session} at {pc.commit[:12]}  ({path})"
    )


__all__ = [
    "CHECKLIST",
    "CHECKLIST_V1",
    "CHECKLIST_V2",
    "checklist_for",
    "PRECHECK_FILE",
    "Finding",
    "Precheck",
    "PrecheckError",
    "PrecheckMissing",
    "PrecheckRefused",
    "describe",
    "file_sha256",
    "load_precheck",
    "load_spec",
    "make_precheck",
    "precheck_path",
    "require_clear",
    "spec_identity",
    "write_precheck",
]
