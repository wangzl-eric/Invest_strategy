"""IDEA-066 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

Eight rows are descriptive (read to the exploratory cutoff, 2025-09-30). Two are the counted P7
looks of the plan (§4): they pair the month-end 12-1 momentum rank with the next 21 sessions'
total return, one on bear-state month-ends only and one on the other month-ends, and read the
training period only (to 2021-12-31, DX52) through ``predictive.run_look``. A look is run once
and written to the signal ledger; a later ``eda run`` reads the recorded result back from
``p7_looks.json`` instead of running it again.

How each "expected" / "refuted if" cell of the plan becomes a status is written in each check:
``holds`` when the expected cell is met, ``refuted`` when the refuted cell is met, ``undecided``
in between. The two P7 rows read the plan literally: P7-1 holds on a negative mean rank IC and
is refuted at zero or above; P7-2 holds on a positive one and is refuted at zero or below.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda import panels as P
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_regimes, train_end
from knowledge.shared.eda.predictive import LOOKS_FILE, Look, declared_looks, run_look
from knowledge.shared.eda.stats import ols_hac, xs_rank

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD = "IDEA-066"
FAMILY = "xs_momentum"
TIER = "novel"
HORIZON = 21

# The theme pool's 77 equity picks (config/universe/core_etfs.yaml without the 17 bond picks,
# the 10 commodity picks and the 2 cash ETFs), in the file's order: the same set as IDEA-064.
UNIVERSE = (
    "SPY IWM EFA EEM EWJ VGK INDA QUAL USMV IWD IWN IWO XLK XLF XLE XLV XLI XLY XLP XLU XLB "
    "IYR VOX SMH IGV FDN CIBR SKYY BOTZ KBE KRE KIE XBI IHI XHB XRT ITA IYT XOP OIH AMLP GDX "
    "GDXJ SILJ COPX XME URA ICLN LIT IGF MOO KWEB MTUM SCHD IJH RSP FXI EWT EWY EWZ EWW EWC "
    "EWU EWG EWQ EWL EWA EWH EZA EWS EWI EWP ILF AAXJ VNM KSA EIDO"
).split()
START = "2000-01-01"
WINDOW = 252
BEAR_WINDOW = 504
MIN_NAMES = 5
REGIMES = [
    "equity_bear",
    "bear_rebound",
    "equity_drawdown",
    "vol_spike",
    "high_vol",
    "low_vol",
    "post_2021",
]


def month_ends(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The last session of each calendar month."""
    return pd.DatetimeIndex(
        idx.to_series().groupby(idx.to_period("M")).max().to_numpy()
    )


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, start=START, clock=clock)
    close, ret = panel["close"], panel["ret"]
    # Total-return index; NaN before a name lists, so 12-1 momentum needs 252 sessions of it.
    tr = (1 + ret.fillna(0)).cumprod().where(ret.notna() | close.notna())
    mom = P.momentum_12_1(tr)  # uses TR up to t-21: known at the close of t
    invvol = 1.0 / ret.rolling(63, min_periods=50).std()
    beta = P.trailing_beta(ret, ret["SPY"], WINDOW)
    spy_tr = tr["SPY"]
    r504 = (
        spy_tr / spy_tr.shift(BEAR_WINDOW) - 1
    )  # SPY TR over the prior 504 sessions, at t
    r63 = spy_tr / spy_tr.shift(63) - 1

    me = month_ends(close.index)
    mom_m = mom.reindex(me)
    enough = mom_m.notna().sum(axis=1) >= MIN_NAMES
    bear = (r504.reindex(me) < 0).astype(float).where(r504.reindex(me).notna())
    # The gate's sample: month-ends with a gate value and at least 5 names ranked.
    bear = bear.where(enough).dropna()
    regimes = load_regimes(REGIMES, start=START, clock=clock)
    m = SimpleNamespace(
        mom=mom_m.where(mom_m.notna()),
        invvol=invvol.reindex(me).where(mom_m.notna()),
        beta=beta.reindex(me).where(mom_m.notna()),
        bear=bear,
        r504=r504.reindex(me),
        r63=r63.reindex(me),
        regimes=regimes.reindex(me),
        me=me,
    )
    return SimpleNamespace(panel=panel, close=close, ret=ret, tr=tr, mom=mom, m=m)


# ---------- helpers ----------


def _terciles(score: pd.DataFrame):
    rk = xs_rank(score)
    return rk >= 2 / 3, rk <= 1 / 3


