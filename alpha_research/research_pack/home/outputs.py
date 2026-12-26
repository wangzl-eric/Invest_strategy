"""Every EDA's intermediate outputs, reachable from its card's page (G232, owner request 2026-12-22).

The topic page lists the files of the card's EDA folder (read from ``origin/main``), each with its size and one line on
what it is, and every one opens in the browser: Markdown rendered, scripts and YAML as plain text, a notebook rendered
read-only, a table (CSV, gzipped CSV, JSON lines) as its first rows with the whole file one click away. Nothing here
runs a look or writes anything.
"""

from __future__ import annotations

import csv
import gzip
import html
import io
import json
from dataclasses import dataclass
from typing import Collection, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import quote

from alpha_research.research_pack.home import reports
from knowledge.shared import page_look

#: The study files the server may open (committed, under knowledge/studies/): plain text and tables, besides the pages.
TEXT = (
    ".md",
    ".py",
    ".txt",
    ".ipynb",
    ".csv",
    ".csv.gz",
    ".jsonl",
    ".json",
)
ROWS = 200

KNOWN = {
    "eda_plan.md": "计划：先写好、先提交，再跑数据",
    "eda.md": "探索的正文：经济逻辑、每条推论的结果、结论",
    "eda_zh.md": "探索的中文正文：结论、数据里看到了什么、每一环查得怎么样",
    "eda_results.json": "每条推论检查保存下来的结果",
    "p7_looks.json": "每一次记账的预测性查看（账本里也有一行）",
    "study.yaml": "这项研究的登记信息",
    "eda.ipynb": "可以一步步看的笔记本（只读保存下来的结果，不重跑）",
    "eda_walkthrough.ipynb": "可以一步步看的笔记本（只读保存下来的结果，不重跑）",
    "explore_cells.py": "笔记本前半本的代码：数据探索（G257）",
    "checks.py": "这张卡自己的检查代码",
}
#: the notebook of a folder that has ``explore_cells.py``
LIVE = "可以动手的笔记本：前半本是现算的数据探索，改了参数能重跑；后半本是保存下来的结果"
#: the older, hand-made notebook beside it
OLD = "更早的一本，当时手写的；现算的数据探索在 eda_walkthrough.ipynb"
NOTEBOOKS = ("eda.ipynb", "eda_walkthrough.ipynb")


@dataclass
class Item:
    path: str
    size: int
    note: str
    absent: bool = False  # a git-ignored vendor file (G236): not in the repository, so no link, only what it holds

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[-1]


def folders(card: str, paths: Sequence[str], files: Mapping[str, str]) -> List[str]:
    """The EDA study folders of a card (its own ``study.yaml: card:``, with an ``eda.md``), newest name last."""
    mine, _, _ = reports.own_folders(card, files)
    have = set(paths)
    return [f for f in mine if f"{f}/eda.md" in have or f"{f}/eda_plan.md" in have]


def _note(rel: str) -> str:
    name = rel.rsplit("/", 1)[-1]
    if name in KNOWN:
        return KNOWN[name]
    if rel.startswith("data/") or "/data/" in rel:
        return "保存下来的数据"
    if name.endswith(".py"):
        return "做出这些数字的脚本"
    if name.endswith(".html"):
        return "页面"
    if name.endswith(".png"):
        return "图"
    return ""


def computes(items: Sequence[Item]) -> bool:
    """Does the folder's notebook compute its exploration (``explore_cells.py``), or only show saved results?"""
    return any(i.name == "explore_cells.py" for i in items)


def notebook(folder: str, paths: Collection[str]) -> str:
    """The notebook a link opens, as a repo path; '' when the folder keeps none.

    Where someone's own ``eda.ipynb`` stands, the builder writes ``eda_walkthrough.ipynb`` beside it, so in a folder with
    ``explore_cells.py`` the computed exploration is in the walkthrough whenever that file exists (G271).
    """
    order = NOTEBOOKS[::-1] if f"{folder}/explore_cells.py" in paths else NOTEBOOKS
    return next((f"{folder}/{n}" for n in order if f"{folder}/{n}" in paths), "")


def is_template(path: str) -> bool:
    """A page's empty mould (``template.html``, ``page_template.html``): the build script's input, never a page to read, so
    it is not offered (G284)."""
    return path.endswith(".html") and "template" in path.rsplit("/", 1)[-1].lower()


def listing(folder: str, paths: Sequence[str], sizes: Mapping[str, int]) -> List[Item]:
    """The folder's committed files, the ones to read first on top (plan, write-up, notebook, results), then the rest."""
    from knowledge.shared.eda import withheld

    mine = [p for p in paths if p.startswith(folder + "/") and not is_template(p)]
    order = list(KNOWN)
    items = [Item(p, sizes.get(p, 0), _note(p[len(folder) + 1 :])) for p in mine]
    if computes(items):
        opened = notebook(folder, mine)
        for i in items:
            if i.path in [f"{folder}/{n}" for n in NOTEBOOKS]:
                i.note = LIVE if i.path == opened else OLD
    for rel in withheld.for_folder(folder.rsplit("/", 1)[-1]):
        rule = withheld.match(f"{folder}/{rel}")
        if rule and rule.local_only and f"{folder}/{rel}" not in mine:
            note = f"只留在所有者的 Mac 上，因为数据条款（{rule.vendor}）：{rule.rows} 行，{rule.dates.split('（')[0]}"
            items.append(Item(f"{folder}/{rel}", 0, note, absent=True))
    items.sort(
        key=lambda i: (order.index(i.name) if i.name in order else len(order), i.path)
    )
    return items


