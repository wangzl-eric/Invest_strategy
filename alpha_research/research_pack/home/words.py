"""One word for one thing on the owner's pages (G292): the labels, read from ``research/words_zh.yaml``."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Tuple

import yaml

PATH = Path(__file__).resolve().parents[2] / "research" / "words_zh.yaml"
TABLE = yaml.safe_load(PATH.read_text(encoding="utf-8"))


def _words(part: str) -> Dict[str, str]:
    return {k: v["word"] for k, v in TABLE[part].items()}


RESULT: Dict[str, str] = _words("result")  # pass, fail, open
STATE: Dict[str, str] = _words("state")  # in the order a board lists them
TEST: Dict[str, str] = _words("test")  # by the recorded verdict
STEP: Dict[str, str] = TABLE["step"]
DECISION: Dict[str, str] = TABLE["decision"]
PRECHECK: Dict[str, str] = TABLE["precheck"]
#: what each label means, for the legend: word -> one line
MEANS: Dict[str, str] = {
    v["word"]: v["means"] for part in ("result", "state") for v in TABLE[part].values()
}

#: an old word -> the word to write in its place
OLD: Dict[str, str] = {
    old: v["word"]
    for part in ("result", "state", "test")
    for v in TABLE[part].values()
    for old in [*v.get("not", []), *v.get("not_in_texts", [])]
}
#: the old words a study page may still hold; a page of the home shows them as the new word all the same
NOT_YET_IN_PAGES: FrozenSet[str] = frozenset(
    old
    for part in ("result", "state", "test")
    for v in TABLE[part].values()
    for old in v.get("not_in_texts", [])
)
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
