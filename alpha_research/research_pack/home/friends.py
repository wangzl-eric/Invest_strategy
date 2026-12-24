"""The friends' edition of the research home page (G283): a static copy that may be shown to other people.

``python -m alpha_research.research_pack home export <folder>`` writes strategy cards, their reports, the findings and the
principles into an empty folder. A file is written only because :func:`select` names it; no folder is copied. Nothing
that waits for the owner, no team progress, no JupyterLab, and nothing computed from data whose terms forbid showing it
goes in. After writing, :func:`leaks` reads every file again and the command fails on any hit. Nothing is uploaded.
Guide: ``docs/guides/research_home_page.md``.
"""

from __future__ import annotations

import fnmatch
import html
import json
import os
import posixpath
import re
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Collection, Dict, FrozenSet, List, Set, Tuple
from urllib.parse import quote, unquote

import yaml

from alpha_research.research_pack.home import (
    findings_view,
    layer,
    page,
    pipeline,
    reports,
    state,
    words,
)
from alpha_research.research_pack.home.friends_trim import (
    OWNER_WORDS,
    apply_edits,
    trim,
    without_note,
)

# ------------------------------------------------------------------ what stays out
#: cards whose numbers come from exchange data, whatever the rules below find (plan of G283)
ALWAYS_OUT = frozenset(
    f"IDEA-{n}" for n in "050 053 067 079 080 082 102 108 109".split()
)
#: a dataset slug one of whose parts is one of these vendors
_VENDOR = re.compile(r"(databento|cboe|cme|ice)(_.*)?")
#: kinds of a spec's ``inputs:`` that are read from exchange data
LICENSED_KINDS = frozenset({"futures_curve", "futures_returns"})
#: studies that name no such dataset but say in their own study.yaml that they read exchange data
ALSO_OUT = {
    "2026-12-22_exploration_change-not-level": "two of its books take their signal from exchange futures curves",
    "2026-12-22_exploration_selloff-end": "it also reads the exchange's daily volatility index",
}
#: a data source whose numbers are held out of the pages until it is decided whether they may be passed on (the EIA's
#: energy futures: a US government source, but exchange settlement prices). The card stays; the study's pages do not go.
HELD = re.compile(r"eia/futures")
HELD_WHY = "reads the EIA futures history: held out until decided"
#: pages that draw VIX, VIX3M or VVIX day by day, found by looking at them
VIX_PAGES = (
    "*IDEA-047_*_筛选*.html",
    "*IDEA-052_*_筛选*.html",
    "*IDEA-089_*_数据探索*.html",
)
_VIX_DRAWN = re.compile(
    r'alt="[^"]*vix[^"]*level|alt="feature_vix|V?VIX(3M)?[^<。]{0,80}(daily close|日收盘|逐日收盘)',
    re.I,
)
#: left out of a card's reason: the words above, any sentence about the owner, and remarks that only make sense on the
#: owner's computer
_PRIVATE = re.compile(OWNER_WORDS.pattern + r"|所有者|等你|拍板|这台电脑")
#: plotly's own library, written once beside the pages instead of into each. Its text holds the words "token" and e-mail
#: addresses of its authors: a file that is exactly the installed library is excused from those two, nothing else is.
PLOTLY = "assets/plotly.min.js"
PLOTLY_WORDS = frozenset({"token", "e-mail"})

