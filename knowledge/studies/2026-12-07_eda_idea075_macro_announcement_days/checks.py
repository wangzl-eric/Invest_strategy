"""IDEA-075 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-07: written by Claude (researcher afml-etf-meta, plan G67) after the plan was committed
(91d13a6) and before any ETF return, VIX value, yield or auction date was read.

The definitions (announcement sessions, availability, the two scores, vol-scaled returns, asset
classes) are fixed in eda_plan.md; this file only codes them. Descriptive rows read second moments
(standard deviations, correlations), VIX and yield changes, never the mean ETF return on
announcement sessions. The P7 rows read the records that ``run_looks.py`` wrote through
``predictive.run_look``.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

from knowledge.shared.eda import panels as P
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import (
    cut,
    cutoff,
    load_etf_panel,
    load_fred,
    load_regimes,
    train_end,
)
from knowledge.shared.eda.predictive import pooled_within
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KINDS = ["FOMC", "CPI", "NFP"]
VOL_TARGET = 0.08 / np.sqrt(252)  # daily
VOL_LOOKBACK = 63
PRIOR_MU = 0.04  # in units of one daily sd of the vol-scaled return (card prior)
COST_BP = 1.0  # a side, the break-even line of score_shape_and_costs
REGIMES = [
    "high_vol",
    "zero_rates",
    "equity_bear",
    "hiking_cycle",
    "qe_expanding",
    "post_2021",
]
N_BOOT = 500
N_DRAWS = 200
SEED = 20261207
LOOKS_FILE = HERE / "p7_looks.json"
START = pd.Timestamp(
    "1999-01-01"
)  # a year of history before the calendar's first event
SCORE_START = pd.Timestamp("2000-01-03")  # the calendar starts 2000-01
FIXED_FROM = pd.Timestamp("2006-01-03")  # news_is_systematic: one fixed set of ETFs
TREASURY = ["SHY", "IEI", "IEF", "TLT", "TIP"]  # IDEA-074's ETFs (P8)

CLASS = {
    **dict.fromkeys(
        "ust_short ust_belly ust_intermediate ust_long ust_strips tips mbs munis us_aggregate".split(),
        "rates",
    ),
    **dict.fromkeys(
        "ig_credit hy_credit em_debt_usd em_local_debt floating_rate bank_loans convertibles preferreds".split(),
        "credit",
    ),
    **dict.fromkeys(
        "gold silver crude_oil copper agriculture broad_commodity natural_gas wheat platinum palladium".split(),
        "commodity",
    ),
}
CLASSES = ["equity", "rates", "credit", "commodity"]


def _core() -> list:
    u = yaml.safe_load((ROOT / "config" / "universe" / "core_etfs.yaml").read_text())
    return [e for e in u["etfs"] if e["role"] == "core"]


UNIVERSE = [e["ticker"] for e in _core()]
CLASS_OF = {e["ticker"]: CLASS.get(e["bucket"], "equity") for e in _core()}


# ---------------------------------------------------------------- inputs


def load_calendar(clock=None) -> dict:
    """Event dates per kind from the lake macro calendar, cut at the clock. FOMC: scheduled only;
    the unscheduled actions are returned apart for the audit."""
    from alpha_research.quant_data.paths import DataLakeConfig
    from alpha_research.quant_data.qconfig import QuantDataSettings

    settings = QuantDataSettings.from_env()
    root = (
        Path(DataLakeConfig(root=settings.data_lake_root).root)
        / "clean/official/events/us_macro/native"
    )
    when = pd.Timestamp(clock) if clock is not None else cutoff()
    out = {}
    for k in KINDS:  # the event kind is the partition folder event=<kind>
        files = sorted((root / f"event={k}").rglob("*.parquet"))
        d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
        d["date"] = pd.to_datetime(d["date"]).dt.tz_localize(None).dt.normalize()
        d = d[d["date"] <= when].sort_values("date")
        if k == "FOMC":
            out["FOMC_unscheduled"] = d[~d["scheduled"].astype(bool)]
            d = d[d["scheduled"].astype(bool)]
        out[k] = d
    return out


def on_sessions(days: pd.Series, sessions: pd.DatetimeIndex) -> pd.Series:
    """1/0 per session: an event on a day the panel lacks moves to the next session."""
    flag = pd.Series(0.0, index=sessions)
    d = pd.DatetimeIndex(days)
    pos = sessions.searchsorted(d.to_numpy())
    pos = pos[(pos < len(sessions)) & (d.to_numpy() >= sessions[0])]
    flag.iloc[np.unique(pos)] = 1.0
    return flag


def vol_scaled(ret: pd.DataFrame) -> pd.DataFrame:
    """r_{i,t} × target / sd_{i,t-1}: the return of a position sized at t-1 to an 8% vol."""
    sd = ret.rolling(VOL_LOOKBACK, min_periods=VOL_LOOKBACK).std()
    return ret * (VOL_TARGET / sd.shift(1))


def fred_on_sessions(fred: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """PIT FRED daily series (keyed by availability, lag 1 business day) moved back to the day
    observed: these rows describe the day, they are not trading inputs."""
    y = fred.copy()
    y.index = y.index - pd.offsets.BDay(1)
    return y.reindex(sessions)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, start=START, clock=clock)
    ret = panel["ret"][UNIVERSE].dropna(how="all")
    sessions = ret.index
    cal = load_calendar(clock)
    days = pd.DataFrame({k: on_sessions(cal[k]["date"], sessions) for k in KINDS})
    days.loc[days.index < SCORE_START] = np.nan  # before the calendar starts: unknown
    ann = days.max(axis=1, skipna=False)
    rv = vol_scaled(ret)
    live_next = rv.shift(-1).notna()
    # s_{i,t} = 1 if session t+1 is an announcement session (known at t: published schedule)
    a_next = ann.shift(-1)
    score = pd.DataFrame(
        np.repeat(a_next.to_numpy()[:, None], len(UNIVERSE), axis=1),
        index=sessions,
        columns=UNIVERSE,
    ).where(live_next)
    f_next = days["FOMC"].shift(-1)
    only_other = (a_next == 1) & (f_next == 0)
    f_score = pd.DataFrame(
        np.repeat(f_next.where(~only_other).to_numpy()[:, None], len(UNIVERSE), axis=1),
        index=sessions,
        columns=UNIVERSE,
    ).where(live_next)
    fred_pit = load_fred(["VIXCLS", "DGS2"], start=START, clock=clock)
    regimes = load_regimes(REGIMES, start=START, clock=clock).reindex(sessions)
    return SimpleNamespace(
        panel=panel,
        ret=ret,
        rv=rv,
        cal=cal,
        days=days,
        ann=ann,
        score=score,
        f_score=f_score,
        fred_pit=fred_pit,
        fred=fred_on_sessions(fred_pit, sessions),
        regimes=regimes,
    )


# ---------------------------------------------------------------- helpers


def _desc(x):
    """The descriptive window: from the calendar's start to the exploratory cutoff."""
    return cut(x, cutoff()).loc[SCORE_START:]


