"""研究 tab of the dashboard (G214): the research home page in a frame, or what to run when it is down."""

import socket

import pytest

from dashboard.frontend.components.research_tab import (
    DEFAULT_URL,
    START,
    build_research_layout,
    reachable,
)

pytestmark = pytest.mark.unit


def _texts(node):
    """Every string in a Dash component tree."""
    if isinstance(node, str):
        return [node]
    kids = getattr(node, "children", None)
    if kids is None:
        return []
    if not isinstance(kids, (list, tuple)):
        kids = [kids]
    return [t for k in kids for t in _texts(k)]


def test_the_tab_frames_the_research_home_page_when_it_answers():
    out = build_research_layout(DEFAULT_URL, True)
    frame = out.children
    assert type(frame).__name__ == "Iframe" and frame.src == DEFAULT_URL
    assert DEFAULT_URL == "http://localhost:8765/embed"  # the port `make home` serves


def test_the_tab_says_what_to_run_when_the_server_is_down():
    out = build_research_layout("http://localhost:9/embed", False)
    text = " ".join(_texts(out))
    assert "没有在运行" in text and START in text and "http://localhost:9/embed" in text
    assert not any(type(k).__name__ == "Iframe" for k in out.children)


def test_reachable_reads_the_port_and_opens_no_page():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    try:
        assert reachable(f"http://127.0.0.1:{port}/embed")
    finally:
        srv.close()
    assert not reachable(f"http://127.0.0.1:{port}/embed", timeout=0.2)
