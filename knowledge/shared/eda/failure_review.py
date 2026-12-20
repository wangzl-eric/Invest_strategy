"""The failure review an EDA owes before it may recommend ``close`` (owner, 2026-12-13; G132).

A failed check is where the work on an idea starts. From card :data:`REQUIRED_FROM` on, an
``eda.md`` whose section 8 says ``Recommendation: close`` needs three headed sections with
text in them, and a comparison of the choices the hypothesis fixed by assumption:

* ``### Where it failed``    the link of the chain and the number that decided it;
* ``### Why, in the data``   case by case, what tells the failures from the successes;
* ``### What to add``        one to three refined hypotheses, or why none exists;
* ``### Scope comparison``   a table of the same events across the alternatives (at least two
  rows), or the line ``Scope comparison: not applicable - <why>``.

:func:`problems` is called by the EDA gate, so ``python -m knowledge.shared.eda check`` and
``python -m alpha_research.lead deliverable <card> --level eda`` both refuse a bare close. The
check reads the form only. Whether the diagnosis is right is judged by the lead. How to do the
review: ``.claude/skills/failure-review/SKILL.md``.
"""

from __future__ import annotations

import re
from typing import List

#: First card the rule covers. Earlier cards are not judged after the fact.
REQUIRED_FROM = 94
SECTIONS = ("Where it failed", "Why, in the data", "What to add")
SCOPE = "Scope comparison"
#: Shortest text that counts as an answer, in half-width characters (a CJK character is two).
MIN_WIDTH = 40
#: The chosen scope and at least one alternative.
MIN_SCOPE_ROWS = 2
SKILL = ".claude/skills/failure-review/SKILL.md"

_HEADING = re.compile(r"^(#{2,6})[ \t]+(.*?)[ \t#]*$", re.M)
_RECOMMENDATION = re.compile(r"^Recommendation:[ \t]*(.*)$", re.M)
_NOT_APPLICABLE = re.compile(
    rf"^{SCOPE}:[ \t]*not applicable\b[ \t]*(.*)$", re.M | re.I
)


def _visible(text: str) -> str:
    """The text a reader sees: without HTML comments and code blocks."""
    text = re.sub(r"<!--.*?(?:-->|\Z)", "", text, flags=re.S)
    return re.sub(r"^```.*?^```[^\n]*$", "", text, flags=re.S | re.M)


def _title(raw: str) -> str:
    """A heading's words without its number or emphasis: ``9.1 **Where it failed**``."""
    return re.sub(r"^[\d.]+[ \t]+", "", raw.replace("*", "")).strip(" .:").lower()


def _body(text: str, title: str) -> str:
    """Text under the heading ``title``, down to the next heading of its level or above, or
    to another heading this check reads (so one answer cannot stand in for two)."""
    own = {t.lower() for t in (*SECTIONS, SCOPE)}
    heads = list(_HEADING.finditer(text))
    out = []
    for i, h in enumerate(heads):
        if _title(h.group(2)) != title.lower():
            continue
        end = len(text)
        for nxt in heads[i + 1 :]:
            if len(nxt.group(1)) <= len(h.group(1)) or _title(nxt.group(2)) in own:
                end = nxt.start()
                break
        out.append(text[h.end() : end])
    return "\n".join(out)


def _width(text: str) -> int:
    words = re.sub(r"[\s|*_`#:\-]+", " ", _HEADING.sub("", text)).strip()
    return sum(2 if ord(c) > 0x2E80 else 1 for c in words)


def _table_rows(text: str) -> int:
    """Data rows (a name and at least one value) of the largest markdown table in ``text``."""
    best = rows = 0
    in_data = False
    for line in [*text.splitlines(), ""]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|"):
            best, rows, in_data = max(best, rows), 0, False
        elif all(re.fullmatch(r":?-+:?", c) for c in cells):
            in_data = True
        elif in_data and cells[0] and any(cells[1:]):
            rows += 1
    return best


def recommends_close(md_text: str) -> bool:
    """True when the only word on the ``Recommendation:`` line is ``close``.

    The template's own line (``spec | conditioner | narrow | close``) is not a recommendation.
    """
    return any(
        "|" not in v and re.match(r"close\b", v.strip(" *`_").lower())
        for v in _RECOMMENDATION.findall(_visible(md_text))
    )


def problems(md_text: str) -> List[str]:
    """What an ``eda.md`` that recommends ``close`` still owes; empty when nothing."""
    if not recommends_close(md_text):
        return []
    text = _visible(md_text)
    heads = {_title(h.group(2)) for h in _HEADING.finditer(text)}
    out = []
    for title in SECTIONS:
        if title.lower() not in heads:
            out.append(f"no '### {title}' section")
        elif _width(_body(text, title)) < MIN_WIDTH:
            out.append(f"'### {title}' is empty or shorter than one sentence")
    waived = _NOT_APPLICABLE.search(text)
    if waived:
        if _width(waived.group(1)) < MIN_WIDTH:
            out.append(f"'{SCOPE}: not applicable' does not say why in one sentence")
    elif _table_rows(_body(text, SCOPE)) < MIN_SCOPE_ROWS:
        out.append(
            f"no '### {SCOPE}' table with the chosen scope and an alternative on the same "
            f"events (or the line '{SCOPE}: not applicable - <why>')"
        )
    return out


__all__ = [
    "REQUIRED_FROM",
    "SCOPE",
    "SECTIONS",
    "SKILL",
    "problems",
    "recommends_close",
]
