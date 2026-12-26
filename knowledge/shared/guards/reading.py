"""The second reader's record: the part of E-09 to E-13 that only a person can judge (goal G291).

A pattern cannot say whether a number is true by construction or whether the good half was picked after looking. So from
2026-12-24 every new or changed study page, and every new decision to close, narrow or go on, is read once by somebody who
did not write it. The reader answers five questions, each with the sentence of the page it is about, in a small file beside
the page: ``second_reader.yaml``. Ten minutes a page.

    python -m knowledge.shared.guards read <page> --author NAME [--card IDEA-NNN]     prepare the file, print the fingerprint
    python -m knowledge.shared.guards read <page> --same --by NAME --why "typo in …"  a harmless change of words
    python -m knowledge.shared.guards read --start                                    once, at the merge: list older pages

What the check refuses: a page or decision nobody read, an empty or copied answer, a sentence that is not on the page, the
author as reader, and a page whose words changed after the reading. The fingerprint has three parts: the numbers the reader
of the page sees, its conclusions (opening, lead's box, concluding sections), and its explanations (sentences with
"because", 因为, 说明 …). Colours, layout, scripts, captions without a number and build times are in none of them. When only
words changed and no number, ``--same`` keeps the answers, with a name and a reason; a changed number is read again.

What it cannot do: names are typed by hand, so it trusts them; it sees that an answer is there, not that it is right; the
data behind an interactive chart sit in a script and are not part of the fingerprint.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

import yaml

from knowledge.shared import guards as g

STARTS = "2026-12-24"  # pages and decisions from this day on need a second reader
SCHEMA = "second_reader/1"
RECORD = "second_reader.yaml"
CARDS = "knowledge/reports/IDEAS.md"
PARTS = ("numbers", "conclusions", "explanations")

QUESTIONS: Dict[str, str] = {
    "E-09": "Is the rival fair: same risk, same costs, same days, same way of being picked? What changes if it is not?",
    "E-10": "Which number would come out like this whatever the market did, because of how it is built or picked?",
    "E-11": "What is left of the main result without its best year or episode? Give the number.",
    "E-12": "Which choice (period, group, version, line) was made after seeing the result, and does the page say so?",
    "E-13": "Which sentence explains instead of measuring, and which data would show it?",
}
_SHORTEST = 12  # characters of an answer; "no" or "fine" is not an answer
_SHORTEST_QUOTE = 6

# ------------------------------------------------------------------------------------------------- the words of a page

_SCRIPT = re.compile(r"(?i)<(script|style|svg|math)\b")
_TAG = re.compile(r"<[^>]+>")
_HEAD = re.compile(r"(?is)<h([1-3])\b[^>]*>(.*?)</h[1-3]>")
_LEAD_BOX = re.compile(r"(?is)<section[^>]*id=[\"']lead-note[\"'].*?</section>")
CONCLUDES = re.compile(
    r"结论|先看|主管|建议|一段话|一句话|recommend|decision|verdict|conclusion|in one paragraph|in short|bottom line|what it says"
    r"|summary|where it failed|close memo",
    re.I,
)
_NUMBER = re.compile(r"[−-]?\d[\d.,]*%?")
_DAY = re.compile(r"20\d\d-\d\d-\d\d(?:[ T]\d\d:\d\d(?::\d\d)?)?")
_BUILT = re.compile(r"(?i)生成|构建|写于|更新|打印|built|generated|rendered|printed")
_EXPLAINS = re.compile(
    r"因为|所以|由于|因此|说明|导致|原因|来自|意味着|because|therefore|so that|due to|driven by|explains?\b|means that",
    re.I,
)
_SENTENCE = re.compile(r"(?<=[。！？!?])|(?<=\.)\s")
_NOT_PAGES = ("/_legacy/", "template", "/report/formulas.html", "tearsheet")


def words_only(raw: str) -> str:
    """The page without scripts, styles and drawings, line numbers kept. Plain search: the scripts hold most of a page."""
    out, at = [], 0
    for m in iter(lambda: _SCRIPT.search(raw, at), None):
        close = raw.find("</" + m[1], m.end())
        out.append(raw[at : m.start()])
        if close < 0:
            return "".join(out)
        out.append("\n" * raw.count("\n", m.start(), close))
        at = raw.find(">", close) + 1
    out.append(raw[at:])
    return "".join(out)


def words(repo: g.Repo, path: str) -> str:
    """``words_only`` of a page, kept: the checks of conclude.py and the fingerprint read the same words."""
    kept = repo.__dict__.setdefault("_words", {})
    if path not in kept:
        kept[path] = words_only(repo.text(path))
    return kept[path]


def concluding_spans(page: str) -> List[Tuple[int, int]]:
    """Where a page concludes: its opening, the lead's box, and the sections whose heading says so."""
    heads = [
        (m.start(), m.end(), _TAG.sub(" ", m[2]), m[1]) for m in _HEAD.finditer(page)
    ]
    first = next((h[0] for h in heads if h[3] == "2"), len(page))
    ends = [h[0] for h in heads[1:]] + [len(page)]
    spans = [(max(page.find("<body"), 0), first)]
    spans += [m.span() for m in _LEAD_BOX.finditer(page) if m.start() > first]
    spans += [
        (h[1], end)
        for h, end in zip(heads, ends)
        if h[1] > first and CONCLUDES.search(h[2])
    ]
    return spans


