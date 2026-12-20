"""The home page and the thread pages as HTML (G191). No I/O here: everything comes from :mod:`state`.

The text is Chinese because the owner reads it. Quoted records stay in the language they were written in.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any, Dict, FrozenSet, List, Sequence
from urllib.parse import quote

from alpha_research.research_pack.home import bridge, effort, pipeline, state
from alpha_research.research_pack.home.threads import Entry

GITHUB = "https://github.com/wangzl-eric/Invest_strategy"
BASE = "http://localhost:8765"
SECTIONS = (
    ("now", "现在"),
    ("ask", "等你决定"),
    ("pipe", "研究管线"),
    ("effort", "精力分布"),
    ("team", "团队"),
    ("topics", "研究主题"),
    ("rules", "原则"),
    ("src", "来源"),
)
SHOWN = 12  # rows of a list shown before the fold
STATUS_ZH = {
    "running": "在做",
    "review": "等审",
    "blocked": "卡住",
    "queued": "排队",
    "done": "完成",
}
BUCKET_NOTE = {
    "active": "正在推进，或者报告写完在等主管决定。",
    "queued": "想法已经能检验，还没有人开始。",
    "done": "试验跑完、探索后关闭，或者初筛时关闭。最近的在上。",
    "held": "缺数据、缺工具，或者在等一个决定。每行写了在等什么。",
    "method": "讲方法的卡，用在别的研究里，本身不做试验。",
}

CSS = """
:root { --k1:#257de0; --k2:#f47230; --k3:#00b894; --k4:#f2a600; --k5:#a0a0a6; --warn:#8a6d00; }
@media (prefers-color-scheme: dark) { :root { --k1:#338ced; --k2:#e76624; --k3:#00a888; --k4:#d28e05;
  --k5:#77777d; --warn:#e0c060; } }
body { font: 15px/1.65 -apple-system, BlinkMacSystemFont, "PingFang SC", "Segoe UI", sans-serif; }
main.home { max-width: 1040px; margin: 0 auto; padding: 20px 24px 80px; }
.home h1 { font-size: 24px; } .home h2 { font-size: 19px; margin: 40px 0 6px; scroll-margin-top: 52px; }
.home h3 { font-size: 15px; margin: 22px 0 4px; } .home p { margin: 6px 0; }
.jump { position: sticky; top: 0; z-index: 2; background: var(--bg); border-bottom: 1px solid var(--line);
  display: flex; gap: 14px; overflow-x: auto; padding: 8px 0; white-space: nowrap; font-size: 14px; }
.lead { font-size: 16px; } .lead li { margin: 4px 0; } ul { padding-left: 20px; }
.mute { color: var(--mute); } .warn { color: var(--warn); } .small { font-size: 13px; }
.tag { display: inline-block; font-size: 12px; padding: 0 7px; border: 1px solid var(--line); border-radius: 999px;
  color: var(--mute); white-space: nowrap; }
.tag.rec { color: var(--fg); border-color: var(--mute); }
.home table { font-size: 14px; } .home th, .home td { padding: 7px 8px; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; } td.nw { white-space: nowrap; }
.scroll { overflow-x: auto; } .home th { white-space: nowrap; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 13px; margin: 8px 0; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; }
.bars { display: grid; grid-template-columns: max-content 1fr max-content; gap: 8px 10px; align-items: center;
  font-size: 13px; margin: 8px 0 12px; } .bars .v { font-variant-numeric: tabular-nums; }
.bar { display: flex; gap: 2px; height: 20px; }
.bar span { display: block; min-width: 3px; border-radius: 3px; } .bar span:hover { opacity: .8; }
.k1 { background: var(--k1); } .k2 { background: var(--k2); } .k3 { background: var(--k3); }
.k4 { background: var(--k4); } .k5 { background: var(--k5); }
.rule { margin: 14px 0; } .rule b { font-size: 16px; } .rule p { margin: 2px 0 2px 34px; }
.entry { border-left: 2px solid var(--line); padding: 2px 0 14px 14px; margin-left: 4px; }
.entry.record { border-left-color: var(--mute); } .entry h4 { margin: 2px 0; font-size: 15px; font-weight: 600; }
.entry p, .entry ul { margin: 2px 0; font-size: 14px; } .entry details { margin: 4px 0; }
.trail { margin: 8px 0; font-size: 13px; color: var(--mute); }
.trail b { color: var(--fg); }
@media (max-width: 640px) {
  main.home { padding: 12px 14px 60px; }
  table.cards, table.cards tbody, table.cards tr, table.cards td { display: block; }
  table.cards tr.h { display: none; } table.cards tr { border-bottom: 1px solid var(--line); padding: 8px 0; }
  table.cards td { border: 0; padding: 1px 0; } table.cards td.date { color: var(--mute); font-size: 13px; }
  table.cards td:empty { display: none; }
}
"""

SCRIPT = """
(function () {
  var box = document.getElementById('live'), last = box.innerHTML, at = document.getElementById('at');
  function keep() {
    var open = {}; box.querySelectorAll('details[data-k]').forEach(function (d) { open[d.dataset.k] = d.open; });
    return function () {
      box.querySelectorAll('details[data-k]').forEach(function (d) { if (d.dataset.k in open) d.open = open[d.dataset.k]; });
    };
  }
  function tick() {
    if (document.hidden) return;
    fetch('/home/state').then(function (r) { if (!r.ok) throw r; return r.json(); }).then(function (s) {
      at.textContent = s.at; at.className = '';
      if (s.html !== last) { var back = keep(); last = s.html; box.innerHTML = s.html; back(); }
    }).catch(function () {
      at.className = 'warn';
      if (at.textContent.indexOf('连不上') < 0) at.textContent += '（连不上服务，下面是这个时间的内容）';
    });
  }
  setInterval(tick, 60000);
  document.addEventListener('visibilitychange', tick);
})();
"""


def esc(x: Any) -> str:
    return html.escape(str(x), quote=True)


def a(url: str, text: str) -> str:
    """A link; anything that is not a web or local address comes out as plain text."""
    if not re.match(r"^(https?://|/|#)", url):
        return esc(text)
    blank = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
    return f'<a href="{esc(url)}"{blank}>{esc(text)}</a>'


@dataclass
class Links:
    """Where a link goes. ``base`` is '' on the server and the server's address in the static copy."""

    base: str = ""
    tests: FrozenSet[str] = frozenset()  # test pages of the research browser that exist
    reports: Sequence[str] = field(default_factory=tuple)  # newest first

    def topic(self, card: str, family: bool = False) -> str:
        return f"{self.base}/topic/{card}" + ("/family" if family else "")

    def repo(self, path: str) -> str:
        if path.endswith(".html"):
            return f"{self.base}/repo/{quote(path)}"
        return f"{GITHUB}/blob/main/{quote(path)}"

    def pr(self, n: int) -> str:
        return f"{GITHUB}/pull/{n}"

    def test(self, row: pipeline.Row) -> str:
        for t in reversed(row.trials):
            for kind in ("screen", "condition"):
                name = f"{kind}__{t.signal_id}.html"
                if name in self.tests:
                    return f"{self.base}/research_browser/tests/{name}"
        return ""

    def report(self, row: pipeline.Row) -> str:
        page = self.test(row) if row.stage not in ("idea", "eda", "precheck") else ""
        return page or (self.repo(row.report) if row.report else "")


def _table(head: Sequence[str], rows: Sequence[Sequence[str]], nums: int = 99) -> str:
    """Cells are HTML already. Columns from ``nums`` on are numbers."""

    def line(cells: Sequence[str], tag: str) -> str:
        return "".join(
            f"<{tag} class=n>{c}</{tag}>" if n >= nums else f"<{tag}>{c}</{tag}>"
            for n, c in enumerate(cells)
        )

    body = "".join(f"<tr>{line(r, 'td')}</tr>" for r in rows)
    return f'<div class="scroll"><table><tr>{line(head, "th")}</tr>{body}</table></div>'


def _fold(key: str, title: str, body: str, open_: bool = False) -> str:
    return (
        f'<details data-k="{esc(key)}"{" open" if open_ else ""}><summary>{title}</summary>'
        f'<div class="body">{body}</div></details>'
    )


# ---------------------------------------------------------------------------- sections
def waits(rows: Sequence[pipeline.Row]) -> List[pipeline.Row]:
    return [r for r in rows if "等主管决定" in r.verdict]


def _now(v: state.View, links: Links) -> str:
    active = v.bucket("active")
    lead, unrun = waits(active), [r for r in active if "没跑" in r.verdict]
    passed = [r for r in v.rows if any(t.verdict == "PASS" for t in r.trials)]
    trials = sum(len(r.trials) for r in v.rows)
    week, led = v.pr_weeks[0], v.ledger_weeks[0]
    done = sum(week[k] for k in effort.KINDS[:4])
    share = f"（已分类的 {week['research'] / done:.0%}）" if done else ""
    cap = (
        f"，本周上限 {v.budget['cap']} 次"
        if v.budget["cap"] is not None
        else f"；本周上限不知道（{v.budget['why']}）"
    )
    out = [
        f"<b>推进中 {len(active)} 张卡</b>：{len(lead)} 张报告写完，等主管决定；{len(unrun)} 张计划写好，还没跑；"
        f"其余 {len(active) - len(lead) - len(unrun)} 张在按主管的决定改，或者正在做。",
        f"<b>通过过试验的只有 {len(passed)} 张</b>（全部卡一共记了 {trials} 次试验）："
        + "；".join(
            f"{a(links.topic(r.id), r.id)} {esc(r.zh)}，现在是“{esc(r.verdict)}”"
            for r in passed
        )
        + "。",
        f"<b>本周（{week['week']:%m-%d} 起）试验 {led['trials']} 次</b>，预测性查看 {led['looks']} 次{esc(cap)}。",
        f"<b>本周合并 {week['total']} 个 PR</b>：研究产出 {week['research']} 个{share}，流程与规则 {week['process']} 个，"
        f"数据 {week['data']} 个，工具 {week['tooling']} 个"
        + (f"，未分类 {week['unclassified']} 个" if week["unclassified"] else "")
        + "。",
    ]
    return '<ul class="lead">' + "".join(f"<li>{x}</li>" for x in out) + "</ul>"


def _no_queue(v: state.View) -> str:
    if v.queue_problem == "missing":
        return '<p class="warn">没有队列文件。主管的工具还没有接上，这里要等它写出第一份文件才有内容。</p>'
    return f'<p class="warn">队列文件读不出来：{esc(v.queue_problem)}</p>'


def _old(v: state.View) -> str:
    if v.queue and v.now - v.queue.updated_at > state.QUEUE_OLD:
        return f'<p class="warn">队列文件是 {v.queue.updated_at.astimezone(state.SGT):%m-%d %H:%M} 写的，已经超过一天，可能不是现在的情况。</p>'
    return ""


def _ask(v: state.View) -> str:
    if v.queue:
        asks = sorted(v.queue.waiting_on_owner, key=lambda x: x.since)
        top = _old(v) + (
            _table(
                ["编号", "问题", "从哪天开始等", "不回复会怎样"],
                [
                    [
                        esc(x.id),
                        esc(x.question) + (" " + a(x.link, "看材料") if x.link else ""),
                        f"{x.since:%m-%d}",
                        esc(x.default or "一直等你"),
                    ]
                    for x in asks
                ],
            )
            if asks
            else "<p>现在没有等你决定的事。</p>"
        )
    else:
        top = _no_queue(v)
    qs = v.zh.get("questions") or {}
    open_q = [(k, q) for k, q in qs.items() if q.get("status") == "open"]
    settled = [(k, q) for k, q in qs.items() if q.get("status") != "open"]
    body = _table(
        ["编号", "问题", "现在怎么做"],
        [[esc(k), esc(q["question"]), esc(q.get("today", ""))] for k, q in open_q],
    )
    if settled:
        body += (
            '<p class="mute small">已经定了的：'
            + "；".join(
                f"{esc(k)} {esc(q['question'])}→ {esc(q.get('decision', ''))}"
                for k, q in settled
            )
            + "</p>"
        )
    return (
        top
        + f"<h3>方法章程里还没定的 {len(open_q)} 个问题</h3>"
        + '<p class="mute small">定下来之前，按“现在怎么做”那一列执行。</p>'
        + body
    )


def _why(row: pipeline.Row) -> str:
    if row.reason_zh:
        return esc(row.reason_zh)
    if not row.reason:
        return ""
    short = pipeline.plain(row.reason)
    return esc(short) + (
        "" if re.search(r"[\u4e00-\u9fff]", short) else ' <span class="tag">原文</span>'
    )


def _card_rows(rows: Sequence[pipeline.Row], links: Links, why: bool = True) -> str:
    out = [
        '<table class="cards"><tr class="h"><th>卡</th><th>走到哪一步</th>'
        + ("<th>为什么在这里</th>" if why else "")
        + "<th>最近</th><th>报告</th></tr>"
    ]
    for r in rows:
        url = links.report(r)
        out.append(
            f"<tr><td>{a(links.topic(r.id), r.id)}<br>{esc(r.zh or r.slug)}</td>"
            f"<td><b>{esc(r.verdict)}</b><br><span class='mute small'>{pipeline.STAGE_ZH[r.stage]}</span></td>"
            + (f"<td>{_why(r)}</td>" if why else "")
            + f'<td class="nw date">{esc(r.date[5:] if r.date[:4] == "2026" else r.date)}</td>'
            f'<td class="nw">{a(url, "看报告") if url else ""}</td></tr>'
        )
    return "".join(out) + "</table>"


def _pipe(v: state.View, links: Links) -> str:
    out = [f"<p>一共 {len(v.rows)} 张卡。点卡号看它的来龙去脉。</p>"]
    for name in ("active", "queued", "done", "held", "method"):
        rows = v.bucket(name)
        head = (
            f"<h3>{pipeline.LIST_ZH[name]}（{len(rows)}）</h3>"
            f'<p class="mute small">{BUCKET_NOTE[name]}</p>'
        )
        if not rows:
            out.append(head + "<p>没有。</p>")
        elif name in ("held", "method"):
            out.append(head + _fold(name, f"展开 {len(rows)} 张", _card_rows(rows, links)))
        else:
            out.append(head + _card_rows(rows[:SHOWN], links))
            if len(rows) > SHOWN:
                rest = rows[SHOWN:]
                out.append(_fold(name, f"更早的 {len(rest)} 张", _card_rows(rest, links)))
    return "".join(out)


def _bars(rows: Sequence[tuple], top: int) -> str:
    """(label, [(css class, name, value)], right text) as horizontal bars on one scale."""
    out = ['<div class="bars">']
    for label, parts, right in rows:
        seg = "".join(
            f'<span class="{k}" style="flex:0 1 {100 * n / top:.2f}%" title="{esc(label)} {esc(name)} {n}"></span>'
            for k, name, n in parts
            if n
        )
        out.append(
            f'<div>{esc(label)}</div><div class="bar">{seg}</div><div class="v">{right}</div>'
        )
    return "".join(out) + "</div>"


def _effort(v: state.View, links: Links) -> str:
    weeks = v.pr_weeks
    first, last = weeks[-1]["week"], v.now.date()
    span = f"{first:%Y-%m-%d} 到 {last:%Y-%m-%d}"
    keys = list(zip(("k1", "k2", "k3", "k4", "k5"), effort.KINDS))
    legend = "".join(
        f'<span><i class="{c}"></i>{effort.KIND_ZH[k]}</span>' for c, k in keys
    )
    chart = _bars(
        [
            (
                f"{w['week']:%m-%d}" + (" 本周" if n == 0 else ""),
                [(c, effort.KIND_ZH[k], w[k]) for c, k in keys],
                f"研究 {w['research']} / 共 {w['total']}",
            )
            for n, w in enumerate(weeks)
        ],
        max([w["total"] for w in weeks] + [1]),
    )
    table = _table(
        ["周一是", *[effort.KIND_ZH[k] for k in effort.KINDS], "合计"],
        [
            [f"{w['week']:%m-%d}", *[str(w[k]) for k in effort.KINDS], str(w["total"])]
            for w in weeks
        ],
        1,
    )
    inside = [p for p in v.repo.prs if p.at.date() >= first]
    unknown = [p for p in inside if p.kind == "unclassified"]
    listed = "".join(
        f"<li>{a(links.pr(p.pr), f'PR {p.pr}')} {p.at:%m-%d} {esc(p.title)}</li>"
        for p in unknown
    )
    every = "".join(
        f"<h4>{effort.KIND_ZH[k]}</h4><ul class=small>"
        + "".join(
            f"<li>{a(links.pr(p.pr), f'PR {p.pr}')} {p.at:%m-%d} {esc(p.title)} <span class=mute>（{esc(p.why)}）</span></li>"
            for p in inside
            if p.kind == k and p.at.date() >= weeks[0]["week"]
        )
        + "</ul>"
        for k in effort.KINDS
        if weeks[0][k]
    )
    led = _table(
        ["周一是", "试验", "其中通过", "预测性查看"],
        [
            [f"{w['week']:%m-%d}", str(w["trials"]), str(w["passes"]), str(w["looks"])]
            for w in v.ledger_weeks
        ],
        1,
    )
    cap = v.budget["cap"]
    budget = (
        f"本周用了 {v.budget['used']} 次，上限 {cap} 次。"
        if cap is not None
        else f"本周用了 {v.budget['used']} 次。上限不知道：{esc(v.budget['why'])}。"
    )
    stages = _bars(
        [
            (pipeline.STAGE_ZH[s], [("k1", "张卡", n)], f"{n} 张")
            for s in pipeline.STAGES
            for n in [sum(r.stage == s for r in v.rows)]
        ],
        max(sum(r.stage == s for r in v.rows) for s in pipeline.STAGES) or 1,
    )
    out = [
        "<h3>图 1　每周合并的 PR：研究产出，还是流程、数据、工具</h3>",
        f'<p class="mute small">{span}，按新加坡时间的周一到周日；来自合并记录。PR 的数量不等于花的时间，大的小的都算一个。</p>',
        f'<div class="legend">{legend}</div>{chart}',
        _fold("pr-table", "图 1 的数字", table),
        _fold("pr-rule", "怎么分的类", f"<p>{effort.RULE_ZH}</p>"),
        _fold("pr-list", f"本周 {weeks[0]['total']} 个 PR 逐个看", every or "<p>没有。</p>"),
    ]
    out.append(
        f"<p>六周里没能分类的 {len(unknown)} 个：</p><ul class=small>{listed}</ul>"
        if unknown
        else "<p>六周里的 PR 都分了类。</p>"
    )
    out += [
        "<h3>表 1　每周的试验和查看</h3>",
        f'<p class="mute small">{span}，来自信号账本。试验按设定的第一次运行计数，重跑不算；查看是探索分析里计数的预测性检验。</p>',
        f"{led}<p>{budget}</p>",
        "<h3>图 2　卡片走到了哪一步</h3>",
        '<p class="mute small">全部卡片，按走到的最远一步。“正式评审”为 0 是因为评审过的都已登记进策略池。</p>',
        stages,
        "<h3>表 2　策略池</h3>",
        _table(
            ["策略", "状态", "评审结论"],
            [
                [
                    esc(r["strategy_id"]),
                    esc(pipeline.POOL_ZH.get(r["state"], r["state"])),
                    esc(pipeline.REVIEW_ZH.get(r["verdict"], r["verdict"] or "—")),
                ]
                for r in v.pool
            ],
        )
        if v.pool
        else "<p>策略池是空的。</p>",
        "<h3>表 3　按主题</h3>",
        '<p class="mute small">来自各主题的 theme.yaml；“最近”是它的卡片最后一次有动静的日期。没有归入主题的卡不在表里。</p>',
        _themes(v, links),
    ]
    return "".join(out)


def _themes(v: state.View, links: Links) -> str:
    def row(t: Dict) -> List[str]:
        n = t["lists"]
        cards = "、".join(a(links.topic(c), c[5:]) for c in t["cards"]) or "—"
        return [
            esc(t["theme"]),
            "开着" if t["open"] else "已关",
            cards,
            str(n["active"]),
            str(n["done"]),
            str(t["trials"]),
            esc(t["moved"][5:]) or "—",
        ]

    head = ["主题", "状态", "卡片（IDEA-）", "推进中", "已完成", "试验", "最近"]
    live = [t for t in v.themes if t["open"]]
    shut = [t for t in v.themes if not t["open"]]
    loose = sum(not r.theme for r in v.rows if r.bucket != "method")
    return (
        _table(head, [row(t) for t in live], 3)
        + _fold(
            "themes", f"已关的 {len(shut)} 个主题", _table(head, [row(t) for t in shut], 3)
        )
        + f'<p class="mute small">另有 {loose} 张卡没有归入主题（方法卡不算）。</p>'
    )


def _team(v: state.View, links: Links) -> str:
    if not v.queue:
        return _no_queue(v)
    order = {s: n for n, s in enumerate(STATUS_ZH)}
    goals = sorted(v.queue.goals, key=lambda g: (order[g.status], g.id))

    def table(rows: Sequence[bridge.Goal]) -> str:
        return _table(
            ["目标", "谁", "状态", "做什么", "类别", "PR"],
            [
                [
                    esc(g.id),
                    esc(g.who or "还没派"),
                    STATUS_ZH[g.status],
                    esc(g.line) + "".join(" " + a(links.topic(c), c) for c in g.cards),
                    effort.KIND_ZH[g.kind],
                    a(links.pr(g.pr), str(g.pr)) if g.pr else "",
                ]
                for g in rows
            ],
        )

    now = [g for g in goals if g.status in ("running", "review", "blocked")]
    later = [g for g in goals if g.status == "queued"]
    past = [g for g in goals if g.status == "done"]
    out = _old(v) + (table(now) if now else "<p>现在没有人在做事。</p>")
    out += _fold("team-q", f"排队的 {len(later)} 个", table(later)) if later else ""
    out += _fold("team-d", f"做完的 {len(past)} 个", table(past)) if past else ""
    return out


def _topics(v: state.View, links: Links) -> str:
    rows = sorted(
        (r for r in v.rows if r.bucket != "method"),
        key=lambda r: (r.date, r.id),
        reverse=True,
    )

    def items(rs: Sequence[pipeline.Row]) -> str:
        return (
            "<ul>"
            + "".join(
                f'<li><span class="mute">{esc(r.date[5:])}</span> {a(links.topic(r.id), r.id)} {esc(r.zh or r.slug)}'
                f' <span class="mute">· {esc(r.verdict)}</span></li>'
                for r in rs
            )
            + "</ul>"
        )

    return (
        "<p>每张卡一条线，像一封邮件的往来：最后的报告在最上面，往下是更早的试验、查看、决定和改动。"
        "从同一个想法长出来的几张卡，可以合在一起看。</p>"
        + items(rows[:SHOWN])
        + _fold("topics", f"其余 {len(rows) - SHOWN} 张", items(rows[SHOWN:]))
    )


def _rules(v: state.View, links: Links) -> str:
    entries = v.zh.get("entries") or {}
    if not v.blocks:
        return '<p class="warn">读不到章程文件。</p>'

    def stale(i: str) -> str:
        e = entries.get(i)
        if not e:
            return f' <span class="warn">（还没有中文，原文：{esc(v.blocks[i].text)}）</span>'
        if e.get("en_hash") != v.blocks[i].hash:
            return ' <span class="warn">（英文原文已改，中文还没跟上）</span>'
        return ""

    out = [
        f'<p class="mute small">{esc(v.in_force)}　英文原文是准的：{a(links.repo(state.charter.CHARTER), "METHODOLOGY.md")}</p>'
    ]
    for i in [k for k in v.blocks if re.fullmatch(r"P\d+", k)]:
        e = entries.get(i) or {}
        out.append(
            f'<div class="rule"><b>{i[1:]}．{esc(e.get("text", ""))}</b>{stale(i)}'
            f'<p><span class="mute">为什么</span>　{esc(e.get("why", ""))}</p>'
            f'<p><span class="mute">案例</span>　{esc(e.get("case", ""))}</p></div>'
        )

    def source(i: str) -> str:
        b = v.blocks[i]
        op = (
            f'<br><span class="warn">还没定：{esc("、".join(b.open))}</span>'
            if b.open
            else ""
        )
        return esc(b.source or "—") + op

    terms = [k for k in v.blocks if k.startswith("GL-")]
    out.append(
        _fold(
            "gl",
            f"名词表（{len(terms)} 个词）",
            _table(
                ["词", "意思", "例子", "出自"],
                [
                    [
                        f"<b>{esc(e.get('name', i))}</b>",
                        esc(e.get("text", "")) + stale(i),
                        esc(e.get("example", "")),
                        source(i),
                    ]
                    for i in terms
                    for e in [entries.get(i) or {}]
                ],
            ),
        )
    )
    groups: Dict[str, List[str]] = {}
    for i in v.blocks:
        if not re.fullmatch(r"P\d+", i) and not i.startswith("GL-"):
            groups.setdefault(i.rsplit("-", 1)[0], []).append(i)
    for g, ids in groups.items():
        title = state.charter.STAGE_ZH.get(g, g)
        out.append(
            _fold(
                f"st-{g}",
                f"{esc(title)}（{len(ids)} 条）",
                _table(
                    ["编号", "规则", "出自"],
                    [
                        [
                            i,
                            esc((entries.get(i) or {}).get("text", "")) + stale(i),
                            source(i),
                        ]
                        for i in ids
                    ],
                ),
            )
        )
    return "".join(out)


def _sources(v: state.View, links: Links) -> str:
    rows = [
        [
            esc(s.name),
            esc(s.live),
            esc(s.as_of)
            + (f'<br><span class="warn">{esc(s.problem)}</span>' if s.problem else ""),
        ]
        for s in v.sources
    ]
    out = "<p>每次打开或刷新页面都重新读一遍，开着的页面每分钟自己更新。仓库里的内容以最近一次从 GitHub 抓取为准，服务每 10 分钟抓一次。</p>"
    out += _table(["来源", "新旧", "读到的版本"], rows)
    if v.repo.borrowed:
        out += f'<p class="warn small">这些中文文件还没合并进主分支，用的是程序旁边的那份：{esc("、".join(p.rsplit("/", 1)[-1] for p in v.repo.borrowed))}</p>'
    out += (
        "<h3>别的入口</h3><ul>"
        + "".join(
            f"<li>{x}</li>"
            for x in (
                a(
                    f"{links.base}/research_browser/index.html",
                    "研究浏览器：每次试验的报告、中间步骤、复现笔记本",
                ),
                a("http://localhost:8888/lab", "JupyterLab（要先运行 make research）"),
                a(
                    f"{GITHUB}/blob/main/alpha_research/research/RESEARCH_INDEX.md",
                    "GitHub 上的研究目录",
                ),
                a(
                    "https://app.notion.com/p/40004b45ecf38194bb98f74957bc80a7",
                    "Notion 项目中心",
                ),
            )
        )
        + "</ul>"
    )
    if links.reports:
        out += (
            "<h3>报告文件夹里最新的几份</h3><ul>"
            + "".join(
                f"<li>{a(f'{links.base}/reports/{quote(n)}', n.rsplit('.', 1)[0])}</li>"
                for n in links.reports[:10]
            )
            + "</ul>"
        )
    return out


def fragment(v: state.View, links: Links) -> str:
    """Everything that changes. It holds no clock, so an unchanged page stays unchanged."""
    body = {
        "now": _now(v, links),
        "ask": _ask(v),
        "pipe": _pipe(v, links),
        "effort": _effort(v, links),
        "team": _team(v, links),
        "topics": _topics(v, links),
        "rules": _rules(v, links),
        "src": _sources(v, links),
    }
    title = {**dict(SECTIONS), "team": "团队在做什么", "src": "数据从哪来"}
    return "".join(f'<h2 id="{k}">{title[k]}</h2>{body[k]}' for k, _ in SECTIONS)


def _shell(title: str, body: str, base_css: str, script: str = "") -> str:
    return (
        '<!doctype html><html lang="zh"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{esc(title)}</title><style>{base_css}{CSS}</style></head><body>"
        f'<main class="home">{body}</main>'
        + (f"<script>{script}</script>" if script else "")
        + "</body></html>"
    )


def home(v: state.View, links: Links, base_css: str, live: bool = True) -> str:
    at = f"{v.now:%Y-%m-%d %H:%M:%S}"
    told = (
        f'读取时间 <span id="at">{at}</span>，每分钟自动更新'
        if live
        else f"这是 {at} 的静态副本，不会更新。实时的在 {a(BASE, BASE)}"
    )
    jump = "".join(a(f"#{k}", t) for k, t in SECTIONS)
    return _shell(
        "研究主页",
        f'<h1>研究主页</h1><div class="mute small">{told}</div><div class="jump">{jump}</div>'
        f'<div id="live">{fragment(v, links)}</div>',
        base_css,
        SCRIPT if live else "",
    )


# ---------------------------------------------------------------------------- threads
def _english(text: str) -> bool:
    return not re.search(r"[\u4e00-\u9fff]", text)


def _entry(e: Entry, links: Links, n: int, card: str = "") -> str:
    tag = (
        '<span class="tag rec">记录</span>'
        if e.kind == "record"
        else '<span class="tag">摘要</span>'
    )
    link = ""
    if e.link.startswith("pr:"):
        link = a(links.pr(int(e.link[3:])), f"PR {e.link[3:]}")
    elif e.link:
        url = e.link if e.link.startswith("http") else links.repo(e.link)
        link = a(url, "看出处")
    lines = [x for x in e.lines if x]
    long = sum(map(len, lines)) > 260
    body = (
        "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in lines) + "</ul>" if lines else ""
    )
    if long:
        body = _fold(f"e{n}", "展开" + ("（英文原文）" if _english(lines[0]) else ""), body)
    who = f" · {esc(e.who)}写" if e.who else ""
    where = f" · {a(links.topic(card), card)}" if card else ""
    return (
        f'<div class="entry {e.kind}"><div class="mute small">{esc(e.at)} {tag}{who}{where} {link}</div>'
        f"<h4>{esc(e.title)}</h4>{body}</div>"
    )


def topic(
    v: state.View, th: Dict[str, Any], links: Links, base_css: str, family: bool = False
) -> str:
    row: pipeline.Row = th["row"]
    reached = pipeline.STAGES.index(row.stage)
    trail = " → ".join(
        f"<b>{pipeline.STAGE_ZH[s]}</b>" if n == reached else pipeline.STAGE_ZH[s]
        for n, s in enumerate(pipeline.STAGES)
    )
    out = [
        f'<p class="small">{a(links.base + "/#topics", "← 研究主页")}</p>',
        f"<h1>{row.id}　{esc(row.zh or row.slug)}</h1>",
        f'<div class="mute small">读取时间 {v.now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍</div>',
        f'<div class="trail">{trail}</div>',
        f'<p class="lead"><b>{esc(row.verdict)}</b>'
        + (f"。{_why(row)}" if row.reason else "")
        + "</p>",
    ]
    if row.reason and row.reason_zh:
        out.append(
            _fold("why", f"原文（{esc(row.reason_from)}）", f"<p>{esc(row.reason)}</p>")
        )
    reports = [(links.repo(p), p.rsplit("/", 1)[-1]) for p in th["pages"]]
    if links.test(row):
        reports.insert(0, (links.test(row), "试验的完整页面"))
    if row.report and not row.report.endswith(".html"):
        reports.append((links.repo(row.report), row.report.rsplit("/", 1)[-1] + "（英文）"))
    out.append("<h2>最后的报告</h2>")
    out.append(
        "<ul>" + "".join(f"<li>{a(u, n)}</li>" for u, n in reports) + "</ul>"
        if reports
        else "<p>还没有报告。</p>"
    )
    fam = th["family"]
    if fam:
        listed = (
            "<ul>"
            + "".join(
                f"<li>{a(links.topic(r.id), r.id)} {esc(r.zh or r.slug)} <span class=mute>· {esc(r.verdict)}</span></li>"
                for r in fam
            )
            + "</ul>"
        )
        out.append(_fold("fam", f"同一族的 {len(fam)} 张卡（由“受谁启发”和模型谱系连起来）", listed))
        out.append(
            "<p>"
            + (
                a(links.topic(row.id), "只看这一张卡")
                if family
                else a(links.topic(row.id, True), "把全族的往来合在一起看")
            )
            + "</p>"
        )
    if th["decisions"]:
        out.append(
            "<p>提到的负责人决定："
            + "、".join(f"{d}（{'、'.join(w)}）" for d, w in th["decisions"])
            + "</p>"
        )
    entries = th["entries"]
    records = sum(e.kind == "record" for _, e in entries)
    out += [
        f"<h2>往来（{len(entries)} 条）</h2>",
        f'<p class="mute small">最新的在上。“记录”是账本、预检和合并留下的，{records} 条；“摘要”是有人写的，{len(entries) - records} 条。标题保留写的时候的语言。</p>',
    ]
    if v.notes_problem == "missing":
        out.append('<p class="mute small">没有讨论记录文件，所以聊天里的讨论不在这里。</p>')
    elif v.notes_problem:
        out.append(f'<p class="warn">讨论记录文件读不出来：{esc(v.notes_problem)}</p>')
    out += [
        _entry(e, links, n, c if family else "") for n, (c, e) in enumerate(entries)
    ]
    return _shell(f"{row.id} {row.zh}", "".join(out), base_css)