def _train(x):
    return cut(x, train_end()).loc[SCORE_START:]


def _class_cols(c: str) -> list:
    return [t for t in UNIVERSE if CLASS_OF[t] == c]


def _sd_ratio_table(ctx, rng=None) -> dict:
    """Per class and kind: sd of rv on that kind's sessions over sd on non-announcement sessions,
    every ETF-session pooled within the class; bootstrap band over dates."""
    rv = _desc(ctx.rv)
    days = _desc(ctx.days)
    none = days.max(axis=1) == 0
    out = {}
    for c in CLASSES:
        x = rv[_class_cols(c)]
        # per-date sums for a fast date bootstrap
        s1 = x.sum(axis=1).to_numpy()
        s2 = (x**2).sum(axis=1).to_numpy()
        n = x.notna().sum(axis=1).to_numpy()
        out[c] = {}
        for k in KINDS + ["any"]:
            on = (days[k] == 1) if k != "any" else (days.max(axis=1) == 1)

            def ratio(i_on, i_off):
                def sd(idx):
                    N, S1, S2 = n[idx].sum(), s1[idx].sum(), s2[idx].sum()
                    return np.sqrt(S2 / N - (S1 / N) ** 2)

                return float(sd(i_on) / sd(i_off))

            i_on, i_off = np.where(on.to_numpy())[0], np.where(none.to_numpy())[0]
            r = ratio(i_on, i_off)
            band = None
            if rng is not None:
                draws = [
                    ratio(rng.choice(i_on, len(i_on)), rng.choice(i_off, len(i_off)))
                    for _ in range(N_BOOT)
                ]
                band = np.round(np.percentile(draws, [2.5, 97.5]), 3).tolist()
            out[c][k] = {
                "ratio": round(r, 3),
                "band95": band,
                "n_sessions": int(on.sum()),
                "n_pairs": int(n[on.to_numpy()].sum()),
            }
    return out


