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

import html
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import (
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
)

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


@dataclass(frozen=True)
class Kind:
    """One of the seven kinds of page (G272). Its name stands in the band and ends a file name (DX177)."""

    key: str
    zh: str
    is_: str  # what a page of this kind shows
    isnt: str  # and what it is not


#: The seven kinds, closed. A page's band (``knowledge.shared.page_look``) is drawn from these.
KINDS = {
    k.key: k
    for k in (
        Kind("explore", "数据探索", "看数据本身长什么样，想法有没有道理", "页里若有收益曲线，只是示意，不是回测"),
        Kind("backtest", "回测", "把写好的规则放到过去的行情里算一遍", "不是持仓，也不是投资建议"),
        Kind("screen", "筛选", "一条规则过一遍固定门槛，记一次试验", "不是完整的回测"),
        Kind("event", "事件研究", "放大看某段日子里怎么亏、怎么赚", "不是新的检验"),
        Kind("review", "复核", "回头检查已经做过的结果", "不改原来的数字和结论"),
        Kind("data", "数据核验", "检查数据全不全、对不对", "不看收益"),
        Kind("note", "参考资料", "综述、规则、清单和方法说明", "不是哪张卡的检验结果"),
    )
}
#: a page whose name says no kind and that ``page_kinds.yaml`` does not list: it never guesses
UNKNOWN = Kind("unknown", "没写种类", "文件名和清单都没说这一页是哪一类", "")
#: the kind of the saved pages whose name does not say it (G272)
PAGE_KINDS = "alpha_research/research/page_kinds.yaml"
MODELS = "alpha_research/research/lineage/models.yaml"  # which run is which model
HOME_COPY = "home"  # there: a saved copy of the home page, which sends the reader to the live one
_KIND_OF_WORD = {k.zh: k.key for k in KINDS.values()}
_ENDS = re.compile(r"_(" + "|".join(_KIND_OF_WORD) + r")(?:[._](?:zh|en))?\.html$")
#: the EDA step always names its notebooks so, so their kind needs no list
_NOTEBOOK_KINDS = {"eda.ipynb": "explore", "eda_walkthrough.ipynb": "explore"}

