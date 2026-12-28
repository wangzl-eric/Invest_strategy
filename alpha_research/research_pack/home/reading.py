"""研报探索 on the research home page (G298, owner by voice, 2026-12-24).

``/reading`` shows what was learned from research reports: ways of working, ideas and one note a report. The reports
are licensed, so every word of them and of the notes stays on this computer, in ``data/research_feed/private/``
(git-ignored). The page is read from those files at every load; nothing of it is committed, built or exported, and
this module holds no text of any report.

The notes are written by hand (by a person or an agent), so reading them never fails: a file or an entry that is not
in the agreed form is left out and named in one line, on the page and in ``home reading --check``. The daily feed's
own machine notes are listed beside them as 机器初读.
"""

from __future__ import annotations

import html
import json
import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Dict, Iterator, List, Optional, Tuple
from urllib.parse import quote

import yaml

if TYPE_CHECKING:  # pragma: no cover
    from alpha_research.research_pack.home import page

NAME = "研报探索"
TOPICS = tuple("趋势 持有收益 波动率 跨资产 组合和仓位 检验方法 资金流和日历 宏观 机器学习 成本和执行 市场机制 股票选择".split())
KINDS = ("系统策略", "方法", "市场机制", "市场观点")
NOTHING = "没有可用的"
VERDICTS = ("有做法", "有想法", "两样都有", NOTHING)
#: a word of the form that does not explain itself on a row -> what the page says
SAID = {"两样都有": "有做法，也有想法"}
#: the order of the lessons on the page: what waits on the owner first, then what is worth a test
NEXT = ("要你定", "值得试", "已经在改", "不用改")
STATES = ("检查中", "草稿", "已成卡", "不做")
DROPPED = "不做"

# ----------------------------------------------------------------------------- the folder and the menu
_SHOWN: ContextVar[bool] = ContextVar("reading_column", default=False)


def private(data: Path) -> Path:
    """The git-ignored base that a note's ``file:`` and ``text:`` are relative to."""
    return Path(data) / "research_feed/private"


def folder(data: Path) -> Path:
    return private(data) / "reading"


@contextmanager
def offered(data: Path) -> Iterator[None]:
    """While a page of the live server is made: the menu has the column when this computer has its folder. Off
    everywhere else, so a saved copy and the friends' edition cannot get the link."""
    token = _SHOWN.set(folder(data).is_dir())
    try:
        yield
    finally:
        _SHOWN.reset(token)


def nav(findings: str, here: bool = False) -> str:
    """The menu entry that follows 发现库, whose address ``findings`` gives the base; '' when not offered."""
    if not (findings and _SHOWN.get()):
        return ""
    url = html.escape(findings.rsplit("/", 1)[0] + "/reading")
    mark = ' aria-current="page"' if here else ""
    return f'<a{mark} href="{url}">{NAME}</a>'


# ----------------------------------------------------------------------------- the forms
Test = Callable[[Any], bool]


def _said(x: Any) -> bool:
    return isinstance(x, str) and bool(x.strip())


def _text(x: Any) -> bool:
    return x is None or isinstance(x, str)


def _day(x: Any) -> bool:
    return isinstance(x, date) or _said(x)


def _one(words: Tuple[str, ...]) -> Test:
    return lambda x: isinstance(x, str) and x in words


def _ids(x: Any) -> bool:
    return isinstance(x, list) and all(isinstance(i, str) for i in x)


def _points(x: Any) -> bool:
    return (
        isinstance(x, list)
        and bool(x)
        and all(
            isinstance(i, dict)
            and _said(i.get("zh"))
            and isinstance(i.get("p"), (int, str, type(None)))
            for i in x
        )
    )