def _look(look_id: str):
    if not LOOKS_FILE.exists():
        return None
    rows = [
        r for r in json.loads(LOOKS_FILE.read_text()) if r.get("look_id") == look_id
    ]
    return rows[-1] if rows else None


def _look_outcome(look_id: str, can_refute: bool = True) -> Outcome:
    r = _look(look_id)
    if r is None:
        return Outcome("undecided", {}, f"{look_id} not run yet (run_looks.py)")
    nums = {
        k: r.get(k)
        for k in (
            "slope",
            "t",
            "p_value",
            "ic_mean",
            "n",
            "n_dates",
            "n_etfs",
            "bh_adjusted_p",
            "ledger_id",
        )
    }
    slope, p = r.get("slope"), r.get("p_value")
    if slope is not None and p is not None and slope > 0 and p <= 0.05:
        return Outcome("holds", nums, "slope > 0 with one-sided p ≤ 0.05")
    if can_refute and slope is not None and slope <= 0:
        return Outcome("refuted", nums, "slope ≤ 0")
    return Outcome(
        "undecided",
        nums,
        "slope > 0 but p > 0.05"
        if (slope or 0) > 0
        else "slope ≤ 0 (failure-condition read)",
    )


# ---------------------------------------------------------------- checks (plan §2, in order)


@eda_check(
    link="who",
    implication="Announcement sessions carry more risk than other sessions",
    refuted_if="ratio below 1 in every class for every kind",
)
def announcement_risk_is_large(ctx):
    tab = _sd_ratio_table(ctx, np.random.default_rng(SEED))
    ok = (
        tab["rates"]["CPI"]["ratio"] > 1.1
        and tab["rates"]["NFP"]["ratio"] > 1.1
        and tab["equity"]["FOMC"]["ratio"] > 1
        and tab["equity"]["CPI"]["ratio"] > 1
    )
    none_above = all(tab[c][k]["ratio"] < 1 for c in CLASSES for k in KINDS)
    if none_above:
        return Outcome("refuted", tab, "below 1 everywhere")
    return Outcome(
        "holds" if ok else "undecided",
        tab,
        "rates > 1.1 on CPI and payrolls, equity > 1 on FOMC and CPI?",
    )


def _pc_stats(x: np.ndarray) -> tuple:
    c = np.corrcoef(x, rowvar=False)
    lam = np.linalg.eigvalsh(c)
    return float(lam[-1] / lam.sum()), float(lam.sum() ** 2 / (lam**2).sum())


