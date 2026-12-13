# 2026-12-13: written by researcher event-flows (goal G119). RUNS, ``readings`` and ``promising`` were committed before
# any of the five runs was made.
"""IDEA-092's rule with one thing changed at a time, in the training period only (train sandbox, DX136).

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_real_yield_gate/sandbox.py run     # each run once
    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_real_yield_gate/sandbox.py check   # the same numbers again?

The research lead asked for these on 2026-12-13, after the failure review had listed them as never compared: the row
"whole book" of the scope comparison, and three choices the card had fixed by assumption (the signal, the window, the way
back in). Each is run once. ``run`` appends one line per run to ``sandbox_log.jsonl``: when, what was changed, what was
read, every number. ``check`` computes them again and compares; it adds nothing.

Not a trial and not a predictive look: the ledger and ``predictive.run_look`` are not touched, and the recorded rule, its two
looks and the card's verdict stay as they are. Nothing dated 2022 or later is opened; every input is cut at 2021-12-31
before the rule sees it. What these runs suggest can only be confirmed on data from 2022 on, once, by a card of its own.

The yardstick is the scope comparison's: the plain book from March 2012 to 2021, without the three stretches that gave the
idea; a payoff is minus the return over cash of what was sold, in shares of the book; one way costs each ETF's measured
cost and at least 2 bp, or three times that.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime
from typing import Dict, Sequence

import checks as c
import numpy as np
import pandas as pd

from alpha_research.backtests.costs.screen_costs import etf_costs

LOG = c.HERE / "sandbox_log.jsonl"
TRIPS = c.DATA / "sandbox_trips.csv"
STOCKS = ["SPY", "IWM", "EFA", "EEM", "EWJ"]
COMMODITIES = ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"]
BOOK = [*STOCKS, *c.SEVEN, *COMMODITIES]
#: the rush for cash: a round trip that is out on any of these days is left out of "without March 2020"
MARCH_2020 = ("2020-03-09", "2020-03-27")

#: name -> (what is changed, what is read that nobody had read, what I expected before reading, and why)
RUNS = {
    "whole_book": (
        "what is sold: every ETF of the plain book, stocks and commodities too",
        "returns of the plain book's stock and commodity ETFs while the recorded rule was out",
        "a loss: stocks rose in seven of the nine dated jumps to 2021",
    ),
    "nominal_yield": (
        "the signal: the ordinary 10-year yield (DGS10) in place of the real one (DFII10)",
        "returns of the seven bond funds on the days that rule was out",
        "a loss: after the real yield's alarms the ordinary yield fell back as well",
    ),
    "window_10": (
        "the window: 10 sessions in place of 21, for the alarm and for the way back in",
        "returns of the seven bond funds on the days that rule was out",
        "a loss: bonds were ahead of cash five and ten sessions after an alarm",
    ),
    "window_42": (
        "the window: 42 sessions in place of 21, for the alarm and for the way back in",
        "returns of the seven bond funds on the days that rule was out",
        "a loss: a later alarm leaves less of the rise, and bonds were ahead 42 and 63 sessions after an alarm",
    ),
    "back_after_21": (
        "the way back in: 21 sessions after the recorded alarm, whatever the yield does",
        "returns of the seven bond funds from the recorded alarm to 21 sessions later",
        "a loss: bonds were ahead of cash 21 sessions after an alarm",
    ),
}


def plain_book(bills: pd.Series) -> pd.DataFrame:
    """Weight and daily profit over cash of all 18 ETFs of the plain book, held as ``checks.core_bonds`` holds the seven."""
    folder = c._stages()

    def read(name: str) -> pd.DataFrame:
        return c.cut(pd.read_parquet(folder / name)[BOOK], c.TRAIN)

    target = read("03_scores/weights_ungated.parquet").dropna(how="all")
    total = read("01_data/etf_bars.tr_index.parquet")
    opens = read("01_data/etf_bars.open.parquet") * total / read("01_data/etf_bars.close.parquet")  # fmt: skip
    held = target.reindex(total.index).ffill().shift(1)
    profit = (held.shift(1) * (opens / total.shift(1) - 1)).fillna(0)
    profit = profit + (held * (total / opens - 1)).fillna(0)
    cash = c.visible(bills, total.index) / 100 / c.YEAR
    over = profit.sub(held.mul(cash, axis=0))
    return held.add_prefix("w_").join(over.add_prefix("p_")).loc[target.index[0] :]


def one_way_cost(names: Sequence[str]) -> pd.Series:
    """Each ETF's measured one-way cost, at least 2 bp, as a share of what is traded (screen rule set 3)."""
    bps, _ = etf_costs(list(names), capital=100_000, floor_bps=2.0, missing_bps=5.0)
    return pd.Series({t: bps[t] / 1e4 for t in names})


