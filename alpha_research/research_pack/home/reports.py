"""The pages of each card (G224 DX173, split in two by the owner 2026-12-22, DX178; G246).

A card shows at most TWO pages: an exploration report (探索分析报告: a broad look at the product and the data) and a
backtest report (回测报告: exactly the strategy the card describes). Every other page of the card is "related". A page is
an HTML page, with a 中文 / English switch only when both versions of that same page exist. Markdown files (eda.md,
report.md, reads.md) are not reports: they stay on GitHub for researchers.

The kind of a page is read from its file name, ``日期_IDEA-编号_短名_类型.html`` (DX177): 数据探索 is the exploration,
回测 and 筛选 are the backtest, 事件研究 and 复核 are related pages. A page without such a name (a method study, a tool's
page) is only ever a related page.

Where a card's pages are looked for, best place first (the *tier*):

0. a study folder whose ``study.yaml`` names the card in ``card:`` (its own EDA), or a spec folder of the card
   (``signals/<id>``, ``conditions/<id>``) or its pool folder (its own test);
1. a study folder whose ``study.yaml`` lists the card in ``ideas:`` or ``reviews:`` (a second look at a card that
   does not edit it, G233);
2. a committed page whose file name carries the card id;
3. a copy in the owner's reports folder whose name carries the card id (only when nothing above exists: the committed
   page is the same page, and the one that lasts).

A card's page of one kind is the page whose name carries its id. Two such pages of one kind are a choice nobody made:
``card_reports.yaml`` holds the choice, and :func:`problems` fails a card that lacks it. A card with no page of its own
shares another card's page only when ``card_reports.yaml`` says so.

Version pair: ``<name>.zh.html`` and ``<name>.en.html`` (or the plain ``<name>.html``, read as English once a ``.zh`` one
exists) in one folder are one page in two languages.

``report_names.yaml`` maps the old file names to the new ones (DX177), so that an old link still opens.

Pure functions of the repo's path list and files, so the home page (from a commit) and the pre-commit check (from the
working tree) give the same answer.
"""

from __future__ import annotations

import functools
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
#: a study's findings file: its ``page:`` may name a page kept only in the owner's reports folder (G244)
_FINDINGS = re.compile(r"^knowledge/studies/[^/]+/findings\.yaml$")
#: old page path -> new page path (DX177), so that old links keep opening
RENAMES = "alpha_research/research/report_names.yaml"
EXPLORATION, BACKTEST = "exploration", "backtest"
KIND_ZH = {EXPLORATION: "探索分析报告", BACKTEST: "回测报告"}
#: the type word of a page's name -> which of the two pages it can be ('' = a related page)
TYPES = {"数据探索": EXPLORATION, "回测": BACKTEST, "筛选": BACKTEST, "事件研究": "", "复核": ""}
NAME = re.compile(
    r"^(?P<day>20\d\d-\d\d-\d\d)_(?P<card>IDEA-\d{3,})_(?P<short>.+)_(?P<type>"
    + "|".join(TYPES)
    + r")(?:[._](?:zh|en))?\.html$"
)
#: G245 names the pages of these two folders; until then their page is the card's exploration page
PENDING_NAMES = (
    "knowledge/studies/2026-12-21_eda_fallen-angels/",
    "knowledge/studies/2026-12-21_eda_credit-cycle/",
)
#: Pages that belong to a report but are not the report: templates, episode pages, generated tear sheets, assets.
_NOT_A_REPORT = re.compile(
    r"template|skeleton|/episodes/|tearsheet|_summary\.html$|/assets/|/figures/", re.I
)
_DAY = re.compile(r"(20\d\d-\d\d-\d\d)")
_LANG = re.compile(r"^(?P<stem>.+?)(?:[._](?P<lang>zh|en))?\.html$")
TIER_ZH = {
    0: "这张卡自己的页面",
    1: "列出这张卡的研究",
    2: "文件名带卡号的页面",
    3: "主管放在报告文件夹的副本",
    9: "主管指定的页面",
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

    @property
    def pending(self) -> bool:
        return self.tier == 0 and self.path.startswith(PENDING_NAMES)

    @property
    def card(self) -> str:
        """The card id in a standard name, else ''."""
        m = NAME.match(self.name)
        return m["card"] if m else ""

    @property
    def type_zh(self) -> str:
        """The type word of a standard name, else ''."""
        m = NAME.match(self.name)
        return m["type"] if m else ""

    @property
    def kind(self) -> str:
        """``exploration``, ``backtest`` or '' (only a related page)."""
        return TYPES.get(self.type_zh, EXPLORATION if self.pending else "")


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


@dataclass
class Reports:
    """What the home page shows for one card: its two pages (either may be missing) and every other page it has."""

    exploration: Optional[Pick] = None
    backtest: Optional[Pick] = None
    related: List[Page] = field(default_factory=list)

    def get(self, kind: str) -> Optional[Pick]:
        return self.exploration if kind == EXPLORATION else self.backtest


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
) -> Dict[str, "Reports"]:
    """card -> its pages, for every card that has any."""
    names, choices = list(report_names), declared(files.get(OVERRIDES, ""))
    out = {}
    for card in cards:
        pages = candidates(card, paths, files, names, moved)
        if pages:
            out[card] = card_reports(card, pages, choices.get(card))
    return out


