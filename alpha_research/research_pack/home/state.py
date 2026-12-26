"""Everything the home page shows, read live and parsed only when a source changed (G191)."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

from alpha_research.research_pack.home import (
    bridge,
    charter,
    curves,
    effort,
    figures,
    findings_view,
    github,
    layer,
    outputs,
    pipeline,
    records,
    reports,
    strengths,
    threads,
)
from alpha_research.research_pack.home.gitsrc import SGT, Commit, GitSource

LOG = logging.getLogger(__name__)
CARD_REASONS_ZH = "alpha_research/research/card_reasons_zh.yaml"
OURS = (charter.ZH, charter.CARDS_ZH, CARD_REASONS_ZH)
READ_ALSO = (reports.OVERRIDES, reports.RENAMES)  # in the repo, read as it stands
PACKAGE_ROOT = Path(__file__).resolve().parents[3]
QUEUE_OLD = timedelta(hours=24)
WEEKS = 6
STILL_WRITING = timedelta(
    hours=24
)  # a run this new may be recorded before its files are all there
#: what the page lacks while one of these files cannot be read, in the reader's words
WITHOUT = {
    "cards_zh.yaml": "部分卡片没有中文名",
    "card_reasons_zh.yaml": "部分卡片的理由只有英文",
    "methodology_zh.yaml": "部分原则只有英文",
    "card_reports.yaml": "手工指定的报告没有生效，部分卡片的报告按钮可能不对",
    "report_names.yaml": "改过名的报告页可能找不到",
    "models.yaml": "交互曲线和同族的卡暂时不全",
    "findings.yaml": "这个研究的发现暂时不显示",
    "theme.yaml": "这个主题暂时不显示",
}


@dataclass
class Source:
    """One line of the page's last table: what was read, when, and how fresh it is."""

    name: str
    read_at: datetime
    as_of: str
    live: str  # 实时 | 上次抓取为止
    problem: str = ""
    detail: str = ""  # commit ids and paths, for the folded line of the page


@dataclass
class Repo:
    """Everything parsed from one commit."""

    sha: str
    at: datetime
    paths: List[str]
    files: Dict[str, str]
    history: List[Commit]
    prs: List[effort.MergedPR]
    borrowed: List[
        str
    ]  # our own Chinese files not in this commit yet, read beside the code
    unread: Dict[str, str] = field(
        default_factory=dict
    )  # path -> why it cannot be read, in Chinese


@dataclass
class View:
    now: datetime
    repo: Repo
    rows: List[pipeline.Row]
    ledger: List[Dict]
    pool: List[Dict]
    blocks: Dict[str, charter.Block]
    zh: dict
    in_force: str
    reporting: Dict[str, charter.Block]
    reporting_status: str
    queue: Optional[bridge.Queue]
    queue_problem: str
    notes: List[bridge.Note]
    notes_problem: str
    budget: Dict[str, Any]
    prs: List[effort.MergedPR]  # merge records plus the PRs only GitHub's list shows
    github_problem: str  # '' when GitHub's list was read
    pr_weeks: List[Dict]
    ledger_weeks: List[Dict]
    card_runs: List[Any]  # trials only a card records (not in the signal ledger)
    themes: List[Dict]
    sources: List[Source] = field(default_factory=list)
    models: Dict[str, Dict[str, str]] = field(
        default_factory=dict
    )  # model id -> {short, name, card, strategy} of the lineage registry
    covers: Dict[str, Any] = field(
        default_factory=dict
    )  # card -> curves.Cover of its recorded run (G213)
    picks: Dict[str, reports.Reports] = field(
        default_factory=dict
    )  # card -> its exploration page, backtest page and related pages (G246)
    outputs: Dict[str, Any] = field(
        default_factory=dict
    )  # card -> [(EDA folder, [outputs.Item])]: the saved files of its EDAs (G232)
    reading: Any = (
        None  # readclone.Status of the reading clone JupyterLab serves, or None
    )
    covers_problem: str = ""  # '' or why the saved runs could not be read
    figures: Dict[str, Any] = field(
        default_factory=dict
    )  # card without a recorded run -> figures.Figure, its cover (G277)
    figures_problem: str = ""  # '' or the pages and notebooks that could not be read
    db_problem: str = (
        ""  # '' or why the ledger could not be read: no count on the page holds then
    )
    reports_missing: str = (
        ""  # '' or that the owner's reports folder is not where it should be
    )
    arrived: Optional[List[reports.Arrived]] = field(
        default_factory=list
    )  # the report pages of the last week (G272); None when they could not be listed

    def bucket(self, name: str) -> List[pipeline.Row]:
        return sorted(
            (r for r in self.rows if r.bucket == name),
            key=lambda r: (r.date, r.id),
            reverse=True,
        )


