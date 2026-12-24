"""One word for one thing on the owner's pages (G292): the words, read from ``research/words_zh.yaml``."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import yaml

PATH = Path(__file__).resolve().parents[2] / "research" / "words_zh.yaml"
TABLE = yaml.safe_load(PATH.read_text(encoding="utf-8"))

OLD: Dict[str, str] = TABLE["old"]
#: a phrase that only looks like an old word is matched whole, and left as it is
KEPT: Dict[str, str] = {p: p for p in TABLE["allowed"]}
SHOWN: Dict[str, str] = {**TABLE["shown"], **OLD, **KEPT}


def _any(words: Iterable[str]) -> "re.Pattern[str]":
    return re.compile("|".join(map(re.escape, sorted(words, key=len, reverse=True))))


_FIND, _SHOW = _any({**OLD, **KEPT}), _any(SHOWN)


def found(text: str) -> List[Tuple[str, str]]:
    """(old word, the word to write) for every old word in ``text`` that is not part of an allowed phrase."""
    return [(m[0], OLD[m[0]]) for m in _FIND.finditer(text) if m[0] in OLD]


def plain(text: str) -> str:
    """A record string as a page shows it. The string itself keeps its words: a Chinese reason is written against it."""
    return _SHOW.sub(lambda m: SHOWN[m[0]], text)