# ------------------------------------------------------------------ the check over the written files
MAX_BYTES, MAX_FILES = 25 * 1024 * 1024, 20000
PATTERNS = {
    "local path": r"/Users/",
    "localhost": r"localhost|127\.0\.0\.1",
    "local port": r":(8765|8888)\b",
    "token": r"(?i)token",
    "api key": r"(?i)api_key",
    "e-mail": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}",
    "vendor": r"(?i:databento)|\bCME\b|\b(Cboe|CBOE)\b",
    "owner": r"等你|拍板|" + OWNER_WORDS.pattern,
    "this computer": r"这台电脑|动手版|(?i:jupyter)",
    "signature": r"研究主管写于|研究员会话",
    "pull request": r"\bPRs? ?#\d+",
    "repository link": re.escape(page.GITHUB.split("//")[1]),
}
#: (pattern, words that must stand within 80 characters of the hit, why it is harmless). Reviewed one by one; a hit
#: that none of these names fails the export. Never a whole pattern or a whole file.
ALLOWED: Tuple[Tuple[str, str, str], ...] = ()
#: the team and its working labels, searched in what a reader can see: text, tooltips and chart text of every page
TEAM = {
    "team": r"签收|负责人|主管|研究员|所有者|主人|独立会话",
    "team (english)": r"(?<![-\w.])[Oo]wner(?![-\w=:])|\b[Tt]he lead\b|\bLead decision\b|\b[Rr]esearcher\b|\(lead\b",
    "working label": r"(?<![A-Za-z0-9#\-+/=._])(?:G(?!(?:10|20)(?![0-9]))\d{2,3}|DX\d+|UP-\d+|PP-\d+)(?![A-Za-z0-9])"
    r"|\bPRs? ?#\d+",
    "exchange data": r"(?i:databento)|\bCME\b|\bC[Bb][Oo][Ee]\b",
    "broker or real account": r"(?<![A-Za-z_])IBKR(?![A-Za-z_])|ibkr_tiered(?![A-Za-z_\"])|Interactive Brokers|盈透|实盘资金|小账户"
    r"|(?i:first[- ]live)|\$50,000|(?<![\d.,])5 ?万美元",
    "our own book": r"底仓|我的决定",
    "vix by date": r'"name": ?"(?:VIX|VIXCLS|VIX3M|VVIX)"',
}
_BLOB = re.compile(r"(base64,|\"bdata\":\s*\")[A-Za-z0-9+/=\\]+")
_CARD_ID = re.compile(r"IDEA-\d{3}")
_INLINE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.S)
_SCRIPTS = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>)", re.S)
_HREF = re.compile(r"""\b(?:href|src)=(?:"([^"]*)"|'([^']*)')""")
_ANCHOR = re.compile(
    r"""<a\b[^>]*?\bhref=(?:"(?P<a>[^"]*)"|'(?P<b>[^']*)')[^>]*>(?P<words>.*?)</a>""",
    re.S,
)
NOINDEX = '<meta name="robots" content="noindex, nofollow">'
HEADERS = "/*\n  X-Robots-Tag: noindex\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: same-origin\n"


@dataclass
class Selection:
    """What goes into the export and what stays out, each with its reason."""

    cards: List[str] = field(default_factory=list)
    cards_out: Dict[str, str] = field(default_factory=dict)
    studies_out: Dict[str, str] = field(default_factory=dict)
    held: Set[str] = field(default_factory=set)  # studies whose pages are held out
    pages_held: Dict[str, str] = field(default_factory=dict)  # repo path -> why
    pages: Dict[str, str] = field(default_factory=dict)  # repo path -> file name
    markets: List[str] = field(default_factory=list)  # repo paths among `pages`
    refused: Dict[str, str] = field(default_factory=dict)  # repo path -> why
    findings: Dict[str, str] = field(default_factory=dict)  # findings.yaml as shown
    findings_dropped: List[str] = field(default_factory=list)


def _yaml(text: str) -> dict:
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError:
        return {}
    return d if isinstance(d, dict) else {}


def licensed_study(meta: dict) -> str:
    """The input of a study.yaml that is exchange data, or ''. The dataset slug decides; an input without one is read
    by its ``source``."""
    for i in meta.get("inputs") or []:
        if not isinstance(i, dict):
            continue
        slug = str(i.get("dataset") or "")
        if any(_VENDOR.fullmatch(p) for p in slug.lower().split("/")):
            return slug
        if not slug and re.search(r"(?i)databento|cboe", str(i.get("source") or "")):
            return str(i["source"])[:80]
    return ""


def licensed_spec(spec: dict) -> bool:
    inputs = spec.get("inputs")
    return any(
        isinstance(i, dict)
        and (
            i.get("kind") in LICENSED_KINDS
            or any(_VENDOR.fullmatch(p) for p in str(i.get("dataset") or "").split("/"))
        )
        for i in (inputs if isinstance(inputs, list) else [])
    )


def clean_zh(text: str) -> str:
    """``text`` without the sentences (ending in 。 or ；) that address the owner."""
    parts = re.split(r"(?<=[。；])", text)
    return "".join(p for p in parts if not _PRIVATE.search(p)).strip()


def _folder_out(path: str, studies: Dict[str, str], runs: Set[str]) -> str:
    """Why nothing of ``path``'s folder may be shown, or ''."""
    parts = path.split("/")
    if path.startswith("knowledge/studies/") and len(parts) > 3 and parts[2] in studies:
        return f"study {parts[2]} reads exchange data"
    if any(path.startswith(r + "/") for r in runs):
        return "its run reads exchange data"
    return ""


