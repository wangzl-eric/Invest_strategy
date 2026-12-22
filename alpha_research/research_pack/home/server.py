"""The research browser's server, with the live home page in front (G191).

``/`` is the home page, read from its sources on every request. The browser pages that existed before keep their
addresses under ``/research_browser/``. It listens on this machine only, answers only requests addressed to localhost (so
another web page cannot read it through a renamed host), and serves only the folders named here. ``/lab`` sends a click on
to the same file in JupyterLab (G256, :mod:`lab`).
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import unquote, urlsplit

from alpha_research.research_pack.home import (
    browser,
    findings_view,
    lab,
    outputs,
    page,
    readclone,
    reports,
    state,
)
from alpha_research.research_pack.home.gitsrc import SGT

PORT = 8765
FETCH_EVERY = 600  # seconds between fetches of origin/main
DATA_DIRS = (
    "research_browser",
    "backtest_runs",
    "signal_runs",
)  # what browser pages load
REPO_PAGES = reports.REPO_PAGES
_TOPIC = re.compile(r"^/topic/(IDEA-\d{3})(/family)?/?$")
Reply = Tuple[int, str, bytes]


def reports_dir() -> Path:
    return Path(
        os.getenv("RESEARCH_REPORTS_DIR") or Path.home() / "PA Investment/研究报告"
    ).expanduser()


report_names = reports.names_in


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

    def links(self, base: str = "", view: Optional[state.View] = None) -> page.Links:
        tests = self.data / "research_browser/tests"
        return page.Links(
            base,
            frozenset(p.name for p in tests.glob("*.html")),
            report_names(self.reports),
            view.picks if view else {},
        )

    def get(self, raw: str) -> Reply:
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
        if path in ("/findings", "/findings/"):  # the findings library (G247)
            v = self.home.view()
            return self._html(findings_view.page_html(v, self.links("", v)))
        if topic:
            v = self.home.view()
            th = self.home.thread(v, topic[1], bool(topic[2]))
            if th:
                return self._html(
                    page.topic(v, th, self.links("", v), family=bool(topic[2]))
                )
        elif path.startswith("/repo/"):
            return self._repo(path[len("/repo/") :], "raw=1" in urlsplit(raw).query)
        elif path.startswith("/reports/"):
            return self._file(self.reports, path[len("/reports/") :])
        else:
            top, _, rel = path.lstrip("/").partition("/")
            if (
                top in DATA_DIRS
            ):  # the file must be inside that folder, not only inside data/
                if not rel or rel.endswith("/"):
                    rel += "index.html"
                return self._file(self.data / top, rel)
        return self._none()

    @staticmethod
    def _html(text: str) -> Reply:
        return 200, "text/html; charset=utf-8", text.encode()

    @staticmethod
    def _none() -> Reply:
        return 404, "text/plain; charset=utf-8", "没有这个页面".encode()

    def _file(self, root: Path, rel: str) -> Reply:
        found = _inside(root, rel)
        return (200, _type(found.name), found.read_bytes()) if found else self._none()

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
        if blob is None:
            return self._none()
        if text and not rel.endswith(".json"):
            kind, body = outputs.serve(rel, blob, raw)
            return 200, kind, body
        return 200, _type(rel), blob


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
                except (
                    Exception
                ) as exc:  # noqa: BLE001 — one bad request must not end the server
                    self.log_error("%s: %r", self.path, exc)
                    told = f"页面生成失败：{type(exc).__name__}: {exc}"
                    reply = (500, "text/plain; charset=utf-8", told.encode())
            status, kind, body = reply
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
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

    def fetching() -> None:
        while not stop.is_set():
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
