"""The standing record of mistakes and lessons (G280, owner's request of 2026-12-23).

``alpha_research/research/lessons.yaml`` holds one entry per KIND of mistake, what was learned about markets, and how to
work because of it. The Chinese page is built from that file, so the record and the page cannot differ::

    python -m knowledge.shared.lessons check             # exit 1 and one line per problem
    python -m knowledge.shared.lessons page <out.html>   # the record alone, as a page

``check`` refuses a date that is not one, a repeated id, a text over its limit, an example that is neither a card nor a
study folder, a guard whose file or command is not in the repo, and wording the owner's pages do not use. The counts are
capped (:data:`COUNTS`): a new mistake of a known kind updates its entry instead of adding one.

The full page, with every finding of the 2026-12-23 check: ``knowledge/studies/2026-12-23_audit_all_experiments/``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

import yaml

from knowledge.shared.page_look import FONT, INK, LINK

ROOT = Path(__file__).resolve().parents[2]
FILE = "alpha_research/research/lessons.yaml"
CARDS = "knowledge/reports/IDEAS.md"
CARD_NAMES = "alpha_research/research/cards_zh.yaml"
CHARTER_ZH = "alpha_research/research/methodology_zh.yaml"
STUDIES = "knowledge/studies"

SECTIONS = ("mistakes", "markets", "work")
#: fewest and most entries of each section; a list that only grows is not read
COUNTS = {"mistakes": (12, 20), "markets": (6, 10), "work": (5, 8)}
ID = {
    "mistakes": re.compile(r"E-\d\d"),
    "markets": re.compile(r"K-\d\d"),
    "work": re.compile(r"W-\d\d"),
}
#: the longest a text may be, in characters
LIMITS = {
    "zh_title": 20,
    "zh_what": 170,
    "zh_touched": 110,
    "zh_found": 70,
    "zh_guard": 90,
    "zh_blind": 60,
    "zh_use": 90,
    "evidence": 40,
}
TEXTS = {
    "mistakes": (
        "zh_title",
        "zh_what",
        "zh_touched",
        "zh_found",
        "zh_guard",
        "zh_blind",
    ),
    "markets": ("zh_title", "zh_what", "zh_use", "evidence"),
    "work": ("zh_title", "zh_what"),
}
KEYS = {
    "mistakes": {"id", "group", "first_seen", "last_seen", "guard", "covers", "rule"}
    | {"examples", *TEXTS["mistakes"]},
    "markets": {"id", "examples", *TEXTS["markets"]},
    "work": {"id", "because", *TEXTS["work"]},
}
#: how far a guard reaches -> what the page says; no guard is :data:`NO_GUARD`
COVERS = {"all": "有检查", "part": "只防住一部分"}
NO_GUARD = "还没有检查"
#: wording the owner's pages do not use: 通过 is kept for what can go into the pool
REFUSED = {
    "通过": re.compile("通过"),
    "a long dash": re.compile("[—–]"),
    "a ticket number": re.compile(r"\b(?:G|DX|PP-)\d{2,}\b"),
}
CARD = re.compile(r"IDEA-\d{3,}")
_COMMAND = re.compile(r"python -m ([\w.]+)((?: [\w-]+)*)$")


def load(root: Path = ROOT) -> dict:
    return yaml.safe_load((root / FILE).read_text(encoding="utf-8"))


def card_ids(root: Path = ROOT) -> set:
    return set(
        re.findall(
            r'<a id="(idea-\d+)"', (root / CARDS).read_text(encoding="utf-8").lower()
        )
    )


def example_exists(name: str, root: Path, cards: set) -> bool:
    if CARD.fullmatch(name):
        return name.lower() in cards
    return bool(name) and "/" not in name and (root / STUDIES / name).is_dir()


def guard_problem(guard: str, root: Path) -> Optional[str]:
    """What is wrong with one guard: its file, module or sub-command is not in the repo."""
    if not guard.startswith("python"):
        return None if (root / guard).is_file() else f"no file {guard}"
    found = _COMMAND.match(guard)
    if not found:
        return f"not of the form `python -m module sub-command`: {guard}"
    base = root / found[1].replace(".", "/")
    if base.with_suffix(".py").is_file():
        code = base.with_suffix(".py").read_text(encoding="utf-8")
    elif (base / "__main__.py").is_file():
        code = "\n".join(p.read_text(encoding="utf-8") for p in base.rglob("*.py"))
    else:
        return f"no module {found[1]}"
    for word in found[2].split():
        named = word if word.startswith("-") else rf"[\"']{re.escape(word)}[\"']"
        if not re.search(named, code):
            return f"{found[1]} has no `{word}`"
    return None


def _text_problems(entry: Mapping[str, Any], section: str) -> List[str]:
    out = []
    for key in TEXTS[section]:
        text = entry.get(key)
        if not isinstance(text, str) or not text.strip():
            out.append(f"{key} is missing")
            continue
        if len(text) > LIMITS[key]:
            out.append(f"{key} has {len(text)} characters, at most {LIMITS[key]}")
        out += [f"{key} holds {n}" for n, rx in REFUSED.items() if rx.search(text)]
    return out


def _dates_problem(first: Any, last: Any) -> Optional[str]:
    for day in (first, last):
        if not isinstance(day, dt.date) or isinstance(day, dt.datetime):
            return f"not a date: {day!r}"
    return "last_seen is before first_seen" if last < first else None


def _mistake_problems(e: Mapping[str, Any], groups: Mapping, rules: set, root: Path):
    out = []
    if e.get("group") not in groups:
        out.append(f"group {e.get('group')!r} is not in groups")
    dates = _dates_problem(e.get("first_seen"), e.get("last_seen"))
    if dates:
        out.append(dates)
    if e.get("rule") is not None and e["rule"] not in rules:
        out.append(f"rule {e['rule']!r} is not a charter principle")
    guard = e.get("guard")
    if "guard" not in e:
        out.append("guard is missing (null when nothing stops it yet)")
    elif guard is None:
        if "covers" in e:
            out.append("covers without a guard")
    elif not isinstance(guard, list) or not guard:
        out.append("guard is a list of commands or files, or null")
    else:
        out += [p for g in guard if (p := guard_problem(str(g), root))]
        if e.get("covers") not in COVERS:
            out.append("a guard needs covers: all or part")
    return out


def problems(data: Any, root: Path = ROOT) -> List[str]:
    """Every problem of the record, one line each; empty when it is sound."""
    if not isinstance(data, dict) or data.get("schema") != "lessons/1":
        return ["schema is not lessons/1"]
    groups = data.get("groups") or {}
    charter = yaml.safe_load((root / CHARTER_ZH).read_text(encoding="utf-8"))
    rules = {k for k in charter["entries"] if re.fullmatch(r"P\d+", k)}
    cards, out, seen = card_ids(root), [], set()
    for section in SECTIONS:
        entries = data.get(section) or []
        low, high = COUNTS[section]
        if not low <= len(entries) <= high:
            out.append(f"{section}: {len(entries)} entries, {low} to {high} allowed")
        for e in entries:
            name = str(e.get("id"))
            found = []
            if not ID[section].fullmatch(name):
                found.append("the id has the wrong form")
            if name in seen:
                found.append("the id is used twice")
            seen.add(name)
            found += [f"unknown key {k}" for k in sorted(set(e) - KEYS[section])]
            found += _text_problems(e, section)
            if section == "mistakes":
                found += _mistake_problems(e, groups, rules, root)
            if section == "work":
                known = {m.get("id") for m in data.get("mistakes") or []}
                because = e.get("because") or []
                found += [f"no mistake {b}" for b in because if b not in known]
                if not because:
                    found.append("because is empty")
            else:
                examples = e.get("examples") or []
                if not examples:
                    found.append("examples is empty")
                found += [
                    f"no card or study {x}"
                    for x in examples
                    if not example_exists(str(x), root, cards)
                ]
            out += [f"{name}: {p}" for p in found]
    names = data.get("studies") or {}
    shown = {
        x
        for s in ("mistakes", "markets")
        for e in data.get(s) or []
        for x in e.get("examples") or []
        if not CARD.fullmatch(str(x))
    }
    out += [f"study {x} has no Chinese name" for x in sorted(shown - set(names))]
    out += [f"study {x} is named but not used" for x in sorted(set(names) - shown)]
    used = {m.get("group") for m in data.get("mistakes") or []}
    out += [f"group {g} has no mistake" for g in groups if g not in used]
    return out


# ------------------------------------------------------------------------------------------------------------- the page

CSS = f"""
*{{box-sizing:border-box}}
body{{font-family:{FONT};color:{INK};background:#fff;max-width:1080px;margin:0 auto;padding:20px 20px 60px;font-size:16px;line-height:1.75}}
h1{{font-size:26px;line-height:1.35;margin:10px 0 6px}}
h2{{font-size:21px;margin:44px 0 8px;border-bottom:2px solid #c9d2dc;padding-bottom:6px}}
h3{{font-size:17px;margin:28px 0 6px}}
p{{margin:8px 0}} a{{color:{LINK};text-underline-offset:3px}} a[href^="/topic/"]{{white-space:nowrap}}
.note{{color:#4b5764;font-size:14px}}
.box{{background:#eef2f6;padding:14px 20px;margin:16px 0}} .box ol{{margin:0;padding-left:22px}} .box li{{margin:7px 0}}
.wide{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:14.5px;line-height:1.65}}
th,td{{border-bottom:1px solid #d5dce3;padding:9px 12px 9px 0;text-align:left;vertical-align:top}}
th{{font-size:13.5px;color:#4b5764;border-bottom:2px solid #c9d2dc}}
.t{{font-weight:650}} .ex{{display:block;font-size:13px;color:#4b5764;margin-top:4px}}
.g{{display:inline-block;font-size:13px;font-weight:650;padding:0 7px;margin-right:4px}}
.g-all{{background:#d9eadf;color:#1c5232}} .g-part{{background:#f6e7c1;color:#6a4a00}} .g-none{{background:#f3d6d0;color:#8a2615}}
.item{{border-bottom:1px solid #d5dce3;padding:12px 0}} .item p{{margin:3px 0}}
@media(max-width:700px){{
 body{{padding:14px 14px 50px}} h1{{font-size:22px}} h2{{font-size:19px}} .box{{padding:12px 14px}}
 table.stack thead{{display:none}} table.stack,table.stack tbody,table.stack tr,table.stack td{{display:block;width:auto!important;max-width:none!important}}
 table.stack tr{{border-bottom:2px solid #c9d2dc;padding:10px 0}} table.stack td{{border:0;padding:3px 0}}
 table.stack td[data-h]::before{{content:attr(data-h);display:block;font-size:13px;font-weight:650;color:#4b5764}}
}}
"""


def esc(text: Any) -> str:
    return html.escape(str(text), quote=False)


def card_names(root: Path = ROOT) -> Dict[str, str]:
    data = yaml.safe_load((root / CARD_NAMES).read_text(encoding="utf-8"))
    return {k: v["zh"] for k, v in data.items()}


def card_link(card: str) -> str:
    return f'<a href="/topic/{card}">{card}</a>'


def study_link(folder: str, name: str, root: Path = ROOT) -> str:
    """A study's own report on the home page, under its Chinese name."""
    entry = yaml.safe_load(
        (root / STUDIES / folder / "study.yaml").read_text(encoding="utf-8")
    )
    return f'<a href="/repo/{STUDIES}/{folder}/{esc(entry["report"])}">{esc(name)}</a>'


def examples_html(names: Iterable[str], studies: Mapping[str, str]) -> str:
    return "、".join(
        card_link(n) if CARD.fullmatch(n) else study_link(n, studies[n]) for n in names
    )


def guard_tag(entry: Mapping[str, Any]) -> str:
    kind = entry.get("covers") if entry.get("guard") else "none"
    return f'<span class="g g-{kind}">{COVERS.get(kind, NO_GUARD)}</span>'


def mistakes_html(data: dict, counts: Optional[Mapping[str, int]] = None) -> str:
    """The table of mistakes, one per group. ``counts``: findings of the last full check per mistake id."""
    out, head = [], ("错在哪", "影响", "怎么发现的", "现在怎么防")
    widths = ("40%", "22%", "16%", "22%")
    for key, name in data["groups"].items():
        rows = []
        for e in (m for m in data["mistakes"] if m["group"] == key):
            n = "" if counts is None else f"这次复核 {counts.get(e['id'], 0)} 处。"
            days = f"{e['first_seen']} 第一次发现"
            if e["last_seen"] != e["first_seen"]:
                days += f"，最近一次 {e['last_seen']}"
            rows.append(
                f'<tr id="{e["id"]}"><td><span class="t">{esc(e["zh_title"])}</span><br>{esc(e["zh_what"])}'
                f'<span class="ex">{days}。例子：{examples_html(e["examples"], data["studies"])}</span></td>'
                f'<td data-h="{head[1]}">{n}{esc(e["zh_touched"])}</td>'
                f'<td data-h="{head[2]}">{esc(e["zh_found"])}</td>'
                f'<td data-h="{head[3]}">{guard_tag(e)}{esc(e["zh_guard"])}</td></tr>'
            )
        ths = "".join(f'<th style="width:{w}">{h}</th>' for h, w in zip(head, widths))
        out.append(
            f'<h3>{esc(name)}</h3><div class="wide"><table class="stack"><thead><tr>{ths}</tr></thead>'
            f"<tbody>{''.join(rows)}</tbody></table></div>"
        )
    return "".join(out)


def markets_html(data: dict) -> str:
    return "".join(
        f'<div class="item" id="{e["id"]}"><p class="t">{i}. {esc(e["zh_title"])}</p><p>{esc(e["zh_what"])}</p>'
        f'<p><b>怎么用：</b>{esc(e["zh_use"])}</p>'
        f'<p class="note">把握：{esc(e["evidence"])}。来自：{examples_html(e["examples"], data["studies"])}</p></div>'
        for i, e in enumerate(data["markets"], 1)
    )


def work_html(data: dict) -> str:
    titles = {m["id"]: m["zh_title"] for m in data["mistakes"]}

    def against(e: Mapping[str, Any]) -> str:
        return "；".join(f'<a href="#{b}">{esc(titles[b])}</a>' for b in e["because"])

    return "".join(
        f'<div class="item" id="{e["id"]}"><p class="t">{i}. {esc(e["zh_title"])}</p><p>{esc(e["zh_what"])}</p>'
        f'<p class="note">针对：{against(e)}</p></div>'
        for i, e in enumerate(data["work"], 1)
    )


def document(title: str, body: str, css: str = "") -> str:
    return (
        '<!doctype html>\n<html lang="zh"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{esc(title)}</title><style>{CSS}{css}</style></head>\n<body>{body}</body></html>\n"
    )


def page(data: dict) -> str:
    return document(
        "犯过的错误和学到的东西",
        "<h1>犯过的错误和学到的东西</h1>"
        f"<h2>犯过的错误</h2>{mistakes_html(data)}<h2>学到的（市场）</h2>{markets_html(data)}"
        f"<h2>以后怎么做</h2>{work_html(data)}",
    )


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m knowledge.shared.lessons")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="validate alpha_research/research/lessons.yaml")
    p = sub.add_parser("page", help="write the record alone as a Chinese page")
    p.add_argument("out", type=Path)
    args = ap.parse_args(None if argv is None else list(argv))
    data = load()
    found = problems(data)
    for line in found:
        print(line, file=sys.stderr)
    if found:
        return 1
    if args.cmd == "page":
        args.out.write_text(page(data), encoding="utf-8")
        print(args.out)
    else:
        print("lessons OK: " + ", ".join(f"{len(data[s])} {s}" for s in SECTIONS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