def page_refusal(path: str, text: str) -> str:
    """Why this saved page may not be shown, or ''."""
    name = path.rsplit("/", 1)[-1]
    plain = _BLOB.sub(r"\1", text)
    if any(fnmatch.fnmatch(name, p) for p in VIX_PAGES) or _VIX_DRAWN.search(plain):
        return "draws the volatility index day by day"
    said = OWNER_WORDS.search(plain)
    if said:
        around = re.sub(
            r"<[^>]*>", "", plain[max(0, said.start() - 30) : said.end() + 30]
        )
        return f"addresses or quotes the owner: …{' '.join(around.split())}…"
    return ""


def select(v: state.View, src) -> Selection:
    """The allow-list: cards, committed pages and findings. ``src`` reads the pages from ``v``'s commit."""
    files, paths, out = v.repo.files, set(v.repo.paths), Selection()
    for path in sorted(p for p in files if p.endswith("/study.yaml")):
        name = path.split("/")[-2]
        meta = _yaml(files[path])
        why = licensed_study(meta)
        if any(
            HELD.search(str(i.get("dataset") or ""))
            for i in meta.get("inputs") or []
            if isinstance(i, dict)
        ):
            out.held.add(name)
        if why or name in ALSO_OUT:
            out.studies_out[name] = ALSO_OUT.get(name) or f"input {why}"
    runs: Set[str] = set()
    for path in files:
        if path.endswith(("/signal.yaml", "/condition.yaml", "/manifest.yaml")):
            if licensed_spec(_yaml(files[path])):
                runs.add(path.rsplit("/", 1)[0])

    for row in sorted(v.rows, key=lambda r: r.id):
        mine, specs, listed = reports.own_folders(row.id, files)
        studies = [f.split("/")[-1] for f in (mine or listed)]
        cover = v.covers.get(row.id)
        why = ""
        if row.bucket == "method":
            why = "method card, not a strategy or an idea"
        elif row.id in ALWAYS_OUT:
            why = "computed from exchange data (fixed list)"
        elif any(f in runs for f in specs):
            why = "its recorded run reads exchange data"
        elif cover and _folder_out(cover.path, out.studies_out, runs):
            why = "its curve comes from a study that reads exchange data"
        elif studies and all(s in out.studies_out for s in studies):
            why = "every study of it reads exchange data: " + ", ".join(sorted(studies))
        if why:
            out.cards_out[row.id] = why
        else:
            out.cards.append(row.id)

    wanted: Dict[str, bool] = {}  # repo path -> is a market exploration
    for card in out.cards:
        got = v.picks.get(card)
        for kind in (reports.EXPLORATION, reports.BACKTEST):
            pick = got.get(kind) if got else None
            for p in (pick.page, *pick.versions.values()) if pick else ():
                if p.where == "repo" and p.path in paths:
                    wanted[p.path] = False
                elif p.where == "reports":
                    out.refused[
                        p.path
                    ] = "not committed: kept only in the reports folder"
    for path in sorted(paths):
        if path.startswith("knowledge/studies/") and findings_view.MARKET.match(
            path.rsplit("/", 1)[-1]
        ):
            wanted[path] = True

    blobs = src.read(f"{v.repo.sha}:{p}" for p in wanted)
    for path, market in sorted(wanted.items()):
        blob = blobs.get(f"{v.repo.sha}:{path}")
        why = _folder_out(path, out.studies_out, runs)
        parts = path.split("/")
        if not why and path.startswith("knowledge/studies/") and parts[2] in out.held:
            why = out.pages_held[path] = HELD_WHY
        if not why:
            why = (
                "not on this commit"
                if blob is None
                else page_refusal(path, trim(blob.decode("utf-8", "replace"))[0])
            )
        if why:
            out.refused[path] = why
            continue
        name = path.rsplit("/", 1)[-1].replace("底仓", "分散组合")
        if name in out.pages.values():
            name = f"{path.split('/')[-2]}_{name}"
        out.pages[path] = name
        if market:
            out.markets.append(path)

    gone = set(out.cards_out)
    # a finding or a principle's case that names a card left out for its data carries that card's result
    unnamed = {
        i for i, why in out.cards_out.items() if not why.startswith("method card")
    }
    for path in sorted(p for p in files if findings_view.PATH.match(p)):
        study = path.split("/")[2]
        data = _yaml(files[path])
        if study in out.studies_out or str(data.get("card", "")) in gone:
            continue
        if study in out.held:
            out.findings_dropped.append(f"{study}: {HELD_WHY}")
            continue
        kept = []
        for n, f in enumerate(data.get("findings") or [], 1):
            said = (
                f"{f.get('zh', '')}{f.get('who_pays', '')}"
                if isinstance(f, dict)
                else ""
            )
            if OWNER_WORDS.search(said):
                out.findings_dropped.append(f"{study} #{n}: addresses the owner")
            elif unnamed & set(_CARD_ID.findall(said)):
                out.findings_dropped.append(
                    f"{study} #{n}: names a card that is left out"
                )
            else:
                kept.append(f)
        if kept:
            out.findings[path] = yaml.safe_dump(
                {**data, "findings": kept}, allow_unicode=True
            )
    return out


