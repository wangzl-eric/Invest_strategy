"""The one report of each card (G224, owner decision DX173): its newest owner HTML page.

A card shows ONE report. It is an HTML page, with a 中文 / English switch only when both versions of that same page exist.
Markdown files (eda.md, report.md, reads.md) are not reports: they stay on GitHub for researchers.

Where a card's pages are looked for, best place first (the *tier*):

0. a study folder whose ``study.yaml`` names the card in ``card:`` (its own EDA), or a spec folder of the card
   (``signals/<id>``, ``conditions/<id>``) or its pool folder (its own test): the newest of them wins;
1. a study folder whose ``study.yaml`` lists the card in ``ideas:``;
2. a committed page whose file name carries the card id;
3. a copy in the owner's reports folder whose name carries the card id (only when nothing above exists: the committed
   page is the same page, and the one that lasts).

Among the pages of the best tier the newest one wins. In one folder an ``index.html`` is the report and its sibling pages
are details. Two different pages in the same folder with no ``index.html`` are a choice nobody made: ``card_reports.yaml``
holds the choice, and :func:`problems` fails a card that lacks it.

Version pair: ``<name>.zh.html`` and ``<name>.en.html`` (or the plain ``<name>.html``, read as English once a ``.zh`` one
exists) in one folder are one page in two languages.

Pure functions of the repo's path list and files, so the home page (from a commit) and the pre-commit check (from the
working tree) give the same answer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

import yaml

from alpha_research.research_pack.home import pipeline

#: Committed pages and assets the server may serve (``/repo/<path>``, read from ``origin/main``).
REPO_PAGES = re.compile(
    r"^(knowledge/studies|docs/data/history|docs/plans|alpha_research/research)/[^\\\r\n]+\.(html|png|svg|js|css|json)"
)
OVERRIDES = "alpha_research/research/card_reports.yaml"
#: Pages that belong to a report but are not the report: templates, episode pages, generated tear sheets, assets.
_NOT_A_REPORT = re.compile(
    r"template|skeleton|/episodes/|tearsheet|_summary\.html$|/assets/|/figures/", re.I
)
_DAY = re.compile(r"(20\d\d-\d\d-\d\d)")
_LANG = re.compile(r"^(?P<stem>.+?)(?:[._](?P<lang>zh|en))?\.html$")
TIER_ZH = {
    0: "这张卡自己的探索分析或试验",
    1: "列出这张卡的研究",
    2: "文件名带卡号的页面",
    3: "主管放在报告文件夹的副本",
    9: "主管指定的报告",
}


@dataclass(frozen=True)
class Page:
    path: str  # repo path, or the file name inside the reports folder
    where: str  # "repo" | "reports"
    tier: int
    root: str  # the study or spec folder it sits in ('' for a reports-folder copy)
    day: str = ""

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[-1]

    @property
    def directory(self) -> str:
        return self.path.rsplit("/", 1)[0] if "/" in self.path else ""

    @property
    def stem(self) -> str:
        m = _LANG.match(self.name)
        return m["stem"] if m else self.name

    @property
    def lang(self) -> str:
        m = _LANG.match(self.name)
        return (m["lang"] or "") if m else ""


@dataclass
class Pick:
    page: Page
    versions: Dict[str, Page] = field(
        default_factory=dict
    )  # {"zh": .., "en": ..} only when both exist
    others: List[Page] = field(
        default_factory=list
    )  # other pages of the same folder, a choice nobody made
    declared: bool = False  # the choice is in card_reports.yaml

    @property
    def ambiguous(self) -> bool:
        return bool(self.others) and not self.declared


def names_in(folder: Path) -> List[str]:
    """The report pages in the owner's reports folder, newest first; its own copy of the home page is left out."""
    if not folder.is_dir():
        return []
    files = [
        p for p in folder.iterdir() if p.suffix == ".html" and p.name != "研究主页.html"
    ]
    return [
        p.name for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)
    ]


def picks(
    paths: Sequence[str],
    files: Mapping[str, str],
    cards: Iterable[str],
    report_names: Iterable[str] = (),
    moved: Optional[Mapping[str, str]] = None,
) -> Dict[str, "Pick"]:
    """card -> its one report, for every card that has one."""
    names, choices = list(report_names), declared(files.get(OVERRIDES, ""))
    out = {}
    for card in cards:
        got = pick(
            card, candidates(card, paths, files, names, moved), choices.get(card)
        )
        if got:
            out[card] = got
    return out


