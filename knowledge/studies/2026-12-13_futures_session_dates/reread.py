# 2026-12-13: created by researcher drawdown-leaders (lead goal G111). Diagnostic re-read of recorded numbers after the
# Sunday-date finding. No trial, no predictive look: no score meets a later return, and no recorded file is written.
"""Which recorded numbers move when a futures return is dated on its session, not on its publication day?

    PYTHONPATH=. python knowledge/studies/2026-12-13_futures_session_dates/reread.py [step ...]

Each step runs a study's own code as recorded and stops unless it gives the recorded numbers again; then it runs the
same code on session dates. Writes reread.json (all steps: about half an hour).
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import logging
import pickle
import sys
import tempfile
import warnings
from collections import Counter
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Dict, Iterator, Optional, Tuple

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import (
    build_continuous,
    by_session,
    continuous,
    label_contracts,
    load_chain,
)
from alpha_research.quant_data.futures.returns import continuous_returns
from alpha_research.quant_data.futures.spec import get_spec, lake_roots
from alpha_research.quant_data.lake import get_futures_chain
from alpha_research.quant_data.options import features
from alpha_research.review.pipeline import default_price_loader, futures_returns_index
from knowledge.shared.eda.checks import _ATTR, collect, run_checks
from knowledge.shared.eda.report import results_json

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
CLOCK = "2025-09-30"
STORED = features.read_features


# ------------------------------------------------------------------- running a study twice
def load(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"reread_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def on_sessions(module: ModuleType) -> ModuleType:
    """The study's module with its pinned publication-day returns replaced by session returns."""
    module.continuous_returns = lambda cs, dated=None: continuous_returns(cs)
    return module


def flat(x: Any, at: str = "") -> Iterator[Tuple[str, Any]]:
    if isinstance(x, dict):
        for k, v in x.items():
            yield from flat(v, f"{at}.{k}" if at else str(k))
    elif isinstance(x, (list, tuple)):
        for i, v in enumerate(x):
            yield from flat(v, f"{at}[{i}]")
    else:
        yield at, x


def moved(a: Any, b: Any) -> Dict[str, list]:
    def same(x: Any, y: Any) -> bool:
        if x == y:
            return True
        numbers = all(isinstance(v, (int, float)) for v in (x, y))
        return numbers and np.isclose(x, y, rtol=1e-9, atol=1e-12, equal_nan=True)

    x, y = (dict(flat(json.loads(json.dumps(v, default=str)))) for v in (a, b))
    return {k: [x.get(k), y.get(k)] for k in {**x, **y} if not same(x.get(k), y.get(k))}


def compare(recorded: Any, as_run: Any, corrected: Any) -> dict:
    off = moved(recorded, as_run)
    assert not off, f"the study's own code no longer gives the recorded numbers: {off}"
    changed = moved(as_run, corrected)
    status = {k: changed.pop(k) for k in list(changed) if k.endswith(".status")}
    return {
        "numbers": sum(not k.endswith(".status") for k, _ in flat(as_run)),
        "moved": len(changed),
        "status_changes": status,
        "recorded_and_corrected": changed,
    }


def saved(study: str, name: str) -> Any:
    return json.loads((STUDIES / study / name).read_text())


def descriptive(module: ModuleType) -> dict:
    """Numbers and status of a card's descriptive checks; the counted looks (P7) are left alone."""
    names = [getattr(f, _ATTR) for f in collect(module)]
    names = [c.name for c in names if c.tier == "descriptive"]
    rows = results_json(run_checks(module, module.build_context(), names))
    return {r["check"]: {"status": r["status"], **r["numbers"]} for r in rows}


def eda(study: str, patch: Optional[Callable[[ModuleType], ModuleType]] = None) -> dict:
    path = STUDIES / study / "checks.py"
    as_run = descriptive(load(path))
    corrected = descriptive(patch(load(path))) if patch else as_run
    recorded = {
        r["check"]: {"status": r["status"], **r["numbers"]}
        for r in saved(study, "eda_results.json")
        if r["check"] in as_run
    }
    return compare(recorded, as_run, corrected)


