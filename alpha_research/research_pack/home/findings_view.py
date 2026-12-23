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
from urllib.parse import quote

import yaml

from alpha_research.research_pack.home import outputs
from knowledge.shared import findings as lib

if TYPE_CHECKING:  # pragma: no cover
    from alpha_research.research_pack.home import page, state

PATH = re.compile(r"^knowledge/studies/([^/]+)/" + re.escape(lib.FILE) + r"$")
#: an exploration of a whole market, which belongs to no card (G252): ``日期_短名_数据探索.html``
MARKET = re.compile(r"^(20\d\d-\d\d-\d\d)_(?!IDEA-)(.+)_数据探索\.html$")
GROUPS = (
    ("product", "产品", lib.PRODUCT),
    ("driver", "驱动", lib.DRIVER),
    ("when", "什么时候", lib.WHEN),
    ("evidence", "证据", lib.EVIDENCE),
    ("use", "用处", lib.USE),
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
    """The market explorations as small blocks over the strategy cards ('' when there is none): a name and a day."""
    pages = market_pages(v, links)
    if not pages:
        return ""
    here = [x["local"] for x in pages]
    note = "只在这台电脑上" if all(here) else "标着“本机”的只在这台电脑上" if any(here) else ""
    blocks = "".join(
        f'<a href="{html.escape(x["href"])}"><b>{html.escape(x["name"])}</b>'
        f'<span>{x["day"]}{"　本机" if x["local"] and not all(here) else ""}</span></a>'
        for x in pages
    )
    return (
        f'<style>{MARKET_CSS}</style><h3 class="rh-mhead">整个市场的探索（不属于哪张卡）'
        + (f'<span class="mute small">　{note}</span>' if note else "")
        + f'</h3><div class="rh-market">{blocks}</div>'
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
        '<section class="blk"><div class="bhead"><h2>整个市场的探索</h2>'
        '<p class="sub">不属于哪张卡：单看一个市场，它的收益怎么分布、跌得最狠时什么样、跟着经济和别的市场怎么动</p></div>'
        f'<ul class="rh-mlist">{"".join(items)}</ul></section>'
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
    return f'<a href="{html.escape(href)}">{label}</a>'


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
        f'<div class="rh-fsub">{payer}出处：{_source(f, v, links)}{"　·　" + book if book else ""}</div></li>'
    )


def by_use(found: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The page's order: by use (the vocabulary's order), newest study first inside each use."""
    order = list(lib.USE)
    newest_first = sorted(found, key=lambda f: f["study"], reverse=True)
    return sorted(
        newest_first,
        key=lambda f: order.index(f["use"]) if f.get("use") in order else len(order),
    )


def card_block(card: str, v: "state.View", links: "page.Links") -> str:
    """The card page's list of its own findings ('' when it has none)."""
    mine = [f for f in rows(v.repo.files) if f["card"] == card]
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
    ".rh-mhead{margin:0 0 8px}"
    ".rh-market{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}"
    ".rh-market a{display:block;padding:7px 12px;border:1px solid var(--line);border-radius:6px;background:var(--bg2)}"
    ".rh-market b{display:block;font-size:13px;font-weight:600}.rh-market span{font-size:11px;color:var(--tx3)}"
)

CSS = (
    "ul.rh-flist{list-style:none;margin:0;padding:0}"
    ".rh-fitem{padding:10px 0;border-bottom:1px solid var(--line2)}"
    ".rh-fzh{font-size:15px;line-height:1.6}"
    ".rh-fmeta{margin:4px 0}"
    ".rh-fchip{display:inline-block;margin:0 6px 4px 0;padding:1px 8px;border-radius:10px;font-size:12px;"
    "background:var(--bg2);color:var(--tx2)}"
    ".rh-fchip.rh-use{background:var(--say);color:var(--blue)}"
    ".rh-fchip.rh-evidence{background:transparent;color:var(--tx);border:1px solid var(--line)}"
    ".rh-fsub{font-size:12px;color:var(--tx3)}.rh-fcard{font-weight:600}"
    ".rh-ffilters{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;margin:12px 0}"
    ".rh-ffilters fieldset{border:1px solid var(--line);border-radius:4px;padding:6px 10px}"
    ".rh-ffilters legend{font-size:13px;color:var(--tx2)}.rh-ffilters label{display:block;font-size:13px;line-height:1.7}"
    ".rh-ffilters .rh-n{color:var(--tx3)}"
)

SCRIPT = """
(function(){
  var boxes=[].slice.call(document.querySelectorAll('.rh-ffilters input'));
  var items=[].slice.call(document.querySelectorAll('.rh-fitem'));
  var count=document.getElementById('fcount');
  function apply(){
    var want={};
    boxes.forEach(function(b){ if(b.checked){ (want[b.name]=want[b.name]||[]).push(b.value); } });
    var shown=0;
    items.forEach(function(it){
      var ok=Object.keys(want).every(function(g){
        var have=(it.getAttribute('data-'+g)||'').split(' ');
        return want[g].some(function(w){ return have.indexOf(w)>=0; });
      });
      it.style.display=ok?'':'none'; if(ok) shown++;
    });
    count.textContent=shown;
  }
  boxes.forEach(function(b){ b.addEventListener('change',apply); });
  var fold=document.getElementById('ffold');
  if(fold&&window.innerWidth>760){ fold.open=true; }
  var clear=document.getElementById('fclear');
  if(clear){ clear.addEventListener('click',function(){ boxes.forEach(function(b){b.checked=false;}); apply(); }); }
})();
"""


def _filters(found: List[Dict[str, Any]]) -> str:
    """The five groups, in one fold: open on a wide screen (the script opens it), closed on a phone."""
    out = []
    for g, title, vocab in GROUPS:
        counts: Dict[str, int] = {}
        for f in found:
            for k in f[g] if isinstance(f[g], list) else [f[g]]:
                counts[k] = counts.get(k, 0) + 1
        boxes = "".join(
            f'<label><input type="checkbox" name="{g}" value="{k}"> {html.escape(label)} '
            f'<span class="n">{counts.get(k, 0)}</span></label>'
            for k, label in vocab.items()
            if counts.get(k)
        )
        out.append(f"<fieldset><legend>{title}</legend>{boxes}</fieldset>")
    names = "、".join(title for _, title, _ in GROUPS)
    return (
        f'<details id="ffold"><summary>筛选（{names}）</summary>'
        f'<div class="rh-ffilters">{"".join(out)}</div></details>'
    )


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
        f"{_market_block(v, links, found)}"
        f'<section class="blk"><p>显示 <b id="fcount">{len(found)}</b> 条，共 {len(found)} 条，来自 {came}。'
        ' <button type="button" id="fclear">清除筛选</button></p>'
        f"{_filters(found)}"
        f'<style>{CSS}</style><ul class="rh-flist">'
        + "".join(_item(f, v, links, False, market) for f in by_use(found))
        + "</ul></section>"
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
        )
        + f'<div class="rh-panes"><div class="rh-pane rh-solo">{page.scope(body)}</div></div>',
        SCRIPT,
    )
