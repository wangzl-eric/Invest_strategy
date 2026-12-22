"""One click from the home page into the running JupyterLab, already logged in (G256)."""

import json
import os
import re
import socket
import threading
import urllib.error
import urllib.request
from html import unescape
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from alpha_research.research_pack.home import lab, layer, outputs, page, server

TOKEN = "aaaabbbbaaaabbbb"  # made up, for these tests only
BOOK = "knowledge/studies/2026-12-16_eda_x/eda.ipynb"
MINE = "knowledge/studies/2026-12-16_eda_x/eda_我的改动_2026-12-22_103241.ipynb"


@pytest.fixture
def clone(tmp_path, monkeypatch):
    """A reading clone with one notebook, the owner's own copy of it, and files that must not open."""
    root = tmp_path / "read"
    for rel in (
        BOOK,
        MINE,
        "a b#c.ipynb",
        ".git/config",
        "x/.ipynb_checkpoints/n.ipynb",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("{}")
    (tmp_path / "outside.ipynb").write_text("{}")
    (root / "link.ipynb").symlink_to(tmp_path / "outside.ipynb")
    (tmp_path / "runtime").mkdir()
    monkeypatch.setenv("JUPYTER_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setenv("RESEARCH_READING_CLONE", str(root))
    return root


@pytest.fixture
def port():
    """A port that answers, as JupyterLab's does."""
    with socket.create_server(("127.0.0.1", 0)) as s:
        yield s.getsockname()[1]


def record(clone, at, name="jpserver-1.json", when=None, **changes):
    """What a running Jupyter server on port ``at`` writes about itself."""
    rec = {
        "base_url": "/",
        "hostname": "127.0.0.1",
        "password": False,
        "pid": os.getpid(),
        "port": at,
        "root_dir": str(clone),
        "secure": False,
        "token": TOKEN,
        "url": f"http://127.0.0.1:{at}/",
        **changes,
    }
    path = clone.parent / "runtime" / name
    path.write_text(json.dumps(rec))
    if when:
        os.utime(path, (when, when))


def test_a_click_on_our_page_opens_the_notebook_logged_in(clone, port):
    record(clone, port)
    status, _, body, head = lab.reply(f"/lab?open={BOOK}", "same-origin", clone)
    assert status == 302 and body == b""
    assert head == {
        "Location": f"http://localhost:{port}/lab/tree/{BOOK}?token={TOKEN}"
    }


def test_so_does_an_address_the_reader_opens_themselves(clone, port):
    record(clone, port)
    assert lab.reply(f"/lab?open={BOOK}", "none", clone)[0] == 302
    front = lab.reply("/lab", "none", clone)[3]["Location"]
    assert front == f"http://localhost:{port}/lab?token={TOKEN}"


def test_names_with_chinese_blanks_and_signs_arrive_whole(clone, port):
    record(clone, port)
    links = page.Links()
    for rel in (MINE, "a b#c.ipynb"):
        status, _, _, head = lab.reply(links.lab(rel), "same-origin", clone)
        path = head["Location"].split("/lab/tree/", 1)[1]
        assert status == 302 and path == links.lab(rel).split("=", 1)[1] + (
            f"?token={TOKEN}"
        )
        assert path.isascii() and " " not in path and "#" not in path


@pytest.mark.parametrize("site", ["cross-site", "same-site", "", "nonsense"])
def test_another_site_gets_a_page_and_never_the_address(clone, port, site):
    record(clone, port)
    status, kind, body, head = lab.reply(f"/lab?open={BOOK}", site, clone)
    text = body.decode()
    assert status == 200 and kind.startswith("text/html") and head == {}
    assert TOKEN not in text and str(port) not in text
    # the link on that page works once the reader clicks it, also in a browser that says nothing about itself
    again = unescape(re.search(r'href="(/lab\?open=[^"]+)"', text)[1])
    assert lab.reply(again, "", clone)[0] == 302
    assert lab.reply(again[:-3] + "abc", "cross-site", clone)[0] == 200


@pytest.mark.parametrize(
    "rel",
    [
        "gone.ipynb",
        "../outside.ipynb",
        "link.ipynb",
        ".git/config",
        "x/.ipynb_checkpoints/n.ipynb",
        "%2Fetc%2Fpasswd",
        "knowledge/studies",
        "http://evil.example/n.ipynb",
        "%00",
    ],
)
def test_only_a_file_of_the_reading_clone_opens(clone, port, rel):
    record(clone, port)
    status, _, body, head = lab.reply(f"/lab?open={rel}", "same-origin", clone)
    assert status == 404 and head == {} and TOKEN.encode() not in body


def test_the_name_in_the_address_is_shown_as_text(clone):
    body = lab.reply("/lab?open=%3Cscript%3Ealert(1)%3C/script%3E", "none", clone)[2]
    assert b"<script>alert" not in body and b"&lt;script&gt;" in body


@pytest.mark.parametrize(
    "changes",
    [
        {"pid": 2**22 + 12345},  # it stopped and left its record behind
        {"root_dir": "/somewhere/else"},  # another JupyterLab: other files, same names
        {"port": 1},  # nothing answers there yet
        {"port": "x"},
    ],
)
def test_no_running_jupyterlab_is_said_in_words(clone, port, changes):
    record(clone, port, **changes)
    status, _, body, head = lab.reply(f"/lab?open={BOOK}", "same-origin", clone)
    assert status == 503 and head == {} and TOKEN.encode() not in body
    assert "没有在运行" in body.decode() and "launchctl kickstart" in body.decode()


def test_a_broken_record_is_passed_over_and_the_newest_one_counts(clone, port):
    record(clone, port, "jpserver-1.json", when=1000, token="old")
    record(clone, port, "jpserver-2.json", when=2000)
    (clone.parent / "runtime/jpserver-3.json").write_text("{half")
    assert lab.running(clone) == lab.Running(port, TOKEN, "/")


def test_a_server_without_a_token_needs_none_in_the_address(clone, port):
    record(clone, port, token="", base_url="/me/")
    where = lab.reply("/lab", "same-origin", clone)[3]["Location"]
    assert where == f"http://localhost:{port}/me/lab"


def test_over_the_wire(clone, port, capfd):
    """The browser's word on where the click comes from is read, a foreign host is refused, nothing is logged."""
    record(clone, port)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
    here = httpd.server_address[1]
    app = SimpleNamespace(get=lambda raw: (200, "text/plain", b"other"))
    httpd.RequestHandlerClass = server._handler(app, here)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    def ask(host, site):
        req = urllib.request.Request(
            f"http://127.0.0.1:{here}/lab?open={BOOK}",
            headers={"Host": f"{host}:{here}", "Sec-Fetch-Site": site},
        )
        try:
            return urllib.request.build_opener(Stay).open(req, timeout=20)
        except urllib.error.HTTPError as exc:
            return exc

    try:
        got = ask("localhost", "same-origin")
        assert got.status == 302 and got.headers["Location"].endswith(TOKEN)
        assert got.headers["Cache-Control"] == "no-store"
        assert got.headers["Referrer-Policy"] == "same-origin"
        got = ask("localhost", "cross-site")
        assert got.status == 200 and got.headers["Location"] is None
        got = ask("evil.example", "same-origin")
        assert got.status == 403 and got.headers["Location"] is None
    finally:
        httpd.shutdown()
        httpd.server_close()
    said = capfd.readouterr()
    assert TOKEN not in said.out + said.err


def test_the_read_only_page_leads_to_the_one_that_runs():
    nb = {"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
    _, body = outputs.serve(BOOK, json.dumps(nb).encode(), raw=False)
    # the server puts the line into the band (G272)
    text = layer.dressed(body, BOOK, "explore", note=outputs.page_note(BOOK)).decode()
    assert text.count(f'href="/lab?open={BOOK}"') == 1 and "只能看，不能跑" in text
    assert outputs.serve(BOOK, b"{}", raw=True)[1] == b"{}"


def test_every_page_of_ours_links_through_the_login():
    """A link straight to JupyterLab's port ends on its login page."""
    from pathlib import Path

    root = Path(server.__file__).parents[1]
    direct = [
        p.name
        for p in sorted(root.rglob("*.py"))
        if "localhost:8888" in p.read_text(encoding="utf-8")
    ]
    assert direct == []
