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
.read { font-size: 13px; color: var(--mute); border-left: 2px solid var(--line); padding-left: 10px; margin: 2px 0 16px; }
.read b { color: var(--fg); font-weight: 600; }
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


def _read(how: str, means: str) -> str:
    """The two lines under every chart and table (charter OP-8): how to read it, and what it says. Both are HTML."""
    return f'<p class="read"><b>怎么看：</b>{how}<br><b>说明什么：</b>{means}</p>'


def _fold(key: str, title: str, body: str, open_: bool = False) -> str:
    return (
        f'<details data-k="{esc(key)}"{" open" if open_ else ""}><summary>{title}</summary>'
        f'<div class="body">{body}</div></details>'
    )


# ---------------------------------------------------------------------------- sections
def _off_ledger(v: "state.View") -> str:
    """Runs the signal ledger does not hold: the ones a card records (counted in the tables) and the lead's list of runs
    recorded nowhere (never counted; the weekly counts are low by exactly those)."""
    parts = []
    if v.card_runs:
        each = "；".join(
            f"{t.card} {t.date[5:]} {'失败' if t.verdict == 'FAIL' else '通过'}"
            for t in sorted(v.card_runs, key=lambda t: t.date)
        )
        parts.append(f"表里算上了 {len(v.card_runs)} 次只记在卡片上、账本里没有的试验（研究文件夹里的一次性检验）：{each}。")
    for u in v.unrecorded:
        card, day = u.get("card", ""), str(u.get("date", ""))[5:]
        parts.append(
            f"已知还有 {u['runs']} 次试验或计数的查看，账本和卡片都没有记，表里没有算它们：{card} {u.get('what_zh') or u.get('what', '')}"
            f"（PR {u.get('pr', '?')}，{day}，{u.get('mark_zh') or '研究日志里标为试验'}）。"
        )
    if v.unrecorded:
        n = sum(int(u["runs"]) for u in v.unrecorded)
        parts.append(f"所以每周的试验数至少低了这 {n} 次，记录补好（主管在安排）以前就是这样。")
    return "".join(parts)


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
            + (
                _read(
                    "每行是一件等你回复的事；“不回复会怎样”一列写了到时候默认怎么做，“看材料”是它的出处。",
                    f"现在有 {len(asks)} 件，最久的从 {asks[0].since:%m-%d} 起等了 {(v.now.date() - asks[0].since).days} 天。",
                )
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
        + _read(
            "“现在怎么做”一列，是你还没回答时团队照着执行的做法；答了才会改。",
            f"方法章程里有 {len(open_q)} 个问题还没定，另有 {len(settled)} 个已经定了。",
        )
    )


def _old_rule(row: pipeline.Row) -> str:
    """DX165: a reason that quotes the abolished pass-chance line is marked as history, with today's state beside it."""
    tag = (
        f'<span class="tag" title="{esc(row.rule_why)}">历史</span>'
        if row.rule_why
        else '<span class="tag">历史</span>'
    )
    if row.old_rule == "stopped":
        return f"{tag} 曾因事前通过率被停，该规则已于 {pipeline.CHANCE_ABOLISHED} 取消（DX165）。当时的记录："
    if row.old_rule == "mentions":
        return f"{tag} 下面提到的事前通过率线已于 {pipeline.CHANCE_ABOLISHED} 取消（DX165），只是当时的记录："
    return ""


def _missing(row: pipeline.Row) -> str:
    """What the card still lacks, from its own last ``blocked by:`` line."""
    if not row.blocked:
        return ""
    return f'<br><span class="mute small">还缺：{esc(row.blocked)} <span class="tag">原文</span></span>'


def _why(row: pipeline.Row) -> str:
    if row.reason_zh:
        return _old_rule(row) + esc(row.reason_zh) + _missing(row)
    if not row.reason:
        return _missing(row)
    short = pipeline.plain(pipeline.strip_chance(row.reason))
    tag = "" if re.search(r"[\u4e00-\u9fff]", short) else ' <span class="tag">原文</span>'
    return _old_rule(row) + esc(short) + tag + _missing(row)


