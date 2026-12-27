"""The benchmark lines the research website adds to every shared growth chart (G312, 2026-12-28).

Owner, by voice: a list of series to compare with (the S&P 500, 60/40, Treasuries, later the Nasdaq and the Dow) that is
switched in one place, on every card, without rebuilding a page. A saved page carries its chart's numbers as JSON and the
browser computes the rest, so :func:`on_page` adds the lines and the S&P 500 (for the two betas) to that JSON while the
page is sent. The file on disk never changes. The list is ``benchmark_lines.yaml``; these lines are for looking, what a
strategy is judged against is the rule of DX208.

    python -m knowledge.shared.benchmark_lines                      # the list, with the first and last price day
    python -m knowledge.shared.benchmark_lines check                # exit 1: a line of the list is wrong
    python -m knowledge.shared.benchmark_lines show M-253 on        # on | click | off
    python -m knowledge.shared.benchmark_lines page IN.html OUT.html  # a copy with the lines, for a page that is mailed
"""

from __future__ import annotations

import argparse
import functools
import html as _html
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

import yaml

from alpha_research.lineage.registry import Model, model_ids
from knowledge.shared import book_chart as bc
from knowledge.shared import same_vol

LIST = Path(__file__).with_name("benchmark_lines.yaml")
WAYS = ("on", "click", "off")
LAKE = "data_lake/clean/yfinance/bars"
BARS = "{}/1d/symbol={}/part-000.parquet"
FUNDS = "etf_us"  # the dataset of a fund the list names by its symbol alone
MARKET = {"SPY": 1.0}  # the real S&P 500 of the two betas
SAME_LINE = (
    0.998  # correlation of daily returns above cash from which two lines are one line
)
DIGITS = 9  # enough that the S&P 500 line and the betas' S&P 500 are the same numbers
_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")


# --------------------------------------------------------------------------- the list


def _word(v: Any) -> Any:
    """YAML reads a bare ``on`` / ``off`` as true / false."""
    return {True: "on", False: "off"}.get(v, v) if isinstance(v, bool) else v


def read(path: Optional[Path] = None) -> Dict[str, Any]:
    """The list, read at every call so that a change shows at the next click."""
    raw = yaml.safe_load(Path(path or LIST).read_text(encoding="utf-8"))
    return {
        "betas": _word(raw.get("betas", "off")) == "on",
        "max_drawn": int(raw.get("max_drawn", 6)),
        "lines": [{**x, "show": _word(x.get("show"))} for x in raw.get("lines") or []],
    }


@functools.lru_cache(maxsize=2)
def _registry(path: str, stamp: int) -> Dict[str, Model]:
    return model_ids(Path(path))


def registry() -> Dict[str, Model]:
    from alpha_research.lineage.registry import REGISTRY

    return _registry(str(REGISTRY), REGISTRY.stat().st_mtime_ns)


def short_name(model: str) -> str:
    m = registry()[model]
    return m.extra.get("short") or m.name


# --------------------------------------------------------------------------- the prices


def root() -> Path:
    """The checkout that holds the lake, found as ``same_vol.bills`` finds it."""
    return Path(
        os.environ.get("IBKR_SHARED_ROOT") or Path(__file__).resolve().parents[2]
    )


def _where(fund: str) -> Tuple[str, str]:
    """(dataset, symbol) of a fund as the list names it: ``SPY``, or ``benchmark_etf/QQQ`` for another dataset."""
    dataset, _, symbol = fund.rpartition("/")
    return dataset or FUNDS, symbol


def _file(fund: str) -> Optional[Path]:
    path = root() / LAKE / BARS.format(*_where(fund))
    return path if path.is_file() else None


def _signed_off() -> Set[str]:
    """The price datasets the owner has signed off in the data ledger; the last word on each counts."""
    from alpha_research.quant_data import tracker

    said = {
        e["dataset"]: e.get("status")
        for e in tracker.read_events()
        if e["kind"] == "signoff"
    }
    return {dataset for dataset, status in said.items() if status != "FAIL"}


@functools.lru_cache(maxsize=16)
def _returns(path: str, stamp: int):
    import pandas as pd

    d = pd.read_parquet(path, columns=["session_date", "ret_total"])
    r = d.set_index(pd.DatetimeIndex(pd.to_datetime(d["session_date"])))["ret_total"]
    return r.astype(float).sort_index()


def growth(made_of: Mapping[str, float]):
    """Growth of 1 from total returns, on the days all the funds have, set back to the weights every day; None without
    prices."""
    import pandas as pd

    files = {s: _file(s) for s in made_of}
    if None in files.values():
        return None
    r = pd.DataFrame(
        {s: _returns(str(f), f.stat().st_mtime_ns) for s, f in files.items()}
    ).dropna()
    return (1.0 + r.mul(pd.Series(made_of, dtype=float)).sum(axis=1)).cumprod()