NOTE: Dict[str, Test] = {
    "id": _said,
    "library": _text,
    "file": _text,
    "text": _text,
    "title": _said,
    "house": _said,
    "date": lambda x: x is None or _day(x),
    "read": _day,
    "pages": lambda x: x is None or isinstance(x, int),
    "kind": _one(KINDS),
    "topic": lambda x: isinstance(x, list)
    and 1 <= len(x) <= 2
    and all(_one(TOPICS)(t) for t in x),
    "title_zh": _said,
    "asks": _said,
    "how": _points,
    "found": _points,
    "trust": lambda x: _points(x) and all(isinstance(i.get("good"), bool) for i in x),
    "use": lambda x: x is None
    or isinstance(x, list)
    and all(
        isinstance(i, dict)
        and _said(i.get("zh"))
        and _text(i.get("lesson"))
        and _text(i.get("idea"))
        for i in x
    ),
    "verdict": _one(VERDICTS),
    "why": _said,
}
LESSON: Dict[str, Test] = {
    "id": _said,
    "topic": _one(TOPICS),
    "zh": _said,
    "they": _said,
    "why": _said,
    "ours": _said,
    "where": _text,
    "next": _one(NEXT),
    "next_zh": _text,
    "doubts": _text,
    "seen": _ids,
}
IDEA: Dict[str, Test] = {
    "id": _said,
    "zh": _said,
    "who_pays": _said,
    "stops": _said,
    "state": _one(STATES),
    "card": lambda x: x is None
    or isinstance(x, str)
    and bool(re.fullmatch(r"IDEA-\d{3}", x)),
    "why": _text,
    "seen": _ids,
}


def wrong(entry: Any, form: Dict[str, Test]) -> str:
    """What is wrong with one entry, in one line; '' when it is in the form. Field names only, never their words."""
    if not isinstance(entry, dict):
        return "不是一组“字段: 内容”"
    missing = [k for k in form if k not in entry]
    bad = [k for k, test in form.items() if k in entry and not test(entry[k])]
    said = [f"缺 {'、'.join(missing)}"] if missing else []
    if bad:
        said.append(f"{'、'.join(bad)} 的写法或用词不对")
    return "，".join(said)


# ----------------------------------------------------------------------------- reading the files
@dataclass
class Shelf:
    notes: List[dict] = field(default_factory=list)  # newest read first
    lessons: List[dict] = field(default_factory=list)
    ideas: List[dict] = field(default_factory=list)
    skipped: Dict[str, str] = field(default_factory=dict)  # library id -> why not read
    machine: List[dict] = field(default_factory=list)  # not read in full by anybody
    broken: List[Tuple[str, str]] = field(default_factory=list)  # (which, what)


def _yaml(path: Path, broken: List[Tuple[str, str]]) -> Any:
    """The file's content; None when it is missing, empty or cannot be read (then it is named in ``broken``)."""
    if not path.exists():
        return None
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - no file may take the page down
        mark = getattr(exc, "problem_mark", None)
        line = f"（第 {mark.line + 1} 行附近）" if mark else ""
        broken.append((path.name, f"整个文件读不出来{line}"))
        return None


def _entries(path: Path, form: Dict[str, Test], broken: list) -> List[dict]:
    got = _yaml(path, broken)
    if got is None:
        return []
    if not isinstance(got, list):
        broken.append((path.name, "整个文件应当是一个列表"))
        return []
    out: List[dict] = []
    for n, entry in enumerate(got, 1):
        said = wrong(entry, form)
        if not said and any(entry["id"] == e["id"] for e in out):
            said = "id 和前面的重复"
        if said:
            broken.append((f"{path.name} 第 {n} 条", said))
        else:
            out.append(entry)
    return out


def _notes(where: Path, broken: list) -> List[dict]:
    out = []
    for path in sorted(where.glob("*.yaml")):
        if path.name.startswith("."):
            continue
        before = len(broken)
        got = _yaml(path, broken)
        if len(broken) > before:
            continue
        said = wrong(got, NOTE)
        if not said and (
            got["id"] != path.stem or not re.fullmatch(r"R-\d{4}", path.stem)
        ):
            said = "文件名要是 R-四位数字.yaml，并且和 id 一样"
        if said:
            broken.append((path.name, said))
        else:
            out.append(got)
    return sorted(out, key=lambda n: (str(n["read"]), n["id"]), reverse=True)


#: catalog.json is large: path -> (the file's change time and size, its entries that have a machine note)
_CATALOG: Dict[Path, Tuple[Tuple[int, int], List[dict]]] = {}


