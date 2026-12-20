"""G127 (2026-12-13): the simplified base book on 1970-1992, tested on made-up data only. No market data is read here."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

FOLDER = (
    Path(__file__).resolve().parents[2]
    / "alpha_research/research/strategies/base_book_1970_1992"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(
        f"test_g127_{name}", FOLDER / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


R = _load("run")
B = R.B
DESIGN = B.load_design()
MARKETS = DESIGN["instruments"]["basket"]["markets"]
PARTS = DESIGN["instruments"]["basket"]["parts"]


def weekly(n=400, markets=21, seed=0, start="1980-01-04"):
    rng = np.random.default_rng(seed)
    index = pd.date_range(start, periods=n, freq="W-FRI")
    names = MARKETS[:markets]
    return B.Weekly(
        pd.DataFrame(
            rng.normal(0, [0.02, 0.012], (n, 2)), index, ["stocks", "treasury"]
        ),
        pd.DataFrame(rng.normal(0, 0.035, (n, markets)), index, names),
        pd.DataFrame(True, index, names),
        pd.DataFrame(0.0, index, names),
    )


# ------------------------------------------------------------------ returns from the raw series
def test_bond_earns_its_yield_when_the_yield_stays_and_moves_by_its_duration():
    y = np.array([0.08])
    assert B.par_bond_return(y, y, dt=0.5)[0] == pytest.approx(0.04)
    up, down = (B.par_bond_return(y, y + s * 1e-4, dt=0.0)[0] for s in (1, -1))
    # textbook: an 8% ten-year par bond with two coupons a year has a modified duration of 6.795
    assert (down - up) / 2e-4 == pytest.approx(6.795, abs=0.001)


def test_a_roll_is_not_a_return():
    index = pd.date_range("1980-01-04", periods=3, freq="W-FRI")
    adjusted = pd.DataFrame({"a": [100.0, 100.0, 102.0]}, index)  # flat over the roll
    price = pd.DataFrame({"a": [50.0, 80.0, 82.0]}, index)  # the new contract: 30 more
    r = B.futures_return(adjusted, price)["a"]
    assert r.iloc[1] == 0.0 and r.iloc[2] == pytest.approx(2.0 / 80.0)


def test_weekly_inputs_lines_up_and_leaves_out_a_market_with_an_impossible_week():
    days = pd.bdate_range("1980-01-07", "1980-03-31")
    flat = pd.DataFrame({"good": 100.0, "bad": 100.0}, days)
    flat.loc["1980-02-04":, "bad"] = 170.0
    contract = pd.DataFrame({"good": "198003", "bad": "198003"}, days)
    contract.loc["1980-02-20":, "good"] = "198005"
    contract.loc["1980-02-19", "good"] = None  # a missing day must not hide the roll
    stocks, bills = pd.Series(0.001, days), pd.Series(0.0002, days)
    w, notes = R.weekly_inputs(
        stocks, bills, pd.Series(8.0, days), flat, flat, contract, DESIGN
    )
    assert list(w.markets.columns) == ["good"] and notes == ["bad: 1980-02-08"]
    assert w.rolls["good"].sum() == 1 and w.rolls["good"].loc["1980-02-22"] == 1
    assert w.assets.index[-1] == pd.Timestamp(
        "1980-03-28"
    )  # the running week is no bar
    assert w.assets["stocks"].iloc[1] == pytest.approx(1.001**5 - 1)
    week = B.par_bond_return(np.array([0.08]), np.array([0.08]))[0]
    assert w.assets["treasury"].iloc[1] == pytest.approx(week - (1.0002**5 - 1))


# ------------------------------------------------------------------ the basket
def test_a_market_waits_four_weeks_and_the_basket_holds_equal_amounts():
    w = weekly(60, markets=10)
    late, other = MARKETS[:2]
    w.markets.loc[w.markets.index[:20], late] = np.nan
    w.markets.iloc[:2] = np.nan
    dates = B.month_ends(w.markets.index)
    m = B.basket_members(w, dates, DESIGN["instruments"]["basket"])
    first_return = w.markets[late].first_valid_index()
    joined = m.index[m[late]][0]
    assert m[other].idxmax() == dates[dates >= w.markets.index[5]][0]
    assert joined == dates[dates >= first_return + pd.Timedelta(weeks=3)][0]
    r = B.basket_return(w, m.loc[joined:])
    nxt = w.markets.index[w.markets.index.get_loc(joined) + 1]
    assert r.loc[:joined].isna().all()
    assert r.loc[nxt] == pytest.approx(w.markets.loc[nxt].mean())


def test_the_rules_give_the_first_trade_the_design_names():
    first = {  # first price of each market in the file, dates only
        "OJ": "1969-12-02",
        "SOYOIL": "1970-02-03",
        "SUGAR11": "1970-02-16",
        "COTTON2": "1970-03-10",
        "COCOA": "1970-03-25",
        "OATIES": "1970-04-03",
        "SOYMEAL": "1970-05-05",
        "SILVER": "1970-06-15",
        "PLAT": "1970-06-30",
        "WHEAT_mini": "1970-08-17",
        "CORN_mini": "1970-08-18",
        "LIVECOW": "1971-10-21",
    }
    assert list(first) == MARKETS[:12]
    w = weekly(230, markets=12, start="1969-01-10")
    for name, day in first.items():
        before = w.markets.index <= pd.Timestamp(day) + pd.Timedelta(days=6)
        w.markets.loc[before, name] = np.nan
    run = B.run_book(w, DESIGN)
    assert run["targets"].weights.index[0] == pd.Timestamp("1971-01-29")
    assert run["book"][1.0].net.index[0] == pd.Timestamp("1971-02-05")


# ------------------------------------------------------------------ trend, sizing, timing
def test_trend_is_long_what_rose_and_smaller_where_volatility_is_higher():
    index = pd.date_range("1980-01-04", periods=120, freq="W-FRI")
    wiggle = np.where(np.arange(120) % 2, 1.0, -1.0)
    r = pd.DataFrame(
        {"up": 0.01 + 0.002 * wiggle, "down": -0.01 + 0.004 * wiggle}, index
    )
    r.iloc[0] = np.nan
    units = B.trend_units(r, DESIGN["trend"])
    up, down = units.iloc[-1]
    assert up > 0 > down and up / -down == pytest.approx(2.0, rel=1e-6)
    assert units["up"].first_valid_index() == index[52]  # 52 returns


def test_four_equal_risks_at_the_volatility_target():
    t = B.build_targets(weekly(), DESIGN)
    assert np.allclose(t.risk_shares, 0.25, atol=1e-3)
    last = t.weights.index[-1]
    cov = B._cov(t.series.loc[:last, t.weights.columns].tail(52).to_numpy())
    net = t.weights.loc[last].to_numpy()
    assert np.sqrt(net @ cov @ net) == pytest.approx(0.021)


def test_the_trend_trades_each_part_of_the_basket_on_its_own():
    assert set(DESIGN["trend"]["trades"]) == {"stocks", "treasury", *PARTS}
    used = [m for part in PARTS.values() for m in part]
    assert len(used) == len(set(used)) and set(MARKETS) - set(used) == {
        "PLAT",
        "PALLAD",
    }
    w = weekly()
    w.markets["GOLD-mini"] = 0.01 + 0.2 * w.markets["GOLD-mini"]
    t = B.build_targets(w, DESIGN)
    assert (t.weights["gold"].iloc[-12:] > 0).all()
    h = B.hold(w, t.weights, t.members, dict.fromkeys(B.CLASSES, 0.0))
    decided = t.weights.iloc[-2]
    traded = h.exposure.loc[t.weights.index[-2] + pd.Timedelta(weeks=1)]
    assert traded["basket"] == pytest.approx(decided[["basket", *PARTS]].sum())
    assert traded["stocks"] == pytest.approx(decided["stocks"])


def test_nothing_before_a_date_depends_on_what_comes_after():
    a, b = weekly(), weekly()
    cut = a.markets.index[300]
    later = cut + pd.Timedelta(days=1)
    b.markets.loc[later:] *= -3.0
    b.assets.loc[later:] += 0.01
    x, y = B.run_book(a, DESIGN), B.run_book(b, DESIGN)
    pd.testing.assert_frame_equal(
        x["targets"].weights.loc[:cut], y["targets"].weights.loc[:cut]
    )
    pd.testing.assert_series_equal(
        x["book"][1.0].net.loc[:cut], y["book"][1.0].net.loc[:cut]
    )


def test_a_decision_trades_one_week_later_and_costs_add_up():
    w = weekly(8, markets=2)
    a, b = w.markets.columns
    w.rolls.iloc[5, 0] = 1.0
    t0 = w.markets.index[2]
    weights = pd.DataFrame([[0.2, -0.1, 0.4]], [t0], list(B.CLASSES))
    members = {"basket": pd.DataFrame([[True, True]], [t0], [a, b])}
    cost = {"stocks": 0.001, "treasury": 0.002, "basket": 0.003}
    h = B.hold(w, weights, members, cost, delay=1)
    assert h.net.index[0] == w.markets.index[3] and h.gross.iloc[0] == 0.0
    assert h.turnover.iloc[0] == pytest.approx(0.7)
    assert h.net.iloc[0] == pytest.approx(-(0.2 * 0.001 + 0.1 * 0.002 + 0.4 * 0.003))
    r = w.assets.join(w.markets).iloc[4]
    earned = 0.2 * r["stocks"] - 0.1 * r["treasury"] + 0.2 * r[a] + 0.2 * r[b]
    assert h.net.iloc[1] == pytest.approx(earned)
    held = 0.2 * (1 + r[a]) / (1 + earned)  # what the first market is worth at its roll
    assert h.rolled.iloc[2] == pytest.approx(held)
    assert h.gross.iloc[2] - h.net.iloc[2] == pytest.approx(2 * held * 0.003)


# ------------------------------------------------------------------ the judge
def _book(sharpe, n=1143, seed=3):
    z = np.random.default_rng(seed).normal(size=n)
    z = (z - z.mean()) / z.std(ddof=1)
    index = pd.date_range("1971-02-05", periods=n, freq="W-FRI")
    return pd.Series((z + sharpe / np.sqrt(52)) * 0.021 / np.sqrt(52), index)


def _judge(x, stocks, mix, n, tier):
    rules = {**DESIGN["judge"], "max_drawdown": -1.0}  # drawdown is not the point here
    nets = dict.fromkeys((1.0, 2.0, 3.0), x)
    return B.judge(nets, stocks, mix, n_trials=n, tier=tier, rules=rules)


def _failed(j):
    return {k for k, c in j["checks"].items() if not c["ok"]}


def test_the_count_decides_a_sharpe_of_one_half():
    x = _book(0.5)
    other = [
        pd.Series(np.random.default_rng(s).normal(size=len(x)), x.index) * 0.02
        for s in (8, 9)
    ]
    for tier in ("documented", "novel"):
        assert _judge(x, *other, 1, tier)["verdict"] == "PASS"
        assert _failed(_judge(x, *other, 29, tier)) == {"dsr", "weeks"}
    need = B.sharpe_needed(1143 / 52, 29, 0.80)
    assert need == pytest.approx(0.662, abs=0.002)
    long_enough = [
        "weeks" not in _failed(_judge(_book(s), *other, 29, "documented"))
        for s in (need - 0.02, need + 0.02)
    ]
    assert long_enough == [False, True]


def test_the_judge_fails_a_mix_that_adds_nothing_to_its_parts():
    stocks, other = _book(0.4, seed=1), _book(0.4, seed=2)
    mix = (stocks + other) / 2
    noise = _book(0.0, seed=5) * 0.01
    assert _failed(_judge(mix + noise, stocks, mix, 1, "documented")) == {"alpha_t"}


# ------------------------------------------------------------------ the guard
def test_the_frozen_files_and_shared_functions_have_not_moved():
    R.check_frozen()


def test_the_thresholds_are_the_reviews():
    config = yaml.safe_load((R.repo_root() / R.CONFIG).read_text())
    R.check_gates(DESIGN["judge"], config)
    config["gates"]["candidate_to_paper"]["min_psr"] = 0.85
    with pytest.raises(R.NotReady, match="min_psr"):
        R.check_gates(DESIGN["judge"], config)


def _go(folder, **change):
    go = {
        "lead_go": "go",
        "owner_words_on_the_count": "words",
        "n_trials": 1,
        "evidence_tier": "documented",
        "stock_returns_signed_off": "2026-12-31",
        **change,
    }
    (folder / "go.yaml").write_text(yaml.safe_dump(go))


def test_no_run_without_the_owners_word_and_never_a_second_one(tmp_path):
    with pytest.raises(R.NotReady, match="no go.yaml"):
        R.read_go(DESIGN, tmp_path)
    for change, why in (
        ({"owner_words_on_the_count": ""}, "owner_words"),
        ({"n_trials": 0.5}, "n_trials"),
        ({"evidence_tier": "proven"}, "evidence_tier"),
    ):
        _go(tmp_path, **change)
        with pytest.raises(R.NotReady, match=why):
            R.read_go(DESIGN, tmp_path)
    _go(tmp_path)
    assert R.read_go(DESIGN, tmp_path)["n_trials"] == 1
    (tmp_path / "result.json").write_text("{}")
    with pytest.raises(R.NotReady, match="has been made"):
        R.read_go(DESIGN, tmp_path)


def test_a_changed_file_stops_the_run(tmp_path):
    for f in (*R.FILES, "FROZEN.json"):
        (tmp_path / f).write_text((FOLDER / f).read_text())
    R.check_frozen(tmp_path)
    (tmp_path / "design.yaml").write_text("vol_target: 0.10\n")
    with pytest.raises(R.NotReady, match="design.yaml"):
        R.check_frozen(tmp_path)


def test_report_can_be_written():
    run = B.run_book(weekly(700), DESIGN)
    out = R.report(run, DESIGN, {"n_trials": 1, "evidence_tier": "documented"})
    assert out["verdict"]["verdict"] in ("PASS", "FAIL")
    shown = json.loads(json.dumps(out, default=str))["shown_not_deciding"]
    assert shown["figures"]["book"]["volatility"] > 0
    assert len(shown["verdict_at_other_counts"]) == 4


# ------------------------------------------------------------------ the simulation behind the plan
def test_the_frozen_estimate_overstates_the_calmest_sleeve_and_the_comparison_does_not():
    c = _load("chances")
    x = np.random.default_rng(1).normal(0, [0.020, 0.012, 0.016, 0.005], (52, 4))
    seen = x.std(axis=0) * np.sqrt(c.B.WEEKS)
    frozen = np.sqrt(np.diag(c.FROZEN_COV(x)))
    assert frozen[3] > 1.1 * seen[3] and frozen[0] < seen[0]
    own = c.own_variances(x)
    assert np.sqrt(np.diag(own)) == pytest.approx(seen)
    corr = own / np.outer(seen, seen)
    off = ~np.eye(4, dtype=bool)
    assert (np.abs(corr[off]) < np.abs(np.corrcoef(x.T)[off])).all()


def test_the_written_prior_is_the_simulation_and_names_the_frozen_design():
    prior, frozen, chances = (
        json.loads((FOLDER / f).read_text())
        for f in ("prior.json", "FROZEN.json", "chances.json")
    )
    assert prior["spec_hash"] == frozen["sha256"]["design.yaml"]
    row = chances["share 0.75, 2000 histories"]
    tiers = {"documented": row["pass_documented_1"], "novel": row["pass_novel_1"]}
    assert prior["n_trials"] == 1 and prior["pass_probability_by_tier"] == tiers
    assert prior["pass_probability"] == min(tiers.values())
    assert prior["clears_the_line"] is (prior["pass_probability"] >= prior["line"])


def test_the_series_the_run_saves_stay_out_of_git():
    """They are made from the lake's files, and the repo is public."""
    assert (
        'shared_path("data", "base_book_1970_1992")' in (FOLDER / "run.py").read_text()
    )
    ignored = (FOLDER.parents[3] / ".gitignore").read_text().splitlines()
    assert "data/base_book_1970_1992/" in ignored


def test_the_go_template_quotes_the_owner_and_still_cannot_start_the_run(tmp_path):
    """The count is the owner's, word for word as in the plan; the lead's go and the tier stay empty until the lead fills them."""
    text = (FOLDER / "go.example.yaml").read_text(encoding="utf-8")
    go = yaml.safe_load(text)
    words = go["owner_words_on_the_count"]
    question = words.split('asked: "')[1].split('" The owner')[0]
    plan = (FOLDER / "plan.md").read_text(encoding="utf-8")
    assert (
        question in plan and "\u201c" in question and words.endswith('"\u597d\u7684"')
    )
    assert go["n_trials"] == 1
    assert (
        not go["lead_go"]
        and not go["evidence_tier"]
        and not go["stock_returns_signed_off"]
    )
    (tmp_path / "go.yaml").write_text(text, encoding="utf-8")
    design = yaml.safe_load((FOLDER / "design.yaml").read_text())
    with pytest.raises(R.NotReady, match="lacks: lead_go, evidence_tier"):
        R.read_go(design, tmp_path)
