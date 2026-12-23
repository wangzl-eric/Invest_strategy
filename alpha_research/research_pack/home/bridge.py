"""The two files the research lead writes for the home page (G191): the team's queue and the discussion notes.

Both live outside the repo, in ``~/.claude/research-lead/team/`` (``RESEARCH_LEAD_DIR`` overrides the parent), because they
hold the day-to-day of a private team. They are optional. A file that does not match the schema is reported on the page
with the reason, never half-read. No account data and nothing personal goes in either file.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import List, Literal, Optional, Tuple, Type, TypeVar

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from alpha_research.research_pack.home.gitsrc import SGT

SCHEMA_VERSION = 1
_CARD = re.compile(r"^IDEA-\d{3}$")


def lead_dir() -> Path:
    return Path(
        os.getenv("RESEARCH_LEAD_DIR") or Path.home() / ".claude/research-lead"
    ).expanduser()


def queue_path() -> Path:
    return lead_dir() / "team/queue.json"


def notes_path() -> Path:
    return lead_dir() / "team/topic_notes.json"


def plan_path() -> Path:
    return lead_dir() / "plan/current.json"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _cards(value: List[str]) -> List[str]:
    bad = [c for c in value if not _CARD.match(c)]
    if bad:
        raise ValueError(f"not card ids: {bad}")
    return value


def _web(value: Optional[str]) -> Optional[str]:
    if value is not None and not re.match(r"^https?://", value):
        raise ValueError("a link must start with http:// or https://")
    return value


class Goal(_Strict):
    id: str  # G191
    who: str  # the session's short name; "" while nobody has it
    status: Literal["running", "queued", "review", "blocked", "done"]
    line: str  # one Chinese line: what it is, and why it waits when blocked
    kind: Literal["research", "process", "data", "tooling"]
    pr: Optional[int] = None
    cards: List[str] = []
    updated_at: Optional[datetime] = None

    _check_cards = field_validator("cards")(_cards)


class Ask(_Strict):
    id: str
    title: Optional[
        str
    ] = None  # a few Chinese words the page shows over the question (G284); the id is never shown
    question: str  # one Chinese question
    since: date
    default: Optional[str] = None  # what happens without an answer; None = nothing does
    link: Optional[str] = None
    reply: Optional[
        str
    ] = None  # the lead's recommended answer, in words the owner can say back (G213)
    rank: Optional[
        int
    ] = None  # 1 = most useful to answer first; unranked ones follow, longest waiting first

    _check_link = field_validator("link")(_web)


class Queue(_Strict):
    schema_version: Literal[1] = SCHEMA_VERSION
    updated_at: datetime
    goals: List[Goal] = []
    waiting_on_owner: List[Ask] = []

    @field_validator("updated_at")
    @classmethod
    def _aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("updated_at needs a time zone")
        return v


class Note(_Strict):
    topic: str  # IDEA-105
    date: date
    who: str
    text: str  # two or three lines: what was discussed and what came of it
    link: Optional[str] = None

    _check_link = field_validator("link")(_web)

    @field_validator("topic")
    @classmethod
    def _topic(cls, v: str) -> str:
        return _cards([v])[0]


class Notes(_Strict):
    schema_version: Literal[1] = SCHEMA_VERSION
    notes: List[Note] = []


T = TypeVar("T", bound=BaseModel)


def load(path: Path, model: Type[T]) -> Tuple[Optional[T], str]:
    """(the file, '') or (None, why). A missing file is ``(None, 'missing')``."""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, "missing"
    except OSError as exc:
        return None, f"cannot read: {exc.strerror}"
    try:
        return model.model_validate(json.loads(raw)), ""
    except json.JSONDecodeError as exc:
        return None, f"not valid JSON: line {exc.lineno}: {exc.msg}"
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        return None, f"{exc.error_count()} problem(s), first at {where}: {first['msg']}"


def save(path: Path, item: BaseModel) -> None:
    """Write the whole file at once, so the page never reads half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(item.model_dump_json(indent=1, exclude_none=True) + "\n")
    os.replace(tmp, path)


def _open(path: Path, model: Type[T], empty: T) -> T:
    found, why = load(path, model)
    if found is None and why != "missing":
        raise ValueError(f"{path.name}: {why}; fix it before writing to it")
    return found or empty


def set_goal(path: Path, goal: Goal, now: Optional[datetime] = None) -> Queue:
    """Add the goal, or replace the one with its id."""
    now = now or datetime.now(SGT)
    q = _open(path, Queue, Queue(updated_at=now))
    goal.updated_at = now
    ids = [g.id for g in q.goals]
    if goal.id in ids:
        q.goals[ids.index(goal.id)] = goal
    else:
        q.goals.append(goal)
    q.updated_at = now
    save(path, q)
    return q


def set_ask(
    path: Path, ask: Optional[Ask], drop: str = "", now: Optional[datetime] = None
) -> Queue:
    """Add or replace a question for the owner, or drop an answered one."""
    now = now or datetime.now(SGT)
    q = _open(path, Queue, Queue(updated_at=now))
    gone = ask.id if ask else drop
    if not ask and gone not in [a.id for a in q.waiting_on_owner]:
        raise ValueError(f"no open question {gone}")
    q.waiting_on_owner = [a for a in q.waiting_on_owner if a.id != gone]
    if ask:
        q.waiting_on_owner.append(ask)
    q.updated_at = now
    save(path, q)
    return q


def add_note(path: Path, note: Note) -> Notes:
    """Append a note; notes are never rewritten."""
    n = _open(path, Notes, Notes())
    n.notes.append(note)
    save(path, n)
    return n
