"""The research browser's server, with the live home page in front (G191).

``/`` is the home page, read from its sources on every request. The browser pages that existed before keep their
addresses under ``/research_browser/``. It listens on this machine only, answers only requests addressed to localhost (so
another web page cannot read it through a renamed host), and serves only the folders named here.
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
from typing import List, Optional, Tuple
from urllib.parse import unquote, urlsplit

from alpha_research.research_pack.home import page, state
from alpha_research.research_pack.home.gitsrc import SGT

PORT = 8765
FETCH_EVERY = 600  # seconds between fetches of origin/main
DATA_DIRS = (
    "research_browser",
    "backtest_runs",
    "signal_runs",
)  # what browser pages load
REPO_PAGES = re.compile(
    r"^(knowledge/studies|docs/data/history|docs/plans|alpha_research/research)/[^\\\r\n]+\.(html|png|svg|js|css|json)"
)
_TOPIC = re.compile(r"^/topic/(IDEA-\d{3})(/family)?/?$")
Reply = Tuple[int, str, bytes]


def reports_dir() -> Path:
    return Path(
        os.getenv("RESEARCH_REPORTS_DIR") or Path.home() / "PA Investment/研究报告"
    ).expanduser()


def report_names(folder: Path) -> List[str]:
    """The report pages in the owner's folder, newest first; its own copy of the home page is left out."""
    if not folder.is_dir():
        return []
    files = [
        p for p in folder.iterdir() if p.suffix == ".html" and p.name != "研究主页.html"
    ]
    return [
        p.name for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)
    ]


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

    def links(self, base: str = "") -> page.Links:
        tests = self.data / "research_browser/tests"
        return page.Links(
            base,
            frozenset(p.name for p in tests.glob("*.html")),
            report_names(self.reports),
        )

    def get(self, raw: str) -> Reply:
        path = unquote(urlsplit(raw).path)
        topic = _TOPIC.match(path)
        if path in ("/", "/home"):
            return self._html(page.home(self.home.view(), self.links()))
        if (
            path == "/embed"
        ):  # the same page for a frame in the IBKR Analytics app: no title bar of its own (G213)
            return self._html(page.home(self.home.view(), self.links(), embed=True))
        if path == "/home/state":
            v = self.home.view()
            body = {
                "at": f"{v.now:%Y-%m-%d %H:%M:%S}",
                "html": page.fragment(v, self.links()),
            }
            return 200, "application/json; charset=utf-8", json.dumps(body).encode()
        if topic:
            v = self.home.view()
            th = self.home.thread(v, topic[1], bool(topic[2]))
            if th:
                return self._html(
                    page.topic(v, th, self.links(), family=bool(topic[2]))
                )
        elif path.startswith("/repo/"):
            return self._repo(path[len("/repo/") :])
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

    def _repo(self, rel: str) -> Reply:
        """A committed page or one of its assets, from ``origin/main``."""
        if not REPO_PAGES.fullmatch(rel) or ".." in rel.split("/"):
            return self._none()
        spec = f"{self.home.src.sha()}:{rel}"
        blob = self.home.src.read([spec]).get(spec)
        return (200, _type(rel), blob) if blob is not None else self._none()


def _handler(app: App, port: int):
    hosts = {f"{h}:{port}" for h in ("localhost", "127.0.0.1", "[::1]")}

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "research", ""

        def do_GET(self) -> None:  # noqa: N802 (the base class's name)
            if self.headers.get("Host", "") not in hosts:
                reply: Reply = (403, "text/plain; charset=utf-8", b"localhost only")
            else:
                try:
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
    )
    return App(home, shared_path("data"), reports_dir())


def serve(port: int = PORT, fetch: bool = True) -> None:
    app = make_app()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), _handler(app, port))
    httpd.daemon_threads = True
    stop = threading.Event()

    def fetching() -> None:
        while not stop.is_set():
            app.home.fetch_error = app.home.src.fetch()
            app.home.fetch_github()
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
    out.write_text(page.home(v, app.links(page.BASE), live=False), encoding="utf-8")
    return out
