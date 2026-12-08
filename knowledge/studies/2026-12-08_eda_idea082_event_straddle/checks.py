"""IDEA-082 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-08: written by Claude (researcher event-flows, plan G80). Definitions as fixed in eda_plan.md.
The per-day straddle table comes from event_straddles.py (data/event_straddles.csv). The hedged P&L
(and the realised move) is the target: only the P7 rows and power_at_prior read it, with the fitted
intercept or group means removed and never printed or stored.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda import panels as P
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import cut, cutoff, load_fred, load_regimes, train_end
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
TABLE = HERE / "data" / "event_straddles.csv"
LOOKS_FILE = HERE / "p7_looks.json"
REGIMES = ["vol_spike", "high_vol", "equity_bear", "post_2021"]
PERIODS = {
    "2010-2016": ("2010-01-01", "2016-12-31"),
    "2017-2021": ("2017-01-01", "2021-12-31"),
    "2022-2025-09": ("2022-01-01", "2025-09-30"),
}
IS = ("2010-07-01", "2016-12-31")
OOS = ("2017-01-01", "2021-12-31")
N_DRAWS = 500
SEED = 20261208 + 82
PRIOR_SHARE_1, HIGH_SHARE_1 = 0.08, 0.16  # P7-1: share of each event's premium, gross
PRIOR_SHARE_2, HIGH_SHARE_2 = (
    0.04,
    0.10,
)  # P7-2: event minus ordinary, share of the event premium
POWER_LINE = 0.20
BASELINE_DAYS = (
    28  # calendar days before t-1 (about 20 sessions) for the local baseline
)
CRASH_MONTHS = {
    "2018-02": "2018-02 (2018-02-05)",
    "2020-03": "2020-03 (2020-03-09 to 2020-03-23)",
}


# ---------------------------------------------------------------- context


def _feat() -> pd.DataFrame:
    from alpha_research.quant_data.options.features import read_features

    f = read_features("iv_cm")
    f["reference_date"] = pd.to_datetime(f["reference_date"])
    f = f.sort_values(["reference_date", "date"]).drop_duplicates(
        "reference_date", keep="last"
    )
    return cut(f.set_index("reference_date"), cutoff())


def _baseline(df: pd.DataFrame) -> pd.Series:
    """Median implied vol of the ordinary expiry days whose t-1 falls in the 28 days up to this t-1."""
    ordi = (
        df[(df["is_event"] == 0) & (df["status"] == "ok")]
        .set_index("t_prev")["iv"]
        .sort_index()
    )
    out = []
    for tp in df["t_prev"]:
        w = ordi.loc[tp - pd.Timedelta(days=BASELINE_DAYS) : tp - pd.Timedelta(days=1)]
        out.append(float(w.median()) if len(w) else np.nan)
    return pd.Series(out, index=df.index)


def build_context(clock=None):
    df = pd.read_csv(TABLE, keep_default_na=False, na_values=[""])
    df["event_type"] = df["event_type"].fillna("")
    for c in ("t", "t_prev"):
        df[c] = pd.to_datetime(df[c])
    df = df[df["t"] <= cutoff()].sort_values("t").reset_index(drop=True)
    df["iv_pts"] = df["iv"] * 100
    df["baseline_pts"] = _baseline(df) * 100
    df["iv_premium_pts"] = df["iv_pts"] - df["baseline_pts"]
    feat = _feat()
    iv30 = feat["atm_iv_30"] * 100
    df["d_iv30_pts"] = (
        iv30.reindex(df["t"]).to_numpy() - iv30.reindex(df["t_prev"]).to_numpy()
    )
    df["iv30_prev"] = iv30.reindex(df["t_prev"]).to_numpy()
    fred = load_fred(["VIXCLS"], start="2009-01-01", clock=clock)
    asof = fred.reindex(fred.index.union(df["t_prev"])).ffill().reindex(df["t_prev"])
    df["VIXCLS"] = asof["VIXCLS"].to_numpy()
    regimes = load_regimes(REGIMES, start="2009-01-01", clock=clock)
    rS = (
        regimes.reindex(regimes.index.union(df["t_prev"])).ffill().reindex(df["t_prev"])
    )
    for c in REGIMES:
        df[f"reg_{c}"] = rS[c].to_numpy()
    return SimpleNamespace(df=df, feat=feat)


def ok(ctx, clock=None) -> pd.DataFrame:
    d = ctx.df[ctx.df["status"] == "ok"].copy()
    if clock is not None:
        d = d[d["t"] <= pd.Timestamp(clock)]
    return d


def events(ctx, clock=None) -> pd.DataFrame:
    d = ok(ctx, clock)
    return d[d["is_event"] == 1]


def ordinary(ctx, clock=None) -> pd.DataFrame:
    d = ok(ctx, clock)
    return d[d["is_event"] == 0]


# ---------------------------------------------------------------- book measures (P7 output)


def alpha_fit(y: pd.Series, r: pd.Series) -> dict:
    d = pd.concat([y, r], axis=1).dropna()
    if len(d) < 6:
        return {"n": int(len(d))}
    fit = ols_hac(
        d.iloc[:, 0].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 1].to_numpy()]),
        lags=1,
    )
    a, b = fit["beta"]
    sa, sb = fit["se"]
    return {
        "alpha_bp": float(a),
        "t_alpha": float(a / sa),
        "beta": float(b),
        "t_beta": float(b / sb),
        "n": int(len(d)),
    }


def book_stats(x: pd.Series, per_year: float) -> dict:
    x = x.dropna()
    if len(x) < 6:
        return {"n": int(len(x))}
    cum = x.cumsum()
    dd = float((cum - cum.cummax()).min())
    ann = float(x.mean() * per_year)
    return {
        "n": int(len(x)),
        "mean_bp": float(x.mean()),
        "sd_bp": float(x.std()),
        "t": float(x.mean() / x.std() * np.sqrt(len(x))),
        "sharpe_per_event": float(x.mean() / x.std()),
        "sharpe_ann_at_event_rate": float(x.mean() / x.std() * np.sqrt(per_year)),
        "ann_bp": ann,
        "max_dd_bp": dd,
        "calmar": float(ann / -dd) if dd < 0 else None,
        "skew": float(x.skew()),
        "hit_rate": float((x > 0).mean()),
    }


def _look(look_id: str):
    if not LOOKS_FILE.exists():
        return None
    rows = [
        r for r in json.loads(LOOKS_FILE.read_text()) if r.get("look_id") == look_id
    ]
    return rows[-1] if rows else None


def _look_outcome(look_id: str, key: str) -> Outcome:
    r = _look(look_id)
    if r is None:
        return Outcome("undecided", {}, f"{look_id} not run (eda.md §7)")
    nums = {
        k: r.get(k) for k in (key, "t", "p_value", "n", "bh_adjusted_p", "ledger_id")
    }
    v, p = r.get(key), r.get("p_value")
    if v is not None and p is not None and v > 0 and p <= 0.05:
        return Outcome("holds", nums, f"{key} > 0 with one-sided p ≤ 0.05")
    if v is not None and v <= 0:
        return Outcome("refuted", nums, f"{key} ≤ 0")
    return Outcome("undecided", nums, f"{key} > 0 but p > 0.05")


# ---------------------------------------------------------------- chain rows


@eda_check(
    link="who",
    implication="Hedgers trade the expiring option more on release days",
    refuted_if="volume ratio below 1.0 in most years",
)
def event_volume(ctx):
    d = ok(ctx, cutoff())
    cov = float((d["volume_expiry"] > 0).mean())
    nums = {"share_days_with_volume": cov, "days": int(len(d))}
    if cov < 0.5:
        return Outcome(
            "undecided",
            nums,
            "not measurable: the lake's weekly parents carry no cleared volume or open interest on most days",
        )
    ev, base = d[d["is_event"] == 1], d[d["is_event"] == 0]
    ratio = ev["volume_expiry"].median() / base["volume_expiry"].median()
    nums["median_ratio"] = float(ratio)
    return Outcome(
        "holds" if ratio > 1.2 else "refuted" if ratio < 1.0 else "undecided",
        nums,
        "volume ratio",
    )


@eda_check(
    link="pressure",
    implication="The release day's expiring option is priced richer than an ordinary day's",
    refuted_if="event minus baseline vol above 0 on fewer than 50% of events",
)
def event_iv_premium(ctx):
    ev = events(ctx, cutoff())
    od = ordinary(ctx, cutoff())
    x = ev["iv_premium_pts"].dropna()
    share = float((x > 0).mean())
    by_type = (
        ev.groupby("event_type")["iv_premium_pts"]
        .agg(["mean", "median", "count"])
        .round(2)
    )
    nums = {
        "events": int(len(x)),
        "share_above_0": share,
        "mean_pts": float(x.mean()),
        "median_pts": float(x.median()),
        "by_type": by_type.to_dict(),
        "by_year": x.groupby(ev.loc[x.index, "t"].dt.year).mean().round(2).to_dict(),
        "implied_move_bp_event_mean": float(ev["implied_move_bp"].mean()),
        "implied_move_bp_ordinary_mean": float(od["implied_move_bp"].mean()),
        "iv_event_mean_pts": float(ev["iv_pts"].mean()),
        "iv_ordinary_mean_pts": float(od["iv_pts"].mean()),
        "by_regime": {
            c: {
                "inside": float(x[ev.loc[x.index, f"reg_{c}"] == 1].mean()),
                "outside": float(x[ev.loc[x.index, f"reg_{c}"] == 0].mean()),
            }
            for c in REGIMES
        },
    }
    if share > 0.70:
        return Outcome(
            "holds", nums, "above the local baseline on more than 70% of events"
        )
    if share < 0.50:
        return Outcome(
            "refuted", nums, "above the local baseline on fewer than half the events"
        )
    return Outcome("undecided", nums, "between 50% and 70%")


@eda_check(
    link="trace",
    implication="Implied vol falls once the release resolves",
    refuted_if="event days' 30-day vol falls less than ordinary days'",
)
def vol_crush(ctx):
    ev = events(ctx, cutoff())["d_iv30_pts"].dropna()
    od = ordinary(ctx, cutoff())["d_iv30_pts"].dropna()
    e_df = events(ctx, cutoff())
    nums = {
        "event_mean_pts": float(ev.mean()),
        "ordinary_mean_pts": float(od.mean()),
        "difference_pts": float(ev.mean() - od.mean()),
        "event_share_below_0": float((ev < 0).mean()),
        "ordinary_share_below_0": float((od < 0).mean()),
        "by_type": e_df.groupby("event_type")["d_iv30_pts"].mean().round(3).to_dict(),
        "n_event": int(len(ev)),
        "n_ordinary": int(len(od)),
    }
    if nums["difference_pts"] < 0:
        return Outcome("holds", nums, "the 30-day vol falls more on release days")
    return Outcome("refuted", nums, "the 30-day vol does not fall more on release days")


@eda_check(
    link="trace",
    implication="The costs are small next to the premium sold",
    refuted_if="1x costs above 12% of the implied move",
)
def costs_vs_premium(ctx):
    ev = events(ctx, cutoff())
    share = ev["cost1_bp"] / ev["implied_move_bp"]
    nums = {
        "cost1_bp_mean": float(ev["cost1_bp"].mean()),
        "cost2_bp_mean": float(2 * ev["cost1_bp"].mean()),
        "implied_move_bp_mean": float(ev["implied_move_bp"].mean()),
        "cost1_share_of_premium_mean": float(share.mean()),
        "by_year": share.groupby(ev["t"].dt.year).mean().round(4).to_dict(),
        "hedge_abs_mean": float(ev["hedge"].abs().mean()),
    }
    if nums["cost1_share_of_premium_mean"] > 0.12:
        return Outcome("refuted", nums, "1x costs above 12% of the implied move")
    if nums["cost1_share_of_premium_mean"] < 0.06:
        return Outcome("holds", nums, "1x costs under 6% of the implied move")
    return Outcome("undecided", nums, "1x costs between 6% and 12% of the implied move")


@eda_check(
    link="returns",
    implication="The event straddle earns after the ES return and after costs",
    refuted_if="alpha net of 1x ≤ 0",
)
def p7_1_event_alpha(ctx):
    return _look_outcome("P7-1", "mean")


@eda_check(
    link="returns",
    implication="The release session pays more than an ordinary expiry session",
    refuted_if="difference ≤ 0",
)
def p7_2_event_vs_ordinary(ctx):
    return _look_outcome("P7-2", "slope")


def _t_intercept(y, r):
    fit = ols_hac(y, np.column_stack([np.ones(len(y)), r]), lags=1)
    return float(fit["beta"][0] / fit["se"][0]) if fit["se"][0] > 0 else float("nan")


def _t_slope(y, x):
    fit = ols_hac(y, np.column_stack([np.ones(len(y)), x]), lags=1)
    return float(fit["beta"][1] / fit["se"][1]) if fit["se"][1] > 0 else float("nan")


def power(ctx, n_draws: int = N_DRAWS) -> dict:
    """Planted effects on the real training series; fitted intercepts and group means removed, never reported."""
    rng = np.random.default_rng(SEED)
    ev = events(ctx, train_end())
    y = ev["pi_net1_bp"].to_numpy()
    r = ev["es_ret_bp"].to_numpy()
    prem = ev["implied_move_bp"].to_numpy()
    fit = ols_hac(y, np.column_stack([np.ones(len(y)), r]), lags=1)
    y0 = y - fit["beta"][0]
    out = {"events": int(len(ev)), "a_p7_1": {}, "b_p7_2": {}}
    for s in (0.0, PRIOR_SHARE_1, HIGH_SHARE_1):
        hits = []
        for _ in range(n_draws):
            i = rng.integers(0, len(y0), len(y0))
            hits.append(_t_intercept(y0[i] + s * prem[i], r[i]) >= 1.645)
        out["a_p7_1"][f"{s:.2f}_of_premium"] = float(np.mean(hits))
    od = ordinary(ctx, train_end())
    out["ordinary"] = int(len(od))
    ye = ev["pi_net1_bp"].to_numpy() - ev["pi_net1_bp"].mean()
    yo = od["pi_net1_bp"].to_numpy() - od["pi_net1_bp"].mean()
    for s in (0.0, PRIOR_SHARE_2, HIGH_SHARE_2):
        hits = []
        for _ in range(n_draws):
            ie = rng.integers(0, len(ye), len(ye))
            io = rng.integers(0, len(yo), len(yo))
            yy = np.concatenate([ye[ie] + s * prem[ie], yo[io]])
            xx = np.concatenate([np.ones(len(ie)), np.zeros(len(io))])
            hits.append(_t_slope(yy, xx) >= 1.645)
        out["b_p7_2"][f"{s:.2f}_of_premium"] = float(np.mean(hits))
    return out


@eda_check(
    link="returns",
    implication="The looks can detect the prior",
    refuted_if="— (the plan's 0.20 rule reads it)",
)
def power_at_prior(ctx):
    pw = getattr(ctx, "pw", None)
    if pw is None:
        pw = ctx.pw = power(ctx)
    a = pw["a_p7_1"][f"{PRIOR_SHARE_1:.2f}_of_premium"]
    b = pw["b_p7_2"][f"{PRIOR_SHARE_2:.2f}_of_premium"]
    nums = {**pw, "p7_1_at_prior": a, "p7_2_at_prior": b}
    if a >= POWER_LINE and b >= POWER_LINE:
        return Outcome(
            "holds", nums, "both looks detect their prior at least 0.20 of the time"
        )
    if a < POWER_LINE and b < POWER_LINE:
        return Outcome(
            "refuted",
            nums,
            "neither look detects its prior 0.20 of the time: both stay unspent",
        )
    return Outcome(
        "undecided", nums, "one look clears 0.20 at its prior, the other does not"
    )


@eda_check(
    link="failure:vol_spike",
    implication="Surprise releases move the index far beyond the priced move",
    refuted_if="— (descriptive)",
)
def surprise_and_crash_legs(ctx):
    ev = events(ctx, cutoff())
    reg = ev["reg_vol_spike"]
    nums = {
        "share_events_in_vol_spike": float(reg.mean()),
        "implied_move_inside_bp": float(ev.loc[reg == 1, "implied_move_bp"].mean()),
        "implied_move_outside_bp": float(ev.loc[reg == 0, "implied_move_bp"].mean()),
    }
    for mo, name in CRASH_MONTHS.items():
        x = ev[ev["t"].dt.strftime("%Y-%m") == mo]
        nums[name] = [
            {
                "t": str(r.t.date()),
                "type": r.event_type,
                "implied_move_bp": round(float(r.implied_move_bp), 1),
            }
            for r in x.itertuples()
        ]
    from knowledge.shared.eda.events import load_events

    anc = load_events()
    anc = anc[(anc["date"] >= "2010-07-01") & (anc["date"] <= cutoff())]
    days = set(ev["t"])
    nums["anchors_on_or_after_release"] = [
        {"anchor": a.name, "date": str(a.date.date())}
        for a in anc.itertuples()
        if a.date in days or (a.date - pd.offsets.BDay(1)) in days
    ]
    if nums["implied_move_inside_bp"] > nums["implied_move_outside_bp"]:
        return Outcome(
            "holds",
            nums,
            "the priced move is larger inside vol_spike: the market prices the stress",
        )
    return Outcome("undecided", nums, "the priced move is not larger inside vol_spike")


@eda_check(
    link="failure:high_vol",
    implication="In high vol every release moves the index more",
    refuted_if="— (descriptive)",
)
def high_vol_events(ctx):
    ev = events(ctx, cutoff())
    x, reg = ev["iv_premium_pts"], ev["reg_high_vol"]
    nums = {
        "share_events_inside": float(reg.mean()),
        "iv_premium_inside_pts": float(x[reg == 1].mean()),
        "iv_premium_outside_pts": float(x[reg == 0].mean()),
    }
    if nums["iv_premium_inside_pts"] <= nums["iv_premium_outside_pts"]:
        return Outcome("holds", nums, "the event premium is not larger in high vol")
    return Outcome("undecided", nums, "the event premium is larger in high vol")


@eda_check(
    link="failure:equity_bear",
    implication="In bear markets releases are read for recession",
    refuted_if="— (descriptive)",
)
def bear_events(ctx):
    ev = events(ctx, cutoff())
    x, reg = ev["iv_premium_pts"], ev["reg_equity_bear"]
    share = float(reg.mean())
    nums = {
        "share_events_inside": share,
        "iv_premium_inside_pts": float(x[reg == 1].mean())
        if (reg == 1).any()
        else None,
        "iv_premium_outside_pts": float(x[reg == 0].mean()),
    }
    if 0.02 <= share <= 0.15:
        return Outcome("holds", nums, "2% to 15% of events in a bear market")
    return Outcome("undecided", nums, "outside 2% to 15%")


@eda_check(
    link="failure:post_2021",
    implication="Short-dated selling after 2021 compresses the event premium",
    refuted_if="— (descriptive)",
)
def crowding_events(ctx):
    ev = events(ctx, cutoff())
    by = {}
    for k, (a, b) in PERIODS.items():
        x = ev[(ev["t"] >= a) & (ev["t"] <= b)]
        by[k] = {
            "events": int(len(x)),
            "iv_premium_pts": float(x["iv_premium_pts"].mean()),
            "implied_move_bp": float(x["implied_move_bp"].mean()),
        }
    nums = {"by_period": by}
    if by["2022-2025-09"]["iv_premium_pts"] < by["2017-2021"]["iv_premium_pts"]:
        return Outcome("holds", nums, "the event premium is smaller after 2021")
    return Outcome("undecided", nums, "the event premium is not smaller after 2021")


@eda_check(
    link="failure:moved",
    implication="A release moved or cancelled after the trade is set",
    refuted_if="— (descriptive)",
)
def moved_releases(ctx):
    from alpha_research.quant_data.lake import scan

    ev = scan(
        kind="events",
        universe="us_macro",
        provider="official",
        start="2010-07-01",
        end=str(cutoff().date()),
        filters={"event": ["FOMC", "CPI", "NFP"]},
    )
    d = pd.to_datetime(ev["reference_date"])
    if d.dt.tz is not None:
        d = d.dt.tz_localize(None)
    ev["day"] = d.dt.normalize()
    sched = ev[ev["scheduled"].astype(bool)]
    have = set(ctx.df["t"])
    miss = sched[~sched["day"].isin(have)]
    nums = {
        "scheduled_releases": int(len(sched)),
        "unscheduled_rows": int((~ev["scheduled"].astype(bool)).sum()),
        "scheduled_without_expiry": miss.groupby("event").size().to_dict(),
        "without_expiry_by_year": miss.groupby(miss["day"].dt.year).size().to_dict(),
        "2013_10_releases": sched[sched["day"].dt.strftime("%Y-%m") == "2013-10"][
            ["event", "day"]
        ]
        .astype(str)
        .to_dict("records"),
        "2020_03_releases": ev[ev["day"].dt.strftime("%Y-%m") == "2020-03"][
            ["event", "day", "scheduled"]
        ]
        .astype(str)
        .to_dict("records"),
    }
    return Outcome("holds", nums, "listed (descriptive)")


# ---------------------------------------------------------------- panels


def panel_p1(ctx) -> dict:
    df = ctx.df
    o = df[df["status"] == "ok"]
    return {
        "days": int(len(df)),
        "status_by_kind": df.groupby(["is_event", "status"])
        .size()
        .rename(lambda x: str(x))
        .to_dict(),
        "events_by_type": o[o["is_event"] == 1]["event_type"].value_counts().to_dict(),
        "events_by_year": o[o["is_event"] == 1]
        .groupby(o["t"].dt.year)
        .size()
        .to_dict(),
        "ordinary_by_year": o[o["is_event"] == 0]
        .groupby(o["t"].dt.year)
        .size()
        .to_dict(),
        "ordinary_by_weekday": o[o["is_event"] == 0]["t"]
        .dt.day_name()
        .value_counts()
        .to_dict(),
        "parent_chosen": o["parent"].value_counts().to_dict(),
        "forward_source": o["forward_source"].value_counts().to_dict(),
        "iv_fail": int(o["iv"].isna().sum()),
        "strike_dist_bp_abs": o["strike_dist_bp"].abs().describe().round(2).to_dict(),
        "T_days": o["T_days"].round(2).value_counts().head(6).to_dict(),
        "baseline_missing_events": int(
            o[o["is_event"] == 1]["baseline_pts"].isna().sum()
        ),
    }


def es_returns() -> pd.Series:
    from alpha_research.quant_data.futures.continuous import continuous

    x = continuous("ES").series["ratio"]
    return cut(x.pct_change().dropna(), cutoff())


def panel_p4(ctx) -> dict:
    from knowledge.shared.eda.events import load_events, verify_events

    ev = events(ctx, cutoff())
    anc = load_events()
    anc = anc[anc["date"] >= "2010-06-01"]
    ver = verify_events(es_returns(), anc)
    by_year = (
        ev.groupby(ev["t"].dt.year)[["implied_move_bp", "iv_pts", "iv_premium_pts"]]
        .mean()
        .round(2)
    )
    by_type = (
        ev.groupby("event_type")[["implied_move_bp", "iv_pts", "iv_premium_pts"]]
        .mean()
        .round(2)
    )
    return {
        "anchors_verified": int(ver["ok"].sum()),
        "anchors": int(len(ver)),
        "by_year": by_year.to_dict(),
        "by_type": by_type.to_dict(),
        "share_events_in_regime": {c: float(ev[f"reg_{c}"].mean()) for c in REGIMES},
    }


def panel_p8(ctx) -> dict:
    ev = events(ctx, cutoff()).set_index("t")
    others = {
        "vix_level": ev["VIXCLS"],
        "atm_iv_30": ev["iv30_prev"],
        "is_nfp": ev["event_type"].str.contains("NFP").astype(float),
        "is_fomc": ev["event_type"].str.contains("FOMC").astype(float),
    }
    red = P.redundancy_ts(ev["iv_premium_pts"], others)
    days = ev.index
    tf = []
    for d in days:
        fr = pd.date_range(f"{d.year}-{d.month:02d}-01", periods=31, freq="D")
        fr = fr[(fr.month == d.month) & (fr.weekday == 4)]
        tf.append(bool(len(fr) >= 3 and fr[2] - pd.Timedelta(days=4) <= d <= fr[2]))
    bd = pd.bdate_range("2010-06-01", "2025-10-31")
    turn = []
    for d in days:
        m = bd[(bd.year == d.year) & (bd.month == d.month)]
        turn.append(bool(d in set(m[:3]) or d in set(m[-3:])))
    return {
        "redundancy": red.round(3).to_dict(),
        "r2_all": red.attrs.get("r2_all"),
        "share_in_idea075_sessions": 1.0,
        "share_in_idea076_expiry_weeks": float(np.mean(tf)),
        "share_in_idea077_turn_window": float(np.mean(turn)),
    }
