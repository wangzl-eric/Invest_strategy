"""G233: the cards that nearly passed, looked at again. Recorded runs only.

Reads the saved daily returns, weights and evaluation files of recorded screens and
condition tests, and sets each book beside its plain alternative at the same
volatility. No screen, no spec, no counted look: nothing is chosen or re-fitted.

Run from the repo root: python knowledge/studies/2026-12-22_near-miss-review/near_miss.py
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

from core.paths import shared_root

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ROOT = Path(shared_root())
RUNS = ROOT / "data/signal_runs"
LAKE = ROOT / "data_lake/clean"
G248 = REPO / "knowledge/studies/2026-12-22_exploration_selloff-end/data/results.json"
G250 = (
    REPO / "knowledge/studies/2026-12-22_exploration_change-not-level/data/results.json"
)

PERIODS = [
    ("to_2007", "到 2007-09", None, "2007-09-30"),
    ("gfc", "2007-10 到 2009-03", "2007-10-01", "2009-03-31"),
    ("p2009", "2009-04 到 2012", "2009-04-01", "2012-12-31"),
    ("p2013", "2013 到 2019", "2013-01-01", "2019-12-31"),
    ("p2020", "2020 到 2021", "2020-01-01", "2021-12-31"),
    ("p2022", "2022 到末尾", "2022-01-01", None),
]

# run folder -> (card, kind, short Chinese name, group)
# group: named = in the lead's list; t = added by the t > 1.3 rule; p = added only by raw one-sided p < 0.25
CARDS = {
    "cond_trend_gate_6040_equity_leg": (
        "IDEA-086",
        "condition",
        "60/40 里股票按趋势增减",
        "named",
    ),
    "tsmom_12_1_track_a": ("IDEA-037", "signal", "12 个月趋势", "named"),
    "ewmac_multi_track_a": ("IDEA-037", "signal", "均线差趋势", "named"),
    "breakout_multi_track_a": ("IDEA-037", "signal", "突破趋势", "named"),
    "reserve_drain_idea016": ("IDEA-016", "signal", "准备金收缩", "named"),
    "auction_cycle_ts_idea074_rs3": ("IDEA-074", "signal", "国债拍卖周期", "named"),
    "rebalance_flow_6040_idea006": ("IDEA-006", "signal", "月末再平衡资金流", "named"),
    "cond_sbcorr_gate_6040_bond_leg": ("IDEA-001", "condition", "股债正相关时撤掉债券", "t"),
    "vol_spike_idea052": ("IDEA-052", "signal", "波动跳升后的反弹", "p"),
    "seasonality_xs_idea056": ("IDEA-056", "signal", "同一时段的季节性", "p"),
    "oil_shock_idea054": ("IDEA-054", "signal", "油价冲击传到股市慢", "p"),
}
T_LINE, P_LINE = 1.3, 0.25
#: A recorded fail far from the line, so not on the list, that still ends ahead of its plain alternative.
AHEAD = "cond_vix_term_gate_equity_rp"
#: Runs on CME settles: no new number of theirs is written down until the licence terms are on file.
CME = ("commodity_carry_xs_idea053", "policy_path_zq_idea050")


def stages(run: str) -> Path:
    found = sorted(glob.glob(str(RUNS / run / "*" / "stages")))
    assert len(found) == 1, f"{run}: {len(found)} recorded runs"
    return Path(found[0])


def evaluation(run: str) -> dict:
    folder = stages(run).parent
    name = (
        "condition_eval.json"
        if (folder / "condition_eval.json").exists()
        else "signal_eval.json"
    )
    return json.loads((folder / name).read_text())


def every_run() -> list[dict]:
    """Every recorded run's verdict, t and one-sided p, from its own saved file."""
    out = []
    for folder in sorted(RUNS.iterdir()):
        if folder.name.startswith("_") or not folder.is_dir():
            continue
        j = evaluation(folder.name)
        p = j.get("primary") or {}
        out.append(
            {
                "run": folder.name,
                "cards": j.get("idea_ids") or [],
                "verdict": j.get("verdict"),
                "t": p.get("tstat", p.get("t")),
                "p_one_sided": p.get("p_one_sided", p.get("p_value", p.get("p"))),
            }
        )
    return out


def bill_rate(run_stages: Path, days: pd.DatetimeIndex) -> pd.Series:
    """Cash return per session from the run's own saved bill rate, the one its recorded test used."""
    f = pd.read_parquet(run_stages / "01_data/fred.value.parquet")["DTB3"].dropna()
    f.index = pd.to_datetime(f.index)
    return (f / 100 / 252).reindex(days, method="ffill").fillna(0.0)


