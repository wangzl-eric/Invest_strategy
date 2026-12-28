"""The findings library on the research home page (G247, owner decision DX179, 2026-12-22).

``/findings`` lists every finding of every concluded exploration, one sentence each, with filters by product,
driver, when and evidence; each finding links to its card and to the page it came from. A card's own page lists its
findings (:func:`card_block`). The findings are the ``findings.yaml`` files of the study folders
(``knowledge/shared/findings.py``); they are read from the commit the page reads, like every other file, so the
view needs no working tree.

This module is the whole of the view. ``page.py`` calls it for one link in the top bar and for the card's list.
"""

from __future__ import annotations

import html
import re
from typing import TYPE_CHECKING, Any, Dict, List, Sequence
from urllib.parse import quote, unquote

import yaml

from alpha_research.research_pack.home import outputs
from knowledge.shared import findings as lib
from knowledge.shared import page_look

if TYPE_CHECKING:  # pragma: no cover
    from alpha_research.research_pack.home import page, state

PATH = re.compile(r"^knowledge/studies/([^/]+)/" + re.escape(lib.FILE) + r"$")
#: an exploration of a whole market, which belongs to no card (G252): ``日期_短名_数据探索.html``
MARKET = re.compile(r"^(20\d\d-\d\d-\d\d)_(?!IDEA-)(.+)_数据探索\.html$")
#: shown instead of 可单独成策略 on a finding whose card has ended without a strategy (:func:`as_shown`); the files keep
#: their word
ENDED = "ended"
USE = {
    **{k: w for k, w in lib.USE.items() if k != "none"},
    ENDED: "卡已结束，没做成策略",
    "none": lib.USE["none"],
}
GROUPS = (
    ("product", "产品", lib.PRODUCT),
    ("driver", "驱动", lib.DRIVER),
    ("when", "什么时候", lib.WHEN),
    ("evidence", "证据", lib.EVIDENCE),
    ("use", "用处", USE),
)


def findings_paths(paths: Sequence[str]) -> List[str]:
    """The ``findings.yaml`` files among a commit's paths."""
    return sorted(p for p in paths if PATH.match(p))


def rows(files: Dict[str, str]) -> List[Dict[str, Any]]:
    """Every finding of the files read, each with its study and card; a file that does not parse adds none."""
    out: List[Dict[str, Any]] = []
    for path in sorted(p for p in files if PATH.match(p)):
        study = PATH.match(path).group(1)  # type: ignore[union-attr]
        try:
            data = yaml.safe_load(files[path]) or {}
        except yaml.YAMLError:
            continue
        for n, f in enumerate(data.get("findings") or [], 1):
            if not isinstance(f, dict) or not f.get("zh"):
                continue
            out.append(
                {
                    **f,
                    "study": study,
                    "card": str(data.get("card", "")),
                    "page": str(data.get("page") or ""),
                    "n": n,
                    "product": lib._as_list(f.get("product")),
                    "driver": lib._as_list(f.get("driver")),
                }
            )
    return out


def market_pages(v: "state.View", links: "page.Links") -> List[Dict[str, Any]]:
    """The explorations of a whole market, newest first (G259). No card leads to them, so the page lists them itself:
    the committed ones, then those kept only in the owner's reports folder (exchange numbers stay on this computer).
    A page of the second kind belongs to the study whose ``findings.yaml`` names it (``page:``).
    """
    named = {f["page"]: f["study"] for f in rows(v.repo.files) if f["page"]}
    out: Dict[str, Dict[str, Any]] = {}
    for path in v.repo.paths:
        name = path.rsplit("/", 1)[-1]
        m = MARKET.match(name)
        if m and path.startswith("knowledge/studies/"):
            out[name] = {
                "href": links.repo(path),
                "study": path.split("/")[2],
                "local": False,
            }
    for name in links.reports:
        if MARKET.match(name) and name not in out:
            out[name] = {
                "href": f"{links.base}/reports/{quote(name)}",
                "study": named.get(name, ""),
                "local": True,
            }
    for name, x in out.items():
        m = MARKET.match(name)
        assert m
        x.update(day=m[1], name=m[2].replace("_", " "))
        x["notebook"] = notebook_of(v, x["study"])
    return sorted(out.values(), key=lambda x: (x["day"], x["name"]), reverse=True)