def narrowed(v: state.View, s: Selection) -> state.View:
    """The view with only what :func:`select` named: the page functions then cannot show anything else."""
    cards = set(s.cards)
    rows = [
        replace(
            r,
            reason="",
            reason_zh=clean_zh(r.reason_zh),
            rule_why=clean_zh(r.rule_why),
            blocked="",
            theme="",
            goals=[],
            ask={},
        )
        for r in v.rows
        if r.id in cards
    ]
    picks = {}
    for card in s.cards:
        got = v.picks.get(card)
        if not got:
            continue
        pair = []
        for pick in (got.exploration, got.backtest):
            if (
                pick is None
                or pick.page.where != "repo"
                or pick.page.path not in s.pages
            ):
                pair.append(None)
                continue
            versions = {k: p for k, p in pick.versions.items() if p.path in s.pages}
            pair.append(
                replace(
                    pick,
                    versions=versions if len(versions) == len(pick.versions) else {},
                )
            )
        picks[card] = reports.Reports(pair[0], pair[1], [])
    figures = {}
    for card, f in v.figures.items():
        under = (
            f.source.startswith("knowledge/studies/")
            and f.source.split("/")[2] in s.studies_out
        )
        if (
            card in cards
            and f.source in v.repo.paths
            and f.source not in s.refused
            and not under
        ):
            if not page_refusal(f.source, ""):
                figures[card] = f
    files = {p: t for p, t in v.repo.files.items() if not findings_view.PATH.match(p)}
    repo = replace(
        v.repo, files={**files, **s.findings}, paths=sorted([*s.pages, *s.findings])
    )
    return replace(
        v,
        repo=repo,
        rows=rows,
        picks=picks,
        figures=figures,
        covers={c: x for c, x in v.covers.items() if c in cards},
        queue=None,
        queue_problem="missing",
        notes=[],
        outputs={},
        reading=None,
    )


# ------------------------------------------------------------------ the pages
@dataclass
class FriendLinks(page.Links):
    """Relative links between the files of the export; '' for anything that is not in it."""

    up: str = ""  # '' on the index, '../' one folder down
    names: Dict[str, str] = field(
        default_factory=dict
    )  # repo path -> file under reports/
    cards: FrozenSet[str] = frozenset()
    withheld: FrozenSet[
        Tuple[str, str]
    ] = frozenset()  # (card, kind) of a page that was left out

    def topic(self, card: str, family: bool = False) -> str:
        return f"{self.up}card/{card}.html" if card in self.cards else ""

    def repo(self, path: str) -> str:
        return (
            f"{self.up}reports/{quote(self.names[path])}" if path in self.names else ""
        )

    def lab(self, path: str = "") -> str:
        return ""

    def pr(self, n: int) -> str:
        return ""

    def test(self, row: pipeline.Row) -> str:
        return ""

    def page(self, p: "reports.Page") -> str:
        return self.repo(p.path) if p.where == "repo" else ""

    def report_link(self, row: pipeline.Row, kind: str, title: str) -> str:
        href = self.report(row, kind)
        return f'<a href="{html.escape(href)}">{html.escape(title)}</a>' if href else ""

    def no_page(self, row: pipeline.Row, got: Any, kind: str, v: Any = None) -> str:
        """Nothing for a card with a page that was left out: "no backtest yet" would be untrue of it."""
        return (
            ""
            if (row.id, kind) in self.withheld
            else super().no_page(row, got, kind, v)
        )


def _unlinked(text: str) -> str:
    """``<a href="">words</a>`` (something that is not in the export) as its words."""
    return re.sub(r'<a\b[^>]*\bhref=""[^>]*>(.*?)</a>', r"\1", text, flags=re.S)


def _no_share(text: str) -> str:
    """Without plotly's "Share chart..." button, which uploads the chart and its data."""
    return layer.no_upload(text.encode()).decode()


def _noindex(text: str) -> str:
    for mark in (r"<head\b[^>]*>", r"<meta charset=[^>]*>", r"<!doctype[^>]*>"):
        m = re.search(mark, text, re.I)
        if m:
            return text[: m.end()] + NOINDEX + text[m.end() :]
    return NOINDEX + text