# ------------------------------------------------------------------- the data itself
def facts() -> dict:
    """44 roots: which rows move, that no return changes, and when each held settle was out."""
    spy = default_price_loader(["SPY"], "2010-01-01", "2025-12-31")["SPY"].dropna()
    n, friday, late = Counter(), Counter(), []
    for root in lake_roots():
        prices, liquidity = load_chain(root, "2010-06-01", CLOCK)
        settled = label_contracts(prices.dropna(subset=["settle"]))
        if settled.empty:
            continue
        cs = build_continuous(prices, liquidity, get_spec(root))
        rows, s = cs.series, by_session(cs).series
        old = continuous_returns(cs, dated="available").dropna()
        new = continuous_returns(cs).dropna()
        assert np.isclose((1 + old).prod(), (1 + new).prod(), rtol=1e-9), root
        assert np.array_equal(old[old != 0], new[new != 0]), root  # same, in order
        assert s.index.is_unique and (s.index.dayofweek < 5).all(), root

        every = pd.DatetimeIndex(sorted(settled["reference_date"].unique()))
        gone = every[every >= s.index[0]].difference(s.index)
        held = s["contract"].reindex(gone.union(s.index)).ffill()[gone]
        have = pd.MultiIndex.from_frame(settled[["contract", "reference_date"]])
        came_late = int(pd.MultiIndex.from_arrays([held, gone]).isin(have).sum())
        n.update(
            roots=1,
            rows=len(rows),
            rows_on_a_weekend=int((rows.index.dayofweek >= 5).sum()),
            rows_in_another_month=int(
                (rows.index.month != rows["reference_date"].dt.month).sum()
            ),
            repeated_rows=len(rows) - len(s),
            sessions=len(s),
            returns_by_publication_day=len(old),
            returns_by_session=len(new),
            sessions_without_a_row_contract_not_settled=len(gone) - came_late,
            sessions_without_a_row_settled_too_late=came_late,
        )

        columns = ["raw_symbol", "expiration", "settle", "settle_available_at"]
        universe = get_spec(root).lake_universe
        chain = get_futures_chain(
            [root], "2010-06-01", CLOCK, columns=columns, universe=universe
        )
        chain = label_contracts(chain.dropna(subset=["settle"])).sort_values("date")
        out = chain.drop_duplicates(["contract", "reference_date"]).set_index(
            ["contract", "reference_date"]
        )["settle_available_at"]
        out = out.reindex(pd.MultiIndex.from_arrays([s["contract"], s.index]))
        out = pd.DatetimeIndex(pd.to_datetime(out.to_numpy(), utc=True))
        opens = spy.index[spy.index.searchsorted(s.index, side="right")]
        opens = (opens + pd.Timedelta(hours=9, minutes=30)).tz_localize(
            "America/New_York"
        )
        late += [
            [root, str(d.date()), str(t)[:16]]
            for d, t in zip(s.index[out >= opens], out[out >= opens])
        ]
        fridays = s.index.dayofweek == 4
        friday.update(out[fridays].tz_convert("America/New_York").day_name().tolist())
        if root == "ES":
            closes = spy.loc["2015-01-01":CLOCK].index
            lost = {
                "closes": len(closes),
                "lost_by_publication_day": len(closes.difference(rows.index)),
                "lost_by_session": len(
                    closes.difference(futures_returns_index({"ES": cs}).index)
                ),
            }
    return {
        **n,
        "a_friday_settle_is_published_on": dict(friday),
        "held_settles_published_after_the_next_etf_open": late,
        "spy_closes_in_a_review_of_ES_2015_2025": lost,
    }


# ------------------------------------------------------------------- studies on futures returns
def idea061() -> dict:
    study = "2026-12-12_eda_hedging-pressure"

    def baseline(patch: Callable[[ModuleType], ModuleType]) -> dict:
        module = load(STUDIES / study / "baseline.py")
        checks = module._card_checks
        module._card_checks = lambda: patch(checks())
        module._figure = lambda series: None
        return module.build()

    return {
        "eda_results.json": eda(study, on_sessions),
        "baseline.json": compare(
            saved(study, "baseline.json"), baseline(lambda m: m), baseline(on_sessions)
        ),
    }


def idea067() -> dict:
    study = "2026-12-02_eda_cross_asset_carry"
    names = ("levers", "wc_report", "g82_report")

    def reports(module: ModuleType) -> dict:
        ctx = module.build_context()
        return {k: getattr(module, k)(ctx) for k in names}

    path = STUDIES / study / "checks.py"
    as_run, corrected = reports(load(path)), reports(on_sessions(load(path)))
    return {
        "eda_results.json": eda(study, on_sessions),
        **{
            f"{k}.json": compare(saved(study, f"{k}.json"), as_run[k], corrected[k])
            for k in names
        },
    }