def fixed_length(out: pd.Series, sessions: int) -> pd.Series:
    """Out for ``sessions`` rows from each alarm of ``out``; a new alarm on the way extends the stay."""
    state = out * 0.0
    for a in c.round_trips(out).a:
        state.iloc[a : a + sessions] = 1.0
    return state


def readings(book: pd.DataFrame, names: Sequence[str], out: pd.Series) -> tuple[dict, pd.DataFrame]:  # fmt: skip
    """The scope comparison's columns for one choice of what is sold and when."""
    counted = c.outside_known(book.index)
    part = book[[f"p_{t}" for t in names]].sum(axis=1)
    weight = book[[f"w_{t}" for t in names]]
    nxt = c.next_return(out, part, counted)
    size = 0.10 / (part.rolling(63).std().shift(1) * np.sqrt(c.YEAR))
    trips = c.round_trips(out)
    trips["payoff"] = c.payoffs(out, nxt)
    trips["at_10_vol"] = c.payoffs(out, c.next_return(out, part * size.shift(1), counted))  # fmt: skip
    cost = one_way_cost(names)
    trips["cost"] = 2 * weight.mul(cost.add_prefix("w_"), axis=1).sum(axis=1).reindex(trips.alarm).to_numpy()  # fmt: skip
    trips["weight"] = weight.sum(axis=1).reindex(trips.alarm).to_numpy()
    first, last = (book.index.searchsorted(pd.Timestamp(d)) for d in MARCH_2020)
    calm = ~((trips.a <= last) & (trips.b > first))
    trips["in_march_2020"] = ~calm

    def test(x: pd.Series) -> Dict[str, float]:
        m = c.mean_test(x)
        return {"n": m["n"], "mean": m["mean"], "paid": int((x > 0).sum()), "t": m["t"]}  # fmt: skip

    ratio = c.information_ratio(out, nxt)
    use = trips.payoff.notna()
    return {
        "share_traded": float(np.nanmedian(trips.weight)),
        "sessions_out": float(trips.sessions[use].median()),
        "payoff": test(trips.payoff),
        "without_march_2020": test(trips.payoff[calm]),
        "after_1x": test(trips.payoff - trips.cost),
        "after_3x": test(trips.payoff - 3 * trips.cost),
        "after_3x_without_march_2020": test((trips.payoff - 3 * trips.cost)[calm]),
        "at_10_vol": test(trips.at_10_vol),
        "sharpe_held": ratio["sharpe_held"],
        "sharpe_with_rule": ratio["sharpe_gated"],
        "information_ratio": ratio["ratio"],
    }, trips


def promising(r: dict) -> bool:
    """Worth a card of its own? A gain after three times the cost, with March 2020 and without it, and at 10% volatility
    an average at least one standard error above zero. Fixed before the first run; it changes no recorded verdict.
    """
    return (
        r["after_3x"]["mean"] > 0
        and r["after_3x_without_march_2020"]["mean"] > 0
        and r["at_10_vol"]["t"] >= 1
    )