def notebook_of(v: "state.View", study: str) -> str:
    """The exploration notebook a study keeps (G260), as a repo path; '' when it has none."""
    return outputs.notebook(f"knowledge/studies/{study}", v.repo.paths) if study else ""


def _by_hand(v: "state.View", links: "page.Links", path: str) -> str:
    return f'<a href="{html.escape(links.lab(path))}">笔记本</a>' if path else ""


def market_line(v: "state.View", links: "page.Links") -> str:
    """The market explorations over the strategy cards, folded ('' when there is none): a name and a day each."""
    pages = market_pages(v, links)
    if not pages:
        return ""
    here = [x["local"] for x in pages]
    note = "只在这台电脑上" if all(here) else "标着“本机”的只在这台电脑上" if any(here) else ""
    blocks = "".join(
        f'<a href="{html.escape(x["href"])}"><b>{html.escape(x["name"])}</b>'
        # the mark moves to the next line whole, never one character of it
        f'<span>{x["day"]}{"　<span class=nb>本机</span>" if x["local"] and not all(here) else ""}</span></a>'
        for x in pages
    )
    return (
        f'<style>{MARKET_CSS}</style><details data-k="markets-gal" class="rh-mfold">'
        f"<summary>整个市场的探索（{len(pages)} 个，不属于哪张卡）</summary>"
        '<div class="rh-body">'
        + (f'<p class="rh-mute rh-small">{note}</p>' if note else "")
        + f'<div class="rh-market">{blocks}</div></div></details>'
    )


def _market_block(
    v: "state.View", links: "page.Links", found: List[Dict[str, Any]]
) -> str:
    """The same list at the top of ``/findings``, with the number of findings each one left."""
    items = []
    for x in market_pages(v, links):
        n = sum(f["study"] == x["study"] for f in found)
        notes = (
            x["day"],
            f"{n} 条发现" if n else "",
            "只在这台电脑上" if x["local"] else "",
            _by_hand(v, links, x["notebook"]),
        )
        items.append(
            f'<li><a href="{html.escape(x["href"])}">{html.escape(x["name"])}</a>'
            f'　<span class="small">{"　·　".join(filter(None, notes))}</span></li>'
        )
    if not items:
        return ""
    return (
        '<section class="blk"><details data-k="markets">'
        f"<summary>整个市场的探索（{len(items)} 个）：不属于哪张卡</summary>"
        '<div class="rh-body"><p class="small">单看一个市场，它的收益怎么分布、跌得最狠时什么样、跟着经济和别的市场怎么动。</p>'
        f'<ul class="rh-mlist">{"".join(items)}</ul></div></details></section>'
    )


def _label(group: str, key: str) -> str:
    vocab = dict((g, v) for g, _, v in GROUPS)[group]
    return vocab.get(key, key)


def _source(f: Dict[str, Any], v: "state.View", links: "page.Links") -> str:
    """The page the finding came from: the study's exploration page (``..._数据探索.html``, DX177) when main has one,
    else the page it names in the owner's reports folder, else its Markdown on GitHub.
    """
    base = f"knowledge/studies/{f['study']}/"
    pages = sorted(
        p
        for p in v.repo.paths
        if p.startswith(base) and "/" not in p[len(base) :] and p.endswith("_数据探索.html")
    )
    if pages:
        href = links.repo(pages[-1])
    elif f.get("page") and f["page"] in links.reports:
        href = f"{links.base}/reports/{quote(f['page'])}"
    else:
        texts = [base + n for n in ("eda.md", "README.md")]
        href = links.repo(next((t for t in texts if t in v.repo.paths), texts[0]))
    sec = re.search(r"§\s*(\d+[a-z]?)", str(f.get("where", "")))
    label = f"探索报告 §{sec.group(1)}" if sec else "探索报告"
    page = unquote(href).split("?")[0]
    kind = "explore" if page.endswith("_数据探索.html") else "note"
    return f'<a href="{html.escape(href)}">{page_look.swatch(kind)}{label}</a>'


