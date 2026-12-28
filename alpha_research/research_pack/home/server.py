"""The research browser's server, with the live home page in front (G191).

``/`` is the home page, read from its sources on every request. The browser pages that existed before keep their
addresses under ``/research_browser/``. It listens on this machine only, answers only requests addressed to localhost (so
another web page cannot read it through a renamed host), and serves only the folders named here. ``/lab`` sends a click on
to the same file in JupyterLab (G256, :mod:`lab`).

It writes one thing: a line of the strategy basket's own file (G278, :mod:`basket`), on a POST that only a page of this
server can send.
"""

from __future__ import annotations

import html
import json
import mimetypes
import os
import re
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlsplit

from alpha_research.research_pack.home import (
    basket,
    browser,
    closeup,
    findings_view,
    lab,
    layer,
    outputs,
    page,
    readclone,
)
from alpha_research.research_pack.home import reading as column
from alpha_research.research_pack.home import reports, shapes, state
from alpha_research.research_pack.home.gitsrc import SGT
from knowledge.shared import benchmark_lines

PORT = 8765
FETCH_EVERY = 600  # seconds between fetches of origin/main
DATA_DIRS = (
    "research_browser",
    "backtest_runs",
    "signal_runs",
)  # what browser pages load
REPO_PAGES = reports.REPO_PAGES
_TOPIC = re.compile(r"^/topic/(IDEA-\d{3})(/family)?/?$")
_BASKET = re.compile(r"^/basket/(look|keep|drop)$")
FRAMES = "frame-ancestors 'self' http://localhost:* http://127.0.0.1:*"
MOST_BYTES = 2048  # of a POST's body
#: for the one file whose name holds its version; every other answer is read again each time
KEPT = "public, max-age=31536000, immutable"
Reply = Tuple[int, str, bytes]
#: a saved copy of the home page sends the reader to the live one
_TO_HOME = (
    '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=/"><title>研究主页</title>'
    '<p><a href="/">打开研究主页</a></p>'
).encode()
#: a search that names a card by its number: 70, 070, IDEA-070, idea 70
_CARD_ASKED = re.compile(r"(?:idea[-_ ]?)?0*(\d{1,4})", re.I)


def reports_dir() -> Path:
    return Path(
        os.getenv("RESEARCH_REPORTS_DIR") or Path.home() / "PA Investment/研究报告"
    ).expanduser()


report_names = reports.names_in


def _lined(blob: bytes) -> bytes:
    """A page with the benchmark lines on its growth charts (G312). The file is not changed; a line is never a reason
    to lose the page."""
    try:
        return benchmark_lines.on_page(blob)
    except Exception as exc:  # noqa: BLE001
        print(f"no benchmark lines on a page: {exc!r}", file=sys.stderr)
        return blob


def _type(name: str) -> str:
    kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
    return kind + ("; charset=utf-8" if kind.startswith("text/") else "")


def _inside(root: Path, rel: str) -> Optional[Path]:
    """The file ``rel`` under ``root``, or None when it is missing or points outside."""
    try:
        path = (root / rel).resolve()
        path.relative_to(root.resolve())
    except (ValueError, OSError):
        return None
    return path if path.is_file() else None


