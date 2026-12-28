"""A handbook of the owner's best saved basket (G307): the data and the numbers. Made 2026-12-28.

    python alpha_research/research/strategies/saved_basket_v1/handbook/build_basket_handbook.py data
    python alpha_research/research/strategies/saved_basket_v1/handbook/build_basket_handbook.py numbers
    python alpha_research/research/strategies/saved_basket_v1/handbook/build_basket_handbook.py page

``data`` runs only where the saved runs and the price lake are (``IBKR_SHARED_ROOT``). It reads the basket page's own
module, proves that each strategy's holdings give its saved returns back, and writes ``daily.csv.gz``, ``sizes.csv``,
``exposure.csv.gz`` and ``sources.json``. ``numbers`` reads those four files only and writes ``numbers.json``. ``page`` reads
those and writes the page (``basket_handbook_page.py``).

Only saved results are read: no backtest, no recorded run, no trial, no simulated or resampled number. The owner's list
of saved baskets is never opened: the six keys are typed here.

The basket mixes strategies whose day ends at the open with one whose day ends at the close, so the plain daily
volatility of its curve reads too low. The basket page puts the volatility together from the days of each strategy and the
correlations of their months (``alpha_research/portfolio/basket.py``), and reads 60/40 and the S&P 500 from days alone:
two rulers. Here every curve is brought to 10% by one ruler, days, the open-dated part set against the close-dated part
on both days they share (:func:`true_volatility`). The sizes of the strategies against each other stay the tool's; only
the last constant that brings the basket to 10% differs. What the basket page itself shows stands apart (``basket_page``
in ``numbers.json``), and ``sizes.csv`` and ``exposure.csv.gz`` keep its sizes.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.portfolio import bad_times as bt
from alpha_research.portfolio import basket as bk

HERE = Path(__file__).resolve().parent
ROOT = Path(bk.__file__).resolve().parents[2]
FIRST_HANDBOOK = ROOT / "alpha_research/research/strategies/base_book_v1/handbook"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hb = _load("build_handbook", FIRST_HANDBOOK / "build_handbook.py")

FILES = ("daily.csv.gz", "sizes.csv", "exposure.csv.gz", "sources.json")
NUMBERS = "numbers.json"
END = pd.Timestamp("2025-09-30")
TARGET = bk.TARGET
METHOD = "equal_risk"

#: the owner's basket of 2026-12-27 as saved, and the version that can be bought (049 and 051 long only)
VERSIONS = {
    "saved": [
        "IDEA-070.long",
        "IDEA-016.long",
        "IDEA-017.long",
        "IDEA-049.ls",
        "IDEA-051.ls",
        "IDEA-086",
    ],
    "buy_only": [
        "IDEA-070.long",
        "IDEA-016.long",
        "IDEA-017.long",
        "IDEA-049.long",
        "IDEA-051.long",
        "IDEA-086",
    ],
}
FORMS = list(dict.fromkeys(VERSIONS["saved"] + VERSIONS["buy_only"]))
#: from the research lead's plan; the build stops when one is missed by more than TOLERANCE
KNOWN = {"sharpe": 0.9386, "max_dd": -0.2192, "worst_month": -0.1418, "beta": 0.2554}
#: the Sharpe ratio of a small account in whole shares, as the basket page shows it
KNOWN_WHOLE = {"saved": 0.8712, "buy_only": 0.7434}
TOLERANCE = 0.0005
#: what the page showed when the owner kept the basket, on the old curves of 017
OLD_PAGE = {"sharpe": 0.905, "max_dd": -0.231, "whole_shares": 0.84, "paper": 0.91}
#: how many mixes had been looked at when this one was picked: the basket page's own counter on the day the owner
#: kept the basket (94; research lead, 2026-12-28)
MIXES_LOOKED_AT = 94
#: the four mixes with 60/40 and the two with the S&P 500 (plan, section 9) were looked at after those 94
MIXES_AFTER = 6
#: the clock of 60/40: M-001 is SPY and IEF from close to close
SIXTY_CLOCK = "close"

SCREEN_RUNS = {
    "070": "momentum_after_gain_xs_idea070@5841d4e5e602",
    "016": "reserve_drain_idea016@260533001efe",
    "017": "credit_equity_wedge_idea017@6b4613fc0728",
    "049": "duration_carry_ts_idea049@ac9aa96981da",
    "051": "dollar_trend_idea051@7c5b5f792e13",
}
GATED_RUN = "cond_trend_gate_6040_equity_leg@b536673e126e"
#: a fall of more sessions than this is shown by month
LONG_FALL = 40
#: the parts of the window the page looks at, first and last year
SPANS = {
    "2009_2016": (2009, 2016),
    "2017_2025": (2017, 2025),
    "2009_2021": (2009, 2021),
    "2022_2025": (2022, 2025),
}
#: days in the longer stretches a Sharpe ratio is also read from
STRETCHES = (5, 10, 21)
#: the page names the days on which a version holds more than this many times the capital
CROWDED = 4.0
#: the day of the deepest fall the page looks at
FALL_DAY = "2018-02-05"

# ---- what each fund is. A fund in no list stops the build.
SHARES = """SPY IWM QUAL USMV IWD IWN IWO IJH RSP MTUM SCHD XLK XLF XLE XLV XLI XLY XLP XLU XLB IYR VOX SMH IGV FDN
CIBR SKYY KBE KRE KIE XBI IHI XHB XRT ITA IYT XOP OIH AMLP XME EEM EWJ INDA FXI EWT EWY EWA EWH EWS AAXJ VNM KSA EIDO
EFA VGK EWU EWG EWQ EWL EWI EWP EZA EWC EWZ EWW ILF MOO KWEB GDX GDXJ SILJ COPX URA ICLN LIT IGF BOTZ""".split()
GROUPS = {
    "shares": SHARES,
    "treasuries": ["IEI", "IEF", "TLT", "ZROZ"],
    "shy": ["SHY"],
    "credit": ["HYG", "LQD", "EMB"],
    "cash": ["BIL", "SGOV"],
}
#: rows of exposure the page quotes
EXPOSURE_DAYS = (
    "2018-01-26",
    "2018-02-05",
    "2020-03-09",
    "2021-11-09",
    "2022-06-15",
)


class Stop(ValueError):
    """The build stops: a number or a proof does not hold."""


def need(holds: bool, words: str) -> None:
    if not holds:
        raise Stop(words)


# --- exposure ---------------------------------------------------------------------------------------------------------


def group_of(fund: str) -> str:
    for name, funds in GROUPS.items():
        if fund in funds:
            return name
    raise Stop(f"the fund {fund} is in no list of GROUPS")


def monthly_to_days(by_month: pd.Series, days: pd.DatetimeIndex) -> np.ndarray:
    """The value of each day's month."""
    values = by_month.reindex(days.to_period("M"))
    need(not values.isna().any(), "a day has no size for its month")
    return values.to_numpy(float)


