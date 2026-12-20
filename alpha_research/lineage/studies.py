"""Studies, owner pages and digests for the Obsidian map (G152).

Read-only: ``knowledge/studies/*/study.yaml``, the owner-facing pages (html under ``knowledge/studies`` and ``docs``,
``report*.md``), and the research lead's daily digests in a folder outside the repo when one is given.
"""

from __future__ import annotations

import datetime as dt
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml

from alpha_research.lineage.registry import ROOT

STUDIES = ROOT / "knowledge/studies"
PAGE_ROOTS = ("knowledge/studies", "docs")
FOLDER_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_")


@dataclass
class StudyInfo:
    id: str
    folder: str  # repo path
    date: str
    title: str
    question: str
    kind: str
    status: str
    cutoff: str
    verdict: str
    next_step: str
    cards: List[str]
    pages: List[str] = field(
        default_factory=list
    )  # repo paths of its owner pages and reports


@dataclass
class Page:
    path: str  # repo path
    date: str
    title: str
    study: Optional[str]  # study id
    cards: List[str]


def _text(v) -> str:
    return " ".join(str(v).split()) if v is not None else ""


def _is_page(p: Path) -> bool:
    name = p.name.lower()
    if "template" in name:
        return False
    return (
        name.endswith((".html", ".htm"))
        or re.fullmatch(r"report(\.v\d+)?\.md", name) is not None
    )


def pages_in(folder: Path) -> List[Path]:
    return sorted(p for p in folder.rglob("*") if p.is_file() and _is_page(p))


def _with_report(pages: List[str], folder: Path, report, root: Path) -> List[str]:
    """The study's own report (study.yaml ``report``) first, then its other pages."""
    if report and (folder / str(report)).is_file():
        rel = str((folder / str(report)).relative_to(root))
        return [rel] + [p for p in pages if p != rel]
    return pages


def load_studies(root: Path = ROOT) -> List[StudyInfo]:
    out = []
    base = root / "knowledge/studies"
    for f in sorted(base.iterdir()) if base.is_dir() else []:
        y = f / "study.yaml"
        if not (f.is_dir() and FOLDER_RE.match(f.name) and y.exists()):
            continue
        d = yaml.safe_load(y.read_text(encoding="utf-8")) or {}
        cards = [str(c) for c in (d.get("ideas") or [])]
        if d.get("card") and str(d["card"]) not in cards:
            cards.insert(0, str(d["card"]))
        out.append(
            StudyInfo(
                id=str(d.get("id", f.name)),
                folder=str(f.relative_to(root)),
                date=str(d.get("date", f.name[:10])),
                title=_text(d.get("title", f.name)),
                question=_text(d.get("question")),
                kind=str(d.get("kind", "study")),
                status=str(d.get("status", "unknown")),
                cutoff=str(d.get("data_cutoff", "")),
                verdict=_text(d.get("verdict")),
                next_step=_text(d.get("next_step")),
                cards=cards,
                pages=_with_report(
                    [str(p.relative_to(root)) for p in pages_in(f)],
                    f,
                    d.get("report"),
                    root,
                ),
            )
        )
    return out


def _git_date(path: Path, root: Path) -> str:
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", str(path)],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        out = ""
    return out or dt.date.fromtimestamp(path.stat().st_mtime).isoformat()


def page_title(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")[:200_000]
    if path.suffix == ".md":
        m = re.search(r"^# (.+)$", text, re.M)
    else:
        m = re.search(r"<title>(.*?)</title>", text, re.S | re.I) or re.search(
            r"<h1[^>]*>(.*?)</h1>", text, re.S | re.I
        )
    title = re.sub(r"<[^>]+>", "", m.group(1)) if m else path.stem
    return " ".join(title.split())[:120] or path.stem


def load_pages(studies: List[StudyInfo], root: Path = ROOT) -> List[Page]:
    """Every owner page and report, newest first."""
    by_folder = {s.folder: s for s in studies}
    out = []
    for base in PAGE_ROOTS:
        for p in pages_in(root / base):
            rel = str(p.relative_to(root))
            study = next(
                (s for f, s in by_folder.items() if rel.startswith(f + "/")), None
            )
            out.append(
                Page(
                    path=rel,
                    date=study.date if study else _git_date(p, root),
                    title=page_title(p),
                    study=study.id if study else None,
                    cards=study.cards if study else [],
                )
            )
    return sorted(out, key=lambda x: (x.date, x.path), reverse=True)


@dataclass
class Digest:
    path: Path
    date: str
    title: str


def load_digests(folder: Optional[Path]) -> List[Digest]:
    """The lead's daily digests (``YYYY-MM-DD.md``, ``*.notes.md``, ``YYYYMMDD_*.html``), newest first."""
    if folder is None:
        return []
    folder = Path(folder).expanduser()
    out = []
    for p in sorted(folder.glob("*")) if folder.is_dir() else []:
        m = re.match(r"^(\d{4})-?(\d{2})-?(\d{2})", p.name)
        if not (p.is_file() and m and p.suffix in (".md", ".html")):
            continue
        if p.suffix == ".md":
            first = next(
                (
                    ln.strip()
                    for ln in p.read_text(
                        encoding="utf-8", errors="replace"
                    ).splitlines()
                    if ln.strip()
                ),
                "",
            )
            title = re.sub(r"^#+\s*", "", first)[:120] or p.stem
        else:
            title = page_title(p)
        out.append(Digest(p, f"{m.group(1)}-{m.group(2)}-{m.group(3)}", title))
    return sorted(out, key=lambda d: (d.date, d.path.name), reverse=True)