class App:
    """Maps a path to a reply. No socket here, so the tests call it directly."""

    def __init__(self, home: state.Home, data: Path, reports: Path):
        from alpha_research.research_pack.index import CSS

        self.home, self.data, self.reports, self.css = home, data, reports, CSS
        self.basket = basket.Desk(home, data)
        self.returns = shapes.Returns(self.basket)  # 收益分布 (G306)
        self.closeup = closeup.Closeup(self.basket, self.returns)  # 细看 (G309)
        self._said: Dict[
            tuple, str
        ] = {}  # a page's own short answer, until main or the file moves

    def links(self, base: str = "", view: Optional[state.View] = None) -> page.Links:
        tests = self.data / "research_browser/tests"
        return page.Links(
            base,
            frozenset(p.name for p in tests.glob("*.html")),
            report_names(self.reports),
            view.picks if view else {},
            reader=self.said,
        )

    def said(self, p: "reports.Page") -> str:
        """The page's own short answer (:func:`reports.conclusion`) for its door on the card's page (G272), read from
        the page as it is served (with the Chinese front of an old exploration); '' when it cannot be read.
        """
        try:
            if p.where == "reports":
                found = _inside(self.reports, p.path)
                if not found:
                    return ""
                key, read = (
                    "reports",
                    p.path,
                    found.stat().st_mtime_ns,
                ), found.read_bytes
            else:
                sha = self.home.src.sha()
                spec = f"{sha}:{p.path}"

                def read() -> bytes:
                    blob = self.home.src.read([spec]).get(spec)
                    return self._with_front(blob, p.path, sha) if blob else b""

                key = ("repo", p.path, sha)
            if key not in self._said:
                self._said[key] = reports.conclusion(read().decode("utf-8", "replace"))
            return self._said[key]
        except (
            OSError,
            RuntimeError,
        ) as exc:  # a page that cannot be read says nothing on its door
            print(f"no answer read from {p.path}: {exc!r}", file=sys.stderr)
            return ""

    def get(self, raw: str) -> Reply:
        # the menu entry 研报探索 is offered only while this server makes a page (G298)
        with column.offered(self.data):
            return self._route(raw)

    def _route(self, raw: str) -> Reply:
        path = unquote(urlsplit(raw).path)
        topic = _TOPIC.match(path)
        if path in ("/", "/home"):
            v = self.home.view()
            return self._html(page.home(v, self.links("", v)))
        if (
            path == "/embed"
        ):  # the same page for a frame in the IBKR Analytics app: no title bar of its own (G213)
            v = self.home.view()
            return self._html(page.home(v, self.links("", v), embed=True))
        if path == "/home/state":
            v = self.home.view()
            body = {
                "at": f"{v.now:%Y-%m-%d %H:%M:%S}",
                "html": page.fragment(v, self.links("", v)),
            }
            return 200, "application/json; charset=utf-8", json.dumps(body).encode()
        if path == "/find":  # the search on top of the pages (G272)
            return self._find(urlsplit(raw).query)
        if path in ("/findings", "/findings/"):  # the findings library (G247)
            v = self.home.view()
            return self._html(findings_view.page_html(v, self.links("", v)))
        # the chart library as a file of its own, which the browser keeps (G293)
        if path == basket.PLOTLY_URL:
            return 200, "text/javascript; charset=utf-8", basket.plotly_library()
        if path in ("/reading", "/reading/") and column.folder(self.data).is_dir():
            now = datetime.now(SGT)  # notes on research reports (G298), read live
            return self._html(column.page_html(self.data, self.links(), now))
        if path.startswith("/reading/file/"):  # the original of one note's report
            found = column.original(self.data, path[len("/reading/file/") :])
            if not found:
                return self._none()
            return 200, "application/pdf", found.read_bytes()
        if path in ("/basket", "/basket/"):  # the strategy basket (G278)
            v = self.home.view()
            query = urlsplit(raw).query
            return self._html(self.basket.page(v, self.links("", v), query))
        if path in (
            "/returns",
            "/returns/",
        ):  # every strategy's return distribution (G306)
            v = self.home.view()
            query = urlsplit(raw).query
            return self._html(self.returns.page(v, self.links("", v), query))
        if path in ("/closeup", "/closeup/"):  # one strategy on the bad days (G309)
            v = self.home.view()
            query = urlsplit(raw).query
            return self._html(self.closeup.page(v, self.links("", v), query))
        if topic:
            v = self.home.view()
            th = self.home.thread(v, topic[1], bool(topic[2]))
            if th:
                links = self.links("", v)
                folded = page._safe(
                    "收益分布", lambda: self.returns.card_block(v, th["row"].id, links)
                )
                folded += page._safe(
                    "细看链接",
                    lambda: closeup.link_for([th["row"].id], links.base),
                )
                return self._html(
                    page.topic(v, th, links, family=bool(topic[2]), extra=folded)
                )
        elif path.startswith("/repo/"):
            return self._repo(path[len("/repo/") :], "raw=1" in urlsplit(raw).query)
        elif path.startswith("/reports/"):
            rel = path[len("/reports/") :]
            status, kind, body = self._file(self.reports, rel)
            if kind.startswith("text/html") and "raw=1" not in urlsplit(raw).query:
                body = self._dressed(body, rel, "reports")
            return status, kind, body
        else:
            top, _, rel = path.lstrip("/").partition("/")
            if (
                top in DATA_DIRS
            ):  # the file must be inside that folder, not only inside data/
                if not rel or rel.endswith("/"):
                    rel += "index.html"
                status, kind, body = self._file(self.data / top, rel)
                if kind.startswith("text/html") and "raw=1" not in urlsplit(raw).query:
                    body = layer.no_upload(_lined(body))
                return status, kind, body
        return self._none()

    def _find(self, query: str) -> Reply:
        """A card by its number or a piece of its name: one card opens, several are listed, none says so."""
        said = " ".join((parse_qs(query).get("q") or [""])[0].split())
        if not said:
            return 200, "text/html; charset=utf-8", _TO_HOME
        v = self.home.view()
        number = _CARD_ASKED.fullmatch(said)
        want = f"IDEA-{int(number[1]):03d}" if number else ""
        hits = [r for r in v.rows if r.id == want] or [
            r for r in v.rows if said.lower() in f"{r.id} {r.zh} {r.slug}".lower()
        ]
        if len(hits) != 1:
            return self._html(page.found(v, self.links("", v), said, hits))
        to = f"/topic/{hits[0].id}"
        return self._html(
            f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={to}">'
            f'<title>{hits[0].id}</title><p><a href="{to}">打开 {hits[0].id}</a></p>'
        )

    def post(self, raw: str, body: bytes) -> Reply:
        """The one write: a line of the strategy basket's file (G278). The handler has checked who sends it."""
        what = _BASKET.match(urlsplit(raw).path)
        if not what:
            return self._none()
        status, told = self.basket.post(self.home.view(), what[1], body)
        said = json.dumps(told, ensure_ascii=False).encode()
        return status, "application/json; charset=utf-8", said

    @staticmethod
    def _html(text: str) -> Reply:
        return 200, "text/html; charset=utf-8", _lined(text.encode())

    @staticmethod
    def _none() -> Reply:
        return 404, "text/plain; charset=utf-8", "没有这个页面".encode()

    def _file(self, root: Path, rel: str) -> Reply:
        found = _inside(root, rel)
        return (200, _type(found.name), found.read_bytes()) if found else self._none()

    def _dressed(self, blob: bytes, rel: str, where: str, sha: str = "") -> bytes:
        """A page with its band and without plotly's upload button (G272). The file is not changed; if the band cannot
        be made, the page goes without one, and the button stays hidden."""
        blob = _lined(blob)
        try:
            try:
                sha = sha or self.home.src.sha()
            except RuntimeError:  # no main to read: a band without doors
                sha = ""
            by_hand = self.home.page_kinds(sha)
            kind = reports.page_kind(rel, by_hand)
            if kind == reports.HOME_COPY:
                return _TO_HOME
            doors = self._doors(rel, where, kind, by_hand, sha)
            note = outputs.page_note(rel) or self._stands(layer.about(rel)[1])
            blob = layer.dressed(blob, rel, kind, doors, note, find="/find")
        # the band is never a reason to lose the page
        except Exception as exc:  # noqa: BLE001
            print(f"no band on {rel}: {exc!r}", file=sys.stderr)
        return layer.no_upload(blob)

    def _stands(self, card: str) -> str:
        """Where the page's card stands today, for its band: a saved page still says "建议关闭" long after the decision
        (G284). The state and the result are those of the card's own page, read from the records; '' if they cannot be.
        """
        if not card:
            return ""
        try:
            v = self.home.view()
            row = next((r for r in v.rows if r.id == card), None)
            if row is None:
                return ""
            return (
                f"这张卡现在：{html.escape(page.stands(row, page.owner_cards(v)))}。"
                f'<a href="/topic/{card}">看原因和后来的事</a>'
            )
        except (
            Exception
        ) as exc:  # noqa: BLE001 - the page and its band matter more than this line
            print(f"no state on a page of {card}: {exc!r}", file=sys.stderr)
            return ""

    def _doors(self, rel: str, where: str, kind: str, by_hand, sha: str) -> list:
        """The card's exploration and backtest pages other than this one, as (kind, its name, address)."""
        card = layer.about(rel)[1]
        pair = self.home.card_pages(card, sha) if card and sha else None
        out = []
        for role, pick in (
            (("explore", pair.exploration), ("backtest", pair.backtest)) if pair else ()
        ):
            if not pick:
                continue
            same = {(p.where, p.path) for p in (pick.page, *pick.versions.values())}
            other = reports.page_kind(pick.page.path, by_hand)
            other = other if other in reports.KINDS else role
            if (where, rel) not in same and other != kind:
                out.append(
                    (other, reports.KINDS[other].zh, page.Links().page(pick.page))
                )
        return out

    def _repo(self, rel: str, raw: bool = False) -> Reply:
        """A committed page or one of its assets, from ``origin/main``. A study's text and tables (G232) are rendered
        for reading; ``?raw=1`` gives the file as it is."""
        if ".." in rel.split("/"):
            return self._none()
        text = outputs.openable(rel)
        if not text and not REPO_PAGES.fullmatch(rel):
            return self._none()
        sha = self.home.src.sha()
        blob = self.home.src.read([f"{sha}:{rel}"]).get(f"{sha}:{rel}")
        if blob is None:
            # a page renamed by DX177 still opens at its old address: every new name sits in the same folder
            spec = f"{sha}:{reports.RENAMES}"
            table = self.home.src.read([spec]).get(spec)
            new = reports.renames((table or b"").decode("utf-8", "replace")).get(rel)
            if new:
                rel = new
                blob = self.home.src.read([f"{sha}:{rel}"]).get(f"{sha}:{rel}")
        if blob is None and rel.endswith(".html"):
            # a page left out of git for its size (an episode page) lies in the owner's reports folder, in the folder
            # the committed page links to: the link opens from the card's page too (G274)
            beside = "/".join(rel.split("/")[-2:])
            status, kind, body = self._file(self.reports, beside)
            if status == 200 and not raw:
                body = self._dressed(body, beside, "reports")
            return status, kind, body
        if blob is None:
            return self._none()
        if text and not rel.endswith(".json"):
            kind, body = outputs.serve(rel, blob, raw)
            if rel.endswith(".ipynb") and not raw:
                body = self._dressed(body, rel, "repo", sha)
            return 200, kind, body
        if rel.endswith(".html") and not raw:
            blob = self._dressed(self._with_front(blob, rel, sha), rel, "repo", sha)
        return 200, _type(rel), blob

    def _with_front(self, blob: bytes, rel: str, sha: str) -> bytes:
        """An exploration that may not be edited (its growth chart is older than the shared one, G139) with the Chinese
        front that waits in its study's folder (G284). The file is not changed; without the front the page still opens.
        """
        if not rel.endswith("_数据探索.html"):
            return blob
        try:
            from alpha_research.research_pack.home import mdhtml

            repo = self.home.repo(sha)
            text = mdhtml.over_closed(
                rel,
                blob.decode("utf-8"),
                repo.paths,
                lambda p: self.home._text(repo, p),
            )
            return text.encode("utf-8")
        except Exception as exc:  # noqa: BLE001 - the page matters more than its front
            print(f"no front on {rel}: {exc!r}", file=sys.stderr)
            return blob