def exposure(
    weights: Mapping[str, pd.DataFrame], sizes: pd.DataFrame, days: pd.DatetimeIndex
) -> pd.DataFrame:
    """What the basket holds, a day at a time, as a multiple of the capital.

    ``weights``: strategy -> its own book (date x fund, share of its capital); ``sizes``: month x strategy, the size it
    is held at. A group is net over strategies; ``gross``, ``shorts`` and the money in funds are added strategy by
    strategy, so a fund one strategy holds and another sold short counts in both.
    """
    columns = [*GROUPS, "gross", "money_with_shy", "money_without_shy", "shorts"]
    out = pd.DataFrame(0.0, index=days, columns=columns)
    net: Dict[
        str, np.ndarray
    ] = {}  # each fund, one strategy's short against another's long
    for key, size in sizes.items():
        w = weights[key]
        for fund in w.columns:
            group_of(str(fund))  # every column, held or not
        w = w.reindex(days).ffill().fillna(0.0)
        times = monthly_to_days(size, days)
        for name in GROUPS:
            mine = [c for c in w.columns if group_of(str(c)) == name]
            out[name] += w[mine].sum(axis=1).to_numpy() * times
        longs = w.clip(lower=0.0)
        risky = longs[[c for c in w.columns if group_of(str(c)) not in ("cash", "shy")]]
        shy = longs[[c for c in w.columns if group_of(str(c)) == "shy"]]
        out["gross"] += w.abs().sum(axis=1).to_numpy() * times
        out["money_without_shy"] += risky.sum(axis=1).to_numpy() * times
        out["money_with_shy"] += (
            risky.sum(axis=1) + shy.sum(axis=1)
        ).to_numpy() * times
        out["shorts"] += -w.clip(upper=0.0).sum(axis=1).to_numpy() * times
        for fund in w.columns:
            net[str(fund)] = net.get(str(fund), 0.0) + w[fund].to_numpy() * times
    out["gross_netted"] = sum(np.abs(x) for x in net.values())
    return out


def first_money(first: pd.DataFrame) -> pd.Series:
    """The old base book's money in funds, from the first handbook's holdings: cash funds and SHY left out."""
    out = (*GROUPS["cash"], *GROUPS["shy"])
    mine = [c for c in first.columns if c.startswith("w_") and c[2:] not in out]
    return first[mine].sum(axis=1)


# --- the data step ----------------------------------------------------------------------------------------------------


def _book_of(root: Path, run: str) -> Path:
    name, start = run.split("@")
    found = [p for p in (root / name).iterdir() if p.name.startswith(start)]
    need(len(found) == 1, f"run folder of {run}: {found}")
    return found[0]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _corrected_books(shared: Path, items: Mapping, reader) -> Dict[str, dict]:
    """The books of 017 and 051 that the study of 2026-12-24 booked again, with their holdings from its own functions.

    Proved twice: the holdings give the study's file back, and the file less what the screen left of the bill rate is
    the series the basket tool uses.
    """
    from alpha_research.signals import evaluate as ev
    from knowledge.shared.guards import tied_books

    study = ROOT / "knowledge/studies/2026-12-24_what_gets_in"
    runs = shared / "data/signal_runs"

    def booked(run: Path, w: pd.DataFrame, result: str, key: str) -> dict:
        told = json.loads((run / "signal_eval.json").read_text())
        roo = pd.read_parquet(run / "stages/04_eval/open_to_open.parquet")
        rf = pd.read_parquet(run / "stages/04_eval/risk_free_daily.parquet").iloc[:, 0]
        w = w.reindex(columns=roo.columns).fillna(0.0)
        out = ev.portfolio_returns(
            w,
            roo,
            rf,
            rebalance_days=told["rebalance_days"],
            cost_bps=told["cost_bps_one_way"],
            self_financing=False,
        )
        file = study / "results" / f"{result}.csv.gz"
        saved = pd.read_csv(file, index_col=0, parse_dates=True)
        held = ev.held(w, told["rebalance_days"]).shift(2).where(roo.notna())
        held = held.fillna(0.0).reindex(saved.index)
        net_gap = float((out["net"].reindex(saved.index) - saved["net"]).abs().max())
        money_gap = float((held.sum(axis=1) - saved["exposure"]).abs().max())
        rest = reader._bill_rate(run, rf.index) - rf
        above = saved["net"] - rest.reindex(saved.index).fillna(0.0) * saved["exposure"]
        daily = items[key].daily
        daily = daily[daily.index <= END]
        shown_gap = float((above.reindex(daily.index) - daily).abs().max(skipna=False))
        need(
            max(net_gap, money_gap, shown_gap) < 1e-9,
            f"{key}: {net_gap:.1e} {money_gap:.1e} {shown_gap:.1e}",
        )
        return {
            "weights": held,
            "net": above,
            "run": run,
            "file": file,
            "proof": {
                "kind": "the study's own functions, against its file and the basket tool's series",
                "gap_net_to_study_file": net_gap,
                "gap_money_to_study_file": money_gap,
                "gap_to_tool_series": shown_gap,
            },
        }

    r17 = _book_of(runs, SCREEN_RUNS["017"])
    columns = list(pd.read_parquet(r17 / "stages/04_eval/open_to_open.parquet").columns)
    scores = pd.read_parquet(r17 / "stages/03_scores/scores.parquet")[columns]
    out = {
        "IDEA-017.long": booked(
            r17,
            tied_books.share_equally(scores, 1),
            "idea017_corrected",
            "IDEA-017.long",
        )
    }
    c51 = _load("correct_051", study / "correct_051.py")
    r51 = c51.saved_run()
    need(
        r51 == _book_of(runs, SCREEN_RUNS["051"]),
        f"051: the study reads another run {r51}",
    )
    _, new = c51.scores_twice(r51)
    told = json.loads((r51 / "signal_eval.json").read_text())
    n = len(pd.read_parquet(r51 / "stages/04_eval/open_to_open.parquet").columns)
    out["IDEA-051.ls"] = booked(
        r51,
        ev.positions(new, told["scope"], told["kind"]),
        "idea051_corrected_long_short",
        "IDEA-051.ls",
    )
    out["IDEA-051.long"] = booked(
        r51,
        ev.long_only_book(new, told["scope"], n)[1],
        "idea051_corrected",
        "IDEA-051.long",
    )
    return out


def _books(shared: Path, items: Mapping, reader) -> Dict[str, dict]:
    """strategy -> its holdings, proved."""
    from alpha_research.portfolio import held as hd

    out = _corrected_books(shared, items, reader)
    for key in FORMS:
        if key in out:
            continue
        item = items[key]
        daily = item.daily[item.daily.index <= END]
        if key == "IDEA-086":
            found = [
                p
                for p in (shared / "data/signal_runs").rglob("returns_gated.parquet")
                if "trend_gate_6040_equity" in str(p)
            ]
            need(len(found) == 1, f"086: {found}")
            file = found[0]
            run = file.parents[2]
            need(f"{run.parent.name}@{run.name[:12]}" == GATED_RUN, f"086: {run}")
        else:
            card, form = key[len("IDEA-") :].split(".")
            run = _book_of(shared / "data/signal_runs", SCREEN_RUNS[card])
            books = sorted(run.rglob("portfolio_signal.parquet"))
            need(len(books) == 1, f"{key}: {books}")
            file = hd.book_file(books[0], f"IDEA-{card}.{form}")
        held = hd.held(file, shown=daily)
        need(held.proof, f"{key}: no proof, {held.reason} ({held.difference})")
        shown_gap = float((held.net.reindex(daily.index) - daily).abs().max())
        need(shown_gap < 1e-9, f"{key}: {shown_gap:.1e} from the tool's series")
        out[key] = {
            "weights": held.weights,
            "net": held.net,
            "run": run,
            "file": file,
            "proof": {
                "kind": "alpha_research.portfolio.held",
                "gap_to_saved_net": held.difference,
                "gap_to_tool_series": shown_gap,
            },
        }
    return out


