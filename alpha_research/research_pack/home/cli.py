"""``python -m alpha_research.research_pack home ...`` (G191).

The parser is built for every ``research_pack`` command, so the home modules load only when a ``home`` command runs: a
fault in them cannot stop ``index`` or ``build``.
"""

from __future__ import annotations

import re
import sys
from datetime import date, datetime
from pathlib import Path


def add_parser(sub) -> None:
    h = sub.add_parser("home", help="the owner's research home page, live on :8765")
    s = h.add_subparsers(dest="home_cmd", required=True)
    v = s.add_parser("serve", help="serve the home page and the research browser")
    v.add_argument("--port", type=int, default=8765)
    v.add_argument("--no-fetch", action="store_true", help="never run git fetch")
    b = s.add_parser("build", help="write a static copy of the home page")
    b.add_argument("--out", type=Path, help="default: 研究主页.html in the reports folder")
    c = s.add_parser(
        "check", help="the Chinese charter and card lines match their English"
    )
    c.add_argument(
        "--reports",
        action="store_true",
        help="also: every card with a concluded EDA or a recorded test has its one HTML report, every card a Chinese line (G224), every concluded EDA a fresh walkthrough notebook (G232), every Chinese front fits its English (G284)",
    )
    rd = s.add_parser(
        "reading",
        help="the column 研报探索: counts, broken notes and lessons whose file is gone (files on this computer only)",
    )
    rd.add_argument(
        "--check",
        action="store_true",
        help="exit 1 on a broken note or a gone file, 2 when this computer has no folder",
    )
    pg = s.add_parser(
        "pages",
        help="make the HTML report of each tested card that has none, from its Markdown: a Chinese front, then the English original word for word",
    )
    pg.add_argument(
        "--convert",
        action="store_true",
        help="write the pages; without it, only list what is missing",
    )
    pg.add_argument(
        "--card",
        action="append",
        default=[],
        help="IDEA-NNN, repeatable; default every card that needs one",
    )
    x = s.add_parser(
        "export",
        help="write the friends' edition (cards, reports, findings, principles) into an empty folder; uploads nothing (G283)",
    )
    x.add_argument("folder", type=Path, help="empty, or not there yet")
    x.add_argument(
        "--ref",
        default="origin/main",
        help="the commit to export (default: origin/main)",
    )
    u = s.add_parser(
        "publish",
        help="put the friends' edition online behind its login page, or refuse; nothing is uploaded before --release was given once, after the owner's word (G283)",
    )
    u.add_argument(
        "--dry-run",
        action="store_true",
        help="export, check, look at the login page from outside; upload nothing",
    )
    u.add_argument(
        "--release",
        action="store_true",
        help="the owner has seen the edition and said yes: from now on every round uploads what changed",
    )
    u.add_argument("--ref", default="origin/main", help="the commit to publish")
    s.add_parser(
        "sync-reading",
        help="bring the reading clone JupyterLab serves to origin/main; your own version of a file is kept beside it (G254)",
    )
    t = s.add_parser(
        "stamp",
        help="record that these charter ids (P1, GL-3, ...) or card ids (IDEA-NNN) were re-translated",
    )
    t.add_argument("ids", nargs="+")
    s.add_parser("check-bridge", help="validate the lead's queue and notes files")
    q = s.add_parser("queue", help="set one goal of the team's queue")
    q.add_argument("id")
    q.add_argument("--who", default="")
    q.add_argument(
        "--status",
        required=True,
        choices=["running", "queued", "review", "blocked", "done"],
    )
    q.add_argument("--line", required=True, help="one Chinese line")
    q.add_argument(
        "--kind",
        required=True,
        choices=["research", "process", "data", "tooling"],
    )
    q.add_argument("--pr", type=int)
    q.add_argument("--card", action="append", default=[], help="IDEA-NNN, repeatable")
    k = s.add_parser("ask", help="set or drop one question waiting on the owner")
    k.add_argument("id")
    k.add_argument("--question")
    k.add_argument("--title", help="a few Chinese words over the question")
    k.add_argument("--since", type=date.fromisoformat, default=None)
    k.add_argument("--default", help="what happens without an answer")
    k.add_argument("--link")
    k.add_argument(
        "--reply", help="the recommended answer, words the owner can say back"
    )
    k.add_argument("--rank", type=int, help="1 = answer this first")
    k.add_argument("--drop", action="store_true", help="it was answered")
    n = s.add_parser("note", help="append one discussion note to a topic's thread")
    n.add_argument("topic", help="IDEA-NNN")
    n.add_argument("--who", required=True)
    n.add_argument("--text", required=True)
    n.add_argument("--link")
    n.add_argument("--date", type=date.fromisoformat, default=None)