def uncovered(line, dates: Sequence[str]) -> str:
    """Why the prices do not reach over a chart, in the words the page shows; "" when they do. They must be there on the
    first day and up to the last weekday of the chart: a line is never drawn flat to fill what is missing.
    """
    import numpy as np
    import pandas as pd

    if line is None or not len(line):
        return "没有价格"
    first, last = (pd.Timestamp(dates[0]), pd.Timestamp(dates[-1]))
    if line.index[0] > first:
        return f"价格从 {line.index[0]:%Y-%m-%d} 才有，这张图从 {dates[0]} 开始"
    day = pd.Timedelta(days=1)
    after = (line.index[-1] + day).date(), (last + day).date()
    if last > line.index[-1] and np.busday_count(*after) > 0:
        return f"价格只到 {line.index[-1]:%Y-%m-%d}，这张图画到 {dates[-1]}"
    return ""


def on_dates(line, dates: Sequence[str]):
    """The line's growth at each date of a chart, 1 at the first; a day without trading keeps the last value. None when
    the prices do not cover the chart. Nothing after the chart's last day.
    """
    import pandas as pd

    if uncovered(line, dates):
        return None
    days = pd.DatetimeIndex(pd.to_datetime(list(dates)))
    v = line.reindex(line.index.union(days)).ffill().reindex(days)
    return v / v.iloc[0]


# --------------------------------------------------------------------------- the check


def check(path: Optional[Path] = None) -> List[str]:
    """Every problem of the list. Prices are asked for only where the lake exists."""
    listed = read(path)
    known = registry()
    lake, signed = (root() / LAKE).is_dir(), _signed_off()
    out, seen = [], set()
    if listed["max_drawn"] < 1:
        out.append("max_drawn must be at least 1")
    for x in listed["lines"]:
        model, made, show = x.get("model"), x.get("made_of") or {}, x.get("show")
        if model not in known:
            out.append(f"{model}: not in the lineage registry")
        if model in seen:
            out.append(f"{model}: listed twice")
        seen.add(model)
        if show not in WAYS:
            out.append(f"{model}: show is {show!r}, not one of {', '.join(WAYS)}")
        if not made or abs(sum(made.values()) - 1.0) > 1e-9:
            out.append(f"{model}: the weights of made_of do not add to 1")
        if not _COLOUR.match(str(x.get("color", ""))):
            out.append(f"{model}: color {x.get('color')!r} is not #rrggbb")
        if show in ("on", "click"):
            for dataset in sorted({_where(s)[0] for s in made}):
                if f"yfinance/bars/{dataset}/1d" not in signed:
                    out.append(f"{model}: the prices of {dataset} are not signed off")
            missing = [s for s in made if lake and _file(s) is None]
            if missing:
                out.append(f"{model}: no prices in the lake for {', '.join(missing)}")
    return out


# --------------------------------------------------------------------------- a page as it is sent


def _above_cash(y, cash):
    """Daily returns above cash of a growth series; ``cash`` None: the series is above cash already."""
    import numpy as np

    y = np.asarray(y, dtype=float)
    r = y[1:] / y[:-1] - 1
    if cash is not None:
        c = np.asarray(cash, dtype=float)
        r = r - (c[1:] / c[:-1] - 1)
    return r


def _same(a, b, late: int) -> bool:
    import numpy as np

    a, b = a[late:], b[late:]
    if len(a) < 2 or a.std() == 0 or b.std() == 0:
        return False
    return float(np.corrcoef(a, b)[0, 1]) >= SAME_LINE


def _cash(data: Mapping[str, Any]):
    """The chart's own cash, else three-month bills on its dates."""
    import numpy as np

    return np.asarray(
        data.get("cash") or same_vol.cash_growth(data["dates"]), dtype=float
    )


def _above(line, cash):
    """Growth of 1 above cash from a total growth on the same dates."""
    import numpy as np

    return np.concatenate([[1.0], np.cumprod(1 + _above_cash(line, cash))])


def _key(model: str) -> str:
    return "ref_" + model.replace("-", "").lower()


