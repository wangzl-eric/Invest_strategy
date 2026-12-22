# 2026-12-13, night: written by researcher etf-pairs-rv (goal G131). The owner asked to see each exit of the pair.
"""A second page for the owner, in Chinese: the pair's 28 exits, one event chart each, and what the buy-back does.

    python liq_exits.py            # data/exits.json and report/2026-12-14_IDEA-093_抢美元信号转现金_事件研究.html

The exits are the recorded ones (ledger row 57). Nothing is changed and nothing after 2021-12-31 is read. New here is
only how the mix went on after each buy-back, up to 21 sessions, so the run is written in sandbox_log.jsonl.

The numbers of the charts, 5-01 to 5-28, are those of the same exits on the page of the failure review.
"""

from __future__ import annotations

import base64
import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "report"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import liq_page as lp  # noqa: E402
import liq_rules as sq  # noqa: E402
import sandbox_log  # noqa: E402

AROUND = 21  # sessions shown before the alarm and after the buy-back
LATER = (10, 21)
NUMBER = 5  # the charts keep the numbers they have on the page of the failure review
TARGET = 0.10  # yearly volatility of every line in the first panel


# --------------------------------------------------------------------------------- one exit
def low_after(value: pd.Series, on: int, back: int, more: int = AROUND) -> int:
    """Row of the lowest close from the alarm to ``more`` sessions after the buy-back. It may lie after the buy-back:
    then the gate came back too early."""
    end = min(back + more, len(value) - 1)
    return on + int(np.argmin(value.iloc[on : end + 1].to_numpy()))


def around(value: pd.Series, on: int, back: int) -> dict:
    """Where one exit lies against the low, and what the book did after the buy-back, by closes."""
    low = low_after(value, on, back)
    later = {
        f"after_{h}": (
            float(value.iloc[back + h] / value.iloc[back] - 1)
            if back + h < len(value)
            else None
        )
        for h in LATER
    }
    return {
        "low": str(value.index[low].date()),
        "low_after_alarm": low - on,
        "back_after_low": back - low,  # minus: bought back before the low
        "fell_to_low": float(value.iloc[low] / value.iloc[on] - 1),
        **later,
    }


def lines(ctx) -> tuple[pd.DataFrame, dict[str, float]]:
    """Daily returns over cash of the mix, the plain core, the 60/40 and SPY, each brought to 10% volatility a year by
    one constant, and those constants. The mix aims at 10% by itself and is left alone.
    """
    import checks as ck

    win, b = ctx.win, ctx.bars
    spy, ief = b.panel["ret"]["SPY"], b.panel["ret"]["IEF"]
    raw = pd.DataFrame(
        {
            "mix": ck.mix_daily(ctx),
            "core": ck.books(ctx)["core"].excess,
            "b6040": 0.6 * spy + 0.4 * ief - b.cash,
            "spy": spy - b.cash,
        }
    ).reindex(win)
    times = {
        k: TARGET / (raw[k].std() * np.sqrt(sq.YEAR)) if k != "mix" else 1.0
        for k in raw
    }
    return raw * pd.Series(times), times


def growth(r: pd.Series, at: int) -> pd.Series:
    """Percent gained since the close of row ``at``; blank where the book did not exist yet."""
    value = (1 + r.fillna(0.0)).cumprod()
    return (100 * (value / value.iloc[at] - 1)).where(r.notna())


def exits(ctx, scopes: dict) -> tuple[list[dict], dict[str, float]]:
    """Everything the 28 charts draw: one value per calendar day, blank on a closed day."""
    win = ctx.win
    r, times = lines(ctx)
    value = (1 + r["mix"].fillna(0.0)).cumprod()
    readings = ctx.pct[["vix_curve", "dollar"]].loc[win]
    seen = {
        "curve": (ctx.one["vix_curve"].loc[win], 3),
        "dollar": (ctx.fred["DTWEXBGS"].reindex(win), 2),
        "reading": (readings["dollar"], 3),
        "both": (readings.mean(axis=1, skipna=False), 3),
    }
    rows = []
    recorded = scopes["rules"]["pair"]["exits"]
    for i, x in enumerate(recorded):
        on, back = (win.get_loc(pd.Timestamp(x[k])) for k in ("on", "back"))
        a, z = max(0, on - AROUND), min(back + AROUND, len(win) - 1)
        days = pd.date_range(win[a], win[z], freq="D")
        path = {k: growth(r[k], on).iloc[a : z + 1] for k in r}
        if path["core"].isna().all():
            del path["core"]
        rows.append(
            {
                "no": f"{i + 1:02d}",
                **{k: x[k] for k in ("on", "back", "sessions", "behind", "cost")},
                "known": x["known"],
                "kind": x["kind"],
                "news": lp.NEWS[x["on"]],
                "paid": x["paid"]["whole"],
                "before": x["ten_sessions_before"],
                "dollar_reading": float(readings["dollar"].iloc[on]),
                **around(value, on, back),
                "start": str(days[0].date()),
                "open": [int(d in win) for d in days],
                "path": {k: lp.on_calendar(v, days) for k, v in path.items()},
                **{k: lp.on_calendar(s, days, n) for k, (s, n) in seen.items()},
            }
        )
    return rows, times


