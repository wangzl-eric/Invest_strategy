"""Write the lineage as an Obsidian vault (G146): one note per model and per IDEAS card, plus an index.

The vault lives outside the repo (default ``~/PA Investment/研究谱系``) and is never committed. A folder is only
written when it is empty or was made by this exporter (it holds ``.lineage-vault``), so an existing vault of the
owner's is never touched. Each export rewrites the notes it made before and removes the ones whose model or card
is gone; colour groups for the graph (``.obsidian/graph.json``) are written once and then left to the owner.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

from alpha_research.lineage import ideas as ideas_mod
from alpha_research.lineage import studies as studies_mod
from alpha_research.lineage.registry import IDEAS, REGISTRY, ROOT, Model, children, load

DEFAULT_VAULT = Path.home() / "PA Investment" / "研究谱系"
MARKER = ".lineage-vault"
REPO_URL = "https://github.com/wangzl-eric/Invest_strategy"
MODEL_DIR, CARD_DIR, STUDY_DIR = "模型", "想法卡", "研究"
REPORT_NOTE = "报告索引.md"
INDEX_NOTE = "研究谱系 索引.md"
KIND_CN = {
    "book": "账本",
    "candidate": "候选账本",
    "rung": "配置梯子的一级",
    "module": "模块",
    "signal": "信号",
    "overlay": "叠加规则",
    "benchmark": "比较基准",
}
STATUS_CN = {
    "recorded": "已记录（正式回测）",
    "tested": "测过（探索或训练期）",
    "rejected": "否决",
    "benchmark": "基准",
    "superseded": "被取代",
    "running": "在跑",
    "not_run": "只有设计，没有跑过",
}
# Graph colours by tag (RGB as Obsidian stores it: one integer).
COLOURS = {
    "kind/book": 0x2F6FD0,
    "kind/candidate": 0x8E6BBF,
    "kind/rung": 0xE9A23B,
    "kind/module": 0x2A9D8F,
    "kind/signal": 0x6DBF6D,
    "kind/overlay": 0xC8553D,
    "kind/benchmark": 0x9AA5B1,
    "card": 0x5C5C5C,
    "study": 0xD4A017,
    "report": 0x7F7F7F,
}
STUDY_KIND_CN = {"study": "研究", "eda": "EDA", "literature": "文献综述"}
STUDY_STATUS_CN = {"active": "进行中", "complete": "完成", "archived": "归档"}
_BAD = re.compile(r'[*"\\/<>:|?#^\[\]]')


def note_name(text: str) -> str:
    """A file name Obsidian accepts: the characters it refuses become full-width or are dropped."""
    text = text.replace("/", "／").replace(":", "：").replace("|", "｜").replace("?", "？")
    return _BAD.sub("", text).strip()[:150]


def model_note(m: Model) -> str:
    return note_name(m.label)


def card_note(c: ideas_mod.Card) -> str:
    return note_name(f"{c.id} {c.slug.replace('-', ' ')}")


def _link(note: str, alias: Optional[str] = None) -> str:
    return f"[[{note}|{alias}]]" if alias and alias != note else f"[[{note}]]"


def _yaml_list(items: List[str]) -> str:
    return "[" + ", ".join(json.dumps(i, ensure_ascii=False) for i in items) + "]"


def render(
    models: List[Model],
    cards: Dict[str, ideas_mod.Card],
    studies: Optional[List[studies_mod.StudyInfo]] = None,
    pages: Optional[List[studies_mod.Page]] = None,
    digests: Optional[List[studies_mod.Digest]] = None,
) -> Dict[str, str]:
    """relative path -> note text."""
    studies = studies or []
    by_id = {m.id: m for m in models}
    kids = children(models)
    names = {m.id: model_note(m) for m in models}
    names.update({cid: card_note(c) for cid, c in cards.items()})
    names.update({s.id: note_name(s.id) for s in studies})
    study_of_path = {s.folder: s.id for s in studies}
    models_of_study: Dict[str, List[str]] = {}
    for m in models:
        for path in m.studies:
            if path.rstrip("/") in study_of_path:
                models_of_study.setdefault(study_of_path[path.rstrip("/")], []).append(
                    m.id
                )
    studies_of_card: Dict[str, List[str]] = {}
    for s in studies:
        for c in s.cards:
            studies_of_card.setdefault(c, []).append(s.id)
    models_of_card: Dict[str, List[str]] = {}
    for m in models:
        if m.card:
            models_of_card.setdefault(m.card, []).append(m.id)
    grew: Dict[
        str, List[str]
    ] = {}  # id -> cards that name it on their inspired-by line
    for cid, c in cards.items():
        for link in c.links:
            grew.setdefault(link, []).append(cid)
    out: Dict[str, str] = {}
    for m in models:
        parent = by_id.get(m.parent) if m.parent else None
        fm = [
            "---",
            f"id: {m.id}",
            f"name: {json.dumps(m.name, ensure_ascii=False)}",
            f"kind: {m.kind}",
            f"status: {m.status}",
            f"parent: {json.dumps(_link(names[parent.id]), ensure_ascii=False) if parent else 'null'}",
            f"children: {_yaml_list([_link(names[k]) for k in kids[m.id]])}",
            f"inspired_by: {_yaml_list([_link(names[m.card])] if m.card in names else [])}",
            f"first_seen: {m.first_seen}",
            "studies: "
            + _yaml_list(
                [
                    _link(names[study_of_path[p]])
                    for p in m.studies
                    if p.rstrip("/") in study_of_path
                ]
            ),
            f"tags: [model, kind/{m.kind}, status/{m.status}]",
            "---",
        ]
        body = [
            f"# {m.label}",
            "",
            f"**{KIND_CN[m.kind]} · {STATUS_CN[m.status]}** · 首次出现 {m.first_seen}",
            "",
            f"**和上一代的不同：** {m.change}",
            "",
            f"- 上一代：{_link(names[parent.id], parent.label) if parent else '无（这是一支的起点）'}",
            "- 下一代："
            + ("、".join(_link(names[k], by_id[k].label) for k in kids[m.id]) or "无"),
            f"- 想法卡：{_link(names[m.card], m.card) if m.card in names else (m.card or '无')}",
        ]
        if grew.get(m.id):
            body.append(
                "- 由它启发的想法卡：" + "、".join(_link(names[c], c) for c in grew[m.id])
            )
        for key, label in (
            ("strategy_id", "策略池 id"),
            ("runner", "运行函数"),
            ("run", "记录的运行"),
            ("curve", "保存的每日收益"),
        ):
            if key in m.extra:
                body.append(f"- {label}：`{m.extra[key]}`")
        if m.studies:
            ref = (
                f"tree/{m.extra['on_branch']}"
                if "on_branch" in m.extra
                else "tree/main"
            )
            body.append(
                "- 研究："
                + "、".join(
                    _link(names[study_of_path[s.rstrip("/")]], Path(s).name)
                    if s.rstrip("/") in study_of_path
                    else f"[{Path(s).name}]({REPO_URL}/{ref}/{s})"
                    for s in m.studies
                )
            )
        if m.prs:
            body.append(
                "- PR：" + "、".join(f"[#{p}]({REPO_URL}/pull/{p})" for p in m.prs)
            )
        if "uncertain" in m.extra:
            body += ["", f"> 不确定：{m.extra['uncertain']}"]
        out[f"{MODEL_DIR}/{names[m.id]}.md"] = "\n".join(fm + [""] + body) + "\n"
    for cid, c in cards.items():
        inspired = [_link(names[x]) for x in c.links if x in names]
        st = ideas_mod.status(c)
        fm = [
            "---",
            f"id: {cid}",
            f"status: {st or 'unknown'}",
            f"inspired_by: {_yaml_list(inspired)}",
            f"children: {_yaml_list([_link(names[x]) for x in grew.get(cid, [])])}",
            f"models: {_yaml_list([_link(names[x]) for x in models_of_card.get(cid, [])])}",
            f"studies: {_yaml_list([_link(names[x]) for x in studies_of_card.get(cid, [])])}",
            f"tags: [card, status/{st or 'unknown'}]",
            "---",
        ]
        line = (c.inspired or "").strip()
        line = re.sub(
            r"\[(IDEA-\d{3})\]\(#idea-\d{3}\)",
            lambda mm: _link(names[mm.group(1)], mm.group(1)),
            line,
        )
        line = re.sub(
            r"\b(M-\d{3})\b(?!\|)",
            lambda mm: _link(names[mm.group(1)], by_id[mm.group(1)].label)
            if mm.group(1) in names
            else mm.group(1),
            line,
        )
        body = [
            f"# {cid} · {c.slug.replace('-', ' ')}",
            "",
            f"**想法卡 · {st or '状态未知'}** · [卡片原文]({REPO_URL}/blob/main/knowledge/reports/IDEAS.md#{cid.lower()})",
            "",
            f"**启发它的：** {line or '没有写'}",
        ]
        if grew.get(cid):
            body.append("**它启发的：** " + "、".join(_link(names[x], x) for x in grew[cid]))
        if models_of_card.get(cid):
            body.append(
                "**做出来的模型：** "
                + "、".join(_link(names[x], by_id[x].label) for x in models_of_card[cid])
            )
        if studies_of_card.get(cid):
            body.append(
                "**研究：** " + "、".join(_link(names[x]) for x in studies_of_card[cid])
            )
        out[f"{CARD_DIR}/{names[cid]}.md"] = "\n".join(fm + [""] + body) + "\n"
    for st in studies:
        out[f"{STUDY_DIR}/{names[st.id]}.md"] = study_note(
            st, names, cards, models_of_study.get(st.id, []), by_id
        )
    out[REPORT_NOTE] = report_note(pages or [], digests or [], names, cards)
    out[INDEX_NOTE] = index_note(
        models, cards, names, studies, pages or [], digests or []
    )
    return out


def _gh(path: str) -> str:
    return f"{REPO_URL}/blob/main/{path}"


def study_note(
    st: studies_mod.StudyInfo,
    names: Dict[str, str],
    cards: Dict[str, ideas_mod.Card],
    model_ids: List[str],
    by_id: Dict[str, Model],
) -> str:
    card_links = [_link(names[c]) for c in st.cards if c in names]
    fm = [
        "---",
        f"id: {st.id}",
        f"date: {st.date}",
        f"kind: {st.kind}",
        f"status: {st.status}",
        f"data_cutoff: {st.cutoff or 'null'}",
        f"cards: {_yaml_list(card_links)}",
        f"models: {_yaml_list([_link(names[m]) for m in model_ids])}",
        f"tags: [study, study/{st.kind}, studystatus/{st.status}]",
        "---",
    ]
    body = [
        f"# {st.title}",
        "",
        f"**{STUDY_KIND_CN.get(st.kind, st.kind)} · {STUDY_STATUS_CN.get(st.status, st.status)}** · {st.date}"
        + (f" · 数据到 {st.cutoff}" if st.cutoff else ""),
        "",
        f"**问题：** {st.question or '没有写'}",
        "",
        f"**结论：** {st.verdict or '还没有'}",
    ]
    if st.next_step:
        body += ["", f"**下一步：** {st.next_step}"]
    body += ["", f"- 文件夹：[{st.folder}]({REPO_URL}/tree/main/{st.folder})"]
    if st.pages:
        body.append(
            "- 页面和报告：" + "、".join(f"[{Path(p).name}]({_gh(p)})" for p in st.pages)
        )
    unknown = [c for c in st.cards if c not in names]
    if card_links or unknown:
        body.append("- 想法卡：" + "、".join(card_links + unknown))
    if model_ids:
        body.append(
            "- 模型：" + "、".join(_link(names[m], by_id[m].label) for m in model_ids)
        )
    return "\n".join(fm + [""] + body) + "\n"


def report_note(
    pages: List[studies_mod.Page],
    digests: List[studies_mod.Digest],
    names: Dict[str, str],
    cards: Dict[str, ideas_mod.Card],
) -> str:
    lines = [
        "---",
        "tags: [report]",
        "---",
        "# 报告索引",
        "",
        f"仓库里给负责人看的页面和报告共 {len(pages)} 个，新的在前。由 `python -m alpha_research.lineage export` 生成。",
        "",
        "| 日期 | 标题 | 研究 | 想法卡 | 文件 |",
        "|---|---|---|---|---|",
    ]
    for p in pages:
        study = _link(names[p.study]) if p.study in names else "—"
        # A "|" inside a table cell ends the cell: Obsidian reads "\\|" in a wikilink as the alias bar.
        card_cell = (
            "、".join(
                _link(names[c], c).replace("|", "\\|") for c in p.cards if c in names
            )
            or "—"
        )
        title = p.title.replace("|", "／")
        lines.append(
            f"| {p.date} | {title} | {study} | {card_cell} | [{Path(p.path).name}]({_gh(p.path)}) |"
        )
    if digests:
        lines += [
            "",
            "## 研究主管的日报",
            "",
            f"共 {len(digests)} 份，在本机的日报文件夹里（不在仓库里），新的在前。",
            "",
            "| 日期 | 标题 | 文件 |",
            "|---|---|---|",
        ]
        for d in digests:
            title = d.title.replace("|", "／")
            lines.append(
                f"| {d.date} | {title} | [{d.path.name}]({d.path.resolve().as_uri()}) |"
            )
    return "\n".join(lines) + "\n"


def index_note(
    models: List[Model],
    cards: Dict[str, ideas_mod.Card],
    names: Dict[str, str],
    studies: Optional[List[studies_mod.StudyInfo]] = None,
    pages: Optional[List[studies_mod.Page]] = None,
    digests: Optional[List[studies_mod.Digest]] = None,
) -> str:
    studies, pages, digests = studies or [], pages or [], digests or []
    roots = [m for m in models if m.parent is None]
    kids = children(models)
    by_id = {m.id: m for m in models}

    def tree(mid: str, depth: int) -> List[str]:
        m = by_id[mid]
        rows = [
            f"{'  ' * depth}- {_link(names[mid], m.label)} · {KIND_CN[m.kind]} · {STATUS_CN[m.status]}"
        ]
        for k in kids[mid]:
            rows += tree(k, depth + 1)
        return rows

    links = sum(len(c.links) for c in cards.values())
    lines = [
        "---",
        "tags: [index]",
        "---",
        "# 研究谱系",
        "",
        f"{len(models)} 个模型、{len(cards)} 张想法卡、{links} 条“启发”连线。"
        "由 `python -m alpha_research.lineage export` 从仓库生成，不要在这里手改：改仓库里的 "
        "`alpha_research/research/lineage/models.yaml` 和想法卡的 `*inspired by:*` 行，再导出一次。",
        "",
        "## 怎么看",
        "",
        "- 打开关系图（左边栏的图标，或 Cmd+G）。颜色按种类："
        + "、".join(
            f"{KIND_CN[k.split('/')[1]]}" for k in COLOURS if k.startswith("kind/")
        )
        + "，想法卡是灰色。",
        "- 每个模型的笔记写着它和上一代的不同、状态、想法卡、研究和 PR。",
        "- 名字前面的 M-编号是固定的，收益图上的每条线都用它。",
        "",
        "## 三个文件夹和报告索引",
        "",
        f"- `{MODEL_DIR}/`：{len(models)} 个模型，家谱在下面。",
        f"- `{CARD_DIR}/`：{len(cards)} 张想法卡，每张连到启发它的卡和模型、它做出来的模型和研究。",
        f"- `{STUDY_DIR}/`：{len(studies)} 个研究，每个写着问题、结论和页面，连到想法卡和模型（黄色）。",
        f"- {_link(REPORT_NOTE[:-3])}：{len(pages)} 个页面和报告"
        + (f"，加 {len(digests)} 份研究主管的日报" if digests else "")
        + "，新的在前。",
        "",
        "## 最近的研究",
        "",
    ]
    for st in sorted(studies, key=lambda x: (x.date, x.id), reverse=True)[:10]:
        lines.append(f"- {st.date} {_link(names[st.id])}：{st.title}")
    lines += ["", "## 家谱（上一代 → 下一代）", ""]
    for r in roots:
        lines += tree(r.id, 0)
    return "\n".join(lines) + "\n"


def graph_config() -> dict:
    return {
        "colorGroups": [
            {"query": f"tag:#{tag}", "color": {"a": 1, "rgb": rgb}}
            for tag, rgb in COLOURS.items()
        ],
        "showTags": False,
        "showOrphans": True,
    }


def export(
    vault: Path = DEFAULT_VAULT,
    registry: Path = REGISTRY,
    ideas: Path = IDEAS,
    digests: Optional[Path] = None,
    root: Path = ROOT,
) -> Dict[str, int]:
    """Write the vault; returns counts. Refuses a folder that is not empty and not made by this exporter."""
    vault = Path(vault).expanduser().resolve()
    if vault == ROOT or ROOT in vault.parents or vault in ROOT.parents:
        raise ValueError(
            f"{vault}: the vault must live outside the repo and must not contain it"
        )
    if vault.exists() and any(vault.iterdir()) and not (vault / MARKER).exists():
        raise ValueError(
            f"{vault} is not empty and was not made by this exporter: pick another folder"
        )
    studies = studies_mod.load_studies(root)
    pages = studies_mod.load_pages(studies, root)
    digest_list = studies_mod.load_digests(digests)
    notes = render(load(registry), ideas_mod.cards(ideas), studies, pages, digest_list)
    vault.mkdir(parents=True, exist_ok=True)
    (vault / MARKER).write_text(
        "written by python -m alpha_research.lineage export (G146)\n", encoding="utf-8"
    )
    removed = 0
    for sub in (MODEL_DIR, CARD_DIR, STUDY_DIR):
        d = vault / sub
        if d.exists():
            for f in d.glob("*.md"):
                if f"{sub}/{f.name}" not in notes:
                    f.unlink()
                    removed += 1
    for rel, text in notes.items():
        path = vault / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    graph = vault / ".obsidian" / "graph.json"
    offered = (
        vault / ".lineage-graph"
    )  # colour groups offered before: never offered twice, so the owner's edits stay
    groups = graph_config()["colorGroups"]
    if not graph.exists():
        graph.parent.mkdir(parents=True, exist_ok=True)
        graph.write_text(json.dumps(graph_config(), indent=2), encoding="utf-8")
    else:
        seen = (
            set(offered.read_text(encoding="utf-8").split("\n"))
            if offered.exists()
            else set()
        )
        if (
            not offered.exists()
        ):  # a vault from before G152 was offered the model and card groups
            seen = {
                f"tag:#{t}" for t in COLOURS if t.startswith("kind/") or t == "card"
            }
        cfg = json.loads(graph.read_text(encoding="utf-8") or "{}")
        have = {g.get("query") for g in cfg.get("colorGroups", [])}
        new = [g for g in groups if g["query"] not in seen and g["query"] not in have]
        if new:
            cfg["colorGroups"] = cfg.get("colorGroups", []) + new
            graph.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    offered.write_text("\n".join(g["query"] for g in groups), encoding="utf-8")
    return {
        "models": sum(1 for k in notes if k.startswith(MODEL_DIR + "/")),
        "cards": sum(1 for k in notes if k.startswith(CARD_DIR + "/")),
        "studies": sum(1 for k in notes if k.startswith(STUDY_DIR + "/")),
        "pages": len(pages),
        "digests": len(digest_list),
        "removed": removed,
    }
