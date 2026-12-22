"""Check the built G244 page: every number of the conclusion box and the "说明什么" lines against data/results.json.

2026-12-22, researcher session rf-team-g160-bond-state (Claude). Reads the page and the JSON again; shares no code with the
builder. Two checks: (1) each tagged number equals the saved value, shown the stated way; (2) no number in those lines is
untagged, apart from the fixed ones of the definitions listed below. Exit 1 on any mismatch or unexplained number.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_currency-carry/check_page.py
"""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
PAGE = DATA / "2026-12-22_IDEA-067_货币利差_数据探索.html"

#: numbers that are definitions, not results
FIXED = [
    r"\b(19|20)\d\d(-\d\d){0,2}( ?年)?( ?\d+ ?月)?",  # years and dates
    r"\d+ ?到 ?\d+ ?月|\d+[–-]\d+ 月|\d+ ?月",  # calendar months
    r"每年 2%|不低于 2%",  # the line of link (a), set before the data
    r"最差的? ?5% ",  # the worst-day cut, a definition
    r"最差的 5%",
    r"12 个月",  # momentum definition
    r"100",  # rebased level
    r"第 \d+ 节",
]


def saved(path: str):
    x = json.loads((DATA / "results.json").read_text())
    for k in path.split("."):
        x = x[int(k)] if isinstance(x, list) else x[k]
    return x


class Lines(HTMLParser):
    """Collect the text of the conclusion box and each "说明什么" paragraph, and every tagged number."""

    def __init__(self):
        super().__init__()
        self.stack: list = []
        self.lines: list = []  # [kind, text without tagged numbers]
        self.numbers: list = []  # [attrs, shown]
        self.open = None
        self.span = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.open is None and a.get("class") in ("means", "box"):
            self.open = [a["class"], ""]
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
            self.open[1] += " □ " if self.span is not None else data


def main() -> int:
    page = re.sub(r"<script[\s\S]*?</script>", "", PAGE.read_text())
    p = Lines()
    p.feed(page)
    bad = []
    for attrs, shown in p.numbers:
        x = saved(attrs["data-src"]) * float(attrs["data-scale"])
        want = format(x, attrs["data-fmt"]) + attrs["data-unit"]
        if want != shown:
            bad.append(
                f"{attrs['data-src']}: page shows {shown}, saved value is {want}"
            )
    loose = []
    for kind, stripped in p.lines:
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