def idea065() -> dict:
    """A second source: this EDA built its own returns from the settles of two sessions.

    Days on which both hold the same contract, before and after: how many can be compared, and
    on how many the returns differ by more than 1 basis point.
    """
    study = "2026-12-01_eda_idea065_basis_momentum"
    module = load(STUDIES / study / "checks.py")
    ctx, out = module.build_context(), {}
    for root in module.ROOTS:
        cs = continuous(root, module.START, ctx.clock)
        held = by_session(cs).series["contract"].astype(object)
        leg = ctx.roots[root].legs["front"].shift(1)
        own = ctx.r1[root][leg.reindex(ctx.r1.index) == held.reindex(ctx.r1.index)]
        both = [
            pd.concat([own, continuous_returns(cs, dated=d)], axis=1).dropna()
            for d in ("available", "session")
        ]
        out[root] = {
            "days": [len(x) for x in both],
            "days_apart": [
                int(((x.iloc[:, 0] - x.iloc[:, 1]).abs() > 1e-4).sum()) for x in both
            ],
        }
    total = [sum(v["days_apart"][i] for v in out.values()) for i in (0, 1)]
    assert total[0] == 192, total  # the recorded count, eda.md section 3
    return {**out, "days_apart_all_roots": total}


def idea058() -> dict:
    """This EDA already put each return on its session: its returns against the shared function's."""
    study = "2026-12-12_eda_skew-premium"
    module = load(STUDIES / study / "checks.py")
    roots, returns, gap = 0, 0, 0.0
    for root in module.ROOTS:
        own = module._root(root, pd.Timestamp(CLOCK)).ret
        chain = load_chain(root, module.START, pd.Timestamp(CLOCK))
        shared = continuous_returns(build_continuous(*chain, get_spec(root))).dropna()
        assert own.index.equals(shared.index), root
        roots, returns = roots + 1, returns + len(own)
        gap = max(gap, float((own - shared).abs().max()))
    return {
        "eda_results.json": eda(study),
        "roots": roots,
        "session_returns": returns,
        "largest_difference": gap,
    }


def g56() -> dict:
    study = "2026-12-07_cme_ext_breadth"
    recorded = saved(study, "results.json")

    def run(patch: Callable[[ModuleType], ModuleType]) -> dict:
        module = patch(load(STUDIES / study / "breadth.py"))
        module.lead_power = recorded["R4_power"]["lead_power"].get  # a table lookup
        with tempfile.TemporaryDirectory() as tmp:
            module.HERE = Path(tmp)
            with contextlib.redirect_stdout(io.StringIO()):
                module.main()
            return json.loads((Path(tmp) / "results.json").read_text())

    return {"results.json": compare(recorded, run(lambda m: m), run(on_sessions))}


def g42() -> dict:
    """The two futures lenses: simulated worlds only, drawn from the shape of the real returns."""
    sys.path.insert(0, str(STUDIES / "2026-12-03_power_scout"))
    import scout

    table = pd.read_csv(scout.HERE / "power_table.csv")
    recorded = table[table["lens"].isin(["L4", "L5"])].reset_index(drop=True)
    scout.LENSES = {k: scout.LENSES[k] for k in ("L4", "L5")}
    chains = {
        r: build_continuous(*load_chain(r, "2010-01-01", scout.CLOCK), get_spec(r))
        for r in scout.ROOTS
    }

    def run(dated: str) -> Tuple[dict, pd.DataFrame]:
        ret = pd.DataFrame(
            {r: continuous_returns(cs, dated=dated) for r, cs in chains.items()}
        ).loc[: scout.CLOCK]
        shape = scout._facts(ret.where(ret.abs() < 0.5), "2010-06-07")
        with tempfile.TemporaryDirectory() as tmp:
            scout.HERE = scout.DATA = Path(tmp)
            (scout.DATA / "shape.pkl").write_bytes(pickle.dumps({"fut": shape}))
            with contextlib.redirect_stdout(io.StringIO()):
                scout.run(4)
                scout.calibrate(4)
            return shape, pd.read_csv(scout.HERE / "power_table.csv")

    (old, as_run), (new, corrected) = run("available"), run("session")
    pd.testing.assert_frame_equal(recorded, as_run[recorded.columns])
    key = ["lens", "strength"]
    keep = ["power", "power_lo95", "power_hi95", "blocks"]
    both = as_run.merge(corrected, on=key, suffixes=("", "_new"))
    return {
        "shape": {
            "sessions": [len(old["index"]), len(new["index"])],
            "spread_across_roots_5_sessions": [old["s_xs"][5], new["s_xs"][5]],
            "spread_across_roots_21_sessions": [old["s_xs"][21], new["s_xs"][21]],
            "effective_bets": [old["n_eff_xs"], new["n_eff_xs"]],
        },
        "power": {
            f"{r.lens} {r.strength}": {
                c: [getattr(r, c), getattr(r, f"{c}_new")] for c in keep
            }
            for r in both.itertuples()
            if r.strength != "0"
        },
    }


