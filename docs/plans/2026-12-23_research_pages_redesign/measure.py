"""The first five rows of the table in section 10 of the plan: every report page as it is and as the layer serves it.

    python measure.py words     the text: words kept, kind named, way home, viewport line, time and size (15 s)
    python measure.py screen    the browser: does it fit a phone, how many different looks (three browsers, about 4 min on a busy Mac: run it in the background)

2026-12-23, researcher session page-design (G272). Pages are read from ~/PA Investment/研究报告 and never written; a
served copy lives in a temporary folder while it is looked at. Step 1 of the plan runs both before and after; step 7
turns them into ``research_pack home measure``.
"""

from __future__ import annotations

import collections
import html
import re
import sys
import tempfile
import time
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Tuple
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import layer  # noqa: E402
import look  # noqa: E402

REPORTS = Path.home() / "PA Investment/研究报告"
KINDS = [k["zh"] for k in look.KINDS.values()]
BROWSERS = 3
PHONE = dict(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
DESK = dict(viewport={"width": 1280, "height": 800})
WIDE = "document.documentElement.scrollWidth"
# The first visible paragraph, title and section head, and the ground: what makes two pages look alike or not.
LOOK = """()=>{const f=(q,k)=>{const e=[...document.querySelectorAll(q)].find(x=>x.offsetParent!==null&&!x.closest('rp-band'));
 if(!e) return '-'; const c=getComputedStyle(e); return k.map(n=>n==='fontFamily'?c[n].split(',')[0].replace(/"/g,''):c[n]).join(' ')};
 return [f('p,li,td',['fontFamily']),f('h1',['fontFamily','fontSize','fontWeight']),f('h2',['fontFamily','fontSize','fontWeight']),
 getComputedStyle(document.body).backgroundColor].join(' | ')}"""


def reports() -> List[Path]:
    return sorted(REPORTS.glob("*.html"))


def served(path: Path, kinds: Dict[str, List[str]]) -> Tuple[str, str]:
    """The file's text, and the same page with the band. The one saved copy of the home page counts as 参考资料."""
    name = unicodedata.normalize("NFC", path.name)
    text = path.read_text("utf-8", "replace")
    kind = layer.kind_of(name, kinds)
    return text, layer.served(text, name, "note" if kind == "home" else kind)


def flat(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def shown(page: str) -> Tuple[str, str]:
    """How a page begins (260 characters, tab title first), and its own words: without the tab title and the band."""
    bare = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S | re.I)
    own = re.sub(
        r"<rp-band.*?</rp-band>|<title\b.*?</title>", " ", bare, flags=re.S | re.I
    )
    return flat(bare)[:260], flat(own)


def words() -> None:
    kinds = layer.kinds_map()
    before: collections.Counter = collections.Counter()
    after: collections.Counter = collections.Counter()
    changed: List[str] = []
    took: List[float] = []
    grew: List[int] = []
    for path in reports():
        start = time.perf_counter()
        text, page = served(path, kinds)
        took.append(1000 * (time.perf_counter() - start))
        grew.append(len(page.encode()) - len(text.encode()))
        (top, own), (new_top, new_own) = shown(text), shown(page)
        for count, doc, head in ((before, text, top), (after, page, new_top)):
            count["pages"] += 1
            count["name their kind in the first 260 characters"] += any(
                k in head for k in KINDS
            )
            count["link back to the home page"] += (
                "localhost:8765" in doc or ">研究主页</a>" in doc
            )
            count["have a viewport line"] += bool(
                re.search(r"<meta[^>]+name=[\"']?viewport", doc)
            )
        if own != new_own:
            changed.append(path.name)
    for row in before:
        print(f"{row:<46}{before[row]:>5} -> {after[row]}")
    print("pages whose own words changed:", len(changed), *changed)
    print(
        f"read, serve: {sorted(took)[len(took) // 2]:.0f} ms in the middle, {max(took):.0f} at most"
    )
    print(f"bytes added: {min(grew)} to {max(grew)}")


def settled(tab: Any, ask: str) -> Any:
    """The answer once it stays the same for half a second: charts and formulas draw late, later on a busy Mac."""
    last, same = tab.evaluate(ask), 0
    for _ in range(40):
        tab.wait_for_timeout(125)
        new = tab.evaluate(ask)
        same = same + 1 if new == last else 0
        last = new
        if same == 4:
            break
    return last


def look_at(share: int) -> List[Tuple[str, bool, bool, str, str]]:
    """Every third page in one browser: (name, fits 375 px as it is, as served, its look as it is, as served)."""
    from playwright.sync_api import sync_playwright

    shell = sorted(
        (Path.home() / "Library/Caches/ms-playwright").glob(
            "chromium_headless_shell-*/*/chrome-headless-shell"
        )
    )[-1]
    kinds = layer.kinds_map()
    out = []
    with sync_playwright() as play, tempfile.TemporaryDirectory() as folder:
        browser = play.chromium.launch(executable_path=str(shell))
        phone, desk = browser.new_context(**PHONE), browser.new_context(**DESK)
        copy = Path(folder) / "page.html"
        for path in reports()[share::BROWSERS]:
            copy.write_text(served(path, kinds)[1], "utf-8")
            wide, looks = [], []
            for file in (path, copy):
                for context, ask, answers in ((phone, WIDE, wide), (desk, LOOK, looks)):
                    tab = context.new_page()
                    tab.goto(
                        "file://" + quote(str(file)), wait_until="load", timeout=60000
                    )
                    answers.append(
                        settled(tab, ask) if context is phone else tab.evaluate(ask)
                    )
                    tab.close()
            out.append((path.name, wide[0] <= 376, wide[1] <= 376, *looks))
        browser.close()
    return out


def screen() -> None:
    with ProcessPoolExecutor(BROWSERS) as pool:
        rows = [row for part in pool.map(look_at, range(BROWSERS)) for row in part]
    still = [name for name, _, fits, *_ in rows if not fits]
    print("pages", len(rows))
    print(
        "do not fit a 375 px screen:",
        sum(not r[1] for r in rows),
        "->",
        len(still),
        *still,
    )
    print(
        "different looks at 1280 px:",
        len({r[3] for r in rows}),
        "->",
        len({r[4] for r in rows}),
    )


if __name__ == "__main__":
    {"words": words, "screen": screen}[sys.argv[1]]()
