"""IDEA-070 EDA: the eight rows of eda_plan.md §2, thresholds as committed there and in the amendment of 2026-12-23.

2026-12-23: researcher session rf-team-g160-bond-state (G270). Lake only, cut at 2025-09-30. The two looks are read
from p7_looks.json once run_looks.py has recorded them (a look is never repeated, training data only).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_regimes
from knowledge.shared.eda.panels import momentum_12_1
from knowledge.shared.eda.predictive import LOOKS_FILE, Look, declared_looks, run_look
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD, FAMILY, TIER, HORIZON = "IDEA-070", "xs_momentum", "novel", 21
PROXIES = [
    "equity_bear",
    "high_vol",
    "low_vol",
    "vol_spike",
    "post_2021",
    "hiking_cycle",
    "rates_rising",
]

_spec = importlib.util.spec_from_file_location("idea070_spread", HERE / "spread.py")
spread = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(spread)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    d = spread.load(clock)
    tab, members = spread.month_table(d.tr_index)
    months = tab.index
    reg = (
        load_regimes(PROXIES, clock=clock)
        .reindex(d.tr_index.index, method="ffill")
        .loc[months]
    )
    return SimpleNamespace(
        tr=d.tr_index,
        ret=d.ret_total,
        close=d.close,
        volume=d.volume,
        tab=tab,
        members=members,
        mkt=spread.market_table(d.tr_index, months),
        usd=spread.volume_ratio(d.close, d.volume, members),
        y=momentum_12_1(d.tr_index).loc[months],
        reg=reg,
    )


def by_state(x: pd.Series, state: pd.Series, lags: int = 12) -> dict:
    """Mean of ``x`` where ``state`` is true against where it is false, with the difference's Newey-West error."""
    d = pd.concat([x.rename("x"), state.astype(float).rename("s")], axis=1).dropna()
    fit = ols_hac(
        d.x.to_numpy(),
        np.column_stack([np.ones(len(d)), d.s.to_numpy()]),
        lags=lags,
    )
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {
        "inside": float(d.x[d.s > 0.5].mean()),
        "outside": float(d.x[d.s <= 0.5].mean()),
        "diff": b,
        "t": b / se if se > 0 else float("nan"),
        "months_inside": int((d.s > 0.5).sum()),
        "months_outside": int((d.s <= 0.5).sum()),
    }


def turn(mkt: pd.DataFrame) -> pd.Series:
    """SPY's last 21 sessions went against the 63 sessions before them."""
    return (np.sign(mkt.spy_month) != np.sign(mkt.spy_prior63)).astype(float)


def changes(g: pd.Series) -> pd.Series:
    return (g != g.shift(1)).astype(float).iloc[1:]


@eda_check(
    link="who",
    implication="Flows into winners ease after a losing spread month (dollar volume ratio lower when off)",
    refuted_if="not lower when off",
)
def winners_volume_eases_when_off(ctx):
    c = by_state(ctx.usd.rel, ctx.tab.G == 0)
    status = (
        "holds"
        if c["diff"] <= -0.03 and c["t"] <= -2
        else "refuted"
        if c["diff"] >= 0
        else "undecided"
    )
    return Outcome(status, c, f"{c['diff']:+.1%} when off (t {c['t']:.1f})")


@eda_check(
    link="pressure",
    implication="Losing spread months cluster at turns of the market (share higher by 10 points or more)",
    refuted_if="share not higher when off",
)
def off_months_follow_market_turns(ctx):
    c = by_state(turn(ctx.mkt), ctx.tab.G == 0, lags=1)
    status = (
        "holds" if c["diff"] >= 0.10 else "refuted" if c["diff"] <= 0 else "undecided"
    )
    return Outcome(
        status,
        c,
        f"a turn in {c['inside']:.0%} of off months against {c['outside']:.0%} of on months",
    )


@eda_check(
    link="trace",
    implication="The gate is neither the bear state nor a coin flip (phi below 0.3, mean off run 1.5 or more)",
    refuted_if="phi 0.6 or more",
)
def gate_is_its_own_state(ctx):
    off = (ctx.tab.G == 0).astype(float)
    bear = (ctx.mkt.spy_2y < 0).astype(float)
    phi = float(np.corrcoef(off, bear)[0, 1])
    lengths = spread.runs(off)
    run = float(np.mean(lengths))
    status = (
        "refuted"
        if phi >= 0.6
        else "holds"
        if phi < 0.3 and run >= 1.5
        else "undecided"
    )
    return Outcome(
        status,
        {
            "phi": phi,
            "mean_off_run": run,
            "longest_off_run": int(max(lengths)),
            "off_share": float(off.mean()),
            "months": int(len(off)),
        },
        f"phi {phi:+.2f}, mean off run {run:.1f} months",
    )


