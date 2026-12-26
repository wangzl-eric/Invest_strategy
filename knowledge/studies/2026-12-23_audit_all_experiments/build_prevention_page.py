"""The owner's page 防错方案 (G291, owner's request of 2026-12-24): how the mistakes of the review are stopped.

    python knowledge/studies/2026-12-23_audit_all_experiments/build_prevention_page.py
    python knowledge/studies/2026-12-23_audit_all_experiments/build_prevention_page.py --refresh DIR

Inputs: ``audit.json``, ``findings_zh.yaml``, ``fixes.yaml``, ``prevention.json`` and
``alpha_research/research/lessons.yaml``. Every count on the page is computed from them; no count is typed.

``--refresh DIR`` writes ``prevention.json`` again from the second check of 2026-12-24 (``checkers.json``,
``places_checkers.json``), the attack on the checks (``attack.json``), the known lists of the checks, the study folders
and the research tracker entry, and marks the findings the second check found only partly corrected in ``fixes.yaml``.
It holds counts and verdicts only: the texts of the checkers hold exchange-derived values and stay outside the repo.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import yaml

from knowledge.shared import lessons as L

HERE = Path(__file__).resolve().parent
NAME = "2026-12-24_全部实验_防错方案.html"
AUDIT_PAGE = "2026-12-23_全部实验_复核.html"
STATE = "prevention.json"
#: the main the second check read; a place counted as corrected lies in a file changed since
BASE = "b25a4048"
TRACKER = "alpha_research/research/tracker/2026-12-24_G291_rf-team-g291-repairs.md"
#: appended to the line of fixes.yaml of a finding the second check found only partly corrected
PARTLY = "（12 月 24 日复查时只改了一部分，当天补齐）"
#: the three documents whose one sentence waits for the owner
RULE_DOCS = {
    "alpha_research/research/RESEARCH_PHILOSOPHY.md": "研究理念里的一句",
    "knowledge/brain/VERDICTS.md": "结论登记里的一句",
    "docs/guides/strategy_pool_workflow.md": "策略入池操作指南里的一句",
}
#: the findings that are holes in the test rules themselves -> the rule, one line each
RULES = (
    (("A02-1", "A03-2"), "现金利息只扣了约七成，只做多的账每年显得好一点。"),
    (("A09-1",), "给一个老做法加个开关就能达标，不用证明开关有用。"),
    (("A09-3",), "开关关掉以后，账上还留着约两成多的旧仓位。"),
    (("A09-4",), "一个想法在探索里多看几眼，后面检验的门槛反而变松。"),
    (("A07-8",), "总评审的等权对照，给还没上市的基金也留了空仓位，对照被压低。"),
)
#: the direction of each change, as the owner took it on 2026-12-24 (DX195); the numbers come with the new set itself
MEANS = "改的方向：利息扣足；加开关要证明开关本身有用；开关关掉就真的清仓；多看几眼不能让门槛变松；没上市的基金不占仓位。"
#: the research charter and its Chinese lines; the page is built only while the three new sentences, or the later
#: wording in LATER, stand there
CHARTER = "alpha_research/research/methodology_zh.yaml"
#: the three sentences of the charter since 2026-12-24 (owner decision DX195) and what stood there before
CHANGED = (
    (
        "P10",
        "每个数字、每条规则只有一个出处；它一变，靠它的地方当天全部改掉或重读；要紧的事要有程序检查。",
        "每个数字、每条规则只有一个出处；要紧的事要有程序检查。",
    ),
    (
        "P6",
        "看一个结果比最简单的做法多了什么：两边调到同样波动，都扣掉现金利息，写明各有多少股市风险，收益、回撤、尾部一起看。",
        "看一个结果比同样风险下最简单的做法多了什么，收益、回撤、尾部一起看。",
    ),
    (
        "P5",
        "证据是市场里真实发生过的事：做决定按能知道的那天算，描述当天按发生的那天算；而且想法若是错的，它要有可能给出相反的结果。",
        "证据是市场里真实发生过的事，并且按当天能知道的样子算。",
    ),
)
#: a sentence of CHANGED that was changed again after the page was written -> what the charter says now. The page tells
#: what the owner decided on 2026-12-24 and stays as it is; the builder still stops when the charter says a third thing
LATER = {
    "P10": "每个数字都能用脚本从头重算，每条规则只有一个出处；它一变，靠它的地方当天全部改掉或重读；"
    "要紧的计算和规则由程序检查，算错过的地方要留下自动测试。",  # 2026-12-27, G303
}
#: what stands in a guard list -> the step at which it stops the mistake
BEFORE, COMMIT, ONLINE = "检验之前", "存进仓库时", "上线之前"
STEPS = {
    "python -m alpha_research.signals precheck": BEFORE,
    "python -m knowledge.shared.eda check": BEFORE,
    "knowledge/shared/eda/blank_rows.py": BEFORE,
    "python -m knowledge.shared.study_registry check": COMMIT,
    "knowledge/studies/SIGNOFF_LIMITS.yaml": COMMIT,
    "knowledge/studies/RESERVATIONS.yaml": COMMIT,
    "python -m knowledge.shared.book_chart check": COMMIT,
    "python -m alpha_research.research_pack home check --reports": COMMIT,
    "alpha_research/research_pack/home/page.py": COMMIT,
    "alpha_research/research/page_kinds.yaml": COMMIT,
    "python -m knowledge.shared.guards check": ONLINE,
    "python -m knowledge.shared.guards read": ONLINE,
    "tests/unit/test_signals_truncation.py": ONLINE,
    "tests/unit/test_pit.py": ONLINE,
    "tests/unit/test_eda_look_lag.py": ONLINE,
    "tests/unit/test_g242_corrections.py": ONLINE,
    # these record or review; they stop nothing by themselves
    "python -m alpha_research.signals ledger-late": None,
    "python -m alpha_research.audit": None,
}
WHO = {
    "by_machine": "程序",
    "second_reader": "第二个人。程序只查有没有读过",
    "by_machine + second_reader": "程序，加第二个人",
}


#: kinds whose recorded example sets two books' returns side by side; this page compares nothing, so it says
#: the same example without the returns
PLAIN = {
    "E-08": "底仓加了趋势开关，大跌时看着少亏很多；其实开关同时把风险砍掉一大半，差别大部分来自这里。",
    "E-11": "慢熊减仓那张卡，拿掉 2007 到 2009 年这一段，结论就反过来了。",
    "E-15": "价差择时那张卡，把“电脑编出来的模拟市场里一次也没达标”写成关闭的理由。模拟市场只会显示造进去的东西。",
}


def fixes() -> dict:
    return yaml.safe_load((HERE / "fixes.yaml").read_text(encoding="utf-8"))


def _place_path(path: str) -> str:
    return path.split("/audit2/wt/")[-1].split("/audit2/repairs/")[-1].split(" (")[0]


def refresh(folder: Path) -> None:
    checks = json.loads((folder / "checkers.json").read_text())
    places = json.loads((folder / "places_checkers.json").read_text())
    attack = json.loads((folder / "attack.json").read_text())
    said = {
        "fully": "fully",
        "partly": "partly",
        "needs the owner": "owner",
    }
    recheck = {f["id"]: said[f["repaired"]] for c in checks for f in c["findings"]}
    changed = subprocess.run(
        ["git", "diff", "-z", "--name-only", BASE],
        cwd=L.ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    count: Counter = Counter()
    documents, unproven = [], []
    for x in places:
        path = _place_path(x["path"])
        count["listed"] += 1
        count["missed" if x["src"] == "missed" else "from_findings"] += 1
        if x["owner"] == "needs the owner":
            count["owner"] += 1
            documents += [path] if path in RULE_DOCS else []
        elif path == "alpha_research/signals/evaluate.py":
            count["code_kept"] += 1  # how a book is measured: a definition
        elif path == L.CARDS and x["item"] == "IDEA-066" and "status" in x["now"]:
            count["lead_kept"] += 1  # the lead: stopped, not refuted
        else:
            count["done"] += 1
            if not any(c == path or c.startswith(path + "/") for c in changed):
                if (L.ROOT / path).is_file():
                    unproven.append(path)
    if unproven:
        raise SystemExit("counted as corrected, file unchanged: " + str(unproven))
    entry = (L.ROOT / TRACKER).read_text(encoding="utf-8")
    first = re.search(r"let one through at\s+first \(E-([\d, ]+)\)", entry)
    leaked = {f"E-{n.strip().zfill(2)}" for n in first[1].split(",")}
    tried = {}
    for row in attack:
        tried[row["kind"]] = {
            "original": bool(row["original_stopped"]),
            "variation": bool(row["variation_stopped"]),
            "who": row["by_machine_or_second_reader"],
            "let_through_first": row["kind"] in leaked,
        }
    known = [
        why
        for f in sorted((L.ROOT / "knowledge/shared/guards/known").glob("*.yaml"))
        for rows in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).values()
        for why in (rows or {}).values()
    ]
    lined = subprocess.run(
        ["git", "grep", "-z", "-l", "Line added 2026-12-24", "--", L.STUDIES],
        cwd=L.ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    out = {
        "as_of": "2026-12-24",
        "recheck": dict(sorted(recheck.items())),
        "places": dict(sorted(count.items())),
        "documents": sorted(documents),
        "attack": dict(sorted(tried.items())),
        "known": {
            "total": len(known),
            "unread_older_pages": sum("second reader" in w for w in known),
        },
        "which_day_studies": len({p.split("/")[2] for p in lined if p}),
    }
    (HERE / STATE).write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    mark_partly(recheck)


def mark_partly(recheck: dict) -> None:
    """The line of fixes.yaml of every partly corrected finding says so."""
    path = HERE / "fixes.yaml"
    lines = path.read_text(encoding="utf-8").split("\n")
    for n, line in enumerate(lines):
        m = re.match(r"(A\d\d-\d+): '(.*)'$", line)
        if m and recheck.get(m[1]) == "partly" and PARTLY not in m[2]:
            lines[n] = f"{m[1]}: '{m[2]}{PARTLY}'"
    path.write_text("\n".join(lines), encoding="utf-8")


def load() -> tuple[dict, dict, dict, dict, dict]:
    audit = json.loads((HERE / "audit.json").read_text())
    zh = yaml.safe_load((HERE / "findings_zh.yaml").read_text(encoding="utf-8"))
    state = json.loads((HERE / STATE).read_text(encoding="utf-8"))
    return audit, zh, fixes(), state, L.load()


def need(holds: bool, words: str) -> None:
    if not holds:
        raise SystemExit(f"a sentence on the page no longer holds: {words}")


def numbers(audit, zh, done, state, data) -> dict:
    """Every count of the page, each from a file; a disagreement between two files stops the build."""
    ids = set(audit["findings"])
    again = Counter(state["recheck"].values())
    waiting = {i for i in ids if done[i].startswith("要请示：")}
    partly = {i for i in ids if PARTLY in done[i]}
    need(set(state["recheck"]) == ids, "the second check read every finding")
    need(
        waiting == {i for i, v in state["recheck"].items() if v == "owner"},
        "what waits for the owner",
    )
    need(
        partly == {i for i, v in state["recheck"].items() if v == "partly"},
        "the partly corrected findings are marked in fixes.yaml",
    )
    need(
        sum(done[i].startswith("已改：") for i in ids) == len(ids) - len(waiting),
        "every finding is corrected or waits for the owner",
    )
    need(
        waiting == {i for group, _ in RULES for i in group},
        "each waiting finding belongs to one of the rules listed",
    )
    kinds = [m["id"] for m in data["mistakes"]]
    need(set(state["attack"]) == set(kinds), "every kind was attacked")
    need(
        all(a["original"] and a["variation"] for a in state["attack"].values()),
        "every original and variation was stopped",
    )
    p = state["places"]
    need(
        p["listed"]
        == sum(p.get(k, 0) for k in ("done", "owner", "code_kept", "lead_kept")),
        "the places add up",
    )
    need(sorted(state["documents"]) == sorted(RULE_DOCS), "three rule documents")
    by_kind = Counter(f["lesson"] for f in zh.values())
    top = by_kind.most_common(2)
    need([k for k, _ in top] == ["E-19", "E-14"], "the two most common kinds")
    tried = state["attack"].values()
    return {
        "found": len(ids),
        "checked": sum(g["checked"] for g in audit["groups"]),
        "fully": again["fully"],
        "partly": again["partly"],
        "waiting": len(waiting),
        "corrected": len(ids) - len(waiting),
        "top": sum(n for _, n in top),
        "kinds": len(kinds),
        "leaked": sum(a["let_through_first"] for a in tried),
        "reader_only": sum(a["who"] == "second_reader" for a in tried),
    }


def conclusion(n: dict, data: dict) -> str:
    title = {m["id"]: m["zh_title"] for m in data["mistakes"]}
    return (
        '<div class="box"><ol>'
        f"<li><b>错在哪：</b>复查 {n['checked']} 项，找到 {n['found']} 处毛病，最多的是“{title['E-19']}”和"
        f"“{title['E-14']}”（合起来 {n['top']} 处），没有一张卡的达标或不达标因此改变。</li>"
        f"<li><b>现在改到哪：</b>{n['corrected']} 处已改（其中 {n['partly']} 处第一次只改了一部分，12 月 24 日补齐），"
        f"{n['waiting']} 处是检验规则本身的问题：你 12 月 24 日定了改，新规则还在写，没上线。</li>"
        f"<li><b>以后：</b>{n['kinds']} 种错每种都有检查，原来的错和换了样子的错放回去都拦住了"
        f"（{n['leaked']} 种第一次漏过，补好才拦住）；但检查只认得见过的写法，全新的错法拦不住，"
        f"“话说得对不对”这类 {n['reader_only']} 种只能靠第二个人，所以不能保证永远不再错。</li>"
        "</ol></div>"
    )


def steps(entry: dict) -> list[str]:
    unknown = [g for g in entry["guard"] if g not in STEPS]
    need(not unknown, f"every guard has a step: {unknown}")
    used = {STEPS[g] for g in entry["guard"]}
    return [s for s in (BEFORE, COMMIT, ONLINE) if s in used]


def tried_words(a: dict) -> str:
    out = "原来的错：拦住。换个样子：拦住。"
    if a["let_through_first"]:
        out += "第一次试漏过，补好后才拦住。"
    if a["who"] == "second_reader":
        out += "拦下的原因是“没人读过”，不是程序看出了错。"
    return out


def table(state: dict, data: dict) -> str:
    head = ("犯过什么", "以后谁拦", "拦在哪一步", "试过没有", "还看不见什么")
    widths = ("36%", "12%", "12%", "18%", "22%")
    out = []
    for key, name in data["groups"].items():
        rows = []
        for e in (m for m in data["mistakes"] if m["group"] == key):
            a = state["attack"][e["id"]]
            cells = (
                WHO[a["who"]],
                "、".join(steps(e)),
                tried_words(a),
                L.esc(e["zh_blind"]),
            )
            rows.append(
                f'<tr id="{e["id"]}"><td><span class="t">{L.esc(e["zh_title"])}</span><br>{L.esc(PLAIN.get(e["id"], e["zh_what"]))}'
                f'<span class="ex">拦住的是什么：{L.esc(e["zh_guard"])}</span></td>'
                + "".join(f'<td data-h="{h}">{c}</td>' for h, c in zip(head[1:], cells))
                + "</tr>"
            )
        ths = "".join(f'<th style="width:{w}">{h}</th>' for h, w in zip(head, widths))
        out.append(
            f'<h3>{L.esc(name)}</h3><div class="wide"><table class="stack"><thead><tr>{ths}</tr></thead>'
            f"<tbody>{''.join(rows)}</tbody></table></div>"
        )
    return "".join(out)


HOW = (
    "<ol>"
    "<li><b>检验之前。</b>研究计划要先存好再看数据，程序查先后。要读哪些数据、哪些年份先写明。"
    "一个没写这份检验的人按清单看一遍，有问题就不让跑。</li>"
    "<li><b>写页面时。</b>夏普写清扣没扣现金利息；两本账比高低，调到同样波动并写明对手；带开关的写明关掉时手里还拿着什么；"
    "用到公布得晚的数，写清是发生那天还是公布那天。</li>"
    "<li><b>上线之前。</b>一个没写这页的人读一遍，回答五个问题：对手公不公平、哪个数不管行情怎样都会这样、"
    "去掉最好一段还剩多少、什么是看了结果才挑的、哪句话是解释而不是量出来的。"
    "然后自动测试把全部检查跑一遍，有一处不过就不合并。</li>"
    "</ol>"
)


def decided_html(n: dict, state: dict) -> str:
    rules = "".join(f"<li>{L.esc(text)}</li>" for _, text in RULES)
    docs = "".join(
        f"<li>{L.esc(RULE_DOCS[d])}：引的等权对照数是按现在的算法得到的，跟第五条一起改。</li>"
        for d in state["documents"]
    )
    other = state["places"]["owner"] - len(state["documents"])
    now = yaml.safe_load((L.ROOT / CHARTER).read_text(encoding="utf-8"))["entries"]
    for key, new, _ in CHANGED:
        if now[key]["text"] != LATER.get(key, new):
            raise SystemExit(
                f"{CHARTER}: {key} does not say what this page says it does"
            )
    charter = "".join(
        f"<li>{key}：<b>{L.esc(new)}</b><span class='ex'>原来写的是：{L.esc(old)}</span></li>"
        for key, new, old in CHANGED
    )
    return (
        "<p>两样东西，你 12 月 24 日都定了“按建议改”。改了只管以后的研究，过去的结论不动。</p>"
        f"<p><b>研究章程里的 {len(CHANGED)} 句话，已经换成：</b></p><ul>{charter}</ul>"
        f"<p><b>{len(RULES)} 条检验规则（对应 {n['waiting']} 处毛病），还没换。</b>要合成一套新规则，一次换完；"
        "条文写好先给你看，你点头才上线，在那之前照旧规则检验。要补的是：</p>"
        f"<ol>{rules}</ol>"
        f"<p>{MEANS}</p>"
        f"<p>{len(state['documents'])} 份规则文件里的话：</p><ul>{docs}</ul>"
        f"<p>另外还有 {other} 个页面和程序里的地方，跟着第一到第三条一起改。</p>"
    )


def limits(n: dict, state: dict) -> str:
    known = state["known"]
    return (
        "<ul>"
        "<li><b>全新的错法还会出现。</b>出现以后四步：记进错误记录；写一个专门的检查和测试；把这个错原样和换个样子放回去，"
        f"确认拦得住；再改旧的地方，重做这一页。错误记录最多放 {L.COUNTS['mistakes'][1]} 类，现在是 {n['kinds']} 类，"
        "放满以后，新的错要并进最接近的一类，或者先把上限改大。</li>"
        "<li><b>检查认的是写法。</b>换一种说法可能漏过去，上表最后一列逐条写了。</li>"
        "<li><b>第二个人也会看错。</b>名字是手写的，程序信它；程序只能看出没读、没答、引的话不在页上。</li>"
        f"<li><b>旧的地方没有全部补查。</b>12 月 24 日有 {known['total']} 处记在“已知旧处”名单上，程序放行，名单只许变短。"
        f"其中 {known['unread_older_pages']} 处是旧页面还没有第二个人读过，不能当成读过。</li>"
        "<li><b>写的时候不会马上提醒。</b>多数检查在合并之前的测试里跑。第二个人读这一步，还没有写进研究流程的总说明，"
        "由主管补上。</li>"
        f"<li><b>“恐慌当天”的话没有逐句重算。</b>{state['which_day_studies']} 项研究补写了“用的是第二天才知道的那天”，"
        "里面说当天的句子，没有都按当天重算过。</li>"
        "<li><b>复查只能找到有人去问的问题。</b>两遍复查都过了的地方，不等于一定对。</li>"
        "</ul>"
    )


CSS = """
details{border-bottom:1px solid #d5dce3}
@media(max-width:700px){ li{margin:6px 0} }
"""


def build() -> str:
    audit, zh, done, state, data = load()
    bad = L.problems(data)
    if bad:
        raise SystemExit("\n".join(bad))
    n = numbers(audit, zh, done, state, data)
    body = (
        "<h1>全部实验：防错方案</h1>"
        f"<p class='note'>{state['as_of']} 写。回答一个问题：查出来的错改完了，怎么让同样的错以后进不来。"
        f"每一处毛病的清单在<a href='{AUDIT_PAGE}'>全部实验复核</a>。页里举例用到的夏普，"
        "扣没扣现金利息按各例原文。本页不比高低，因为页里的数只是当年犯错的例子。</p>"
        f"<h2>一、结论</h2>{conclusion(n, data)}"
        f"<h2>二、每一种错，以后谁拦、在哪拦</h2>"
        "<p class='note'><b>怎么看：</b>每行一种错。“试过没有”是把原来的错和换了样子的错放回一份草稿，看拦不拦；"
        "最后一列是明知道拦不住的情况。</p>"
        f"{table(state, data)}"
        f"<h2>三、一项新研究怎么走</h2>{HOW}"
        f"<h2>四、你定了要改的</h2>{decided_html(n, state)}"
        f"<h2>五、老实说的限制</h2>{limits(n, state)}"
    )
    return L.document("全部实验：防错方案", body, CSS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--refresh",
        type=Path,
        metavar="DIR",
        help="the folder with checkers.json, places_checkers.json and attack.json",
    )
    args = ap.parse_args()
    if args.refresh:
        refresh(args.refresh)
    text = build()
    (HERE / NAME).write_text(text, encoding="utf-8")
    print(HERE / NAME, len(text) // 1024, "KB")


if __name__ == "__main__":
    main()