def card_reports(
    card: str, pages: Sequence[Page], choice: Optional[Mapping[str, str]] = None
) -> Reports:
    """The two pages of ``card`` among ``pages``, and the rest as related pages."""
    choice = choice or {}
    got = {
        kind: pick(card, pages, choice.get(kind), kind)
        for kind in (EXPLORATION, BACKTEST)
    }
    shown = {p.path for g in got.values() if g for p in (g.page, *g.versions.values())}
    # a copy in the owner's reports folder is the committed page again: related lists copies only when nothing is committed
    committed = any(p.where == "repo" for p in pages)
    rest = [
        p
        for p in _order(list(pages))
        if p.path not in shown and (p.where == "repo" or not committed)
    ]
    return Reports(got[EXPLORATION], got[BACKTEST], rest)


@functools.lru_cache(maxsize=4096)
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
        elif card in [str(i) for k in ("ideas", "reviews") for i in meta.get(k) or []]:
            listed.append(folder)
    specs = []
    for path in sorted(files):
        manifest = path.endswith("/manifest.yaml") and "/pool/" in path
        if (
            manifest or path.endswith(("/signal.yaml", "/condition.yaml"))
        ) and card in [str(i) for i in _yaml(files[path]).get("idea_ids") or []]:
            specs.append(path.rsplit("/", 1)[0])
    return mine, specs, listed


def mac_pages(card: str, files: Mapping[str, str]) -> Set[str]:
    """The pages a study of ``card`` names in its ``findings.yaml`` (``page:``). Such a page may exist only in the
    owner's reports folder (a page with exchange numbers is never committed), so a choice in ``card_reports.yaml``
    may name it although the check sees no such file."""
    mine, _, listed = own_folders(card, files)
    named = (
        _yaml(files.get(f"{folder}/findings.yaml", "")).get("page")
        for folder in (*mine, *listed)
    )
    return {str(n) for n in named if n}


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
            named = NAME.match(path.rsplit("/", 1)[-1])
            day = named["day"] if named else _day(root or path) or moved.get(root, "")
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


def declared(text: str) -> Dict[str, Dict[str, str]]:
    """``card_reports.yaml``: card id -> {exploration: path, backtest: path}, the pages the owner or lead chose (a repo
    path or a reports-folder name)."""
    out = {}
    for card, v in _yaml(text).items():
        if isinstance(v, dict):
            got = {k: str(v[k]) for k in (EXPLORATION, BACKTEST) if v.get(k)}
            if got:
                out[str(card)] = got
    return out


def renames(text: str) -> Dict[str, str]:
    """``report_names.yaml``: old page path -> new page path."""
    got = _yaml(text).get("renamed")
    return {str(k): str(v) for k, v in got.items()} if isinstance(got, dict) else {}