@eda_check(
    link="pressure",
    implication="On announcement sessions the ETFs move together more (the risk is systematic)",
    refuted_if="first-component share lower on announcement sessions, outside the band",
)
def news_is_systematic(ctx):
    rv = _desc(ctx.rv).loc[FIXED_FROM:]
    cols = [c for c in UNIVERSE if rv[c].notna().all()]
    x = rv[cols].to_numpy()
    on = (_desc(ctx.ann).loc[FIXED_FROM:] == 1).to_numpy()
    xo, xf = x[on], x[~on]
    pc_on, pr_on = _pc_stats(xo)
    pc_off, pr_off = _pc_stats(xf)
    rng = np.random.default_rng(SEED)
    diffs = []
    for _ in range(N_BOOT):
        a = _pc_stats(xo[rng.integers(0, len(xo), len(xo))])[0]
        b = _pc_stats(xf[rng.integers(0, len(xf), len(xf))])[0]
        diffs.append(a - b)
    band = np.percentile(diffs, [2.5, 97.5])
    by_class = {}
    for c in CLASSES:
        cc = [t for t in cols if CLASS_OF[t] == c]
        if len(cc) >= 2:
            by_class[c] = {
                "n_etfs": len(cc),
                "pc1_on": round(_pc_stats(xo[:, [cols.index(t) for t in cc]])[0], 3),
                "pc1_off": round(_pc_stats(xf[:, [cols.index(t) for t in cc]])[0], 3),
            }
    nums = {
        "n_etfs": len(cols),
        "sessions_on": int(on.sum()),
        "sessions_off": int((~on).sum()),
        "pc1_share_on": round(pc_on, 3),
        "pc1_share_off": round(pc_off, 3),
        "diff": round(pc_on - pc_off, 3),
        "diff_band95": np.round(band, 3).tolist(),
        "effective_n_on": round(pr_on, 2),
        "effective_n_off": round(pr_off, 2),
        "by_class": by_class,
    }
    if pc_on - pc_off < 0 and band[1] < 0:
        return Outcome("refuted", nums, "lower on announcement sessions")
    return Outcome(
        "holds" if pc_on - pc_off >= 0.03 else "undecided",
        nums,
        "first-component share higher by 0.03 or more?",
    )


@eda_check(
    link="trace",
    implication="VIX rises into the release and falls over it (uncertainty resolved)",
    refuted_if="mean log VIX change over the announcement session ≥ 0 for every kind",
)
def vix_builds_and_resolves(ctx):
    vix = _desc(ctx.fred["VIXCLS"]).dropna()
    dlv = np.log(vix).diff().dropna()
    days = _desc(ctx.days).reindex(dlv.index)
    out = {}
    for k in KINDS:
        ev = days[k].fillna(0)
        pre = ev.shift(-1).fillna(0)  # the session before an announcement session
        X = np.column_stack([np.ones(len(dlv)), ev.to_numpy(), pre.to_numpy()])
        fit = ols_hac(dlv.to_numpy(), X, lags=5)
        b, se = np.asarray(fit["beta"]), np.asarray(fit["se"])
        out[k] = {
            "event_session_pct": round(100 * float(b[1]), 3),
            "event_t": round(float(b[1] / se[1]), 2),
            "pre_session_pct": round(100 * float(b[2]), 3),
            "pre_t": round(float(b[2] / se[2]), 2),
            "n_events": int(ev.sum()),
        }
    out["n_sessions"] = len(dlv)
    if all(out[k]["event_session_pct"] >= 0 for k in KINDS):
        return Outcome("refuted", out, "no fall over any kind of announcement")
    ok = out["FOMC"]["event_t"] <= -2 and out["FOMC"]["pre_t"] > -2
    return Outcome(
        "holds" if ok else "undecided", out, "FOMC fall with t ≤ −2, no fall before?"
    )