def _catalog(path: Path, broken: list) -> List[dict]:
    try:
        at = path.stat()
    except OSError:
        return []
    stamp = (at.st_mtime_ns, at.st_size)
    held = _CATALOG.get(path)
    if held and held[0] == stamp:
        return held[1]
    try:
        got = json.loads(path.read_text(encoding="utf-8")).items()
        rows = [
            {
                "library": str(k),
                "title": str(v.get("title") or "（没有题目）"),
                "day": str(v.get("day") or ""),
                "read_on": str(v.get("read_on") or v.get("day") or ""),
                "stem": str(v["stem"]),
            }
            for k, v in got
            if isinstance(v, dict) and v.get("stem")
        ]
    except (
        Exception
    ):  # noqa: BLE001 - half written or not a mapping: one line, no page lost
        broken.append((path.name, "读不出来，机器初读没有列出"))
        return []
    _CATALOG[path] = (stamp, rows)
    return rows


def load(data: Path) -> Shelf:
    """Everything the page shows, read now."""
    here, s = folder(data), Shelf()
    s.notes = _notes(here / "reports", s.broken)
    s.lessons = _entries(here / "lessons.yaml", LESSON, s.broken)
    s.lessons.sort(key=lambda x: NEXT.index(x["next"]))
    s.ideas = _entries(here / "ideas.yaml", IDEA, s.broken)
    skipped = _yaml(here / "skipped.yaml", s.broken)
    if skipped is not None and not isinstance(skipped, dict):
        s.broken.append(("skipped.yaml", "整个文件应当是“编号: 说明”"))
        skipped = None
    for key, entry in (skipped or {}).items():
        if isinstance(entry, dict) and _said(entry.get("zh")):
            s.skipped[str(key)] = entry["zh"]
        else:
            s.broken.append((f"skipped.yaml 的 {str(key)[:40]}", "缺 zh"))
    ideas = private(data) / "ideas"
    read = {n["library"] for n in s.notes if n["library"]}
    s.machine = sorted(
        (
            r
            for r in _catalog(ideas / "catalog.json", s.broken)
            if r["library"] not in read
            and (ideas / "reports" / r["day"] / f"{r['stem']}.idea.md").is_file()
        ),
        key=lambda r: (r["read_on"], r["day"], r["title"]),
        reverse=True,
    )
    return s


# ----------------------------------------------------------------------------- the original file
def _pdf(data: Path, rel: str) -> Optional[Path]:
    """The PDF a note names as ``rel``, only when it lies inside the private folder."""
    if ".." in rel.split("/"):
        return None
    try:
        root = private(data).resolve()
        path = (root / rel).resolve()
        path.relative_to(root)
        if path.suffix.lower() != ".pdf" or not path.is_file():
            return None
    except (ValueError, OSError):
        return None
    return path


def original(data: Path, rel: str) -> Optional[Path]:
    """What ``/reading/file/<rel>`` serves: a PDF that a note names, or None."""
    if not folder(data).is_dir():
        return None
    named = {n["file"] for n in _notes(folder(data) / "reports", []) if n["file"]}
    return _pdf(data, rel) if rel in named else None


# ----------------------------------------------------------------------------- the check
_WHERE = re.compile(
    r"[A-Za-z0-9_.\-/]+\.(?:py|md|yaml|yml|toml|json|sh|csv)(?![A-Za-z0-9_])"
)


def gone(lessons: List[dict], root: Path) -> List[Tuple[str, str]]:
    """(lesson, file) of every ``where:`` that names a file the checkout no longer has."""
    return [
        (x["id"], rel)
        for x in lessons
        for rel in _WHERE.findall(x["where"] or "")
        if not (root / rel).is_file()
    ]