def _chips(f: Dict[str, Any]) -> str:
    """The finding's labels, each word once: volatility is an asset and a mechanism, the reader needs it one time."""
    said: Dict[str, str] = {}
    for g, _, _ in GROUPS:
        for k in f[g] if isinstance(f[g], list) else [f[g]]:
            said.setdefault(_label(g, k), g)
    return "".join(
        f'<span class="rh-fchip {g}">{html.escape(word)}</span>'
        for word, g in said.items()
    )


def _item(
    f: Dict[str, Any],
    v: "state.View",
    links: "page.Links",
    card: bool,
    market: Dict[str, Dict[str, Any]] = {},
) -> str:
    """One finding. ``market``: study -> its market exploration, so that a finding says which one it came from."""
    attrs = " ".join(
        f'data-{g}="{html.escape(" ".join(f[g] if isinstance(f[g], list) else [f[g]]))}"'
        for g, _, _ in GROUPS
    )
    head = book = ""
    if not card and f["card"] == "market":
        x = market.get(f["study"])
        head = (
            f'<a class="rh-fcard" href="{html.escape(x["href"])}">{html.escape(x["name"])}</a> '
            if x
            else '<span class="rh-fcard">市场探索</span> '
        )
        book = _by_hand(v, links, notebook_of(v, f["study"]))
    elif not card:
        head = f'<a class="rh-fcard" href="{html.escape(links.topic(f["card"]))}">{html.escape(f["card"])}</a> '
    who = str(f.get("who_pays", "")).strip()
    payer = f"谁付出代价：{html.escape(who)}　·　" if who and not who.startswith("无") else ""
    return (
        f'<li class="rh-fitem" {attrs}><div class="rh-fzh">{head}{html.escape(f["zh"])}</div>'
        f'<div class="rh-fmeta">{_chips(f)}</div>'
        f'<div class="rh-fsub">{payer}<span class="rh-nb">出处：{_source(f, v, links)}</span>{"　·　" + book if book else ""}</div></li>'
    )


def as_shown(found: List[Dict[str, Any]], v: "state.View") -> List[Dict[str, Any]]:
    """The findings as a page shows them: none of an ended card is offered as a strategy of its own."""
    ended = {r.id for r in v.rows if r.bucket == "done" and r.outcome != "pass"}
    return [
        {**f, "use": ENDED}
        if f.get("use") == "stand_alone" and f.get("card") in ended
        else f
        for f in found
    ]


def by_use(found: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The page's order: by use (the vocabulary's order), newest study first inside each use."""
    order = list(USE)
    newest_first = sorted(found, key=lambda f: f["study"], reverse=True)
    return sorted(
        newest_first,
        key=lambda f: order.index(f["use"]) if f.get("use") in order else len(order),
    )


def card_block(card: str, v: "state.View", links: "page.Links") -> str:
    """The card page's list of its own findings ('' when it has none)."""
    mine = as_shown([f for f in rows(v.repo.files) if f["card"] == card], v)
    if not mine:
        return ""
    return (
        '<section class="blk"><div class="bhead">'
        f"<h2>这张卡的发现（{len(mine)} 条）</h2>"
        '<p class="sub">从它的探索结论里抄出来的，没有重新计算</p></div>'
        f'<style>{CSS}</style><ul class="rh-flist">'
        + "".join(_item(f, v, links, True) for f in mine)
        + "</ul>"
        f'<p><a href="{html.escape(links.base + "/findings")}">看所有卡的发现库</a></p></section>'
    )