def _added(
    data: Dict[str, Any],
    listed: Mapping[str, Any],
    bill,
    missed: List[str],
) -> List[Dict[str, Any]]:
    """The entries the chart gets, in the list's order; ``data['books']`` grows by them and ``missed`` by every line
    that the list shows and the prices cannot."""
    books, dates = data["books"], data["dates"]
    cash = data.get("cash")
    mine = [
        (
            _above_cash(b["y"], None if b["sharpe"] == "excess" else cash),
            bc.not_started(b["y"]),
        )
        for b in books
    ]
    ids = {str(b["name"]).split(" ")[0] for b in books}
    drawn, out = len(books), []
    for x in listed["lines"]:
        model = x["model"]
        if x["show"] == "off" or model in ids:
            continue
        line = growth(x["made_of"])
        why = uncovered(line, dates)
        if why:
            missed.append(f"{short_name(model)}（{why}）")
            continue
        total = on_dates(line, dates)
        above = _above(total, bill)
        returns = above[1:] / above[:-1] - 1
        if any(_same(r, returns, late) for r, late in mine):
            continue
        entry = {
            "key": _key(model),
            "name": f"{model} {short_name(model)}",
            "desc": registry()[model].change,
            "sharpe": "cash" if cash else "excess",
            "y": bc._round((total if cash else above).tolist(), DIGITS),
            "line": {"color": x["color"], "dash": "dot", "width": 1.4},
            "ref": 1,
        }
        if x["show"] == "click" or drawn >= listed["max_drawn"]:
            entry["hide"] = 1
        else:
            drawn += 1
        out.append(entry)
    books.extend(out)
    return out


def _notes(
    added: Sequence[Mapping[str, Any]],
    betas: bool,
    missed: Sequence[str],
    no_market: str,
) -> str:
    out = []
    if added:
        now = "、".join(b["name"].split(" ", 1)[1] for b in added if not b.get("hide"))
        later = "、".join(b["name"].split(" ", 1)[1] for b in added if b.get("hide"))
        which = "；".join(
            w for w in (now and f"打开就画的是{now}", later and f"点名字才画的是{later}") if w
        )
        out.append(
            f"图例里标着“仅作对照”的细点线，是网站加的参考线，不在报告原件里。{_html.escape(which)}。"
            "用 ETF 含分红的每日收益算，没扣交易成本，只画到这张图的最后一天。"
        )
    if betas:
        out.append(
            "贝塔：标普 500 涨 1%，它平均跟着涨百分之几（按月算，都先减掉现金利息）。"
            "前一列拿真实的标普比；后一列把两边都调到一年 10% 波动再比，所以标普自己正好是 1。"
        )
    if missed:
        out.append(f"参考线里没画：{_html.escape('；'.join(missed))}。")
    if no_market:
        out.append(f"贝塔两列没加：标普 500 的{_html.escape(no_market)}。")
    return "".join(f'<p class="bc-note">{words}</p>' for words in out)


def _chart(text: str, m: "re.Match[str]", listed: Mapping[str, Any]) -> str:
    """``text`` with the one chart that opens at ``m`` given its lines, or ``text`` itself."""
    cid = m[1]
    at = text.find("var D=", m.start())
    end = text.find("</script>", at)  # the numbers escape "</", so this ends the script
    if at < 0 or end < 0 or bc.MARKER not in m[0]:
        return text
    data, _ = json.JSONDecoder().raw_decode(text, at + 6)
    part = text[m.start() : end]
    books = data.get("books") or []
    if (
        len(books) < 2
        or not data.get("same_vol")  # no 10% switch: no contest, or not above cash
        or "market" in data
        or any(f'id="{cid}_{n}"' not in part for n in ("start", "fig", "tab", "from"))
        or any(
            b.get("sharpe") in (None, "raw")
            or b.get("ref")
            or "示例" in b["name"]
            or any(v is None for v in b["y"])
            for b in books
        )
    ):
        return text
    bill = _cash(data)
    missed: List[str] = []
    added = _added(data, listed, bill, missed)
    no_market = ""
    if listed["betas"]:
        market = growth(MARKET)
        no_market = uncovered(market, data["dates"])
        if not no_market:
            above = _above(on_dates(market, data["dates"]), bill)
            data["market"] = {"y": bc._round(above.tolist(), DIGITS)}
    if not (added or missed or no_market or "market" in data):
        return text

    # the script's own tag and whatever the page wrapped around the drawing code are kept: some pages hold a chart back
    # as text/plain or run it only once Plotly has arrived
    tag = part.rfind("<script", 0, at - m.start())
    code = part.index(">", tag) + 1
    body, opening, old = part[:tag], part[tag:code], part[code:]
    head, tail = old.find("var BookChartCore"), old.rfind("})();")
    if head < 0 or tail < 0:
        return text
    notes = _notes(added, "market" in data, missed, no_market)
    if added:
        key = bc._line_key(data)
        body, keyed = re.subn(
            rf'<div class="bc-key">(?:(?!</div>).)*</div>(?=\s*<div id="{cid}_fig">)',
            lambda _m: f'<div class="bc-key">{key}</div>',
            body,
            flags=re.S,
        )
        body = re.sub(
            rf'<p class="bc-note" id="{cid}_say"[^>]*>.*?</p>',
            lambda p: p[0].replace("两条线都", "每条线都"),
            body,
            flags=re.S,
        )
        if keyed and bc._names_hide(data):
            if "button.bc-line" not in text[: m.start()] + body:
                notes += bc._LINE_STYLE
            # a line that is not drawn is not struck out: it was never taken away
            notes += "<style>.bc-key button.bc-line.bc-ref.bc-off{text-decoration:none}</style>"
    place = re.compile(rf'<div class="bc-scroll" id="{cid}_tab"></div>')
    body, n = place.subn(lambda p: p[0] + notes, body, count=1)
    if not n:
        return text
    new = bc.chart_script(data, cid)[len("<script>") : -len("</script>")].rstrip("\n")
    wrapped = old[:head].removesuffix("\n") + new + old[tail + len("})();") :]
    script = opening + wrapped + "</script>"
    return text[: m.start()] + body + script + text[end + len("</script>") :]


