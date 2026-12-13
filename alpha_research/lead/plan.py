"""The research lead's weekly plan (UP-24; owner decision DX44, 2026-11-30).

The lead writes one plan a week (Saturday 09:00 SGT; a Monday 09:00 run applies the owner's
answers and the 48-hour defaults). The research-autopilot runs (01:00 and 13:00 SGT) work
its goals in order instead of choosing their own. The plan lives outside the repo, because
it holds owner questions and the run budget: by default
``~/.claude/research-lead/plan/current.json`` (``RESEARCH_LEAD_PLAN`` overrides the path).

This module is the plan's one schema, so the lead that writes it and the runs that read it
agree. What it enforces from DX44:

* the weekly trial cap is 1-5 (with no plan in force the DX23 cap of 3 stands);
* at most 3 owner questions; a question on gates, n_trials, the embargo, spending,
  promotion or direction is owner-only and has no default; any other question names when
  the lead may act on its own recommendation, at least 48 hours after asking, and a
  defaulted question records ``defaulted_at`` no earlier than that;
* a screen or conditional-screen goal states its pass probability (``lead power``), so the
  lead plans trials that have a fair chance to pass;
* the cap is written for the plan's ``week_start``: ``next`` holds trial goals until that
  week begins.

A plan issued more than ``STALE_AFTER_DAYS`` ago is stale: the runs fall back to choosing
their own goal under the DX23 rules, as before DX44. A plan dated in the future, or with a
default stamped in the future, is invalid, and the runs fall back the same way.

    python -m alpha_research.lead plan-check [--plan PATH]
    python -m alpha_research.lead next [--plan PATH]
    python -m alpha_research.lead goal G2 --status done --note "run 24: ..." [--plan PATH]
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

SCHEMA_VERSION = 1
SGT = timezone(timedelta(hours=8))
TRIAL_CAP_RANGE = (1, 5)  # DX44
DEFAULT_TRIAL_CAP = 3  # DX23: the cap while no plan is in force
MAX_QUESTIONS = 3  # DX44
DEFAULT_YES_HOURS = 48  # DX44
STALE_AFTER_DAYS = 9  # one missed Saturday run, with slack
FUTURE_SLACK = timedelta(hours=1)  # clock skew allowed for a time stamped in the plan
# The pre-trial line: the pass probability a written prior must reach. One line for signals,
# conditioners and the base book (DX126). A prior keeps the line in force when it was written.
POWERED_MIN = 0.10  # DX130, the owner's word of 2026-12-13
POWERED_MIN_BEFORE_DX130 = 0.20  # DX44, 2026-11-30
DX130_FROM = datetime(2026, 12, 13, 1, 30, tzinfo=SGT)

TRIAL_KINDS = ("screen", "condition")
GOAL_KINDS = TRIAL_KINDS + (
    "review",  # formal review of a screened PASS
    "replication",
    "eda",
    "data",
    "triage",
    "card",
    "build",  # code on an accepted work item (DX44 amends DX23's no-build rule)
    "fix",  # a pain point or a bug
    "study",
)
OWNER_ONLY_TOPICS = (
    "gates",
    "n_trials",
    "embargo",
    "spending",
    "promotion",
    "direction",
)
QUESTION_TOPICS = OWNER_ONLY_TOPICS + ("other",)
MIX_KEYS = ("research", "build")

PathLike = Union[str, Path]


class PlanError(ValueError):
    """The plan file is missing, unreadable or breaks the schema."""


class PlanMissing(PlanError):
    """No plan file: the runs fall back to choosing their own goal."""


def default_plan_path() -> Path:
    env = os.environ.get("RESEARCH_LEAD_PLAN", "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / ".claude" / "research-lead" / "plan" / "current.json"


def utc(moment: datetime) -> datetime:
    """Aware UTC; a naive value is UTC (the signal ledger's convention)."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def week_start(moment: datetime) -> date:
    """Monday (SGT) of the DX23 trial week that holds ``moment``."""
    local = utc(moment).astimezone(SGT).date()
    return local - timedelta(days=local.weekday())


def week_bounds(monday: date) -> Tuple[datetime, datetime]:
    """The week as UTC instants: Monday 00:00 SGT (Sunday 16:00 UTC) to the next Monday."""
    start = datetime(monday.year, monday.month, monday.day, tzinfo=SGT)
    end = start + timedelta(days=7)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def powered_min(written_at: datetime) -> float:
    """The pre-trial line a prior written at ``written_at`` is judged by."""
    return POWERED_MIN if utc(written_at) >= DX130_FROM else POWERED_MIN_BEFORE_DX130


def _aware(value: datetime, name: str) -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{name} needs a timezone offset (e.g. +08:00)")
    return value


class Goal(BaseModel):
    """One goal. The runs work the open goals in the plan's order."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    kind: str
    title: str = Field(min_length=1)
    ref: str = ""  # IDEAS card, work item or spec path
    why: str = ""  # the economic logic, or the pain point it removes
    done_when: str = Field(min_length=1)
    pass_probability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    status: Literal["open", "done", "blocked", "dropped"] = "open"
    note: str = ""  # the latest run's note: which run, when, what happened

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        if v not in GOAL_KINDS:
            raise ValueError(f"kind must be one of: {', '.join(GOAL_KINDS)}")
        return v

    @model_validator(mode="after")
    def _trial_goal_states_probability(self) -> "Goal":
        if self.kind in TRIAL_KINDS and self.pass_probability is None:
            raise ValueError(
                f"goal {self.id}: a {self.kind} goal states its pass_probability "
                "(python -m alpha_research.lead power ...)"
            )
        return self

    @property
    def is_trial(self) -> bool:
        return self.kind in TRIAL_KINDS


class Question(BaseModel):
    """A question for the owner (DX44: at most 3 a week; owner-only topics never default)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    topic: str
    question: str = Field(min_length=1)
    recommendation: str = Field(min_length=1)
    asked_at: datetime
    owner_only: bool = False
    default_after: Optional[datetime] = None
    status: Literal["open", "answered", "defaulted", "withdrawn"] = "open"
    defaulted_at: Optional[datetime] = None  # when the lead acted on its recommendation
    answer: str = ""

    @field_validator("topic")
    @classmethod
    def _topic(cls, v: str) -> str:
        if v not in QUESTION_TOPICS:
            raise ValueError(f"topic must be one of: {', '.join(QUESTION_TOPICS)}")
        return v

    @field_validator("asked_at")
    @classmethod
    def _asked_at_aware(cls, v: datetime) -> datetime:
        return _aware(v, "asked_at")

    @field_validator("default_after")
    @classmethod
    def _default_after_aware(cls, v: Optional[datetime]) -> Optional[datetime]:
        return None if v is None else _aware(v, "default_after")

    @field_validator("defaulted_at")
    @classmethod
    def _defaulted_at_aware(cls, v: Optional[datetime]) -> Optional[datetime]:
        return None if v is None else _aware(v, "defaulted_at")

    @model_validator(mode="after")
    def _default_rules(self) -> "Question":
        if self.topic in OWNER_ONLY_TOPICS and not self.owner_only:
            raise ValueError(
                f"question {self.id}: topic '{self.topic}' is owner-only (DX44)"
            )
        if self.owner_only:
            if (
                self.default_after is not None
                or self.defaulted_at is not None
                or self.status == "defaulted"
            ):
                raise ValueError(
                    f"question {self.id}: an owner-only question has no default"
                )
            return self
        if self.default_after is None:
            raise ValueError(
                f"question {self.id}: name default_after, at least "
                f"{DEFAULT_YES_HOURS}h after asked_at"
            )
        if self.default_after < self.asked_at + timedelta(hours=DEFAULT_YES_HOURS):
            raise ValueError(
                f"question {self.id}: default_after is less than "
                f"{DEFAULT_YES_HOURS}h after asked_at"
            )
        if self.status == "defaulted":
            if self.defaulted_at is None:
                raise ValueError(
                    f"question {self.id}: a defaulted question states defaulted_at"
                )
            if self.defaulted_at < self.default_after:
                raise ValueError(
                    f"question {self.id}: defaulted_at is before default_after "
                    f"(DX44: the owner has {DEFAULT_YES_HOURS}h to answer)"
                )
        return self


class Plan(BaseModel):
    """One week's plan."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = SCHEMA_VERSION
    issued_at: datetime
    issued_by: str = "research-lead"
    week_start: date  # Monday (SGT) of the trial week the cap is written for
    trial_cap: int
    mix: Dict[str, float]  # share of executor runs: research vs build
    goals: List[Goal] = Field(min_length=1)
    questions: List[Question] = Field(default_factory=list)
    notes: str = ""

    @field_validator("schema_version")
    @classmethod
    def _version(cls, v: int) -> int:
        if v != SCHEMA_VERSION:
            raise ValueError(f"schema_version {v} is not {SCHEMA_VERSION}")
        return v

    @field_validator("issued_at")
    @classmethod
    def _issued_at_aware(cls, v: datetime) -> datetime:
        return _aware(v, "issued_at")

    @field_validator("week_start")
    @classmethod
    def _monday(cls, v: date) -> date:
        if v.weekday() != 0:
            raise ValueError(f"week_start {v} is not a Monday")
        return v

    @field_validator("trial_cap")
    @classmethod
    def _cap(cls, v: int) -> int:
        lo, hi = TRIAL_CAP_RANGE
        if not lo <= v <= hi:
            raise ValueError(f"trial_cap {v} is outside {lo}-{hi} (DX44)")
        return v

    @field_validator("mix")
    @classmethod
    def _mix(cls, v: Dict[str, float]) -> Dict[str, float]:
        if set(v) != set(MIX_KEYS):
            raise ValueError(f"mix names exactly: {', '.join(MIX_KEYS)}")
        if any(not 0.0 <= share <= 1.0 for share in v.values()):
            raise ValueError("mix shares lie in 0-1")
        if abs(sum(v.values()) - 1.0) > 0.01:
            raise ValueError("mix shares add up to 1")
        return v

    @field_validator("questions")
    @classmethod
    def _few_questions(cls, v: List[Question]) -> List[Question]:
        if len(v) > MAX_QUESTIONS:
            raise ValueError(f"{len(v)} questions; at most {MAX_QUESTIONS} (DX44)")
        return v

    @model_validator(mode="after")
    def _consistent(self) -> "Plan":
        for label, ids in (
            ("goal", [g.id for g in self.goals]),
            ("question", [q.id for q in self.questions]),
        ):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            if dupes:
                raise ValueError(f"duplicate {label} ids: {', '.join(dupes)}")
        issued_week = week_start(self.issued_at)
        if self.week_start not in (issued_week, issued_week + timedelta(days=7)):
            raise ValueError(
                f"week_start {self.week_start} is neither the week the plan was issued "
                f"in ({issued_week}) nor the next one"
            )
        return self


def _messages(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        where = ".".join(str(p) for p in err["loc"]) or "plan"
        parts.append(f"{where}: {err['msg']}")
    return "; ".join(parts)


def parse_plan(raw: object) -> Plan:
    try:
        return Plan.model_validate(raw)
    except ValidationError as exc:
        raise PlanError(_messages(exc)) from exc


def check_clock(plan: Plan, now: Optional[datetime] = None) -> None:
    """Refuse a plan dated in the future, or a default stamped in the future: a typo, or a
    default taken before its time. Either would keep the plan in force when it should not be.
    """
    limit = utc(now or datetime.now(timezone.utc)) + FUTURE_SLACK
    if utc(plan.issued_at) > limit:
        raise PlanError(f"issued_at {plan.issued_at.isoformat()} lies in the future")
    for q in plan.questions:
        if q.defaulted_at is not None and utc(q.defaulted_at) > limit:
            raise PlanError(
                f"question {q.id}: defaulted_at {q.defaulted_at.isoformat()} lies in the future"
            )


def load_plan(path: Optional[PathLike] = None, now: Optional[datetime] = None) -> Plan:
    path = Path(path) if path is not None else default_plan_path()
    if not path.exists():
        raise PlanMissing(f"no plan at {path}")
    try:
        raw = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise PlanError(f"{path} does not read as JSON: {exc}") from exc
    plan = parse_plan(raw)
    check_clock(plan, now)
    return plan


def save_plan(plan: Plan, path: Optional[PathLike] = None) -> Path:
    """Write atomically (temp file, then rename), after checking the plan again."""
    plan = parse_plan(plan.model_dump(mode="json"))
    path = Path(path) if path is not None else default_plan_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(plan.model_dump_json(indent=2) + "\n")
    os.replace(tmp, path)
    return path


def is_stale(plan: Plan, now: Optional[datetime] = None) -> bool:
    now = utc(now or datetime.now(timezone.utc))
    return now - utc(plan.issued_at) > timedelta(days=STALE_AFTER_DAYS)


def next_goal(plan: Plan, trials_this_week: int) -> Optional[Goal]:
    """The first open goal; trial goals are skipped once this week's cap is used."""
    for goal in plan.goals:
        if goal.status != "open":
            continue
        if goal.is_trial and trials_this_week >= plan.trial_cap:
            continue
        return goal
    return None


def update_goal(
    goal_id: str,
    status: Optional[str] = None,
    note: Optional[str] = None,
    path: Optional[PathLike] = None,
) -> Plan:
    """Set one goal's status and/or note, check the plan again and save it."""
    plan = load_plan(path)
    raw = plan.model_dump(mode="json")
    for goal in raw["goals"]:
        if goal["id"] == goal_id:
            if status is not None:
                goal["status"] = status
            if note is not None:
                goal["note"] = note
            break
    else:
        raise PlanError(f"no goal {goal_id} in the plan")
    updated = parse_plan(raw)
    save_plan(updated, path)
    return updated