MARKET_CSS = (
    # as wide as their names: ten stand side by side from 1440 px on; the day and 本机 share the line under the name
    ".rh .rh-market{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 6px}"
    ".rh .rh-market b,.rh .rh-market a>span{display:block;white-space:nowrap}"
    ".rh .rh-market a{display:block;padding:8px;border-radius:12px;background:var(--card);"
    "box-shadow:0 3px 0 var(--line);margin-bottom:3px}"
    ".rh .rh-market a:hover{background:var(--say);text-decoration:none}"
    ".rh .rh-market b{font-size:14px;font-weight:600}.rh .rh-market span{font-size:13px;color:var(--tx2)}"
)

CSS = (
    "ul.rh-flist{list-style:none;margin:0;padding:0}"
    ".rh-fitem{padding:10px 0;border-bottom:1px solid var(--line)}"
    ".rh-fzh{font-size:var(--desk-size-text);line-height:1.6}"
    # G272: in the library each finding stands on a white card of its own; on a card's page it stays a line of its block
    ".rh .rh-flib ul.rh-flist{display:grid;gap:8px;grid-template-columns:repeat(auto-fill,minmax(min(520px,100%),1fr))}"
    ".rh .rh-flib .rh-fitem{padding:14px 20px 12px;border:0;background:var(--desk-sheet);"
    "border-radius:var(--desk-corner-card)}"
    ".rh .rh-flib details.rh-fmore>summary,.rh .rh-solo>.rh-blk>details>summary,.rh .rh-p-find .rh-blk>details>summary"
    "{background:var(--desk-sheet);box-shadow:0 3px 0 var(--desk-well);margin-bottom:3px}"
    ".rh .rh-flib details.rh-fmore>summary:hover,.rh .rh-solo>.rh-blk>details>summary:hover,"
    ".rh .rh-p-find .rh-blk>details>summary:hover{background:var(--desk-accent-soft)}"
    ".rh .rh-flib details.rh-fmore>.rh-body{padding:8px 0 0}"
    ".rh .rh-solo>.rh-blk>details>.rh-body,.rh .rh-p-find .rh-blk>details>.rh-body{margin-top:8px;padding:18px 28px;"
    "background:var(--desk-sheet);border-radius:var(--desk-corner-sheet)}"
    ".rh .rh-p-find>.rh-panel{background:transparent;border-radius:0;padding:8px 0 0}"
    ".rh .rh-p-find>.rh-panel>.rh-phead h2{font-size:var(--desk-size-title)}"
    ".rh-fmeta{margin:4px 0}"
    ".rh-fchip{display:inline-block;margin:0 6px 4px 0;padding:1px 10px;border-radius:999px;font-size:13px;"
    "background:var(--bg2);color:var(--tx2)}"
    ".rh-fchip.rh-use{background:var(--say);color:var(--blue)}"
    ".rh-fchip.rh-evidence{background:transparent;color:var(--tx);border:1px solid var(--line)}"
    ".rh-fsub{font-size:13px;color:var(--tx2)}.rh-fcard{font-weight:600}"
    ".rh-fsub svg{vertical-align:-6px;margin:0 4px 0 2px}"
    # the filters stay on screen while the list scrolls
    ".rh .rh-fbar{position:sticky;top:0;z-index:15;background:var(--desk-sheet);border-radius:var(--desk-corner-card);"
    "box-shadow:0 3px 0 var(--desk-well);margin:0 0 3px;padding:10px 16px;display:flex;flex-wrap:wrap;"
    "align-items:center;gap:6px 16px}"
    ".rh .rh-fdds{display:flex;flex-wrap:wrap;gap:6px}"
    ".rh details.rh-fdd{position:relative;margin:0;border:0;background:transparent}"
    ".rh details.rh-fdd>summary{border:1px solid var(--desk-well);border-radius:var(--desk-corner-round);"
    "padding:4px 14px;min-height:34px;background:var(--desk-sheet);color:var(--desk-ink)}"
    ".rh details.rh-fdd>summary:hover{background:var(--desk-accent-soft)}"
    ".rh details.rh-fdd>summary::before{content:none}"
    '.rh details.rh-fdd>summary::after{content:"▾";margin-left:5px;color:var(--desk-ink2)}'
    ".rh details.rh-fdd[open]>summary{border-color:var(--desk-ink)}"
    ".rh details.rh-fdd>summary:focus-visible{outline:3px solid var(--desk-accent);outline-offset:1px}"
    ".rh .rh-fpick:not(:empty){display:inline-block;margin-left:5px;padding:0 6px;border-radius:9px;font-size:13px;"
    "background:var(--desk-accent);color:var(--desk-sheet)}"
    ".rh .rh-fpanel{position:absolute;left:0;top:calc(100% + 4px);z-index:30;min-width:230px;max-height:60vh;"
    "overflow-y:auto;background:var(--desk-sheet);border:1px solid var(--desk-well);"
    "border-radius:var(--desk-corner-card);box-shadow:0 0 0 1px var(--desk-well),0 8px 24px var(--desk-well);padding:8px 14px}"
    ".rh .rh-fpanel fieldset{border:0;margin:0;padding:0}"
    ".rh .rh-fpanel label{display:flex;align-items:center;gap:7px;min-height:28px;font-size:13px;white-space:nowrap}"
    ".rh .rh-fpanel .rh-n{color:var(--desk-ink2);margin-left:auto;padding-left:12px}"
    ".rh .rh-fsum{font-size:var(--desk-size-small);color:var(--desk-ink2)}"
    ".rh button#fclear{font:600 var(--desk-size-small)/1.5 var(--desk-font);border:0;"
    "border-radius:var(--desk-corner-key);background:var(--desk-sheet);color:var(--desk-accent);"
    "box-shadow:0 0 0 1px var(--desk-well),0 3px 0 1px var(--desk-well);margin-bottom:3px;padding:4px 14px;"
    "min-height:34px;cursor:pointer}"
    ".rh button#fclear:hover{background:var(--desk-accent-soft)}"
    ".rh button#fclear:focus-visible{outline:3px solid var(--desk-accent);outline-offset:2px}"
    ".rh .rh-fgroup>h2{font-size:var(--desk-size-head);margin:24px 0 8px}"
    ".rh .rh-fgn{color:var(--desk-ink2);font-weight:400;margin-left:8px;font-size:13px}"
    ".rh details.rh-fmore{margin:8px 0}"
    "@media (max-width:760px){.rh .rh-fwho{display:none}.rh .rh-fdds{position:relative;width:100%}"
    ".rh details.rh-fdd{position:static}.rh .rh-fpanel{right:0;min-width:0}"
    ".rh .rh-fdds{gap:4px}.rh details.rh-fdd>summary{display:flex;align-items:center;padding:3px 8px;min-height:40px}.rh button#fclear{min-height:40px}"
    ".rh .rh-fpanel label{min-height:40px}.rh .rh-fpick:not(:empty){margin-left:3px;"
    "padding:0 5px}.rh .rh-fbar{border-radius:20px;padding:8px 10px;gap:4px 12px}"
    ".rh .rh-flib .rh-fitem{border-radius:22px;padding:12px 16px 10px}"
    ".rh .rh-solo>.rh-blk>details>.rh-body,.rh .rh-p-find .rh-blk>details>.rh-body{border-radius:24px;padding:14px 16px}"
    "}"
)

