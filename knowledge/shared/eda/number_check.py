"""Check the numbers an exploration page's reading lines print against the saved results (G245, 2026-12-22).

An exploration page (探索分析报告) is built from saved results, but its "说明什么" lines and summary lines are partly
typed by hand, and a hand-typed number can drift from its chart. This module reads the built page, takes every
number in those lines and asks for its key: a value of the saved results, a value the page's own tables show, or a
constant with the reason it is not a result. It fails when a number has no key, a key's number is gone from the line,
or a key, rounded as the line prints it, gives another number.

A study folder keeps its keys in a ``claims.py`` (``CLAIMS = {line id: [K(...), F(...), C(...)]}``) and calls
``main(page, claims, data)``. Line ids: ``top N`` (the N-th paragraph or bullet of the page's first ``div.box``),
the label of a table or figure (``表 3.2``, ``图 4.1``) for its "说明什么" line, ``finding N`` for the N-th row of the
section-8 findings table. Lines from ``<h2 id="s1">`` to the first section in ``stop_at`` are read, so a carried-over
section can be left out.

Example: the line "ANGL 的日超额峰度 48、偏度 -2.2" needs two entries,
``K("48", "s3.dist_daily_common[ANGL].excess_kurtosis")`` and ``K("-2.2", "s3.dist_daily_common[ANGL].skew")``;
48.47 rounded to no decimal is 48, so the line passes; if the page said 46, the check would fail.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, Iterable, List

# Taken out of a line before its numbers are read: ids with digits, references, dates, years, calendar months.
SKIP = [
    r"IDEA-\d+",
    r"[A-Z][A-Z0-9]*\d[A-Z0-9]*",
    r"(?:表|图) ?\d+\.\d+(?:[–、] ?\d+\.\d+)*",
    r"第 ?\d+(?:–\d+)? ?节",
    r"\d+\.\d+ ?节",
    r"(?:19|20)\d\dQ\d",
    r"(?<!个)(?<!\d)\d{1,2}(?:–\d{1,2})? ?月(?: ?\d{1,2}(?:–\d{1,2})? ?日)?",
    r"(?:19|20)\d\d-\d\d(?:-\d\d)?(?: 到 \d\d-\d\d)?",
    r"(?:19|20)\d\d(?:–(?:19|20)?\d\d)?(?= ?年|[–、，）)]|$| )",
    r"(?:19|20)\d\d(?=–)",
]
NUM = re.compile(r"(?<![\w.])[−+\-]?\d[\d,]*(?:\.\d+)?%?")


# ------------------------------------------------------------------------------------------------- reading the page
def text_of(html: str) -> str:
    t = re.sub(r"<[^>]+>", "", html)
    return re.sub(r"\s+", " ", t.replace("&gt;", ">").replace("&lt;", "<")).strip()


def tokens(text: str) -> List[str]:
    """The numbers of a line as printed, after ids, references, dates, years and calendar months are taken out."""
    for pat in SKIP:
        text = re.sub(pat, " ", text)
    return NUM.findall(text)


def lines(html: str, stop_at: Iterable[str] = ("s7",)) -> Dict[str, str]:
    """{line id: text}: the top box, the "说明什么" lines from section 1 up to the first of ``stop_at``, the findings."""
    html = re.sub(r"<script[\s\S]*?</script>", "", html)
    html = re.sub(r'<section id="lead-note"[\s\S]*?</section>', "", html)
    out: Dict[str, str] = {}
    box = re.search(r'<div class="box">([\s\S]*?)</div>', html)
    if box:
        parts = re.findall(r"<(?:p|li)[^>]*>([\s\S]*?)</(?:p|li)>", box.group(1))
        for i, p in enumerate(parts, 1):
            out[f"top {i}"] = text_of(p)
    start = html.index('<h2 id="s1">')
    ends = [html.index(f'<h2 id="{s}">') for s in stop_at if f'<h2 id="{s}">' in html]
    body = html[start : min(ends) if ends else len(html)]
    for cap, means in re.findall(
        r"<p class='cap'>([^<]*)</p>[\s\S]*?<p class='means'><b>说明什么：</b>([\s\S]*?)</p>",
        body,
    ):
        out[cap.split("\u3000")[0]] = text_of(means)
    if '<h2 id="s8">' in html:
        s8 = html[html.index('<h2 id="s8">') :]
        s8 = s8[: s8.index("</table>")] if "</table>" in s8 else s8
        for i, row in enumerate(
            re.findall(r"<tr><td>\d+</td><td>([\s\S]*?)</td>", s8), 1
        ):
            out[f"finding {i}"] = text_of(row)
    return out


def cell(html: str, label: str, row: str, col: int) -> str:
    """The text of one cell of a table on the page: the row whose first cell starts with ``row``."""
    i = html.index(f"<p class='cap'>{label}\u3000")
    t = html[i : html.index("</table>", i)]
    for tr in re.findall(r"<tr>([\s\S]*?)</tr>", t):
        cells = [
            re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td>([\s\S]*?)</td>", tr)
        ]
        if cells and cells[0].startswith(row):
            return cells[col]
    raise KeyError(f"{label}: no row {row}")


def first_number(text: str) -> float:
    return float(re.search(r"\d+(?:\.\d+)?", text.replace(",", "")).group(0))


# ------------------------------------------------------------------------------------------------------- the keys
def get(data, path: str):
    """A value of nested saved results: ``s3.a.b``, a list step ``[x]`` picks the record whose ``index`` is x, ``[3]``
    the fourth record, ``[peak=2001-03]`` the record whose ``peak`` is 2001-03."""
    cur = data
    for part in re.findall(r"[^.\[\]]+|\[[^\]]+\]", path):
        if part.startswith("["):
            key = part[1:-1]
            if "=" in key:
                f, v = key.split("=", 1)
                cur = next(r for r in cur if str(r.get(f)) == v)
            elif key.lstrip("-").isdigit():
                cur = cur[int(key)]
            else:
                cur = next(r for r in cur if str(r.get("index")) == key)
        else:
            cur = cur[part]
    return cur


def K(printed: str, path: str, scale: float = 1.0):
    """A number that is a value of the saved results (scale 100 for a fraction printed in %)."""
    return (printed, "fn", lambda d, h: get(d, path), path, scale)


def F(printed: str, what: str, fn: Callable, scale: float = 1.0):
    """A number computed from the saved results or the page's tables: ``fn(data, html)``."""
    return (printed, "fn", fn, what, scale)