def _check(reports: bool = False) -> int:
    from alpha_research.research_pack.home import charter, pipeline

    root = Path(__file__).resolve().parents[3]

    def read(rel: str) -> str:
        return (root / rel).read_text(encoding="utf-8")

    ids = {k: v[0] for k, v in pipeline.cards(read(pipeline.IDEAS)).items()}
    bad = charter.problems(read(charter.CHARTER), read(charter.ZH))
    bad += charter.card_problems(ids, read(charter.CARDS_ZH))
    bad += charter.reason_problems(read("alpha_research/research/card_reasons_zh.yaml"))
    bad += _close_problems(root)
    if reports:
        bad += _report_problems(root)
    for p in bad:
        print("FAIL", p)
    print(f"{'FAIL' if bad else 'OK'}: {len(bad)} problem(s)")
    return 1 if bad else 0


def _close_problems(root: Path) -> list:
    """Every screen's book that a page sets beside others is the one marked at the close (G314, DX218). Needs the shared
    ledger and saved runs; without them the books are not counted and a line says so."""
    from core.paths import shared_path

    db, data = shared_path("ibkr_analytics.db"), shared_path("data")
    if not db.exists() or not (data / "signal_runs").is_dir():
        print("not counted: books marked at the close (no ledger or saved runs here)")
        return []
    from alpha_research.research_pack.home import basket, state

    home = state.Home(root, db, ref="HEAD", data=data)
    view = home.view()
    cards = basket.Desk(home, data).cards(view)  # the shelf, as the pages build it
    marked, refused, bad = _close_count(cards, view.covers, data)
    print(
        f"books of a screen beside others: {marked} marked at the close; "
        f"{len(refused)} card(s) with a book that cannot be, shown nowhere"
        + (f" ({', '.join(refused)})" if refused else "")
    )
    return bad


def _close_count(cards: list, covers: dict, data: Path) -> tuple:
    """(screen books on the shelf that are the marked series, cards with a book that cannot be marked, the books that stand
    beside others and are not the marked series). A screen of futures settles at the close and is not counted.
    """
    import numpy as np

    from alpha_research.portfolio import at_close
    from alpha_research.research_pack.home import strengths

    def is_marked(file: Path, shown, corrected) -> bool:
        got = at_close.mark_file(file, corrected=corrected)
        if got.daily is None:
            return False
        want = got.daily.reindex(shown.index)
        return bool(np.allclose(shown.to_numpy(), want.to_numpy(), rtol=0, atol=1e-12))

    marked, bad = 0, []
    for card in cards:
        for i in card.items:
            if i.kind != "screen" or i.futures:
                continue
            if is_marked(i.saved, i.daily.dropna(), i.again):
                marked += 1
            else:
                bad.append(f"{i.key}: beside other books, and not marked at the close")
    for name, c in covers.items():
        if c.kind != "screen" or c.daily is None:
            continue
        file = data / c.path
        if at_close.told_of(file).get("asset_class") == "futures":
            continue
        if not is_marked(file, c.daily.dropna(), strengths._corrected_days(file)):
            bad.append(f"{name}: its cover is not marked at the close")
    refused = sorted(
        {
            c.card or c.short
            for c in cards
            if at_close.NOT_MARKED in f"{c.note}{c.problem}"
        }
        | {n for n, c in covers.items() if at_close.NOT_MARKED in c.problem}
    )
    return marked, refused, bad