SCRIPT = """
(function(){
  var root=document.querySelector('.rh-flib'); if(!root) return;
  var boxes=[].slice.call(root.querySelectorAll('.rh-fdd input'));
  var items=[].slice.call(root.querySelectorAll('.rh-fitem'));
  var groups=[].slice.call(root.querySelectorAll('.rh-fgroup'));
  var drops=[].slice.call(root.querySelectorAll('details.rh-fdd'));
  var bar=root.querySelector('.rh-fbar'), count=document.getElementById('fcount');
  function seen(box){ return [].filter.call(box.querySelectorAll('.rh-fitem'),function(it){return it.style.display!=='none';}).length; }
  function apply(){
    var want={};
    boxes.forEach(function(b){ if(b.checked){ (want[b.name]=want[b.name]||[]).push(b.value); } });
    var on=Object.keys(want).length>0, shown=0;
    items.forEach(function(it){
      var ok=Object.keys(want).every(function(g){
        var have=(it.getAttribute('data-'+g)||'').split(' ');
        return want[g].some(function(w){ return have.indexOf(w)>=0; });
      });
      it.style.display=ok?'':'none'; if(ok) shown++;
    });
    groups.forEach(function(g){
      var n=seen(g), all=g.querySelectorAll('.rh-fitem').length, more=g.querySelector('details.rh-fmore');
      g.style.display=n?'':'none';
      g.querySelector('.rh-fgn').textContent=on?n+' / '+all+' 条':all+' 条';
      if(!more) return;
      var left=seen(more);
      more.style.display=left?'':'none';
      more.querySelector('.rh-fleft').textContent=left;
      // a filter opens the folds; taking it off puts them back as they were
      if(on){ if(!more.hasAttribute('data-was')) more.setAttribute('data-was',more.open?'1':''); more.open=true; }
      else if(more.hasAttribute('data-was')){ more.open=more.getAttribute('data-was')==='1'; more.removeAttribute('data-was'); }
    });
    drops.forEach(function(d){
      var n=d.querySelectorAll('input:checked').length;
      d.querySelector('.rh-fpick').textContent=n?n:'';
    });
    count.textContent=shown;
  }
  boxes.forEach(function(b){ b.addEventListener('change',apply); });
  drops.forEach(function(d){
    d.addEventListener('toggle',function(){ if(d.open) drops.forEach(function(o){ if(o!==d) o.open=false; }); });
    d.addEventListener('keydown',function(e){ if(e.key==='Escape'){ d.open=false; d.querySelector('summary').focus(); } });
  });
  document.addEventListener('click',function(e){ drops.forEach(function(d){ if(d.open&&!d.contains(e.target)) d.open=false; }); });
  var clear=document.getElementById('fclear');
  if(clear){ clear.addEventListener('click',function(){ boxes.forEach(function(b){b.checked=false;}); apply(); }); }
  // the bar stays under the page's own top bar
  function place(){ var top=document.querySelector('.rh-top'); if(bar) bar.style.top=(top?top.offsetHeight:0)+'px'; }
  place(); window.addEventListener('resize',place);
})();
"""