def report(data: Path, root: Path, check: bool = False) -> int:
    """``home reading``: counts, broken notes, lessons whose file is gone. Prints ids and field names, never a word of
    a note. With ``check``: exit 1 on a broken note or a gone file; exit 2 when there is no folder to check.
    """
    if not folder(data).is_dir():
        print(f"no reading folder on this computer: {folder(data)}")
        return 2
    s = load(data)
    print(
        f"notes {len(s.notes)}, lessons {len(s.lessons)}, ideas {len(s.ideas)}, skipped {len(s.skipped)}, "
        f"machine notes not read in full {len(s.machine)}"
    )
    for which, what in s.broken:
        print(f"BROKEN {which}: {what}")
    lost = gone(s.lessons, root)
    for lesson, rel in lost:
        print(f"GONE   {lesson}: {rel} (named in where) is not in this checkout")
    ids = {n["id"] for n in s.notes}
    for entry in [*s.lessons, *s.ideas]:
        unknown = [i for i in entry["seen"] if i not in ids]
        if unknown:
            print(f"WARN   {entry['id']}: seen names no readable note: {unknown}")
    for n in s.notes:
        if n["file"] and not _pdf(data, n["file"]):
            print(f"WARN   {n['id']}: file is not a PDF inside the private folder")
    if not check:
        return 0
    bad = len(s.broken) + len(lost)
    print(f"{'FAIL' if bad else 'OK'}: {bad} problem(s)")
    return 1 if bad else 0


# ----------------------------------------------------------------------------- the page
# Colours are the page's tokens. Every block of text stops at 50em, about 50 Chinese characters; the grids add columns.
# G272: each section's title stands on the desk and each thing under it (a lesson, an idea, a report) on a white card.
CSS = (
    ".rh .rh-top .rh-in,.rh .rh-panes{max-width:none}"
    ".rh .rh-rd{overflow-wrap:anywhere}"
    ".rh .rh-rd p,.rh .rh-rd li,.rh .rh-rd h3{max-width:50em}"
    ".rh .rh-rd h4{font-size:13px;color:var(--desk-ink2);margin:8px 0 2px}"
    ".rh .rh-rd h3{margin:4px 0 6px}"
    ".rh .rh-rd p.rh-lead{font-size:var(--desk-size-head);line-height:1.55;max-width:none}"
    ".rh .rh-rd.rh-part{background:transparent;border-radius:0;padding:8px 0 0}"
    ".rh .rh-rdgrid{display:grid;gap:8px;align-items:start;margin:10px 0}"
    ".rh .rh-rdlessons,.rh .rh-rdideas{grid-template-columns:repeat(auto-fill,minmax(min(520px,100%),1fr))}"
    ".rh .rh-rdlessons>details[open]{grid-column:1/-1}"
    ".rh .rh-rdnotes{grid-template-columns:repeat(auto-fill,minmax(min(520px,100%),1fr))}"
    ".rh .rh-rdthree{display:grid;gap:4px 20px;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr))}"
    ".rh .rh-rdbox{background:var(--desk-sheet);border-radius:var(--desk-corner-card);padding:14px 20px;min-width:0;"
    "scroll-margin-top:110px}"
    ".rh .rh-rdgrid>details{margin:0;min-width:0;scroll-margin-top:110px;background:var(--desk-sheet);"
    "border-radius:var(--desk-corner-card)}"
    # an entry fills its cell; the title is bold, the line under it is not (the shared fold key is bold and narrow)
    ".rh .rh-rdgrid>details>summary{display:block;padding:14px 20px 12px;border-radius:var(--desk-corner-card);"
    "background:transparent;color:var(--desk-ink);font-weight:400}"
    ".rh .rh-rdgrid>details>summary:hover{background:var(--desk-accent-soft)}"
    ".rh .rh-rdgrid>details>.rh-body{padding:4px 20px 16px 34px}"
    ".rh .rh-rdsum{display:inline-block;width:calc(100% - 18px);vertical-align:top}"
    ".rh .rh-rdsum>span{display:block;max-width:50em}"
    ".rh .rh-rdsum b{color:var(--desk-ink);font-size:var(--desk-size-name);line-height:1.5}"
    ".rh .rh-rdsum .rh-rdnext{color:var(--desk-ink)}"
    ".rh .rh-rdnone{color:var(--desk-ink2);font-weight:400}"
    ".rh .rh-rdmeta{font-size:13px;color:var(--desk-ink2)}"
    ".rh .rh-rdp,.rh a.rh-rdp{font-size:13px;color:var(--desk-ink2);white-space:nowrap}"
    ".rh .rh-rdfilters{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;font-size:var(--desk-size-small);"
    "background:var(--desk-sheet);border-radius:var(--desk-corner-card);padding:12px 20px}"
    ".rh .rh-rdfilters label{white-space:nowrap;cursor:pointer}"
    ".rh .rh-rdbreak{flex-basis:100%;height:0}"
    "@media (max-width:760px){.rh .rh-rdbox,.rh .rh-rdgrid>details,.rh .rh-rdgrid>details>summary,"
    ".rh .rh-rdfilters{border-radius:22px}.rh .rh-rdbox,.rh .rh-rdgrid>details>summary{padding:12px 16px 10px}"
    ".rh .rh-rdgrid>details>.rh-body{padding:4px 16px 14px}.rh .rh-rd p.rh-lead{font-size:var(--desk-size-name)}"
    ".rh .rh-rdfilters{row-gap:0}.rh .rh-rdfilters label{display:inline-flex;align-items:center;min-height:40px}"
    ".rh li>a:only-child{display:inline-block;padding:9px 0}}"
)