# --------------------------------------------------------------------------------- words and tables
def says(x: float, n: int = 1) -> str:
    return lp.pc(x, n)


def size(x: float, n: int = 1) -> str:
    return f"{abs(100 * x):.{n}f}%"


def against_low(x: dict) -> str:
    """Where the buy-back lies against the low."""
    d = x["back_after_low"]
    if d == -AROUND:  # the last day of the chart: the fall may have gone on
        return f"早 {AROUND} 天以上"
    return "同一天" if d == 0 else f"晚 {d} 天" if d > 0 else f"早 {-d} 天"


def told(x: dict) -> str:
    """The line under one chart."""
    down = (
        f"退出后又跌了 {size(x['fell_to_low'])}，第 {x['low_after_alarm']} 个交易日见底"
        if x["low_after_alarm"]
        else "报警那天的收盘就是最低点"
    )
    d = x["back_after_low"]
    when = (
        f"买回比最低点晚 {d} 个交易日"
        if d > 0
        else "买回正好在最低点那天"
        if d == 0
        else f"买回早了，最低点在买回后第 {-d} 个交易日" + ("，也是图的最后一天" if d == -AROUND else "")
    )
    go = lambda v: (  # noqa: E731
        "几乎没动" if size(v) == "0.0%" else f"{'涨' if v > 0 else '跌'}了 {size(v)}"
    )
    b = x["before"]
    return (
        f'<p class="say"><b>这次退出：{says(x["paid"])}</b>（在外 {x["sessions"]} 个交易日，三倍成本后）。报警那天，替身组合比前高低 '
        f"{size(x['behind'])}。{down}，{when}。买回后 10 个交易日{go(x['after_10'])}，21 个交易日{go(x['after_21'])}。</p>"
        f'<p class="say">报警前十个交易日：美元 {says(b["dollar"])}（读数 {x["dollar_reading"]:.2f}），欧元 {says(b["euro"])}，日元 '
        f"{says(b['yen'])}，黄金 {says(b['gold'])}，7–10 年国债 {says(b['treasuries'])}，SPY {says(b['stocks'])}。</p>"
    )


def cards(rows: list[dict]) -> str:
    """One block per exit. The chart itself is drawn in the browser."""
    res = []
    for x in rows:
        n, dots = len(x["open"]), sum(x["open"])
        end = pd.Timestamp(x["start"]) + pd.Timedelta(days=n - 1)
        lines = [*x["path"].values(), x["curve"], x["dollar"], x["reading"], x["both"]]
        gone = sum(v is None and o for s in lines for v, o in zip(s, x["open"]))
        res.append(
            f'<figure class="exit" id="e{x["no"]}" data-no="{x["no"]}" data-kind="{x["kind"]}">'
            f'<h3>图 [[#day_by_day]]-{x["no"]}　{x["on"]}　{lp.KIND[x["kind"]][0]}　{x["news"]}</h3>'
            f'<p class="span">{x["start"]} 到 {end:%Y-%m-%d}，{n} 个日历日，{dots} 个交易日，每条线 {dots} 个点，'
            f'交易日缺 {gone} 个值。</p><div class="plot" id="p{x["no"]}"></div>{told(x)}</figure>'
        )  # fmt: skip
    return "\n".join(res)