def _card_means(name: str, all_rows: Sequence[pipeline.Row], shown: int) -> str:
    n = len(all_rows)
    verdicts = [r.verdict for r in all_rows]
    if name == "active":
        waits_ = sum("等主管决定" in x for x in verdicts)
        unrun = sum("没跑" in x for x in verdicts)
        return f"{n} 张里，{waits_} 张报告写完在等主管决定，{unrun} 张计划写好还没跑，其余在按决定改或正在做。"
    if name == "queued":
        return f"{n} 张已经能检验，还没有人开始；它们是下一批研究的来源。"
    if name == "done":
        failed = sum(x.startswith("试验") for x in verdicts)
        closed = sum(x in ("已关闭", "初筛时关闭") for x in verdicts)
        passed = [r.id for r in all_rows if any(t.verdict == "PASS" for t in r.trials)]
        later = (
            f"通过过试验的有 {len(passed)} 张也在这里（{'、'.join(passed)}），通过之后被审查或评审挡下了；其余通过的在“推进中”或“暂缓”。"
            if passed
            else "通过过试验的不在这里，它们在“推进中”或“暂缓”。"
        )
        return f"{n} 张里，{failed} 张是试验没过，{closed} 张是探索后或初筛时关闭；{later}"
    if name == "held":
        return f"{n} 张暂时不能往前走；每行的原因就是它在等什么。"
    return f"{n} 张是方法卡，不单独做试验，它们的结论用在别的研究里。"


