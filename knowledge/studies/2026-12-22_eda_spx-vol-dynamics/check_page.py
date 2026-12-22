"""Check the built G251 page: every number of the conclusion box and the "说明什么" lines against the saved JSON.

2026-12-22, researcher bond-state (Claude). Reads the page and the JSON again; shares no code with the builder.
Two checks: (1) each tagged number equals the saved value, shown the stated way; (2) no number in those lines is
untagged, apart from the fixed ones of the definitions (windows, thresholds, dates, card ids) listed below.
Exit 1 on any mismatch or unexplained number.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-22_eda_spx-vol-dynamics/check_page.py
"""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
PAGE = Path.home() / "PA Investment" / "研究报告" / "2026-12-22_标普500_隐含与已实现波动_数据探索.html"

#: numbers that are definitions, not results
FIXED = [
    r"\b(19|20)\d\d(-\d\d){0,2}",  # years and dates
    r"\b\d\d-\d\d\b",  # month-day
    r"\b\d{1,2} ?月( ?\d{1,2} ?日)?",
    r"30 ?天",
    r"21 ?(个交易日|天)",
    r"25-delta",
    r"跌 3% 以上",
    r"涨 3% 以上",
    r"跌 1%",
    r"涨 1%",
    r"升 1 点",
    r"标普 500",
    r"IDEA-\d{3}",
    r"表 \d+\.\d+",
    r"第 [\d、]+ 节",
    r"Baa − 10",
    r"10 年",
    r"0 在|在 0 ",
    r"最差 5%",  # the tail the tables define
    r"60 天",  # the event window
    r"前 (3|12) 个月",  # the offsets the line names
]


def saved(path: str):
    if "|-|" in path:
        a, b = path.split("|-|")
        return saved(a) - saved(b)
    head, rest = path.split(".", 1)
    x = json.loads((DATA / f"{head}.json").read_text())
    parts, i = rest.split("."), 0
    while i < len(parts):
        if isinstance(x, list):
            x, i = x[int(parts[i])], i + 1
            continue
        for j in range(len(parts), i, -1):
            k = ".".join(parts[i:j])
            if k in x:
                x, i = x[k], j
                break
        else:
            raise KeyError(path)
    return x


class Lines(HTMLParser):
    """Collect the text of the conclusion box and each "说明什么" paragraph, and every tagged number."""

    def __init__(self):
        super().__init__()
        self.stack: list = []
        self.lines: list = []  # [kind, text without tagged numbers, full text]
        self.numbers: list = []  # [attrs, shown]
        self.open = None
        self.span = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.open is None and (a.get("class") in ("means", "box")):
            self.open = [a["class"], "", ""]
            self.stack = [tag]
        elif self.open is not None and tag not in ("br", "img"):
            self.stack.append(tag)
        if tag == "span" and "data-src" in a:
            self.span = [a, ""]

    def handle_endtag(self, tag):
        if tag == "span" and self.span is not None:
            self.numbers.append(self.span)
            self.span = None
        if self.open is not None and self.stack and tag == self.stack[-1]:
            self.stack.pop()
            if not self.stack:
                self.lines.append(self.open)
                self.open = None

    def handle_data(self, data):
        if self.span is not None:
            self.span[1] += data
        if self.open is not None:
            self.open[2] += data
            self.open[1] += " □ " if self.span is not None else data


def main() -> int:
    page = PAGE.read_text()
    page = re.sub(r"<script[\s\S]*?</script>", "", page)
    p = Lines()
    p.feed(page)
    bad = []
    for attrs, shown in p.numbers:
        x = saved(attrs["data-src"]) * float(attrs["data-scale"])
        x = abs(x) if attrs["data-abs"] == "1" else x
        want = format(x, attrs["data-fmt"]) + attrs["data-unit"]
        if want != shown:
            bad.append(
                f"{attrs['data-src']}: page shows {shown}, saved value is {want}"
            )
    loose = []
    for kind, stripped, full in p.lines:
        t = stripped
        for pat in FIXED:
            t = re.sub(pat, " ", t)
        for m in re.finditer(r"[+−-]?\d+(\.\d+)?%?", t):
            loose.append(
                f"[{kind}] {m.group(0)} in: …{t[max(0, m.start() - 30):m.end() + 20].strip()}…"
            )
    print(
        f"{len(p.lines)} lines checked, {len(p.numbers)} tagged numbers, {len(bad)} mismatches, {len(loose)} untagged numbers"
    )
    for x in bad + loose:
        print("  ", x)
    return 1 if bad or loose else 0


if __name__ == "__main__":
    sys.exit(main())