def _zh_gaps(rows: List[pipeline.Row]) -> str:
    """Cards whose reason shows in English: the record moved on after its Chinese was written, or it has none. The
    commit hook sees only the first of the two in the repository; a new row of the trial ledger shows up here.
    """
    said = {"旧": "理由变了，中文还是旧的", "没写": "还没有中文"}
    parts = [
        f"{words}：{'、'.join(r.id for r in rows if r.zh_gap == gap and r.bucket != 'method')}"
        for gap, words in said.items()
        if any(r.zh_gap == gap and r.bucket != "method" for r in rows)
    ]
    return "；".join(parts)


def _dict(text: str) -> dict:
    return pipeline.read_yaml(text or "")[0]


def _models(files: Dict[str, str]) -> List[dict]:
    """The entries of the lineage registry that can be read."""
    listed = pipeline.read_yaml(files.get(threads.MODELS, ""), list)[0]
    return [m for m in listed if isinstance(m, dict)]


def _by_id(models: List[dict]) -> Dict[str, dict]:
    return {str(m["id"]): m for m in models if m.get("id")}


def _unread(files: Dict[str, str]) -> Dict[str, str]:
    """path -> why, for every file the page reads and cannot. A findings file that cannot be read is taken out of
    ``files``, so that its readers never meet it."""
    out = dict(pipeline.unread_files(files))
    for p, why in (
        (charter.CARDS_ZH, charter.unread(files.get(charter.CARDS_ZH, ""))),
        (CARD_REASONS_ZH, charter.unread(files.get(CARD_REASONS_ZH, ""))),
        (charter.ZH, charter.zh_unread(files.get(charter.ZH, ""))),
    ):
        if why:
            out[p] = why
    for p in findings_view.findings_paths(list(files)):
        listed = pipeline.read_yaml(files[p])[0].get("findings") or []
        if p not in out and not isinstance(listed, list):
            out[p] = "读不出来（内容的格式不对）"
        if p in out:
            files.pop(p)
    return out


def named(x: bridge.Ask) -> FrozenSet[str]:
    """The cards one question names."""
    return frozenset(
        pipeline.ids_in(
            " ".join(filter(None, (x.question, x.reply, x.default, x.link)))
        )
    )


def asked(queue: Optional[bridge.Queue]) -> FrozenSet[str]:
    """Cards an open question for the owner names."""
    return frozenset(
        c for x in (queue.waiting_on_owner if queue else []) for c in named(x)
    )


def _what_is_wrong(exc: Exception) -> str:
    """Why a page or notebook could not be read, in the reader's words."""
    if isinstance(exc, json.JSONDecodeError):
        return "的内容不完整"
    if isinstance(exc, OSError):
        return "打不开"
    return f"的格式不对（{type(exc).__name__}）"


def _no_figure(card: str, path: str, text: str) -> str:
    """'' for a page without a chart or picture; a line for one that has them and none could be read."""
    if path.endswith(".html") and any(
        p.search(figures._lean(text))
        for p in (figures._CALL, figures._FIGS, figures._BOOK)
    ):
        return f"{card} 的探索页里有图，但读不出来（文件可能不完整）：{path.rsplit('/', 1)[-1]}"
    return ""


def _unread_cover(
    runs: List[Dict], pool: List[Dict], card: str, own: str, exc: Exception
) -> Dict[str, Any]:
    """The cover of a run whose files could not be read: its record without a curve; {} when even that fails."""
    try:
        run = curves.choose(runs, pool, card, own)
        if run is None:
            return {}
        kind = (
            "screen"
            if run["table"] == "signal_ledger"
            else "late"
            if run.get("late")
            else "review"
        )
        return {
            card: curves.Cover(
                card,
                run["run"],
                kind,
                run["table"],
                f"{run['at']:%Y-%m-%d}",
                run["verdict"],
                problem=f"这次运行的文件读不出来（{type(exc).__name__}）",
            )
        }
    except Exception:
        LOG.exception("no record read for %s", card)
        return {}


