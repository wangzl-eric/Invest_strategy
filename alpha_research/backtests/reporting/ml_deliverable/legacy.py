"""Convert the G49/G50/G52 saved layout (``daily_actual.csv.gz`` + G49's ``positions.npz``) into ``ml_deliverable/1``.

The old layout already holds the book-level daily series; the positions are int8 shares of the 1/N slot (rounded to 1%
of a slot, so weights add up to the daily exposure within half a percent of NAV). :func:`convert_run` writes one run
folder; :func:`g50` writes G50's whole deliverable folder (both primaries) so the shared builder can redraw G50's page.
Reads saved files only.

Old pages (G51e). The owner received real pages on 2026-12-04, before the shared builder existed: G49's walkthrough
page, G50's DX69 pack and G50's two QuantStats tear sheets (G51e-b). They are not rebuilt (lead, 2026-12-07): the builder's page would add readings
(matched baselines, tail, normal-model diagnostics) to real results already read, and change a page the owner has seen.
:func:`mark` gives each the real-run banner and a machine-readable mark (``<meta name="data-source" content="real">``
and a JSON block naming the look rows, their commit and the page's original hash), as whole new lines after the line
that opens ``<body>``. Every original line stays as it was: ``git diff`` shows added lines only, and the page minus
the mark is the page as committed, whose SHA-256 is recorded in :data:`OLD_PAGES`. Only the pages listed there can
carry the mark; ``lead deliverable --level backtest`` accepts it for them (:func:`check_old_page`) and for no other
page, so a folder without ``deliverable.json`` and without a listed page still fails.

    python -m alpha_research.backtests.reporting.ml_deliverable mark-old <page>    # a listed page only
"""

from __future__ import annotations

import ast
import hashlib
import html
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yaml

from .page import BACKTEST, BuildError
from .schema import GZIP, SCHEMA, Look, _look, read_looks

REPO = Path(__file__).resolve().parents[4]
G50 = REPO / "knowledge" / "studies" / "2026-12-04_afml_walkthrough"
#: int8 shares of a 1/N slot: each asset is off by at most half a percent of its slot.
SLOT_ROUNDING = 0.005