def _end_names(text: str, listed: Mapping[str, Any]) -> str:
    """The basket page writes a name where each line ends and looks it up by key in ``data-short``: the list's lines
    get their names there too, or the page would write their keys."""
    mine = {
        _key(x["model"]): short_name(x["model"])
        for x in listed["lines"]
        if x["show"] != "off"
    }

    def more(m: "re.Match[str]") -> str:
        names = {**json.loads(_html.unescape(m[1])), **mine}
        return f'data-short="{_html.escape(json.dumps(names, ensure_ascii=False))}"'

    return re.sub(r'\bdata-short="([^"]*)"', more, text)


def on_page(blob: bytes) -> bytes:
    """The page with the list's lines on its shared charts. The same object when there is nothing to add."""
    if b'data-book-chart="v3"' not in blob:
        return blob
    listed = read()
    if not listed["betas"] and all(x["show"] == "off" for x in listed["lines"]):
        return blob
    text = blob.decode("utf-8")
    title = re.search(r"<title>(.*?)</title>", text, re.S)
    if title and "假数据" in title[1]:
        return blob
    new = text
    for m in reversed(list(same_vol._FRAG.finditer(text))):
        new = _chart(new, m, listed)
    return blob if new is text else _end_names(new, listed).encode("utf-8")


# --------------------------------------------------------------------------- command line


def switch(model: str, way: str, path: Optional[Path] = None) -> None:
    """Change the one word of a line of the list; the comments stay. A line that ``check`` refuses stays as it was."""
    path = Path(path or LIST)
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(
        rf"(model:\s*{re.escape(model)}\b[^\n]*?show:\s*)\w+", rf"\g<1>{way}", text
    )
    if n != 1:
        raise ValueError(f"{model} is not one line of {path.name}")
    path.write_text(new, encoding="utf-8")
    wrong = [p for p in check(path) if p.startswith(f"{model}:")]
    if wrong:
        path.write_text(text, encoding="utf-8")
        raise ValueError("\n".join(wrong))


def _listing() -> str:
    listed = read()
    out = [
        f"betas {'on' if listed['betas'] else 'off'}, max_drawn {listed['max_drawn']}"
    ]
    for x in listed["lines"]:
        line = growth(x["made_of"])
        days = (
            f"{line.index[0]:%Y-%m-%d} to {line.index[-1]:%Y-%m-%d}"
            if line is not None and len(line)
            else "no prices"
        )
        parts = " + ".join(f"{s} {w:g}" for s, w in x["made_of"].items())
        out.append(
            f"{x['model']}  {x['show']:5}  {short_name(x['model'])}  ({parts})  {days}"
        )
    return "\n".join(out)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m knowledge.shared.benchmark_lines",
        description=__doc__.split("\n\n")[0],
    )
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("check", help="exit 1 when a line of the list is wrong")
    show = sub.add_parser("show", help="switch one line")
    show.add_argument("model")
    show.add_argument("way", choices=WAYS)
    page = sub.add_parser("page", help="a copy of a page with the lines")
    page.add_argument("page_in", type=Path)
    page.add_argument("page_out", type=Path)
    args = parser.parse_args(argv)
    if args.cmd == "page":
        args.page_out.write_bytes(on_page(args.page_in.read_bytes()))
        return 0
    if args.cmd == "show":
        try:
            switch(args.model, args.way)
        except ValueError as e:
            print(e)
            return 2
    if args.cmd in ("check", "show"):
        problems = check()
        for p in problems:
            print(p)
        return 1 if problems else 0
    print(_listing())
    return 0


if __name__ == "__main__":
    sys.exit(main())