def _yaml(text: str) -> dict:
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError:
        return {}
    return d if isinstance(d, dict) else {}


def _day(path: str) -> str:
    m = _DAY.search(path.rsplit("/", 1)[0] if "/" in path else path) or _DAY.search(
        path
    )
    return m[1] if m else ""


def _usable(path: str) -> bool:
    return (
        path.endswith(".html")
        and bool(REPO_PAGES.fullmatch(path))
        and not _NOT_A_REPORT.search(path)
    )


def _under(path: str, folder: str) -> bool:
    return path.startswith(folder + "/")


def own_folders(
    card: str, files: Mapping[str, str]
) -> Tuple[List[str], List[str], List[str]]:
    """(study folders of its own EDAs, its spec and pool folders, studies that list it), each a list of folders."""
    mine, listed = [], []
    for path in sorted(p for p in files if p.endswith("/study.yaml")):
        meta, folder = _yaml(files[path]), path.rsplit("/", 1)[0]
        if str(meta.get("card") or "") == card:
            mine.append(folder)
        elif card in [str(i) for i in meta.get("ideas") or []]:
            listed.append(folder)
    specs = []
    for path in sorted(files):
        manifest = path.endswith("/manifest.yaml") and "/pool/" in path
        if (
            manifest or path.endswith(("/signal.yaml", "/condition.yaml"))
        ) and card in [str(i) for i in _yaml(files[path]).get("idea_ids") or []]:
            specs.append(path.rsplit("/", 1)[0])
    return mine, specs, listed


def candidates(
    card: str,
    paths: Sequence[str],
    files: Mapping[str, str],
    report_names: Iterable[str] = (),
    moved: Optional[Mapping[str, str]] = None,
) -> List[Page]:
    """Every page that could be the card's report, with its tier. Not yet reduced to one."""
    moved = moved or {}
    html = [p for p in paths if _usable(p)]
    mine, specs, listed = own_folders(card, files)
    found: Dict[str, Page] = {}

    def add(path: str, tier: int, root: str) -> None:
        if path not in found:
            day = _day(root or path) or moved.get(root, "")
            found[path] = Page(path, "repo", tier, root, day)

    for tier, folders in ((0, mine), (0, specs), (1, listed)):
        for folder in folders:
            for p in html:
                if _under(p, folder):
                    add(p, tier, folder)
    num = int(card.split("-")[1])
    needle = re.compile(rf"IDEA-0*{num}(?!\d)|idea_?0*{num}(?!\d)", re.I)
    for p in html:
        if needle.search(p.rsplit("/", 1)[-1]):
            add(p, 2, "")
    out = list(found.values())
    for name in report_names:
        if name.endswith(".html") and re.search(rf"{re.escape(card)}(?!\d)", name):
            out.append(Page(name, "reports", 3, "", _day(name)))
    return _details_out(out)


def _details_out(pages: List[Page]) -> List[Page]:
    """In a folder with an ``index.html`` the other pages are its details, not reports."""
    index = {(p.where, p.directory, p.tier) for p in pages if p.name == "index.html"}
    return [
        p
        for p in pages
        if p.name == "index.html" or (p.where, p.directory, p.tier) not in index
    ]


def _order(pages: List[Page]) -> List[Page]:
    """Best tier first, then newest, then a plain page before its ``.en`` sibling and a stable path order."""
    out = sorted(pages, key=lambda p: (p.name != "index.html", p.path))
    out.sort(key=lambda p: p.day, reverse=True)
    out.sort(key=lambda p: p.tier)
    return out


def declared(text: str) -> Dict[str, str]:
    """``card_reports.yaml``: card id -> the page the owner or lead chose (a repo path or a reports-folder name)."""
    out = {}
    for card, v in _yaml(text).items():
        page = v.get("page") if isinstance(v, dict) else v
        if page:
            out[str(card)] = str(page)
    return out