def _third_beta(m) -> pd.DataFrame:
    """Per month-end: mean trailing beta of the momentum top and bottom thirds, and the gap."""
    top, bot = _terciles(m.mom)
    out = pd.DataFrame(
        {
            "top": m.beta.where(top).mean(axis=1),
            "bottom": m.beta.where(bot).mean(axis=1),
        }
    )
    out["gap"] = out["top"] - out["bottom"]
    return out.reindex(m.bear.index)


def _spells(state: pd.Series) -> pd.DataFrame:
    """Runs of 1 in a 0/1 month-end series: first and last month-end, length."""
    s = state.astype(int)
    grp = (s != s.shift()).cumsum()
    rows = [
        {"first": g.index[0], "last": g.index[-1], "months": len(g)}
        for _, g in s.groupby(grp)
        if g.iloc[0] == 1
    ]
    return pd.DataFrame(rows, columns=["first", "last", "months"])


def _d(x) -> str:
    return str(pd.Timestamp(x).date())


# ---------- who ----------


@eda_check(
    link="who",
    implication="In a bear state last year's winners are the low-beta baskets and the losers the "
    "high-beta ones",
    refuted_if="the top third's beta is not below the bottom third's inside (gap >= 0)",
)
def winners_defensive_in_the_bear_state(ctx):
    tb = _third_beta(ctx.m)
    b = ctx.m.bear
    inside, outside = tb[b == 1], tb[b == 0]
    nums = {
        "top_beta_inside": float(inside["top"].mean()),
        "bottom_beta_inside": float(inside["bottom"].mean()),
        "gap_inside": float(inside["gap"].mean()),
        "gap_outside": float(outside["gap"].mean()),
        "share_inside_gap_negative": float((inside["gap"] < 0).mean()),
        "months_inside": int(inside["gap"].notna().sum()),
        "months_outside": int(outside["gap"].notna().sum()),
    }
    g = nums["gap_inside"]
    note = (
        f"top-third beta {nums['top_beta_inside']:.2f} vs bottom-third {nums['bottom_beta_inside']:.2f} "
        f"inside ({nums['months_inside']} month-ends; gap {g:+.2f}, outside {nums['gap_outside']:+.2f})"
    )
    return Outcome("refuted" if g >= 0 else "holds", nums, note)


# ---------- pressure ----------


@eda_check(
    link="pressure",
    implication="The rank's market bet is much more negative inside the bear state than outside",
    refuted_if="the difference is above -0.1 (the bet does not turn)",
)
def bet_on_the_market_turns_in_the_bear_state(ctx):
    tb = _third_beta(ctx.m)
    d = pd.concat([tb["gap"], ctx.m.bear.rename("bear")], axis=1).dropna()
    fit = ols_hac(
        d["gap"].to_numpy(), np.column_stack([np.ones(len(d)), d["bear"]]), lags=6
    )
    diff, se = float(fit["beta"][1]), float(fit["se"][1])
    t = diff / se if se > 0 else float("nan")
    nums = {
        "gap_outside": float(fit["beta"][0]),
        "diff_inside_minus_outside": diff,
        "nw_t_lag6": t,
        "n_month_ends": int(len(d)),
    }
    note = f"gap inside minus outside {diff:+.2f} (NW t {t:.2f}, {len(d)} month-ends)"
    if diff > -0.1:
        return Outcome("refuted", nums, note)
    if diff <= -0.2 and t <= -2:
        return Outcome("holds", nums, note)
    return Outcome("undecided", nums, note)


# ---------- trace ----------


@eda_check(
    link="trace",
    implication="The gate is a slow state, not a flicker",
    refuted_if="under half of the off months sit in spells of 6 or more",
)
def gate_is_slow_and_ex_ante(ctx):
    nums = {}
    for tag, end in (("train", train_end()), ("all", None)):
        b = ctx.m.bear if end is None else ctx.m.bear.loc[:end]
        sp = _spells(b)
        off = int(b.sum())
        long_ = int(sp.loc[sp["months"] >= 6, "months"].sum()) if len(sp) else 0
        nums[f"{tag}_month_ends"] = int(len(b))
        nums[f"{tag}_off_months"] = off
        nums[f"{tag}_spells"] = int(len(sp))
        nums[f"{tag}_share_in_spells_ge6"] = long_ / off if off else float("nan")
        nums[f"{tag}_share_state_changes"] = float((b != b.shift()).iloc[1:].mean())
        nums[f"{tag}_spell_list"] = [
            f"{_d(r['first'])[:7]}..{_d(r['last'])[:7]} ({r['months']})"
            for _, r in sp.iterrows()
        ]
    s = nums["all_share_in_spells_ge6"]
    note = (
        f"{nums['all_off_months']} off month-ends in {nums['all_spells']} spells to the cutoff, "
        f"{s:.0%} in spells of 6 or more; state changes at {nums['all_share_state_changes']:.1%} of month-ends"
    )
    if s < 0.5:
        return Outcome("refuted", nums, note)
    if s >= 0.9:
        return Outcome("holds", nums, note)
    return Outcome("undecided", nums, note)


