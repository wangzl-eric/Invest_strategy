"""Ideas API: the idea pool, its funnel state and each idea's screens (2026-10-24).

Reads ``knowledge/reports/IDEAS.md`` through the brain parser (the markdown is the source of
truth — nothing here writes) plus each screen's ``verdict.md`` under the shared signal-run root,
so a new screen or card edit shows up on the next request.

    GET /api/ideas            every idea with scores, card fields, status, screens, queue score
    GET /api/ideas/{idea_id}  one idea: mechanism sections, score notes, edges, screen verdicts
"""

import logging
import re
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException

from alpha_research.ideas import funnel
from alpha_research.kb_index import parser
from alpha_research.signals.store import signal_runs_root
from dashboard.backend.auth import get_current_user_or_api_key

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ideas", tags=["ideas"])

_SECTION = {
    "statement": r"\*\*Statement\.\*\* (.*?)(?=\n\n|\Z)",
    "mechanism": r"\*\*Mechanism[^*]*\*\* (.*?)(?=\n\n|\Z)",
    "evidence": r"\*\*Evidence so far\.\*\* (.*?)(?=\n\n|\Z)",
    "to_test": r"\*\*To test later\.\*\* (.*?)(?=\n\n|\Z)",
}
_SCORE_ROW = re.compile(
    r"^\| (Economic rationale|Durability|Testability) \| \*\*(\d)/5\*\* \| (.*) \|$",
    re.M,
)
_SCREEN = re.compile(
    r"^\*screen:\* (\d{4}-\d{2}-\d{2}) · \*\*(\w+)\*\* · (.*?) · spec `(\w+)` · (.*)$",
    re.M,
)


def _queue_index() -> Dict[str, funnel.QueueEntry]:
    try:
        return {e.idea_id: e for e in funnel.queue()}
    except Exception as exc:  # the pool still renders without queue scores
        logger.warning(f"idea queue unavailable: {exc}")
        return {}


def screens(body: str) -> List[dict]:
    """Every ``*screen:*`` line of an entry, oldest first."""
    out = []
    for date, verdict, label, spec, summary in _SCREEN.findall(body):
        m = re.search(r"`([^`]+)`", label)
        out.append(
            {
                "date": date,
                "verdict": verdict,
                "signal_id": m.group(1) if m else label.strip(),
                "spec": spec,
                "summary": summary.strip(),
            }
        )
    return out


def verdict_md(signal_id: str, spec: str) -> Optional[str]:
    """The screen's ``verdict.md`` (``<root>/<signal_id>/<spec_hash>/``), matched by hash prefix."""
    folder = signal_runs_root() / signal_id
    if not spec or not folder.is_dir():
        return None
    for run in sorted(folder.iterdir()):
        if run.name.startswith(spec) and (run / "verdict.md").exists():
            return (run / "verdict.md").read_text(encoding="utf-8")
    return None


def _summary(atom: parser.Atom, queued: Dict[str, funnel.QueueEntry]) -> dict:
    c, q = atom.card, queued.get(atom.id)
    scr = screens(atom.body)
    return {
        "id": atom.id,
        "slug": atom.slug,
        "kind": atom.kind,
        "status": atom.status,
        "econ": atom.econ,
        "dur": atom.dur,
        "test": atom.test,
        "total": atom.total,
        "tradable_via": c.tradable_via if c else None,
        "evidence_tier": c.evidence_tier if c else None,
        "family": c.family if c else None,
        "data": c.data if c else None,
        "sketch": c.sketch if c else "",
        "n_screens": len(scr),
        "last_verdict": scr[-1]["verdict"] if scr else None,
        "queue_score": q.score if q else None,
        "dispatchable": bool(q and q.dispatchable),
    }


@router.get("")
async def list_ideas(current_user: Optional = Depends(get_current_user_or_api_key)):
    """The whole pool, best total first, with counts by status for the header."""
    queued = _queue_index()
    ideas = [_summary(a, queued) for a in parser.mechanisms()]
    ideas.sort(key=lambda r: (-(r["total"] or 0), r["id"]))
    counts: Dict[str, int] = {}
    for r in ideas:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    in_flight = sum(r["status"] in funnel.IN_FLIGHT for r in ideas)
    return {
        "ideas": ideas,
        "status_counts": counts,
        "in_flight": in_flight,
        "max_in_flight": funnel.MAX_IN_FLIGHT,
    }


@router.get("/{idea_id}")
async def get_idea(
    idea_id: str, current_user: Optional = Depends(get_current_user_or_api_key)
):
    """One idea in full: mechanism sections, score notes, edges and every screen's verdict."""
    idea_id = idea_id.upper()
    atom = next((a for a in parser.mechanisms() if a.id == idea_id), None)
    if atom is None:
        raise HTTPException(
            status_code=404, detail=f"{idea_id} is not in the idea pool"
        )
    out = _summary(atom, _queue_index())
    for key, pattern in _SECTION.items():
        m = re.search(pattern, atom.body, re.S)
        out[key] = m.group(1).strip() if m else ""
    applies = re.search(r"^\*applies to:\* (.*)$", atom.body, re.M)
    out["applies_to"] = applies.group(1).strip() if applies else ""
    out["score_notes"] = [
        {"axis": axis, "score": int(score), "note": note.strip()}
        for axis, score, note in _SCORE_ROW.findall(atom.body)
    ]
    out["related"] = [{"id": e.dst, "reason": e.reason} for e in atom.edges]
    out["screens"] = [
        {**s, "verdict_md": verdict_md(s["signal_id"], s["spec"])}
        for s in screens(atom.body)
    ]
    return out
