"""The recorded numbers of every card, in one list, and a fast reader of pages (helper of ``record.py``, G291).

E-19 came back most often: a number is corrected in one place and the old one stays in another. The cure is one list that
says which value stands. ``headline_numbers.yaml`` has two parts:

- ``corrected`` is written by hand. One entry per correction that no result file carries: the old words, the right
  ones, and where the right ones come from. Whoever corrects a number adds the entry in the same change; the check then
  refuses the old words everywhere on that card.
- ``cards`` is written by ``python -m knowledge.shared.guards.record_numbers`` from the files in the repository: the
  looks (``p7_looks.json``), the t values corrected for the lag (the table of G238), and the screens and condition
  tests (``report.md``). Nobody types it.

Cards whose numbers come from exchange settles (Databento, CME) are listed with their source file only.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

from knowledge.shared.guards import Repo, _tracked

LIST = "knowledge/shared/guards/headline_numbers.yaml"
LAG = (
    "alpha_research/research/framework_audit/2026-12-22_g238_look_lag.md"  # corrected t
)
IDEAS = "knowledge/reports/IDEAS.md"
VENDOR = frozenset(  # numbers from exchange settles stay in their own files
    f"IDEA-{n}"
    for n in ("050", "053", "067", "079", "080", "081", "082", "102", "108", "109")
)
SAME_READING = (
    0.10  # a t that moved less than this reads the same: both values may stand
)
Unit = Tuple[int, str]


@dataclass
class Record:
    """One recorded test or look of a card, with the values that stand and the ones that no longer do."""

    card: str
    name: str  # P7-1, or the folder of the screen
    source: str
    ic: List[float]
    t: List[float]  # every t the record gives: Newey-West, non-overlapping, corrected
    p: List[float]
    n: Optional[int] = None
    sharpe: Optional[float] = None
    drawdown: Optional[str] = None
    old_t: Optional[float] = None
    new_t: Optional[float] = None
    extra: List[float] = field(
        default_factory=list
    )  # a slope, another reading of the effect


# --- reading -------------------------------------------------------------------------------------------------------

_TAGS = (b"<script", b"<style", b"<svg", b"<math")
_IMAGE = re.compile(rb"data:[a-z]+/[^\"')]{200,}")
_CELL = re.compile(r"</t[dh]>", re.I)
_END = re.compile(
    r"</?(?:p|li|tr|h\d|div|section|figcaption|summary|details|blockquote|title|pre|ul|ol|table)\b[^>]*>|<br\s*/?>",
    re.I,
)
_TAG = re.compile(r"<[^>]*>")
_CURVE = re.compile(r'"name":"(M-\d{3}[^"\\<]{0,60})')


@lru_cache(maxsize=None)
def _page(path: str, stamp: int) -> Tuple[Tuple[Unit, ...], Tuple[Unit, ...]]:
    """(what a reader sees, the names of the curves in the charts), both with line numbers.

    The pages hold about 400 MB of chart code; cutting it with ``bytes.find`` takes seconds, with a pattern minutes.
    """
    b = Path(path).read_bytes()
    after = {t: b.find(t) for t in _TAGS}
    keep: List[bytes] = []
    curves: List[Unit] = []
    at = line = 0
    while True:
        live = [(j, t) for t, j in after.items() if j >= 0]
        if not live:
            keep.append(b[at:])
            break
        j, tag = min(live)
        if j < at:
            after[tag] = b.find(tag, at)
            continue
        keep.append(b[at:j])
        line += b.count(b"\n", at, j)
        end = b.find(b"</" + tag[1:], j)
        if end < 0:
            break
        stop = b.find(b">", end) + 1
        k = b.find(b'"name":"M-', j, stop)
        while k >= 0:
            m = _CURVE.match(b[k : k + 260].decode("utf-8", "ignore"))
            if m:
                curves.append((line + 1, m[1].strip()))
            k = b.find(b'"name":"M-', k + 10, stop)
        cut = b.count(b"\n", j, stop)
        keep.append(b"\n" * cut)
        line += cut
        at = stop
        after[tag] = b.find(tag, at)
    said = _IMAGE.sub(b"", b"".join(keep)).decode("utf-8", "replace")
    said = _CELL.sub(" | ", said)
    said = _END.sub(lambda m: "\x0b" + "\n" * m.group(0).count("\n"), said)
    said = html.unescape(_TAG.sub(lambda m: "\n" * m.group(0).count("\n"), said))
    out, n = [], 1
    for part in said.split("\x0b"):  # one paragraph or table row, however it is wrapped
        words = " ".join(part.split())
        if words:
            start = n + part[: len(part) - len(part.lstrip())].count("\n")
            out.append((start, words))
        n += part.count("\n")
    return tuple(out), tuple(dict.fromkeys(curves))


def page(repo: Repo, path: str) -> Tuple[Tuple[Unit, ...], Tuple[Unit, ...]]:
    full = repo.root / path
    return _page(str(full), full.stat().st_mtime_ns)


def units(repo: Repo, path: str) -> List[Unit]:
    """(line, words) of the pieces a reader takes in at once: a paragraph, a table row, a list item, one yaml key."""
    if path.endswith(".html"):
        return list(page(repo, path)[0])
    is_yaml = path.endswith(".yaml")
    out: List[List] = []
    open_ = quoted = False
    for n, row in enumerate(repo.text(path).splitlines(), 1):
        s = row.strip()
        if not s:
            open_ = quoted = False
            continue
        new = s.startswith(("|", "#", "- ", "* ", "<", "*"))
        if s.startswith(">"):  # a quoted note is one paragraph, wrapped or not
            s = s.lstrip("> ")
            new = not quoted
            quoted = True
        else:
            new = new or quoted
            quoted = False
        new = new or bool(is_yaml and re.match(r"(- )?[\w\-]+:", s))
        new = new or s.startswith(("Lead decision:", "Reason:", "Recommendation:"))
        if new or not open_:
            out.append([n, s])
            open_ = True
        else:
            out[-1][1] += " " + s
    return [(n, s) for n, s in out]


def plain(s: str) -> str:
    """One minus sign and no mark-up, so that a pattern has to know one form only."""
    s = s.replace("−", "-").replace("–", "-").replace("\\(", "").replace("\\)", "")
    return s.replace("$", "").replace("**", "").replace("`", "")


def same(said: str, value: Optional[float]) -> bool:
    """Whether the words give this value at the rounding they use."""
    if value is None:
        return False
    places = len(said.split(".")[1]) if "." in said else 0
    return abs(float(said) - value) <= 0.5 * 10**-places + 1e-9


# --- the records ---------------------------------------------------------------------------------------------------

_LAG_ROW = re.compile(
    r"^\| (IDEA-\d{3}) (P7-\d) \|[^|]*\|[^|]*\| (-?[\d.]+) \| \*\*(-?[\d.]+)\*\* \|[^|]*"
    r"\| [\d.]+ → ([\d.]+) \| [\d.]+ → ([\d.]+) \|",
    re.M,
)


def _all(repo: Repo, pattern: str) -> List[str]:
    """The files of the whole repository, also when a check was asked to look at a few files only."""
    return [p for p in _tracked(repo.root) if re.fullmatch(pattern, p)]


def _looks(repo: Repo) -> List[Record]:
    lag = {}
    if (repo.root / LAG).is_file():
        lag = {(m[0], m[1]): m[2:] for m in _LAG_ROW.findall(repo.text(LAG))}
    out = []
    for path in _all(repo, r".*/p7_looks\.json"):
        rows = json.loads(repo.text(path))
        rows = rows.get("looks", []) if isinstance(rows, dict) else rows
        for x in rows:
            if (
                not isinstance(x, dict)
                or not x.get("card")
                or x.get("ic_mean") is None
                or x.get("t") is None
            ):
                continue
            r = Record(
                card=x["card"],
                name=str(x.get("look_id")),
                source=path,
                ic=[x["ic_mean"]],
                t=[x["t"]],
                p=[v for v in (x.get("p_value"), x.get("bh_adjusted_p")) if v],
                n=x.get("n"),
                extra=[x["slope"]] if x.get("slope") else [],
            )
            new = lag.get((r.card, r.name))
            if new and same(new[0], r.t[0]):
                r.old_t, r.new_t = r.t[0], float(new[1])
                r.p += [float(new[2]), float(new[3])]
                if abs(r.new_t - r.old_t) < SAME_READING:
                    r.t.append(r.new_t)
                else:
                    r.t = [r.new_t]
            out.append(r)
    return out


def _tests(repo: Repo) -> List[Record]:
    out = []
    for path in _all(
        repo, r"alpha_research/research/(?:signals|conditions)/[^/]+/report\.md"
    ):
        said = repo.text(path)
        cards = re.search(r"^Ideas?\b(.*?)·", said, re.M)
        row = re.search(r"## Primary result\n\n.*\n\|[-|]+\|\n\| (.*) \|", said)
        bh = re.search(r"BH-adjusted p .*?\| ([\d.]+) \|", said)
        if not cards or not row or not bh:
            continue
        cell = row[1].split(" | ")
        raw = re.search(r"^\| Strategy: .*?\| (-?[\d.]+) \|[^|]*\| (-?[\d.]+%) \|", said, re.M)  # fmt: skip
        try:
            if "/signals/" in path:
                ic, ts, ps = [float(cell[0])], [float(cell[1]), float(cell[3])], [float(cell[2])]  # fmt: skip
            else:
                ic, ts, ps = [float(cell[1].rstrip("%"))], [float(cell[2])], [float(cell[3])]  # fmt: skip
        except (ValueError, IndexError):
            continue
        more = re.search(r"non-overlapping t \| (-?[\d.]+) \|", said)
        for card in re.findall(r"IDEA-\d{3}", cards[1]):
            out.append(
                Record(
                    card=card,
                    name=path.split("/")[-2],
                    source=path,
                    ic=ic,
                    t=ts + ([float(more[1])] if more else []),
                    p=ps + [float(bh[1])],
                    sharpe=float(raw[1]) if raw else None,
                    drawdown=raw[2] if raw else None,
                )
            )
    return out


def records(repo: Repo) -> Dict[str, List[Record]]:
    out: Dict[str, List[Record]] = {}
    for r in _looks(repo) + _tests(repo):
        out.setdefault(r.card, []).append(r)
    return dict(sorted(out.items()))


# --- the committed list --------------------------------------------------------------------------------------------


def corrected(repo: Repo) -> List[dict]:
    """The corrections written by hand: card, was, now, source."""
    path = repo.root / LIST
    if not path.is_file():
        return []
    return (yaml.safe_load(repo.text(LIST)) or {}).get("corrected") or []


def build(repo: Repo) -> Dict[str, dict]:
    """The part of the list that a script writes."""
    out: Dict[str, dict] = {}
    for card, rows in records(repo).items():
        for r in rows:
            entry: Dict[str, object] = {}
            if card not in VENDOR:
                entry = {"ic": round(r.ic[0], 4), "t": round(r.new_t or r.t[0], 2)}
                entry["p"] = [round(v, 3) for v in dict.fromkeys(r.p)]
                if r.old_t is not None and r.new_t not in (None, r.old_t):
                    entry["old_t"] = round(r.old_t, 2)
                if r.sharpe is not None:
                    entry.update(
                        sharpe_raw=r.sharpe, drawdown_raw=r.drawdown
                    )  # raw, against cash
            entry["from"] = r.source
            out.setdefault(card, {})[r.name] = entry
    return out


HEAD = """\
# One value per number (goal G291, E-19). Read by knowledge/shared/guards/record.py.
#
# corrected: written by hand. When you correct a number or a statement, add the old words here in the same change; the
#   check then refuses the old words on that card wherever the right ones do not stand beside them. `was` and `now` are
#   the words as they appear (now may be a list: any of them will do).
# cards: written by `python -m knowledge.shared.guards.record_numbers`. Do not edit it by hand.
"""


def write(repo: Repo) -> None:
    hand = yaml.safe_dump(
        {"corrected": corrected(repo)}, allow_unicode=True, sort_keys=False, width=1000
    )
    rows = ["cards:"]
    for card, tests in build(repo).items():
        rows.append(f"  {card}:")
        for name, entry in tests.items():
            rows.append(f"    {name}: {json.dumps(entry, ensure_ascii=False)}")
    (repo.root / LIST).write_text(
        HEAD + hand + "\n".join(rows) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    write(Repo())