@eda_check(
    link="trace",
    implication="The base rank is slow enough for a monthly rebalance and the 30-day hold",
    refuted_if="1-month autocorrelation below 0.4, or under half of the top third kept",
)
def momentum_rank_persists(ctx):
    mom = ctx.m.mom
    rp = P.rank_persistence(mom, lags=(1, 3, 6))
    top, _ = _terciles(mom)
    top = top.where(mom.notna())
    nxt = top.shift(-1)
    both = (top == 1) & (nxt == 1)
    base = (top == 1) & nxt.notna()
    retain = float(both.sum().sum() / base.sum().sum())
    nums = {f"ac_{k}m": float(rp.loc[k, "mean_rank_corr"]) for k in rp.index}
    nums["top_third_kept_1m"] = retain
    a1 = nums["ac_1m"]
    note = f"1-month rank autocorrelation {a1:.2f}, {retain:.0%} of the top third kept"
    if a1 < 0.4 or retain < 0.5:
        return Outcome("refuted", nums, note)
    if a1 >= 0.7 and retain >= 0.7:
        return Outcome("holds", nums, note)
    return Outcome("undecided", nums, note)


# ---------- returns: the two counted P7 looks ----------


def _look(look_id: str) -> Look:
    q = declared_looks(PLAN)[look_id]
    return Look(CARD, look_id, FAMILY, TIER, HORIZON, q, "cross_sectional")


def _run_once(look: Look, score: pd.DataFrame, returns: pd.DataFrame) -> dict:
    """Run a declared look once; afterwards read the recorded result (a look is never repeated)."""
    f = HERE / LOOKS_FILE
    if f.exists():
        for rec in json.loads(f.read_text()):
            if rec.get("spec_hash") == look.spec_hash() and rec.get("recorded"):
                return rec
    return run_look(look, score, returns, plan_path=PLAN)


def _look_nums(rec: dict) -> dict:
    keys = (
        "ic_mean",
        "t",
        "n",
        "p_value",
        "bh_adjusted_p",
        "n_family_specs",
        "research_clock",
        "ledger_id",
    )
    return {k: rec.get(k) for k in keys}


def state_score(m, state: int) -> pd.DataFrame:
    """The month-end momentum rank on month-ends in one gate state only (others dropped)."""
    dates = m.bear.index[m.bear == state]
    return m.mom.reindex(dates)


@eda_check(
    link="returns",
    implication="Inside the bear state the momentum rank predicts the next month's return with "
    "the wrong sign (P7-1)",
    refuted_if="mean rank IC >= 0: the gate would switch off a rank that still works",
    tier="predictive",
)
def p7_rank_ic_in_the_bear_state(ctx):
    rec = _run_once(_look("P7-1"), state_score(ctx.m, 1), ctx.ret)
    ctx.p7_1 = rec
    ic = rec["ic_mean"]
    note = f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}, {rec['n']} month-ends), train to {rec['research_clock']}"
    return Outcome("refuted" if ic >= 0 else "holds", _look_nums(rec), note)


@eda_check(
    link="returns",
    implication="Outside the bear state the rank earns something the gate keeps (P7-2)",
    refuted_if="mean rank IC <= 0: a gate on a rank that earns nothing outside the bear state is "
    "not worth a trial",
    tier="predictive",
)
def p7_rank_ic_outside(ctx):
    rec = _run_once(_look("P7-2"), state_score(ctx.m, 0), ctx.ret)
    ic = rec["ic_mean"]
    nums = _look_nums(rec)
    p1 = getattr(ctx, "p7_1", None)
    if p1 is not None:
        # The plan's product: share of off dates times minus P7-1 (the delta IC, roughly).
        b = ctx.m.bear.loc[: train_end()]
        share_off = float(b.mean())
        nums["share_off_train"] = share_off
        nums["delta_ic_approx"] = share_off * -p1["ic_mean"]
    note = f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}, {rec['n']} month-ends), train to {rec['research_clock']}"
    return Outcome("refuted" if ic <= 0 else "holds", nums, note)


# ---------- failure conditions ----------