def kb(n: int) -> str:
    return f"{n / 1000:.0f} KB" if n >= 1000 else f"{n} B"


def openable(path: str) -> bool:
    return path.startswith("knowledge/studies/") and path.endswith(TEXT)


def _table(rows: List[Sequence[str]]) -> str:
    head, body = rows[0], rows[1:]
    th = "".join(f"<th>{html.escape(str(c))}</th>" for c in head)
    tr = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>"
        for r in body
    )
    return f'<div class="scroll"><table><tr>{th}</tr>{tr}</table></div>'


def _page(title: str, body: str, raw: Optional[str] = None) -> bytes:
    link = f' · <a href="{raw}">下载整个文件</a>' if raw else ""
    return (
        '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title>"
        "<style>body{font:14px/1.5 -apple-system,'PingFang SC',sans-serif;max-width:1100px;margin:1.2em auto;padding:0 1em}"
        "table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:2px 6px;font-size:12px}th{background:#f5f5f5}"
        f".scroll{{overflow:auto}}pre{{white-space:pre-wrap}}{page_look.wide_css()}</style>"
        f"<p><b>{html.escape(title)}</b>{link}</p>{body}"
    ).encode()


PLOTLY = "application/vnd.plotly.v1+json"


def draw_charts(nb) -> None:
    """Give every chart that a notebook holds as data the HTML that draws it on a page (JupyterLab needs none, G254)."""
    import plotly.io as pio

    script = "cdn"  # the drawing library, once per page
    for cell in nb.cells:
        for out in cell.get("outputs", []):
            data = out.get("data") or {}
            if PLOTLY not in data or "text/html" in data:
                continue
            fig = {k: data[PLOTLY][k] for k in ("data", "layout") if k in data[PLOTLY]}
            data["text/html"] = pio.to_html(
                fig, include_plotlyjs=script, full_html=False, validate=False
            )
            script = False


def page_note(rel: str) -> str:
    """One line for the band of a notebook's page: it only shows the notebook; the link leads to the one that runs (G256)."""
    if not rel.endswith(".ipynb"):
        return ""
    return (
        "这一页只能看，不能跑。要自己动手跑："
        f'<a href="/lab?open={quote(rel)}" target="_blank" rel="noopener">在 JupyterLab 里打开</a>（点开就登录好了）'
    )


def serve(rel: str, blob: bytes, raw: bool) -> Tuple[str, bytes]:
    """``(content type, body)`` of one study file. ``raw`` gives the bytes as they are (a download)."""
    name = rel.rsplit("/", 1)[-1]
    if raw:
        kind = (
            "application/gzip" if name.endswith(".gz") else "text/plain; charset=utf-8"
        )
        return kind, blob
    link = f"/repo/{quote(rel)}?raw=1"
    if name.endswith(".md"):
        from alpha_research.research_pack.home import mdhtml

        text, _ = mdhtml.render(blob.decode("utf-8", "replace"), rel, None)
        return "text/html; charset=utf-8", text.encode()
    if name.endswith(".ipynb"):
        import nbformat
        from nbconvert import HTMLExporter

        nb = nbformat.reads(blob.decode("utf-8"), as_version=4)
        draw_charts(nb)
        body, _ = HTMLExporter().from_notebook_node(nb)
        return "text/html; charset=utf-8", body.encode()
    if name.endswith((".csv", ".csv.gz")):
        data = gzip.decompress(blob) if name.endswith(".gz") else blob
        rows = []
        for i, r in enumerate(csv.reader(io.StringIO(data.decode("utf-8", "replace")))):
            rows.append(r)
            if i >= ROWS:
                break
        lines = data.count(b"\n") + (0 if data.endswith(b"\n") or not data else 1)
        total = max(lines - 1, 0)  # the header is not a row
        note = f"前 {min(ROWS, total)} 行，共 {total} 行" if rows else "空文件"
        return "text/html; charset=utf-8", _page(
            f"{name}（{note}）", _table(rows) if rows else "", link
        )
    if name.endswith(".jsonl"):
        lines = blob.decode("utf-8", "replace").splitlines()
        recs = [json.loads(x) for x in lines[:ROWS] if x.strip()]
        keys = list(recs[0]) if recs and isinstance(recs[0], dict) else []
        rows = (
            [keys] + [[json.dumps(r.get(k)) for k in keys] for r in recs]
            if keys
            else [["line"]] + [[x] for x in lines[:ROWS]]
        )
        return "text/html; charset=utf-8", _page(
            f"{name}（前 {len(rows) - 1} 行，共 {len(lines)} 行）", _table(rows), link
        )
    return "text/plain; charset=utf-8", blob