def _report_problems(root: Path) -> list:
    """The one-report rule on the working tree (committed and new pages; copies in the owner's folder do not count)."""
    import yaml

    from alpha_research.research_pack.home import mdhtml, reports, zh_front

    paths, files = reports.working_tree(root)
    zh = yaml.safe_load(files.get("alpha_research/research/cards_zh.yaml", "")) or {}
    bad = reports.problems(files, paths, [], set(zh))
    bad += [
        f"{c}: {m} or its Chinese front changed since its page was made (re-run: home pages --convert)"
        for c, m, why in mdhtml.plan(root, paths, files)
        if why == "stale"
    ]
    # the Chinese front of an English exploration: written for today's eda.md, no number of its own (G284)
    wrong, late = zh_front.exploration_problems(root)
    bad += wrong
    for w in late:
        print("WARN", w)
    from knowledge.shared.eda import notebook

    bad += _reason_problems(root, files)
    bad += _cover_problems(paths, files)
    bad += _word_problems(root, paths)
    return bad + notebook.problems(
        root
    )  # a concluded EDA has its walkthrough notebook (G232)


#: hand-written Chinese that reaches the owner: the card lines and reasons, the findings, the fronts of explorations
_WORD_FILES = re.compile(
    r"^(alpha_research/research/(cards_zh|card_reasons_zh)\.yaml"
    r"|knowledge/studies/[^/]+/(findings(_zh)?\.yaml|eda_zh\.md))$"
)


def _word_problems(root: Path, paths: list) -> list:
    """An old word of ``research/words_zh.yaml`` in a Chinese text a reader meets: the files of ``_WORD_FILES`` and what
    a study page shows. Names the place and the word to write (G292).
    """
    from alpha_research.research_pack.home import reports, words

    bad = []
    for path in paths:
        page = reports._usable(path)
        if not (page or _WORD_FILES.match(path)):
            continue
        text = (root / path).read_text(encoding="utf-8", errors="replace")
        said = set()
        for n, line in enumerate(
            reports.lines_of(text) if page else text.splitlines(), 1
        ):
            for old, new in words.found(line):
                if page and old in words.NOT_YET_IN_PAGES:
                    continue
                if old not in said:
                    said.add(old)
                    where = f"{path}: 「{line.strip()[:40]}」" if page else f"{path}:{n}:"
                    bad.append(
                        f"{where} “{old}” 写成 “{new}”（alpha_research/research/words_zh.yaml）"
                    )
    return bad


def _cover_problems(paths: list, files: dict) -> list:
    """A card whose cover draws one run while its button opens the page of another (G287). Needs the shared ledger, which
    names the runs; without it the check is skipped with a note."""
    from alpha_research.research_pack.home import curves, pipeline, records, reports
    from core.paths import shared_path

    db = shared_path("ibkr_analytics.db")
    if not db.exists():
        print("not compared: each card's cover with its report button (no ledger here)")
        return []
    try:
        runs, (_, pool) = records.runs(db), records.read(db)
    except records.sqlite3.Error as err:
        print(f"not compared: each card's cover with its report button (ledger: {err})")
        return []
    if not runs:
        print(
            "not compared: each card's cover with its report button (the ledger names no run)"
        )
        return []
    cards = sorted(pipeline.cards(files.get(pipeline.IDEAS, "")))
    picked = reports.picks(paths, files, cards)
    own = reports.spec_folders(picked)
    drawn = {c: curves.choose(runs, pool, c, own.get(c, "")) for c in cards}
    return reports.mismatched(
        picked, {c: r["run"] for c, r in drawn.items() if r}, paths
    )