#: findings of each use that stand open; the rest of a use folds (none of 没有用处 stands open)
FIRST_OF_A_USE = 3


def _bar(found: List[Dict[str, Any]], came: str) -> str:
    """The five filters and the count, on one line that stays on screen; each filter opens under its own name."""
    drops = []
    for g, title, vocab in GROUPS:
        counts: Dict[str, int] = {}
        for f in found:
            for k in f[g] if isinstance(f[g], list) else [f[g]]:
                counts[k] = counts.get(k, 0) + 1
        boxes = "".join(
            f'<label><input type="checkbox" name="{g}" value="{k}"> {html.escape(label)} '
            f'<span class="rh-n">{counts.get(k, 0)}</span></label>'
            for k, label in vocab.items()
            if counts.get(k)
        )
        drops.append(
            f'<details class="rh-fdd"><summary>{title}<span class="rh-fpick"></span></summary>'
            f'<div class="rh-fpanel"><fieldset aria-label="{title}">{boxes}</fieldset></div></details>'
        )
    return (
        f'<div class="rh-fbar"><div class="rh-fdds">{"".join(drops)}</div>'
        f'<span class="rh-fsum">显示 <b id="fcount">{len(found)}</b> 条，共 {len(found)} 条'
        f'<span class="rh-fwho">，来自 {came}。</span></span>'
        '<button type="button" id="fclear">清除筛选</button></div>'
    )