def _without_build_time(m: "re.Match[str]") -> str:
    """'生成于 2026-12-24 09:00' changes at every build and says nothing; every other date is a number of the page."""
    before = m.string[max(0, m.start() - 30) : m.start()]
    return "" if _BUILT.search(before) else m[0]


def _plain(markup: str) -> str:
    said = html.unescape(_TAG.sub(" ", markup))
    return _DAY.sub(_without_build_time, said)


def _bare(said: str) -> str:
    """Without white space, so a wrapped line is the same sentence."""
    return re.sub(r"\s+", "", said)


def _sign(said: str) -> str:
    return hashlib.sha1(_bare(said).encode("utf-8")).hexdigest()[:10]


def fingerprint(said: str, concluding: str) -> List[str]:
    """[numbers, conclusions, explanations] of a page or of a decision, each a short hash."""
    explains = "|".join(s for s in _SENTENCE.split(said) if s and _EXPLAINS.search(s))
    return [
        _sign(" ".join(_NUMBER.findall(said)) + "#"),
        _sign(concluding),
        _sign(explains),
    ]


def chosen(repo: g.Repo, *folders: str, names: str) -> List[str]:
    """Files under some folders whose path fits a pattern. ``Repo.files`` compares every file with every glob, 4 s here."""
    want, only = re.compile(names), None if repo.only is None else set(repo.only)
    return [
        p
        for p in g._tracked(repo.root)
        if p.startswith(folders) and want.search(p) and (only is None or p in only)
    ]


def pages(repo: g.Repo) -> List[str]:
    """The pages a person reads to learn a result; templates, tear sheets and page parts are not pages."""
    found = chosen(
        repo, "knowledge/studies/", "alpha_research/research/", names=r"\.html$"
    )
    return [p for p in found if not any(s in p for s in _NOT_PAGES)]


# ------------------------------------------------------------------------------------------------------ the decisions

_CARD = re.compile(r"^### (IDEA-\d+)")
_DECISION = re.compile(r"\*\*lead decision\b.{0,60}?(20\d\d-\d\d-\d\d)", re.I)


def decisions(repo: g.Repo) -> Dict[str, Tuple[int, str]]:
    """{card: (line, words)} of the cards whose latest lead decision was taken after the rule began."""
    out: Dict[str, Tuple[int, str]] = {}
    for path in chosen(repo, CARDS, names=r"\.md$"):
        card = ""
        for n, s in enumerate(repo.text(path).splitlines(), 1):
            m = _CARD.match(s)
            card = m[1] if m else card
            for d in _DECISION.finditer(s):
                if card and d[1] >= STARTS:
                    out[card] = (n, s[d.start() :])
    return out


# -------------------------------------------------------------------------------------------------------- the records