def _card_rows(
    rows: Sequence[pipeline.Row],
    links: Links,
    why: bool = True,
    name: str = "",
    all_rows: Sequence[pipeline.Row] = (),
    rest: bool = False,
) -> str:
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
    means = (
        f"这 {len(rows)} 张是更早的，读法同上。"
        if rest
        else _card_means(name, all_rows or rows, len(rows))
    )
    return (
        "".join(out)
        + "</table>"
        + _read(
            "每行一张卡：第二列是它走到的最远一步和现在的结论，第三列是原因（引自记录，“原文”表示还没有中文），" "点卡号看它的全部往来。",
            means,
        )
    )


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
            out.append(
                head
                + _fold(name, f"展开 {len(rows)} 张", _card_rows(rows, links, name=name))
            )
        else:
            out.append(head + _card_rows(rows[:SHOWN], links, name=name, all_rows=rows))
            if len(rows) > SHOWN:
                rest = rows[SHOWN:]
                out.append(
                    _fold(
                        name,
                        f"更早的 {len(rest)} 张",
                        _card_rows(rest, links, name=name, rest=True),
                    )
                )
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
                f"宽 {w['research']} · 严 {w['strict']} / 共 {w['total']}",
            )
            for n, w in enumerate(weeks)
        ],
        max([w["total"] for w in weeks] + [1]),
    )
    table = _table(
        ["周一是", *[effort.KIND_ZH[k] for k in effort.KINDS], "合计", "其中严格口径"],
        [
            [
                f"{w['week']:%m-%d}",
                *[str(w[k]) for k in effort.KINDS],
                str(w["total"]),
                str(w["strict"]),
            ]
            for w in weeks
        ],
        1,
    )
    inside = [p for p in v.prs if p.at.date() >= first]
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
    done_ = {k: sum(w[k] for w in weeks) for k in effort.KINDS}
    total_ = sum(done_.values())
    classified = total_ - done_["unclassified"]
    strict_ = sum(w["strict"] for w in weeks)
    fig1 = (
        f"这六周合并了 {total_} 个 PR（已分类 {classified} 个）。宽口径的研究产出 {done_['research']} 个，占已分类的"
        f" {done_['research'] / max(classified, 1):.0%}；严格口径只有 {strict_} 个，占 {strict_ / max(classified, 1):.0%}。"
        f"其余：流程与规则 {done_['process']} 个，数据 {done_['data']} 个，工具 {done_['tooling']} 个。"
        "PR 的个数不等于花的时间。"
    )
    shares = _table(
        ["口径", "六周里的 PR", "占已分类的", "算进来的是"],
        [
            [
                "宽口径：研究产出",
                str(done_["research"]),
                f"{done_['research'] / max(classified, 1):.0%}",
                "标题和改动的文件都指向研究",
            ],
            [
                "严格口径",
                str(strict_),
                f"{strict_ / max(classified, 1):.0%}",
                "新写了卡片、探索分析、试验或评审",
            ],
        ],
        1,
    )
    not_strict = [p for p in inside if p.kind == "research" and not p.strict]
    outside = (
        "".join(
            f"<h4>{esc(effort.STRICT_OUT_ZH[k])}（{len(g)} 个）</h4><ul class=small>"
            + "".join(
                f"<li>{a(links.pr(p.pr), f'PR {p.pr}')} {p.at:%m-%d} {esc(p.title)}</li>"
                for p in g
            )
            + "</ul>"
            for k in ("title", "files")
            for g in [[p for p in not_strict if p.strict_out == k]]
            if g
        )
        or "<p>没有。</p>"
    )
    git_n = sum(p.source == "git" and p.at.date() >= first for p in inside)
    hub_n = len(inside) - git_n
    gh_note = (
        f"合并记录 {git_n} 个，加上 GitHub 的列表补上 {hub_n} 个（它们没有自己的合并提交，是随别的 PR 进了主分支）。"
        if not v.github_problem
        else f"GitHub 的列表没读到（{esc(v.github_problem)}），所以只数了合并记录里的 {git_n} 个，"
        "随别的 PR 进主分支的 PR 没算进来，数会偏少。"
    )
    by_stage = {s_: sum(r.stage == s_ for r in v.rows) for s_ in pipeline.STAGES}
    methods = sum(r.stage == "idea" and r.bucket == "method" for r in v.rows)
    out = [
        "<h3>图 1　每周合并的 PR：研究产出，还是流程、数据、工具</h3>",
        f'<p class="mute small">{span}，按新加坡时间的周一到周日；来自合并记录。PR 的数量不等于花的时间，大的小的都算一个。{gh_note}</p>',
        f'<div class="legend">{legend}</div>{chart}',
        _read(
            "每一行是一周（周一起算），整条的长度是这周合并的 PR 总数，颜色是类别；蓝色越长，精力越多花在研究本身。"
            "右边写“宽 = 宽口径的研究数 · 严 = 严格口径的研究数 / 总数”。各行用同一个刻度。",
            fig1,
        ),
        "<h4>两个占比，并排</h4>",
        shares,
        _read(
            "宽口径看标题和文件指向哪一类；严格口径只数做出了卡片、探索分析、试验或评审的 PR。两个口径用的是同一批 PR。",
            f"同样的 {classified} 个已分类 PR，宽口径说研究占 {done_['research'] / max(classified, 1):.0%}，"
            f"严格口径说 {strict_ / max(classified, 1):.0%}。严格口径是下限：有些没算进去的 PR 也是真研究，"
            "比如没有卡片的研究、结题书。",
        ),
        _fold("pr-strict-rule", "严格口径怎么算", f"<p>{effort.STRICT_RULE_ZH}</p>"),
        _fold("pr-strict-out", f"宽口径算研究、严格口径不算的 {len(not_strict)} 个", outside),
        _fold(
            "pr-table",
            "图 1 的数字",
            table
            + _read(
                "同图 1 的数字版，最后一列是各类相加。",
                "用来核对图上的读数；两者一定一致，因为出自同一份合并记录。",
            ),
        ),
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
        f'<p class="mute small">{span}，来自信号账本。试验按设定的第一次运行计数，重跑不算；查看是探索分析里计数的预测性检验。'
        f"{_off_ledger(v)}</p>",
        led,
        _read(
            "每行一周：试验是新设定的第一次运行，其中通过的单列，预测性查看是探索分析里计数的那种检验。",
            f"六周里试验 {sum(w['trials'] for w in v.ledger_weeks)} 次，通过 {sum(w['passes'] for w in v.ledger_weeks)} 次，"
            f"预测性查看 {sum(w['looks'] for w in v.ledger_weeks)} 次。{budget}",
        ),
        "<h3>图 2　卡片走到了哪一步</h3>",
        '<p class="mute small">全部卡片，按走到的最远一步。“正式评审”为 0 是因为评审过的都已登记进策略池。</p>',
        stages,
        _read(
            "每条是一个阶段，长度是走到这一步、没有更远的卡数，所有条用同一个刻度。",
            f"{by_stage['idea']} 张卡还停在想法，其中 {methods} 张是方法卡、不会往下走，真正还没开始的是 {by_stage['idea'] - methods} 张；"
            f"{by_stage['eda']} 张做到了探索分析，"
            f"{by_stage['screen']} 张做到了筛选，进到策略池的只有 {by_stage['pool']} 张。",
        ),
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
        + _read(
            "每行一个登记过的策略；状态是它在生命周期里的位置，评审结论来自它最后一次评审。",
            f"策略池里 {len(v.pool)} 个："
            + "、".join(
                f"{sum(r['state'] == k for r in v.pool)} 个{zh}"
                for k, zh in pipeline.POOL_ZH.items()
            )
            + "。",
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
    how = "每行一个研究主题；后四列是它的卡片里推进中、已完成的张数、一共用了几次试验，和最近一次有动静的日期。"
    no_trial = sum(t["trials"] == 0 for t in live)
    return (
        _table(head, [row(t) for t in live], 3)
        + _read(
            how,
            f"{len(live)} 个主题开着，{no_trial} 个到现在一次试验也没有用；卡片多半停在探索分析。",
        )
        + _fold(
            "themes",
            f"已关的 {len(shut)} 个主题",
            _table(head, [row(t) for t in shut], 3)
            + _read(how, f"这 {len(shut)} 个主题已经关闭，不再有新的动作。"),
        )
        + f'<p class="mute small">另有 {loose} 张卡没有归入主题（方法卡不算）。</p>'
    )


def _team(v: state.View, links: Links) -> str:
    if not v.queue:
        return _no_queue(v)
    order = {s: n for n, s in enumerate(STATUS_ZH)}
    goals = sorted(v.queue.goals, key=lambda g: (order[g.status], g.id))

    def table(rows: Sequence[bridge.Goal]) -> str:
        blocked = sum(g.status == "blocked" for g in rows)
        kinds = "、".join(
            f"{effort.KIND_ZH[k]} {sum(g.kind == k for g in rows)} 个"
            for k in effort.KINDS[:4]
            if any(g.kind == k for g in rows)
        )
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
        ) + _read(
            "每行一个目标：谁在做、现在的状态（在做、等审、卡住、排队、完成）、一句话说明，卡号可以点进它的往来，PR 可以点开。",
            f"这 {len(rows)} 个目标里 {blocked} 个卡住；按类别：{kinds or '—'}。",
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
    return (
        "<h3>研究章程：怎么得到一个结果</h3>"
        + _research_charter(v, links)
        + "<h3>汇报章程：怎么讲一个结果</h3>"
        + _reporting_charter(v, links)
    )


def _status_zh(line: str) -> str:
    """The charter's status line in Chinese; anything else it says stays as written."""
    m = re.match(r"In force since (\d{4}-\d\d-\d\d)(?: \(([^)]*)\))?", line)
    return f"已生效，自 {m[1]} 起" + (f"（{m[2]}）" if m[2] else "") if m else line


def _check_zh(b: "state.charter.Block") -> str:
    """Whether a program checks the rule. The English file says "no check" fourteen times; P10 is about exactly that."""
    if not b.check:
        return ""
    if "no check" in b.check.lower():
        return '<br><span class="warn">没有程序检查</span>'
    return f'<br><span class="mute small">{esc(b.check)}</span>'


def _research_charter(v: state.View, links: Links) -> str:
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
        f'<p class="mute small">{esc(_status_zh(v.in_force))}　英文原文是准的：{a(links.repo(state.charter.CHARTER), "METHODOLOGY.md")}</p>'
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
        return esc(b.source or "—") + op + _check_zh(b)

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
            )
            + _read(
                "每行一个词：它的意思、一个例子，最后一列是这个词出自哪些决定；“还没定”的词，旧做法继续有效。",
                f"章程一共定义了 {len(terms)} 个词，其中 {sum(bool(v.blocks[i].open) for i in terms)} 个还有没回答的问题。",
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
                )
                + _read(
                    "每行一条规则，最后一列是它出自哪些决定。",
                    f"这一类有 {len(ids)} 条规则，其中 {sum(bool(v.blocks[i].open) for i in ids)} 条有没回答的问题，"
                    f"{sum('no check' in v.blocks[i].check.lower() for i in ids)} 条没有程序检查（原则 10 说要紧的事要有）。",
                ),
            )
        )
    return "".join(out)