@eda_check(
    link="failure:vol_spike",
    implication="A fast crash inside two years leaves the gate on",
    refuted_if="the gate is off in most vol_spike month-ends (the condition does not bite here)",
)
def fast_crash_escapes_the_gate(ctx):
    m = ctx.m
    vs = m.regimes["vol_spike"].reindex(m.bear.index)
    sel = m.bear[vs == 1]
    tb = _third_beta(m)
    nums = {
        "vol_spike_month_ends": int(len(sel)),
        "share_gate_on": float((sel == 0).mean()) if len(sel) else float("nan"),
        "dates_gate_on": [_d(x) for x in sel.index[sel == 0]],
        "dates_gate_off": [_d(x) for x in sel.index[sel == 1]],
        "gap_in_vol_spike": float(tb["gap"].reindex(sel.index).mean())
        if len(sel)
        else float("nan"),
    }
    if not len(sel):
        return Outcome("undecided", nums, "no month-end inside vol_spike")
    s = nums["share_gate_on"]
    note = f"gate on at {int((sel == 0).sum())} of {len(sel)} vol_spike month-ends ({s:.0%})"
    if s > 0.5:
        return Outcome("holds", nums, note)
    if s < 0.5:
        return Outcome("refuted", nums, note)
    return Outcome("undecided", nums, note)


@eda_check(
    link="failure:equity_drawdown",
    implication="Part of the off months fall while the market is still falling, where momentum pays",
    refuted_if="under a tenth (the gate turns off only after the trough)",
)
def gate_gives_up_the_down_leg(ctx):
    m = ctx.m
    off = m.bear[m.bear == 1].index
    dd = m.regimes["equity_drawdown"].reindex(off)
    down = m.r63.reindex(off) < 0
    leg = (dd == 1) & down
    nums = {
        "off_month_ends": int(len(off)),
        "off_inside_drawdown": int((dd == 1).sum()),
        "off_in_down_leg": int(leg.sum()),
        "share_of_off_in_down_leg": float(leg.mean()) if len(off) else float("nan"),
        "share_of_off_drawdown_in_down_leg": float(leg.sum() / (dd == 1).sum())
        if (dd == 1).sum()
        else float("nan"),
        "down_leg_dates": [_d(x) for x in off[leg.to_numpy()]],
    }
    s = nums["share_of_off_in_down_leg"]
    note = f"{nums['off_in_down_leg']} of {len(off)} off month-ends in the down leg ({s:.0%})"
    if s >= 0.25:
        return Outcome("holds", nums, note)
    if s < 0.10:
        return Outcome("refuted", nums, note)
    return Outcome("undecided", nums, note)


@eda_check(
    link="failure:not measurable",
    implication="The losers' beta rises in a bear state (the mechanism needs it; for baskets it "
    "may not)",
    refuted_if="not higher by 0.1 (diversified baskets do not lever up)",
)
def losers_beta_balloons(ctx):
    tb = _third_beta(ctx.m)
    b = ctx.m.bear
    nums = {
        "bottom_beta_inside": float(tb.loc[b == 1, "bottom"].mean()),
        "bottom_beta_outside": float(tb.loc[b == 0, "bottom"].mean()),
        "top_beta_inside": float(tb.loc[b == 1, "top"].mean()),
        "top_beta_outside": float(tb.loc[b == 0, "top"].mean()),
    }
    nums["bottom_diff"] = nums["bottom_beta_inside"] - nums["bottom_beta_outside"]
    d = nums["bottom_diff"]
    note = (
        f"bottom-third beta {nums['bottom_beta_inside']:.2f} inside vs {nums['bottom_beta_outside']:.2f} "
        f"outside ({d:+.2f})"
    )
    if d >= 0.2:
        return Outcome("holds", nums, note)
    if d < 0.1:
        return Outcome("refuted", nums, note)
    return Outcome("undecided", nums, note)


@eda_check(
    link="failure:post_2021",
    implication="After 2021 the turn may be traded away",
    refuted_if="none (with fewer than 6 off months the row is reported as undecided by construction)",
)
def crash_pattern_after_2021(ctx):
    m = ctx.m
    pr = m.regimes["post_2021"].reindex(m.bear.index)
    off = m.bear[(pr == 1) & (m.bear == 1)]
    tb = _third_beta(m)
    nums = {
        "post_2021_month_ends": int((pr == 1).sum()),
        "off_month_ends": int(len(off)),
        "dates": [_d(x) for x in off.index],
        "gap_in_them": float(tb["gap"].reindex(off.index).mean())
        if len(off)
        else float("nan"),
    }
    note = f"{len(off)} off month-end(s) after 2021 to the cutoff"
    if len(off) < 6:
        return Outcome(
            "undecided", nums, note + ": too few to read, undecided by construction"
        )
    return Outcome("undecided", nums, note)