def spy_index() -> pd.Series:
    f = pd.read_parquet(LAKE / "yfinance/bars/etf_us/1d/symbol=SPY/part-000.parquet")
    return (
        f.set_index(pd.to_datetime(f["session_date"]))["tr_index"]
        .astype(float)
        .sort_index()
    )


def recorded(run: str, kind: str):
    """(book total return, plain alternative total return, daily cash return), after recorded costs."""
    s = stages(run)
    if kind == "condition":
        book = pd.read_parquet(s / "05_portfolio/returns_gated.parquet")[
            "value"
        ].astype(float)
        alt = pd.read_parquet(s / "05_portfolio/returns_ungated.parquet")[
            "value"
        ].astype(float)
        book.index = alt.index = pd.to_datetime(book.index)
        return book, alt, bill_rate(s, book.index)
    # a screen's saved returns are in excess of cash: add the run's own cash rate back
    book = pd.read_parquet(s / "05_portfolio/portfolio_signal.parquet")["net"].astype(
        float
    )
    alt = pd.read_parquet(s / "05_portfolio/baseline_portfolio_equal_weight.parquet")[
        "net"
    ].astype(float)
    rf = (
        pd.read_parquet(s / "04_eval/risk_free_daily.parquet")
        .iloc[:, 0]
        .reindex(book.index)
        .fillna(0.0)
    )
    started = book.ne(0).idxmax()
    book, alt, rf = book[started:], alt[started:], rf[started:]
    return book + rf, alt + rf, rf


def same_vol(book: pd.Series, alt: pd.Series, rf: pd.Series):
    """The alternative scaled to the book's volatility, the rest in cash (or borrowed at the cash rate).

    A cross-sectional long-short run records a flat equal weight (its weights sum to nothing), so
    its plain alternative is cash alone: k is 0.
    """
    k = (
        0.0
        if (alt - rf).std() < 0.01 * (book - rf).std()
        else float(book.std() / alt.std())
    )
    return k, k * alt + (1 - k) * rf


def stats(x: pd.Series, rf: pd.Series, spy: pd.Series) -> dict:
    rf = rf.reindex(x.index).fillna(0.0)
    curve = (1 + x).cumprod()
    years = len(x) / 252
    cagr = float(curve.iloc[-1] ** (1 / years) - 1)
    maxdd = float((curve / curve.cummax().clip(lower=1.0) - 1).min())
    flat = x.sub(rf).std() < 1e-6  # cash alone: no Sharpe, no Calmar
    months = (1 + x).groupby(x.index.to_period("M")).prod() - 1
    tail = months.nsmallest(max(1, int(round(0.05 * len(months)))))
    pair = pd.concat(
        [x - rf, spy.pct_change().reindex(x.index) - rf], axis=1, keys=["x", "spy"]
    ).dropna()
    return {
        "cagr": 100 * cagr,
        "vol": 100 * float(x.std()) * 252**0.5,
        "sharpe": None if flat else float((x - rf).mean() / x.std() * 252**0.5),
        "maxdd": 100 * maxdd,
        "calmar": None if flat else cagr / abs(maxdd),
        "worst5": 100 * float(tail.mean()),
        "beta": float(pair["x"].cov(pair["spy"]) / pair["spy"].var()),
    }


def advantage(book: pd.Series, matched: pd.Series) -> pd.Series:
    """Daily advantage in log points (1 point = 0.01 of log wealth): adds up over any period."""
    return 100 * (np.log1p(book) - np.log1p(matched))


def by_period(adv: pd.Series) -> list[dict]:
    out = []
    for key, label, start, end in PERIODS:
        part = adv.loc[start:end]
        if len(part):
            out.append(
                {
                    "key": key,
                    "label": label,
                    "adv": float(part.sum()),
                    "years": len(part) / 252,
                    "from": str(part.index[0].date()),
                    "to": str(part.index[-1].date()),
                }
            )
    return out