def _targets(repo: g.Repo) -> Dict[str, Tuple[str, int, str, List[str]]]:
    """{page, findings.yaml or card: (file, line, words, fingerprint)} of everything that may need a reading.

    The findings are read on the home page without their study, and a wrong explanation (IDEA-083: "earns more" where
    only falls were measured) stood there and not on the study's page. One reading may name both files.
    """
    kept = repo.__dict__.get("_targets")
    if kept is None:
        kept = {}
        for path in pages(repo):
            page = words(repo, path)
            said = " ".join(_plain(page[lo:hi]) for lo, hi in concluding_spans(page))
            everything = _plain(page[max(page.find("<body"), 0) :])
            kept[path] = (path, 0, everything, fingerprint(everything, said))
        for path in chosen(repo, "knowledge/studies/", names=r"/findings\.yaml$"):
            rows = (yaml.safe_load(repo.text(path)) or {}).get("findings") or []
            said = "\n".join(str(f.get("zh") or "") for f in rows)
            kept[path] = (path, 0, said, fingerprint(said, said))
        for card, (line, said) in decisions(repo).items():
            kept[card] = (CARDS, line, said, fingerprint(said, said))
        repo.__dict__["_targets"] = kept
    return kept


def _records(repo: g.Repo) -> Iterator[Tuple[str, dict]]:
    """(file, reading) of every record, whatever the checked files are: a page may be named without its record."""
    everything = g.Repo(root=repo.root)
    for path in chosen(
        everything,
        "knowledge/studies/",
        "alpha_research/research/",
        names=rf"/{re.escape(RECORD)}$",
    ):
        said = yaml.safe_load(everything.text(path)) or {}
        for reading in said.get("readings") or []:
            yield path, reading


def _name(who: object) -> str:
    return re.sub(r"[\W_]+", "", str(who or "")).lower()


def _now(reading: dict, target: str) -> List[str]:
    """The words the reading stands for today: those read, or those of the last harmless change."""
    marks = list((reading.get("words") or {}).get(target) or [])
    for change in reading.get("again") or []:
        marks = list((change.get("words") or {}).get(target) or marks)
    return marks


def _wrong_people(reading: dict) -> str:
    who, author = _name(reading.get("read_by")), _name(reading.get("author"))
    if not who or not author:
        return "the author or the reader has no name"
    if who == author:
        return f"{reading.get('read_by')} wrote the page and read it too"
    for change in reading.get("again") or []:
        if not _name(change.get("by")) or _name(change.get("by")) == author:
            return "a harmless change was confirmed by the author, or by nobody"
        if len(_bare(str(change.get("why") or ""))) < _SHORTEST:
            return "a harmless change has no reason"
    return ""


def _wrong_change(reading: dict, target: str) -> str:
    """A harmless change may touch words, never a number."""
    was = list((reading.get("words") or {}).get(target) or [])
    for change in reading.get("again") or []:
        now = list((change.get("words") or {}).get(target) or was)
        if was and now[0] != was[0]:
            return "a number changed and was passed as a harmless change"
        was = now
    return ""


def _answers(
    where: str, reading: dict, said: str, seen: Dict[str, str]
) -> Iterator[Tuple[str, str]]:
    """(kind, what is wrong) for each of the five answers of one reading."""
    answers = reading.get("answers") or {}
    page, quotes = _bare(said), set()
    for kind in QUESTIONS:
        one = answers.get(kind) or {}
        answer = _bare(str(one.get("answer") or ""))
        quote = _bare(str(one.get("quote") or ""))
        place = f"{where} {kind}"
        if len(answer) < _SHORTEST:
            yield kind, "the answer is empty or a single word"
        elif seen.setdefault(answer, place) != place:
            yield kind, f"the answer is a copy of {seen[answer]}"
        elif kind == "E-11" and not re.search(r"\d", answer):
            yield kind, "the answer gives no number without the best year or episode"
        if len(quote) < _SHORTEST_QUOTE:
            yield kind, "no sentence of the page is quoted"
        elif quote not in page:
            yield kind, f"the quoted sentence is not on the page: {one['quote']}"
        elif quote in quotes:
            yield kind, "the same sentence is quoted for two questions"
        quotes.add(quote)


_READ_IT = (
    "Let somebody who did not write it read the page: `python -m knowledge.shared.guards read {}` prepares the five "
    "questions."
)
_AGAIN = (
    "Read it again (`python -m knowledge.shared.guards read {0}`), or, if no number and no meaning changed, "
    "`read {0} --same --by NAME --why ...`."
)
_ANSWER = "Answer the question in second_reader.yaml from the page itself, with the sentence it is about."
_PEOPLE = "Name the author and a different reader; a harmless change needs a reader's name and a reason."