def data(here: Path = HERE) -> None:
    """Read the basket tool and the saved runs, prove the holdings, write the four files."""
    nowhere = Path(tempfile.mkdtemp(prefix="basket_handbook_")) / "none.jsonl"
    os.environ["RESEARCH_BASKETS_FILE"] = str(nowhere)  # the owner's list: never
    from alpha_research.research_pack.home import basket as page
    from alpha_research.research_pack.home import server

    app = server.make_app()
    view = app.home.view()
    desk = app.basket
    need(desk.file == nowhere, f"the basket desk reads {desk.file}")
    items = {i.key: i for card in desk.cards(view) for i in card.items}
    market = page.market(desk.reader)
    pool = [i for i in items.values() if i.tier == "pool"]
    base = items.get("M-010")
    shared = hb.shared_root()
    clocks = {k: items[k].clock for k in FORMS}

    results = {}
    for version, keys in VERSIONS.items():
        results[version] = page.work(
            [items[k] for k in keys], pool, base, market, METHOD
        )
    full = bk.align({k: items[k].daily for k in FORMS})
    held = {}
    for version, keys in VERSIONS.items():
        frame = bk.align({k: items[k].daily for k in keys})
        need(
            frame.index.equals(full.index) and frame.equals(full[keys]),
            f"{version}: the six alone are not the six of the eight",
        )
        held[version] = bk.basket(full[keys], METHOD, clocks)
        theirs = results[version].held
        gap = float((held[version].daily - theirs.daily).abs().max())
        need(gap < 1e-12, f"{version}: not the page's basket, gap {gap:.1e}")
        sold = results[version].sold
        need(
            abs(sold - KNOWN_WHOLE[version]) <= TOLERANCE,
            f"{version}: whole-share Sharpe {sold}",
        )
    days = held["saved"].daily.index
    need(held["buy_only"].daily.index.equals(days), "the two versions have other days")

    # ---- daily.csv.gz
    first = hb.read_daily(hb.DAILY)
    copied = first[["r_m001", "spy_tr", "cash", "replay", "rf"]]
    daily = full.join(copied.reindex(full.index))
    # not the first handbook's column, which dates the dollar by its release (up to eight days later, for a signal):
    # whether the dollar fell IN a month is a matter of the values' own dates
    dollar = fell_in_month(hb._fred(shared, "DTWEXBGS")[: daily.index[-1]])
    daily["dollar_fell"] = (
        dollar.reindex(daily.index.to_period("M")).fillna(-1).astype(int).to_numpy()
    )
    need(
        not daily.isna().any().any(),
        "a day of the strategies is not in the first handbook",
    )
    daily.index.name = "date"
    ief = hb.total_return(shared, "IEF").reindex(daily.index)
    spy = hb.total_return(shared, "SPY").reindex(daily.index)
    mix_gap = float((daily["r_m001"] - (0.6 * spy + 0.4 * ief)).abs().max(skipna=False))
    spy_gap = float((daily["spy_tr"] - spy).abs().max(skipna=False))
    need(mix_gap < 1e-9 and spy_gap < 1e-9, f"60/40 {mix_gap:.1e}, SPY {spy_gap:.1e}")
    tool_gap = float(
        (market.reindex(days) - (daily["spy_tr"] - daily["cash"]).reindex(days))
        .abs()
        .max()
    )

    # ---- sizes: AFTER the factor that brings the drawn curve to 10%
    rows = []
    wide = {}
    for version, h in held.items():
        wide[version] = h.path * (TARGET / h.vol_before)
        for key in VERSIONS[version]:
            for month, size in wide[version][key].items():
                rows.append((version, key, str(month), float(size)))
    sizes = pd.DataFrame(rows, columns=["version", "strategy", "month", "size"])

    # ---- holdings and exposure
    books = _books(shared, items, desk.reader)
    weights = {k: b["weights"] for k, b in books.items()}
    out = pd.DataFrame(index=daily.index)
    ffilled = {}
    for key in FORMS:
        w = weights[key]
        missing = int(len(days.difference(w.index)))
        out[f"book:{key}"] = (
            w.reindex(daily.index).ffill().fillna(0.0).abs().sum(axis=1)
        )
        ffilled[key] = missing
    for (
        key
    ) in (
        FORMS
    ):  # money in funds per unit of a strategy: bought only, no cash funds, SHY apart
        w = weights[key].reindex(daily.index).ffill().fillna(0.0).clip(lower=0.0)
        groups = {c: group_of(str(c)) for c in w.columns}
        risky = [c for c, g in groups.items() if g not in ("cash", "shy")]
        out[f"money:{key}"] = w[risky].sum(axis=1)
        out[f"shy:{key}"] = w[[c for c, g in groups.items() if g == "shy"]].sum(axis=1)
    out["money:M-010"] = first_money(first).reindex(daily.index)
    need(not out["money:M-010"].isna().any(), "a day has no holding of the old book")
    for version, keys in VERSIONS.items():
        e = exposure(weights, wide[version][keys], days)
        for column in e:
            out[f"{version}:{column}"] = e[column]
    out.index.name = "date"
    for version, keys in VERSIONS.items():
        both = out.loc[days, f"{version}:money_with_shy"]
        risky = out.loc[days, f"{version}:money_without_shy"]
        for part, whole in (("money", risky), ("shy", both - risky)):
            by_strategy = sum(
                out.loc[days, f"{part}:{k}"] * monthly_to_days(wide[version][k], days)
                for k in keys
            )
            gap = float((by_strategy - whole).abs().max())
            need(
                gap < 1e-9, f"{version}: {part} by strategy does not add up, {gap:.1e}"
            )

    # ---- the same basket with the whole-share replays in place of the paper books, as the basket page makes its number
    whole = {}
    for version, keys in VERSIONS.items():
        r = results[version]
        chosen = [items[k] for k in keys]
        replays = {i.name: page._over(i.replay, r.frame.index) for i in chosen}
        replays = {n: x for n, x in replays.items() if x is not None}
        # a replayed book is an account valued at the close
        hours = {i.name: i.clock for i in chosen} | dict.fromkeys(replays, "close")
        again, sold = page._sold(r.frame[list(hours)], replays, METHOD, hours)
        need(abs(sold - r.sold) < 1e-12, f"{version}: whole shares {sold}")
        whole[version] = {
            "sharpe": sharpe_of(again.sleeves, hours),
            "replayed": [k for k in keys if items[k].name in replays],
        }

    # ---- holdings x size x returns, less costs, is the drawn curve
    end_to_end = {}
    for version, keys in VERSIONS.items():
        total = sum(
            books[k]["net"].reindex(days).fillna(0.0)
            * monthly_to_days(wide[version][k], days)
            for k in keys
        )
        end_to_end[version] = float((total - held[version].daily).abs().max())
        need(end_to_end[version] < 1e-9, f"{version}: {end_to_end[version]:.1e}")

    sources = {
        "read_on": dt.date.today().isoformat(),
        "main_read_by_the_tool": view.repo.sha,
        "weighting": METHOD,
        "clocks": clocks,
        "vol_times": {v: h.vol_times for v, h in held.items()},
        "vol_before": {v: h.vol_before for v, h in held.items()},
        "whole_shares_sharpe": {v: results[v].sold for v in VERSIONS},
        "whole_shares_one_ruler": {v: x["sharpe"] for v, x in whole.items()},
        "whole_shares_replayed": {v: x["replayed"] for v, x in whole.items()},
        "paper_sharpe": {
            v: float(results[v].table.at["basket", "sharpe"]) for v in VERSIONS
        },
        "pool_line_sharpe": float(results["saved"].table.at["pool", "sharpe"]),
        "pool_line_members": [i.name for i in pool],
        "strategies": {
            k: {
                "name": items[k].name,
                "what": items[k].what,
                "card_state": items[k].state,
                "can_be_held": items[k].held,
                "corrected": items[k].renewed,
                "run": f"{books[k]['run'].parent.name}@{books[k]['run'].name[:12]}",
                "file_read": books[k]["file"].name,
                "file_sha256": _sha(books[k]["file"]),
                "days_without_holdings_filled": ffilled[k],
                "proof": books[k]["proof"],
            }
            for k in FORMS
        },
        "proofs": {
            "size_x_holdings_to_drawn_curve": end_to_end,
            "sixty_forty_to_lake": mix_gap,
            "spy_to_lake": spy_gap,
            "spy_above_cash_to_the_tool": tool_gap,
        },
    }
    here.mkdir(parents=True, exist_ok=True)
    hb.write_daily(daily, here / "daily.csv.gz")
    hb.write_daily(out, here / "exposure.csv.gz")
    sizes.to_csv(here / "sizes.csv", index=False, lineterminator="\n")
    (here / "sources.json").write_text(
        json.dumps(sources, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    need(not nowhere.exists(), "something was written where the owner's list would be")
    print(f"wrote {', '.join(FILES)}; {days[0].date()} to {days[-1].date()}")


# --- the numbers step -------------------------------------------------------------------------------------------------


def with_the_limits_count(exposure: pd.DataFrame) -> pd.DataFrame:
    """Three more columns for each version, from the saved ones.

    ``held``: what the limit of the whole account counts (``allocator.py``): bought and sold, one fund netted over the
    strategies, cash funds left out. The one count of size on the page. ``money_netted``: what is bought when one
    strategy's short is first set against another's long; SHY counted, cash funds left out. ``shorts_netted``: what is
    then still sold short.
    """
    out = exposure.copy()
    for v in VERSIONS:
        gross, cash = exposure[f"{v}:gross_netted"], exposure[f"{v}:cash"]
        need((cash.dropna() > -1e-12).all(), f"{v}: a cash fund sold short")
        net = sum(exposure[f"{v}:{g}"] for g in GROUPS)  # a group is bought less sold
        out[f"{v}:held"] = gross - cash
        out[f"{v}:money_netted"] = (gross + net) / 2 - cash
        out[f"{v}:shorts_netted"] = ((gross - net) / 2).round(12)
    return out


def read_files(here: Path = HERE) -> SimpleNamespace:
    daily = hb.read_daily(here / "daily.csv.gz")
    exp = with_the_limits_count(hb.read_daily(here / "exposure.csv.gz"))
    sizes = pd.read_csv(here / "sizes.csv")
    sources = json.loads((here / "sources.json").read_text(encoding="utf-8"))
    return SimpleNamespace(daily=daily, exposure=exp, sizes=sizes, sources=sources)


def sizes_of(sizes: pd.DataFrame, version: str) -> pd.DataFrame:
    """month x strategy, the saved sizes of one version."""
    mine = sizes[sizes["version"] == version]
    out = mine.pivot(index="month", columns="strategy", values="size")
    out.index = pd.PeriodIndex(out.index, freq="M")
    return out[VERSIONS[version]]


def baskets(files: SimpleNamespace) -> Dict[str, bk.Basket]:
    """The two baskets again from the daily file; the saved sizes and vol_times must be theirs."""
    out = {}
    for version, keys in VERSIONS.items():
        h = bk.basket(files.daily[keys], METHOD, files.sources["clocks"])
        mine = h.path * (TARGET / h.vol_before)
        saved = sizes_of(files.sizes, version)
        need(mine.index.equals(saved.index), f"{version}: the months of sizes.csv")
        gap = float((mine - saved).abs().max().max())
        need(gap < 1e-9, f"{version}: sizes.csv is not the tool's sizes, gap {gap:.1e}")
        need(
            abs(h.vol_times - files.sources["vol_times"][version]) < 1e-9,
            f"{version}: vol_times",
        )
        out[version] = h
    return out


def curve_from_sizes(files: SimpleNamespace, version: str) -> pd.Series:
    """size x the strategy's own return, added over the six: the drawn curve."""
    saved = sizes_of(files.sizes, version)
    days = files.daily.index[files.daily.index.to_period("M").isin(saved.index)]
    return sum(
        files.daily[k].reindex(days) * monthly_to_days(saved[k], days)
        for k in VERSIONS[version]
    )


def true_volatility(
    parts: pd.DataFrame,
    clocks: Mapping[str, str],
    keep: Optional[Sequence[bool]] = None,
) -> float:
    """Volatility a year of the sum of the columns of ``parts``, read from days, whatever hour each one ends its day.

    A day of a strategy that trades at the open runs from the open before to this one. It shares the trading hours with
    the day before of a book that trades at the close, and the night with that book's day of the same date. So the two
    groups are set against each other on both days; inside a group the days are the same hours. On one clock this is the
    plain volatility of the days. ``keep``: only these days count (the day before is still the real one).
    """
    late = [c for c in parts if clocks[c] == "close"]
    closes = parts[late].sum(axis=1)
    both = pd.DataFrame(
        {
            "open": parts.drop(columns=late).sum(axis=1),
            "close": closes,
            "close_before": closes.shift(1),
        }
    )
    if keep is not None:
        both = both[np.asarray(keep)]
    c = both.cov()
    shared = c.at["open", "close"] + c.at["open", "close_before"]
    return math.sqrt(c.at["open", "open"] + c.at["close", "close"] + 2 * shared) * (
        bk.YEAR
    )


def sharpe_of(
    parts: pd.DataFrame,
    clocks: Mapping[str, str],
    keep: Optional[Sequence[bool]] = None,
) -> float:
    """Mean a year over :func:`true_volatility` of the sum of ``parts`` (returns above cash), over the days ``keep``."""
    x = parts.sum(axis=1)
    x = x if keep is None else x[np.asarray(keep)]
    return float(x.mean() * 252 / true_volatility(parts, clocks, keep))


def one_ruler(held: bk.Basket, clocks: Mapping[str, str]) -> bk.Basket:
    """The same basket with its last step to 10% done by :func:`true_volatility`: one constant on the whole curve."""
    vol = true_volatility(held.sleeves, clocks)
    daily = held.sleeves.sum(axis=1)
    return dataclasses.replace(
        held,
        daily=daily * (TARGET / vol),
        vol_before=vol,
        vol_times=vol / float(daily.std() * bk.YEAR),
    )


def on_one_ruler(files: SimpleNamespace) -> SimpleNamespace:
    """What the page reads: the two baskets as the basket page has them (``tool``), the same two on one ruler (``held``),
    and ``files`` with the sizes and holdings of the latter; ``ratio`` = one ruler's sizes over the basket page's.
    """
    clocks = files.sources["clocks"]
    tool = baskets(files)
    held = {v: one_ruler(h, clocks) for v, h in tool.items()}
    ratio = {v: tool[v].vol_before / held[v].vol_before for v in VERSIONS}
    exposure = files.exposure.copy()
    for v in VERSIONS:
        mine = [c for c in exposure if c.startswith(f"{v}:")]
        exposure[mine] *= ratio[v]
    sizes = files.sizes.copy()
    sizes["size"] *= sizes["version"].map(ratio)
    return SimpleNamespace(
        tool=tool,
        held=held,
        ratio=ratio,
        files=SimpleNamespace(
            daily=files.daily, exposure=exposure, sizes=sizes, sources=files.sources
        ),
    )


def fell_in_month(level: pd.Series) -> pd.Series:
    """By calendar month: 1 if ``level`` ended it below the end of the month before, else 0. A month without a value
    before it is left out."""
    last = level.groupby(level.index.to_period("M")).last()
    before = last.reindex(last.index - 1).to_numpy()
    fell = pd.Series((last.to_numpy() < before).astype(int), index=last.index)
    return fell[~np.isnan(before)]


def sharpe_by_stretches(x: pd.Series, days: int) -> float:
    """The Sharpe ratio read from stretches of ``days`` days, compounded, one after the other: the average over every
    day the first stretch can start on."""
    v = np.log1p(x.to_numpy())
    out = []
    for start in range(days):
        whole = (len(v) - start) // days * days
        q = np.expm1(v[start : start + whole].reshape(-1, days).sum(axis=1))
        out.append(q.mean() / q.std(ddof=1) * math.sqrt(252 / days))
    return float(np.mean(out))


def scale_factor(x: pd.Series) -> float:
    """How many times ``x`` is held to have 10% volatility over its days."""
    return TARGET / float(x.std() * bk.YEAR)


def check_known(table: pd.DataFrame, known: Mapping[str, float] = KNOWN) -> None:
    for what, value in known.items():
        got = float(table.at["saved", what])
        need(
            abs(got - value) <= TOLERANCE,
            f"the basket's {what} is {got:.4f}, the plan says {value}",
        )


def loan(money: pd.Series, mean_a_year: float) -> dict:
    """What money in funds above the capital costs at the bill rate plus the spread of our cost model.

    The curve has 10% volatility on the one ruler, so the Sharpe ratio is the mean a year over 10% (the first handbook's
    method).
    """
    out = hb.leverage_need(money, 1.0, hb.PARAMS["gross_cap"])
    cost = hb.PARAMS["loan_spread"] * out["borrowed_mean"]
    out.update(
        cost_a_year=cost,
        mean_before=mean_a_year,
        mean_after=mean_a_year - cost,
        sharpe_before=mean_a_year / TARGET,
        sharpe_after=(mean_a_year - cost) / TARGET,
    )
    return out


def left_after(months: pd.DataFrame) -> dict:
    """What is left of ``months['y']`` after shares and Treasuries: a plain least-squares fit, plain errors."""
    a = np.column_stack(
        [np.ones(len(months)), months["spy"].to_numpy(), months["ief"].to_numpy()]
    )
    y = months["y"].to_numpy()
    b, *_ = np.linalg.lstsq(a, y, rcond=None)
    e = y - a @ b
    se = np.sqrt(np.diag(np.linalg.inv(a.T @ a)) * (e @ e) / (len(y) - 3))
    return {
        "alpha_a_year": b[0] * 12,
        "alpha_t": b[0] / se[0],
        "beta_spy": b[1],
        "beta_ief": b[2],
        "t_spy": b[1] / se[1],
        "t_ief": b[2] / se[2],
        "r2": 1 - e.var() / y.var(),
        "months": len(y),
    }


def total(x: pd.Series) -> float:
    return float((1 + x).prod() - 1)


def fall_row(f: bk.Fall, days: pd.DatetimeIndex) -> dict:
    inside = days[(days >= f.first) & (days <= f.bottom)]
    return {
        "first": f.first,
        "bottom": f.bottom,
        "back": f.back,
        "sessions": len(inside),
        "depth": f.depth,
        "by_strategy": f.shares.to_dict(),
    }


def days_above(x: pd.Series, level: float) -> dict:
    """How many days ``x`` is above ``level``, the first and the last of them, and whether none between is missing."""
    found = x.index[x > level]
    ends = (found[0], found[-1]) if len(found) else (None, None)
    between = len(x.loc[ends[0] : ends[1]]) if len(found) else 0
    return {
        "level": level,
        "days": len(found),
        "first": ends[0],
        "last": ends[1],
        "in_a_row": len(found) == between > 0,
    }


def held_on(
    day: pd.Timestamp, files: SimpleNamespace, version: str, sizes: pd.DataFrame
) -> dict:
    """What the basket held on ``day``: by group, and each strategy's size and gross."""
    row = files.exposure.loc[day]
    month = day.to_period("M")
    return {
        "day": day,
        **{
            c.split(":", 1)[1]: row[c] for c in row.index if c.startswith(f"{version}:")
        },
        "by_strategy": {
            k: {
                "size": sizes.at[month, k],
                "book_gross": row[f"book:{k}"],
                "gross": sizes.at[month, k] * row[f"book:{k}"],
            }
            for k in VERSIONS[version]
        },
    }


def summary_of_exposure(e: pd.DataFrame) -> dict:
    """``held`` (see :func:`with_the_limits_count`) is the count of size every sentence uses."""
    return {
        "columns": {
            c: {
                "mean": e[c].mean(),
                "median": e[c].median(),
                "most": e[c].max(),
                "least": e[c].min(),
                "last": e[c].iloc[-1],
            }
            for c in e
        },
        "on": {d: e.loc[d].to_dict() for d in EXPOSURE_DAYS},
        "day_of_most": e["held"].idxmax(),
        "above_1.5": (e["held"] > hb.PARAMS["gross_cap"]).mean(),
        "above_1": (e["held"] > 1).mean(),
        "mean_by_year": e["held"].groupby(e.index.year).mean().to_dict(),
        "crowded": days_above(e["held"], CROWDED),
    }


# --- the basket together with 60/40 (plan, section 9) -----------------------------------------------------------------


def half_and_half(
    parts: pd.DataFrame, other: pd.Series, clocks: Mapping[str, str]
) -> tuple:
    """Half the parts of a book and half ``other``, both already at 10%: (its parts at 10%, factor to 10%)."""
    sleeves = 0.5 * parts.assign(other=other)
    factor = TARGET / true_volatility(sleeves, {**clocks, "other": SIXTY_CLOCK})
    return sleeves * factor, factor


def seventh(
    frame: pd.DataFrame, sixty: pd.Series, clocks: Mapping[str, str]
) -> bk.Basket:
    """The basket's own rule with 60/40 above cash as one more strategy, at 10% on the one ruler."""
    seven = frame.assign(sixty=sixty.reindex(frame.index))
    need(not seven["sixty"].isna().any(), "a day without 60/40")
    hours = {**clocks, "sixty": SIXTY_CLOCK}
    return one_ruler(bk.basket(seven, METHOD, hours), hours)


def seventh_money(
    held: bk.Basket, per_unit: pd.DataFrame, days: pd.DatetimeIndex
) -> pd.Series:
    """Money in funds of :func:`seventh`, a day: each size x the money per unit; a unit of 60/40 is all money."""
    sizes = held.path * (TARGET / held.vol_before)
    money = sum(
        monthly_to_days(sizes[k], days)
        * (1.0 if k == "sixty" else per_unit[k].reindex(days).to_numpy())
        for k in sizes.columns
    )
    return pd.Series(money, index=days)


def mix_row(
    parts: pd.DataFrame,
    clocks: Mapping[str, str],
    money: Mapping[str, pd.Series],
    sixty: Mapping[str, object],
    spy_excess: pd.Series,
) -> dict:
    """The numbers of one mix, the sum of ``parts`` (above cash, at 10%). ``sixty``: its curve and its Sharpe after the
    loan."""
    x = parts.sum(axis=1)
    clocks = {**clocks, "other": SIXTY_CLOCK, "sixty": SIXTY_CLOCK}
    spy = page_scale(spy_excess)
    table = bk.numbers(pd.DataFrame({"x": x, "spy": spy}), spy_excess)
    row, mine = table.loc["x"], sharpe_of(parts, clocks)
    fall = bk.deepest_falls(x.to_frame("x"), 1)[0]
    loans = {k: loan(m, float(x.mean() * 252)) for k, m in money.items()}
    months = bk.monthly(pd.DataFrame({"x": x, "sixty": sixty["curve"]}))
    year = x.index.year
    spans = {k: (year >= a) & (year <= b) for k, (a, b) in SPANS.items()}
    spans["without_2020"] = year != 2020
    return {
        "sharpe": mine,
        "a_year": row["cagr"],
        "max_dd": row["max_dd"],
        "fall_first": fall.first,
        "fall_bottom": fall.bottom,
        "fall_back": fall.back,
        "worst_month": row["worst_month"],
        "worst_month_is": row["worst_when"],
        "year_2020": total(x[x.index.year == 2020]),
        "year_2022": total(x[x.index.year == 2022]),
        "spans": {k: sharpe_of(parts, clocks, keep) for k, keep in spans.items()},
        "beta_real": row["beta"],
        "beta_at_10": row["beta"] / table.at["spy", "beta"],
        "sharpe_after_loan": {k: v["sharpe_after"] for k, v in loans.items()},
        "money": {
            k: {c: v[c] for c in ("mean", "borrowed_mean", "cost_a_year")}
            for k, v in loans.items()
        },
        "gap_to_sixty": mine - sixty["sharpe"],
        "gap_to_sixty_after_loan": {
            k: v["sharpe_after"] - sixty["sharpe_after"] for k, v in loans.items()
        },
        "gap_one_error": bk.sharpe_gap_error(x, sixty["curve"]),
        "corr_sixty_monthly": months.corr().at["x", "sixty"],
    }


def with_sixty(
    files: SimpleNamespace,
    held: Mapping[str, bk.Basket],
    plain: Mapping[str, pd.Series],
    curves: pd.DataFrame,
    spy_excess: pd.Series,
) -> dict:
    """Section 9: two ways of putting 60/40 beside the basket, both versions; 60/40 alone; the old base book."""
    daily, exp, clocks = files.daily, files.exposure, files.sources["clocks"]
    days = curves.index
    k = scale_factor(plain["sixty"].loc[days])
    money_60 = pd.Series(k, index=days)
    money_spy = scale_factor(plain["spy"].loc[days])
    mean_60 = float(curves["sixty"].mean() * 252)
    alone_loan = loan(money_60, mean_60)
    alone = {
        "curve": curves["sixty"],
        "sharpe": mean_60 / TARGET,
        "sharpe_after": alone_loan["sharpe_after"],
    }
    out = {
        "mixes_after": MIXES_AFTER,
        "sixty": mix_row(
            curves[["sixty"]],
            clocks,
            {"without_shy": money_60, "with_shy": money_60},
            alone,
            spy_excess,
        ),
        "versions": {},
    }
    for v, keys in VERSIONS.items():
        mix, factor = half_and_half(bk.parts(held[v]), curves["sixty"], clocks)
        money = {
            label: 0.5 * factor * (exp[f"{v}:money_{label}_shy"].loc[days] + money_60)
            for label in ("without", "with")
        }
        half = mix_row(
            mix,
            clocks,
            {"without_shy": money["without"], "with_shy": money["with"]},
            alone,
            spy_excess,
        )
        mix, factor = half_and_half(bk.parts(held[v]), curves["spy"], clocks)
        half_spy = mix_row(
            mix,
            clocks,
            {
                f"{label}_shy": 0.5
                * factor
                * (exp[f"{v}:money_{label}_shy"].loc[days] + money_spy)
                for label in ("without", "with")
            },
            alone,
            spy_excess,
        )
        h = seventh(daily[keys], daily["r_m001"] - daily["cash"], clocks)
        need(h.daily.index.equals(days), "the seventh way has other days")
        risky = exp[[f"money:{n}" for n in keys]].set_axis(keys, axis=1)
        shy = exp[[f"shy:{n}" for n in keys]].set_axis(keys, axis=1)
        row = mix_row(
            bk.parts(h),
            clocks,
            {
                "without_shy": seventh_money(h, risky, days),
                "with_shy": seventh_money(h, risky + shy, days),
            },
            alone,
            spy_excess,
        )
        sizes = h.path["sixty"] * (TARGET / h.vol_before)
        row["sixty_size_mean"] = sizes.mean()
        row["sixty_size_median"] = sizes.median()
        out["versions"][v] = {
            "half": half,
            "seventh": row,
            "half_with_spy": half_spy,
        }

    old = page_scale(plain["m010"].loc[days])
    hours = {**clocks, "old": SIXTY_CLOCK, "other": SIXTY_CLOCK}
    mix, factor = half_and_half(old.to_frame("old"), curves["sixty"], hours)
    money_old = exp["money:M-010"].loc[days] * scale_factor(plain["m010"].loc[days])
    money = 0.5 * factor * (money_old + money_60)
    out["old_base_book"] = {
        "sharpe": sharpe_of(mix, hours),
        "sharpe_after_loan": loan(money, float(mix.sum(axis=1).mean() * 252))[
            "sharpe_after"
        ],
    }
    return out


def series(files: SimpleNamespace) -> SimpleNamespace:
    """The daily series the page draws: the four curves at 10%, each basket's parts and what it held."""
    ruled = on_one_ruler(files)
    held, files = ruled.held, ruled.files
    days = held["saved"].daily.index
    window = files.daily.loc[days]
    others = {
        "sixty": page_scale(window["r_m001"] - window["cash"]),
        "spy": page_scale(window["spy_tr"] - window["cash"]),
    }
    return SimpleNamespace(
        cash=window["cash"],
        curves=pd.DataFrame(
            {"saved": held["saved"].daily, "buy_only": held["buy_only"].daily, **others}
        ),
        parts={v: bk.parts(h) for v, h in held.items()},
        exposure={
            v: files.exposure[[c for c in files.exposure if c.startswith(f"{v}:")]]
            .loc[days]
            .rename(columns=lambda c: c.split(":", 1)[1])
            for v in VERSIONS
        },
    )


def first_css() -> str:
    """The first handbook page's style sheet: the two pages look the same."""
    path = HERE.parents[1] / "base_book_v1" / "handbook" / "handbook_page.py"
    return _load("base_book_handbook_page", path).CSS


def build_page(numbers: dict, files: SimpleNamespace, here: Path = HERE) -> str:
    module = _load("basket_handbook_page", HERE / "basket_handbook_page.py")
    record = here / "second_reader.yaml"
    said = record.read_text(encoding="utf-8") if record.is_file() else None
    return module.page(numbers, series(files), SimpleNamespace(**globals()), said)


def page_file(numbers: dict, here: Path = HERE) -> Path:
    return here / f"{numbers['made_on']}_存的篮子说明书_复核.html"


def page_step(here: Path = HERE) -> None:
    numbers = json.loads((here / NUMBERS).read_text(encoding="utf-8"))
    out = page_file(numbers, here)
    out.write_text(build_page(numbers, read_files(here), here), encoding="utf-8")
    print(f"wrote {out}")


def compute(files: SimpleNamespace, made_on: str) -> dict:
    """Every number of sections 1 to 12, from the four files."""
    ruled = on_one_ruler(files)
    tool, held, files = ruled.tool, ruled.held, ruled.files
    daily, sources = files.daily, files.sources
    days = held["saved"].daily.index
    need(days[-1] <= END and daily.index[-1] <= END, "a day after the end")
    clocks = sources["clocks"]
    vt = {v: h.vol_times for v, h in held.items()}
    window = daily.loc[days]
    cash = window["cash"]
    ief_all = (daily["r_m001"] - 0.6 * daily["spy_tr"]) / 0.4
    ief = ief_all.loc[days]
    spy_excess = window["spy_tr"] - cash
    plain = {
        "sixty": window["r_m001"] - cash,
        "spy": spy_excess,
        "m010": window["replay"] - window["rf"],
    }
    others = {k: page_scale(x) for k, x in plain.items()}
    curves = pd.DataFrame(
        {"saved": held["saved"].daily, "buy_only": held["buy_only"].daily, **others}
    )
    table = bk.numbers(curves, spy_excess, vt)
    drawn = curves.assign(**{v: h.daily for v, h in tool.items()})
    as_the_basket_page = bk.numbers(
        drawn, spy_excess, {v: h.vol_times for v, h in tool.items()}
    )
    check_known(as_the_basket_page)
    months = bk.monthly(curves)
    parts = {v: bk.parts(h) for v, h in held.items()}
    sizes = {v: sizes_of(files.sizes, v) for v in VERSIONS}
    exp = {
        v: pd.DataFrame(
            {
                c.split(":", 1)[1]: files.exposure[c].loc[days]
                for c in files.exposure
                if c.startswith(f"{v}:")
            }
        )
        for v in VERSIONS
    }
    mean_a_year = {k: float(curves[k].mean() * 252) for k in curves}

    # --- 11 (needed by 1)
    loans = {
        v: {
            label: loan(exp[v][column], mean_a_year[v])
            for label, column in (
                ("without_shy", "money_without_shy"),
                ("with_shy", "money_with_shy"),
                ("netted", "money_netted"),
            )
        }
        for v in VERSIONS
    }
    for v in VERSIONS:
        loans[v]["shorts"] = {
            "mean": exp[v]["shorts_netted"].mean(),
            "most": exp[v]["shorts_netted"].max(),
        }

    # --- 1
    first_table = {}
    for k in curves:
        row = table.loc[k]
        first_table[k] = {
            "sharpe": row["sharpe"],
            "a_year": row["cagr"],
            "mean_a_year": mean_a_year[k],
            "total": row["total"],
            "max_dd": row["max_dd"],
            "worst_month": row["worst_month"],
            "worst_month_is": row["worst_when"],
            "beta_real": row["beta"],
            "beta_at_10": row["beta"] / table.at["spy", "beta"],
            "corr_spy_monthly": months.corr().at[k, "spy"],
            "corr_sixty_monthly": months.corr().at[k, "sixty"],
        }
    s1 = {
        "table": first_table,
        # what the basket page shows, on its own ruler; ``swings`` = the volatility those curves have on the one ruler
        "basket_page": {
            "table": {
                k: {
                    what: as_the_basket_page.at[k, what]
                    for what in ("sharpe", "max_dd", "worst_month", "beta")
                }
                for k in ("saved", "buy_only", "sixty", "spy")
            },
            "whole_shares_sharpe": sources["whole_shares_sharpe"],
            "paper_sharpe": sources["paper_sharpe"],
            "swings": {
                v: TARGET * held[v].vol_before / tool[v].vol_before for v in VERSIONS
            },
            "sizes_times": ruled.ratio,
        },
        "whole_shares_sharpe": sources["whole_shares_one_ruler"],
        "sharpe_after_loan": {
            v: {k: loans[v][k]["sharpe_after"] for k in ("with_shy", "without_shy")}
            for v in VERSIONS
        },
        "old_page_when_kept": OLD_PAGE,
        "old_base_book": {
            "held_at_one_multiple": table.at["m010", "sharpe"],
            "resized_each_month_as_the_pool_line": sources["pool_line_sharpe"],
        },
        "vol_times": vt,
    }

    # --- 2
    years = bk.yearly(curves)
    s2 = {
        "years": {int(y): row.to_dict() for y, row in years.iterrows()},
        "count": len(years),
        "ahead": {
            v: {o: int((years[v] > years[o]).sum()) for o in ("sixty", "spy")}
            for v in VERSIONS
        },
    }

    # --- 3
    books = {k: files.exposure[f"book:{k}"] for k in FORMS}
    s3 = {"strategies": {}, "exposure": {}}
    for v, keys in VERSIONS.items():
        # what each strategy holds in the basket, times the capital: its size x its own book
        in_basket = {
            k: books[k].loc[days] * monthly_to_days(sizes[v][k], days) for k in keys
        }
        s3["strategies"][v] = {
            k: {
                "share_of_days_holding": (books[k].loc[days] > 1e-9).mean(),
                "gross_mean": in_basket[k].mean(),
                f"gross_on_{FALL_DAY}": in_basket[k].loc[FALL_DAY],
                "size_mean": sizes[v][k].mean(),
                "size_median": sizes[v][k].median(),
                "size_most": sizes[v][k].max(),
                "size_least": sizes[v][k].min(),
                "size_in_2018-02": sizes[v].at[pd.Period("2018-02", "M"), k],
                "size_last": sizes[v][k].iloc[-1],
            }
            for k in keys
        }
        s3["exposure"][v] = summary_of_exposure(exp[v])
    s3["gross_limit"] = hb.PARAMS["gross_cap"]

    # --- 4
    s4 = {
        v: {
            "corr_monthly_of_parts": bk.monthly(parts[v]).corr().to_dict(),
            "corr_monthly_alone": bk.monthly(
                pd.DataFrame(
                    {
                        k: bk.basket(daily[[k]], bk.DEFAULT, clocks).daily
                        for k in VERSIONS[v]
                    }
                )
            )
            .corr()
            .to_dict(),
        }
        for v in VERSIONS
    }

    # --- 5
    s5 = {}
    for v, keys in VERSIONS.items():
        by_year = parts[v].groupby(parts[v].index.year).sum()
        alone = pd.DataFrame(
            {k: bk.basket(daily[[k]], bk.DEFAULT, clocks).daily for k in keys}
        )
        alone = bk.numbers(alone, spy_excess)
        s5[v] = {
            "by_year": {int(y): row.to_dict() for y, row in by_year.iterrows()},
            "months_of_2020": {
                str(month): row.to_dict()
                for month, row in parts[v]
                .loc["2020"]
                .groupby(parts[v].loc["2020"].index.to_period("M"))
                .sum()
                .iterrows()
            },
            "strategies": {
                k: {
                    "part_a_year": parts[v][k].mean() * 252,
                    "worst_year": int(by_year[k].idxmin()),
                    "worst_year_part": by_year[k].min(),
                    "alone_sharpe": alone.at[k, "sharpe"],
                    "alone_max_dd": alone.at[k, "max_dd"],
                }
                for k in keys
            },
        }

    # --- 6
    found = {v: bk.deepest_falls(parts[v], 3) for v in VERSIONS}
    s6 = {"falls": {}, "day_by_day": {}}
    for v in VERSIONS:
        rows = []
        for f in found[v]:
            inside = days[(days >= f.first) & (days <= f.bottom)]
            before = days[days.get_loc(f.first) - 1]
            rows.append(
                {
                    **fall_row(f, days),
                    "over_the_same_days": {
                        k: total(curves[k].loc[inside]) for k in curves
                    },
                    # the fund's own total return, at its own volatility and with the bill rate in it
                    "ief_itself": total(ief.loc[inside]),
                    "held_the_day_before": held_on(before, files, v, sizes[v]),
                }
            )
        s6["falls"][v] = rows
    for v in VERSIONS:
        s6["day_by_day"][v] = {}
        for f in found[v]:
            a, b = days.get_loc(f.first), days.get_loc(f.bottom)
            around = days[max(a - 5, 0) : b + 6]
            course = pd.concat([parts[v].loc[around], curves.loc[around]], axis=1)
            by = "day"
            if b - a > LONG_FALL:  # a fall of months is shown a month at a time
                course, by = bk.monthly(course), "month"
            s6["day_by_day"][v][f"{f.first:%Y-%m-%d}"] = {
                "by": by,
                "rows": {str(i)[:10]: row.to_dict() for i, row in course.iterrows()},
            }
    frame = daily[FORMS]
    month_of = frame.index.to_period("M")
    looked = {}
    for text in ("2018-02", "2020-03"):
        month = pd.Period(text, "M")
        past = frame[(month_of < month) & (month_of >= month - bk.WINDOW)]
        now = frame[month_of == month]
        looked[text] = {
            "volatility_past_36_months": (past.std() * bk.YEAR).to_dict(),
            "share_of_past_days_with_a_return": (past != 0).mean().to_dict(),
            "volatility_in_the_month": (now.std() * bk.YEAR).to_dict(),
        }
    s6["the_month"] = looked
    s6["march_2020"] = {
        v: {
            day: {c: exp[v].at[pd.Timestamp(day), c] for c in ("treasuries", "shy")}
            for day in ("2020-03-12", "2020-03-13")
        }
        for v in VERSIONS
    }
    k = "IDEA-016.long"
    s6["sizing_of_016"] = {
        str(month): {
            "size_saved": sizes["saved"].at[month, k],
            "size_buy_only": sizes["buy_only"].at[month, k],
            "share_of_past_36_months_with_a_return": (
                frame[k][(month_of < month) & (month_of >= month - bk.WINDOW)] != 0
            ).mean(),
        }
        for month in sizes["saved"].index
    }

    # --- 7
    level_spy = (1 + daily["spy_tr"]).cumprod()
    level_ief = (1 + ief_all).cumprod()
    joint = bt.months_all_down([level_spy, level_ief], days)
    joint = [s[0].to_period("M") for s in joint]
    dollar = window["dollar_fell"].groupby(days.to_period("M")).last()
    market_months = bk.monthly(spy_excess.to_frame("m"))["m"]
    sets = {
        "spy_ten_worst": list(market_months.nsmallest(10).index),
        "shares_and_treasuries_fell": joint,
        "shares_treasuries_and_dollar_fell": [m for m in joint if dollar[m] == 1],
    }
    s7 = {}
    for name, chosen in sets.items():
        rows = months.loc[chosen]
        s7[name] = {
            "months": len(rows),
            "list": {str(m): row.to_dict() for m, row in rows.iterrows()},
            "mean": rows.mean().to_dict(),
            "total": rows.sum().to_dict(),
            "lost": (rows < 0).sum().to_dict(),
        }

    worst = months[
        "saved"
    ].idxmin()  # the basket's own worst month, and the others in it
    s7["own_worst_month"] = {"month": str(worst), **months.loc[worst].to_dict()}

    # --- 8
    from alpha_research.backtests.stats.spanning import newey_west_lags

    lags = newey_west_lags(len(days))
    band = {}
    for k in curves:
        line = hb.red_line(curves[k], lags, z=bk.Z95)
        times = vt.get(k, 1.0)
        # the range of the mean a year over the volatility it has: a range of the Sharpe ratio
        vol = float(curves[k].std() * bk.YEAR) * times
        band[k] = {
            "sharpe": line["mean"] / vol,
            "one_error": line["se"] / vol,
            "low_95": line["low"] / vol,
            "high_95": line["high"] / vol,
            "t": line["t"],
        }

    hours = {**clocks, **dict.fromkeys(others, SIXTY_CLOCK)}
    pieces = {**parts, **{k: curves[[k]] for k in others}}

    def sharpes(keep: Optional[np.ndarray] = None) -> dict:
        return {k: sharpe_of(pieces[k], hours, keep) for k in curves}

    year = days.year
    without_each = {}
    for v, keys in VERSIONS.items():
        without_each[v] = {}
        for name, other in bk.without(daily[keys], METHOD, clocks).items():
            need(not isinstance(other, bk.BasketError), f"without {name}: {other}")
            need(other.daily.index.equals(days), f"without {name}: other days")
            other = one_ruler(other, clocks)
            row = bk.numbers(
                other.daily.to_frame("x"), spy_excess, {"x": other.vol_times}
            ).loc["x"]
            deepest = bk.deepest_falls(bk.parts(other), 1)[0]
            first_fall, month = found[v][0], pd.Period(deepest.first, "M")
            without_each[v][name] = {
                "sharpe": row["sharpe"],
                "max_dd": row["max_dd"],
                "max_dd_first": deepest.first,
                "max_dd_bottom": deepest.bottom,
                "over_the_days_of_the_first_fall": total(
                    other.daily.loc[first_fall.first : first_fall.bottom]
                ),
                "gap_one_error": bk.sharpe_gap_error(held[v].daily, other.daily),
                "vol_times": other.vol_times,
                # the sizes of the others in the month of that fall, added up: with this strategy and without it
                "the_others_with_it": float(
                    sizes[v].loc[month, other.path.columns].sum()
                ),
                "the_others_without_it": float(
                    other.path.loc[month].sum() * TARGET / other.vol_before
                ),
            }
    two = bk.monthly(pd.DataFrame({"spy": window["spy_tr"] - cash, "ief": ief - cash}))
    left = {v: left_after(two.assign(y=months[v])) for v in VERSIONS}
    s8 = {
        "band": band,
        "one_over_root_years": 1 / math.sqrt(len(days) / 252),
        "gap_one_error": {
            v: {
                o: bk.sharpe_gap_error(held[v].daily, curves[o])
                for o in curves
                if o != v
            }
            for v in VERSIONS
        },
        "all_years": sharpes(),
        "spans": {k: sharpes((year >= a) & (year <= b)) for k, (a, b) in SPANS.items()},
        "without_years": {
            "_".join(map(str, out_)): sharpes(~year.isin(out_))
            for out_ in ([2020], [2017], [2017, 2020])
        },
        # the same four books read from longer stretches: 5, 10 and 21 days, and calendar months
        "by_stretch": {
            **{
                f"{n}_days": {k: sharpe_by_stretches(curves[k], n) for k in curves}
                for n in STRETCHES
            },
            "months": {
                k: float(months[k].mean() / months[k].std() * math.sqrt(12))
                for k in curves
            },
        },
        "without_each": without_each,
        "after_shares_and_treasuries": left,
        "mixes_looked_at": MIXES_LOOKED_AT,
    }

    # --- 9
    s9 = with_sixty(files, held, plain, curves, spy_excess)

    # --- 10
    s10 = {
        "cannot_be_held": [
            k for k, s in sources["strategies"].items() if not s["can_be_held"]
        ],
        "shorts": {v: loans[v]["shorts"] for v in VERSIONS},
    }

    return clean(
        {
            "made_on": made_on,
            "window": {
                "first": days[0],
                "last": days[-1],
                "days": len(days),
                "months": len(months),
                "sizes_read_from": daily.index[0],
            },
            "s1_summary": s1,
            "s2_by_year": s2,
            "s3_holdings": s3,
            "s4_six": s4,
            "s5_each_year": s5,
            "s6_falls": s6,
            "s7_bad_times": s7,
            "s8_how_sure": s8,
            "s9_with_sixty": s9,
            "s10_what_is_missing": s10,
            "s11_loan": {
                "spread": hb.PARAMS["loan_spread"],
                "limit": hb.PARAMS["gross_cap"],
                **loans,
            },
            "s12_sources": sources,
        }
    )


def page_scale(x: pd.Series) -> pd.Series:
    """A rival at 10% volatility over the window, as the basket page draws it."""
    from knowledge.shared.book_chart import to_volatility

    return to_volatility(x.to_frame("x"), TARGET)[0]["x"]


def clean(x):
    """Plain JSON values: dates as text, numpy numbers as numbers, no number as null."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, pd.Timestamp):
        return f"{x:%Y-%m-%d}"
    if isinstance(x, pd.Period):
        return str(x)
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return float(x) if math.isfinite(x) else None
    return x


def numbers_text(found: dict) -> str:
    return json.dumps(found, indent=1, ensure_ascii=False, allow_nan=False) + "\n"


def numbers(here: Path = HERE, made_on: Optional[str] = None) -> str:
    text = numbers_text(
        compute(read_files(here), made_on or dt.date.today().isoformat())
    )
    (here / NUMBERS).write_text(text, encoding="utf-8")
    return text


def main(argv: Optional[Sequence[str]] = None) -> int:
    step: List[str] = list(sys.argv[1:] if argv is None else argv)
    if step == ["data"]:
        data()
        return 0
    if step == ["numbers"]:
        numbers()
        print(f"wrote {NUMBERS}")
        return 0
    if step == ["page"]:
        page_step()
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