def one(run: str, spy: pd.Series, split: dict) -> dict:
    card, kind, name, group = CARDS[run]
    book, alt, rf = recorded(run, kind)
    k, matched = same_vol(book, alt, rf)
    adv = advantage(book, matched)
    periods = by_period(adv)
    best = max(periods, key=lambda p: p["adv"])
    years = adv.groupby(adv.index.year).sum()
    ev = evaluation(run)
    p = ev.get("primary") or {}
    half = split.get(run)
    return {
        "run": run,
        "card": card,
        "kind": kind,
        "name": name,
        "group": group,
        "start": str(book.index[0].date()),
        "end": str(book.index[-1].date()),
        "years": len(book) / 252,
        "k": k,
        "verdict": ev.get("verdict"),
        "t": p.get("tstat", p.get("t")),
        "p_one_sided": p.get("p_one_sided", p.get("p_value", p.get("p"))),
        "book": stats(book, rf, spy),
        "alt": stats(matched, rf, spy),
        "adv": float(adv.sum()),
        "adv_a_year": float(adv.sum()) / (len(adv) / 252),
        "periods": periods,
        "best_period": best["label"],
        "best_adv": best["adv"],
        "without_best": float(adv.sum()) - best["adv"],
        "since_2009_04": {
            "book": stats(book["2009-04-01":], rf, spy),
            "alt": stats(matched["2009-04-01":], rf, spy),
            "adv": float(adv["2009-04-01":].sum()),
        },
        "by_year": {str(y): float(v) for y, v in years.items()},
        "years_up": int((years > 0).sum()),
        "n_years": int(len(years)),
        # G250's split of the same recorded book (gross, % a year): fixed position against changes
        "g250": None
        if half is None
        else {k_: half[k_] for k_ in ("total_pct", "fixed_pct", "change_pct")},
    }


def gate_detail(spy: pd.Series) -> dict:
    """IDEA-086 only: what the gate did in each SPY fall, and the fixed against the timed part."""
    run = "cond_trend_gate_6040_equity_leg"
    s = stages(run)
    book, alt, rf = recorded(run, "condition")
    k, matched = same_vol(book, alt, rf)
    gate = pd.read_parquet(s / "02_features/gate.parquet")["SPY"].astype(float)
    gate.index = pd.to_datetime(gate.index)
    gate = gate.reindex(book.index).ffill()
    mean_gate = float(gate.mean())
    spy = spy[: book.index[-1]]

    falls = []
    for f in json.loads(G248.read_text())["falls"]:
        high, low = pd.Timestamp(f["high"]), pd.Timestamp(f["low"])
        if high < book.index[0]:
            continue
        inside = (book.index > high) & (book.index <= low)
        after = gate[low:]
        back = after[after >= mean_gate]
        day = back.index[0] if len(back) else None
        down = advantage(book[inside], matched[inside])
        rise = None
        if day is not None:
            up = (book.index > low) & (book.index <= day)
            rise = float(advantage(book[up], matched[up]).sum())
        falls.append(
            {
                "high": f["high"],
                "low": f["low"],
                "depth": 100 * f["depth"],
                "sessions_down": int(inside.sum()),
                "book": 100 * float((1 + book[inside]).prod() - 1),
                "alt": 100 * float((1 + matched[inside]).prod() - 1),
                "raw": 100 * float((1 + alt[inside]).prod() - 1),
                "adv_down": float(down.sum()),
                "adv_back": rise,
                "gate_at_high": float(gate[:high].iloc[-1])
                if len(gate[:high])
                else None,
                "gate_at_low": float(gate[:low].iloc[-1]),
                "back_on": None if day is None else str(day.date()),
                "sessions_to_back": None
                if day is None
                else int(((spy.index > low) & (spy.index <= day)).sum()),
                "won_back": None
                if day is None
                else 100
                * float(
                    (spy[:day].iloc[-1] - spy[:low].iloc[-1])
                    / (spy[:high].iloc[-1] - spy[:low].iloc[-1])
                ),
            }
        )

    # the fixed part: a book holding the gate's average weights all the time, at the same volatility too
    px = pd.read_parquet(s / "01_data/etf_bars.tr_index.parquet")
    px.index = pd.to_datetime(px.index)
    rets = px[["SPY", "IEF"]].pct_change().reindex(book.index).fillna(0.0)
    w = pd.read_parquet(s / "03_scores/weights_gated.parquet")
    w.index = pd.to_datetime(w.index)
    w = w[["SPY", "IEF"]].reindex(book.index).ffill().fillna(0.0)
    mean_w = w.mean()
    unscaled = (rets * mean_w).sum(axis=1) + (1 - float(mean_w.sum())) * rf
    k_static, static = same_vol(book, unscaled, rf)
    fixed = advantage(static, matched)
    timed = advantage(book, static)

    whole = advantage(book, matched)
    down = sum(f["adv_down"] for f in falls)
    back = sum(f["adv_back"] for f in falls)
    running = whole.cumsum()
    return {
        "down_total": down,
        "back_total": back,
        "rest_total": float(whole.sum()) - down - back,
        "n_falls": len(falls),
        "premium_a_year": -float(
            whole.drop(whole["2007-10-01":"2009-03-31"].index).sum()
        )
        / (len(whole.drop(whole["2007-10-01":"2009-03-31"].index)) / 252),
        "years_above_5": [
            str(y) for y, v in whole.groupby(whole.index.year).sum().items() if v > 5
        ],
        "n_down_up": sum(f["adv_down"] > 0 for f in falls),
        "n_back_down": sum(f["adv_back"] < 0 for f in falls),
        "cum_peak": float(running.max()),
        "cum_peak_date": str(running.idxmax().date()),
        "share_days_ahead": 100 * float((running > 0).mean()),
        "mean_gate": mean_gate,
        "share_gate_below_half": float((gate < 0.5).mean()),
        "static_k": k_static,
        "static": stats(static, rf, spy),
        # what the home page's cover drew until 2026-12-22: the idle money earned nothing
        "cover_lead_drawn": float(advantage(book, k * alt).sum()),
        "cover_growth_drawn": float((1 + k * alt).prod()),
        "growth_book": float((1 + book).prod()),
        "growth_matched": float((1 + matched).prod()),
        "idle_share": 100 * (1 - k),
        "mean_weight_spy": float(mean_w["SPY"]),
        "matched_weight_spy": 0.6 * k,
        "matched_weight_ief": 0.4 * k,
        "mean_weight_ief": float(mean_w["IEF"]),
        "fixed_total": float(fixed.sum()),
        "timed_total": float(timed.sum()),
        "fixed_periods": by_period(fixed),
        "timed_periods": by_period(timed),
        "falls": falls,
    }