def _handler(app: App, port: int):
    hosts = {f"{h}:{port}" for h in ("localhost", "127.0.0.1", "[::1]")}

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "research", ""

        def do_GET(self) -> None:  # noqa: N802 (the base class's name)
            extra: Dict[str, str] = {}
            if self.headers.get("Host", "") not in hosts:
                reply: Reply = (403, "text/plain; charset=utf-8", b"localhost only")
            else:
                try:
                    if urlsplit(self.path).path == "/lab":
                        site = self.headers.get("Sec-Fetch-Site", "")
                        *head, extra = lab.reply(
                            self.path, site, readclone.clone_path()
                        )
                        reply = (head[0], head[1], head[2])
                    else:
                        reply = app.get(self.path)
                        asked = unquote(urlsplit(self.path).path)  # as App.get reads it
                        if asked.rstrip("/") == "/basket":
                            # its script records what was looked at, so no other site may load it in a frame
                            extra = {"Content-Security-Policy": FRAMES}
                        elif asked == basket.PLOTLY_URL:
                            extra = {"Cache-Control": KEPT}
                except (
                    Exception
                ) as exc:  # noqa: BLE001 — one bad request must not end the server
                    self.log_error("%s: %r", self.path, exc)
                    told = f"页面生成失败：{type(exc).__name__}: {exc}"
                    reply = (500, "text/plain; charset=utf-8", told.encode())
            self._send(reply, extra)

        def do_POST(self) -> None:  # noqa: N802
            """Only from a page of this server: another site can send neither this Origin nor, without asking first
            (and nothing here answers that question), this header."""
            host, size = self.headers.get("Host", ""), -1
            told = self.headers.get("Content-Length", "")
            if told.isdecimal() and len(told) < 7:
                size = int(told)
            body = self.rfile.read(max(0, min(size, 16 * MOST_BYTES)))
            plain = "text/plain; charset=utf-8"
            if (
                host not in hosts
                or self.headers.get("Origin") != f"http://{host}"
                or self.headers.get("X-Research-Home") != "basket"
                or self.headers.get_content_type() != "application/json"
            ):
                reply: Reply = (403, plain, b"only from the page itself")
            elif not 0 < size <= MOST_BYTES:
                reply = (413, plain, b"too long")
            else:
                try:
                    reply = app.post(self.path, body)
                except (
                    Exception
                ) as exc:  # noqa: BLE001 — one bad request must not end the server
                    self.log_error("%s: %r", self.path, exc)
                    why = json.dumps({"why": type(exc).__name__}).encode()
                    reply = (500, "application/json; charset=utf-8", why)
            self._send(reply, {})

        def _send(self, reply: Reply, extra: Dict[str, str]) -> None:
            status, kind, body = reply
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", extra.pop("Cache-Control", "no-store"))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "same-origin")
            for name, value in extra.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        do_HEAD = do_GET

        def log_request(self, code="-", size="-") -> None:
            """Errors only."""

    return Handler


