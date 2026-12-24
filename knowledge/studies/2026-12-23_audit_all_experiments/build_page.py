"""The Chinese page of the check of every experiment (G280, owner's request of 2026-12-23).

    python knowledge/studies/2026-12-23_audit_all_experiments/build_page.py            # write the page
    python knowledge/studies/2026-12-23_audit_all_experiments/build_page.py --refresh DIR   # read the audit results again

Inputs: ``audit.json`` (counts and the level of each finding), ``findings_zh.yaml`` (one Chinese line each), ``fixes.yaml``
(the state of each correction, by its first words), ``alpha_research/research/lessons.yaml`` and the card names. Every count
on the page is computed here; a sentence that would no longer hold stops the build. ``audit.json`` carries no numbers of
the findings: the raw results hold values derived from exchange files and stay outside the repo.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import yaml

from knowledge.shared import lessons as L

HERE = Path(__file__).resolve().parent
NAME = "2026-12-23_全部实验_复核.html"
#: the ten results, in order, and what each one covered
GROUPS = (
    "最早的宏观和跨资产卡",
    "最早的股票和因子卡",
    "动量",
    "对冲和波动率",
    "事件和期权",
    "持有收益和期货",
    "底仓和策略池",
    "较新的卡",
    "共用程序和机器学习",
    "信用债和国债",
)
LEVELS = {
    "flips": "一条理由被推翻",
    "number": "数字要改",
    "method": "比法或依据要改",
    "text": "文字要改",
}
WAITING = "正在改"
#: the first words of a line in fixes.yaml; the page counts the findings by them
STATES = ("已改", "要请示", "不用改", "还没改")
#: an owner decision that is not about the screen rules: the equal-weight baseline of a formal review
BASELINE = ("A07-8",)
KEYS = {"cards", "place", "lesson", "zh", "decide"}


def refresh(audit: Path, page_check: Path) -> None:
    """audit.json from the ten results and the page check: counts, levels, no free text."""
    groups, findings = [], {}
    for i, name in enumerate(GROUPS, 1):
        d = json.loads((audit / f"all_{i:02d}.json").read_text())
        groups.append(
            {"name": name, "checked": int(d["items_checked"])}
            | {"recomputed": int(d["items_recomputed"])}
        )
        for j, f in enumerate(d["findings"], 1):
            findings[f"A{i:02d}-{j}"] = {
                "level": f["level"],
                "exchange": bool(f["vendor"]),
            }
    pages = len(json.loads(page_check.read_text())["confirmed"])
    out = {"groups": groups, "findings": findings, "home_page_points": pages}
    (HERE / "audit.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    )


def load() -> tuple[dict, dict, dict, dict]:
    audit = json.loads((HERE / "audit.json").read_text())
    zh = yaml.safe_load((HERE / "findings_zh.yaml").read_text())
    fixes = yaml.safe_load((HERE / "fixes.yaml").read_text()) or {}
    data = L.load()
    return audit, zh, fixes, data


def problems(audit: dict, zh: dict, fixes: dict, data: dict) -> list[str]:
    ids, kinds = set(audit["findings"]), {m["id"] for m in data["mistakes"]}
    names = L.card_names()
    out = [f"{i}: no Chinese line" for i in sorted(ids - set(zh))]
    out += [f"{i}: not a finding" for i in sorted((set(zh) | set(fixes)) - ids)]
    out += [f"lessons.yaml: {p}" for p in L.problems(data)]
    for i, f in zh.items():
        out += [f"{i}: unknown key {k}" for k in sorted(set(f) - KEYS)]
        out += [f"{i}: no card {c}" for c in f["cards"] if c not in names]
        if not f["cards"] and not f.get("place"):
            out.append(f"{i}: neither a card nor a place")
        if f["lesson"] not in kinds:
            out.append(f"{i}: no lesson {f['lesson']}")
        if len(f["zh"]) > 110:
            out.append(f"{i}: {len(f['zh'])} characters, at most 110")
    out += [
        f"{i}: starts with none of {', '.join(STATES)}"
        for i, text in fixes.items()
        if not text.startswith(tuple(f"{s}：" for s in STATES))
    ]
    for i, text in [(i, f["zh"]) for i, f in zh.items()] + list(fixes.items()):
        out += [f"{i}: holds {n}" for n, rx in L.REFUSED.items() if rx.search(text)]
    return out


def need(holds: bool, words: str) -> None:
    if not holds:
        raise SystemExit(f"a sentence on the page no longer holds: {words}")


def state(i: str, f: dict, fixes: dict) -> str:
    if i in fixes:
        return L.esc(fixes[i])
    return "要请示" if f.get("decide") else WAITING


def answer(audit: dict, zh: dict, fixes: dict, data: dict) -> str:
    found = audit["findings"]
    checked = sum(g["checked"] for g in audit["groups"])
    again = sum(g["recomputed"] for g in audit["groups"])
    level = Counter(f["level"] for f in found.values())
    kinds = Counter(f["lesson"] for f in zh.values())
    title = {m["id"]: m["zh_title"] for m in data["mistakes"]}
    flips = [i for i, f in found.items() if f["level"] == "flips"]
    need(
        len(flips) == 1 and zh[flips[0]]["cards"] == ["IDEA-111"], "one reason refuted"
    )
    top = kinds.most_common(2)
    need(
        [k for k, _ in top] == ["E-19", "E-14"],
        "the two most common kinds (also lessons.yaml, E-14 and E-19)",
    )
    guards = Counter(m["covers"] if m["guard"] else "none" for m in data["mistakes"])
    covered = (
        "每一种现在都有检查，但都只防住一部分，"
        if guards["part"] == len(data["mistakes"])
        else f"{guards['all']} 种已经有检查拦着，{guards['part']} 种只防住一部分，{guards['none']} 种还没有检查，"
    )
    now = Counter(fixes[i].split("：")[0] if i in fixes else WAITING for i in found)
    base = sum(1 for i in BASELINE if fixes.get(i, "").startswith("要请示"))
    done = [f"已改 {now['已改']} 处。"]
    if now["要请示"]:
        done.append(
            f"{now['要请示']} 处要你同意才能改：{now['要请示'] - base} 处写在筛选规则里，建议合成一套新规则，一次改完"
            + (f"；{base} 处是总评审里等权基准的算法。" if base else "。")
        )
    if now["还没改"]:
        done.append(f"还没改 {now['还没改']} 处，第五部分写了原因。")
    done += [f"{k} {now[k]} 处。" for k in ("不用改", WAITING) if now[k]]
    share = sum(n for _, n in top)
    return (
        '<div class="box"><ol>'
        f"<li><b>没有一张卡的“达标”或“不达标”因此改变。</b>一共查了 {checked} 项：做过的卡、各项研究，还有共用的计算程序。"
        f"其中 {again} 项从存下的文件重新算了一遍，其余 {checked - again} 项没有重算，只和存下的记录对了一遍。</li>"
        f"<li><b>找到 {len(found)} 处要改的地方。</b>{level['number']} 处是数字，{level['method']} 处是比法或依据，"
        f"{level['text']} 处是文字，还有 {level['flips']} 处推翻了一条理由：{L.card_link('IDEA-111')} 说“恐慌时国债不是避风港”，"
        "用的是第二天的数据，按当天看正好相反。那张卡的状态不变，但减仓以后退到哪里，要重新定。</li>"
        f"<li><b>最常见的是两种，合起来 {share} 处，快到四成。</b>一种是“{title['E-19']}”（{kinds['E-19']} 处），"
        f"一种是“{title['E-14']}”（{kinds['E-14']} 处）。算错本身不多，多的是改了没改全，还有规矩变了旧结论没跟着重读。</li>"
        f"<li><b>错误归成 {len(data['mistakes'])} 种。</b>{covered}表里逐条写明。</li>"
        f"<li><b>改到哪里了：</b>{''.join(done)}旧的运行记录一律不动，只在旁边加说明。</li>"
        "</ol></div>"
        + (need(0.355 <= share / len(found) < 0.4, "nearly four in ten") or "")
    )


def again(audit: dict, fixes: dict) -> str:
    """What the second check of 2026-12-24 found of the first corrections (prevention.json)."""
    said = json.loads((HERE / "prevention.json").read_text(encoding="utf-8"))
    how, places = Counter(said["recheck"].values()), said["places"]
    need(
        set(said["recheck"]) == set(audit["findings"]),
        "the second check read every finding",
    )
    need(
        how["partly"] == sum("复查时只改了一部分" in t for t in fixes.values()),
        "the partly corrected findings are marked",
    )
    return (
        f"<p><b>12 月 24 日又查了一遍第一次的改法。</b>{len(audit['findings'])} 处里，当时改全了的 {how['fully']} 处，"
        f"只改了一部分的 {how['partly']} 处（当天补齐，清单最后一栏标了出来），要请示的 {how['owner']} 处。"
        f"连漏掉的在内一共列出 {places['listed']} 个地方：当天改了 {places['done']} 个，{places['owner']} 个等新的检验规则写好再改（你定的），"
        f"{places['listed'] - places['done'] - places['owner']} 个有意保留（一处是计算方法本身，一处是决定不再检验的卡）。"
        "怎么让同样的错以后进不来，写在<a href='2026-12-24_全部实验_防错方案.html'>防错方案</a>。</p>"
    )


def bars(zh: dict, data: dict) -> str:
    kinds = Counter(f["lesson"] for f in zh.values())
    order = sorted(data["mistakes"], key=lambda m: -kinds[m["id"]])
    top = kinds[order[0]["id"]]
    rows = "".join(
        f'<a class="b" href="#{m["id"]}"><span class="bn">{L.esc(m["zh_title"])}</span>'
        f'<span class="bt"><i class="g-{m["covers"] if m["guard"] else "none"}" style="width:{100 * kinds[m["id"]] / top:.0f}%"></i></span>'
        f"<span class='bc'>{kinds[m['id']]}</span></a>"
        for m in order
    )
    key = "".join(
        f'<span><i class="g-{k}"></i>{v}</span>'
        for k, v in (*L.COVERS.items(), ("none", L.NO_GUARD))
    )
    return (
        '<p class="t">图 1　这次复核里，每种错误找到几处</p>'
        f'<p class="key">{key}</p><div class="bars">{rows}</div>'
        "<p class='note'><b>怎么看：</b>横条越长，这种错误越多；颜色说明现在有没有检查。点一行，跳到下面的说明。</p>"
        f"<p class='note'><b>说明什么：</b>长条里没有一条是“有检查”的颜色：每一种现在都有检查，但都只认得一部分写法，"
        "各自看不见什么，写在<a href='2026-12-24_全部实验_防错方案.html'>防错方案</a>里。</p>"
    )


def full_list(audit: dict, zh: dict, fixes: dict) -> str:
    names, out = L.card_names(), []
    for n, g in enumerate(audit["groups"], 1):
        ids = [i for i in audit["findings"] if i.startswith(f"A{n:02d}-")]
        rows = []
        for i in ids:
            f = zh[i]
            who = [f"{L.card_link(c)} {L.esc(names[c])}" for c in f["cards"]]
            if f.get("place"):
                who.append(L.esc(f["place"]))
            rows.append(
                f'<tr id="{i}"><td class="who">{"<br>".join(who)}</td><td data-h="问题">{L.esc(f["zh"])}</td>'
                f'<td data-h="属于哪一类">{LEVELS[audit["findings"][i]["level"]]}</td>'
                f'<td data-h="改了吗">{state(i, f, fixes)}</td></tr>'
            )
        out.append(
            f'<details><summary>{L.esc(g["name"])}：查了 {g["checked"]} 项，{len(ids)} 处</summary><div class="wide">'
            '<table class="stack"><thead><tr><th style="width:22%">哪张卡或哪里</th><th style="width:36%">问题</th>'
            '<th style="width:11%">属于哪一类</th><th style="width:31%">改了吗</th></tr></thead>'
            f"<tbody>{''.join(rows)}</tbody></table></div></details>"
        )
    return "".join(out)


CSS = """
.key{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:14px;color:#4b5764} .key i{display:inline-block;width:14px;height:12px;margin-right:6px;vertical-align:-1px}
.b{display:grid;grid-template-columns:17em minmax(0,1fr) 2em;gap:12px;align-items:center;padding:3px 0;font-size:14.5px;line-height:1.5;text-decoration:none;color:inherit}
.b:hover .bn{text-decoration:underline} .bt i{display:block;height:15px} .bc{text-align:right;font-variant-numeric:tabular-nums}
.bars i.g-all,.key i.g-all{background:#4f9468} .bars i.g-part,.key i.g-part{background:#cf9a2b} .bars i.g-none,.key i.g-none{background:#b9503c}
details{border-bottom:1px solid #d5dce3} summary{cursor:pointer;padding:12px 0;font-weight:650} summary:focus-visible{outline:3px solid #1553a8}
@media(max-width:700px){.b{grid-template-columns:minmax(0,1fr) 5.5em 1.6em;gap:8px;padding:5px 0} .who{font-size:14px}}
"""


def build() -> str:
    audit, zh, fixes, data = load()
    bad = problems(audit, zh, fixes, data)
    if bad:
        raise SystemExit("\n".join(bad))
    kinds = Counter(f["lesson"] for f in zh.values())
    need(
        all(m["guard"] and m["covers"] == "part" for m in data["mistakes"]),
        "every kind has a check that stops part of it",
    )
    body = (
        "<h1>全部实验复核：犯过的错误，学到的东西</h1>"
        "<p class='note'>2026-12-23 做。只重算已经存下的结果，没有做新的正式检验，也没有看 2025 年 9 月以后的数据。"
        "这一页是记录：以后再犯同一种错误，就更新这里的那一条。</p>"
        f"<h2>一、查了什么，结果怎样</h2>{answer(audit, zh, fixes, data)}{again(audit, fixes)}"
        f"<p>同一天还把研究主页从头到尾读了一遍，确认 {audit['home_page_points']} 处用词或画法要改，不算在上面。</p>"
        f"<h2>二、犯过的错误</h2>{bars(zh, data)}{L.mistakes_html(data, kinds)}"
        "<h2>三、学到的（市场）</h2><p>每一条都回到原来的卡片核对过。它们说的是过去发生了什么，不是预测，也不是可以直接做的策略。</p>"
        f"{L.markets_html(data)}<h2>四、以后怎么做</h2>{L.work_html(data)}"
        f"<h2>五、全部 {len(zh)} 处，按主题</h2><p>点开看每一处。卡片编号可以点，会打开那张卡的主页。</p>{full_list(audit, zh, fixes)}"
        "<h2>六、这次复核没有做到的</h2><ul>"
        "<li>“恐慌当天”晚一天的错，12 月 23 日只在 IDEA-111 查实。12 月 24 日给用到恐慌标记的研究补写了用的是哪一天；"
        "里面说当天的句子，没有都按当天重算过。</li>"
        "<li>有几个数没有重建，例如一部分模拟、两本旧组合和 2010 年以前的原油复制。它们不改变上面的结论，但也不能说已经核对过。</li>"
        "<li>复核中有两次多印了一个事先没有登记的分段（IDEA-066 和 IDEA-104）。都没有拿来下结论，这里记下来，以后不能当成新的证据。</li>"
        "<li>有几张卡用到交易所的数据，数字不能公开，这里只用文字说。完整数字在这台电脑的复核记录里。</li>"
        "<li>复核由程序和多个独立的检查员完成，每处都要附上依据才算数，但它只能找到有人去问的问题。</li>"
        "<li>有几处只改了说法，没有改算法，例如下行波动比率怎么扣利息。已经存下的旧评审报告也没有重印。</li></ul>"
    )
    return L.document("全部实验复核：犯过的错误，学到的东西", body, CSS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--refresh",
        type=Path,
        metavar="DIR",
        help="the folder with audit/all_01..10.json and page/result.json",
    )
    args = ap.parse_args()
    if args.refresh:
        refresh(args.refresh / "audit", args.refresh / "page" / "result.json")
    text = build()
    (HERE / NAME).write_text(text, encoding="utf-8")
    print(HERE / NAME, len(text) // 1024, "KB")


if __name__ == "__main__":
    main()