class Home:
    """Builds a :class:`View` on demand. One instance is shared by the server's threads."""

    def __init__(
        self,
        repo: Path,
        db: Path,
        ref: str = "origin/main",
        data: Optional[Path] = None,
        reports_dir: Optional[Path] = None,
    ):
        self.src, self.db = GitSource(repo, ref), db
        self.reports_dir = reports_dir  # the owner's reports folder: copies of pages, a card's report when no committed page exists (G224)
        self.data = data  # data/ of the main checkout: the saved runs the strategy cards' covers are read from (G213)
        self._reader = curves.Reader(data) if data else None
        self._covers: Tuple[Any, Dict[str, Any], str] = (None, {}, "")
        self._covers_again: List[str] = []  # cards whose run is read again next time
        self.fetch_error = ""
        self.reading: Optional[
            Callable[[], Any]
        ] = None  # the reading clone's status (readclone.Status), set by the server
        self._outputs: Tuple[Any, Dict[str, Any]] = (None, {})
        self._wide: Tuple[str, FrozenSet[str]] = ("", frozenset())
        self._model_cache: Tuple[Any, Dict[str, Dict[str, str]]] = (None, {})
        self.browser: Optional[
            Callable[[], Any]
        ] = None  # the research browser's build status (browser.Status), set by the server
        self._lock = threading.Lock()
        self._repo: Optional[Repo] = None
        self._records: Tuple[Any, Tuple[List[Dict], List[Dict]]] = (None, ([], []))
        self._changes: Tuple[str, Dict] = ("", {})
        self._github: Tuple[List[Dict], str, Optional[datetime]] = ([], "还没读过", None)
        self._pr_files: Dict[
            int, List[Dict]
        ] = {}  # PR -> its files; a merged PR's never change
        self._rows: Tuple[Any, List[pipeline.Row]] = (None, [])
        self._pick_cache: Tuple[Any, Dict[str, reports.Reports]] = (None, {})
        self._arrivals: Tuple[Any, List[reports.Arrived]] = (None, [])
        self._kinds: Tuple[str, Dict[str, List[str]]] = ("", {})
        self._band_picks: Tuple[Any, Dict[str, Optional[reports.Reports]]] = (None, {})
        self._figures_read: Dict[
            Any, Tuple[Any, str]
        ] = (
            {}
        )  # a page's or notebook's content id -> its main figure, or why it could not be read (G277)

    # ------------------------------------------------------------------ sources
    def repo(self, sha: str = "") -> Repo:
        sha = sha or self.src.sha()
        if self._repo and self._repo.sha == sha:
            return self._repo
        paths = self.src.paths(sha)
        want = pipeline.needed(paths) + [
            charter.CHARTER,
            charter.REPORTING,
            *threads.tracker_paths(paths),
            *findings_view.findings_paths(paths),  # the findings library (G247)
            threads.MODELS,
            *OURS,
            *READ_ALSO,
        ]
        files = self.src.texts(sha, want)
        borrowed = []
        for p in OURS:
            if p not in files and (PACKAGE_ROOT / p).exists():
                files[p] = (PACKAGE_ROOT / p).read_text(encoding="utf-8")
                borrowed.append(p)
        history = self.src.history(sha)
        new_cards = {
            sha
            for per in self.card_changes(sha, history).values()
            for sha, ch in per.items()
            if ch.created
        }
        self._repo = Repo(
            sha,
            self.src.commit_time(sha),
            paths,
            files,
            history,
            effort.merged_prs(history, new_cards),
            borrowed,
            _unread(files),
        )
        return self._repo

    def card_changes(self, sha: str, history: List[Commit]) -> Dict[str, Dict]:
        """card -> commit -> what changed on it; computed once per commit of main."""
        if self._changes[0] != sha:
            self._changes = (sha, threads.card_changes(self.src, history))
        return self._changes[1]

    def fetch_github(self) -> str:
        """Read GitHub's list of merged PRs (``gh``); returns why it failed, or ''.

        The files, which say what kind of work a PR was, are asked for once and only for the PRs that have no merge
        commit of their own on main (G277)."""
        listed, why = github.read(self.src.repo)
        if listed:
            with self._lock:
                known = {p.pr for p in self.repo().prs}
            numbers = [p["number"] for p in listed if isinstance(p.get("number"), int)]
            want = [n for n in numbers if n not in known and n not in self._pr_files]
            if want:
                got, why = github.files(self.src.repo, want)
                self._pr_files.update(got)
            listed = [
                {**p, "files": self._pr_files[p["number"]]}
                if p.get("number") in self._pr_files
                else p
                for p in listed
            ]
        with self._lock:
            self._github = (listed, why, datetime.now(SGT))
        return why

    def _ledger(self) -> Tuple[List[Dict], List[Dict]]:
        key = records.stamp(self.db)
        if not key or key != self._records[0]:
            self._records = (key, records.read(self.db))
        return self._records[1]

    def _budget(
        self, now: datetime, rows: List[Dict], runs: Sequence = ()
    ) -> Dict[str, Any]:
        """This week's trial slots, from the lead's plan when it is for this week."""
        week = effort.monday(now.date())
        out: Dict[str, Any] = {
            "used": effort.ledger_by_week(rows, [week], runs)[0]["trials"],
            "cap": None,
            "why": "",
        }
        try:
            plan = json.loads(bridge.plan_path().read_text(encoding="utf-8"))
            if str(plan["week_start"]) == week.isoformat():
                out["cap"] = int(plan["trial_cap"])
            else:
                out["why"] = f"主管的周计划文件还是 {plan['week_start']} 那一周的"
        except FileNotFoundError:
            out["why"] = "没有周计划文件"
        except (OSError, ValueError, KeyError, TypeError) as exc:
            out["why"] = f"周计划文件读不出来（{type(exc).__name__}）"
        return out

    # ------------------------------------------------------------------ for the band of a saved page (G272)
    def page_kinds(self, sha: str) -> Dict[str, List[str]]:
        """``page_kinds.yaml`` as it stands on main at ``sha``; the copy beside the code while main has none."""
        if not sha or self._kinds[0] != sha:
            spec = f"{sha}:{reports.PAGE_KINDS}"
            blob = self.src.read([spec]).get(spec) if sha else None
            if blob is None:
                beside = PACKAGE_ROOT / reports.PAGE_KINDS
                blob = beside.read_bytes() if beside.exists() else b""
            self._kinds = (sha, reports.kinds_by_hand(blob.decode("utf-8", "replace")))
        return self._kinds[1]

    def card_pages(self, card: str, sha: str) -> Optional[reports.Reports]:
        """One card's two pages and its related ones, at ``sha``, without building the whole view."""
        names = reports.names_in(self.reports_dir) if self.reports_dir else []
        # as _picks: good while main and the folder stay as they are, and the ledger, which names the run on the cover
        key = (sha, names, records.stamp(self.db))
        with self._lock:
            if self._band_picks[0] != key:
                self._band_picks = (key, {})
            found = self._band_picks[1]
            if card not in found:
                repo = self.repo(sha)
                moved = pipeline.moved_dates(repo.history)
                got = reports.picks(repo.paths, repo.files, [card], names, moved)
                found[card] = got.get(card) and reports.follow(
                    got[card], self._drawn(card, reports.spec_folders(got))
                )
            return found[card]

    def _drawn(self, card: str, own: Dict[str, str]) -> str:
        """The run on the card's cover, '' when it has none or the ledger cannot be read."""
        if self._reader is None:
            return ""  # no saved runs: no cover to follow
        try:
            runs, pool = records.runs(self.db), self._ledger()[1]
        except (OSError, records.sqlite3.Error, ValueError, KeyError, TypeError):
            return ""
        run = curves.choose(runs, pool, card, own.get(card, ""))
        return run["run"] if run else ""

    # ------------------------------------------------------------------ the view
    def view(self, now: Optional[datetime] = None) -> View:
        with self._lock:
            return self._view(now or datetime.now(SGT))

    def _view(self, now: datetime) -> View:
        repo = self.repo()
        db_problem = ""
        try:
            ledger, pool = self._ledger()
        except (
            OSError,
            records.sqlite3.Error,
            ValueError,
            KeyError,
            TypeError,
        ) as exc:
            ledger, pool, db_problem = [], [], f"读不到账本：{exc}"
        queue, q_why = bridge.load(bridge.queue_path(), bridge.Queue)
        notes, n_why = bridge.load(bridge.notes_path(), bridge.Notes)
        running: Dict[str, List[str]] = {}
        for g in queue.goals if queue else []:
            if g.status in ("running", "review"):
                for c in g.cards:
                    running.setdefault(c, []).append(g.id)
        f = repo.files
        key = (
            repo.sha,
            self._records[0],
            db_problem,
            now.date(),
            json.dumps(running, sort_keys=True),
        )
        if self._rows[0] != key:
            self._rows = (
                key,
                pipeline.build(
                    f,
                    repo.history,
                    ledger,
                    pool,
                    charter.card_lines(
                        f.get(charter.CARDS_ZH, ""),
                        {
                            k: v[0]
                            for k, v in pipeline.cards(
                                f.get(pipeline.IDEAS, "")
                            ).items()
                        },
                    ),
                    now.date(),
                    running,
                    _dict(f.get(CARD_REASONS_ZH, "")),
                ),
            )
            if db_problem:  # no run is known, so no card is said to be untested
                for r in self._rows[1]:
                    r.unsure = True
        rows = self._rows[1]
        runs = [t for r in rows for t in r.trials if t.source != "ledger"]
        listed, gh_why, _ = self._github
        prs = repo.prs + github.extra(listed, {p.pr for p in repo.prs})
        mondays = effort.weeks(now.date(), WEEKS)[::-1]  # this week first
        out = View(
            now=now,
            repo=repo,
            rows=rows,
            ledger=ledger,
            pool=pool,
            blocks=charter.parse(f.get(charter.CHARTER, "")),
            in_force=charter.in_force(f.get(charter.CHARTER, "")),
            reporting=charter.parse(f.get(charter.REPORTING, "")),
            reporting_status=charter.in_force(f.get(charter.REPORTING, "")),
            zh=charter.load_zh(f.get(charter.ZH, "")),
            queue=queue,
            queue_problem=q_why,
            notes=notes.notes if notes else [],
            notes_problem=n_why,
            budget=self._budget(now, ledger, runs),
            prs=prs,
            github_problem=gh_why,
            pr_weeks=effort.by_week(prs, mondays),
            ledger_weeks=effort.ledger_by_week(ledger, mondays, runs),
            card_runs=runs,
            themes=_themes(f, rows),
            models=self._model_names(repo),
            db_problem=db_problem,
            reports_missing="找不到这个文件夹"
            if self.reports_dir and not self.reports_dir.is_dir()
            else "",
        )
        out.picks = self._picks(repo, rows)
        out.outputs = self._eda_outputs(repo, rows)
        out.reading = self.reading() if self.reading else None
        out.covers, out.covers_problem = self._cover_runs(
            repo, pool, rows, out.picks, now
        )
        # a reason that quotes a replay number says which months the replay covers, from the run's own record
        for r in rows:
            c = out.covers.get(r.id)
            r.replay = c.replay if c and "回放" in r.reason_zh else ("", "")
        # the button opens the page of the run on the cover: one choice of run for both (G287)
        out.picks = {
            card: reports.follow(got, out.covers[card].run)
            if card in out.covers
            else got
            for card, got in out.picks.items()
        }
        out.figures, out.figures_problem = self._figures(out)
        out.arrived = self._arrived(repo, now)
        out.sources = self._sources(out, db_problem)
        return out

    def _model_names(self, repo: Repo) -> Dict[str, Dict[str, str]]:
        """model id -> its short and its full name, its card and its strategy (cached while main stays as it is)."""
        if self._model_cache[0] != repo.sha:
            self._model_cache = (
                repo.sha,
                {
                    k: {
                        "short": curves.short_model(m),
                        "name": str(m.get("name", "")),
                        "card": str(m.get("card") or ""),
                        "strategy": str(m.get("strategy_id") or ""),
                    }
                    for k, m in _by_id(_models(repo.files)).items()
                },
            )
        return self._model_cache[1]

    def _eda_outputs(self, repo: Repo, rows: List[pipeline.Row]) -> Dict[str, Any]:
        """Each card's EDA folders with their committed files, sizes and one line each (cached while main stays as it is)."""
        if self._outputs[0] != repo.sha:
            found: Dict[str, Any] = {}
            for r in rows:
                if not r.edas:
                    continue
                folders = outputs.folders(r.id, repo.paths, repo.files)
                if folders:
                    found[r.id] = [
                        (f, outputs.listing(f, repo.paths, self.src.sizes(repo.sha, f)))
                        for f in folders
                    ]
            self._outputs = (repo.sha, found)
        return self._outputs[1]

    def _picks(
        self, repo: Repo, rows: List[pipeline.Row]
    ) -> Dict[str, reports.Reports]:
        """Each card's two pages and its related ones (DX178). Cached while main and the reports folder stay as they are."""
        names = reports.names_in(self.reports_dir) if self.reports_dir else []
        key = (repo.sha, tuple(names))
        if self._pick_cache[0] != key:
            moved = pipeline.moved_dates(repo.history)
            shared = reports.declared(repo.files.get(reports.OVERRIDES, ""))
            have = [
                r.id for r in rows if r.edas or r.specs or r.trials or r.id in shared
            ]
            self._pick_cache = (
                key,
                reports.picks(repo.paths, repo.files, have, names, moved),
            )
        return self._pick_cache[1]

    def _arrived(self, repo: Repo, now: datetime) -> Optional[List[reports.Arrived]]:
        """新到的页 (G272): the report pages of the last week, with their kind, card and name. Cached while main, the
        reports folder and the day stay as they are; None when they could not be listed, tried again next time.
        """
        names = reports.names_in(self.reports_dir) if self.reports_dir else []
        key = (repo.sha, tuple(names), now.date())
        if self._arrivals[0] != key:
            try:
                got = self._named_arrivals(repo, names, now)
            except Exception:  # the list is lost, the page stays
                LOG.exception("the new pages could not be listed")
                return None
            self._arrivals = (key, got)
        return self._arrivals[1]

    def _named_arrivals(
        self, repo: Repo, names: List[str], now: datetime
    ) -> List[reports.Arrived]:
        moved = reports.renames(repo.files.get(reports.RENAMES, ""))
        items = reports.arrived(repo.history, repo.paths, moved, names, now.date())
        by_hand = self.page_kinds(repo.sha)
        copies = self._copies(repo, [x for x in items if x.where == "reports"])
        items = [x for x in items if x.where == "repo" or x.path not in copies]
        # one read for the committed pages whose file name has no Chinese: their <title> names them
        unnamed = [
            x.path
            for x in items
            if x.where == "repo" and not reports.name_title(x.path)
        ]
        markup = self.src.read([f"{repo.sha}:{p}" for p in unnamed])
        out, seen = [], {}
        for x in items:
            title = reports.name_title(x.path)
            if not title:
                if x.where == "repo":
                    head = markup.get(f"{repo.sha}:{x.path}", b"")[:65536]
                else:
                    with open(self.reports_dir / x.path, "rb") as f:
                        head = f.read(65536)
                title = reports.markup_title(head.decode("utf-8", "replace"))
            title = title or x.path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            kind = reports.page_kind(x.path, by_hand)
            if kind == reports.HOME_COPY:
                continue
            if kind == reports.UNKNOWN.key:
                kind = reports.said_kind(x.path) or kind
            card = layer.about(x.path)[1]
            key = reports.same_page_key(card, title)
            if x.where == "reports" and seen.get(key, set()) & {
                kind,
                reports.UNKNOWN.key,
            }:
                continue  # the committed page again, under another file name
            if x.where == "repo":
                seen.setdefault(key, set()).add(kind)
            out.append(replace(x, kind=kind, card=card, title=title))
        return out

    def _copies(self, repo: Repo, local: List[reports.Arrived]) -> Set[str]:
        """The files of the reports folder that are a committed file again, byte for byte."""
        if not local:
            return set()
        by_size: Dict[int, List[str]] = {}
        for path, size in self.src.sizes(repo.sha, ".").items():
            by_size.setdefault(size, []).append(path)
        data: Dict[str, bytes] = {}
        for x in local:
            file = self.reports_dir / x.path
            if file.stat().st_size in by_size:
                data[x.path] = file.read_bytes()
        same = self.src.blobs(
            repo.sha, sorted({p for d in data.values() for p in by_size[len(d)]})
        )
        return {
            name
            for name, d in data.items()
            if hashlib.sha1(b"blob %d\0" % len(d) + d).hexdigest()
            in {same[p] for p in by_size[len(d)] if p in same}
        }

    def _cover_runs(
        self,
        repo: Repo,
        pool: List[Dict],
        rows: List[pipeline.Row],
        picks: Dict[str, reports.Reports],
        now: datetime,
    ) -> Tuple[Dict[str, Any], str]:
        """card -> the cover of its recorded run, read from the saved files; cached until the ledger or main moves.

        A run that cannot be read costs its own card its curve and nothing else; it is read again next time, and so is a
        run recorded within the last day whose files are not all there yet.
        """
        if self._reader is None:
            return {}, "没有给出 data 文件夹"
        key = (repo.sha, self._records[0])
        same = self._covers[0] == key
        want = self._covers_again if same else [r.id for r in rows]
        if same and not want:
            return self._covers[1], self._covers[2]
        try:
            runs = records.runs(self.db)
        except (OSError, records.sqlite3.Error, ValueError) as exc:
            self._covers = (None, {}, "")  # nothing is kept: the next view tries again
            return {}, f"读不到保存的运行：{exc}"
        reg = _models(repo.files)
        models = {str(m["run"]): str(m.get("id", "")) for m in reg if m.get("run")}
        curve_files = {
            str(m["run"]): str(m["curve"])
            for m in reg
            if m.get("run") and m.get("curve")
        }
        names = {str(m["id"]): str(m.get("name", "")) for m in reg if m.get("id")}
        shorts = {k: curves.short_model(m) for k, m in _by_id(reg).items()}
        own = reports.spec_folders(picks)

        def read(cards: List[str]) -> Dict[str, Any]:
            return curves.covers(
                runs,
                pool,
                cards,
                self._reader,
                lambda p: self._text(repo, p),
                models,
                curve_files,
                lambda p: self._blob(repo, p),
                own,
            )

        bad: Dict[str, str] = {}
        try:
            got = read(want)
        except (
            Exception
        ):  # one run's file is not what it should be: read the cards one by one
            LOG.exception("the saved runs could not be read together")
            got = {}
            for card in want:
                try:
                    got.update(read([card]))
                except Exception as exc:
                    bad[card] = type(exc).__name__
                    got.update(_unread_cover(runs, pool, card, own.get(card, ""), exc))
        found = {**(self._covers[1] if same else {}), **got}
        fresh = {
            x["run"]
            for x in runs
            if not x.get("late") and now - x["at"] < STILL_WRITING
        }
        writing = []
        for card, c in got.items():
            c.model_name = names.get(c.model, "")
            c.bench_name = names.get(c.bench_model, "")
            c.model_short = shorts.get(c.model, "")
            c.bench_short = shorts.get(c.bench_model, "")
            if c.problem.startswith(curves.MISSING) and c.run in fresh:
                writing.append(card)
                c.problem = "曲线文件还没写好，稍后自动再读"
        try:
            strengths.attach(got, rows, runs, self._reader)
        except Exception:  # the sentences are lost, the cards and curves stay
            LOG.exception("no sentence written for the covers")
        self._covers_again = sorted({*bad, *writing})
        problem = (
            "这几张卡的运行读不出来，别的不受影响："
            + "；".join(f"{card}（{why}）" for card, why in bad.items())
            if bad
            else ""
        )
        self._covers = (key, found, problem)
        return found, problem

    def _text(self, repo: Repo, path: str) -> str:
        """A committed text file of main (a study's log), or ''."""
        if path in repo.files:
            return repo.files[path]
        return self.src.texts(repo.sha, [path]).get(path, "")

    def _figures(self, v: View) -> Tuple[Dict[str, Any], str]:
        """The cover of every card without a recorded run: the main figure of its own exploration (G277, DX188).

        Its exploration page first, then its studies' notebooks, the newest study first. A file is read once and kept
        by its content id: a new page costs one read, an unchanged one none.
        """
        want: Dict[str, List[Tuple[str, str]]] = {}
        for r in v.rows:
            if r.id in v.covers or r.bucket == "method":
                continue
            got = v.picks.get(r.id)
            page = got.exploration.page if got and got.exploration else None
            books = [
                outputs.notebook(folder, v.repo.paths)
                for folder, _ in reversed(v.outputs.get(r.id, []))
            ]
            want[r.id] = [(page.where, page.path)] if page else []
            want[r.id] += [("repo", b) for b in books if b]
        sha = v.repo.sha
        ids = self.src.blobs(
            sha, sorted({p for q in want.values() for where, p in q if where == "repo"})
        )
        found: Dict[str, Any] = {}
        kept: Dict[Any, Tuple[Any, str]] = {}
        for card, places in want.items():
            for where, path in places:
                file = self.reports_dir / path if where == "reports" else None
                key: Any = None
                try:
                    key = (path, file.stat().st_mtime_ns) if file else ids.get(path)
                    if key not in self._figures_read:
                        text = (
                            file.read_bytes() if file else self._blob(v.repo, path)
                        ).decode("utf-8", "replace")
                        bills = self._reader.bills if self._reader else None
                        got_one = (
                            figures.WORDS
                            if figures.wants_words(text, path)
                            else figures.read(text, path, bills)
                        )
                        self._figures_read[key] = (
                            got_one,
                            "" if got_one else _no_figure(card, path, text),
                        )
                except Exception as exc:  # one page's slip costs one card its picture
                    LOG.warning("no figure read from %s", path, exc_info=True)
                    key = key or path
                    self._figures_read[key] = (
                        None,
                        f"{card} 的图读不出来：{path.rsplit('/', 1)[-1]} {_what_is_wrong(exc)}",
                    )
                kept[key] = self._figures_read[key]
                if kept[key][0] is figures.WORDS:
                    break  # its page asks for words
                if kept[key][0]:
                    found[card] = kept[key][0]
                    break
        self._figures_read = kept
        return found, "；".join(sorted({why for _, why in kept.values() if why}))

    def _blob(self, repo: Repo, path: str) -> bytes:
        """A committed file of main as bytes (a saved CSV.gz), or b''."""
        return self.src.read([f"{repo.sha}:{path}"]).get(f"{repo.sha}:{path}", b"")

    def _sources(self, v: View, db_problem: str) -> List[Source]:
        fetched = self.src.last_fetch()
        same_day = fetched and fetched.date() == v.repo.at.date()
        at = (
            (f"{fetched:%H:%M}" if same_day else f"{fetched:%m-%d %H:%M}")
            if fetched
            else ""
        )
        git = f"{v.repo.at:%m-%d %H:%M} 的版本，" + (f"{at} 抓取" if at else "还没抓取过")
        missing = {"missing": "没有这个文件"}
        newest = max((r["at"] for r in v.ledger), default=None)
        out = [
            Source(
                "卡片、探索分析、设定、报告、合并记录、章程",
                v.now,
                git,
                "上次抓取为止",
                self.fetch_error,
                f"{self.src.ref} 提交 {v.repo.sha[:8]}",
            ),
            Source(
                "GitHub 上已合并改动的列表",
                self._github[2] or v.now,
                f"补上了合并记录里没有的 {len(v.prs) - len(v.repo.prs)} 个"
                if not v.github_problem
                else "—",
                "上次抓取为止",
                v.github_problem,
            ),
            Source(
                "账本和策略池",
                v.now,
                f"最新一行 {newest:%m-%d %H:%M}" if newest else "—" if db_problem else "空",
                "实时",
                db_problem,
            ),
            Source(
                "主管的队列文件",
                v.now,
                f"写于 {v.queue.updated_at.astimezone(SGT):%m-%d %H:%M}"
                if v.queue
                else "—",
                "实时",
                missing.get(v.queue_problem, v.queue_problem),
            ),
            Source(
                "讨论记录文件",
                v.now,
                f"{len(v.notes)} 条"
                if v.notes_problem != "missing"
                else "还没有人写过",  # an optional file: nobody has used it yet, nothing is broken
                "实时",
                v.notes_problem if v.notes_problem != "missing" else "",
            ),
            Source(
                "保存的运行（策略卡片封面的收益曲线）",
                v.now,
                f"{len(v.covers)} 张卡有记录的运行，{sum(1 for c in v.covers.values() if c.curve)} 条曲线",
                "有新记录时重读",
                v.covers_problem,
            ),
            Source(
                "探索页和笔记本（没有回测的卡，封面用里面的第一张图）",
                v.now,
                f"{len(v.figures)} 张卡有图",
                "上次抓取为止",
                v.figures_problem,
            ),
            Source(
                "卡片理由的中文",
                v.now,
                f"{sum(bool(r.reason_zh) for r in v.rows)} 张卡的理由有中文",
                "理由一变，旧的中文就不再显示",
                _zh_gaps(v.rows),
            ),
        ]
        if self.reports_dir:
            pages = [] if v.reports_missing else reports.names_in(self.reports_dir)
            out.append(
                Source(
                    "研究报告文件夹（只在这台电脑上）",
                    v.now,
                    f"{len(pages)} 页" if not v.reports_missing else "—",
                    "实时",
                    v.reports_missing,
                )
            )
        for p, why in sorted(v.repo.unread.items()):
            name = p.rsplit("/", 1)[-1]
            out.append(
                Source(
                    f"读不出来的文件：{name}",
                    v.now,
                    "—",
                    "上次抓取为止",
                    f"{name} {why}：{WITHOUT.get(name, '相关卡片的阶段可能不对')}",
                    p,
                )
            )
        broken = {r.id: r.unread for r in v.rows if r.verdict == pipeline.UNREAD}
        if broken:
            out.append(
                Source(
                    "记录读不出来的卡",
                    v.now,
                    f"{len(broken)} 张",
                    "上次抓取为止",
                    "；".join(f"{c}：{'、'.join(why)}" for c, why in broken.items()),
                )
            )
        stray = {
            r.id: [p.name for p in reports.misnamed(v.picks[r.id])]
            for r in v.rows
            if r.id in v.picks
        }
        if any(stray.values()):
            out.append(
                Source(
                    "名字不合规则的报告页（卡片上没有它的按钮）",
                    v.now,
                    "名字要写成 日期_卡号_短名_种类.html",
                    "上次抓取为止",
                    "；".join(
                        f"{c} 有页面但名字不合规则：{'、'.join(names)}"
                        for c, names in stray.items()
                        if names
                    ),
                )
            )
        b = self.browser() if self.browser else None
        if b is not None:
            built = (
                f"{b.built_at:%m-%d %H:%M} 建好，{b.tests} 个试验页" if b.built_at else "还没建过"
            )
            out.append(
                Source(
                    "研究浏览器的试验页（只读保存的结果，不回测）",
                    b.built_at or v.now,
                    built,
                    "有新记录时重建",
                    ("上次重建失败，旧页面还在：" + b.problem) if b.problem else "",
                    f"建了 {b.seconds:.0f} 秒，提交 {b.sha[:8]}" if b.built_at else "",
                )
            )
        return out

    # ------------------------------------------------------------------ one thread
    def thread(
        self, v: View, card: str, family: bool = False
    ) -> Optional[Dict[str, Any]]:
        """One card's thread, or the threads of its whole family merged; entries are ``(card, entry)``."""
        out = self._thread(v, card)
        if out is None:
            return None
        rest = [self._thread(v, r.id) for r in out["family"]] if family else []
        entries = [(t["row"].id, e) for t in [out, *rest] for e in t["entries"]]
        if rest:  # a PR that names several cards of the family appears once
            seen, once = set(), []
            for c, e in entries:
                if e.what not in ("pr", "tracker") or (e.at, e.title) not in seen:
                    once.append((c, e))
                seen.add((e.at, e.title))
            entries = sorted(once, key=lambda x: threads.order(x[1]), reverse=True)
        out["entries"] = entries
        return out

    def _thread(self, v: View, card: str) -> Optional[Dict[str, Any]]:
        row = next((r for r in v.rows if r.id == card), None)
        if row is None:
            return None
        repo, f = v.repo, v.repo.files
        changes = (
            self._changes[1]
            if self._changes[0] == repo.sha
            else self.card_changes(repo.sha, repo.history)
        )
        if self._wide[0] != repo.sha:
            self._wide = (repo.sha, threads.spread(repo.history, changes, v.rows))
        pre = {}
        for s in row.specs:
            try:
                got = json.loads(f.get(f"{s.folder}/precheck.json", "{}"))
            except ValueError:
                got = {}
            pre[s.folder] = got if isinstance(got, dict) else {}
        tracker = threads.tracker_entries(f)
        texts = [("卡片", pipeline.cards(f[pipeline.IDEAS])[card][1])]
        texts += [("探索分析", f.get(f"{e.folder}/eda.md", "")) for e in row.edas]
        texts += [("研究日志", h + b) for _, h, b, _ in tracker if threads.names(card, h)]
        models = _models(f)
        family = threads.families(pipeline.cards(f[pipeline.IDEAS]), models)
        by_id = {r.id: r for r in v.rows}
        return {
            "row": row,
            "entries": threads.build(
                row,
                repo.history,
                changes.get(card, {}),
                v.ledger,
                pre,
                tracker,
                v.notes,
                texts[0][1],
                self._wide[1],
            ),
            "family": [by_id[c] for c in family.get(card, [])],
            "decisions": threads.decisions(row, texts),
            "models": [m for m in models if m.get("card") == card],
        }


def _themes(files: Dict[str, str], rows: List[pipeline.Row]) -> List[Dict]:
    """Each theme with its state and how many of its cards stand in each list; then the cards of no theme."""
    out = []
    for p, text in sorted(files.items()):
        if not re.search(r"/themes/[^/]+/theme\.yaml$", p):
            continue
        t = _dict(text)
        if not t.get("theme"):  # it cannot be read: the table of sources says so
            continue
        mine = [r for r in rows if r.theme == t.get("theme")]
        out.append(
            {
                "theme": str(t.get("theme")),
                "zh": str(t.get("zh") or ""),
                "opened": str(t.get("opened", "")),
                "open": t.get("status") == "open",
                "folder": p.rsplit("/", 1)[0],
                "cards": [r.id for r in mine],
                "lists": Counter(r.bucket for r in mine),
                "trials": sum(len(r.trials) for r in mine),
                "moved": max([r.date for r in mine], default=""),
            }
        )
    return sorted(out, key=lambda t: (t["open"], t["opened"]), reverse=True)
