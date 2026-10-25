"""Per-idea study data in the study-dashboard shapes (2026-10-25).

``idea_study(idea_id)`` gathers everything known about one idea — its card and entry sections
from ``knowledge/reports/IDEAS.md``, every quick screen's ``signal_eval.json`` and every
conditional test (``condition_eval.json``) that names it, under the shared signal-run root —
and returns it as the datasets the study-dashboard template reads
(``knowledge/shared/study_dashboard/TEMPLATE.md``): a long ``facts`` table plus one tidy table
per chart. Read-only; nothing here writes.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

from alpha_research.ideas import funnel
from alpha_research.kb_index import parser
from alpha_research.signals.store import signal_runs_root

SECTIONS = {
    "statement": r"\*\*Statement\.\*\* (.*?)(?=\n\n|\Z)",
    "mechanism": r"\*\*Mechanism[^*]*\*\* (.*?)(?=\n\n|\Z)",
    "evidence": r"\*\*Evidence so far\.\*\* (.*?)(?=\n\n|\Z)",
    "to_test": r"\*\*To test later\.\*\* (.*?)(?=\n\n|\Z)",
}
SCORE_ROW = re.compile(
    r"^\| (Economic rationale|Durability|Testability) \| \*\*(\d)/5\*\* \| (.*) \|$",
    re.M,
)
_LINK_LINE = re.compile(r"^\*(source|literature|study|platform):\* (.*)$", re.M)
_MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def entry_sections(atom: parser.Atom) -> Dict[str, object]:
    """The entry's prose sections, score notes and reference lines."""
    out: Dict[str, object] = {}
    for key, pattern in SECTIONS.items():
        m = re.search(pattern, atom.body, re.S)
        out[key] = m.group(1).strip() if m else ""
    applies = re.search(r"^\*applies to:\* (.*)$", atom.body, re.M)
    out["applies_to"] = applies.group(1).strip() if applies else ""
    out["score_notes"] = [
        {"axis": a, "score": int(s), "note": n.strip()}
        for a, s, n in SCORE_ROW.findall(atom.body)
    ]
    out["references"] = [
        {"kind": kind, "label": label, "target": target}
        for kind, line in _LINK_LINE.findall(atom.body)
        for label, target in _MD_LINK.findall(line)
    ]
    return out


def _run_dir(signal_id: str, spec_prefix: str) -> Optional[Path]:
    folder = signal_runs_root() / signal_id
    if not spec_prefix or not folder.is_dir():
        return None
    return next(
        (d for d in sorted(folder.iterdir()) if d.name.startswith(spec_prefix)), None
    )