def _reason_problems(root: Path, files: dict) -> list:
    """The Chinese reasons against the records of the working tree (G265). Needs the shared ledger, which places a card."""
    import yaml

    from alpha_research.research_pack.home import charter, gitsrc, pipeline, records
    from core.paths import shared_path

    db = shared_path("ibkr_analytics.db")
    if not db.exists():
        print("not compared: the Chinese reasons (no ledger here)")
        return []
    ledger, pool = records.read(db)
    if not ledger and not pool:
        print("not compared: the Chinese reasons (the ledger is empty)")
        return []
    path = root / "alpha_research/research/card_reasons_zh.yaml"
    told = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    source = gitsrc.GitSource(root, "HEAD")
    rows = pipeline.build(
        files,
        source.history(source.sha()),
        ledger,
        pool,
        {},
        date.today(),
        reasons_zh=told,  # as the page builds them: a Chinese reason can say that a card waits, and carries its ask
    )
    return (
        charter.unmatched_reasons(rows, told)
        + _choice_problems(rows)
        + _result_problems(rows)
    )


def _result_problems(rows: list) -> list:
    """Every card but a method card says one result (G292). 还没检验 means that no recorded test exists, so the reason
    beside it may not say 达标 or 不达标, the words for what a recorded test said.
    """
    from alpha_research.research_pack.home import page, words

    bad = []
    for r in rows:
        key = page.result_key(r)
        if r.bucket != "method" and key not in words.RESULT:
            bad.append(f"{r.id}: the page shows no result, its records cannot be read")
        elif key == "open" and not r.trials and "达标" in r.reason_zh:
            bad.append(
                f"{r.id}: 还没检验, but its reason says 达标 (card_reasons_zh.yaml: say it without the word)"
            )
    return bad


def _choice_problems(rows: list) -> list:
    """A card may show 等你决定 only with a sentence that says what is to be chosen and which reply settles it (G292):
    the ask beside its reason, or a question of the lead's file that names it.
    """
    from alpha_research.research_pack.home import bridge, state

    queue, _ = bridge.load(bridge.queue_path(), bridge.Queue)
    named = {
        c
        for x in (queue.waiting_on_owner if queue else [])
        if x.reply
        for c in state.named(x)
    }
    return [
        f"{r.id}: 等你决定, but nothing says what to choose and what to reply (card_reasons_zh.yaml ask: with a reply)"
        for r in rows
        if r.owner_waits
        and r.bucket not in ("done", "method")
        and r.id not in named
        and not (r.ask or {}).get("reply")
    ]


def _pages(convert: bool, only: list) -> int:
    from alpha_research.research_pack.home import mdhtml, reports

    root = Path(__file__).resolve().parents[3]
    paths, files = reports.working_tree(root)
    todo = [t for t in mdhtml.plan(root, paths, files) if not only or t[0] in only]
    if not todo:
        print("OK: every tested card has its page")
        return 0
    failed = 0
    for card, md, why in todo:
        if not convert:
            print(f"{why:8} {card}  {md}")
            continue
        state, missing = mdhtml.convert(md, root)
        made = mdhtml.target(md, root)
        page = (root / made).read_text(encoding="utf-8") if state == "written" else ""
        lost = (
            mdhtml.lost_words((root / md).read_text(encoding="utf-8"), page)
            if page and not (mdhtml.is_front(md) or md.endswith(".html"))
            else {}
        )
        if lost or missing:
            failed += 1
        print(
            f"{state:8} {card}  {made}"
            + (f"  LOST {dict(list(lost.items())[:5])}" if lost else "")
            + (f"  NO FIGURE {missing}" if missing else "")
        )
    return 1 if failed else 0


def _check_bridge() -> int:
    from alpha_research.research_pack.home import bridge

    bad = 0
    for path, model in (
        (bridge.queue_path(), bridge.Queue),
        (bridge.notes_path(), bridge.Notes),
    ):
        _, why = bridge.load(path, model)
        print(f"{path.name}: {why or 'ok'}")
        bad += bool(why) and why != "missing"
    return 1 if bad else 0