def make_app(repo: Optional[Path] = None) -> App:
    from core.paths import shared_path

    home = state.Home(
        repo or state.PACKAGE_ROOT,
        shared_path("ibkr_analytics.db"),
        data=shared_path("data"),
        reports_dir=reports_dir(),
    )
    return App(home, shared_path("data"), reports_dir())


def serve(port: int = PORT, fetch: bool = True) -> None:
    app = make_app()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), _handler(app, port))
    httpd.daemon_threads = True
    stop = threading.Event()
    rebuilder = browser.Rebuilder()
    app.home.browser = lambda: rebuilder.status
    reading = [readclone.Status()]
    app.home.reading = lambda: reading[0]

    warmed = [""]

    def warm() -> None:
        """The pages' view and the basket's curves, made before anyone asks: after a restart, and when main moved on
        (G293). Nothing is written; a look at a basket is recorded by the page's own script.
        """
        try:
            sha = app.home.src.sha()
            if sha != warmed[0]:
                v = app.home.view()
                app.basket.page(v, app.links("", v), "")
                app.returns.books(v)
                warmed[0] = sha
        except (
            Exception
        ) as exc:  # noqa: BLE001 — what cannot be made now is made when it is asked for
            print(f"预热失败：{type(exc).__name__}: {exc}", flush=True)

    def fetching() -> None:
        while not stop.is_set():
            warm()  # before the fetch, which can be slow: a restart is paid for here, not by the first request
            app.home.fetch_error = app.home.src.fetch()
            app.home.fetch_github()
            reading[
                0
            ] = (
                readclone.sync()
            )  # the reading clone JupyterLab serves follows main (G232, G254)
            try:
                rebuilder.tick(
                    app.home.src.sha()
                )  # the browser's test pages follow main (G224)
            except (
                RuntimeError,
                OSError,
            ) as exc:  # a git failure is shown by the fetch line, never fatal
                rebuilder.status.problem = str(exc)[:200]
            warm()  # again, where the fetch brought new commits
            stop.wait(FETCH_EVERY)

    if fetch:
        threading.Thread(target=fetching, daemon=True).start()
    print(f"研究主页  http://localhost:{port}/", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        httpd.server_close()


def build(out: Path) -> Path:
    """The static copy: one self-contained file. Its links to threads and reports need the server."""
    app = make_app()
    app.home.fetch_github()
    v = app.home.view(datetime.now(SGT))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.home(v, app.links(page.BASE, v), live=False), encoding="utf-8")
    return out