def _readings(repo: g.Repo) -> List[g.Hit]:
    """Everything wrong with the readings, once for the four kinds. Trouble with a whole record stands under E-10."""
    kept = repo.__dict__.get("_readings")
    if kept is not None:
        return kept
    hits: List[g.Hit] = []
    targets, seen = _targets(repo), {}
    records = list(_records(repo))
    # the last reading of the words as they stand speaks for them; a page read again after a change leaves the older
    # reading true of a findings file that did not change, with quotes from a page that is no longer there
    read = {
        t: n
        for n, (_, reading) in enumerate(records)
        for t in (reading.get("words") or {})
        if t in targets and _now(reading, t) == targets[t][3]
    }
    for n, (where, reading) in enumerate(records):
        fresh = [t for t in (reading.get("words") or {}) if read.get(t) == n]
        if not fresh:
            continue  # about an older state of the page: a newer reading, or the missing one, speaks for it
        names = ", ".join(sorted(fresh))
        for wrong in {
            _wrong_people(reading),
            *(_wrong_change(reading, t) for t in fresh),
        }:
            if wrong:
                hits.append(g.Hit("E-10", where, 0, f"{names}: {wrong}", _PEOPLE))
        if str(reading.get("on") or "") < STARTS:
            hits.append(
                g.Hit("E-10", where, 0, f"{names}: the reading has no day", _PEOPLE)
            )
        said = " ".join(targets[t][2] for t in fresh)
        for kind, wrong in _answers(f"{where} no. {n}", reading, said, seen):
            under = "E-10" if kind == "E-09" else kind
            hits.append(g.Hit(under, where, 0, f"{names}, {kind}: {wrong}", _ANSWER))
    once = {t for _, r in records for t in (r.get("words") or {})}
    for target, (path, line, _, marks) in targets.items():
        if target in read:
            continue
        state = " ".join(marks)
        if target in once:
            said, fix = f"{target} changed after it was read ({state})", _AGAIN
        else:
            said, fix = f"{target} has no second reader ({state})", _READ_IT
        hits.append(g.Hit("E-10", path, line, said, fix.format(target)))
    repo.__dict__["_readings"] = hits
    return hits


def true_by_definition(repo: g.Repo) -> List[g.Hit]:
    """A new or changed page or decision without a valid second reader's record (E-10 to E-13), or a bad answer on E-10."""
    return [h for h in _readings(repo) if h.kind == "E-10"]


def one_episode(repo: g.Repo) -> List[g.Hit]:
    """The second reader did not say what is left without the best episode, or a finding hides how few cases it has."""
    return [h for h in _readings(repo) if h.kind == "E-11"] + list(_few_cases(repo))


def chosen_after(repo: g.Repo) -> List[g.Hit]:
    """The second reader did not say which choice was made after seeing the result."""
    return [h for h in _readings(repo) if h.kind == "E-12"]


def more_than_measured(repo: g.Repo) -> List[g.Hit]:
    """The second reader did not say which sentence explains instead of measuring."""
    return [h for h in _readings(repo) if h.kind == "E-13"]


_CASES = re.compile(r"(?:19|20)\d\d|(?<!第)(?:\d+|[一两二三四五六七八九十]) ?(?:次|段|轮|回)")


def _few_cases(repo: g.Repo) -> Iterator[g.Hit]:
    """A finding marked ``evidence: one_or_two_cases`` must tell its reader so: a year, or how many times."""
    for path in chosen(repo, "knowledge/studies/", names=r"/findings\.yaml$"):
        text = repo.text(path)
        for f in (yaml.safe_load(text) or {}).get("findings") or []:
            said = str(f.get("zh") or "")
            if f.get("evidence") == "one_or_two_cases" and not _CASES.search(said):
                at = text.find(said[:12])
                yield g.Hit(
                    "E-11",
                    path,
                    text.count("\n", 0, at) + 1 if at >= 0 else 0,
                    said,
                    "The finding rests on one or two cases: name the years or say how many times it happened.",
                )


# -------------------------------------------------------------------------------------------------------- the command


def _relative(repo: g.Repo, page: str) -> str:
    here = Path(page)
    full = here if here.is_absolute() else Path.cwd() / here
    try:
        return str(full.resolve().relative_to(repo.root.resolve()))
    except ValueError:
        return page