def _export(folder: Path, ref: str) -> int:
    from alpha_research.research_pack.home import friends, state
    from alpha_research.research_pack.home.gitsrc import SGT
    from core.paths import shared_path

    root = Path(__file__).resolve().parents[3]
    home = state.Home(
        root, shared_path("ibkr_analytics.db"), ref=ref, data=shared_path("data")
    )  # no reports folder: only committed pages can be chosen
    s, bad = friends.export(home, folder.resolve(), datetime.now(SGT))
    print(f"cards in ({len(s.cards)}): {' '.join(s.cards)}")
    for card, why in s.cards_out.items():
        print(f"out      {card}  {why}")
    for path, why in s.refused.items():
        print(f"refused  {path}  {why}")
    for line in s.findings_dropped:
        print(f"finding  {line}")
    for line in bad:
        print("FAIL", line)
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    count = sum(p.is_file() for p in folder.rglob("*"))
    print(
        f"{'FAIL' if bad else 'OK'}: {count} files, {size / 1e6:.1f} MB in {folder}; {len(bad)} hit(s). Nothing was uploaded."
    )
    return 1 if bad else 0


def run(args) -> int:
    from alpha_research.research_pack.home import bridge, charter
    from alpha_research.research_pack.home.gitsrc import SGT

    today = datetime.now(SGT).date()
    try:
        if args.home_cmd == "serve":
            from alpha_research.research_pack.home.server import serve

            serve(args.port, fetch=not args.no_fetch)
        elif args.home_cmd == "build":
            from alpha_research.research_pack.home import server

            print(server.build(args.out or server.reports_dir() / "研究主页.html"))
        elif args.home_cmd == "export":
            return _export(args.folder, args.ref)
        elif args.home_cmd == "publish":
            from alpha_research.research_pack.home import friends_publish

            return friends_publish.run(
                Path(__file__).resolve().parents[3],
                args.ref,
                datetime.now(SGT),
                dry=args.dry_run,
                release=args.release,
            )
        elif args.home_cmd == "check":
            return _check(args.reports)
        elif args.home_cmd == "reading":
            from alpha_research.research_pack.home import reading
            from core.paths import shared_path

            root = Path(__file__).resolve().parents[3]
            return reading.report(shared_path("data"), root, args.check)
        elif args.home_cmd == "sync-reading":
            from alpha_research.research_pack.home import readclone

            st = readclone.sync()
            kept = f"  your own versions: {', '.join(st.mine)}" if st.mine else ""
            print(f"{st.state}  {st.sha[:8]}  {st.detail}{kept}".rstrip())
            return 1 if st.state == "error" else 0
        elif args.home_cmd == "pages":
            return _pages(args.convert, args.card)
        elif args.home_cmd == "stamp":
            charter.stamp(Path(__file__).resolve().parents[3], args.ids)
        elif args.home_cmd == "check-bridge":
            return _check_bridge()
        elif args.home_cmd == "queue":
            goal = bridge.Goal(
                id=args.id,
                who=args.who,
                status=args.status,
                line=args.line,
                kind=args.kind,
                pr=args.pr,
                cards=args.card,
            )
            bridge.set_goal(bridge.queue_path(), goal)
        elif args.home_cmd == "ask":
            if args.drop:
                bridge.set_ask(bridge.queue_path(), None, drop=args.id)
            elif not args.question:
                sys.exit("give --question, or --drop")
            else:
                ask = bridge.Ask(
                    id=args.id,
                    title=args.title,
                    question=args.question,
                    since=args.since or today,
                    default=args.default,
                    link=args.link,
                    reply=args.reply,
                    rank=args.rank,
                )
                bridge.set_ask(bridge.queue_path(), ask)
        elif args.home_cmd == "note":
            note = bridge.Note(
                topic=args.topic,
                date=args.date or today,
                who=args.who,
                text=args.text,
                link=args.link,
            )
            bridge.add_note(bridge.notes_path(), note)
    except (ValueError, KeyError) as exc:  # a pydantic ValidationError is a ValueError
        print(exc, file=sys.stderr)
        return 1
    return 0