#: the type word of a page's name -> which of the two pages it can be ('' = a related page)
TYPES = {
    KINDS["explore"].zh: EXPLORATION,
    KINDS["backtest"].zh: BACKTEST,
    KINDS["screen"].zh: BACKTEST,
    KINDS["event"].zh: "",
    KINDS["review"].zh: "",
}
NAME = re.compile(
    r"^(?P<day>20\d\d-\d\d-\d\d)_(?P<card>IDEA-\d{3,})_(?P<short>.+)_(?P<type>"
    + "|".join(TYPES)
    + r")(?:[._](?:zh|en))?\.html$"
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
#: the small print under a declared page that carries no card number
SHARED_ZH = "一个市场的探索，几张卡共用"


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
    def card(self) -> str:
        """The card id in a standard name, else ''."""
        m = NAME.match(self.name)
        return m["card"] if m else ""

    @property
    def type_zh(self) -> str:
        """The type word that ends the name. A page of a market, without a card number (日期_短名_数据探索.html), has one too:
        ``card`` stays '' for it, so it is a card's exploration only when ``card_reports.yaml`` names it (G279).
        """
        m = NAME.match(self.name)
        if m:
            return m["type"]
        m = _ENDS.search(self.name)
        return m[1] if m else ""

    @property
    def kind(self) -> str:
        """``exploration``, ``backtest`` or '' (only a related page)."""
        return TYPES.get(self.type_zh, "")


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


#: the recorded run a committed page belongs to, read from its folder: a formal review's own folder, or a spec's
_RUN = re.compile(
    r"/research/(?:pool/[^/]+/runs|signals|conditions)/(?P<run>[^/]+)/[^/]+$"
)
_REVIEW = re.compile(r"/research/pool/[^/]+/runs/[^/]+/[^/]+$")


def run_of(page: Page) -> str:
    """The run a page reports: the run id of a formal review, the spec id of a screen or condition test; '' for a page
    that does not say it (a study's page, a copy in the reports folder)."""
    m = _RUN.search("/" + page.path) if page.where == "repo" else None
    return m["run"] if m else ""


def is_review(page: Page) -> bool:
    """True for a page in the folder of one formal review."""
    return page.where == "repo" and bool(_REVIEW.search("/" + page.path))


def of_run(page: Page, run: str) -> bool:
    """True when ``page`` reports ``run``. A screen's run is ``<spec id>@<hash>``: its page sits in the spec's folder."""
    return bool(run) and run_of(page) in (run, run.split("@")[0])


def spec_folders(picked: Mapping[str, "Reports"]) -> Dict[str, str]:
    """card -> the spec folder that holds its backtest page: what ``curves.choose`` puts first among equal runs."""
    return {
        card: got.backtest.page.root.rsplit("/", 1)[-1]
        for card, got in picked.items()
        if got.backtest and got.backtest.page.where == "repo"
    }


def follow(got: Reports, run: str) -> Reports:
    """The card's pages with the backtest button on the page of ``run``, the run its cover draws (G287). The page that gives
    way goes to the related pages, so nothing is hidden. A page chosen in ``card_reports.yaml`` that names no run (a
    study's own page of the test) stays, and so does everything when the run has no page: ``mismatched`` names that.
    """
    now = got.backtest
    if not run or (now and of_run(now.page, run)):
        return got
    if now and now.declared and not run_of(now.page):
        return got
    hit = next((p for p in got.related if p.kind == BACKTEST and of_run(p, run)), None)
    if hit is None:
        return got
    rest = [p for p in got.related if p.path != hit.path]
    return Reports(
        got.exploration, Pick(hit), _order([*rest, *([now.page] if now else [])])
    )


def record_of(run: str, paths: Iterable[str]) -> str:
    """The ``report.md`` this tree holds for a recorded run, '' when it holds none (a late run, another branch's)."""
    ends = (f"/runs/{run}/report.md", f"/{run.split('@')[0]}/report.md")
    return next((p for p in paths if p.endswith(ends) and _RUN.search("/" + p)), "")


def mismatched(
    picked: Mapping[str, "Reports"], drawn: Mapping[str, str], paths: Sequence[str]
) -> List[str]:
    """A cover that draws one run beside a button that opens the page of another (G287), one sentence a card. ``drawn``: card
    -> the run on its cover. Only a run whose record is in this tree counts: another branch may have recorded a later one.
    """
    bad = []
    for card, run in sorted(drawn.items()):
        got = follow(picked.get(card) or Reports(), run)
        record = record_of(run, paths)
        named = picked[card].backtest if card in picked else None
        if named and named.declared and got.backtest.page.path != named.page.path:
            bad.append(
                f"{card}: {OVERRIDES} names {named.page.path}, the page of another run than the cover's ({run}); the button "
                f"opens {got.backtest.page.path}. Take that line out"
            )
        if not (got.backtest and record):
            continue
        other = run_of(got.backtest.page)
        if other and not of_run(got.backtest.page, run):
            bad.append(
                f"{card}: the cover draws run {run}, but its 回测报告 button opens the page of another run, {other} "
                f"({got.backtest.page.path}). Make the page of {run} from {record}: python -m "
                "alpha_research.research_pack home pages --convert (a formal review needs its run in "
                f"{MODELS} first)"
            )
    return bad


def misnamed(got: Reports) -> List[Page]:
    """Committed pages of the card's own folders whose name says neither the card nor a kind, so no button leads to them:
    the rule is ``日期_卡号_短名_种类.html``."""
    return [
        p
        for p in got.related
        if p.tier == 0 and not NAME.match(p.name) and not _ENDS.search(p.name)
    ]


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


def _yaml(text: str) -> dict:
    """What the file holds, ``{}`` when it cannot be read (the page's list of sources names it)."""
    return pipeline.read_yaml(text)[0]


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
        elif card in [
            i for k in ("ideas", "reviews") for i in pipeline.ids_in(meta.get(k))
        ]:
            listed.append(folder)
    specs = []
    for path in sorted(files):
        manifest = path.endswith("/manifest.yaml") and "/pool/" in path
        if (
            manifest or path.endswith(("/signal.yaml", "/condition.yaml"))
        ) and card in pipeline.ids_in(_yaml(files[path]).get("idea_ids")):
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


def kinds_by_hand(text: str) -> Dict[str, List[str]]:
    """``page_kinds.yaml``: kind key (or ``home``) -> pieces of the paths of its pages."""
    return {
        str(k): [unicodedata.normalize("NFC", str(x)) for x in v]
        for k, v in _yaml(text).items()
        if (k in KINDS or k == HOME_COPY) and isinstance(v, list)
    }


def page_kind(rel: str, by_hand: Mapping[str, Sequence[str]]) -> str:
    """The key of one page's kind: the kind word that ends its name, else the first list of ``page_kinds.yaml`` with a piece
    of its path, else ``unknown``; ``home`` for a saved copy of the home page. ``rel`` is the path inside the reports folder
    or the repo."""
    rel = unicodedata.normalize("NFC", rel)
    name = rel.rsplit("/", 1)[-1]
    said = _ENDS.search(name)
    if said:
        return _KIND_OF_WORD[said[1]]
    if name in _NOTEBOOK_KINDS:
        return _NOTEBOOK_KINDS[name]
    return next(
        (k for k, parts in by_hand.items() if any(x in rel for x in parts)),
        UNKNOWN.key,
    )


#: where a page says its answer in a sentence or two (G272 step 3): the lead's box first, else a paragraph that opens so
_SAID_IN = ("一句话：", "结论：", "结论:")
_UNSEEN = re.compile(
    r"<(script|style|svg|template)\b.*?</\1\s*>|<!--.*?-->", re.S | re.I
)
_BLOCK_END = re.compile(
    r"</(?:p|h[1-6]|li|div|tr|td|th|section|summary|details|blockquote|table|pre)\s*>|<br\s*/?>",
    re.I,
)
_SENTENCE = re.compile(r"[^。！？]*[。！？]+[”』」）)]*|[^。！？]+$")


def lines_of(markup: str) -> List[str]:
    """The text of a page, one line per block, as a reader sees it."""
    text = _BLOCK_END.sub("\n", _UNSEEN.sub(" ", markup))
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return [line.strip() for line in text.splitlines() if line.strip()]


def conclusion(markup: str) -> str:
    """The page's own short answer, word for word as it stands there, or '' when the page gives none: the lead's
    「一句话：」, else the first paragraph that opens with 「结论：」. One sentence, two when the first is only a word
    or two; in a 结论 paragraph the sentence that opens with 结果 (the result) when there is one.
    """
    lines = lines_of(markup)
    for opener in _SAID_IN:
        for line in lines:
            rest = line[len(opener) :].strip() if line.startswith(opener) else ""
            if not rest:
                continue
            parts = [s.strip() for s in _SENTENCE.findall(rest) if s.strip()]
            if opener != _SAID_IN[0]:
                told = next((s for s in parts if s.startswith("结果")), "")
                if told:
                    return told
            short = len(parts) > 1 and len(parts[0]) < 16
            return "".join(parts[:2] if short else parts[:1])
    return ""


#: how far back 新到的页 reaches (G272 step 4)
ARRIVED_DAYS = 7
#: a page that entered main this many days after the day in its name came in late (old pages committed or renamed in
#: one go), so it counts by the day in its name
_LATE_DAYS = 3
_LEAD_DAY = re.compile(r"^(20\d\d-\d\d-\d\d)_")
_HAN = re.compile(r"[\u4e00-\u9fff]")
_KIND_TAIL = re.compile(r"[_· ]+(" + "|".join(_KIND_OF_WORD) + r")$")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
_TITLE_KIND = re.compile(
    r"(?:\s*[·|（(]|\s)\s*(?:" + "|".join(_KIND_OF_WORD) + r")\s*[)）]?\s*$"
)
_CARD_HEAD = re.compile(r"^IDEA-\d+\s*")


@dataclass(frozen=True)
class Arrived:
    """A report page that arrived lately: the day it came (:func:`arrived`). The view fills its kind, card and name."""

    day: str
    where: str  # "repo" or "reports"
    path: str
    made: str = ""  # the day in its file name
    kind: str = "unknown"
    card: str = ""
    title: str = ""


def _lead_day(path: str) -> str:
    m = _LEAD_DAY.match(path.rsplit("/", 1)[-1])
    return m[1] if m else ""


def _days_between(first: str, last: str) -> int:
    try:
        return (date.fromisoformat(last) - date.fromisoformat(first)).days
    except ValueError:  # a name with a day no calendar has
        return 0


def born_days(history: Sequence, moved: Mapping[str, str]) -> Callable[[str], str]:
    """path -> the day it first stood on main. A page renamed (``report_names.yaml``, or the same file name moved to
    another folder in one commit) keeps the day of the name it had."""
    was = {new: old for old, new in moved.items()}
    first: Dict[str, str] = {}
    for commit in reversed(history):  # oldest first
        gone = {p.rsplit("/", 1)[-1]: p for s, p in commit.files if s == "D"}
        for status, path in commit.files:
            if status != "A":
                continue
            old = gone.get(path.rsplit("/", 1)[-1])
            if old and old != path:
                was.setdefault(path, old)
            first.setdefault(path, commit.date)

    def of(path: str) -> str:
        day, seen = first.get(path, ""), {path}
        while path in was and was[path] not in seen:
            path = was[path]
            seen.add(path)
            if path in first and (not day or first[path] < day):
                day = first[path]
        return day

    return of


def arrived(
    history: Sequence,
    paths: Sequence[str],
    moved: Mapping[str, str],
    names: Sequence[str],
    today: date,
    days: int = ARRIVED_DAYS,
) -> List[Arrived]:
    """The report pages that arrived in the last ``days``: committed ones by the day they first stood on main, or by the
    day in their name when they came in more than a few days after it, and the reports folder's by the day in their name
    when main has no file of that name. Newest day first; within a day the page made last first.
    """
    since = (today - timedelta(days=days - 1)).isoformat()
    born = born_days(history, moved)
    got = []
    for path in paths:
        if _usable(path):
            day, made = born(path), _lead_day(path)
            if day and made and _days_between(made, day) > _LATE_DAYS:
                day = made
            if day >= since:
                got.append(Arrived(day, "repo", path, made))
    taken = {p.rsplit("/", 1)[-1] for p in [*paths, *moved]}
    for name in names:
        day = _lead_day(name)
        if (
            since <= day <= today.isoformat()
            and name not in taken
            and not _NOT_A_REPORT.search(name)
        ):
            got.append(Arrived(day, "reports", name, day))
    return sorted(got, key=lambda a: (a.day, a.made, a.path), reverse=True)


def name_title(path: str) -> str:
    """A page's Chinese name from its file name: the short name of a report, else the name without day, kind word and
    card number; '' when the name has no Chinese."""
    name = path.rsplit("/", 1)[-1]
    report = NAME.match(name)
    if report:
        return report["short"].replace("_", " ")
    lang = _LANG.match(name)
    stem = _KIND_TAIL.sub("", _LEAD_DAY.sub("", lang["stem"] if lang else name))
    stem = _CARD_HEAD.sub("", stem.replace("_", " "))
    return stem if _HAN.search(stem) else ""


def markup_title(markup: str) -> str:
    """The Chinese name a page gives itself in <title>, without its card number and kind word; '' when it has none."""
    m = _TITLE.search(markup)
    text = " ".join(html.unescape(m[1]).split()) if m else ""
    text = _TITLE_KIND.sub("", _CARD_HEAD.sub("", text))
    return text if _HAN.search(text) else ""


def said_kind(name: str) -> str:
    """The kind a name says after a space or a middle dot, such as ``… · 参考资料``; '' when it says none."""
    lang = _LANG.match(name)
    tail = _KIND_TAIL.search(lang["stem"] if lang else name)
    return _KIND_OF_WORD[tail[1]] if tail else ""


def same_page_key(card: str, title: str) -> Tuple[str, str]:
    """Two names of one page compare equal: work numbers and spaces do not count."""
    return card, re.sub(r"（G\d+）|·\s*G\d+|\s+", "", title)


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
    own = [p for p in mine if p.card == card]
    ranked = _order(own)
    if not ranked:
        return None
    # a formal review tests the book itself, a screen one idea in it: the review's page comes first (G287)
    top = next((p for p in ranked if is_review(p)), ranked[0])
    # two committed pages of one kind under the card's name are a choice nobody made; a version pair is one page. Beside a
    # formal review the pages of other recorded runs are no such choice: each belongs to a run of its own.
    others = (
        [
            p
            for p in ranked
            if p.where == "repo"
            and p.stem != top.stem
            and not (is_review(top) and run_of(p))
        ]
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


def reviews(files: Mapping[str, str], paths: Iterable[str]) -> List[str]:
    """The ``report.md`` of every formal review whose run is in the lineage registry: each has a page of its own (G287)."""
    listed = pipeline.read_yaml(files.get(MODELS, ""), list)[0]
    runs = {str(m["run"]) for m in listed if isinstance(m, dict) and m.get("run")}
    return [
        p
        for p in paths
        if p.endswith("/report.md")
        and _REVIEW.search("/" + p)
        and p.split("/")[-2] in runs
    ]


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
            own = p.tier == 0 and p.where == "repo"
            if own and not NAME.match(p.name) and p.path not in named:
                named.add(p.path)
                bad.append(
                    f"{card}: {p.path} is not named 日期_IDEA-编号_短名_类型.html (类型: {' / '.join(TYPES)})"
                )
    with_page = {p.rpartition("/")[0] for p in paths if NAME.match(p.split("/")[-1])}
    bad += [
        f"{p}: a formal review without its page "
        "(make it: python -m alpha_research.research_pack home pages --convert)"
        for p in reviews(files, paths)
        if p.rpartition("/")[0] not in with_page
    ]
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
        MODELS,
        *[p for p in paths if p.endswith("/cards_zh.yaml")],
        *[p for p in paths if _FINDINGS.match(p)],
    ]
    files = {
        p: (root / p).read_text(encoding="utf-8", errors="replace")
        for p in want
        if (root / p).is_file()
    }
    return paths, files