def C(printed: str, why: str):
    """A number that is not a result (a window, a level, a count chosen before the data), with the reason."""
    return (printed, "const", why)


def compare(printed: str, value, scale: float = 1.0) -> bool:
    """Is ``value * scale``, rounded to the decimals the line prints, the printed number?"""
    p = printed.replace("−", "-").replace(",", "").lstrip("+").rstrip("%")
    dec = len(p.split(".")[1]) if "." in p else 0
    v = float(value) * scale
    if v != v:
        return False
    return abs(round(v, dec) - float(p)) < 0.5 * 10 ** (-dec)


def run(html: str, claims: dict, data, stop_at: Iterable[str] = ("s7",)) -> List[str]:
    """The problems: numbers without an entry, entries whose number is gone, keys that give another number."""
    bad = []
    got = lines(html, stop_at)
    for lid, text in got.items():
        left = tokens(text)
        for e in claims.get(lid, []):
            printed = e[0]
            if printed not in left:
                bad.append(f"{lid}: entry {printed!r} is not a number of the line")
                continue
            left.remove(printed)
            if e[1] == "const":
                continue
            try:
                v = e[2](data, html)
            except (
                Exception
            ) as err:  # a key that does not resolve is a failure, never a pass
                bad.append(f"{lid}: {printed} -> {e[3]} does not resolve ({err!r})")
                continue
            if not compare(printed, v, e[4]):
                bad.append(
                    f"{lid}: prints {printed}, {e[3]} gives {float(v) * e[4]:.6g}"
                )
        for t in left:
            bad.append(f"{lid}: {t} has no key")
    for lid in claims:
        if lid not in got:
            bad.append(f"{lid}: no such line on the page")
    return bad


def main(
    html: str, claims: dict, data, list_only: bool = False, stop_at=("s7",)
) -> int:
    """Print the result; 0 when every number has its key and matches, 1 otherwise."""
    got = lines(html, stop_at)
    if list_only:
        for lid, text in got.items():
            print(f"## {lid}: {tokens(text)}\n   {text}")
        return 0
    bad = run(html, claims, data, stop_at)
    n = sum(len(tokens(t)) for t in got.values())
    if bad:
        print(f"FAIL: {len(bad)} problem(s) in {n} numbers")
        for b in bad:
            print("  " + b)
        return 1
    print(f"OK: {n} numbers in {len(got)} lines, each with its key")
    return 0
