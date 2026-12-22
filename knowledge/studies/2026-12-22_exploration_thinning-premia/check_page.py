"""Check the built G249 page: every number of the conclusion box and the "说明什么" lines against data/results.json.

2026-12-22, researcher spare-1 (Claude). Reads the page and the JSON again; shares no code with the builder.
Two checks: (1) each tagged number equals the saved value, shown the stated way; (2) no number in those lines is
untagged, apart from the fixed ones of the definitions listed below. Exit 1 on any mismatch or unexplained number.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_thinning-premia/check_page.py
"""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
PAGE = DATA / "2026-12-22_哪些溢价在变薄_数据探索.html"

#: numbers that are definitions, not results
FIXED = [
    r"\b(19|20)\d\d(-\d\d){0,2}",  # years and dates
    r"\b\d\d-\d\d\b",  # month-day
    r"(19|20)\d\d ?年",
    r"\(a\)|\(b\)|\(c\)|\(d\)",
    r"97 个预测因子|26%|58%",  # the outside base rate, quoted from the abstract
    r"夏普 0\.4|五年|60 个月|21 个交易日|12 个月",  # definitions
    r"两个标准误|两倍标准误|一个标准误",
    r"第 \d+ 节|表 \d|图 \d",
    r"五个|四个|六个|三个|两个|一个",
    r"不到 2|到 2",  # the line the gate draws
    r"\d+ ?月|\d+ ?日",  # calendar days of the issuer page
    r"\b05[0-9]\b|\b07[0-9]\b|\b08[0-9]\b",  # card ids
    r"\bt\b ?[−-]?\d",  # filled below if needed
]


def saved(path: str):
    x = json.loads((DATA / "results.json").read_text())
    parts, i = path.split("."), 0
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