def library(
    found: List[Dict[str, Any]],
    came: str,
    v: "state.View",
    links: "page.Links",
    market: Dict[str, Dict[str, Any]] = {},
) -> str:
    """The list of /findings and of the friends' edition: the filters, then the findings under what they can be used
    for, the newest first; the first few of each use stand open (G272 step 4)."""
    found = as_shown(found, v)
    ordered = by_use(found)

    def listed(some: List[Dict[str, Any]]) -> str:
        return (
            '<ul class="rh-flist">'
            + "".join(_item(f, v, links, False, market) for f in some)
            + "</ul>"
        )

    uses = list(USE) + sorted({f.get("use") for f in found} - set(USE), key=str)
    groups = []
    for use in uses:
        mine = [f for f in ordered if f.get("use") == use]
        if not mine:
            continue
        first = 0 if use == "none" else FIRST_OF_A_USE
        head, rest = mine[:first], mine[first:]
        groups.append(
            f'<div class="rh-fgroup"><h2>{html.escape(_label("use", str(use)))}'
            f'<span class="rh-fgn">{len(mine)} 条</span></h2>'
            + (listed(head) if head else "")
            + (
                f'<details class="rh-fmore" data-k="f-{use}"><summary>{"其余" if head else "全部"} '
                f'<span class="rh-fleft">{len(rest)}</span> 条</summary>'
                f'<div class="rh-body">{listed(rest)}</div></details>'
                if rest
                else ""
            )
            + "</div>"
        )
    return f'<section class="blk rh-flib">{_bar(found, came)}<style>{CSS}</style>{"".join(groups)}</section>'


def page_html(v: "state.View", links: "page.Links") -> str:
    """The whole ``/findings`` page."""
    from alpha_research.research_pack.home import page

    found = rows(v.repo.files)
    market = {x["study"]: x for x in market_pages(v, links) if x["study"]}
    cards = len({f["card"] for f in found if f["card"] != "market"})
    studies = {f["study"] for f in found if f["card"] == "market"}
    markets, checks = len(studies & set(market)), len(studies - set(market))
    parts = [
        f"{cards} 张卡",
        f"{markets} 个市场探索" if markets else "",
        f"{checks} 次复核" if checks else "",
    ]
    parts = [p for p in parts if p]
    came = "和 ".join(["、".join(parts[:-1]), parts[-1]]) if parts[1:] else parts[0]
    body = (
        '<div class="thead"><div class="idl">'
        f'<a href="{html.escape(links.base + "/#gal")}">← 研究主页</a>　发现库</div>'
        "<h1>发现库：各张卡探索出来的东西放在一起</h1>"
        "<p>每条是一次探索留下的一句话，用来想下一个想法。它不是检验结果：从看过的数据里想出来的，还要在没看过的数据上检验。</p>"
        '<p class="small">怎么看数字：t 大约超过 2（p 低于 0.05）才算和运气分得开；t 0.65 就是分不开。'
        "方差比大于 1 是涨跌爱接着走，小于 1 是爱反过来。峰度越大，暴涨暴跌的日子越多。"
        "数字都抄自各自的探索报告，没有重新计算。</p></div>"
        f"{_market_block(v, links, found)}" + library(found, came, v, links, market)
    )
    stamp = f"读取时间 {v.now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍"
    return page._shell(
        "发现库",
        page._top(
            stamp,
            True,
            links.base + "/",
            tabs=False,
            findings=links.base + "/findings",
            on_findings=True,
            basket=links.base + "/basket",
            find=links.base + "/find",
        )
        + f'<div class="rh-panes"><div class="rh-pane rh-solo">{page.scope(body)}</div></div>',
        SCRIPT,
    )
