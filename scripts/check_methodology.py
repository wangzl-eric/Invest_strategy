#!/usr/bin/env python3
"""Check the two charters, research methodology (DX157) and reporting (DX166): short, sourced, free of numbers.

``python3 scripts/check_methodology.py [FILE ...]`` exits 1 and prints one line per problem; with no file it
checks both. It refuses:

- a file or a line over its length limit;
- more principles, definitions, stage lines or lines without a check than the limits allow. The limits
  hold no slack for these counts, so a new rule has to replace or merge an old one;
- a glossary or stage line without an id, a source (decision ids or "no decision row") and a check
  (or "no check"); a principle without its *Why:* and *Case:* lines;
- a ``[cfg: key]`` that is not in ``factory_config.yaml``, a repo path or ``python -m`` module that does
  not exist;
- a number in a principle's sentence, a definition or a stage line: values belong in the config. Cases
  and examples may carry numbers;
- a "Proposed:" line that does not also say what is in force today, that it waits for the owner, and
  which open question it belongs to.

It cannot see a number written as a word, a rule restated elsewhere in other words, or whether a
decision id exists.

2026-12-20 (G180), 2026-12-21 the reporting charter (G194). Not wired into ``.pre-commit-config.yaml``; both sets
of limits are the owner's to set.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHARTER = ROOT / "alpha_research/research/METHODOLOGY.md"
REPORTING = ROOT / "alpha_research/research/REPORTING.md"
CONFIG = ROOT / "alpha_research/research/factory/factory_config.yaml"

# Owner-only. Proposed from the draft of 2026-12-20: counts at the draft's own, words with about 4% of slack.
LIMITS = {
    "words": 3800,  # the whole file
    "line_words": 115,  # one glossary or stage line
    "principles": 10,
    "definitions": 18,
    "stage_lines": 27,
    "lines_without_check": 13,
}
# The reporting charter: proposed from the draft of 2026-12-21 in the same way. It defines no terms of its own.
REPORTING_LIMITS = {
    "words": 2010,
    "line_words": 80,
    "principles": 7,
    "definitions": 0,
    "stage_lines": 21,
    "lines_without_check": 11,
}

TRAILER = r"\*\((?P<source>[^·]+) · (?P<check>.+?)(?: · open: (?P<open>[OQ]\d+(?:, [OQ]\d+)*))?\)\*$"
DEFINITION = re.compile(
    r"^- \*\*(?P<id>GL-\d+) [^*]+\.\*\* (?P<text>.+?) \*Example:\* .+? " + TRAILER
)
STAGE_LINE = re.compile(
    r"^- \*\*(?P<id>(?P<stage>[A-Z]{2})-\d+)\*\* (?P<text>.+?) " + TRAILER
)
STAGE_HEAD = re.compile(r"^## .+ \((?P<code>[A-Z]{2})\)$")
PRINCIPLE = re.compile(r"^\*\*(?P<id>[PR]\d+)\. (?P<text>.+)\*\*$")
SOURCE = re.compile(r"^(no decision row|D[A-Z]?\d+(, D[A-Z]?\d+)*)$")
CJK = re.compile(r"[\u3400-\u9fff]")
POINTER = re.compile(r"\[(cfg|no key): ([^\]]+)\]")
MODULE = re.compile(r"python -m ([\w.]+)")
# Names that hold digits without being a value: an idea, a decision, a principle, the benchmark.
NAME = re.compile(r"\bIDEA-\d+\b|\bD[A-Z]?\d+\b|\b[PR]\d+\b|\b60/40\b")


def count_words(text: str) -> int:
    """Words, with every Chinese character counted as one."""
    return len(CJK.findall(text)) + len(CJK.sub(" ", text).split())


def has_key(config: dict, dotted: str) -> bool:
    node = config
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def has_number(text: str) -> bool:
    """A digit outside code, pointers and names."""
    return bool(
        re.search(r"\d", NAME.sub("", POINTER.sub("", re.sub(r"`[^`]*`", "", text))))
    )


def missing_references(text: str, root: Path) -> list[str]:
    """Repo paths and ``python -m`` modules named in backticks that do not exist."""
    missing = []
    for code in re.findall(r"`([^`]+)`", text):
        module = MODULE.search(code)
        if module:
            path = root / module[1].replace(".", "/")
            if not (path.is_dir() or path.with_suffix(".py").is_file()):
                missing.append(f"no such module in the repo: {module[1]}")
        elif "/" in code and " " not in code and not (root / code).exists():
            missing.append(f"no such path in the repo: {code}")
    return missing


def _check_line(match: re.Match, config: dict, limits: dict, line: str) -> list[str]:
    line_id, problems = match["id"], []
    if not SOURCE.match(match["source"]):
        problems.append(
            f"{line_id}: source is neither decision ids nor 'no decision row': {match['source']!r}"
        )
    if match["check"] != "**no check**" and not match["check"].startswith("check: "):
        problems.append(f"{line_id}: names no check and does not say **no check**")
    if count_words(line) > limits["line_words"]:
        problems.append(
            f"{line_id}: {count_words(line)} words, limit {limits['line_words']}"
        )
    for kind, keys in POINTER.findall(match["text"]):
        for key in keys.split(";"):
            if kind == "cfg" and not has_key(config, key.strip()):
                problems.append(
                    f"{line_id}: no such key in factory_config.yaml: {key.strip()}"
                )
    if has_number(match["text"]):
        problems.append(
            f"{line_id}: a number in the text; put the value in factory_config.yaml and point to it"
        )
    if "Proposed:" in match["text"]:
        waits = (
            "In force today:" in match["text"]
            and "Waiting for the owner." in match["text"]
        )
        if not (waits and match["open"]):
            problems.append(
                f"{line_id}: a proposal needs 'In force today:', 'Waiting for the owner.' and 'open:'"
            )
    return problems


def check(
    text: str, config: dict, root: Path = ROOT, limits: dict | None = None
) -> list[str]:
    limits = limits or LIMITS
    problems: list[str] = []
    section, ids, stages = None, set(), set()
    counts = {
        "principles": 0,
        "definitions": 0,
        "stage_lines": 0,
        "lines_without_check": 0,
    }
    lines = re.sub(r"<!--.*?-->", "", text, flags=re.S).splitlines()

    for number, line in enumerate(lines, 1):
        if line.startswith("## "):
            head = STAGE_HEAD.match(line)
            section = head["code"] if head else line[3:].strip()
            if head and section in stages:
                problems.append(f"stage {section} appears twice")
            stages.add(section)
            continue
        principle = PRINCIPLE.match(line)
        if principle:
            counts["principles"] += 1
            if section != "Principles":
                problems.append(
                    f"{principle['id']}: a principle outside the Principles section"
                )
            if has_number(principle["text"]):
                problems.append(f"{principle['id']}: a number in the principle")
            following = lines[number : number + 2]
            if not (
                len(following) == 2
                and following[0].startswith("*Why:* ")
                and following[1].startswith("*Case:* ")
            ):
                problems.append(
                    f"{principle['id']}: needs a *Why:* line and a *Case:* line right under it"
                )
            continue
        if not line.startswith("- **") or section in (
            None,
            "Principles",
            "Not in this file",
        ):
            if section == "Glossary" or STAGE_HEAD.match(f"## x ({section})"):
                if line.strip():
                    problems.append(
                        f"line {number}: not a line with id, source and check: {line[:60]!r}"
                    )
            continue

        match = (
            DEFINITION.match(line) if section == "Glossary" else STAGE_LINE.match(line)
        )
        if not match:
            problems.append(
                f"line {number}: not a line with id, source and check: {line[:60]!r}"
            )
            continue
        if match["id"] in ids:
            problems.append(f"{match['id']}: the id is used twice")
        ids.add(match["id"])
        if section == "Glossary":
            counts["definitions"] += 1
        else:
            counts["stage_lines"] += 1
            if match["stage"] != section:
                problems.append(f"{match['id']}: stands on the page of stage {section}")
        counts["lines_without_check"] += match["check"] == "**no check**"
        problems += _check_line(match, config, limits, line)

    problems += missing_references(text, root)
    counts["words"] = count_words(text)
    for name in (
        "words",
        "principles",
        "definitions",
        "stage_lines",
        "lines_without_check",
    ):
        if counts[name] > limits[name]:
            what = name.replace("_", " ")
            problems.append(
                f"{what}: {counts[name]}, limit {limits[name]}; replace or merge an old one"
            )
    for name in ("principles", "definitions", "stage_lines"):
        if limits[name] and not counts[name]:
            problems.append(f"no {name.replace('_', ' ')} found")
    return problems


def main(argv: list[str]) -> int:
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    found = False
    for path in [Path(a) for a in argv] or [CHARTER, REPORTING]:
        limits = REPORTING_LIMITS if path.name == REPORTING.name else LIMITS
        problems = check(path.read_text(encoding="utf-8"), config, limits=limits)
        for problem in problems:
            print(f"FAIL  {path.name}: {problem}")
        if not problems:
            print(
                f"OK    {path.name}: within its limits, every line sourced, every pointer live"
            )
        found = found or bool(problems)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