SCRIPT = """
(function(){
  function all(s){ return [].slice.call(document.querySelectorAll(s)); }
  var notes=all('.rh-rdnote'), count=document.getElementById('rd-count');
  var useful=document.getElementById('rd-useful'), machine=document.getElementById('rd-machine');
  var list=document.getElementById('rd-mlist'), hint=document.getElementById('rd-mhint');
  var also=document.getElementById('rd-malso');
  function apply(){
    var want=all('input[name=rd-topic]:checked').map(function(b){ return b.value; });
    var only=!!(useful&&useful.checked), shown=0;
    notes.forEach(function(d){
      var have=(d.getAttribute('data-topic')||'').split(' ');
      var ok=(!want.length||want.some(function(w){ return have.indexOf(w)>=0; }))
        &&(!only||d.getAttribute('data-useful')==='1');
      d.style.display=ok?'':'none'; if(ok) shown++;
    });
    if(count) count.textContent=shown;
    if(machine){
      var on=machine.checked, narrowed=want.length>0||only;
      also.style.display=on&&!narrowed?'':'none';
      list.style.display=on&&!narrowed?'':'none';
      hint.style.display=on&&narrowed?'':'none';
    }
  }
  function jump(){
    var d=document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if(!d||!d.closest('.rh-rd')) return;
    for(var up=d;up;up=up.parentElement) if(up.tagName==='DETAILS') up.open=true;
    d.style.display=''; d.scrollIntoView();
  }
  all('#rd-filters input').forEach(function(b){ b.addEventListener('change',apply); });
  document.addEventListener('click',function(e){
    if(e.target.closest&&e.target.closest('.rh-rd a[href^="#"]')) setTimeout(jump,0);
  });
  window.addEventListener('hashchange',jump); apply(); jump();
})();
"""


def _e(x: Any) -> str:
    # a YAML escape can make half a character pair, which cannot be sent
    return html.escape(str(x).encode("utf-8", "replace").decode("utf-8"), quote=True)


def _pill(word: str, kind: str = "") -> str:
    return f'<span class="rh-pill{kind}">{_e(word)}</span>'


def _part(title: str, subtitle: str, body: str) -> str:
    return (
        f'<section class="rh-panel rh-rd rh-part"><div class="rh-phead"><h2>{title}</h2>'
        f'<p class="rh-sub">{subtitle}</p></div>{body}</section>'
    )


def _empty(words: str) -> str:
    return f'<p class="rh-mute">{words}</p>'


def _from(seen: List[str], titles: Dict[str, str]) -> str:
    """The reports something was learned from, by their Chinese line, each a link to its note below."""
    return _bullets(
        [
            f'<a href="#{_e(i)}">{_e(titles[i])}</a>'
            if i in titles
            else f"{_e(i)}（这份笔记现在读不到）"
            for i in seen
        ]
    )


