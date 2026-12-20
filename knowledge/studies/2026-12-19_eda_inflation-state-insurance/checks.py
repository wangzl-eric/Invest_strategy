"""IDEA-104 EDA (G168): the checks of eda_plan.md §2 on the markets already seen in G160 (US, DE, UK, JP).

Description only. These four markets were read in G160 (US daily 1963-2021; DE, UK, JP monthly), so nothing here is
independent evidence: the checks cut data already summarised by state and by link of the chain. The independent
evidence is the two P7 looks on unseen markets (``p7_looks.py``), run once after the owner's data sign-off (DX152).

Code is imported, not copied (plan §0):
- US: G160 ``run_state.py`` (G164 daily sleeve and 60/40 proxy, 252-session correlation on FRED availability dates).
- DE, UK, JP: G160 ``run_abroad.py`` (OECD MEI via FRED, 36-month correlation, data for month m used from m + 2).
Before anything new, each market reproduces G160's saved returns (H1-2v, the 12-month vote alone, both votes, plain).
New here: H1-12, the card's rule with the 12-month vote alone in state 1.

Train sandbox (DX136): to 2021-12-31, nothing later is read. Each context build is logged in ``sandbox_log.jsonl``.
Run: ``python -m knowledge.shared.eda run knowledge/studies/2026-12-19_eda_inflation-state-insurance``.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
G160 = HERE.parent / "2026-12-19_sandbox_bond-state"
LOG = HERE / "sandbox_log.jsonl"
END = "2021-12-31"
SEEN = ("US", "DE", "GB", "JP")
NAMES = {"US": "美国", "DE": "德国", "GB": "英国", "JP": "日本"}
MIN_STATE1_MONTHS = 24  # a market "has state-1 data" (plan §2 "markets with state-1 data") with at least two years
BOOKS = (
    "h1_12",
    "h1_2v",
    "d12",
    "both",
)  # H1-12, H1-2v, 12-month vote alone (D_12), both votes always (IDEA-103)


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


M = _load("g160_run_state", G160 / "run_state.py")
A = _load("g160_run_abroad", G160 / "run_abroad.py")
D, C, R = M.D, M.C, M.R


def _f(x, k=4):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def log(event: str, **kw):
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G168", "event": event,
           "trial": False, "counted_look": False}  # fmt: skip
    rec.update(kw)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def monthly(x: pd.Series) -> pd.Series:
    m = (1 + x).groupby(x.index.to_period("M")).prod() - 1
    m.index = m.index.to_timestamp()
    return m


def _last_by_month(x: pd.Series) -> pd.Series:
    m = x.groupby(x.index.to_period("M")).last()
    m.index = m.index.to_timestamp()
    return m


def _close(a: pd.Series, b: pd.Series) -> bool:
    b = b.reindex(a.index)
    return bool(
        np.allclose(a.to_numpy(), b.to_numpy(), atol=1e-8, equal_nan=True)
    )  # saved at 8 decimals


# ---------------------------------------------------------------- markets


def us_market() -> SimpleNamespace:
    """US daily books (G160's machinery), then a monthly frame: book returns, legs, state and vote in force."""
    ctx = C.build_context()
    j = D.market_frame(ctx)
    idx = j.index
    bk, _, _ = R.proxy_tables(ctx, ctx.sc)
    start = bk.index[0]
    jj = j.loc[start:]
    plain = D.book_6040(j, None, 0, 0).loc[start:]
    f = M.full_frame(ctx)
    rho = M.on_avail(M.rho_daily(f, 252), ctx.r10.index)
    st = (rho > 0).astype(float).where(rho.notna())
    lv, sv = M.votes(ctx.r10, "ret")

    def h1(s):
        s_st = st.reindex(s.index)
        return s.where(s_st.isna() | (s_st > 0), 1.0)

    scores = {"h1_12": h1(lv.dropna()), "h1_2v": h1((0.5 * lv + 0.5 * sv).dropna()),
              "d12": D.score_returns(ctx.r10, 252, None), "both": D.score_returns(ctx.r10, 252, 21)}  # fmt: skip
    daily, pos = {"plain": plain}, {}
    for k, sc in scores.items():
        p = D.positions(sc, idx)
        for rule in "AB":
            pos[f"{k}_{rule}"] = p[rule].loc[start:]
            daily[f"{k}_{rule}"] = D.book_6040(jj, pos[f"{k}_{rule}"], *M.NET)
    g = pd.read_csv(
        G160 / "results" / "post_hoc_h1_daily.csv.gz", index_col=0, parse_dates=True
    )
    s = pd.read_csv(
        G160 / "results" / "state_daily.csv.gz", index_col=0, parse_dates=True
    )
    repro = {"h1_2v_A": _close(daily["h1_2v_A"], g["h1_corr252_A"]), "h1_2v_B": _close(daily["h1_2v_B"], g["h1_corr252_B"]),
             "d12_A": _close(daily["d12_A"], s["D_12_A"]), "both_A": _close(daily["both_A"], s["D_A"]),
             "plain": _close(daily["plain"], s["plain"])}  # fmt: skip
    me = pd.DataFrame({k: monthly(v) for k, v in daily.items()})
    me["eq"], me["bd"] = monthly(jj["eq"]), monthly(jj["bd"])
    # in force during month m: the last state and vote known before month m starts
    me["state"] = _last_by_month(st).shift(1).reindex(me.index)
    me["L"] = _last_by_month(lv).shift(1).reindex(me.index)
    me["rho"] = _last_by_month(rho).reindex(me.index)
    y = ctx.y_me.copy()
    y.index = y.index.to_period("M").to_timestamp()
    me["y"] = y.reindex(me.index)
    reg = ctx.reg  # G157's dating of US bond legs (month-end DGS10, 0.75 pp zigzag)
    summ = {k: D.summarize(v, plain) for k, v in daily.items()}
    return SimpleNamespace(code="US", me=me, daily=daily, pos=pos, reg=reg, repro=repro, freq="daily",
                           daily_metrics={k: {"calmar": v["calmar"], "max_dd": v["max_dd"]} for k, v in summ.items()},
                           sample=[str(start.date()), str(jj.index[-1].date())])  # fmt: skip


def foreign_market(code: str) -> SimpleNamespace:
    """DE, GB, JP monthly (G160's run_abroad): data for reference month m acts in month m + 2."""
    cn, *ids = A.COUNTRIES[code]
    f = A.load_country(ids)
    r = A.returns(f, ids)
    sc = A.scores(r)
    lv = np.sign(np.log1p(r["bd"]).rolling(12).sum())
    sc["h1_12"] = lv.where(sc["state"] > 0, 1.0).where(sc["long12"].notna())
    lag = A.USE_LAG_MONTHS
    start = sc["rule"].dropna().index[0] + pd.offsets.MonthBegin(lag)
    rr = r.loc[start:]
    books, pos = {"plain": A.book(rr, None, "A")}, {}
    for k, src in (
        ("h1_12", "h1_12"),
        ("h1_2v", "h1"),
        ("d12", "long12"),
        ("both", "both"),
    ):
        for rule in "AB":
            books[f"{k}_{rule}"] = A.book(r, sc[src], rule).loc[start:]
            s = sc[src].shift(lag)
            x = (s > 0).astype(float).where(s.notna()) if rule == "A" else s
            pos[f"{k}_{rule}"] = x.reindex(rr.index)
    g = pd.read_csv(
        G160 / "results" / "abroad_monthly.csv", index_col=0, parse_dates=True
    )
    repro = {k: _close(books[k], g[f"{code}_{c}"])
             for k, c in (("h1_2v_A", "h1_A"), ("h1_2v_B", "h1_B"), ("d12_A", "long12_A"), ("both_A", "both_A"),
                          ("plain", "plain"))}  # fmt: skip
    me = pd.DataFrame(books)
    me["eq"], me["bd"] = rr["eq"], rr["bd"]
    me["state"] = sc["state"].shift(lag).reindex(me.index)
    me["L"] = lv.shift(lag).reindex(me.index)
    me["rho"] = sc["rho"].reindex(me.index)
    me["y"] = f[ids[0]].reindex(me.index)
    reg = C.date_regimes(
        f[ids[0]].loc[start:].dropna()
    )  # the same zigzag rule as the US, on monthly average yields
    return SimpleNamespace(code=code, me=me, daily=None, pos=pos, reg=reg, repro=repro, freq="monthly",
                           sample=[str(start.date())[:7], str(rr.index[-1].date())[:7]], series=ids)  # fmt: skip


def build_context(clock=None):
    mk = {"US": us_market(), **{c: foreign_market(c) for c in ("DE", "GB", "JP")}}
    bad = {c: [k for k, ok in m.repro.items() if not ok] for c, m in mk.items()}
    bad = {c: v for c, v in bad.items() if v}
    log("eda_context", what="seen markets US, DE, GB, JP: G160 returns reproduced, H1-12 added (new)",
        reproduced=not bad, failed=bad)  # fmt: skip
    if bad:
        raise SystemExit(f"G160 does not reproduce: {bad}")
    return SimpleNamespace(mk=mk, m={c: v.me for c, v in mk.items()})


def state1_markets(ctx) -> list:
    return [c for c in SEEN if int((ctx.m[c]["state"] == 1).sum()) >= MIN_STATE1_MONTHS]


def _gap(me, k):
    return (me[f"{k}"] - me["plain"]).dropna()


def _years(n_months):
    return n_months / 12.0


# ---------------------------------------------------------------- §2 checks


@eda_check(link="who", implication="In state 1 a 60/40's bad months are bad on both legs",
           refuted_if="the shares are within 10 points of each other in 2 of 3 markets with state-1 data")  # fmt: skip
def both_legs_lose(ctx):
    out, close, ok = {}, [], []
    for c in SEEN:
        me = ctx.m[c].dropna(subset=["plain", "state"])
        worst = me[me["plain"] <= me["plain"].quantile(0.10)]
        row = {}
        for s in (0, 1):
            w = worst[worst["state"] == s]
            row[f"state{s}"] = {
                "months": len(w),
                "share_bond_down": _f((w["bd"] < 0).mean(), 3) if len(w) else None,
            }
        out[c] = row
    for c in state1_markets(ctx):
        s0, s1 = (
            out[c]["state0"]["share_bond_down"],
            out[c]["state1"]["share_bond_down"],
        )
        if s0 is None or s1 is None:
            continue
        if abs(s1 - s0) < 0.10:
            close.append(c)
        if s1 >= 0.60 and s0 <= 0.40:
            ok.append(c)
    status = (
        "refuted" if len(close) >= 2 else ("holds" if len(ok) >= 2 else "undecided")
    )
    out["within_10_points"], out["as_expected"] = close, ok
    return Outcome(status, out, "share of the 60/40's worst 10% of months with the sleeve's excess return also < 0, "
                   "by the state in force; markets with state-1 data: " + ", ".join(state1_markets(ctx)))  # fmt: skip


def _up_legs(ctx, c):
    me = ctx.m[c]
    out = []
    for x in ctx.mk[c].reg["legs"]:
        if x["kind"] != "up":
            continue
        t0 = pd.Period(x["from"]) + 1
        s = me["state"].get(t0.to_timestamp(), np.nan)
        if not np.isfinite(s):
            continue
        out.append({"market": c, "start": str(t0), "months": x["months"], "rise_pp": x["change_pp"], "state": int(s),
                    "persistent": x["label"] == "persistent_bear"})  # fmt: skip
    return out


@eda_check(link="pressure", implication="Bond sell-offs started in state 1 last longer and go further",
           refuted_if="state-1 legs no longer than state-0 legs")  # fmt: skip
def bond_bear_persistence(ctx):
    legs = [leg for c in SEEN for leg in _up_legs(ctx, c)]
    d = pd.DataFrame(legs)
    by = {}
    for s in (0, 1):
        x = d[d["state"] == s]
        by[f"state{s}"] = {"legs": len(x), "mean_months": _f(x["months"].mean(), 1), "median_months": _f(x["months"].median(), 1),
                           "mean_rise_pp": _f(x["rise_pp"].mean(), 2), "persistent_share": _f(x["persistent"].mean(), 2)}  # fmt: skip
    per = {c: {f"state{s}": {"legs": int(((d.market == c) & (d.state == s)).sum()),
                             "mean_months": _f(d[(d.market == c) & (d.state == s)]["months"].mean(), 1)} for s in (0, 1)}
           for c in SEEN}  # fmt: skip
    m0, m1 = by["state0"]["mean_months"], by["state1"]["mean_months"]
    r0, r1 = by["state0"]["mean_rise_pp"], by["state1"]["mean_rise_pp"]
    status = (
        "undecided"
        if m0 is None or m1 is None
        else ("refuted" if m1 <= m0 else ("holds" if r1 > r0 else "undecided"))
    )
    return Outcome(status, {"pooled": by, "by_market": per, "legs": legs},
                   "rising-yield legs of G157's 0.75 pp zigzag, by the state in force in the leg's first month, pooled "
                   "over US, DE, UK, JP (UK and JP on monthly average yields)")  # fmt: skip


def _vr_within(bd: pd.Series, state: pd.Series, s: int, q: int = 12):
    ok = (state == s).astype(float).where(state.notna())
    full = ok.rolling(q).min() == 1  # all q months in state s
    sums = bd.rolling(q).sum()[full]
    one = bd[state == s]
    if len(sums) < 24 or len(one) < 24:
        return None
    return _f(sums.var() / (q * one.var()), 2)


@eda_check(link="trace", implication="The sleeve trends in state 1, not in state 0",
           refuted_if="VR12 in state 1 <= VR12 in state 0 in 2 of 3 markets")  # fmt: skip
def trend_by_state(ctx):
    out, worse, ok = {}, [], []
    for c in SEEN:
        me = ctx.m[c]
        fwd3 = (
            me["bd"][::-1].rolling(3).sum()[::-1]
        )  # months m .. m+2, L is already the vote in force in month m
        row = {}
        for s in (0, 1):
            x = me[me["state"] == s]
            f3 = fwd3.reindex(x.index)
            dn, up = f3[x["L"] < 0].mean(), f3[x["L"] > 0].mean()
            row[f"state{s}"] = {"months": len(x), "vr12": _vr_within(me["bd"], me["state"], s),
                                "next3_after_down_minus_up_pct": _f(100 * (dn - up), 2) if len(x) else None,
                                "months_L_down": int((x["L"] < 0).sum())}  # fmt: skip
        out[c] = row
    for c in state1_markets(ctx):
        v0, v1 = out[c]["state0"]["vr12"], out[c]["state1"]["vr12"]
        if v0 is None or v1 is None:
            continue
        if v1 <= v0:
            worse.append(c)
        g1 = out[c]["state1"]["next3_after_down_minus_up_pct"]
        if v1 > 1 and g1 is not None and g1 < 0:
            ok.append(c)
    status = (
        "refuted" if len(worse) >= 2 else ("holds" if len(ok) >= 2 else "undecided")
    )
    out["vr_state1_not_above_state0"], out["as_expected"] = worse, ok
    return Outcome(status, out, "description on markets seen in G160, not a P7 look: VR12 of 12 consecutive months "
                   "in one state; next-3-month sleeve return after a down vote minus after an up vote")  # fmt: skip


def _metrics(x: pd.Series) -> dict:
    m = A.metrics(x)
    return {k: m[k] for k in ("ann", "max_dd", "calmar", "sharpe")}


@eda_check(link="returns", implication="Insurance in state 1 pays, and in state 0 it only costs",
           refuted_if="H1's state-1 gain <= 0 in 2 of 3 markets with state-1 data")  # fmt: skip
def book_by_state(ctx):
    out, neg, ok = {}, [], []
    for c in SEEN:
        me = ctx.m[c]
        row = {
            "monthly": {
                k: _metrics(me[k])
                for k in (
                    "plain",
                    "h1_12_A",
                    "h1_2v_A",
                    "d12_A",
                    "both_A",
                    "h1_12_B",
                    "h1_2v_B",
                )
            }
        }
        if ctx.mk[c].freq == "daily":
            row["daily"] = {
                k: ctx.mk[c].daily_metrics[k]
                for k in ("plain", "h1_12_A", "h1_2v_A", "d12_A", "both_A")
            }
        row["gain_by_state_pct"] = {k: {f"state{s}": _f(100 * _gap(me, k)[me["state"] == s].sum(), 1) for s in (0, 1)}
                                    for k in ("h1_12_A", "h1_2v_A", "d12_A", "both_A", "h1_12_B", "h1_2v_B")}  # fmt: skip
        out[c] = row
    for c in state1_markets(ctx):
        g = out[c]["gain_by_state_pct"]["h1_12_A"]["state1"]
        if g is not None and g <= 0:
            neg.append(c)
        cal = out[c]["daily" if "daily" in out[c] else "monthly"]
        if (
            g is not None
            and g > 0
            and cal["h1_12_A"]["calmar"] >= cal["d12_A"]["calmar"]
        ):
            ok.append(c)
    status = "refuted" if len(neg) >= 2 else ("holds" if len(ok) >= 2 else "undecided")
    out["state1_gain_not_positive"], out["as_expected"] = neg, ok
    return Outcome(status, out, "60/40 net of costs; gain = book minus plain, summed over the months in each state "
                   "(percent of the 60/40, simple sum); US Calmar from the daily books")  # fmt: skip


def _switches_a_year(p: pd.Series) -> float:
    p = p.dropna()
    yrs = (p.index[-1] - p.index[0]).days / 365.25
    return _f(float((p.diff().abs() > 0).sum()) / yrs, 1)


@eda_check(link="returns", implication="Inside state 1, the 12-month vote alone is enough",
           refuted_if="H1-2v better in 2 of 3 markets")  # fmt: skip
def vote_choice_state1(ctx):
    out, better2v = {}, []
    for c in SEEN:
        me = ctx.m[c]
        s1 = me["state"] == 1
        out[c] = {k: {"state1_gain_pct": _f(100 * _gap(me, k)[s1].sum(), 1),
                      "switches_a_year": _switches_a_year(ctx.mk[c].pos[k])} for k in ("h1_12_A", "h1_2v_A")}  # fmt: skip
    for c in state1_markets(ctx):
        if out[c]["h1_2v_A"]["state1_gain_pct"] > out[c]["h1_12_A"]["state1_gain_pct"]:
            better2v.append(c)
    status = "refuted" if len(better2v) >= 2 else "holds"
    out["h1_2v_better"] = better2v
    return Outcome(
        status,
        out,
        "rule A, net; switches a year over the whole sample (in state 0 H1 holds the sleeve)",
    )


def _bears(ctx, c):
    return [x for x in ctx.mk[c].reg["bears"]]


@eda_check(link="failure:stock_bond_corr_positive", implication="The state turns on before most of a bear's loss",
           refuted_if="two thirds or more of the loss before the switch in most bears")  # fmt: skip
def switch_lag(ctx):
    rows = []
    for c in SEEN:
        me = ctx.m[c]
        for x in _bears(ctx, c):
            w = me.loc[
                pd.Period(x["start"])
                .to_timestamp() : pd.Period(x["end"])
                .to_timestamp()
            ]
            if len(w) < 3 or not w["state"].notna().all():
                continue
            lb = np.log1p(w["bd"])
            total = float(lb.sum())
            on = w.index[w["state"] == 1]
            before = float(lb.loc[: on[0]].iloc[:-1].sum()) if len(on) else total
            share = before / total if total < 0 else None
            rows.append({"market": c, "bear": f"{x['start']}..{x['end']}", "months": len(w), "sleeve_loss_pct": _f(100 * total, 1),
                         "state_on_from": str(on[0].date())[:7] if len(on) else None,
                         "share_before_switch": _f(share, 2) if share is not None else None})  # fmt: skip
    sh = [
        r["share_before_switch"] for r in rows if r["share_before_switch"] is not None
    ]
    late = sum(s >= 2 / 3 for s in sh)
    mean = float(np.mean(np.clip(sh, 0, 1))) if sh else float("nan")
    status = (
        "refuted"
        if sh and late > len(sh) / 2
        else ("holds" if sh and mean < 1 / 3 else "undecided")
    )
    return Outcome(status, {"bears": rows, "mean_share_clipped": _f(mean, 2), "bears_two_thirds_late": late, "n": len(sh)},
                   "persistent bond bears (G157's rule: >= 9 months and >= 1.25 pp); share of the sleeve's summed log "
                   "loss over the bear taken before the first month with the state on; a share > 1 means gains after")  # fmt: skip


@eda_check(link="failure:rates_falling", implication="The cost of insurance in state-1 bull years",
           refuted_if="over 1% a year")  # fmt: skip
def whipsaw_state1(ctx):
    out, over = {}, []
    for c in SEEN:
        me = ctx.m[c]
        fall = (me["state"] == 1) & (me["y"] < me["y"].shift(12))
        g = _gap(me, "h1_12_A")[
            fall.reindex(_gap(me, "h1_12_A").index, fill_value=False)
        ]
        cost = -g.sum() / _years(len(g)) if len(g) else None
        out[c] = {
            "months": len(g),
            "cost_pct_a_year": _f(100 * cost, 2) if cost is not None else None,
        }
        if cost is not None and len(g) >= 12 and cost > 0.01:
            over.append(c)
    status = (
        "refuted"
        if len(over) >= 2
        else (
            "holds"
            if all((v["cost_pct_a_year"] or 0) < 0.5 for v in out.values())
            else "undecided"
        )
    )
    out["over_1pct"] = over
    return Outcome(status, out, "H1-12 A minus plain in state-1 months whose yield is below its level 12 months before; "
                   "cost in percent of the 60/40 a year (positive = cost)")  # fmt: skip


@eda_check(link="failure:equity_drawdown", implication="An equity crash while the sleeve is flat in state 1",
           refuted_if="H1 loses more than 2% of the 60/40 summed over those months")  # fmt: skip
def crash_while_flat(ctx):
    out, bad = {}, []
    for c in SEEN:
        me = ctx.m[c]
        cr = me[(me["eq"] <= me["eq"].quantile(0.05)) & (me["state"] == 1)]
        g = (cr["h1_12_A"] - cr["plain"]).sum()
        flat = (
            cr.index[
                [
                    float(
                        ctx.mk[c]
                        .pos["h1_12_A"]
                        .loc[: t + pd.offsets.MonthEnd(0)]
                        .iloc[-1]
                    )
                    == 0
                    for t in cr.index
                ]
            ]
            if len(cr)
            else []
        )
        out[c] = {
            "crash_months_in_state1": len(cr),
            "flat_in": [str(t.date())[:7] for t in flat],
            "h1_minus_plain_pct": _f(100 * g, 2),
        }
        if len(cr) and g < -0.02:
            bad.append(c)
    status = "refuted" if bad else "holds"
    out["over_2pct"] = bad
    return Outcome(status, out, "worst 5% equity months of each market that fall in state 1; H1-12 A minus plain summed; "
                   "'flat_in' = months whose position at month end was 0")  # fmt: skip


@eda_check(link="failure:rates_rising", implication="Short bears pass before the 12-month vote turns",
           refuted_if="none avoided in any short sell-off")  # fmt: skip
def short_bears_missed(ctx):
    rows = []
    for c in SEEN:
        me = ctx.m[c]
        for x in ctx.mk[c].reg["legs"]:
            if x["label"] != "short_selloff":
                continue
            w = me.loc[
                (pd.Period(x["from"]) + 1)
                .to_timestamp() : pd.Period(x["to"])
                .to_timestamp()
            ]
            loss = 0.4 * w["bd"].sum()
            if len(w) == 0 or loss >= 0:
                continue
            saved = float((w["h1_12_A"] - w["plain"]).sum())
            rows.append({"market": c, "leg": f"{x['from']}..{x['to']}", "months": len(w), "state1_months": int((w["state"] == 1).sum()),
                         "bond_side_loss_pct": _f(100 * loss, 2), "avoided_share": _f(saved / -loss, 2)})  # fmt: skip
    sh = [r["avoided_share"] for r in rows if r["avoided_share"] is not None]
    status = "refuted" if sh and max(sh) <= 0 else ("holds" if sh else "undecided")
    return Outcome(status, {"legs": rows, "n": len(sh), "any_avoided": int(sum(s > 0 for s in sh)), "median_share": _f(float(np.median(sh)), 2) if sh else None},
                   "rising-yield legs below G157's persistent-bear bar; share of the 60/40's bond-side loss in the leg "
                   "that H1-12 A avoided (book minus plain over the leg)")  # fmt: skip
