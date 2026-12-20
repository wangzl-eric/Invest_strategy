# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G183).
"""The sector book's three deepest drawdowns to 2021, its holdings, and the real numbers used as examples on the page.

A re-read of recorded run dbc75d7c through the event-study module: no backtest, no trial. Nothing after 2021-12-31 is used.
The 2015 drawdown took 96 days, so its steepest leg (August) is drawn, as the event-study guide asks.

Run: PYTHONPATH=.:knowledge/studies/2026-12-20_simulation_calibration python <this folder>/sector_episodes.py <run folder of dbc75d7c>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from episodes import CN, chart

from alpha_research.backtests.reporting import event_study as es
from alpha_research.backtests.reporting.event_study.render import write
from alpha_research.review.pipeline import default_price_loader

HERE = Path(__file__).resolve().parent
END = "2021-12-31"
EPISODES = (
    ("2020", "2020-02-14", "2020-03-31", "2020-02-19", "2020-03-23"),
    ("2018", "2018-09-17", "2018-12-31", "2018-09-21", "2018-12-24"),
    ("2015", "2015-08-03", "2015-09-04", "2015-08-10", "2015-08-25"),
)
SECTORS = {"XLK": "科技", "XLF": "金融", "XLE": "能源", "XLV": "医疗", "XLC": "通信", "XLY": "可选消费", "XLP": "必需消费",
           "XLI": "工业", "XLB": "材料", "XLRE": "地产", "XLU": "公用事业"}  # fmt: skip
CN.update({"the book": "行业轮动", **{k: f"{v} {k}" for k, v in SECTORS.items()}})


def grow(x: pd.Series) -> float:
    return float((1 + x).prod() - 1)


def main(run: Path) -> None:
    book = es.load_run(run)
    daily = pd.read_csv(HERE / "results/sector_rotation_v1_daily.csv.gz", index_col=0, parse_dates=True)  # fmt: skip
    net = daily.drop(columns="cash").add(daily["cash"], axis=0)
    first = str(daily.index[0].date())
    worst = es.worst_stretches(book.net.loc[first:END], 3)
    print(worst)
    out = {
        "run": run.name,
        "worst": json.loads(worst.to_json(orient="records", date_format="iso")),
        "episodes": {},
    }
    for name, start, end, peak, trough in EPISODES:
        study = es.build(
            book, start, end, phases=[es.Phase.parse(f"{peak}:{trough}:red:fall")]
        )
        page = write(study, HERE / "episodes", pictures=False)["page"]
        by = {s.key: s for s in study.sections}
        table = by["loss"].table
        low = table.columns[1]
        held = table[~table["holding"].isin(["the book", "interest minus costs"])]
        top = held.sort_values(low).head(3)["holding"].tolist()
        w = book.weights.loc[:peak].iloc[-1]
        inside = net.loc[peak:trough].iloc[1:]
        out["episodes"][name] = {
            "window": [start, end],
            "fall": [peak, trough],
            "page": f"episodes/{page.name}",
            "prices": chart(by["prices"].panels[0], study, "第一天 = 100", ["the book", "SPY buy and hold", "60/40"]),
            "loss_chart": chart(by["loss"].panels[0], study, "赚亏，占整本账的 %", [*top, "the book"]),
            "top": top,
            "table": json.loads(table.to_json(orient="records")),
            "weights_at_peak": {k: float(w[k]) for k in SECTORS if k in w},
            "loss": {"book": grow(inside["x1"]), "basket": grow(inside["basket"]),
                     "range": [min(grow(inside[c]) for c in inside.columns if c != "basket"), max(grow(inside[c]) for c in inside.columns if c != "basket")]},
            "notes": list(by["positions"].notes),
        }  # fmt: skip
        e = out["episodes"][name]
        print(name, e["loss"], top, e["notes"], table.to_string(), sep="\n ")
        print({k: round(v, 3) for k, v in e["weights_at_peak"].items()})
    px = default_price_loader(["SPY", "IEF"], "2013-01-01", END)
    month = px.index.to_period("M")
    # the 60/40 goes back to its weights at each month-end close and bears no costs
    anchor = px.groupby(month).last().shift(1).reindex(month).set_axis(px.index)
    level = (px / anchor).dot(pd.Series({"SPY": 0.6, "IEF": 0.4}))
    mix = level / level.groupby(month).shift(1).fillna(1.0) - 1
    marks = pd.DataFrame({"SPY": px["SPY"].pct_change(), "6040": mix}).loc[daily.index]
    assert not marks.isna().any().any()
    marks.round(8).to_csv(HERE / "results/sector_benchmarks.csv.gz", compression={"method": "gzip", "mtime": 0})  # fmt: skip
    h = book.weights.loc[first:END, list(SECTORS)]
    moved = h.diff().abs().sum(axis=1).gt(1e-12)
    moved.iloc[0] = True
    (100 * h[moved]).round(3).to_csv(
        HERE / "results/sector_holdings.csv.gz",
        compression={"method": "gzip", "mtime": 0},
    )
    (HERE / "results/sector_episodes.json").write_text(json.dumps(out, ensure_ascii=False) + "\n")  # fmt: skip


if __name__ == "__main__":
    main(Path(sys.argv[1]))