def _prepare(
    repo: g.Repo, wanted: Sequence[str], author: str, today: str
) -> Tuple[Path, dict]:
    marks = {t: _targets(repo)[t][3] for t in wanted}
    first = _targets(repo)[wanted[0]][0]
    folder = (
        Path("alpha_research/research/second_reader")
        if first == CARDS
        else Path(first).parent
    )
    reading = {
        "author": author,
        "read_by": "",
        "on": today,
        "words": marks,
        "answers": {
            kind: {"question": q, "quote": "", "answer": ""}
            for kind, q in QUESTIONS.items()
        },
    }
    return repo.root / folder / RECORD, reading


def _load(path: Path) -> dict:
    if path.exists():
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {}


def _save(path: Path, said: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    said = {"schema": SCHEMA, "readings": said.get("readings") or []}
    path.write_text(
        yaml.safe_dump(said, allow_unicode=True, sort_keys=False, width=110),
        encoding="utf-8",
    )


def start_rows(repo: g.Repo) -> Dict[str, str]:
    """The pages dated before the rule that nobody read, as they stand: known until their words change."""
    return {
        h.key: "dated before 2026-12-24, when the second reader's rule began; read it when its words change"
        for h in _readings(repo)
        if "has no second reader" in h.what
        and h.path != CARDS
        and g.day_of(h.path) < STARTS
    }


def _start(repo: g.Repo) -> Path:
    """Write the older pages into the known list, once, when the rule enters main; later rows may only leave it."""
    path = repo.root / "knowledge/shared/guards/known/conclude.yaml"
    said = {k: v for k, v in _load(path).items() if k != "E-10"}
    said = {"E-10": start_rows(repo), **said}
    path.write_text(
        yaml.safe_dump(said, allow_unicode=True, sort_keys=False, width=1000), "utf-8"
    )
    return path


def main(argv: Iterable[str], root: Optional[Path] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m knowledge.shared.guards read",
        description="The second reader's record of a page: five questions, ten minutes.",
    )
    ap.add_argument(
        "page", nargs="?", help="the page, a findings.yaml, or a card such as IDEA-114"
    )
    ap.add_argument("--card", action="append", default=[], help="its decision too")
    ap.add_argument(
        "--with",
        dest="more",
        action="append",
        default=[],
        help="another file of the same reading: findings.yaml",
    )
    ap.add_argument("--author", default="", help="who wrote the page")
    ap.add_argument("--same", action="store_true", help="only words changed, no number")
    ap.add_argument("--by", default="", help="with --same: who says so, not the author")
    ap.add_argument("--why", default="", help="with --same: what changed")
    ap.add_argument("--start", action="store_true", help="once: list the older pages")
    a = ap.parse_args(list(argv))
    repo = g.Repo(root=root or g.ROOT)
    if a.start:
        print(f"written: {_start(repo)}")
        return 0
    if not a.page:
        ap.error("name a page, or a card")
    wanted = [a.page if a.page.startswith("IDEA-") else _relative(repo, a.page)]
    wanted += [_relative(repo, p) for p in a.more] + a.card
    missing = [t for t in wanted if t not in _targets(repo)]
    if missing:
        print(f"{', '.join(missing)}: not a page or a decision that needs a reading")
        return 2
    path, reading = _prepare(repo, wanted, a.author, dt.date.today().isoformat())
    said = _load(path)
    rows = said.setdefault("readings", [])
    for t, marks in reading["words"].items():
        print(t, " ".join(f"{p} {m}" for p, m in zip(PARTS, marks)))
    if a.same:
        old = [r for r in rows if set(wanted) & set(r.get("words") or {})]
        if not old:
            print("Nobody has read it yet: there is nothing to keep.")
            return 2
        if any(_now(old[-1], t)[:1] != reading["words"][t][:1] for t in wanted):
            print("A number changed: the page has to be read again.")
            return 1
        change = {"on": reading["on"], "by": a.by, "why": a.why}
        old[-1].setdefault("again", []).append({**change, "words": reading["words"]})
        wrong = _wrong_people(old[-1])
        if wrong:
            print(f"Not kept: {wrong}. {_PEOPLE}")
            return 1
    else:
        rows.append(reading)
    _save(path, said)
    print(f"written: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