def _reporting_line(line: str) -> str:
    """One *Why:* or *Case:* line of a principle, as written."""
    label = (
        "为什么"
        if line.startswith("*Why:*")
        else "案例"
        if line.startswith("*Case:*")
        else ""
    )
    text = re.sub(r"^\*[A-Za-z]+:\* ?", "", line)
    return f'<p><span class="mute">{label}</span>　{esc(text)}</p>'


def _reporting_charter(v: state.View, links: Links) -> str:
    """The reporting charter, as written: English, marked as a draft while it is one."""
    if not v.reporting:
        return '<p class="warn">汇报章程还没有合并进主分支。合并之后，这里会显示它，并标明草稿。</p>'
    draft = v.reporting_status.lower().startswith("draft")
    status = "草稿，还没有生效" if draft else esc(_status_zh(v.reporting_status))
    out = [
        f'<p><span class="tag rec">{status}</span> '
        f'<span class="mute small">目前只有英文原文，没有翻译。{a(links.repo(state.charter.REPORTING), "REPORTING.md")}</span></p>'
    ]
    for i in [k for k in v.reporting if re.fullmatch(r"R\d+", k)]:
        lines = v.reporting[i].text.splitlines()
        title = re.sub(r"^\*\*|\*\*$", "", lines[0])
        rest = "".join(_reporting_line(x) for x in lines[1:])
        out.append(f'<div class="rule"><b>{esc(title)}</b>{rest}</div>')
    groups: Dict[str, List[str]] = {}
    for i in v.reporting:
        if not re.fullmatch(r"R\d+", i):
            groups.setdefault(i.rsplit("-", 1)[0], []).append(i)
    for g, ids in groups.items():
        title = state.charter.REPORTING_STAGE_ZH.get(g, g)
        out.append(
            _fold(
                f"rp-{g}",
                f"{esc(title)}（{len(ids)} 条）",
                _table(
                    ["编号", "规则（原文）", "出自"],
                    [
                        [
                            i,
                            esc(v.reporting[i].body),
                            esc(v.reporting[i].source or "—")
                            + (
                                f'<br><span class="warn">还没定：{esc("、".join(v.reporting[i].open))}</span>'
                                if v.reporting[i].open
                                else ""
                            ),
                        ]
                        for i in ids
                    ],
                )
                + _read(
                    "每行一条汇报规则，最后一列是它出自哪些决定。",
                    f"这一类有 {len(ids)} 条规则，" + ("整份章程还是草稿，随时会改。" if draft else "已经生效。"),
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
    problems = sum(bool(x.problem) for x in v.sources)
    out += _table(["来源", "新旧", "读到的版本"], rows) + _read(
        "“实时”是每次打开都重新读；“上次抓取为止”是以本机最近一次从 GitHub 抓取的为准；红色小字是读取时遇到的问题。",
        f"共 {len(v.sources)} 个来源，{problems} 个读取时有问题" + ("，见红字。" if problems else "。"),
    )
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
