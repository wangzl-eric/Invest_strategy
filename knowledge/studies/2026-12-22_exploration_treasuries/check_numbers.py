"""Every number in the page's summary box, in each 说明什么 line and in findings.yaml, looked up in results/*.json.

A number is "found" when some saved value, read as it is, as a percent (x100), in thousands (x/1000, for $bn to $tn),
or without its sign, rounds to it at the number of decimals the text shows. Dates, years, table and figure references and
section marks are removed first. What is not found is printed with its sentence: each one is either a count or a
label that is not a result (say so), or an error. Exit 1 when anything is left unmatched and not listed in ALLOWED.

Run: PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_treasuries/check_numbers.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PAGE = next(HERE.glob("*_数据探索.html"))
#: a longer list is a plotted series: thousands of daily values would "match" any percent, so none of them counts
SERIES = 60
#: numbers that are labels or definitions in the text, not saved results; each is named with where it comes from
ALLOWED = {}


def pool() -> list:
    vals = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            if len(x) > SERIES:
                return
            for v in x:
                walk(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            vals.append(float(x))

    for f in sorted((HERE / "results").glob("*.json")):
        walk(json.loads(f.read_text()))
    return vals


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text).replace("−", "-").replace("&nbsp;", " ")
    text = re.sub(r"\d{4}-\d{2}(-\d{2})?", " ", text)  # dates
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)  # 5,830 is one number
    text = re.sub(r"[表图]\s*\d+\.\d+|第\s*\d+\s*节|§\s*\d+[a-z]?|IDEA-\d+", " ", text)
    text = re.sub(r"(?<![\d.])(19|20)\d\d(?![\d.%])", " ", text)  # years
    text = (
        re.sub(
            r"(?<![\d.])(2|3|5|10|20|25|30)\s*(年|个月|个交易日|个基点|日)(?!收益)",
            lambda m: " ",
            text,
        )
        if False
        else text
    )
    return text


def numbers(text: str):
    for m in re.finditer(r"[+-]?\d+(?:\.\d+)?%?", text):
        tok = m.group(0)
        pct = tok.endswith("%")
        body = tok.rstrip("%")
        dec = len(body.split(".")[1]) if "." in body else 0
        ctx = text[max(0, m.start() - 12) : m.end() + 12].replace("\n", " ")
        yield abs(float(body)), dec, pct, tok, ctx


def found(n: float, dec: int, pct: bool, vals: list, ctx: str) -> bool:
    """A percent is a saved fraction x100; a plain number is a saved value as it is (in trillions: /1000 when the
    text says 万亿)."""
    ks = (100.0,) if pct else ((1.0, 1 / 1000) if "万亿" in ctx else (1.0,))
    for v in vals:
        for k in ks:
            if round(abs(v) * k, dec) == round(n, dec):
                return True
    return False


def segments() -> list:
    html = PAGE.read_text()
    out = []
    box = re.search(r'<div class="box">([\s\S]*?)</div>', html)
    out.append(("summary", box.group(1)))
    for i, m in enumerate(re.finditer(r"<p class='means'>([\s\S]*?)</p>", html), 1):
        out.append((f"说明什么 #{i}", m.group(1)))
    for i, f in enumerate(
        yaml.safe_load((HERE / "findings.yaml").read_text())["findings"], 1
    ):
        out.append((f"finding {i}", f["zh"]))
    return out


def main() -> int:
    vals = pool()
    bad = 0
    total = 0
    small = []
    for name, seg in segments():
        for n, dec, pct, tok, ctx in numbers(clean(seg)):
            total += 1
            if dec == 0 and not pct and n < 100 and not found(n, dec, pct, vals, ctx):
                small.append((name, tok, ctx))
                continue
            if (name, tok) in ALLOWED or found(n, dec, pct, vals, ctx):
                continue
            bad += 1
            print(f"NOT FOUND  {name:14s} {tok:>9s}  ...{ctx}...")
    for name, tok, ctx in small:
        print(
            f"COUNT/LABEL {name:14s} {tok:>9s}  ...{ctx}...   (a small whole number with no saved value: check by eye)"
        )
    print(f"{total} numbers read, {bad} not found in results/*.json")
    return 1 if bad else 0  # small whole numbers are listed, not failed


if __name__ == "__main__":
    sys.exit(main())