def _load(path: Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _num(x):
    return float(x) if isinstance(x, (int, float)) and x == x else None


def screen_tables(i: int, ev: dict) -> Dict[str, List[dict]]:
    """Chart/table datasets of one quick screen (``signal_eval.json``)."""
    hz = ev.get("horizons") or {}
    ew_ic = _num(((ev.get("baselines") or {}).get("equal_weight") or {}).get("ic_mean"))
    port = ev.get("portfolios") or {}

    def book(name, d):
        return {
            "book": name,
            "ann_return": _num(d.get("ann_return")),
            "ann_vol": _num(d.get("ann_vol")),
            "sharpe": _num(d.get("sharpe")),
        }

    books = []
    for key, label in (("signal", "signal"), ("long_flat", "long/flat")):
        for side in ("gross", "net"):
            if (port.get(key) or {}).get(side):
                books.append(book(f"{label} ({side})", port[key][side]))
    if port.get("equal_weight_long"):
        books.append(book("equal-weight long (net)", port["equal_weight_long"]))
    return {
        f"s{i}_horizons": [
            {
                "h": f"{h}d",
                "ic": _num(v["ic"].get("mean")),
                "ic_t": _num(v["ic"].get("tstat")),
                "rank_ic": _num(v["rank_ic"].get("mean")),
                "ew_ic": ew_ic,
            }
            for h, v in sorted(hz.items(), key=lambda kv: int(kv[0]))
        ],
        f"s{i}_decay": [
            {"lag": int(k), "ic": _num(v)}
            for k, v in sorted(
                ((ev.get("decay") or {}).get("ic_by_lag") or {}).items(),
                key=lambda kv: int(kv[0]),
            )
        ],
        f"s{i}_folds": [
            {"fold": f"{f['start'][:4]}–{f['end'][:4]}", "ic": _num(f.get("mean_ic"))}
            for f in ((ev.get("fold_ic") or {}).get("folds") or [])
        ],
        f"s{i}_baselines": [
            {
                "baseline": k.replace("_", " "),
                "ic": _num(v.get("ic_mean")),
                "alpha_annual": _num((v.get("spanning") or {}).get("alpha_annual")),
                "alpha_t": _num((v.get("spanning") or {}).get("alpha_tstat")),
                "beaten": "yes" if v.get("beaten") else "no",
            }
            for k, v in (ev.get("baselines") or {}).items()
        ],
        f"s{i}_books": books,
        f"s{i}_regimes": [
            {
                "regime": k.replace("_", " "),
                "ic": _num(v.get("mean")),
                "t": _num(v.get("tstat")),
            }
            for k, v in (ev.get("regimes") or {}).items()
        ],
    }


def screen_facts(i: int, ev: dict) -> List[dict]:
    p, fdr = ev.get("primary") or {}, ev.get("fdr") or {}
    sp = ev.get("spanning_vs_baselines") or {}
    net = ((ev.get("portfolios") or {}).get("signal") or {}).get("net") or {}
    ew = (ev.get("portfolios") or {}).get("equal_weight_long") or {}
    rank = (
        ((ev.get("horizons") or {}).get(str(ev.get("primary_horizon"))) or {}).get(
            "rank_ic"
        )
        or {}
    ).get("mean")
    vals = {
        "ic": p.get("mean"),
        "ic_t": p.get("tstat"),
        "ic_t_nonoverlap": p.get("tstat_nonoverlap"),
        "bh_p": fdr.get("bh_adjusted_p"),
        "n_family_specs": fdr.get("n_family_specs"),
        "rank_ic": rank,
        "alpha_annual": sp.get("alpha_annual"),
        "alpha_t": sp.get("alpha_tstat"),
        "net_sharpe": net.get("sharpe"),
        "ew_sharpe": ew.get("sharpe"),
        "n_instruments": (ev.get("sample") or {}).get("n_instruments"),
        "turnover": (ev.get("turnover") or {}).get("annual_turnover"),
        "fold_positive": (ev.get("fold_ic") or {}).get("n_positive"),
        "n_folds": (ev.get("fold_ic") or {}).get("n_folds"),
    }
    return [
        {"table": f"s{i}", "key": k, "field": "value", "value": _num(v)}
        for k, v in vals.items()
        if _num(v) is not None
    ]


def condition_runs(idea_id: str) -> List[dict]:
    """Every conditional test (``cond_*``) whose spec names this idea, oldest first."""
    root, out = signal_runs_root(), []
    if not root.is_dir():
        return out
    for folder in sorted(root.glob("cond_*")):
        for run in sorted(folder.iterdir()):
            ev = _load(run / "condition_eval.json")
            if ev and idea_id in (ev.get("idea_ids") or []):
                out.append(ev)
    return sorted(out, key=lambda e: e.get("screened_at", ""))


def condition_tables(i: int, ev: dict) -> Dict[str, List[dict]]:
    rows = []
    for basis, label in (("raw", "raw"), ("vol_matched", "vol-matched")):
        for side in ("ungated", "gated"):
            d = (ev.get(basis) or {}).get(side) or {}
            cm = (ev.get("crisis_months") or {}).get(
                "mean_raw" if basis == "raw" else "mean_vol_matched"
            ) or {}
            rows.append(
                {
                    "book": f"{side}, {label}",
                    "sharpe": _num(d.get("sharpe")),
                    "cagr": _num(d.get("cagr")),
                    "vol": _num(d.get("vol")),
                    "max_dd": _num(d.get("max_drawdown")),
                    "crisis_mean": _num(cm.get(side)),
                }
            )
    worst = (ev.get("crisis_months") or {}).get("worst_5") or {}
    return {
        f"c{i}_books": rows,
        f"c{i}_worst": [
            {"month": k[:7], **{kk: _num(vv) for kk, vv in v.items()}}
            for k, v in worst.items()
        ],
    }


def condition_facts(i: int, ev: dict) -> List[dict]:
    p, fdr, cm = (
        ev.get("primary") or {},
        ev.get("fdr") or {},
        ev.get("crisis_months") or {},
    )
    vals = {
        "delta": p.get("delta"),
        "t": p.get("tstat"),
        "bh_p": fdr.get("bh_adjusted_p"),
        "n_months": cm.get("n_months"),
        "n_episodes": cm.get("n_episodes"),
        "vol_k": (ev.get("vol_match") or {}).get("k"),
        "gate_mean": (ev.get("gate") or {}).get("mean"),
    }
    return [
        {"table": f"c{i}", "key": k, "field": "value", "value": _num(v)}
        for k, v in vals.items()
        if _num(v) is not None
    ]


def idea_study(idea_id: str) -> Optional[dict]:
    """Everything one idea's study page shows; None if the idea is not in the pool."""
    idea_id = idea_id.upper()
    atoms = list(parser.mechanisms())
    atom = next((a for a in atoms if a.id == idea_id), None)
    if atom is None:
        return None
    slugs = {a.id: a.slug for a in atoms}
    card = atom.card
    queued = {e.idea_id: e for e in funnel.queue(atoms=atoms)}
    meta: Dict[str, object] = {
        "id": atom.id,
        "slug": atom.slug,
        "kind": atom.kind,
        "status": atom.status,
        "total": atom.total,
        "card": {
            "tradable_via": card.tradable_via,
            "evidence_tier": card.evidence_tier,
            "family": card.family,
            "data": card.data,
            "role": card.role,
            "sketch": card.sketch,
            "role_note": card.role_note,
        }
        if card
        else {},
        "related": [
            {"id": e.dst, "slug": slugs.get(e.dst, ""), "reason": e.reason}
            for e in atom.edges
        ],
        **entry_sections(atom),
    }
    facts = [
        {"table": "headline", "key": k, "field": "value", "value": v}
        for k, v in (
            ("total", atom.total),
            ("econ", atom.econ),
            ("dur", atom.dur),
            ("test", atom.test),
        )
        if v is not None
    ]
    if idea_id in queued:
        facts.append(
            {
                "table": "headline",
                "key": "queue_score",
                "field": "value",
                "value": queued[idea_id].score,
            }
        )
    datasets: Dict[str, List[dict]] = {}
    screens = []
    for s in card.screens if card else ():
        i = len(screens)
        run = _run_dir(s.signal or "", s.spec or "")
        ev = _load(run / "signal_eval.json") if run else None
        spec = (_load(run / "spec.json") or {}).get("manifest", {}) if run else {}
        screens.append(
            {
                "idx": i,
                "date": s.date,
                "verdict": s.verdict,
                "signal_id": s.signal,
                "spec": s.spec,
                "summary": s.summary,
                "found": ev is not None,
                "family": (ev or {}).get("family"),
                "primary_horizon": (ev or {}).get("primary_horizon"),
                "window": [
                    (ev or {}).get("sample", {}).get("first_score"),
                    (ev or {}).get("sample", {}).get("last_score"),
                ],
                "failed_baselines": (
                    ((ev or {}).get("checks") or {}).get("baselines") or {}
                ).get("failed")
                or [],
                "inputs": spec.get("inputs") or [],
                "description": spec.get("description", ""),
            }
        )
        if ev:
            datasets.update(screen_tables(i, ev))
            facts += screen_facts(i, ev)
    conditions = []
    for i, ev in enumerate(condition_runs(idea_id)):
        cond = ev.get("conditioner") or {}
        conditions.append(
            {
                "idx": i,
                "condition_id": ev.get("condition_id"),
                "verdict": ev.get("verdict"),
                "date": (ev.get("screened_at") or "")[:10],
                "family": ev.get("family"),
                "window": ev.get("window") or [],
                "universe": (ev.get("base") or {}).get("universe") or [],
                "signals": [x.get("signal") for x in cond.get("signals") or []],
                "rule": cond.get("rule") or {},
                "cost_model": ev.get("cost_model"),
            }
        )
        datasets.update(condition_tables(i, ev))
        facts += condition_facts(i, ev)
    facts.append(
        {
            "table": "headline",
            "key": "n_screens",
            "field": "value",
            "value": len(screens),
        }
    )
    facts.append(
        {
            "table": "headline",
            "key": "n_conditions",
            "field": "value",
            "value": len(conditions),
        }
    )
    datasets["facts"] = facts
    return {
        "meta": meta,
        "screens": screens,
        "conditions": conditions,
        "datasets": datasets,
    }


__all__ = ["condition_runs", "entry_sections", "idea_study"]