def _lesson(x: dict, titles: Dict[str, str]) -> str:
    """Closed: the sentence and what we do about it. Open: theirs, why, ours side by side. What waits for the owner
    is open from the start."""
    owner = x["next"] == "要你定"
    step = (
        f'<span class="rh-rdnext">下一步：{_e(x["next_zh"])}</span>' if x["next_zh"] else ""
    )
    from_ = (
        f'<h4>来自 {len(x["seen"])} 份研报</h4>{_from(x["seen"], titles)}'
        if x["seen"]
        else ""
    )

    def small(label: str, key: str) -> str:
        said = f"{label}：{_e(x[key])}"
        return f'<p class="rh-small rh-mute">{said}</p>' if x[key] else ""

    return (
        f'<details id="{_e(x["id"])}"{" open" if owner else ""}><summary><span class="rh-rdsum">'
        f'<span>{_pill(x["next"], " rh-owner" if owner else "")} <span class="rh-tag">{_e(x["topic"])}</span></span>'
        f'<span><b>{_e(x["zh"])}</b></span>{step}</span></summary>'
        '<div class="rh-body"><div class="rh-rdthree">'
        f'<div><h4>他们怎么做</h4><p>{_e(x["they"])}</p></div>'
        f'<div><h4>为什么有道理</h4><p>{_e(x["why"])}</p></div>'
        f'<div><h4>我们现在怎么做</h4><p>{_e(x["ours"])}</p></div></div>'
        + small("哪里可能不对", "doubts")
        + from_
        + small("核对过的地方（给研究员看）", "where")
        + "</div></details>"
    )


def _idea(x: dict, links: "page.Links", titles: Dict[str, str]) -> str:
    card = (
        f' <a href="{_e(links.topic(x["card"]))}">看卡片 {_e(x["card"])}</a>'
        if x["card"]
        else ""
    )
    why = f' {_e(x["why"])}' if x["why"] else ""
    from_ = "；".join(
        f'<a href="#{_e(i)}">{_e(titles[i])}</a>' for i in x["seen"] if i in titles
    )
    return (
        f'<div class="rh-rdbox" id="idea-{_e(x["id"])}"><p><b>{_e(x["id"])}．{_e(x["zh"])}</b></p>'
        f'<p>{_pill(x["state"])}{why}{card}</p>'
        f'<p><span class="rh-mute">谁在付钱</span>　{_e(x["who_pays"])}</p>'
        f'<p><span class="rh-mute">什么情况就停</span>　{_e(x["stops"])}</p>'
        + (f'<p class="rh-small rh-mute">来自研报：{from_}</p>' if from_ else "")
        + "</div>"
    )


def _ideas(ideas: List[dict], links: "page.Links", titles: Dict[str, str]) -> str:
    if not ideas:
        return _empty("还没有留下的想法。")
    kept = [x for x in ideas if x["state"] != DROPPED]
    dropped = [x for x in ideas if x["state"] == DROPPED]
    grid = '<div class="rh-rdgrid rh-rdideas">'
    out = (
        grid + "".join(_idea(x, links, titles) for x in kept) + "</div>"
        if kept
        else _empty("现在没有还留着的想法。")
    )
    if dropped:
        out += (
            f'<details><summary>看过以后决定不做的 {len(dropped)} 个</summary><div class="rh-body">{grid}'
            + "".join(_idea(x, links, titles) for x in dropped)
            + "</div></div></details>"
        )
    return out


def _page_no(p: Any, file: str) -> str:
    """The page a point stands on; with the original on this computer, a link that opens it there."""
    if p in (None, ""):
        return ""
    if file and isinstance(p, int):
        return f' <a class="rh-rdp" href="{file}#page={p}" target="_blank">第 {p} 页</a>'
    return f' <span class="rh-rdp">第 {_e(p)} 页</span>'


def _bullets(rows: List[str]) -> str:
    return "<ul>" + "".join(f"<li>{r}</li>" for r in rows) + "</ul>"


def _points_of(rows: List[dict], file: str) -> str:
    return _bullets([_e(x["zh"]) + _page_no(x.get("p"), file) for x in rows])


