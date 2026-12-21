"""Where the process audit gets its facts (UP-18, 2026-11-13).

Read-only: the ``signal_ledger`` table (that table only — the same database holds account
tables), the idea cards, the spec files with the pre-checks beside them, the tracked research
index, the open pull requests (GitHub CLI) and the state of the git checkouts. The one thing it
changes is the remote-tracking ref of ``origin/main`` (``git fetch``).

Each reader returns plain data for ``checks.py``. A source that cannot be read comes back as
``None`` with the reason, so its check reports ``not_run`` instead of passing.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from alpha_research.audit.checks import (
    Card,
    CheckoutState,
    LedgerRow,
    OpenPR,
    ScreenLine,
    SpecFile,
)
from alpha_research.research_tracker import entries as tracker_entries
from core.paths import repo_root, shared_root

REMOTE, MAIN_BRANCH = "origin", "main"
PR_FIELDS = "number,title,headRefName,createdAt,files"
PACK_CHECK_TIMEOUT = 900  # seconds; the real run takes a few

Run = Callable[..., subprocess.CompletedProcess]


def _utc(value: Any) -> Optional[datetime]:
    """An aware UTC time from a datetime or an ISO string; naive values are UTC (the ledger's)."""
    if value is None or value == "":
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _first_line(text: str) -> str:
    return (text or "").strip().splitlines()[0][:200] if (text or "").strip() else ""


# ---------------------------------------------------------------------------
# Ledger
# ---------------------------------------------------------------------------


def ledger_database_missing(url: Any) -> str:
    """The reason when a SQLite ledger file is not there (connecting would create an empty one)."""
    if url.get_backend_name() != "sqlite":
        return ""
    name = url.database
    if not name or name == ":memory:":
        return ""
    return "" if Path(name).exists() else f"no ledger database at {name}"


def read_ledger(session: Any = None) -> Tuple[Optional[List[LedgerRow]], str]:
    """The rows of ``signal_ledger``, oldest first — or ``(None, reason)``.

    Selects five columns of that one table. It never calls ``init_db()``, so it creates nothing.
    EDA predictive looks (verdict ``EDA_LOOK``, UP-21) are counted trials but not screens, so
    they are left out: no card verdict, pre-check or research pack belongs to them.
    """
    from sqlalchemy import select
    from sqlalchemy.exc import SQLAlchemyError

    from alpha_research.signals.ledger import EDA_LOOK_VERDICT
    from core.models import SignalLedger

    own = session is None
    if own:
        from core.database import SessionLocal, engine

        missing = ledger_database_missing(engine.url)
        if missing:
            return None, missing
        session = SessionLocal()
    try:
        found = session.execute(
            select(
                SignalLedger.signal_id,
                SignalLedger.spec_hash,
                SignalLedger.verdict,
                SignalLedger.idea_ids,
                SignalLedger.created_at,
            ).order_by(SignalLedger.id)
        ).all()
    except SQLAlchemyError as exc:
        return None, f"the signal ledger cannot be read ({type(exc).__name__})"
    finally:
        if own:
            session.close()
    found = [row for row in found if (row.verdict or "") != EDA_LOOK_VERDICT]
    return [
        LedgerRow(
            signal_id=row.signal_id,
            spec_hash=row.spec_hash,
            verdict=row.verdict or "",
            idea_ids=tuple(
                i.strip() for i in (row.idea_ids or "").split(",") if i.strip()
            ),
            created_at=_utc(row.created_at),
        )
        for row in found
    ], ""


# ---------------------------------------------------------------------------
# Cards, spec files, research index (the checkout this code runs from)
# ---------------------------------------------------------------------------


def read_cards() -> List[Card]:
    """Every IDEAS card with its status and ``*screen:*`` lines."""
    from alpha_research.kb_index import parser

    return [
        Card(
            idea_id=atom.id,
            status=atom.status or "",
            screens=tuple(
                ScreenLine(
                    verdict=m.group(2), signal=m.group(3) or "", spec=m.group(4) or ""
                )
                for m in parser.SCREEN_RE.finditer(atom.body)
            ),
        )
        for atom in parser.mechanisms()
    ]


def _precheck_fields(spec_path: Path) -> Dict[str, Any]:
    from alpha_research.signals import precheck as pc

    path = pc.precheck_path(spec_path)
    try:
        found = pc.load_precheck(path)
    except pc.PrecheckMissing:
        return {"precheck_status": "missing"}
    except pc.PrecheckError as exc:
        # The audit line names the spec already; the absolute path would push the reason past the cut.
        detail = str(exc).replace(str(path), path.name)
        return {"precheck_status": "invalid", "precheck_detail": _first_line(detail)}
    return {
        "precheck_status": found.status,
        "precheck_spec_hash": found.spec_hash,
        "precheck_checked_at": _utc(found.checked_at),
    }


def read_specs(root: Optional[Path] = None) -> Tuple[List[SpecFile], List[str]]:
    """Every ``signal.yaml`` and ``condition.yaml`` with its hash; and the ones that do not load."""
    from alpha_research.signals import precheck as pc

    root = Path(root) if root is not None else repo_root()
    research = root / "alpha_research" / "research"
    paths = sorted(research.glob("signals/*/signal.yaml")) + sorted(
        research.glob("conditions/*/condition.yaml")
    )
    specs, errors = [], []
    for path in paths:
        rel = path.relative_to(root).as_posix()
        try:
            ident = pc.spec_identity(pc.load_spec(path))
        except (
            Exception
        ) as exc:  # noqa: BLE001 — a spec that does not load is a finding
            errors.append(
                f"{rel} does not load ({type(exc).__name__}: {_first_line(str(exc))})"
            )
            continue
        specs.append(
            SpecFile(
                kind=ident["spec_kind"],
                spec_id=ident["spec_id"],
                spec_hash=ident["spec_hash"],
                path=rel,
                **_precheck_fields(path),
            )
        )
    return specs, errors


def read_index_ids(root: Optional[Path] = None) -> Optional[List[str]]:
    """The screens the tracked RESEARCH_INDEX.md lists (quick + conditional); None if no file."""
    from alpha_research.research_pack.index import INDEX_MD, KINDS

    path = (Path(root) if root is not None else repo_root()) / INDEX_MD
    if not path.exists():
        return None
    wanted = {KINDS["quick_screen"], KINDS["conditional_screen"]}
    ids, section = [], ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        elif section in wanted:
            m = re.match(r"\| `([^`]+)` \|", line)
            if m:
                ids.append(m.group(1))
    return ids


# ---------------------------------------------------------------------------
# GitHub, the research-pack check, git
# ---------------------------------------------------------------------------


def read_open_prs(run: Run = subprocess.run) -> Tuple[Optional[List[OpenPR]], str]:
    """The open pull requests of this repository, or ``(None, reason)``."""
    cmd = ["gh", "pr", "list", "--state", "open", "--limit", "200", "--json", PR_FIELDS]
    try:
        done = run(
            cmd, capture_output=True, text=True, timeout=120, cwd=str(repo_root())
        )
    except FileNotFoundError:
        return None, "the GitHub CLI (gh) is not installed"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"gh pr list did not finish ({type(exc).__name__})"
    if done.returncode != 0:
        return None, f"gh pr list failed: {_first_line(done.stderr) or 'no message'}"
    try:
        items = json.loads(done.stdout or "[]")
    except ValueError:
        return None, "gh pr list did not return JSON"
    prs = []
    for item in items:
        created = _utc(item.get("createdAt"))
        if created is None:
            return None, f"PR #{item.get('number')} came back without a creation time"
        prs.append(
            OpenPR(
                number=int(item["number"]),
                title=item.get("title") or "",
                branch=item.get("headRefName") or "",
                created_at=created,
                files=tuple(f.get("path") or "" for f in item.get("files") or ()),
            )
        )
    return prs, ""


def read_tracker_problems() -> List[str]:
    """``research_tracker check`` of the audited checkout (G220): the frozen history and the entry files."""
    return tracker_entries.check(repo_root())


def read_report_problems() -> List[str]:
    """``home check --reports`` of the audited checkout (G224): the one-report rule and the Chinese card lines."""
    from alpha_research.research_pack.home import cli

    return cli._report_problems(repo_root())


def run_research_pack_check(
    run: Run = subprocess.run,
) -> Tuple[Optional[int], str, str]:
    """``python -m alpha_research.research_pack check --all`` → (exit code, stdout, stderr)."""
    root = repo_root()
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in (str(root), env.get("PYTHONPATH", "")) if p
    )
    cmd = [sys.executable, "-m", "alpha_research.research_pack", "check", "--all"]
    try:
        done = run(
            cmd,
            capture_output=True,
            text=True,
            timeout=PACK_CHECK_TIMEOUT,
            cwd=str(root),
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return (
            None,
            "",
            f"research_pack check --all did not finish ({type(exc).__name__})",
        )
    return done.returncode, done.stdout, done.stderr


def _git(path: Path, *args: str, run: Run, timeout: int = 60) -> Tuple[int, str, str]:
    try:
        done = run(
            ["git", "-C", str(path), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", type(exc).__name__
    return done.returncode, (done.stdout or "").strip(), (done.stderr or "").strip()


def _checkout_state(label: str, path: Path, run: Run) -> CheckoutState:
    code, head, err = _git(path, "rev-parse", "--short", "HEAD", run=run)
    if code:
        return CheckoutState(
            label, str(path), error=_first_line(err) or "not a git checkout"
        )
    _, branch, _ = _git(path, "rev-parse", "--abbrev-ref", "HEAD", run=run)
    branch = "" if branch == "HEAD" else branch
    code, behind, err = _git(
        path, "rev-list", "--count", f"HEAD..{REMOTE}/{MAIN_BRANCH}", run=run
    )
    if code or not behind.isdigit():
        return CheckoutState(
            label,
            str(path),
            branch,
            head,
            error=_first_line(err) or f"cannot compare with {REMOTE}/{MAIN_BRANCH}",
        )
    return CheckoutState(label, str(path), branch, head, int(behind))


def read_checkouts(run: Run = subprocess.run) -> Tuple[List[CheckoutState], str]:
    """Fetch origin/main, then the main checkout — and this one, if it is another — against it."""
    main, here = shared_root(), repo_root()
    code, _, err = _git(
        main, "fetch", "--quiet", REMOTE, MAIN_BRANCH, run=run, timeout=120
    )
    fetch_error = "" if code == 0 else (_first_line(err) or "git fetch failed")
    states = [_checkout_state("main checkout", main, run)]
    if here.resolve() != main.resolve():
        states.append(_checkout_state("audited checkout", here, run))
    return states, fetch_error
