# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, plan D's episode review).
"""The old base book's three deepest drawdowns, through the event-study module. A re-read of run d8cba4eb, no backtest.

The second one (May 2013 to March 2016) is a slide of 34 months, so its steepest leg is drawn, as the guide asks.
Writes one page per episode under episodes/ and results/episodes.json: the charts of the overfitting page, the loss by
holding, the trade days, and what the three trend speeds lost in the same days (results/plateau_daily.csv.gz).
Episodes are data already seen: what they suggest is observed, not tested.

Run: PYTHONPATH=. python <this folder>/episodes.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.backtests.reporting import event_study as es
from alpha_research.backtests.reporting.event_study.render import figure, write

HERE = Path(__file__).resolve().parent
RUN = "d8cba4eb"
#: id, window, shaded fall (peak to trough; for 2013 the first leg)
EPISODES = (
    ("2020", "2020-03-02", "2020-03-31", "2020-03-06", "2020-03-18"),
    ("2013", "2013-05-01", "2013-07-05", "2013-05-02", "2013-06-24"),
    ("2006", "2006-05-08", "2006-06-30", "2006-05-10", "2006-06-14"),
)
CN = {
    "the book": "旧底仓",
    "SPY buy and hold": "标普 500（SPY）",
    "60/40": "60/40",
    "interest minus costs": "利息减成本",
    "TIP": "通胀挂钩债 TIP",
    "EMB": "新兴市场债 EMB",
    "LQD": "公司债 LQD",
    "HYG": "高收益债 HYG",
    "GLD": "黄金 GLD",
    "EFA": "海外股票 EFA",
    "EWJ": "日本股票 EWJ",
}


def chart(panel, study, unit: str, keep: list | None = None) -> dict:
    """The module's own figure, names in Chinese, Mondays labelled, at most the named lines."""
    fig = json.loads(figure(panel, study, 330).to_json())
    data = []
    for t in fig["data"]:
        group = t.get("legendgroup", "")
        base = group.replace(" (not held)", "")
        if keep is not None and base not in keep:
            continue
        if t.get("meta") == "label":
            continue
        t["name"] = CN.get(base, base)
        data.append(t)
    days = study.window.calendar
    ticks = [d for d in days if d.weekday() == 0]
    x = fig["layout"]["xaxis"]
    x.update(
        tickvals=[f"{d:%Y-%m-%d}" for d in ticks],
        ticktext=[f"{d.month}月{d.day}日" for d in ticks],
        tickangle=0,
        hoverformat="%Y-%m-%d",
    )
    fig["layout"]["yaxis"]["title"]["text"] = unit
    fig["layout"]["margin"] = {"l": 60, "r": 16, "t": 36, "b": 40}
    fig["layout"]["height"] = 330
    fig["layout"].pop("template", None)
    return {"data": data, "layout": fig["layout"]}


def main() -> None:
    book = es.load_run(RUN)
    speeds = pd.read_csv(
        HERE / "results/plateau_daily.csv.gz", index_col=0, parse_dates=True
    )
    worst = es.worst_stretches(book.net, 3) if hasattr(book, "net") else None
    out = {
        "run": RUN,
        "worst": json.loads(worst.to_json(orient="records", date_format="iso"))
        if worst is not None
        else [],
        "episodes": {},
    }
    for name, start, end, peak, trough in EPISODES:
        study = es.build(
            book, start, end, phases=[es.Phase.parse(f"{peak}:{trough}:red:fall")]
        )
        path = write(study, HERE / "episodes", pictures=False)["page"]
        by = {s.key: s for s in study.sections}
        loss = by["loss"]
        table = loss.table
        low = table.columns[1]
        names = table["holding"].tolist()
        top = (
            table[~table["holding"].isin(["the book", "interest minus costs"])]
            .sort_values(low)
            .head(3)["holding"]
            .tolist()
        )
        inside = speeds.loc[peak:trough].iloc[1:]
        out["episodes"][name] = {
            "window": [start, end],
            "fall": [peak, trough],
            "page": f"episodes/{path.name}",
            "prices": chart(by["prices"].panels[0], study, "第一天 = 100"),
            "loss": [p.title for p in loss.panels],
            "loss_chart": chart(
                loss.panels[0], study, "赚亏，占整本账的 %", [*top, "the book"]
            ),
            "top": top,
            "table": json.loads(table.to_json(orient="records")),
            "columns": list(table.columns),
            "notes": list(by["positions"].notes),
            "speeds": {
                k: float((1 + inside[k]).prod() - 1)
                for k in ("trend x0.5", "trend x1", "trend x2")
            },
            "before_first_trade": {},
        }
        real = next(x for p in by["macro"].panels for x in p.lines if "real" in x.label)
        e = out["episodes"][name]
        e["real_yield"] = [float(real.values.loc[d]) for d in (peak, trough)]
        assert names[-1] == "the book"
        print(
            name,
            path.name,
            top,
            out["episodes"][name]["real_yield"],
            out["episodes"][name]["speeds"],
            *out["episodes"][name]["notes"],
            sep="\n  ",
        )
    slide = speeds.loc["2013-05-02":"2016-03-15"].iloc[1:]
    out["slide_2013_2016"] = {
        k: float((1 + slide[k]).prod() - 1)
        for k in ("trend x0.5", "trend x1", "trend x2")
    }
    for name, cut in (("2013", "2013-05-31"), ("2006", "2006-05-31")):
        e = out["episodes"][name]
        part = speeds.loc[e["fall"][0] : cut, "trend x1"].iloc[1:]
        e["before_first_trade"] = {"to": cut, "loss": float(np.prod(1 + part) - 1)}
        print(name, e["before_first_trade"])
    print(out["slide_2013_2016"], out["worst"])
    (HERE / "results/episodes.json").write_text(
        json.dumps(out, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    main()