def _note(n: dict, data: Path, lessons: Dict[str, str], ideas: Dict[str, str]) -> str:
    topics = "、".join(n["topic"])
    day = f"报告日期 {n['date']}" if n["date"] else "报告日期没写"
    uses = []
    for u in n["use"] or []:
        more = ""
        if u.get("lesson") in lessons:
            more += f'　<a href="#{_e(u["lesson"])}">做法：{_e(lessons[u["lesson"]])}</a>'
        if u.get("idea") in ideas:
            more += f'　<a href="#idea-{_e(u["idea"])}">想法：{_e(ideas[u["idea"]])}</a>'
        uses.append(_e(u["zh"]) + more)
    pages = f"，{n['pages']} 页" if n["pages"] else ""
    file = (
        "/reading/file/" + _e(quote(n["file"]))
        if n["file"] and _pdf(data, n["file"])
        else ""
    )
    if file:
        link = f'<a href="{file}" target="_blank">打开原文</a>（{_e(n["house"] + pages)}）。点下面的页码，会翻到那一页'
    else:
        link = (
            f'<span class="rh-mute">这台电脑上没有可以打开的原文文件（{_e(n["house"] + pages)}）。</span>'
        )
    facts = f"原题：{n['title']} · 类型：{n['kind']} · {n['id']}，细读于 {n['read']}"
    none = n["verdict"] == NOTHING
    body = [
        ("它想回答什么", f'<p>{_e(n["asks"])}</p>'),
        ("他们怎么做的", _points_of(n["how"], file)),
        ("他们说发现了什么", _points_of(n["found"], file)),
        (
            "哪里信得过、哪里要打折",
            _bullets(
                [
                    f'<span class="rh-tag">{"信得过" if x["good"] else "要打折"}</span>{_e(x["zh"])}'
                    for x in n["trust"]
                ]
            ),
        ),
        ("对我们有什么用", _bullets(uses) if uses else _empty("没有。")),
    ]
    return (
        f'<details class="rh-rdnote" id="{_e(n["id"])}" data-topic="{_e(" ".join(n["topic"]))}" '
        f'data-useful="{int(not none)}"><summary><span class="rh-rdsum">'
        f'<span><b>{_e(n["title_zh"])}</b></span>'
        f'<span class="rh-rdmeta">{_e(day)} · {_e(topics)} · {_pill(SAID.get(n["verdict"], n["verdict"]), " rh-rdnone" if none else "")}</span>'
        f'<span>{_e(n["why"])}</span></span></summary><div class="rh-body">'
        + f"<p>{link}</p>"
        + "".join(f"<h4>{title}</h4>{said}" for title, said in body)
        + f'<p class="rh-small rh-mute">{_e(facts)}</p></div></details>'
    )


def _tally(lessons: List[dict]) -> str:
    """How many lessons wait for whom, in the order they stand in."""
    said = [(w, sum(x["next"] == w for x in lessons)) for w in NEXT]
    counts = "，".join(f"{w} {n} 条" for w, n in said if n)
    return f"{counts}。点一条，看他们怎么做、我们现在怎么做；数字是研报自己的说法，我们没有验证过" if counts else ""


def _filters(s: Shelf) -> str:
    topics = "".join(
        f'<label><input type="checkbox" name="rd-topic" value="{t}"> {t} '
        f'<span class="rh-mute">{sum(t in n["topic"] for n in s.notes)}</span></label>'
        for t in TOPICS
        if any(t in n["topic"] for n in s.notes)
    )
    out = (
        f'<span class="rh-mute">主题</span>{topics}<span class="rh-rdbreak"></span>'
        if topics
        else ""
    )
    if s.notes:
        out += (
            '<label><input type="checkbox" id="rd-useful"> 只看有用的 '
            f'<span class="rh-mute">{sum(n["verdict"] != NOTHING for n in s.notes)}</span></label>'
        )
    if s.machine:
        out += (
            '<label><input type="checkbox" id="rd-machine"> 包括机器初读 '
            f'<span class="rh-mute">{len(s.machine)}</span></label>'
        )
    return (
        f'<form class="rh-rdfilters" id="rd-filters" autocomplete="off">{out}</form>'
        if out
        else ""
    )


