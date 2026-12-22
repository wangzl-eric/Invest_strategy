"""One click from the home page into the running JupyterLab, already logged in (G256, owner 2026-12-22).

JupyterLab asks for a token, so a plain link to a notebook ends on its login page. A running Jupyter server keeps a record
for the account that started it (``jpserver-<pid>.json`` in Jupyter's runtime folder, readable by that account only), and
``jupyter lab`` itself uses it to open a browser that is logged in. ``/lab?open=<file>`` does the same for a click on one of
our pages: it finds the JupyterLab that serves the reading clone and sends the browser to the file there with the token in
the address. JupyterLab takes the token out of the address once it has loaded.

The login stays on. The token is read at the click and goes into that one address; no page, log or file of ours has it. The
address always leads to that JupyterLab and to a file inside the reading clone. A page of another site that sends the
browser here gets a page with a link, not the address.
"""

from __future__ import annotations

import json
import os
import secrets
import socket
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, quote, urlsplit

START = "launchctl kickstart gui/$(id -u)/com.pa-investment.research-lab"
_KEY = secrets.token_urlsafe(
    16
)  # in the link of our own in-between page, new at every start
Answer = Tuple[int, str, bytes, Dict[str, str]]


@dataclass(frozen=True)
class Running:
    port: int
    token: str
    base: str = "/"

    def address(self, rel: str = "") -> str:
        where = "lab" + ("/tree/" + quote(rel) if rel else "")
        login = f"?token={quote(self.token, safe='')}" if self.token else ""
        return f"http://localhost:{self.port}{self.base}{where}{login}"


def _records() -> List[Dict[str, Any]]:
    """What the Jupyter servers of this account say about themselves, newest first."""
    from jupyter_core.paths import jupyter_runtime_dir

    found = []
    for f in Path(jupyter_runtime_dir()).glob("jpserver-*.json"):
        try:
            found.append((f.stat().st_mtime, json.loads(f.read_text("utf-8"))))
        except (OSError, ValueError):
            continue  # being written, or gone since the listing
    return [r for _, r in sorted(found, key=lambda x: x[0], reverse=True)]


def _answers(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
    except OSError:
        return False
    return True


def running(clone: Path) -> Optional[Running]:
    """The live JupyterLab that serves ``clone``. One that serves another folder has other files under the same names."""
    for r in _records():
        try:
            if os.path.realpath(r["root_dir"]) != os.path.realpath(clone):
                continue
            os.kill(int(r["pid"]), 0)  # sends nothing: is it still there?
            lab = Running(int(r["port"]), str(r["token"]), str(r["base_url"]))
        except (KeyError, TypeError, ValueError, OSError):
            continue
        if _answers(lab.port):
            return lab
    return None


def _file(clone: Path, rel: str) -> bool:
    """Is ``rel`` a file inside the clone, in no hidden folder?"""
    if any(part.startswith(".") for part in rel.split("/")):
        return False
    try:
        path = (clone / rel).resolve()
        path.relative_to(clone.resolve())
        return path.is_file()
    except (ValueError, OSError):
        return False


def _say(status: int, title: str, inner: str) -> Answer:
    from alpha_research.research_pack.home import page

    body = f'<section class="panel"><p><a href="/">← 研究主页</a></p><h1>{escape(title)}</h1>{inner}</section>'
    text = page._shell(
        title,
        f'<div class="rh-panes"><div class="rh-pane rh-solo">{page.scope(body)}</div></div>',
    )
    return status, "text/html; charset=utf-8", text.encode(), {}


def reply(raw: str, site: str, clone: Path) -> Answer:
    """The answer to ``/lab?open=<file>``; without a file, JupyterLab's front page. ``site``: the browser's own word on
    where the request comes from (``Sec-Fetch-Site``): ``same-origin`` is a click on our page, ``none`` the reader (the
    address bar, a bookmark, a link in another program). An older browser sends nothing and gets the in-between page.
    """
    asked = parse_qs(urlsplit(raw).query)
    rel, key = asked.get("open", [""])[0], asked.get("key", [""])[0]
    if rel and not _file(clone, rel):
        return _say(
            404,
            "这个文件还不在 JupyterLab 里",
            f"<p><code>{escape(rel)}</code></p><p>JupyterLab 用的是一份单独的副本，每 10 分钟跟主分支对齐一次。"
            "刚合并的文件等几分钟再点；如果一直没有，多半是它改了名字，回主页从卡片里点。</p>",
        )
    if site not in ("same-origin", "none") and not secrets.compare_digest(
        key.encode(), _KEY.encode()
    ):
        name = rel.rsplit("/", 1)[-1] or "JupyterLab"
        return _say(
            200,
            "在 JupyterLab 里打开",
            f'<p><a href="/lab?open={quote(rel)}&amp;key={_KEY}"><b>打开 {escape(name)}</b></a></p>'
            "<p>这一次不是从研究主页点过来的，所以先停一下，要你自己点。</p>",
        )
    lab = running(clone)
    if lab is None:
        return _say(
            503,
            "JupyterLab 没有在运行",
            "<p>它平时一直开着。要把它重新打开，在“终端”里粘贴这一行，十几秒后再点一次：</p>"
            f'<pre style="white-space:pre-wrap;word-break:break-all">{escape(START)}</pre>',
        )
    return 302, "text/plain; charset=utf-8", b"", {"Location": lab.address(rel)}