# ------------------------------------------------------------------- studies on the stored ES realised vol
def session_features(kind: str = "iv_cm", settings: Any = None) -> pd.DataFrame:
    """The stored features with ``rv_21`` and ``vrp`` on 21 sessions instead of 21 rows."""
    stored = STORED(kind, settings)
    if kind != "iv_cm":
        return stored
    day = stored["date"].astype("datetime64[ns]")
    rv = features.es_realized_vol().dropna()
    at = rv.index.searchsorted(day, side="right") - 1
    rv = np.where(at >= 0, rv.to_numpy()[at], np.nan)
    return stored.assign(rv_21=rv, vrp=stored["atm_iv_30"] - rv)


def with_session_vol(module: ModuleType) -> ModuleType:
    features.read_features = session_features
    return module


def options() -> dict:
    out: Dict[str, Any] = {}
    for card, study in {
        "IDEA-079": "2026-12-08_eda_idea079_iv_carry",
        "IDEA-080": "2026-12-08_eda_idea080_treasury_vrp",
        "IDEA-081": "2026-12-08_eda_idea081_iv_calendar",
        "IDEA-082": "2026-12-08_eda_idea082_event_straddle",
    }.items():
        features.read_features = STORED
        out[card] = eda(study, with_session_vol)

    a, b = STORED("iv_cm"), session_features()
    q = (a["date"] <= CLOCK) & a["vrp"].notna()
    a, b = a[q], b[q]
    change = (b["vrp"] - a["vrp"]) * 100
    out["stored features"] = {
        "dates": int(q.sum()),
        "rv_21_differs": int((~np.isclose(a["rv_21"], b["rv_21"], rtol=1e-9)).sum()),
        "rv_21_mean_error": float((a["rv_21"] / b["rv_21"] - 1).mean()),
        "vrp_mean_vol_points": [float(x["vrp"].mean() * 100) for x in (a, b)],
        "vrp_share_above_0": [float((x["vrp"] > 0).mean()) for x in (a, b)],
        "vrp_largest_change": [
            str(a.loc[change.abs().idxmax(), "date"])[:10],
            float(change[change.abs().idxmax()]),
        ],
    }

    # IDEA-079's looks 2 and 3 score months by vrp. Only the score is compared, no return is read.
    path = STUDIES / "2026-12-08_eda_idea079_iv_carry" / "checks.py"
    scores = []
    for reader in (STORED, session_features):
        features.read_features = reader
        module = load(path)
        months = module.ok_months(module.build_context(), module.cutoff())
        scores.append(months[months["X"] <= module.train_end()])
    features.read_features = STORED
    old, new = scores
    timed = old["timed"].notna() & new["timed"].notna()
    gap = (new["s"] - old["s"]).dropna()
    out["IDEA-079 score in the looks' months"] = {
        "months": len(gap),
        "score_moves": int((gap.abs() > 1e-9).sum()),
        "mean_change_vol_points": float(gap.mean()),
        "correlation": float(old["s"].corr(new["s"])),
        "timing_call_flips": [int((old["timed"] != new["timed"])[timed].sum()), int(timed.sum())],
    }  # fmt: skip
    return out


STEPS = {
    f.__name__: f
    for f in (facts, idea065, idea058, idea061, idea067, g56, g42, options)
}


def main() -> None:
    warnings.filterwarnings("ignore")
    logging.disable(logging.CRITICAL)
    path = HERE / "reread.json"
    out = json.loads(path.read_text()) if path.exists() else {}
    for name in sys.argv[1:] or STEPS:
        out[name] = STEPS[name]()
        path.write_text(json.dumps(out, indent=1, default=float) + "\n")
        print(name, "done", flush=True)


if __name__ == "__main__":
    main()