def outside_the_list(runs: list[dict], spy: pd.Series) -> dict:
    """The other recorded fails on the same yardstick; the one that ends ahead, split by the months it was in cash.

    A condition test multiplies the gate into the weights on the rebalance rows only (``signals/condition.py``), here
    the month-ends, so the book is out from one month-end to the next whatever the alarm does in between.
    """
    lead = {}
    for r in runs:
        run = r["run"]
        if r["verdict"] == "PASS" or run in CARDS or run in CME:
            continue
        book, alt, rf = recorded(
            run, "condition" if run.startswith("cond_") else "signal"
        )
        lead[run] = float(advantage(book, same_vol(book, alt, rf)[1]).sum())
    ranked = sorted(lead, key=lead.get, reverse=True)
    assert ranked[0] == AHEAD, lead
    s = stages(AHEAD)
    book, alt, rf = recorded(AHEAD, "condition")
    k, matched = same_vol(book, alt, rf)
    adv = advantage(book, matched)
    risky = {}
    for name in ("gated", "ungated"):
        w = pd.read_parquet(s / f"03_scores/weights_{name}.parquet")
        w.index = pd.to_datetime(w.index)
        risky[name] = w.drop(columns=["SGOV", "BIL"]).sum(axis=1)
    rows = risky["ungated"].index[risky["ungated"] > 1e-9]
    rows = rows[rows >= book.index[0] - pd.Timedelta(days=5)]
    ends = list(rows[1:]) + [book.index[-1]]
    out = {
        str(book.index[book.index > day][0].to_period("M")): float(
            adv[(adv.index > day) & (adv.index <= end)].sum()
        )
        for day, end in zip(rows, ends)
        if risky["gated"][day] < 1e-9
    }
    gate = pd.read_parquet(s / "02_features/gate.parquet").iloc[:, 0]
    gate.index = pd.to_datetime(gate.index)
    off = gate.reindex(book.index).ffill() < 0.5
    best = max(out, key=out.get)
    p = evaluation(AHEAD)["primary"]
    return {
        "run": AHEAD,
        "card": "IDEA-047",
        "start": str(book.index[0].date()),
        "end": str(book.index[-1].date()),
        "t": p["tstat"],
        "p_one_sided": p["p_one_sided"],
        "k": k,
        "adv": float(adv.sum()),
        "book": stats(book, rf, spy),
        "alt": stats(matched, rf, spy),
        "month_ends": len(rows),
        "out": out,
        "n_out": len(out),
        "best_month": best,
        "best_adv": out[best],
        "other_out": sum(out.values()) - out[best],
        "months_in": float(adv.sum()) - sum(out.values()),
        "alarm_days": int(off.sum()),
        "alarms": int((off & ~off.shift(1, fill_value=False)).sum()),
        "n_rest": len(lead),
        "next_lead": lead[ranked[1]],
    }