def pick(
    card: str,
    pages: Sequence[Page],
    choice: Optional[str] = None,
    kind: str = EXPLORATION,
) -> Optional[Pick]:
    """The card's page of one ``kind``: the declared page if it is of that kind, else the best one that carries the
    card's id. Another card's page is shared only when it is declared."""
    mine = [p for p in pages if p.kind == kind]
    if choice:
        hit = next((p for p in mine if p.path == choice), None)
        if hit is not None:
            return Pick(hit, _versions(hit, pages), [], True)
    own = [p for p in mine if p.card == card or p.pending]
    ranked = _order(own)
    if not ranked:
        return None
    top = ranked[0]
    # two committed pages of one kind under the card's name are a choice nobody made; a version pair is one page
    others = (
        [p for p in ranked if p.where == "repo" and p.stem != top.stem]
        if top.where == "repo"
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


def required(
    files: Mapping[str, str], paths: Sequence[str]
) -> Dict[str, Dict[str, str]]:
    """Cards that must have a page -> {kind: why}. A concluded EDA needs an exploration page; a recorded screen or
    condition test needs a backtest (or screen) page.

    A recorded test is a spec folder of the card that holds a ``report.md`` (the screen writes it). A concluded EDA is a
    study of ``kind: eda`` whose ``eda.md`` states its recommendation.
    """
    have = set(paths)
    out: Dict[str, Dict[str, str]] = {}
    for card, edas in pipeline._edas(dict(files), {}).items():
        if any(e.run for e in edas):
            out.setdefault(card, {})[EXPLORATION] = "探索分析已写完"
    for card in pipeline.cards(files.get(pipeline.IDEAS, "")):
        _, specs, _ = own_folders(card, files)
        if any(f"{s}/report.md" in have for s in specs):
            out.setdefault(card, {})[BACKTEST] = "有记录的试验"
    return out


def problems(
    files: Mapping[str, str],
    paths: Sequence[str],
    report_names: Iterable[str] = (),
    zh_cards: Optional[Set[str]] = None,
) -> List[str]:
    """Why the two-pages rule fails (G246); [] when it holds.

    A concluded EDA needs an exploration page and a recorded test a backtest page. Two pages of one kind under one card
    need a choice in ``card_reports.yaml``, and a choice must name a page of that kind: a committed one, or one kept on
    the owner's computer that a study of the card names (:func:`mac_pages`). A page in a card's own study or
    spec folder is named ``日期_IDEA-编号_短名_类型.html``. A card needs a Chinese line in ``cards_zh.yaml``
    (``zh_cards``, when given).
    """
    names = list(report_names)
    choices = declared(files.get(OVERRIDES, ""))
    need = required(files, paths)
    cards = list(pipeline.cards(files.get(pipeline.IDEAS, "")))
    bad: List[str] = []
    named: Set[str] = set()
    for card in sorted({*cards, *need, *choices}):
        choice, why = choices.get(card, {}), need.get(card, {})
        kept = (mac_pages(card, files) & set(choice.values())) if choice else set()
        pages = candidates(card, paths, files, [*names, *sorted(kept - set(names))])
        for kind in (EXPLORATION, BACKTEST):
            got = pick(card, pages, choice.get(kind), kind)
            if kind in choice and not (got and got.declared):
                bad.append(
                    f"{card}: card_reports.yaml names {choice[kind]} as its {kind} page, which is not one of its "
                    f"{kind} pages"
                )
            elif got is None and kind in why:
                what = (
                    "exploration page (数据探索)"
                    if kind == EXPLORATION
                    else "backtest or screen page (回测 / 筛选)"
                )
                bad.append(
                    f"{card}: {why[kind]}, but no {what} "
                    "(make it: python -m alpha_research.research_pack home pages --convert)"
                )
            elif got and got.ambiguous:
                bad.append(
                    f"{card}: two {kind} pages ({got.page.path}, {got.others[0].path}); name one in {OVERRIDES}"
                )
        for p in pages:
            own = p.tier == 0 and p.where == "repo" and not p.pending
            if own and not NAME.match(p.name) and p.path not in named:
                named.add(p.path)
                bad.append(
                    f"{card}: {p.path} is not named 日期_IDEA-编号_短名_类型.html (类型: {' / '.join(TYPES)})"
                )
    if zh_cards is not None:
        for card in cards:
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
        RENAMES,
        *[p for p in paths if p.endswith("/cards_zh.yaml")],
        *[p for p in paths if _FINDINGS.match(p)],
    ]
    files = {
        p: (root / p).read_text(encoding="utf-8", errors="replace")
        for p in want
        if (root / p).is_file()
    }
    return paths, files