TABS = (("gal", "策略卡片"), ("find", "发现库"), ("rules", "原则"))
# the live page's rules cover the tabs "gal" and "rules"; "find" gets the same three
_FIND_TAB = (
    "<style>.rh #rh-t-find:checked ~ .rh-top label[for=rh-t-find]{color:var(--blue)}"
    ".rh #rh-t-find:checked ~ .rh-top label[for=rh-t-find]::after{content:'';position:absolute;left:8px;right:8px;"
    "bottom:0;height:2px;background:var(--blue);border-radius:2px 2px 0 0}"
    ".rh #rh-t-find:checked ~ .rh-panes .rh-p-find{display:block}</style>"
)


def _shell(title: str, inner: str, script: str = "", head: str = "") -> str:
    """The live page's shell without the notes written inside its style sheet."""
    text = page._shell(title, inner, script, head, framed=False)
    end = text.index("</style>")
    return re.sub(r"/\*.*?\*/", "", text[:end], flags=re.S) + text[end:]


def _header(day: str, up: str = "", tabs: bool = True) -> str:
    if tabs:
        nav = "".join(f'<label for="rh-t-{k}">{t}</label>' for k, t in TABS)
        brand = "研究主页（朋友版）"
    else:
        nav = "".join(f'<a href="{up}index.html#{k}">{t}</a>' for k, t in TABS)
        brand = f'<a href="{up}index.html">研究主页（朋友版）</a>'
    return page.scope(
        f'<header class="top"><div class="in"><span class="brand">{brand}</span>'
        f'<span class="stamp">数据和结论截至 {day}</span><nav class="tabs" aria-label="页面">{nav}</nav></div></header>'
    )


def _intro() -> str:
    return (
        '<p class="small">这是一套量化研究笔记的朋友版：策略想法、做过的检验、探索里发现的东西。只是研究记录，不是投资建议。'
        "2025-09-30 以前的账面结果是用历史数据回看的，不是实盘赚到的钱。有些卡片和页面用了不能转发的数据，没有放进来。</p>"
    )


def _principles(v: state.View, cards: Collection[str]) -> str:
    entries = v.zh.get("entries") or {}
    out = []
    for i in [k for k in v.blocks if re.fullmatch(r"P\d+", k)]:
        e = entries.get(i) or {}
        if not e or e.get("en_hash") != v.blocks[i].hash:
            continue
        case = str(e.get("case", ""))
        # a case taken from a card that is not here, or from a futures history, stays out; the principle stays
        if set(_CARD_ID.findall(case)) - set(cards) or "期货上" in case:
            e = {**e, "case": ""}
        rows = "".join(
            f'<p><span class="mute">{label}</span>　{html.escape(clean_zh(str(e.get(key, ""))))}</p>'
            for key, label in (("why", "为什么"), ("case", "案例"))
            if e.get(key)
        )
        out.append(
            f'<div class="rule"><b>{i[1:]}．{html.escape(str(e.get("text", "")))}</b>{rows}</div>'
        )
    return "".join(out)


def _findings_pane(v: state.View, links: FriendLinks) -> str:
    found = findings_view.rows(v.repo.files)
    cards = len({f["card"] for f in found if f["card"] != "market"})
    markets = len({f["study"] for f in found if f["card"] == "market"})
    came = f"{cards} 张卡" + (f"和 {markets} 个市场探索" if markets else "")
    return (
        '<section class="blk"><p class="small">每条是一次已经做完的探索留下的一句话，数字抄自它自己的报告，没有重新计算。'
        "一个发现不等于证据，也不等于一个检验。</p></section>"
        + findings_view._market_block(v, links, found)
        + f'<section class="blk"><p>显示 <b id="fcount">{len(found)}</b> 条，共 {len(found)} 条，来自 {came}。'
        ' <button type="button" id="fclear">清除筛选</button></p>'
        + findings_view._filters(found)
        + f'<style>{findings_view.CSS}</style><ul class="rh-flist">'
        + "".join(
            findings_view._item(f, v, links, False) for f in findings_view.by_use(found)
        )
        + "</ul></section>"
    )