def all_table(rows: list[dict]) -> str:
    head = ["图", "收盘报警", "当时的新闻", "报警", "离前高", "几天见底", "在外几天", "买回比最低点", "这次赚亏", "买回后 10 天", "买回后 21 天"]  # fmt: skip
    body = [
        [
            f'<a href="#e{x["no"]}">[[#day_by_day]]-{x["no"]}</a>', x["on"], x["news"],
            f"<b>{lp.KIND[x['kind']][0]}</b>" if x["kind"] == "in time" else lp.KIND[x["kind"]][0],
            size(x["behind"]), str(x["low_after_alarm"]), str(x["sessions"]), against_low(x),
            f"<b>{says(x['paid'])}</b>", says(x["after_10"]), says(x["after_21"]),
        ]
        for x in rows
    ]  # fmt: skip
    page = lp.table(head, body, left=4, cls="alarms")
    kinds = iter(x["kind"] for x in rows)
    return re.sub(
        r"(?<=<tbody>)<tr>|(?<=</tr>)<tr>",
        lambda _: f'<tr data-kind="{next(kinds)}">',
        page,
    )


# --------------------------------------------------------------------------------- page
def build() -> None:
    import checks as ck
    from plotly.offline import get_plotlyjs

    ctx = ck.build_context()
    rows, times = exits(ctx, lp.read("data/scopes.json"))
    keep = ("start", "open", "path", "curve", "dollar", "reading", "both")
    res = {
        "data_to": str(ctx.win[-1].date()),
        "times": times,
        "exits": [{k: v for k, v in x.items() if k not in keep} for x in rows],
    }
    (HERE / "data" / "exits.json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False) + "\n"
    )
    sandbox_log.write(
        "nothing: the pair's 28 recorded exits",
        f"the closes of the mix from {AROUND} sessions before each alarm to {AROUND} after each buy-back",
        {
            "bought_back_after_the_low": sum(x["back_after_low"] > 0 for x in rows),
            "before_the_low": sum(x["back_after_low"] < 0 for x in rows),
            "mean_after_10_pct": round(100 * np.mean([x["after_10"] for x in rows]), 2),
            "mean_after_21_pct": round(100 * np.mean([x["after_21"] for x in rows]), 2),
        },
    )
    count = {k: sum(x["kind"] == k for x in rows) for k in lp.KIND}
    late = [x["back_after_low"] for x in rows if x["back_after_low"] > 0]
    fill = {
        "n": str(len(rows)),
        "timely": str(count["in time"]),
        "late": str(count["late"]),
        "false": str(count["false"]),
        "around": str(AROUND),
        "times_core": f"{times['core']:.1f}",
        "times_6040": f"{times['b6040']:.2f}",
        "times_spy": f"{times['spy']:.2f}",
        "NUMBER": str(NUMBER),
        "late_n": str(len(late)),
        "late_by": f"{np.median(late):.0f}",
        "early_n": str(sum(x["back_after_low"] < 0 for x in rows)),
        "same_n": str(sum(x["back_after_low"] == 0 for x in rows)),
        "lehman_21": size(next(x["after_21"] for x in rows if x["on"] == "2008-09-10")),
        "ALL_TABLE": all_table(rows),
        "CARDS": cards(rows),
        "CSS": (OUT / "page.css").read_text(),
        "JS": (OUT / "exits.js").read_text(),
        "EXITS": lp.dump(rows),
        "PLOTLY": base64.b64encode(
            gzip.compress(get_plotlyjs().encode(), 9, mtime=0)
        ).decode(),
    }
    template = (OUT / "exits_template.html").read_text()
    used = set(re.findall(r"{{(\w+)}}", template)) - {"TOC"}
    assert used <= set(fill), used - set(fill)
    body, script = template.split("<script>")
    body = re.sub(r"{{(\w+)}}", lambda m: fill.get(m[1], m[0]), body)
    body, _ = lp.numbered(body, fixed={"day_by_day": NUMBER})
    links = "".join(f'<a href="#e{x["no"]}">图 {NUMBER}-{x["no"]}</a>' for x in rows)
    body = body.replace("</nav>", f'<div class="numbers">{links}</div></nav>', 1)
    page = body + "<script>" + re.sub(r"{{(\w+)}}", lambda m: fill[m[1]], script)
    (OUT / "2026-12-14_IDEA-093_抢美元信号转现金_事件研究.html").write_text(page)
    print(
        "report/2026-12-14_IDEA-093_抢美元信号转现金_事件研究.html",
        f"{(OUT / '2026-12-14_IDEA-093_抢美元信号转现金_事件研究.html').stat().st_size / 1024:,.0f} KB",
    )


if __name__ == "__main__":
    build()
