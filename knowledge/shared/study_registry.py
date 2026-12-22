"""Study registry: one ``study.yaml`` per study under ``knowledge/studies/`` (KNOW-4, 2026-10-28).

    python -m knowledge.shared.study_registry list            # one line per study
    python -m knowledge.shared.study_registry show <id>       # one study, with live input status
    python -m knowledge.shared.study_registry check           # validate every study.yaml + INDEX.md
    python -m knowledge.shared.study_registry index           # re-render knowledge/studies/INDEX.md

Each dated study folder (``YYYY-MM-DD_<topic>/``) carries a ``study.yaml`` saying what the study
asked, what it used, where its report is, what it concluded and what comes next. ``check`` enforces:

- the schema below (no unknown keys; ``id`` = folder name; ``date`` = the folder's date prefix);
- the exploratory embargo: ``data_cutoff`` ≤ ``EXPLORATORY_CUTOFF`` unless ``cutoff_override`` says why;
- inputs: a lake input names a dataset the data ledger (``docs/data/ledger.jsonl``) knows, and a
  ``signed-off`` / ``verified`` claim must be backed by a ledger event;
- linked IDEAS cards exist, and the links are reciprocal: every card in ``knowledge/reports/IDEAS.md``
  that links to ``../studies/<id>/`` is listed in that study's ``ideas``, and vice versa;
- reserved windows (G175): a study dated 2026-12-20 or later declares ``series`` and ``read_from`` per input, and
  may not overlap an active reservation in ``RESERVATIONS.yaml`` without an exception listed there
  (:mod:`knowledge.shared.reservations`);
- a local ``report`` path exists; ``INDEX.md`` matches what ``index`` would write.

``INDEX.md`` renders from the ``study.yaml`` files alone, so a new ledger event never makes it stale;
``show`` adds the ledger's current status of each lake input next to what the study recorded.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from alpha_research.kb_index import parser
from alpha_research.quant_data import tracker
from knowledge.shared import reservations, signoff_limits

REPO = Path(__file__).resolve().parents[2]
STUDIES = REPO / "knowledge" / "studies"
INDEX = "INDEX.md"
# Owner rule for exploratory work (DX42, live 2026-11-30): no study sees data after this fixed date;
# 2025-10-01 onward stays untouched for any strategy's final run. Must equal
# knowledge.shared.study_dashboard.writer.EXPLORATORY_CUTOFF and factory_config
# rigor.exploratory_cutoff (a unit test checks both).
EXPLORATORY_CUTOFF = dt.date(2025, 9, 30)

FOLDER_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_[A-Za-z0-9_.-]+$")
IDEA_RE = re.compile(r"^IDEA-\d{3}$")
STATUSES = ("active", "complete", "archived")
INPUT_CHECKS = ("signed-off", "verified", "spot-checked", "unverified")
REQUIRED = (
    "id",
    "date",
    "title",
    "question",
    "status",
    "data_cutoff",
    "inputs",
    "report",
    "ideas",
    "verdict",
    "next_step",
)
OPTIONAL = (
    "cutoff_override",
    "notes",
    "kind",
    "card",
    "reservation_exception",
    "signoff_exception",
    "reviews",
)
KINDS = ("study", "eda", "literature")
# A literature folder (G140, 2026-12-16): a review of books and papers, no data run; needs reading_list.md
# (each source scored on credibility, relevance, actionability) beside its review.
# An EDA folder (UP-21, DX42): eda_plan.md is committed before the data run, eda.md after.
INPUT_KEYS = {
    "name",
    "dataset",
    "source",
    "check",
    "note",
    "series",
    "read_from",
    "read_to",
    "frequency",
}


@dataclass
class Study:
    folder: Path
    data: Dict[str, Any]

    @property
    def id(self) -> str:
        return str(self.data.get("id", self.folder.name))

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)


@dataclass
class Report:
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


# ---------------------------------------------------------------- loading


def study_folders(root: Path = STUDIES) -> List[Path]:
    """Dated study folders (``_legacy`` and loose files are not studies)."""
    if not root.is_dir():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir() and FOLDER_RE.match(p.name))


def load(folder: Path) -> Optional[Study]:
    path = folder / "study.yaml"
    if not path.exists():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return Study(folder, data if isinstance(data, dict) else {"_invalid": data})


def load_all(root: Path = STUDIES) -> List[Study]:
    return [s for s in (load(f) for f in study_folders(root)) if s is not None]


def _as_date(v: Any) -> Optional[dt.date]:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v))
    except ValueError:
        return None


def idea_links() -> Dict[str, set]:
    """IDEA id → the study ids its IDEAS.md entry links to (``../studies/<id>/``)."""
    out: Dict[str, set] = {}
    for atom in parser.mechanisms():
        out[atom.id] = set(re.findall(r"\.\./studies/([^/)\s]+)/", atom.body))
    return out


def ledger_state(events: Optional[List[dict]] = None) -> Dict[str, Dict[str, Any]]:
    """dataset → latest ``ingest`` / ``verify`` / ``signoff`` event and its open issue ids."""
    events = tracker.read_events() if events is None else events
    state: Dict[str, Dict[str, Any]] = {}
    issues: Dict[tuple, bool] = {}
    for e in events:
        d = state.setdefault(e["dataset"], {})
        if e["kind"] in ("ingest", "verify", "signoff"):
            d[e["kind"]] = e
        elif e["kind"] in ("issue", "vendor"):
            issues[(e["dataset"], e["id"])] = True
        elif e["kind"] == "resolve":
            issues[(e["dataset"], e["id"])] = False
    for (ds, iid), is_open in sorted(issues.items()):
        if is_open:
            state.setdefault(ds, {}).setdefault("open", []).append(iid)
    return state


def ledger_status(dataset: str, state: Dict[str, Dict[str, Any]]) -> str:
    d = state.get(dataset)
    if not d:
        return "not in the data ledger"
    if d.get("signoff"):
        e = d["signoff"]
        s = f"signed off {e.get('status', '')} {e['date']}"
    elif d.get("verify"):
        e = d["verify"]
        s = f"verified {e.get('status', '')} {e['date']}"
    elif d.get("ingest"):
        s = f"ingested {d['ingest']['date']}, not verified"
    else:
        s = "notes only"
    s = re.sub(r"\s+", " ", s)
    if d.get("open"):
        s += f"; open issues {', '.join(d['open'])}"
    return s


# ---------------------------------------------------------------- validation


def validate(
    study: Study,
    links: Dict[str, set],
    state: Dict[str, Dict[str, Any]],
    reserved: Optional[List[dict]] = None,
    limits: Optional[signoff_limits.Loaded] = None,
) -> Report:
    r = Report()
    d, sid, where = study.data, study.folder.name, f"{study.folder.name}/study.yaml"
    if "_invalid" in d:
        r.errors.append(f"{where}: not a mapping")
        return r
    for key in REQUIRED:
        if key not in d:
            r.errors.append(f"{where}: missing `{key}`")
    for key in sorted(set(d) - set(REQUIRED) - set(OPTIONAL)):
        r.errors.append(f"{where}: unknown key `{key}`")
    if d.get("id") is not None and d.get("id") != sid:
        r.errors.append(f"{where}: id `{d.get('id')}` ≠ folder name `{sid}`")
    folder_date = FOLDER_RE.match(sid).group(1)
    if "date" in d and str(_as_date(d["date"])) != folder_date:
        r.errors.append(f"{where}: date `{d['date']}` ≠ folder date {folder_date}")
    for key in ("title", "question"):
        if key in d and not str(d.get(key) or "").strip():
            r.errors.append(f"{where}: `{key}` is empty")
    status = d.get("status")
    if "status" in d and status not in STATUSES:
        r.errors.append(f"{where}: status `{status}` not in {list(STATUSES)}")
    if status == "complete" and not str(d.get("verdict") or "").strip():
        r.errors.append(f"{where}: a complete study needs a `verdict`")
    if status in ("active", "complete") and not str(d.get("next_step") or "").strip():
        r.errors.append(
            f"{where}: `next_step` is empty (write `none` if there is none)"
        )

    if "data_cutoff" in d:
        cutoff = _as_date(d["data_cutoff"])
        override = str(d.get("cutoff_override") or "").strip()
        if cutoff is None:
            r.errors.append(f"{where}: data_cutoff `{d['data_cutoff']}` is not a date")
        elif cutoff > EXPLORATORY_CUTOFF and not override:
            r.errors.append(
                f"{where}: data_cutoff {cutoff} is after the exploratory cutoff "
                f"{EXPLORATORY_CUTOFF}; add `cutoff_override: <reason>` if that is intended"
            )

    inputs = d.get("inputs")
    if "inputs" in d and (not isinstance(inputs, list) or not inputs):
        r.errors.append(f"{where}: `inputs` must be a non-empty list")
        inputs = []
    for i, inp in enumerate(inputs or []):
        tag = f"{where}: inputs[{i}]"
        if not isinstance(inp, dict):
            r.errors.append(f"{tag} is not a mapping")
            continue
        for key in sorted(set(inp) - INPUT_KEYS):
            r.errors.append(f"{tag}: unknown key `{key}`")
        if not str(inp.get("name") or "").strip():
            r.errors.append(f"{tag}: missing `name`")
        if bool(inp.get("dataset")) == bool(inp.get("source")):
            r.errors.append(
                f"{tag}: give exactly one of `dataset` (lake slug) or `source`"
            )
        check = inp.get("check")
        if check not in INPUT_CHECKS:
            r.errors.append(f"{tag}: check `{check}` not in {list(INPUT_CHECKS)}")
        ds = inp.get("dataset")
        if ds:
            led = state.get(ds)
            if led is None:
                r.errors.append(f"{tag}: dataset `{ds}` is not in the data ledger")
            else:
                if check == "signed-off" and not led.get("signoff"):
                    r.errors.append(f"{tag}: `{ds}` has no sign-off in the data ledger")
                if check == "verified" and not (
                    led.get("verify") or led.get("signoff")
                ):
                    r.errors.append(
                        f"{tag}: `{ds}` has no verification in the data ledger"
                    )
                if (led.get("signoff") or {}).get("status") == "FAIL":
                    r.warnings.append(f"{tag}: `{ds}` latest sign-off is FAIL")
        elif check in ("signed-off", "verified"):
            r.errors.append(
                f"{tag}: only a lake `dataset` can be `{check}`; use spot-checked or unverified"
            )

    if reserved is None:
        reserved = reservations.load(STUDIES / reservations.REGISTER)[0]
    r.errors += [f"{where}: {e}" for e in reservations.check_study(sid, d, reserved)]
    if limits is None:
        limits = signoff_limits.load(STUDIES / signoff_limits.REGISTER)
    r.errors += [
        f"{where}: {e}"
        for e in signoff_limits.check_study(
            sid, d, limits[0], limits[1], limits[2], limits[4]
        )
    ]

    kind = d.get("kind", "study")
    if kind not in KINDS:
        r.errors.append(f"{where}: kind `{kind}` not in {list(KINDS)}")
    card = d.get("card")
    if kind == "eda":
        if not IDEA_RE.match(str(card or "")):
            r.errors.append(f"{where}: an EDA folder needs `card: IDEA-NNN`")
        elif card not in (d.get("ideas") or []):
            r.errors.append(f"{where}: card {card} must also be listed in `ideas`")
        if not (study.folder / "eda_plan.md").exists():
            r.errors.append(
                f"{where}: an EDA folder needs eda_plan.md (committed before any data run)"
            )
        if status == "complete" and not (study.folder / "eda.md").exists():
            r.errors.append(f"{where}: a complete EDA needs eda.md")
        r.errors += [f"{where}: {e}" for e in _findings_errors(study.folder)]
    elif card is not None:
        r.errors.append(f"{where}: `card` is only used with `kind: eda`")
    if kind == "literature" and not (study.folder / "reading_list.md").exists():
        r.errors.append(
            f"{where}: a literature folder needs reading_list.md (sources with their scores)"
        )

    r.errors += [f"{where}: {e}" for e in _notebook_errors(study.folder, status)]

    report = d.get("report")
    if report and not re.match(r"^https?://", str(report)):
        if not (study.folder / str(report)).exists():
            r.errors.append(f"{where}: report `{report}` does not exist")

    # reviews: cards a study looks at again without editing them (G233); their home pages list its page
    reviews = d.get("reviews")
    if "reviews" in d and not isinstance(reviews, list):
        r.errors.append(f"{where}: `reviews` must be a list of IDEA-NNN ids")
    else:
        r.errors += [
            f"{where}: `{i}` in `reviews` is not an IDEA-NNN id"
            for i in reviews or []
            if not IDEA_RE.match(str(i))
        ]

    ideas = d.get("ideas")
    if "ideas" in d and not isinstance(ideas, list):
        r.errors.append(f"{where}: `ideas` must be a list (use [] for none)")
        ideas = []
    for idea in ideas or []:
        if not IDEA_RE.match(str(idea)):
            r.errors.append(f"{where}: `{idea}` is not an IDEA-NNN id")
        elif idea not in links:
            r.errors.append(f"{where}: {idea} is not in knowledge/reports/IDEAS.md")
        elif sid not in links[idea]:
            r.errors.append(
                f"{where}: {idea} is listed but its IDEAS.md entry does not link to ../studies/{sid}/"
            )
    for idea, studies in sorted(links.items()):
        if sid in studies and idea not in (ideas or []):
            r.errors.append(
                f"{where}: {idea} links to this study in IDEAS.md; add it to `ideas`"
            )
    return r


#: A market exploration dated on or after this day leaves a notebook too (G260).
NOTEBOOK_FROM = "2026-12-23"


def _notebook_errors(folder: Path, status) -> list:
    """G260 (owner 2026-12-22): a market exploration (``exploration_plan.md``, no card) with results leaves
    ``explore_cells.py`` and the ``eda.ipynb`` built from it, so that the reader can change a parameter and run again.
    """
    if (
        folder.name[:10] < NOTEBOOK_FROM
        or not (folder / "exploration_plan.md").exists()
    ):
        return []
    if status != "complete" and not (folder / "findings.yaml").exists():
        return []
    lacking = [
        n for n in ("explore_cells.py", "eda.ipynb") if not (folder / n).exists()
    ]
    if not lacking:
        return []
    return [
        f"a market exploration dated {NOTEBOOK_FROM} or later needs {' and '.join(lacking)} "
        "(knowledge/studies/TEMPLATE.md; python -m knowledge.shared.eda notebook <folder>)"
    ]


def _findings_errors(folder: Path) -> list:
    """G247 (DX179): a concluded exploration dated REQUIRED_FROM or later keeps its findings in findings.yaml; a file
    that is present must be well formed, whatever the date."""
    import yaml

    from knowledge.shared import findings

    path = folder / findings.FILE
    if path.exists():
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            return [f"{findings.FILE} is not valid YAML ({exc})"]
        return findings.problems_in(data, folder.name)
    if folder.name in findings.missing_for(folder.parent):
        return [
            f"a concluded exploration dated {findings.REQUIRED_FROM} or later needs {findings.FILE} "
            f"({findings.MIN_FINDINGS}-{findings.MAX_FINDINGS} findings; knowledge/shared/findings.py)"
        ]
    return []


def check_all(
    root: Path = STUDIES,
    links: Optional[Dict[str, set]] = None,
    state: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Report:
    out = Report()
    links = idea_links() if links is None else links
    state = ledger_state() if state is None else state
    known = {f.name for f in study_folders(root)}
    register = root / reservations.REGISTER
    if root != STUDIES and not register.exists():
        register = STUDIES / reservations.REGISTER
    reserved, problems = reservations.load(register)
    out.errors += problems
    for ds in sorted(reservations.datasets(reserved) - set(state)):
        if root == STUDIES:
            out.errors.append(
                f"{reservations.REGISTER}: dataset `{ds}` is not in the data ledger"
            )
    limit_file = root / signoff_limits.REGISTER
    if root != STUDIES and not limit_file.exists():
        limit_file = STUDIES / signoff_limits.REGISTER
    limits = signoff_limits.load(limit_file)
    out.errors += limits[3]
    if limit_file.parent == root:
        out.warnings += signoff_limits.waiver_warnings(limits[2], known)
    if root == STUDIES:
        events = tracker.read_events()
        out.errors += signoff_limits.ledger_errors(limits[0], events)
        out.errors += signoff_limits.source_errors(limits[0], REPO)
        out.warnings += signoff_limits.unregistered_words(limits[0], events)
        for ds in sorted(signoff_limits.datasets(limits[0]) - set(state)):
            out.errors.append(
                f"{signoff_limits.REGISTER}: dataset `{ds}` is not in the data ledger"
            )
    for folder in study_folders(root):
        study = load(folder)
        if study is None:
            out.errors.append(
                f"{folder.name}: no study.yaml (template: knowledge/studies/TEMPLATE.md)"
            )
            continue
        r = validate(study, links, state, reserved, limits)
        out.errors += r.errors
        out.warnings += r.warnings
    for idea, studies in sorted(links.items()):
        for sid in sorted(studies - known):
            out.errors.append(
                f"IDEAS.md: {idea} links to ../studies/{sid}/, which is not a study folder"
            )
    index = root / INDEX
    if not index.exists() or index.read_text(encoding="utf-8") != render(
        load_all(root)
    ):
        out.errors.append(
            f"{INDEX} is out of sync — run: python -m knowledge.shared.study_registry index"
        )
    return out


# ---------------------------------------------------------------- rendering


def _cell(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().replace("|", "\\|") or "—"


def _report_link(study: Study) -> str:
    report = study.get("report")
    if not report:
        return "—"
    if re.match(r"^https?://", str(report)):
        return f"[dashboard]({report})"
    return f"[{Path(str(report)).name}]({study.folder.name}/{report})"


def _ideas_cell(study: Study) -> str:
    ideas = study.get("ideas") or []
    return ", ".join(f"[{i}](../reports/IDEAS.md#{i.lower()})" for i in ideas) or "—"


def render(studies: List[Study]) -> str:
    studies = sorted(studies, key=lambda s: str(s.get("date")), reverse=True)
    lines = [
        "# Study Index",
        "",
        "<!-- GENERATED from knowledge/studies/*/study.yaml by knowledge/shared/study_registry.py."
        " Do not edit; edit the study.yaml and run: python -m knowledge.shared.study_registry index -->",
        "",
        "Every dated study under `knowledge/studies/`, newest first. Each folder's `study.yaml` is the"
        " source; `python -m knowledge.shared.study_registry show <id>` adds the data ledger's current"
        f" status of each lake input. Exploratory data stop at {EXPLORATORY_CUTOFF} unless a study"
        " records an override.",
        "",
        "| Study | Date | Status | Data to | Report | IDEAS cards |",
        "|---|---|---|---|---|---|",
    ]
    for s in studies:
        cutoff = str(s.get("data_cutoff") or "—")
        if s.get("cutoff_override"):
            cutoff += " (override)"
        lines.append(
            f"| [{_cell(s.get('title'))}]({s.folder.name}/) | {s.get('date')} | {s.get('status')} "
            f"| {cutoff} | {_report_link(s)} | {_ideas_cell(s)} |"
        )
    for s in studies:
        lines += [
            "",
            f"## {_cell(s.get('title'))}",
            "",
            f"`{s.id}` · {s.get('status')} · data to {s.get('data_cutoff')}",
            "",
            f"- **Question**: {_cell(s.get('question'))}",
            f"- **Verdict**: {_cell(s.get('verdict'))}",
            f"- **Next step**: {_cell(s.get('next_step'))}",
        ]
        if s.get("cutoff_override"):
            lines.append(f"- **Cutoff override**: {_cell(s.get('cutoff_override'))}")
        lines += ["", "| Input | From | Check |", "|---|---|---|"]
        for inp in s.get("inputs") or []:
            src = (
                f"lake `{inp['dataset']}`"
                if inp.get("dataset")
                else _cell(inp.get("source"))
            )
            note = f" — {_cell(inp['note'])}" if inp.get("note") else ""
            lines.append(
                f"| {_cell(inp.get('name'))} | {src} | {inp.get('check')}{note} |"
            )
    return "\n".join(lines).rstrip() + "\n"


def write_index(root: Path = STUDIES) -> Path:
    path = root / INDEX
    path.write_text(render(load_all(root)), encoding="utf-8")
    return path


# ---------------------------------------------------------------- CLI


def _show(study: Study, state: Dict[str, Dict[str, Any]]) -> str:
    d = study.data
    out = [
        f"{study.id} — {d.get('title')}",
        f"  status       {d.get('status')}",
        f"  data cutoff  {d.get('data_cutoff')}"
        + (f"  (override: {d['cutoff_override']})" if d.get("cutoff_override") else ""),
        f"  question     {_cell(d.get('question'))}",
        f"  report       {d.get('report') or '—'}",
        f"  ideas        {', '.join(d.get('ideas') or []) or '—'}",
        f"  verdict      {_cell(d.get('verdict'))}",
        f"  next step    {_cell(d.get('next_step'))}",
        "  inputs",
    ]
    for inp in d.get("inputs") or []:
        line = f"    - {inp.get('name')}: {inp.get('check')}"
        if inp.get("dataset"):
            line += f"  [{inp['dataset']} — ledger now: {ledger_status(inp['dataset'], state)}]"
        else:
            line += f"  [{inp.get('source')}]"
        out.append(line)
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m knowledge.shared.study_registry",
        description=__doc__.split("\n")[0],
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="one line per study")
    s = sub.add_parser("show", help="one study, with the ledger's current input status")
    s.add_argument("study_id")
    sub.add_parser("check", help="validate every study.yaml and INDEX.md")
    sub.add_parser("index", help="re-render knowledge/studies/INDEX.md")
    a = p.parse_args(argv)

    if a.cmd == "list":
        for st in sorted(load_all(), key=lambda x: str(x.get("date")), reverse=True):
            print(
                f"{st.id:<44} {st.get('status', '?'):<9} data≤{st.get('data_cutoff')}  "
                f"ideas: {', '.join(st.get('ideas') or []) or '—'}"
            )
        missing = [f.name for f in study_folders() if load(f) is None]
        for name in missing:
            print(f"{name:<44} (no study.yaml)")
    elif a.cmd == "show":
        st = next((x for x in load_all() if x.id == a.study_id), None)
        if st is None:
            print(f"no study `{a.study_id}` (try: list)", file=sys.stderr)
            return 1
        print(_show(st, ledger_state()))
    elif a.cmd == "check":
        r = check_all()
        for w in r.warnings:
            print(f"warning: {w}")
        for e in r.errors:
            print(f"error: {e}")
        if r.errors:
            return 1
        print(f"study registry OK ({len(load_all())} studies)")
    elif a.cmd == "index":
        print(write_index())
    return 0


if __name__ == "__main__":
    sys.exit(main())