def index_page(v: state.View, links: FriendLinks) -> str:
    day = f"{v.now:%Y-%m-%d}"
    gallery = page._gallery(v, links, True)
    # the choice of a state nobody filters for here, the key's line that addresses the owner (one sentence that does took
    # the words before it out of the key with it) and a remark about an open question of the owner
    owner = page.STATE_ZH["owner"]
    gallery = gallery.replace(
        page.scope(f'<option value="owner">{owner}</option>'), ""
    ).replace(f"<dd>{page.esc(words.MEANS[owner])}</dd>", "<dd>还在等一个决定</dd>")
    gallery = gallery.replace("（报告章程草稿的问题 Q8 还没定）", "")
    panes = page.scope(
        page._pane("gal", gallery, "策略卡片", "每个想法一张卡，封面是它记录过的那次运行的收益曲线")
        + page._pane("find", _findings_pane(v, links), "发现库", "各张卡探索出来的东西放在一起")
        + page._pane("rules", _principles(v, links.cards), "原则", "怎么才算得到一个结果")
    )
    radios = "".join(
        f'<input type="radio" class="rh-tabin" name="rh-tab" id="rh-t-{k}"{" checked" if n == 0 else ""} aria-label="{t}">'
        for n, (k, t) in enumerate(TABS)
    )
    body = (
        radios
        + _header(day)
        + f'<div class="rh-panes">{page.scope(_intro())}</div><div class="rh-panes" id="rh-live">{panes}</div>'
    )
    return _unlinked(
        _shell("研究主页（朋友版）", body, page.SCRIPT + findings_view.SCRIPT, head=_FIND_TAB)
    )


def _whose(links: FriendLinks, card: str, kind: str) -> str:
    """The home page's small print under a page that is not the card's alone."""
    got = links.picks.get(card)
    pick = got.get(kind) if got else None
    if pick and pick.page.card and pick.page.card != card:
        said = f"与 {pick.page.card} 共用"
    elif pick and pick.declared and not pick.page.card:
        said = reports.SHARED_ZH
    else:
        return ""
    return f'<br><span class="mute small">{said}</span>'


def card_page(v: state.View, row: pipeline.Row, links: FriendLinks) -> str:
    reached = pipeline.STAGES.index(row.stage)
    steps = "".join(
        f'<span class="{"here" if n == reached else "past" if n < reached else ""}">{pipeline.STAGE_ZH[s]}</span>'
        for n, s in enumerate(pipeline.STAGES)
    )
    cover = v.covers.get(row.id)
    chart, plotly, _ = page._topic_curve(row, cover, v.figures.get(row.id))
    why = html.escape(page.verdict_said(row)) + (
        page._why(row) if row.reason_zh else ""
    )
    head = (
        f'<div class="thead tmain"><div class="ttext"><div class="idl"><a href="{links.up}index.html#gal">← 研究主页</a>　{row.id}</div>'
        f"<h1>{html.escape(row.zh or row.slug)}</h1>"
        f'<div class="keys">{page._pill(page.card_state(row))}{page._outcome_pill(row)}</div>'
        f"{page._pass_note(row)}"
        f'<div class="steps" aria-label="走到的最远一步：{pipeline.STAGE_ZH[row.stage]}">{steps}</div>'
        + (f'<div class="verdict">{why}</div>' if why else "")
        + f"</div>{page._beside(chart)}"
        + f'<div class="tmore">{page._edge_block(cover)}</div></div>'
    )
    buttons = []
    for kind, title in reports.KIND_ZH.items():
        link = links.report_link(row, kind, title)
        if link:
            buttons.append(f"<p><b>{link}</b>{_whose(links, row.id, kind)}</p>")
    side = (
        f'<section class="blk"><div class="bhead"><h2>报告</h2></div>{"".join(buttons)}</section>'
        if buttons
        else ""
    ) + findings_view.card_block(row.id, v, links).replace(
        'href="/findings"', f'href="{links.up}index.html#find"'
    )
    body = page.scope(head + f'<div class="side">{side}</div>')
    return _unlinked(
        _shell(
            f"{row.id} {row.zh}",
            _header(f"{v.now:%Y-%m-%d}", links.up, tabs=False)
            + f'<div class="rh-panes"><div class="rh-pane rh-solo">{body}</div></div>',
            head=plotly,
        )
    )


def relinked(text: str, path: str, names: Dict[str, str]) -> str:
    """A saved page's links as they work in the export: to another exported page by its new name, web pages elsewhere as
    they are; the repository, notebooks, other files and this computer become plain words.
    """

    def fix(m: "re.Match[str]") -> str:
        href = html.unescape(m["a"] if m["a"] is not None else m["b"])
        if href.startswith(("#", "../index.html", "../card/")):
            return m[0]
        if re.match(r"(?i)https?://", href):
            repository = page.GITHUB.split("//")[1] in href
            local = re.match(r"(?i)https?://(localhost|127\.0\.0\.1)", href)
            return m["words"] if repository or local else m[0]
        if href in {quote(n) for n in names.values()}:
            return m[0]
        target, _, anchor = unquote(href).partition("#")
        found = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
        if found in names:
            new = quote(names[found]) + (f"#{anchor}" if anchor else "")
            return f'<a href="{html.escape(new)}">{m["words"]}</a>'
        return m["words"]

    parts = _SCRIPTS.split(text)
    parts[::2] = [_ANCHOR.sub(fix, p) for p in parts[::2]]
    return "".join(parts)