class Inputs:
    """The plain book and the rule's states, cut at the end of the training period before anything is computed."""

    def __init__(self) -> None:
        ctx = c.build_context()
        self.book = plain_book(c._pivot(ctx._fred, "date")["DTB3"])
        self.yields = {k: c.cut(ctx.shown[k], c.TRAIN) for k in ("DFII10", "DGS10")}
        if self.book.index[-1] > c.TRAIN or any(y.index[-1] > c.TRAIN for y in self.yields.values()):  # fmt: skip
            raise RuntimeError("an input goes past the training period")
        self.recorded = self.state("DFII10")

    def state(self, series: str, window: int = c.WINDOW) -> pd.Series:
        return c.gate(self.yields[series], window).dropna().reindex(self.book.index)

    def make(self, name: str) -> tuple[dict, pd.DataFrame]:
        if name == "whole_book":
            numbers, trips = readings(self.book, BOOK, self.recorded)
            numbers["parts"] = {
                part: readings(self.book, names, self.recorded)[0]
                for part, names in (("stocks", STOCKS), ("commodities", COMMODITIES))
            }
            return numbers, trips
        state = {
            "nominal_yield": lambda: self.state("DGS10"),
            "window_10": lambda: self.state("DFII10", 10),
            "window_42": lambda: self.state("DFII10", 42),
            "back_after_21": lambda: fixed_length(self.recorded, 21),
        }[name]()
        return readings(self.book, c.SEVEN, state)


def control(inputs: Inputs) -> None:
    """The recorded rule through the same code: it has to give the failure review's numbers, or nothing is run."""
    here, _ = readings(inputs.book, c.SEVEN, inputs.recorded)
    saved = json.loads((c.DATA / "failure_review.json").read_text())["scope"]["what"]["all bonds"]  # fmt: skip
    for key, other in (
        ("payoff", "payoff"),
        ("without_march_2020", "without_2020"),
        ("at_10_vol", "at_10_vol"),
    ):
        for field in ("n", "mean", "paid", "t"):
            if not np.isclose(here[key][field], saved[other][field], atol=1e-9):
                raise RuntimeError(f"{key}.{field}: {here[key][field]} here, {saved[other][field]} in the review")  # fmt: skip


def log_lines() -> list:
    return [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("what", choices=("run", "check"))
    what = parser.parse_args().what
    inputs, done = Inputs(), {line["name"]: line for line in log_lines()}
    control(inputs)
    tables = []
    for name, (changed, read, expected) in RUNS.items():
        numbers, trips = inputs.make(name)
        tables.append(trips.drop(columns=["a", "b"]).assign(run=name))
        numbers = json.loads(json.dumps(numbers))
        if what == "check":
            same = name in done and _same(numbers, done[name]["numbers"])
            print(f"{name}: {'same as the log' if same else 'NOT as in the log'}")
            if not same:
                return 1
            continue
        if name in done:
            raise RuntimeError(f"{name} is in the log already; each run is made once")
        line = {
            "run": len(log_lines()) + 1,
            "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "name": name,
            "changed": changed,
            "read": read,
            "data": [str(inputs.book.index[0].date()), str(inputs.book.index[-1].date())],
            "expected": expected,
            "numbers": numbers,
            "promising": promising(numbers),
            "code": subprocess.run(["git", "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True, cwd=c.HERE).stdout.strip(),
        }  # fmt: skip
        with LOG.open("a", encoding="utf-8") as file:
            file.write(json.dumps(line, ensure_ascii=False) + "\n")
        print(f"{name}: logged")
    if what == "run":
        pd.concat(tables).to_csv(TRIPS, index=False, float_format="%.6f")
    return 0


def _same(a, b) -> bool:
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    return bool(np.isclose(a, b, atol=1e-9, equal_nan=True))


if __name__ == "__main__":
    raise SystemExit(main())