@eda_check(
    link="returns",
    implication="The announcement score times each ETF's next-session vol-scaled return (P7-1)",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_1_all_announcements(ctx):
    return _look_outcome("P7-1")


@eda_check(
    link="returns",
    implication="The same for scheduled FOMC sessions against no-announcement sessions (P7-2)",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_2_fomc(ctx):
    return _look_outcome("P7-2")


@eda_check(
    link="failure:post_2021",
    implication="The all-announcement read in 2015–2021 (P7-3)",
    refuted_if="— (a smaller or zero slope is the failure condition)",
    tier="predictive",
)
def p7_3_since_2015(ctx):
    return _look_outcome("P7-3", can_refute=False)


@eda_check(
    link="returns",
    implication="The score is tradable: few switches a year, effect per session above costs",
    refuted_if="break-even below 1 bp a side in every ETF",
)
def score_shape_and_costs(ctx):
    a = _desc(ctx.ann).dropna()
    runs = (a.diff().fillna(a.iloc[0]) == 1) & (a == 1)
    per_year = runs.groupby(a.index.year).sum()
    share = _desc(ctx.score).mean()
    sd_bp = _desc(ctx.ret).rolling(VOL_LOOKBACK).std().median() * 1e4
    be = 0.5 * PRIOR_MU * sd_bp  # break-even cost per side, bp
    by_class = {}
    for c in CLASSES:
        cc = _class_cols(c)
        by_class[c] = {
            "n": len(cc),
            "above_1bp": int((be[cc] > COST_BP).sum()),
            "breakeven_bp_median": round(float(be[cc].median()), 2),
            "breakeven_bp_min_max": [
                round(float(be[cc].min()), 2),
                round(float(be[cc].max()), 2),
            ],
        }
    nums = {
        "share_score_1_median": round(float(share.median()), 3),
        "share_score_1_min_max": [
            round(float(share.min()), 3),
            round(float(share.max()), 3),
        ],
        "round_trips_per_year_median": float(per_year.loc[2001:2024].median()),
        "round_trips_per_year_min_max": [
            int(per_year.loc[2001:2024].min()),
            int(per_year.loc[2001:2024].max()),
        ],
        "back_to_back_sessions": int(((a == 1) & (a.shift(1) == 1)).sum()),
        "prior_effect_bp_at_8pct_target": round(PRIOR_MU * VOL_TARGET * 1e4, 2),
        "breakeven_by_class": by_class,
    }
    if (be <= COST_BP).all():
        return Outcome("refuted", nums, "break-even below 1 bp a side everywhere")
    eq = by_class["equity"]
    return Outcome(
        "holds" if eq["above_1bp"] > eq["n"] / 2 else "undecided",
        nums,
        "break-even above 1 bp a side for most equity ETFs?",
    )


def _power_t(score: pd.DataFrame, rv: pd.DataFrame, mask, rng, plant: bool) -> float:
    perm = rv.to_numpy()[rng.integers(0, len(rv), len(rv))]
    r = pd.DataFrame(perm, index=rv.index, columns=rv.columns).where(mask)
    if plant:
        # the score at t-1 sets the mean of r_t: plant μ on announcement sessions
        r = r + score.shift(1).fillna(0.0) * PRIOR_MU * VOL_TARGET
    return pooled_within(score, r.shift(-1), 1)["t"]


@eda_check(
    link="returns",
    implication="The P7 reads can detect the prior effect (0.04 sd per announcement session)",
    refuted_if="detection below 0.2",
)
def power_at_prior(ctx):
    rv = _train(ctx.rv)
    score = _train(ctx.score).reindex(rv.index)
    mask = rv.notna()
    rng = np.random.default_rng(SEED)
    null = np.array([_power_t(score, rv, mask, rng, False) for _ in range(N_DRAWS)])
    planted = np.array([_power_t(score, rv, mask, rng, True) for _ in range(N_DRAWS)])
    z = 1.6449
    det = float((planted > z).mean())
    nums = {
        "sample": f"{rv.index[0].date()} to {rv.index[-1].date()}",
        "n_dates": len(rv),
        "draws": N_DRAWS,
        "null_t_p5_p50_p95": np.round(np.percentile(null, [5, 50, 95]), 2).tolist(),
        "null_reject_rate": round(float((null > z).mean()), 3),
        "planted_t_p5_p50_p95": np.round(
            np.percentile(planted, [5, 50, 95]), 2
        ).tolist(),
        "detection_P7_1": round(det, 3),
    }
    (HERE / "data").mkdir(exist_ok=True)
    np.save(HERE / "data" / "power_draws.npy", np.stack([null, planted]))
    if det < 0.2:
        return Outcome("refuted", nums, "the looks cannot see the prior effect")
    return Outcome(
        "holds" if det >= 0.5 else "undecided", nums, "detection at one-sided 5%"
    )


@eda_check(
    link="failure:high_vol",
    implication="Release-day noise swamps the premium when volatility is high",
    refuted_if="— (descriptive)",
)
def noise_in_high_vol(ctx):
    ret = _desc(ctx.ret)
    on = _desc(ctx.ann) == 1
    hv = _desc(ctx.regimes["high_vol"]).reindex(ret.index) == 1
    out = {}
    for c in CLASSES:
        x = ret[_class_cols(c)]
        sd_in = float(np.nanstd(x[on & hv].to_numpy()))
        sd_out = float(np.nanstd(x[on & ~hv].to_numpy()))
        med = float(np.nanmedian(x.rolling(VOL_LOOKBACK).std().to_numpy()))
        out[c] = {
            "sd_in_bp": round(sd_in * 1e4, 1),
            "sd_out_bp": round(sd_out * 1e4, 1),
            "ratio": round(sd_in / sd_out, 2),
            "prior_effect_share_of_sd_in": round(PRIOR_MU * med / sd_in, 4),
            "prior_effect_share_of_sd_out": round(PRIOR_MU * med / sd_out, 4),
        }
    out["announcement_sessions_in_high_vol"] = int((on & hv).sum())
    r = out["equity"]["ratio"]
    return Outcome(
        "holds" if 1.5 <= r <= 2.5 else "undecided", out, "equity ratio 1.5 to 2.5?"
    )


@eda_check(
    link="failure:zero_rates",
    implication="At the zero lower bound FOMC decisions move short rates less",
    refuted_if="— (descriptive)",
)
def fomc_news_at_zlb(ctx):
    y = _desc(ctx.fred["DGS2"]).ffill(limit=3)
    dy = y.diff().abs()
    days = _desc(ctx.days).reindex(dy.index)
    zr = _desc(ctx.regimes["zero_rates"]).reindex(dy.index) == 1
    fomc, none = days["FOMC"] == 1, days.max(axis=1) == 0
    rng = np.random.default_rng(SEED)

    def ratio(sel):
        a, b = dy[fomc & sel].dropna().to_numpy(), dy[none & sel].dropna().to_numpy()
        r = float(np.median(a) / np.median(b)) if np.median(b) > 0 else float("nan")
        draws = [
            np.median(rng.choice(a, len(a)))
            / max(np.median(rng.choice(b, len(b))), 1e-9)
            for _ in range(N_BOOT)
        ]
        return {
            "ratio": round(r, 2),
            "band95": np.round(np.percentile(draws, [2.5, 97.5]), 2).tolist(),
            "median_abs_bp_fomc": round(float(np.median(a)) * 100, 2),
            "median_abs_bp_none": round(float(np.median(b)) * 100, 2),
            "n_fomc": len(a),
        }

    out = {"inside_zero_rates": ratio(zr), "outside_zero_rates": ratio(~zr)}
    ok = out["inside_zero_rates"]["ratio"] < out["outside_zero_rates"]["ratio"]
    return Outcome("holds" if ok else "undecided", out, "lower inside zero_rates?")


@eda_check(
    link="failure:equity_bear",
    implication="Part of the sample sits in equity bear markets",
    refuted_if="— (descriptive)",
)
def bear_share(ctx):
    on = _train(ctx.ann) == 1
    reg = _train(ctx.regimes).reindex(on.index)
    out = {
        r: {
            "share_of_announcement_sessions": round(float(reg.loc[on, r].mean()), 3),
            "share_of_all_sessions": round(float(reg[r].mean()), 3),
        }
        for r in ["equity_bear", "high_vol"]
    }
    s = out["equity_bear"]["share_of_announcement_sessions"]
    return Outcome("holds" if 0.10 <= s <= 0.25 else "undecided", out, "10% to 25%?")


@eda_check(
    link="failure:asset_class",
    implication="Whether announcement risk reaches bonds, credit and commodities at all",
    refuted_if="— (descriptive)",
)
def risk_by_class(ctx):
    tab = _sd_ratio_table(ctx)
    pairs = {c: tab[c]["any"]["n_pairs"] for c in CLASSES}
    tot = sum(pairs.values())
    out = {
        "sd_ratio": {c: {k: tab[c][k]["ratio"] for k in KINDS} for c in CLASSES},
        "pair_share": {c: round(pairs[c] / tot, 3) for c in CLASSES},
    }
    ok = min(tab["rates"]["CPI"]["ratio"], tab["rates"]["NFP"]["ratio"]) > 1.1
    return Outcome(
        "holds" if ok else "undecided", out, "rates react to CPI and payrolls?"
    )


# ---------------------------------------------------------------- standard panels


def _idea074():
    path = HERE.parent / "2026-12-07_eda_idea074_treasury_auction_cycle" / "checks.py"
    spec = importlib.util.spec_from_file_location("idea074_checks", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def panel_p1(ctx) -> dict:
    cal = ctx.cal
    sessions = ctx.ret.index
    per_year = {
        k: cal[k].groupby(cal[k]["date"].dt.year).size().to_dict() for k in KINDS
    }
    moved = {
        k: int((~pd.DatetimeIndex(cal[k]["date"]).isin(sessions)).sum()) for k in KINDS
    }
    hours = {
        k: pd.to_datetime(cal[k]["event_at"])
        .dt.tz_convert("America/New_York")
        .dt.strftime("%H:%M")
        .value_counts()
        .to_dict()
        for k in KINDS
    }
    weekday = {k: cal[k]["date"].dt.day_name().value_counts().to_dict() for k in KINDS}
    dom = {
        k: pd.cut(cal[k]["date"].dt.day, [0, 7, 14, 21, 31])
        .value_counts()
        .sort_index()
        .rename(str)
        .to_dict()
        for k in KINDS
    }
    a = _desc(ctx.ann)
    aud = P.audit({"ret": _desc(ctx.ret)}, score=a.to_frame("announcement_next"))
    return {
        "calendar": {
            "n": {k: len(cal[k]) for k in KINDS},
            "duplicates": {k: int(cal[k]["date"].duplicated().sum()) for k in KINDS},
            "fomc_unscheduled": len(cal["FOMC_unscheduled"]),
            "per_year": per_year,
            "moved_to_next_session": moved,
            "release_time_et": hours,
            "weekday": weekday,
            "day_of_month": dom,
        },
        "ret_coverage": aud["inputs"]["ret"]["coverage"],
        "ret_duplicates": aud["inputs"]["ret"]["duplicates"],
        "ret_sentinels": aud["inputs"]["ret"]["sentinels"],
        "score_share_1": round(float(a.mean()), 4),
        "score_acf": P.acf(a.dropna(), lags=(1, 2, 5, 21)).round(3).to_dict(),
        "announcement_weekday_share": a[a == 1]
        .groupby(a[a == 1].index.day_name())
        .size()
        .div(int((a == 1).sum()))
        .round(3)
        .to_dict(),
    }


def panel_p4(ctx) -> dict:
    from knowledge.shared.eda import events as E

    a = _desc(ctx.ann)
    reg = _desc(ctx.regimes).reindex(a.index)
    on = a == 1
    by_regime = {
        r: {
            "share_of_announcement_sessions": round(float(reg.loc[on, r].mean()), 3),
            "share_of_all_sessions": round(float(reg[r].mean()), 3),
        }
        for r in REGIMES
    }
    ev = E.load_events()
    ev = ev[pd.to_datetime(ev["date"]) >= SCORE_START]
    in_event = {}
    for _, row in ev.iterrows():
        d0 = pd.Timestamp(row["date"])
        w = a.loc[d0 - pd.Timedelta(days=7) : d0 + pd.Timedelta(days=7)]
        in_event[row["name"]] = int((w == 1).sum())
    days = _desc(ctx.days)
    yearly = days.groupby(days.index.year).sum().astype(int).to_dict(orient="index")
    rv = _desc(ctx.rv)[_class_cols("equity")]
    sd_on = rv[on].groupby(rv[on].index.year).apply(lambda x: np.nanstd(x.to_numpy()))
    sd_off = (
        rv[~on].groupby(rv[~on].index.year).apply(lambda x: np.nanstd(x.to_numpy()))
    )
    return {
        "announcement_share_by_regime": by_regime,
        "announcements_within_7d_of_event": in_event,
        "announcement_sessions_per_year": yearly,
        "equity_sd_ratio_by_year": (sd_on / sd_off).round(3).to_dict(),
    }


def panel_p8(ctx) -> dict:
    sessions = _desc(ctx.ann).index
    a_next = ctx.ann.shift(-1).reindex(sessions)
    f_next = ctx.f_score.iloc[:, 0].reindex(sessions)
    month = sessions.to_period("M")
    pos = pd.Series(1, index=sessions).groupby(month).cumcount()
    n_m = pd.Series(1, index=sessions).groupby(month).transform("size")
    # the next session is one of the last 3 or first 2 of a month (score at t is about r_{t+1})
    month_end_next = ((pos >= n_m - 4) | (pos <= 0)).astype(float)
    nxt = pd.Series(sessions[1:].append(pd.DatetimeIndex([pd.NaT])), index=sessions)
    third_fri = (nxt.dt.dayofweek == 4) & nxt.dt.day.between(15, 21)
    others = {
        "month_end_next": month_end_next,
        "opex_friday_next": third_fri.astype(float),
        "monday_next": (nxt.dt.dayofweek == 0).astype(float),
        "friday_next": (nxt.dt.dayofweek == 4).astype(float),
    }
    m74 = _idea074()
    auctions = m74.load_auctions()
    ret74 = ctx.ret[TREASURY].reindex(sessions)
    cyc = m74.cycle_score(auctions, ret74)
    for e in TREASURY:
        others[f"auction_pre_{e}"] = (cyc[e] == -1).astype(float).where(cyc[e].notna())
        others[f"auction_post_{e}"] = (cyc[e] == 1).astype(float).where(cyc[e].notna())
    out = {}
    for name, s in [("announcement", a_next), ("fomc", f_next)]:
        red = P.redundancy_ts(s, others)
        on = s == 1
        out[name] = {
            "corr_level": red["corr_level"].round(3).to_dict(),
            "r2_all": round(float(red.attrs.get("r2_all", float("nan"))), 3),
            "share_of_score_1_also_in": {
                k: round(float(v[on].mean()), 3) for k, v in others.items()
            },
            "base_rate": {k: round(float(v.mean()), 3) for k, v in others.items()},
        }
    d = _desc(ctx.days)
    out["kinds_overlap"] = {
        "FOMC_and_CPI": int(((d["FOMC"] == 1) & (d["CPI"] == 1)).sum()),
        "FOMC_and_NFP": int(((d["FOMC"] == 1) & (d["NFP"] == 1)).sum()),
        "CPI_and_NFP": int(((d["CPI"] == 1) & (d["NFP"] == 1)).sum()),
    }
    return out


def hold_counts() -> dict:
    """DX38: how many of the 104 carry the 30-day hold, counts only (never names).

    Totals only, never one count per asset class: a class count of 0, or of the whole class,
    would say which ETFs carry the hold (2026-12-07, G69).
    """
    try:
        from core.universe import TradableRegistry

        reg = TradableRegistry.load()
        if not reg.available:
            return {"available": False}
        holds = reg.hold_map(UNIVERSE)
        eq_comm = [t for t in UNIVERSE if CLASS_OF[t] in ("equity", "commodity")]
        return {
            "available": True,
            "free": len(UNIVERSE) - len(holds),
            "with_hold": len(holds),
            "free_of_the_equity_and_commodity": sum(t not in holds for t in eq_comm),
            "equity_and_commodity": len(eq_comm),
        }
    except Exception as exc:  # noqa: BLE001 — reported, not raised
        return {"available": False, "error": type(exc).__name__}
