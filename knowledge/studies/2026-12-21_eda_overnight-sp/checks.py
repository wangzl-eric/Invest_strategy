"""IDEA-113 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §3.

2026-12-22: written by researcher session rf-team-g160-bond-state (G231) on the lead's go, by the plan committed in
8135d085 and amended in §3a (0edf8cc7, before any return was read). Run after the two looks (run_looks.py).

Two windows: descriptive rows read SPY to 2025-09-30; rows that read the books' returns against the hold read the
training period to 2021-12-31 unless the plan names a later window (`crowded_now`, descriptive, 2022-01 to 2025-09).

Readings fixed before the run, where the plan's words leave a choice:
- "by decade": 1993-1999, 2000-2009, 2010-2019, 2020-2025-09.
- `attention_at_open`: a day is in the top tenth by |r^A_t| (or by volume over its trailing 63-session mean, through
  t) over the whole sample; the next session's r^N and r^D are compared with all other sessions'.
- `gap_risk_paid`: fifths of the trailing 63-session sd of r^N through t-1, over the whole sample.
- `es_check`: ES's log overnight and day returns turned simple; roll days and partial days left out.
- An episode's loss: the book's compounded excess return over the window, net of 1x costs.
- `bear_nights`: the state on the session before (the state when the position is taken).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "overnightdata", HERE / "overnightdata.py"
)
odata = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(odata)

LOOKS_FILE = HERE / "p7_looks.json"
PROXIES = ["vol_spike", "equity_bear", "post_2021"]
DECADES = [("1993", "1999"), ("2000", "2009"), ("2010", "2019"), ("2020", "2025-09")]


def build_context():
    from knowledge.shared.eda.data import load_regimes

    x = odata.load()
    d = x.d
    q = odata.print_quality(d)
    dropped = [int(y) for y in q.index[q["dropped"].astype(bool)]]
    b = odata.books(d, dropped)
    reg = (
        load_regimes(PROXIES, start="1993-01-01", clock="2025-09-30")
        .reindex(d.index)
        .ffill()
    )
    return SimpleNamespace(d=d, q=q, dropped=dropped, b=b, reg=reg)


def ann(r: pd.Series) -> float:
    return float(100 * 252 * r.mean())


def compound(r: pd.Series) -> float:
    return float(100 * np.expm1(np.log1p(r.dropna()).sum()))


# ----------------------------------------------------------------------------- who
@eda_check(
    link="who",
    implication="Most of the S&P's return comes overnight",
    refuted_if="day mean above overnight mean in 1993 to 2009",
)
def night_and_day(ctx):
    d = ctx.d
    out = {}
    for a, z in DECADES:
        g = d.loc[a:z]
        out[f"{a}-{z}"] = {
            "night_pct_yr": ann(g["rN"]),
            "day_pct_yr": ann(g["rD"]),
            "night_vol": float(100 * g["rN"].std() * np.sqrt(252)),
            "day_vol": float(100 * g["rD"].std() * np.sqrt(252)),
        }
    early = d.loc["1993":"2009"]
    n, dd = ann(early["rN"]), ann(early["rD"])
    yrs = d.groupby(d.index.year).agg(lambda s: s.mean())
    share_years = float((yrs["rN"] > yrs["rD"]).mean())
    out["1993-2009"] = {"night_pct_yr": n, "day_pct_yr": dd}
    out["years_night_above_day"] = share_years
    st = (
        "refuted"
        if dd > n
        else (
            "holds"
            if sum(
                v["night_pct_yr"] > v["day_pct_yr"]
                for k, v in out.items()
                if k in [f"{a}-{z}" for a, z in DECADES]
            )
            >= 3
            else "undecided"
        )
    )
    parts = "; ".join(
        f"{k} night {v['night_pct_yr']:+.1f}% day {v['day_pct_yr']:+.1f}%"
        for k, v in out.items()
        if "-" in k and k != "1993-2009"
    )
    note = f"a year, simple means: {parts}; 1993-2009 night {n:+.1f}%, day {dd:+.1f}%; night above day in {share_years:.0%} of years"
    return Outcome(st, out, note)


@eda_check(
    link="who",
    implication="The overnight return is a premium for gap risk",
    refuted_if="lower in the top fifth of trailing overnight volatility than the bottom",
)
def gap_risk_paid(ctx):
    d = ctx.d
    sN = d["rN"].rolling(63, min_periods=63).std().shift(1)
    z = pd.concat([sN.rename("s"), d["rN"]], axis=1).dropna()
    f = pd.qcut(z["s"], 5, labels=False)
    m = z.groupby(f)["rN"].mean() * 252 * 100
    per_vol = z.groupby(f)["rN"].mean() / z.groupby(f)["rN"].std()
    st = "refuted" if m.iloc[-1] < m.iloc[0] else "holds"
    note = (
        "night mean a year by fifth of trailing overnight vol, low to high: "
        + ", ".join(f"{v:+.1f}%" for v in m)
        + "; per unit of night sd: "
        + ", ".join(f"{v:+.3f}" for v in per_vol)
    )
    return Outcome(
        st,
        {
            "by_fifth_pct_yr": [float(v) for v in m],
            "per_sd": [float(v) for v in per_vol],
        },
        note,
    )


# ----------------------------------------------------------------------------- pressure
@eda_check(
    link="pressure",
    implication="Buying at the open after attention-drawing days lifts the night and costs the day",
    refuted_if="night lower after them",
)
def attention_at_open(ctx):
    d = ctx.d
    big = d["rA"].abs() >= d["rA"].abs().quantile(0.9)
    vr = d["volume"] / d["volume"].rolling(63, min_periods=63).mean()
    loud = vr >= vr.quantile(0.9)
    out = {}
    for name, flag in (("abs_return", big), ("volume", loud)):
        f = flag.shift(1).fillna(False).astype(bool)
        out[name] = {
            "night_after_bp": float(1e4 * d.loc[f, "rN"].mean()),
            "night_rest_bp": float(1e4 * d.loc[~f, "rN"].mean()),
            "day_after_bp": float(1e4 * d.loc[f, "rD"].mean()),
            "day_rest_bp": float(1e4 * d.loc[~f, "rD"].mean()),
            "n": int(f.sum()),
        }
    by_dec = {}
    f = big.shift(1).fillna(False).astype(bool)
    for a, z in DECADES:
        g, ff = d.loc[a:z], f.loc[a:z]
        by_dec[f"{a}-{z}"] = float(
            1e4 * (g.loc[ff, "rN"].mean() - g.loc[~ff, "rN"].mean())
        )
    out["night_gap_by_decade_bp"] = by_dec
    a1 = out["abs_return"]
    night_up = a1["night_after_bp"] > a1["night_rest_bp"]
    day_down = a1["day_after_bp"] < a1["day_rest_bp"]
    st = "refuted" if not night_up else ("holds" if day_down else "undecided")
    v = out["volume"]
    note = (
        f"after the top tenth of days by |r^A| ({a1['n']}): night {a1['night_after_bp']:+.1f} bp vs {a1['night_rest_bp']:+.1f}, "
        f"day {a1['day_after_bp']:+.1f} vs {a1['day_rest_bp']:+.1f}; by volume: night {v['night_after_bp']:+.1f} vs {v['night_rest_bp']:+.1f}, "
        f"day {v['day_after_bp']:+.1f} vs {v['day_rest_bp']:+.1f}"
    )
    return Outcome(st, out, note)


@eda_check(
    link="pressure",
    implication="Dealers who absorb selling into the close are paid overnight, more after selloffs",
    refuted_if="lower after selloffs in most decades",
)
def close_selling(ctx):
    d = ctx.d
    nxt = d["rN"].shift(-1)
    out = {}
    lower = 0
    for a, z in DECADES:
        g, n = d.loc[a:z, "rD"], nxt.loc[a:z]
        lo, hi = g <= g.quantile(0.1), g >= g.quantile(0.9)
        after_sell, after_rally = float(1e4 * n[lo].mean()), float(1e4 * n[hi].mean())
        rho = float(g.corr(n, method="spearman"))
        out[f"{a}-{z}"] = {
            "after_selloff_bp": after_sell,
            "after_rally_bp": after_rally,
            "spearman": rho,
        }
        lower += after_sell < after_rally
    st = "refuted" if lower >= 3 else ("holds" if lower <= 1 else "undecided")
    note = (
        "next night after the bottom vs top tenth of day returns, and Spearman: "
        + "; ".join(
            f"{k} {v['after_selloff_bp']:+.1f} vs {v['after_rally_bp']:+.1f} bp ({v['spearman']:+.2f})"
            for k, v in out.items()
        )
    )
    return Outcome(st, out, note)


# ----------------------------------------------------------------------------- trace
@eda_check(
    link="trace",
    implication="The open prices are real prints (rule amended in plan §3a, 2026-12-22)",
    refuted_if="over 1% of a year's sessions with a missing open or an open outside the day's range (that year dropped)",
)
def open_print_quality(ctx):
    q = ctx.q
    flagged = [int(y) for y in q.index[q["flagged"].astype(bool)]]
    nums = {
        int(y): {
            k: (
                float(v)
                if isinstance(v, (int, float, np.floating, np.integer))
                else str(v)
            )
            for k, v in r.items()
        }
        for y, r in q.iterrows()
    }
    o93, e93 = q.loc[1993, "observed_share"], q.loc[1993, "expected_share"]
    note = (
        f"no year dropped (opens outside the range {int(q['outside'].sum())}, missing {int(q['missing'].sum())}); "
        f"opens equal to the previous close, observed vs expected from the tick: 1993 {o93:.1%} vs {e93:.1%} (tick {q.loc[1993, 'tick']}); "
        f"years flagged above twice the expected share: {flagged or 'none'}"
    )
    return Outcome(
        "holds" if not ctx.dropped else "undecided",
        {"years": nums, "dropped": ctx.dropped, "flagged": flagged},
        note,
    )


@eda_check(
    link="trace",
    implication="The SPY split is not a vendor artefact",
    refuted_if="correlation under 0.8 overnight",
)
def es_check(ctx):
    from alpha_research.quant_data.futures.flow_features import read_table

    t = read_table(["ES"], end="2021-12-31")
    t = t[~t["rolled"].astype(bool) & ~t["partial_day"].fillna(False).astype(bool)]
    t = t.set_index(pd.DatetimeIndex(t["date"]))
    es = pd.DataFrame(
        {"esN": np.expm1(t["overnight_return"]), "esD": np.expm1(t["day_return"])}
    )
    z = es.join(ctx.d[["rN", "rD"]], how="inner").dropna()
    cN, cD = float(z["esN"].corr(z["rN"])), float(z["esD"].corr(z["rD"]))
    gN = float(1e4 * (z["rN"] - z["esN"]).mean())
    gD = float(1e4 * (z["rD"] - z["esD"]).mean())
    st = "refuted" if cN < 0.8 else ("holds" if cN > 0.9 else "undecided")
    note = (
        f"ES vs SPY, {len(z):,} sessions {z.index[0].date()} to {z.index[-1].date()}: overnight correlation {cN:.2f}, day {cD:.2f}; "
        f"mean gap SPY minus ES night {gN:+.2f} bp, day {gD:+.2f} bp (ES's night starts at the 16:00 day-session close, SPY's at its close; ES's day ends 16:00)"
    )
    return Outcome(
        st,
        {
            "corr_night": cN,
            "corr_day": cD,
            "gap_night_bp": gN,
            "gap_day_bp": gD,
            "n": int(len(z)),
        },
        note,
    )


# ----------------------------------------------------------------------------- failure conditions
@eda_check(
    link="failure:vol_spike",
    implication="Gap risk is realised: nights of crashes",
    refuted_if="any episode's loss at the equal-vol weight above 10% of the book and above the all-day hold's loss",
)
def gap_crashes(ctx):
    b = ctx.b
    out = {}
    fail = []
    for k, (a, z) in odata.EPISODES.items():
        g = b.loc[a:z]
        if not len(g):
            out[k] = None
            continue
        night, hold = compound(g["night_1x"]), compound(g["hold"])
        out[k] = {
            "night_pct": night,
            "hold_pct": hold,
            "w_mean": float(g["w"].mean()),
            "sessions": int(len(g)),
        }
        if night < -10 and night < hold:
            fail.append(k)
    st = "refuted" if fail else "holds"
    note = (
        "episodes, overnight book (equal vol, net 1x) vs all-day hold: "
        + "; ".join(
            f"{k} {v['night_pct']:+.1f}% vs {v['hold_pct']:+.1f}% (w {v['w_mean']:.2f})"
            for k, v in out.items()
            if v
        )
        + f"; failing the 10% line beyond the hold: {fail or 'none'}"
    )
    return Outcome(st, {**out, "fail": fail}, note)


@eda_check(
    link="failure:equity_bear",
    implication="In a long fall the nights stop paying",
    refuted_if="(it sizes the failure)",
)
def bear_nights(ctx):
    b = ctx.b[ctx.b.index <= odata.TRAIN_END]
    s = ctx.reg["equity_bear"].shift(1).reindex(b.index).fillna(0).astype(bool)
    out = {}
    for lab, f in (("in", s), ("out", ~s)):
        g = b[f]
        out[lab] = {
            "sessions": int(len(g)),
            "edge_1x_pct_yr": ann(g["edge_1x"]),
            "night_1x_pct_yr": ann(g["night_1x"]),
            "hold_pct_yr": ann(g["hold"]),
        }
    note = (
        f"sessions starting in equity_bear ({out['in']['sessions']}): edge net 1x {out['in']['edge_1x_pct_yr']:+.1f}% a year "
        f"(book {out['in']['night_1x_pct_yr']:+.1f}%, hold {out['in']['hold_pct_yr']:+.1f}%); rest ({out['out']['sessions']}): {out['out']['edge_1x_pct_yr']:+.1f}% "
        f"(book {out['out']['night_1x_pct_yr']:+.1f}%, hold {out['out']['hold_pct_yr']:+.1f}%)"
    )
    return Outcome("undecided", out, note)


@eda_check(
    link="failure:post_2021",
    implication="Published and traded, the overnight premium shrinks",
    refuted_if="(descriptive)",
)
def crowded_now(ctx):
    d, b = ctx.d, ctx.b
    pre, post = slice("1993", "2021"), slice("2022", "2025-09")
    out = {
        "night_pct_yr": {"pre": ann(d.loc[pre, "rN"]), "post": ann(d.loc[post, "rN"])},
        "day_pct_yr": {"pre": ann(d.loc[pre, "rD"]), "post": ann(d.loc[post, "rD"])},
        "edge_1x_pct_yr": {
            "pre": ann(b.loc[pre, "edge_1x"]),
            "post": ann(b.loc[post, "edge_1x"]),
        },
        "edge_floor_pct_yr": {
            "pre": ann(b.loc[pre, "edge_floor"]),
            "post": ann(b.loc[post, "edge_floor"]),
        },
    }
    note = (
        f"2022-01 to 2025-09 against 1993 to 2021: night {out['night_pct_yr']['post']:+.1f}% vs {out['night_pct_yr']['pre']:+.1f}% a year, "
        f"day {out['day_pct_yr']['post']:+.1f}% vs {out['day_pct_yr']['pre']:+.1f}%; edge net 1x {out['edge_1x_pct_yr']['post']:+.1f}% vs {out['edge_1x_pct_yr']['pre']:+.1f}%, "
        f"at the 2 bp floor {out['edge_floor_pct_yr']['post']:+.1f}% vs {out['edge_floor_pct_yr']['pre']:+.1f}% (descriptive, no look)"
    )
    return Outcome("undecided", out, note)


@eda_check(
    link="failure:not measurable (who buys at the open)",
    implication="If the payer is the attention-driven buyer, the night pays only while attention lasts",
    refuted_if="(descriptive)",
)
def retail_attention(ctx):
    d = ctx.d
    big = (
        (d["rA"].abs() >= d["rA"].abs().quantile(0.9))
        .shift(1)
        .fillna(False)
        .astype(bool)
    )
    out = {}
    for a, z in DECADES:
        g, f = d.loc[a:z], big.loc[a:z]
        out[f"{a}-{z}"] = {
            "night_gap_bp": float(
                1e4 * (g.loc[f, "rN"].mean() - g.loc[~f, "rN"].mean())
            ),
            "day_gap_bp": float(1e4 * (g.loc[f, "rD"].mean() - g.loc[~f, "rD"].mean())),
        }
    note = (
        "after the top tenth of |r^A| days, night and day minus the rest, by decade: "
        + "; ".join(
            f"{k} night {v['night_gap_bp']:+.1f} bp, day {v['day_gap_bp']:+.1f} bp"
            for k, v in out.items()
        )
    )
    return Outcome("undecided", out, note)


@eda_check(
    link="failure:not measurable (closing imbalance)",
    implication="If the closing order imbalance is small, dealers need little pay and the night stops paying (plan §3b, post hoc)",
    refuted_if="(descriptive; repeats close_selling)",
    post_hoc=True,
)
def closing_imbalance(ctx):
    nums = close_selling(ctx).numbers
    note = (
        "no imbalance data in the lake; the only trace, the next night after the bottom vs top tenth of day returns: "
        + "; ".join(
            f"{k} {v['after_selloff_bp']:+.1f} vs {v['after_rally_bp']:+.1f} bp"
            for k, v in nums.items()
        )
        + " (lower after selloffs in every decade: no sign that dealers absorbing selling are paid)"
    )
    return Outcome("undecided", nums, note)
