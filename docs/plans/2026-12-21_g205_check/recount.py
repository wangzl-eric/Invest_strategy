"""G205: recount the numbers on PR #375's reading page from its own files and from git.

Run from the repo root on a checkout of the PR head:
    python docs/plans/2026-12-21_g205_check/recount.py [--ref HEAD]

Reads only files; writes nothing.
"""

import argparse
import collections
import csv
import re
import subprocess
from pathlib import Path

PLANS = Path("docs/plans")
INVENTORY = PLANS / "2026-12-21_reporting_inventory.csv"
MAPPING = PLANS / "2026-12-21_reporting_mapping.csv"
CHARTER = Path("alpha_research/research/REPORTING.md")
OUTSIDE = (
    "report style",
    "researcher manual",
    "lead's notes",
    "autopilot prompt",
    "this goal's brief",
)


def places(row: dict) -> list[str]:
    return [p.strip() for p in row["stated_in"].split(";") if p.strip()]


def git_lines(*args: str) -> list[str]:
    out = subprocess.run(["git", *args], check=True, capture_output=True, text=True)
    return out.stdout.splitlines()


def page_has(ref: str, path: str, pattern: str) -> bool:
    text = subprocess.run(
        ["git", "show", f"{ref}:{path}"], check=True, capture_output=True, text=True
    ).stdout
    return re.search(pattern, text) is not None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", default="HEAD")
    ref = parser.parse_args().ref

    inv = list(csv.DictReader(INVENTORY.open(encoding="utf-8")))
    mapping = list(csv.DictReader(MAPPING.open(encoding="utf-8")))
    live = [r for r in inv if r["status"] != "superseded"]
    n_places = [len(places(r)) for r in live]
    print(
        "inventory rows", len(inv), dict(collections.Counter(r["status"] for r in inv))
    )
    print("in force or contradicted", len(live))
    print("no check", sum(r["check"] == "no check" for r in live))
    print(
        "only outside the repo",
        sum(all(p.startswith(OUTSIDE) for p in places(r)) for r in live),
    )
    print(
        "in 2+ places",
        sum(n >= 2 for n in n_places),
        "in 3+",
        sum(n >= 3 for n in n_places),
        "max",
        max(n_places),
    )
    print("no DX id", sum(not re.search(r"DX\d", r["source"]) for r in live))
    print("mapping", dict(collections.Counter(r["goes_to"] for r in mapping)))
    print("ids match", [r["id"] for r in inv] == [r["id"] for r in mapping])

    text = CHARTER.read_text(encoding="utf-8")
    lines = re.findall(r"^- \*\*([A-Z]{2}-\d+)\*\*(.*)$", text, re.M)
    print("principles", len(re.findall(r"^\*\*R\d\.", text, re.M)), "lines", len(lines))
    print("lines without a check", sum("**no check**" in body for _, body in lines))

    pages = [
        p for p in git_lines("ls-tree", "-r", "--name-only", ref) if p.endswith(".html")
    ]
    real = [p for p in pages if "template" not in p]
    for name, group in (("all html", pages), ("without templates", real)):
        how = sum(page_has(ref, p, "怎么看|怎么读") for p in group)
        means = sum(page_has(ref, p, "说明什么") for p in group)
        print(f"{name}: {len(group)} pages, {how} with 怎么看/怎么读, {means} with 说明什么")


if __name__ == "__main__":
    main()