def report_page(
    blob: bytes, path: str, v: state.View, links: FriendLinks, by_hand
) -> str:
    """A saved page as the home server sends it (:func:`layer.dressed`), its band leading to the export's pages."""
    kind = reports.page_kind(path, by_hand)
    card = layer.about(path)[1]
    doors = []
    got = v.picks.get(card)
    for role, pick in (
        (("explore", got.exploration), ("backtest", got.backtest)) if got else ()
    ):
        if not pick or path in {p.path for p in (pick.page, *pick.versions.values())}:
            continue
        other = reports.page_kind(pick.page.path, by_hand)
        other = other if other in reports.KINDS else role
        doors.append(
            (other, reports.KINDS[other].zh, quote(links.names[pick.page.path]))
        )
    text = layer.dressed(blob, path, kind, doors).decode("utf-8", "replace")
    text = layer.no_upload(text.encode()).decode()
    text = text.replace('<a href="/">研究主页</a>', '<a href="../index.html">研究主页</a>')
    text = re.sub(
        r'<a href="/topic/(IDEA-\d+)">(.*?)</a>',
        lambda m: f'<a href="../card/{m[1]}.html">{m[2]}</a>'
        if m[1] in links.cards
        else f"<span>{m[2]}</span>",
        text,
    )
    return relinked(text, path, links.names)


# ------------------------------------------------------------------ writing and checking
def missing_page() -> str:
    """Shown for every unknown address (without it Cloudflare Pages answers with the start page). The link starts at
    the root, because the page stands in for any path."""
    return _shell(
        "没有这一页",
        page.scope('<main class="wrap"><p>没有这一页。<a href="/">回到首页</a></p></main>'),
    )


def plotly_library() -> str:
    from plotly.offline import get_plotlyjs

    return get_plotlyjs()


def _bare(script: str) -> str:
    """A script without its outer and trailing blanks: the page writers strip them from the library they copy."""
    return re.sub(r"[ \t]+(?=\r?\n)", "", script).strip()


def shared_library(text: str, library: str, up: str) -> str:
    """``text`` with each inline copy of plotly's library replaced by a link to the one file of the export."""
    tag, want = f'<script charset="utf-8" src="{up}{PLOTLY}"></script>', _bare(library)

    def swap(match: "re.Match[str]") -> str:
        body = match[1]
        return tag if len(body) >= len(want) and _bare(body) == want else match[0]

    return _INLINE.sub(swap, text)


def _pages_of(v: state.View, s: Selection) -> FrozenSet[Tuple[str, str]]:
    """(card, kind) of every page a card has that was left out."""
    out = set()
    for card in s.cards:
        got = v.picks.get(card)
        for kind in (reports.EXPLORATION, reports.BACKTEST):
            pick = got.get(kind) if got else None
            if pick and pick.page.path not in s.pages:
                out.add((card, kind))
    return frozenset(out)


def export(home: state.Home, out: Path, now: datetime) -> Tuple[Selection, List[str]]:
    """Write the site into ``out``; returns what was chosen and what the check found. Refuses a folder that holds
    anything, and never deletes."""
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(
            f"{out} is not an empty folder; give an empty one or one that does not exist yet"
        )
    full = home.view(now)
    s = select(full, home.src)
    v = narrowed(full, s)
    by_hand = home.page_kinds(v.repo.sha)
    shared = dict(names=s.pages, cards=frozenset(s.cards), withheld=_pages_of(full, s))
    top = FriendLinks(picks=v.picks, **shared)
    down = FriendLinks(picks=v.picks, up="../", **shared)

    listed = out.with_name(out.name + ".cuts.txt")
    if listed.exists():
        raise ValueError(f"{listed} is there already; give a fresh folder name")
    written: Dict[str, str] = {"index.html": _noindex(index_page(v, top))}
    for row in v.rows:
        if row.bucket != "method":
            written[f"card/{row.id}.html"] = _no_share(
                _noindex(card_page(v, row, down))
            )
    blobs = home.src.read(f"{v.repo.sha}:{p}" for p in s.pages)
    for path, name in s.pages.items():
        written[f"reports/{name}"] = _noindex(
            report_page(blobs[f"{v.repo.sha}:{path}"], path, v, down, by_hand)
        )
    written["404.html"] = _noindex(missing_page())
    pages = len(written)
    cuts: List[str] = []
    missing: List[str] = []
    for rel, text in list(written.items()):
        card = _CARD_ID.search(rel)
        text, note = without_note(text)
        text, done, lost = apply_edits(text, rel.rsplit("/", 1)[-1])
        written[rel], got = trim(text, card[0] if card else "")
        cuts += [f"{rel}\t{line}" for line in note + done + got]
        missing += [f"{rel}: edit not found: {line}" for line in lost]
    library = plotly_library()
    for rel, text in list(written.items()):
        shared = shared_library(text, library, "../" if "/" in rel else "")
        if shared != text:
            written[rel], written[PLOTLY] = shared, library
    written["robots.txt"] = "User-agent: *\nDisallow: /\n"
    written["_headers"] = HEADERS
    written["made.json"] = (
        json.dumps(
            {
                "commit": v.repo.sha,
                "made": now.isoformat(timespec="seconds"),
                "pages": pages,
                "cards_in": s.cards,
                "cards_out": s.cards_out,
                "pages_held": {
                    p.rsplit("/", 1)[-1]: w for p, w in s.pages_held.items()
                },
            },
            ensure_ascii=False,
            indent=1,
        )
        + "\n"
    )
    for rel, text in written.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "x", encoding="utf-8") as fh:
            fh.write(text)
    with open(listed, "x", encoding="utf-8") as fh:
        fh.write("".join(f"{line}\n" for line in cuts))
    return s, missing + leaks(out, frozenset(s.cards_out))


