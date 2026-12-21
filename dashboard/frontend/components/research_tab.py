"""研究 tab (G214, 2026-12-21): the research home page (G191/G213) in a frame.

The page is served by ``make home`` (``python -m alpha_research.research_pack home serve``, port 8765) at ``/embed``,
the same page without its title bar. This module only frames it: nothing of the page is imported or rebuilt, so the
dashboard does not depend on the research code. When the server does not answer, the tab says so and gives the one
command that starts it, instead of an empty frame.
"""

import socket
from urllib.parse import urlsplit

from dash import html

from dashboard.frontend.theme import AMBER, BG, MUTED

DEFAULT_URL = "http://localhost:8765/embed"
START = "make home"


def reachable(url: str, timeout: float = 0.5) -> bool:
    """True when something accepts a connection at the URL's host and port. Opens no page."""
    parts = urlsplit(url)
    host = parts.hostname or "localhost"
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def build_research_layout(url: str, up: bool) -> html.Div:
    """The tab: the frame when the research home server answers, else what to run."""
    if up:
        return html.Div(
            html.Iframe(
                src=url,
                title="研究主页",
                style={
                    "width": "100%",
                    "height": "calc(100vh - 220px)",
                    "minHeight": "640px",
                    "border": "0",
                    "borderRadius": "8px",
                    "background": BG,
                },
            ),
            id="research-frame",
        )
    return html.Div(
        [
            html.H4("研究主页没有在运行", style={"color": AMBER}),
            html.P(f"这个标签显示研究主页（{url}），但现在连不上。在仓库根目录运行下面这一行，再切回这个标签："),
            html.Pre(START, className="research-start"),
            html.P(
                "研究主页只读：卡片、账本和保存的运行，没有任何交易或账户操作。地址可以用环境变量 RESEARCH_HOME_URL 改。",
                style={"color": MUTED},
            ),
        ],
        id="research-down",
        className="empty-state",
    )