def _machine(s: Shelf) -> str:
    if not s.machine:
        return ""
    rows = []
    for r in s.machine:
        why = s.skipped.get(r["library"])
        rows.append(
            f'<div class="rh-rdbox"><p>{_e(r["title"])}</p><p class="rh-rdmeta"><span class="rh-tag">机器初读</span>'
            f'{_e(r["day"])}</p>'
            + (f'<p class="rh-small">看过以后没有细读：{_e(why)}</p>' if why else "")
            + "</div>"
        )
    return (
        '<p id="rd-mhint" class="rh-mute" style="display:none">机器初读没有分主题，也没有结论：选了主题或“只看有用的”时不列出。</p>'
        '<div id="rd-mlist" style="display:none"><h3 id="rd-m">机器初读</h3>'
        '<p class="rh-small rh-mute">每天早上机器自动读的，没有人细读过，所以没有结论，这里只列题目和日期。</p>'
        f'<div class="rh-rdgrid rh-rdnotes">{"".join(rows)}</div></div>'
    )


def page_html(data: Path, links: "page.Links", now: datetime) -> str:
    """The whole ``/reading`` page."""
    from alpha_research.research_pack.home import page

    s = load(data)
    titles = {n["id"]: n["title_zh"] for n in s.notes}
    lessons = {x["id"]: x["zh"] for x in s.lessons}
    ideas = {x["id"]: x["zh"] for x in s.ideas}
    kept = sum(x["state"] != DROPPED for x in s.ideas)
    head = (
        '<div class="rh-thead rh-rd">'
        f'<div class="rh-idl"><a href="{_e(links.base + "/")}">← 研究主页</a></div><h1>{NAME}</h1>'
        "<p>读别人写的研究报告，留下两样东西：他们怎么做研究（做法），和可能做成策略的点子（想法）。"
        "数据探索看的是我们自己的数据；这里写的是别人怎么说，以及我们打算怎么办。</p>"
        f'<p class="rh-lead">细读 {len(s.notes)} 份，学到 {len(s.lessons)} 条做法，留下 {kept} 个想法；'
        f"另外机器初读 {len(s.machine)} 份。</p>"
        '<p class="rh-small rh-mute">只在这台电脑上看得到。研报有版权，不进公开仓库，也不进朋友版。</p></div>'
    )
    broken = ""
    if s.broken:
        broken = (
            f'<section class="rh-panel rh-rd"><p><b>有 {len(s.broken)} 处笔记没写好，下面没有列出它们：</b></p>'
            + _bullets([f"{_e(which)}：{_e(what)}" for which, what in s.broken])
            + "</section>"
        )
    learned = (
        '<div class="rh-rdgrid rh-rdlessons">'
        + "".join(_lesson(x, titles) for x in s.lessons)
        + "</div>"
        if s.lessons
        else _empty("还没有学到的做法。")
    )
    reports = (
        f'<p class="rh-small">显示 <b id="rd-count">{len(s.notes)}</b> 份细读的研报。点一行打开。'
        + (
            f'<span id="rd-malso" style="display:none">另有 <a href="#rd-m">机器初读 {len(s.machine)} 份</a>，'
            "排在细读的后面。</span>"
            if s.machine
            else ""
        )
        + "</p>"
        '<div class="rh-rdgrid rh-rdnotes">'
        + "".join(_note(n, data, lessons, ideas) for n in s.notes)
        + "</div>"
        if s.notes
        else _empty("还没有细读的研报。")
    )
    body = (
        f"<style>{CSS}</style>{head}{broken}"
        + _part("学到的做法", _tally(s.lessons), learned)
        + _part("留下的想法", "可能做成策略的点子，最有希望的在前", _ideas(s.ideas, links, titles))
        + _part(
            "每份研报",
            "最近细读的排在前面。里面的数字是研报自己的说法，我们没有验证过",
            _filters(s) + reports + _machine(s),
        )
    )
    return page._shell(
        NAME,
        page._top(
            f"读取时间 {now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍",
            True,
            links.base + "/",
            tabs=False,
            findings=links.base + "/findings",
            on_reading=True,
            basket=links.base + "/basket",
            find=links.base + "/find",
        )
        + f'<div class="rh-panes"><div class="rh-pane rh-solo">{body}</div></div>',
        SCRIPT,
    )