def convert_run(
    daily_actual: Path,
    positions: Path,
    out: Path,
    meta: Dict,
    assets: pd.DataFrame,
    case_facts: Optional[Path] = None,
    extra_stats: Optional[pd.DataFrame] = None,
) -> Path:
    """One run folder from the old layout. ``meta`` is ``run.json`` without the generated keys."""
    out.mkdir(parents=True, exist_ok=True)
    daily = pd.read_csv(daily_actual)
    z = np.load(positions)
    if list(z["dates"]) != list(daily["position_date"]):
        raise ValueError(f"{positions}: dates differ from {daily_actual}")
    n_eligible = z["n_eligible"].astype(int)
    daily["n_eligible"] = n_eligible
    daily.to_csv(
        out / "daily.csv.gz", index=False, float_format="%.10g", compression=GZIP
    )
    tickers = [str(t) for t in z["tickers"]]
    for book in meta["books"]:
        share = z[book["id"]].astype(float) / 100.0
        w = share / n_eligible[:, None]
        rows, cols = np.nonzero(z[book["id"]])
        pd.DataFrame(
            {
                "date": np.asarray(z["dates"])[rows],
                "asset": np.asarray(tickers)[cols],
                "weight": w[rows, cols],
            }
        ).to_parquet(out / f"weights_{book['id']}.parquet", index=False)
    assets.to_csv(out / "assets.csv", index=False)
    meta = {**meta, "heat_scale": "slot", "weights_rounding": SLOT_ROUNDING}
    if extra_stats is not None:
        extra_stats.to_csv(out / "extra_stats.csv", index=False)
    if case_facts is not None and case_facts.exists():
        facts = json.loads(case_facts.read_text(encoding="utf-8"))
        own = {
            str(e["event"]): e["sentences"]
            for e in facts["events"]
            if e.get("sentences")
        }
        (out / "case_sentences.json").write_text(
            json.dumps(own, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    (out / "run.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


def g50_groups(study: Path = G50) -> List[tuple]:
    """G50's asset classes, read from its build.py without importing it (no data loader is touched)."""
    tree = ast.parse((study / "deliverable" / "build.py").read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in (
                "GROUPS",
                "SECTORS",
                "GROUP_ORDER",
                "NAME",
                "PRIMARY_NAME",
            ):
                # literals, or lists naming an earlier constant (GROUP_ORDER names SECTORS)
                code = compile(ast.Expression(node.value), "build.py", "eval")
                found[node.targets[0].id] = eval(
                    code, {"__builtins__": {}}, dict(found)
                )  # noqa: S307
    return found


def g50(out: Path, study: Path = G50) -> Path:
    """G50's deliverable folder (both primaries) in the new schema."""
    spec = g50_groups(study)
    universe = yaml.safe_load(
        (REPO / "config" / "universe" / "core_etfs.yaml").read_text()
    )
    core = [e for e in universe["etfs"] if e["role"] == "core"]
    lookup = {b: g for g, text in spec["GROUPS"].items() for b in text.split()}
    order = {g: k for k, g in enumerate(spec["GROUP_ORDER"])}
    assets = pd.DataFrame(
        [
            {
                "asset": e["ticker"],
                "name": e["bucket"],
                "class": lookup.get(e["bucket"], spec["SECTORS"]),
                "class_order": order[lookup.get(e["bucket"], spec["SECTORS"])],
            }
            for e in core
        ]
    )
    names, deliverable = spec["NAME"], study / "deliverable"
    colors = {
        "primary": "#111827",
        "gate_logistic": "#1b9e77",
        "gate_hgb": "#7570b3",
        "sized_logistic": "#66c2a5",
        "sized_hgb": "#b3a9e0",
    }
    extra_cols = [
        "trades_taken",
        "trade_hit_rate",
        "sharpe_before_costs",
        "cost_per_year",
        "borrow_per_year",
        "orders_per_year",
        "median_order_usd",
        "orders_at_minimum_fee",
    ]
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(deliverable / "events.json", out / "events.json")
    for primary in spec["PRIMARY_NAME"]:
        books = [
            {
                "id": b,
                "name": names[b],
                "reference": "equal_weight" if b == "primary" else "primary",
                "color": colors[b],
                "visible": not b.startswith("sized_"),
            }
            for b in (
                "primary",
                "gate_logistic",
                "gate_hgb",
                "sized_logistic",
                "sized_hgb",
            )
        ]
        stats = pd.read_csv(deliverable / primary / "stats.csv")
        meta = {
            "run_id": primary,
            "title": spec["PRIMARY_NAME"][primary],
            "label": "三重障碍（G49）",
            "model": "逻辑回归、HGB（G49）",
            "books": books,
            "benchmarks": [
                {"id": "spy", "name": names["spy"]},
                {"id": "equal_weight", "name": names["equal_weight"]},
            ],
            "case_books": [
                "primary",
                "gate_hgb" if primary == "trend" else "gate_logistic",
            ],
            "extra_stats": {
                "file": "extra_stats.csv",
                "columns": {
                    "sharpe_before_costs": {
                        "label": "扣费前夏普",
                        "format": "num",
                        "basis": "real",
                    },
                    "cost_per_year": {
                        "label": "年交易成本",
                        "format": "pct2",
                        "basis": "real",
                    },
                    "trade_hit_rate": {
                        "label": "笔胜率",
                        "format": "pct",
                        "basis": "real",
                    },
                },
            },
        }
        convert_run(
            deliverable / primary / "daily_actual.csv.gz",
            study / "data" / primary / "positions.npz",
            out / primary,
            meta,
            assets,
            case_facts=deliverable / primary / "case_facts.json",
            extra_stats=stats[["book"] + extra_cols],
        )
    hold = json.loads((study / "data" / "trend" / "hold.json").read_text())
    config = {
        "schema": SCHEMA,
        "kind": "pack",
        # G50's look log: row 2 read the trend primary, row 3 the reversion primary (G51e)
        "data_source": "real",
        "look": [2, 3],
        "looks": (study / "data" / "looks.json").relative_to(REPO).as_posix(),
        "title": "AFML 元标签走通演示：G49 交付包（共用构建器重建）",
        "runs": list(spec["PRIMARY_NAME"]),
        "events": "events.json",
        "seen_from": "2022-01-01",
        "notes": [
            "描述性读数，用的是看过的数据（含 2022-01 到 2025-09）。没有卡、没有试验、没有通过或不通过。",
            "成本和融券费与 G49 相同（NAV 10 万美元、IBKR 阶梯费率 + 5 基点滑点）。做空是研究持仓。",
            f"这里画的是加最短持有期（DX38）之前的仓位；104 只里 {hold['panel_etfs_with_hold']} 只带持有期。",
            "基准：SPY 总回报、一直持有、不扣成本；等权持有 = 同一批 ETF 各 1/N、总敞口 100%、扣同样的成本。",
            "这些组合的敞口远低于 100%，收益曲线低主要是因为大部分钱是现金；比好坏看夏普、回撤和同敞口基准，不看曲线高低。",
        ],
    }
    (out / "deliverable.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


# ---------------------------------------------------------------------------
# Old pages (G51e): a source mark added to the pages made before the builder, not a byte of them changed
# ---------------------------------------------------------------------------

_STUDY = G50.relative_to(REPO).as_posix()


@dataclass(frozen=True)
class OldPage:
    """A page made before the builder, as committed: its bytes' SHA-256, the commit and time that added it, the rows
    of the study's look log its numbers come from, the part of the data it read that was already seen, and the page's
    own sticky bars (moved below the banner). ``flow_root``: the page's columns are floats its ``<body>`` does not
    contain (QuantStats: ``<body>`` is 162 px tall on a 4,900 px page), so a sticky banner would scroll away with
    that short box; the mark then adds ``body{display:flow-root}``, which only makes ``<body>`` contain them.
    """

    path: str
    sha256: str
    commit: str
    committed: str
    looks: Tuple[int, ...]
    looks_file: str
    seen: str
    sticky: Tuple[str, ...]
    flow_root: bool = False


#: the only pages that may carry the old-page mark (G51e): G49's and G50's real pages and G50's two QuantStats tear
#: sheets, sent to the owner on 2026-12-04
OLD_PAGES: Dict[str, OldPage] = {
    p.path: p
    for p in (
        OldPage(
            path=f"{_STUDY}/page.html",
            sha256="4a6016d4c3a372dade087a484d86e68341945eda96d46304d1ecc8c72cce907c",
            commit="4b7bdd4",
            committed="2026-12-04T01:18:30+08:00",
            looks=(2, 3),
            looks_file=f"{_STUDY}/data/looks.json",
            seen="2022-01 至 2025-09",
            sticky=(".tabs",),
        ),
        OldPage(
            path=f"{_STUDY}/deliverable/deliverable.html",
            sha256="52b454076186334bfcb147e2572cf6372487f583c9b64a39ced0d8a0b9b9d404",
            commit="6ecf7d0",
            committed="2026-12-04T10:52:21+08:00",
            looks=(2, 3),
            looks_file=f"{_STUDY}/data/looks.json",
            seen="2022-01 至 2025-09",
            sticky=(".bar",),
        ),
    )
    + tuple(
        # G51e-b (lead, 2026-12-07): G50's two QuantStats tear sheets, also real outputs the owner can open
        OldPage(
            path=f"{_STUDY}/deliverable/tearsheet_{name}.html",
            sha256=sha,
            commit="6ecf7d0",
            committed="2026-12-04T10:52:21+08:00",
            looks=(2, 3),
            looks_file=f"{_STUDY}/data/looks.json",
            seen="2022-01 至 2025-09",
            sticky=(),
            flow_root=True,
        )
        for name, sha in (
            (
                "trend_gate_hgb",
                "fe336a2dbe387377dd4d6bb01ed61a3470f62394ff1a255f241195c3c5b7fbf8",
            ),
            (
                "reversion_gate_logistic",
                "c065b1b74ee54b4994048989bf560ce3ccfcc54457e02293ce1212363e3c0d11",
            ),
        )
    )
}

_BEGIN = "<!-- G51e source mark: the lines from here to its end were added; every other line is the page as committed in {commit} -->\n"
_END = "<!-- end of the G51e source mark -->\n"
# the mark's first line, matched on the decoded text
_BEGIN_RE = re.compile(r"^<!-- G51e source mark: .*-->\n", re.M)
_OUTSIDE = re.compile(r"\bsrc=|\bhref=|@import|url\(|<iframe", re.I)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def relative(page: Path, root: Optional[Path] = None) -> str:
    """A page's path relative to the repo root, as :data:`OLD_PAGES` lists it."""
    root = Path(root or REPO).resolve()
    try:
        return Path(page).resolve().relative_to(root).as_posix()
    except ValueError:
        return Path(page).as_posix()


def old_pages_in(folder: Path, root: Optional[Path] = None) -> List[str]:
    """The listed old pages that sit directly in ``folder``."""
    root = Path(root or REPO)
    here = Path(folder).resolve()
    return [rel for rel in OLD_PAGES if (root / rel).parent.resolve() == here]


def _entry(rel: str) -> OldPage:
    if rel not in OLD_PAGES:
        raise BuildError(
            f"{rel}: not an old page. Only the pages listed in legacy.OLD_PAGES (made before the shared builder "
            "and sent to the owner on 2026-12-04) may carry the old-page mark; any other page is built by the shared "
            "builder from a deliverable.json (G51e)"
        )
    return OLD_PAGES[rel]


def cited(entry: OldPage, root: Optional[Path] = None) -> List[Look]:
    """The look rows an old page comes from, checked as a real page's are: each exists, is a real read, names its
    commit and data cutoff, and is dated before the page was committed."""
    path = Path(root or REPO) / entry.looks_file
    if not path.exists():
        raise BuildError(f"{entry.looks_file}: the look log is missing")
    log = read_looks(path)
    when = datetime.fromisoformat(entry.committed)
    out = []
    for n in entry.looks:
        if n not in log:
            raise BuildError(
                f"{entry.looks_file}: row {n} is not in the look log (its rows: {min(log)}–{max(log)})"
            )
        out.append(_look(path, n, log[n], when))
    return out


def banner_text(entry: OldPage, looks: List[Look]) -> str:
    """真实运行 · 查看记录第 2、3 行（c5dab54）· 数据截止 2025-09-30（含看过的 2022-01 至 2025-09）· 回测，不是持仓，不是建议"""
    rows = "、".join(str(x.row) for x in looks)
    commits = "、".join(dict.fromkeys(x.commit[:7] for x in looks))
    cutoffs = "、".join(sorted({x.data_to for x in looks}))
    seen = f"（含看过的 {entry.seen}）" if entry.seen else ""
    return f"真实运行 · 查看记录第 {rows} 行（{commits}）· 数据截止 {cutoffs}{seen}· {BACKTEST}"


def mark_block(entry: OldPage, looks: List[Look]) -> str:
    """The added lines, the same every time for the same page and look log (no time stamp), so marking the committed
    page again gives the same bytes."""
    record = {
        "data_source": "real",
        "mark": "G51e old page",
        "page": entry.path,
        "looks_file": entry.looks_file,
        "looks": [x.stamp() for x in looks],
        "seen": entry.seen,
        "original": {
            "sha256": entry.sha256,
            "commit": entry.commit,
            "committed": entry.committed,
        },
    }
    sticky = ",".join(entry.sticky)
    style = (
        "#source-banner{position:sticky;top:0;z-index:20;margin:0 0 10px;padding:7px 16px;font-size:14px;"
        "font-weight:600;color:#fff;background:#1e3a5f;text-align:center;line-height:1.5}"
    )
    if sticky:
        style += f"{sticky}{{top:var(--banner-h,36px)}}"
    if entry.flow_root:
        style += "body{display:flow-root}"
    script = (
        '(()=>{const b=document.getElementById("source-banner"),'
        'f=()=>document.documentElement.style.setProperty("--banner-h",b.offsetHeight+"px");'
        'f();addEventListener("resize",f)})()'
    )
    lines = [
        _BEGIN.format(commit=entry.commit),
        '<meta name="data-source" content="real">\n',
        '<script type="application/json" id="data-source">'
        + json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        + "</script>\n",
        f"<style>{style}</style>\n",
        f'<div id="source-banner" class="banner real" data-source="real" '
        f'title="查看记录：{html.escape(entry.looks_file)}">{html.escape(banner_text(entry, looks))}</div>\n',
        f"<script>{script}</script>\n",
        _END,
    ]
    return "".join(lines)


def _insert_at(data: bytes) -> int:
    """Just after the line that opens ``<body>``: the first place where whole lines can be added after it."""
    at = data.find(b"<body")
    if at < 0 or data.find(b"<body", at + 1) >= 0:
        raise BuildError("the page must open <body> exactly once")
    end = data.find(b"\n", at)
    if end < 0:
        raise BuildError("the line that opens <body> must end with a line break")
    return end + 1


def strip_mark(data: bytes) -> Tuple[bytes, Optional[str], int]:
    """(the page without the mark, the mark's text or None, where the mark began)."""
    text = data.decode("utf-8")
    begin = _BEGIN_RE.search(text)
    if not begin:
        return data, None, -1
    end = text.find(_END, begin.start())
    if end < 0:
        raise BuildError("the page has the start of a G51e source mark and no end")
    end += len(_END)
    start = len(text[: begin.start()].encode("utf-8"))
    stop = len(text[:end].encode("utf-8"))
    return data[:start] + data[stop:], text[begin.start() : end], start


def mark(rel: str, root: Optional[Path] = None) -> str:
    """Add the mark to a listed old page that is byte for byte as committed; a page already marked is checked."""
    entry = _entry(rel)
    root = Path(root or REPO)
    path = root / rel
    data = path.read_bytes()
    original, block, _ = strip_mark(data)
    if block is not None:
        bad = [f"{i}: {d}" for i, ok, d in check_old_page(rel, root) if not ok]
        if bad:
            raise BuildError(f"{rel}: already marked, but " + "; ".join(bad))
        return f"{rel}: already marked; every check passes"
    if _sha(data) != entry.sha256:
        raise BuildError(
            f"{rel}: sha256 {_sha(data)[:16]}… is not the page committed in {entry.commit} "
            f"({entry.sha256[:16]}…); only the page as committed may be marked"
        )
    looks = cited(entry, root)
    block_text = mark_block(entry, looks)
    at = _insert_at(data)
    new = data[:at] + block_text.encode("utf-8") + data[at:]
    if strip_mark(new)[0] != data:
        raise BuildError(
            f"{rel}: the mark could not be added without changing the page"
        )
    path.write_bytes(new)
    return f"{rel}: {block_text.count(chr(10))} lines added after the <body> line; every original byte kept"


def check_old_page(
    rel: str, root: Optional[Path] = None
) -> List[tuple]:  # (item, passed, detail)
    """The old-page mark, item by item: listed, the original bytes intact, the banner, the machine mark, the look rows
    and nothing loaded from outside."""
    items: List[tuple] = []
    if rel not in OLD_PAGES:
        items.append(
            (
                "old page",
                False,
                f"{rel} is not listed in legacy.OLD_PAGES: only G49's and G50's pages of 2026-12-04 may carry "
                "the old-page mark",
            )
        )
        return items
    entry = OLD_PAGES[rel]
    root = Path(root or REPO)
    items.append(
        (
            "old page",
            True,
            f"listed: made before the shared builder, committed in {entry.commit} ({entry.committed[:16]})",
        )
    )
    path = root / rel
    if not path.exists():
        items.append(("original bytes", False, f"{rel} does not exist"))
        return items
    data = path.read_bytes()
    try:
        original, block, start = strip_mark(data)
    except (BuildError, UnicodeDecodeError) as exc:
        items.append(("original bytes", False, str(exc)))
        return items
    if block is None:
        items.append(
            (
                "original bytes",
                False,
                "no G51e source mark: run `python -m alpha_research.backtests.reporting.ml_deliverable mark-old "
                f"{rel}`",
            )
        )
        return items
    same = _sha(original) == entry.sha256
    try:
        placed = start == _insert_at(original)
    except BuildError:
        placed = False
    twice = _BEGIN_RE.search(original.decode("utf-8", "replace")) is not None
    ok = same and placed and not twice
    n = block.count("\n")
    items.append(
        (
            "original bytes",
            ok,
            (
                f"the page minus its {n} added lines is byte for byte the page committed in {entry.commit} "
                f"(sha256 {entry.sha256[:16]}…); the lines sit right after the <body> line"
            )
            if ok
            else "; ".join(
                m
                for m, bad in (
                    (
                        f"the page minus the mark is not the page committed in {entry.commit} (sha256 "
                        f"{_sha(original)[:16]}…, want {entry.sha256[:16]}…)",
                        not same,
                    ),
                    ("the mark is not right after the <body> line", not placed),
                    ("the mark appears twice", twice),
                )
                if bad
            ),
        )
    )
    try:
        looks = cited(entry, root)
    except (BuildError, ValueError) as exc:  # SchemaError is a ValueError
        items.append(("look rows", False, str(exc)))
        return items
    items.append(
        (
            "look rows",
            True,
            f"rows {', '.join(str(x.row) for x in looks)} of {entry.looks_file} exist, are real reads, name commit "
            f"{', '.join(dict.fromkeys(x.commit[:7] for x in looks))} and predate the page ({entry.committed[:16]})",
        )
    )
    want = mark_block(entry, looks)
    said = re.search(r'<div id="source-banner"[^>]*>([^<]*)</div>', block)
    text = html.unescape(said.group(1)) if said else ""
    items.append(
        (
            "banner",
            text == banner_text(entry, looks),
            f"'{text}'"
            if text == banner_text(entry, looks)
            else f"says '{text[:80]}', want '{banner_text(entry, looks)}'",
        )
    )
    record = re.search(
        r'<script type="application/json" id="data-source">(.+?)</script>', block
    )
    meta = '<meta name="data-source" content="real">' in block
    try:
        stamp = json.loads(record.group(1)) if record else {}
    except json.JSONDecodeError:
        stamp = {}
    good = (
        meta
        and stamp.get("data_source") == "real"
        and stamp.get("looks") == [x.stamp() for x in looks]
        and (stamp.get("original") or {}).get("sha256") == entry.sha256
    )
    items.append(
        (
            "machine mark",
            good,
            '<meta name="data-source" content="real"> and the JSON block name the look rows and the original hash'
            if good
            else "the meta tag or the JSON block is missing or disagrees with the look log",
        )
    )
    outside = _OUTSIDE.search(block)
    items.append(
        (
            "self-contained",
            outside is None and block == want,
            "the added lines load nothing from outside and are the builder's own"
            if outside is None and block == want
            else (
                f"the mark loads from outside: {outside.group(0)}"
                if outside
                else "the added lines differ from what mark-old writes"
            ),
        )
    )
    return items


__all__ = [
    "OLD_PAGES",
    "OldPage",
    "SLOT_ROUNDING",
    "check_old_page",
    "convert_run",
    "g50",
    "g50_groups",
    "mark",
    "old_pages_in",
    "strip_mark",
]