def _look(look_id: str) -> Look:
    question = declared_looks(PLAN)[look_id]
    return Look(CARD, look_id, FAMILY, TIER, HORIZON, question, "cross_sectional")


def recorded(look_id: str) -> dict | None:
    f = HERE / LOOKS_FILE
    if f.exists():
        for rec in json.loads(f.read_text()):
            if rec.get("spec_hash") == _look(look_id).spec_hash() and rec.get(
                "recorded"
            ):
                return rec
    return None


def run_once(look_id: str, score: pd.DataFrame, returns: pd.DataFrame) -> dict:
    """The recorded result of a look, running it once if it has none."""
    return recorded(look_id) or run_look(_look(look_id), score, returns, plan_path=PLAN)


def _nums(rec: dict) -> dict:
    keys = (
        "ic_mean",
        "t",
        "n",
        "nw_lag",
        "p_value",
        "bh_adjusted_p",
        "n_family_specs",
        "research_clock",
        "ledger_id",
    )
    return {k: rec.get(k) for k in keys}


@eda_check(
    link="returns",
    implication="The 12-1 rank points the wrong way after a losing spread month (P7-1, training only)",
    refuted_if="mean rank IC at or above the on-state IC",
)
def p7_y_ic_gate_off(ctx):
    off, on = recorded("P7-1"), recorded("P7-2")
    if off is None or on is None:
        return Outcome("undecided", {}, "looks not run yet")
    status = (
        "refuted"
        if off["ic_mean"] >= on["ic_mean"]
        else "holds"
        if off["ic_mean"] < 0
        else "undecided"
    )
    return Outcome(
        status, _nums(off), f"rank IC {off['ic_mean']:+.4f} (t {off['t']:.2f}) when off"
    )


@eda_check(
    link="returns",
    implication="The 12-1 rank works after a winning spread month (P7-2, above 0.024, training only)",
    refuted_if="mean rank IC <= 0",
)
def p7_y_ic_gate_on(ctx):
    rec = recorded("P7-2")
    if rec is None:
        return Outcome("undecided", {}, "P7-2 not run yet")
    status = (
        "holds"
        if rec["ic_mean"] > 0.024
        else "refuted"
        if rec["ic_mean"] <= 0
        else "undecided"
    )
    return Outcome(
        status, _nums(rec), f"rank IC {rec['ic_mean']:+.4f} (t {rec['t']:.2f}) when on"
    )


@eda_check(
    link="failure:high_vol",
    implication="In choppy markets the sign flips at random (changes per month higher inside by 0.1 or more)",
    refuted_if="not more changes inside",
)
def gate_flips_more_in_high_vol(ctx):
    c = by_state(changes(ctx.tab.G), ctx.reg.high_vol > 0.5, lags=1)
    status = (
        "holds" if c["diff"] >= 0.1 else "refuted" if c["diff"] <= 0 else "undecided"
    )
    return Outcome(
        status,
        c,
        f"{c['inside']:.2f} changes a month inside, {c['outside']:.2f} outside",
    )


@eda_check(
    link="failure:equity_bear",
    implication="After a bear market the rebound keeps the gate off (off share higher inside by 10 points or more)",
    refuted_if="not higher inside",
)
def off_in_the_bear_rebound(ctx):
    c = by_state((ctx.tab.G == 0).astype(float), ctx.reg.equity_bear > 0.5, lags=1)
    status = (
        "holds" if c["diff"] >= 0.10 else "refuted" if c["diff"] <= 0 else "undecided"
    )
    return Outcome(
        status, c, f"off {c['inside']:.0%} inside, {c['outside']:.0%} outside"
    )


@eda_check(
    link="failure:post_2021",
    implication="The state is noisier since publication (changes per month higher by 0.05 or more)",
    refuted_if="not more after",
)
def gate_flips_more_after_2021(ctx):
    c = by_state(changes(ctx.tab.G), ctx.reg.post_2021 > 0.5, lags=1)
    status = (
        "holds" if c["diff"] >= 0.05 else "refuted" if c["diff"] <= 0 else "undecided"
    )
    return Outcome(
        status, c, f"{c['inside']:.2f} changes a month after, {c['outside']:.2f} before"
    )