def _shown(text: str) -> str:
    """What a reader can see of a page, line for line: style sheets, class names and state keys out, and the \\uXXXX
    of chart text written out."""
    text = re.sub(r"(?s)<style\b.*?</style>", lambda m: "\n" * m[0].count("\n"), text)
    text = re.sub(r"""\s(?:class|data-st)=(?:"[^"\n]*"|'[^'\n]*')""", "", text)
    return re.sub(r"(?<!\\)\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), text)


def leaks(root: Path, cards_out: FrozenSet[str] = frozenset()) -> List[str]:
    """Every hit over every file of ``root``, as ``file:line: what``. Empty means the folder may be shown."""
    root = Path(root)
    files = sorted(p for p in root.rglob("*") if p.is_file() or p.is_symlink())
    bad = [f"{MAX_FILES}+ files"] if len(files) > MAX_FILES else []
    library = plotly_library()
    for path in files:
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            bad.append(f"{rel}: a link, not a file")
            continue
        if path.stat().st_size > MAX_BYTES:
            bad.append(f"{rel}: over 25 MiB")
        text = _BLOB.sub(r"\1", path.read_text(encoding="utf-8", errors="replace"))
        excused = (
            PLOTLY_WORDS
            if rel == PLOTLY and text == _BLOB.sub(r"\1", library)
            else frozenset()
        )
        for what, pattern in PATTERNS.items():
            if what in excused:
                continue
            for m in re.finditer(pattern, text):
                around = text[max(0, m.start() - 80) : m.end() + 80]
                if any(kind == what and words in around for kind, words, _ in ALLOWED):
                    continue
                line = text.count("\n", 0, m.start()) + 1
                shown = " ".join(around.split())
                bad.append(f"{rel}:{line}: {what}: …{shown}…")
        if rel.endswith(".html"):
            seen = _shown(text)
            for what, pattern in TEAM.items():
                for m in re.finditer(pattern, seen):
                    line = seen.count("\n", 0, m.start()) + 1
                    around = " ".join(
                        seen[max(0, m.start() - 60) : m.end() + 60].split()
                    )
                    bad.append(f"{rel}:{line}: {what}: …{around}…")
            bad += _links(root, path, rel, text, cards_out)
    return bad


def _links(
    root: Path, path: Path, rel: str, text: str, cards_out: FrozenSet[str]
) -> List[str]:
    bad = []
    parts = _SCRIPTS.split(text)
    for n, part in enumerate(parts):
        if n % 2:  # of a script or style, only the tag's own src
            part = part[: part.find(">") + 1]
        for m in _HREF.finditer(part):
            href = html.unescape(m[1] if m[1] is not None else m[2])
            named = [c for c in cards_out if c in unquote(href)]
            if named and not re.match(r"(?i)https?://", href):
                bad.append(f"{rel}: link to a card that is not shown: {href}")
                continue
            if rel == "404.html" and href == "/":
                continue
            if not href or re.match(r"(?i)(https?:)?//|#|data:|mailto:", href):
                continue
            target = unquote(href.split("#")[0].split("?")[0])
            if not target:
                continue
            found = os.path.normpath(os.path.join(path.parent, target))
            if (
                target.startswith("/")
                or not found.startswith(str(root) + os.sep)
                or not os.path.isfile(found)
            ):
                bad.append(f"{rel}: link leading nowhere: {href}")
    return bad