def pick(
    card: str,
    pages: Sequence[Page],
    choice: Optional[str] = None,
) -> Optional[Pick]:
    """The one report of ``card``: the declared page if it is among the candidates, else the best one."""
    if choice:
        hit = next((p for p in pages if p.path == choice), None)
        if hit is not None:
            return Pick(hit, _versions(hit, pages), [], True)
    ranked = _order(list(pages))
    if not ranked:
        return None
    top = ranked[0]
    # only a card's own pages (tier 0) can be a choice nobody made; a version pair is one page
    others = (
        [
            p
            for p in ranked
            if (p.where, p.tier, p.root) == (top.where, top.tier, top.root)
            and p.stem != top.stem
        ]
        if top.tier == 0
        else []
    )
    return Pick(top, _versions(top, pages), others, False)


def _versions(page: Page, pages: Sequence[Page]) -> Dict[str, Page]:
    """``{"zh": .., "en": ..}`` when ``page``'s name has both versions in its folder, else ``{}``."""
    sib = [
        p
        for p in pages
        if p.where == page.where
        and p.directory == page.directory
        and p.stem == page.stem
    ]
    zh = next((p for p in sib if p.lang == "zh"), None)
    en = next((p for p in sib if p.lang == "en"), None) or next(
        (p for p in sib if p.lang == ""), None
    )
    return {"zh": zh, "en": en} if zh and en else {}


def tested_cards(files: Mapping[str, str], paths: Sequence[str]) -> Dict[str, str]:
    """Cards that must have a report -> why: a concluded EDA, or a recorded screen or condition test.

    A recorded test is a spec folder of the card that holds a ``report.md`` (the screen writes it). A concluded EDA is a
    study of ``kind: eda`` whose ``eda.md`` states its recommendation.
    """
    have = set(paths)
    out: Dict[str, str] = {}
    for card, edas in pipeline._edas(dict(files), {}).items():
        if any(e.run for e in edas):
            out[card] = "探索分析已写完"
    for card in pipeline.cards(files.get(pipeline.IDEAS, "")):
        _, specs, _ = own_folders(card, files)
        if any(f"{s}/report.md" in have for s in specs):
            out.setdefault(card, "有记录的试验")
    return out


def problems(
    files: Mapping[str, str],
    paths: Sequence[str],
    report_names: Iterable[str] = (),
    zh_cards: Optional[Set[str]] = None,
) -> List[str]:
    """Why the one-report rule fails (G224 step 4b); [] when it holds.

    A card with a concluded EDA or a recorded test needs one owner HTML page, and two different pages in one folder need
    a choice in ``card_reports.yaml``. A card needs a Chinese line in ``cards_zh.yaml`` (``zh_cards``, when given).
    """
    names = list(report_names)
    choices = declared(files.get(OVERRIDES, ""))
    bad: List[str] = []
    for card, why in sorted(tested_cards(files, paths).items()):
        pages = candidates(card, paths, files, names)
        got = pick(card, pages, choices.get(card))
        if card in choices and not (got and got.declared):
            bad.append(
                f"{card}: card_reports.yaml names {choices[card]}, which is not one of its pages"
            )
        elif got is None:
            bad.append(
                f"{card}: {why}, but no HTML report (make it: python -m alpha_research.research_pack home pages --convert)"
            )
        elif got.ambiguous:
            bad.append(
                f"{card}: two reports in one folder ({got.page.path}, {got.others[0].path}); "
                f"name the one in {OVERRIDES}"
            )
    if zh_cards is not None:
        for card in pipeline.cards(files.get(pipeline.IDEAS, "")):
            if card not in zh_cards:
                bad.append(
                    f"{card}: no Chinese line in alpha_research/research/cards_zh.yaml"
                )
    return bad


def working_tree(root: Path) -> Tuple[List[str], Dict[str, str]]:
    """``(paths, files)`` of the working tree: tracked and new files (not ignored ones), and the text of those the home
    page reads. What the pre-commit check and ``home pages`` see; the server reads a commit instead.
    """
    import subprocess

    out = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
        ],
        capture_output=True,
        check=True,
    ).stdout
    paths = sorted(
        {
            p
            for p in out.decode("utf-8", "replace").split("\0")
            if p and (root / p).is_file()
        }
    )
    want = [
        *pipeline.needed(paths),
        OVERRIDES,
        *[p for p in paths if p.endswith("/cards_zh.yaml")],
    ]
    files = {
        p: (root / p).read_text(encoding="utf-8", errors="replace")
        for p in want
        if (root / p).is_file()
    }
    return paths, files