def series(run: str) -> dict:
    """Daily series for the charts and the notebook: the book and its matched alternative."""
    kind = CARDS[run][1]
    book, alt, rf = recorded(run, kind)
    _, matched = same_vol(book, alt, rf)
    return {
        "book": book,
        "alt": matched,
        "raw": alt,
        "rf": rf,
        "adv": advantage(book, matched),
    }


def compute() -> dict:
    spy = spy_index()
    split = {b["name"]: b for b in json.loads(G250.read_text())["books"]}
    runs = every_run()
    near = [
        r
        for r in runs
        if r["verdict"] != "PASS"
        and (
            (r["t"] or 0) > T_LINE
            or (r["p_one_sided"] is not None and r["p_one_sided"] < P_LINE)
        )
    ]
    assert {r["run"] for r in near} == set(
        CARDS
    ), "the fixed list and the saved files disagree: " + str(
        sorted({r["run"] for r in near} ^ set(CARDS))
    )
    return {
        "made": "2026-12-22",
        "n_runs": len(runs),
        "n_pass": sum(r["verdict"] == "PASS" for r in runs),
        "n_near": len(near),
        "t_line": T_LINE,
        "p_line": P_LINE,
        "runs": {run: one(run, spy, split) for run in CARDS},
        "gate": gate_detail(spy),
        "outside": outside_the_list(runs, spy),
        # numbers quoted from recorded documents, not computed here
        "quoted": {
            "reads_086": {
                "daily_corr": 0.35,
                "monthly_corr": 0.23,
                "timing_corr": 0.26,
                "crisis_base": -0.25,
                "crisis_base_scaled": -0.64,
                "crisis_test": 0.52,
                "months": 25,
                "crisis_gated": -1.45,
                "crisis_matched": -2.00,
                "look_t": -0.82,
                "look_t_right": -0.87,
            },
            "crisis_086": {
                "delta": 0.49,
                "t": 1.47,
                "bh_p": 0.154,
                "beta_delta": -0.68,
                "beta_t": -2.34,
            },
            "looks_066": {
                "t_bear": -2.15,
                "t_bear_right": -1.12,
                "t_other": 2.26,
                "t_other_right": 1.78,
            },
            "idea_075": {
                "recorded_bp": 8.3,
                "fomc_bp": 21.4,
                "round_trip_bp": 9.5,
                "t_all": 2.36,
                "t_fomc": 2.86,
                "t_2015": 1.87,
                "month_end_share": 34.6,
                "fomc_year_pct": 8 * (21.4 - 9.5) / 100,
            },
            "idea_061": {"bets": 7.96},
            "idea_065": {"scored": 6, "roots": 8},
        },
    }


if __name__ == "__main__":
    out = compute()
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data/results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1)
    )
    for r in out["runs"].values():
        print(
            f"{r['card']} {r['run'][:28]:28s} k {r['k']:.3f} adv {r['adv']:7.1f} a yr {r['adv_a_year']:5.2f} "
            f"w/o best {r['without_best']:7.1f} ({r['best_period']}) SR {r['book']['sharpe']:.2f}/{r['alt']['sharpe'] or 0:.2f} "
            f"DD {r['book']['maxdd']:.1f}/{r['alt']['maxdd']:.1f} beta {r['book']['beta']:.2f}/{r['alt']['beta']:.2f} "
            f"up {r['years_up']}/{r['n_years']}"
        )
        print("     ", {p["key"]: round(p["adv"], 1) for p in r["periods"]})
    print("outside the list", out["outside"])
    g = out["gate"]
    print(
        "086 by year",
        {
            y: round(v, 1)
            for y, v in out["runs"]["cond_trend_gate_6040_equity_leg"][
                "by_year"
            ].items()
        },
    )
    print(
        "gate",
        round(g["mean_gate"], 3),
        "fixed",
        round(g["fixed_total"], 1),
        "timed",
        round(g["timed_total"], 1),
    )
    print("fixed", {p["key"]: round(p["adv"], 1) for p in g["fixed_periods"]})
    print("timed", {p["key"]: round(p["adv"], 1) for p in g["timed_periods"]})
    for f in g["falls"]:
        print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in f.items()})
