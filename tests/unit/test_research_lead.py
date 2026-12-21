"""Research lead (UP-24, DX44): weekly plan, priors, scoreboard."""

import dataclasses
import hashlib
import json
import os
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from alpha_research.audit.checks import LedgerRow, SpecFile
from alpha_research.lead import plan as lp
from alpha_research.lead import prior as pr
from alpha_research.lead import scoreboard as sb
from alpha_research.lead.__main__ import main

pytestmark = pytest.mark.unit

SGT = lp.SGT


def plan_dict(issued=None, **over):
    issued = issued or datetime.now(SGT)
    raw = {
        "issued_at": issued.isoformat(),
        "week_start": lp.week_start(issued).isoformat(),
        "trial_cap": 3,
        "mix": {"research": 0.7, "build": 0.3},
        "goals": [
            {
                "id": "G1",
                "kind": "screen",
                "title": "Screen IDEA-063 on the futures path",
                "done_when": "verdict recorded",
                "pass_probability": 0.4,
            },
            {
                "id": "G2",
                "kind": "build",
                "title": "UP-12 headline",
                "done_when": "PR merged",
            },
        ],
        "questions": [
            {
                "id": "Q1",
                "topic": "gates",
                "question": "Keep the -30% drawdown kill for long-only books?",
                "recommendation": "keep until the UP-8 pack is read",
                "asked_at": issued.isoformat(),
                "owner_only": True,
            }
        ],
    }
    raw.update(over)
    return raw


def write(tmp_path, raw, name="current.json"):
    path = tmp_path / name
    path.write_text(json.dumps(raw))
    return path


# --------------------------------------------------------------------------- week


def test_week_starts_monday_0000_sgt():
    assert lp.week_start(datetime(2026, 11, 29, 15, 59, tzinfo=timezone.utc)) == date(
        2026, 11, 23
    )
    assert lp.week_start(datetime(2026, 11, 29, 16, 0, tzinfo=timezone.utc)) == date(
        2026, 11, 30
    )
    assert lp.week_start(datetime(2026, 11, 29, 16, 0)) == date(
        2026, 11, 30
    )  # naive = UTC
    start, end = lp.week_bounds(date(2026, 11, 30))
    assert start == datetime(2026, 11, 29, 16, 0, tzinfo=timezone.utc)
    assert end - start == timedelta(days=7)


# --------------------------------------------------------------------------- plan


def test_valid_plan_checks_and_round_trips(tmp_path):
    path = write(tmp_path, plan_dict())
    assert main(["plan-check", "--plan", str(path)]) == 0
    plan = lp.load_plan(path)
    out = lp.save_plan(plan, tmp_path / "copy.json")
    assert lp.load_plan(out) == plan


@pytest.mark.parametrize("cap", [0, 6])
def test_trial_cap_outside_one_to_five(cap):
    with pytest.raises(lp.PlanError, match="trial_cap"):
        lp.parse_plan(plan_dict(trial_cap=cap))


def test_week_start_is_a_monday_near_the_issue_date():
    issued = datetime(2026, 12, 5, 9, 0, tzinfo=SGT)  # a Saturday
    assert lp.parse_plan(
        plan_dict(issued, week_start="2026-12-07")
    )  # next Monday is fine
    with pytest.raises(lp.PlanError, match="not a Monday"):
        lp.parse_plan(plan_dict(issued, week_start="2026-12-08"))
    with pytest.raises(lp.PlanError, match="neither the week"):
        lp.parse_plan(plan_dict(issued, week_start="2026-12-14"))


def test_trial_goal_states_its_pass_probability():
    raw = plan_dict()
    del raw["goals"][0]["pass_probability"]
    with pytest.raises(lp.PlanError, match="pass_probability"):
        lp.parse_plan(raw)


def test_owner_only_topics_never_default():
    raw = plan_dict()
    raw["questions"][0]["owner_only"] = False
    with pytest.raises(lp.PlanError, match="owner-only"):
        lp.parse_plan(raw)
    raw = plan_dict()
    raw["questions"][0]["default_after"] = datetime.now(SGT).isoformat()
    with pytest.raises(lp.PlanError, match="no default"):
        lp.parse_plan(raw)


def test_other_questions_default_after_48_hours():
    asked = datetime.now(SGT)
    q = {
        "id": "Q2",
        "topic": "other",
        "question": "Spend two runs on the EDA backlog?",
        "recommendation": "yes",
        "asked_at": asked.isoformat(),
    }
    with pytest.raises(lp.PlanError, match="default_after"):
        lp.parse_plan(plan_dict(questions=[q]))
    q["default_after"] = (asked + timedelta(hours=47)).isoformat()
    with pytest.raises(lp.PlanError, match="less than 48h"):
        lp.parse_plan(plan_dict(questions=[q]))
    q["default_after"] = (asked + timedelta(hours=48)).isoformat()
    assert lp.parse_plan(plan_dict(questions=[q])).questions[0].default_after


def test_at_most_three_questions():
    raw = plan_dict()
    raw["questions"] = [dict(raw["questions"][0], id=f"Q{i}") for i in range(4)]
    with pytest.raises(lp.PlanError, match="at most 3"):
        lp.parse_plan(raw)


def test_missing_invalid_and_stale_plans(tmp_path):
    assert main(["plan-check", "--plan", str(tmp_path / "none.json")]) == 2
    assert (
        main(["plan-check", "--plan", str(write(tmp_path, {"goals": []}, "bad.json"))])
        == 1
    )
    old = datetime.now(SGT) - timedelta(days=lp.STALE_AFTER_DAYS, minutes=1)
    stale = write(tmp_path, plan_dict(old), "old.json")
    assert main(["plan-check", "--plan", str(stale)]) == 2
    assert lp.is_stale(lp.load_plan(stale))


def test_a_default_is_stamped_no_earlier_than_default_after(tmp_path):
    asked = datetime.now(SGT) - timedelta(hours=50)
    q = {
        "id": "Q2",
        "topic": "other",
        "question": "Spend two runs on the EDA backlog?",
        "recommendation": "yes",
        "asked_at": asked.isoformat(),
        "default_after": (asked + timedelta(hours=48)).isoformat(),
        "status": "defaulted",
    }
    with pytest.raises(lp.PlanError, match="states defaulted_at"):
        lp.parse_plan(plan_dict(questions=[q]))
    q["defaulted_at"] = (asked + timedelta(hours=1)).isoformat()
    with pytest.raises(lp.PlanError, match="before default_after"):
        lp.parse_plan(plan_dict(questions=[q]))
    q["defaulted_at"] = (asked + timedelta(hours=49)).isoformat()
    ok = write(tmp_path, plan_dict(questions=[q]))
    assert main(["plan-check", "--plan", str(ok)]) == 0
    # stamping a default ahead of time to get past the 48 hours is refused too
    ahead = (datetime.now(SGT) + timedelta(hours=10)).isoformat()
    q["default_after"] = q["defaulted_at"] = ahead
    early = write(tmp_path, plan_dict(questions=[q]), "early.json")
    assert main(["plan-check", "--plan", str(early)]) == 1


def test_a_plan_dated_in_the_future_is_not_in_force(tmp_path):
    path = write(tmp_path, plan_dict(datetime.now(SGT) + timedelta(days=362)))
    assert main(["plan-check", "--plan", str(path)]) == 1
    assert main(["next", "--plan", str(path)]) == 2


def test_next_holds_trial_goals_until_the_plans_week_begins(
    tmp_path, monkeypatch, capsys
):
    from alpha_research.audit import sources

    monkeypatch.setattr(sources, "read_ledger", lambda: ([], ""))
    now = datetime.now(SGT)
    this_week = write(tmp_path, plan_dict(now), "this.json")
    assert main(["next", "--plan", str(this_week)]) == 0
    assert json.loads(capsys.readouterr().out)["goal"]["id"] == "G1"
    monday = lp.week_start(now) + timedelta(days=7)
    next_week = write(
        tmp_path, plan_dict(now, week_start=monday.isoformat()), "next.json"
    )
    assert main(["next", "--plan", str(next_week)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["goal"]["id"] == "G2" and "wait until then" in out["note"]


def test_next_goal_skips_trials_once_the_cap_is_used():
    plan = lp.parse_plan(plan_dict())
    assert lp.next_goal(plan, trials_this_week=0).id == "G1"
    assert lp.next_goal(plan, trials_this_week=3).id == "G2"
    done = lp.parse_plan(plan_dict())
    for g in done.goals:
        g.status = "done"
    assert lp.next_goal(done, 0) is None


def test_update_goal_rechecks_and_saves(tmp_path):
    path = write(tmp_path, plan_dict())
    lp.update_goal("G1", "done", "run 24: FAIL recorded", path)
    plan = lp.load_plan(path)
    assert (plan.goals[0].status, plan.goals[0].note) == (
        "done",
        "run 24: FAIL recorded",
    )
    with pytest.raises(lp.PlanError, match="no goal"):
        lp.update_goal("G9", "done", None, path)
    with pytest.raises(lp.PlanError):
        lp.update_goal("G2", "finished", None, path)
    assert lp.load_plan(path).goals[1].status == "open"  # a bad update writes nothing


# --------------------------------------------------------------------------- power table

TABLE = """# generated
## Quick screen
| universe | scope | target_ic | n | power | power_n3 | power_n7 |
|:--|:--|--:|--:|--:|--:|--:|
| track_a | cross_sectional | 0.000 | 100 | 0.020 | 0.020 | 0.010 |
| track_a | cross_sectional | 0.030 | 40 | 0.375 | 0.350 | 0.350 |
| track_a | cross_sectional | 0.050 | 40 | 0.800 | 0.775 | 0.775 |
| track_a | cross_sectional | 0.080 | 40 | 0.975 | 0.975 | 0.975 |

## Conditional gate (in-regime IC = target)
| universe | scope | target_ic | n | power | power_n3 | power_lo |
|:--|:--|--:|--:|--:|--:|--:|
| track_a | time_series | 0.000 | 100 | 0.070 | 0.040 | 0.030 |
| track_a | time_series | 0.050 | 40 | 0.800 | 0.600 | 0.650 |

## Review
"""


@pytest.fixture
def table(tmp_path):
    path = tmp_path / "power.md"
    path.write_text(TABLE)
    return path


def test_power_table_parses(table):
    t = pr.load_power_table(table)
    assert t[("screen", "track_a", "cross_sectional")][1] == (
        0.03,
        {"power": 0.375, "power_n3": 0.35, "power_n7": 0.35},
    )
    assert "power_lo" not in t[("condition", "track_a", "time_series")][0][1]


def test_pass_probability_interpolates_clamps_and_flags(table):
    t = pr.load_power_table(table)
    p, method = pr.pass_probability("screen", "track_a", "cross_sectional", 0.04, 1, t)
    assert p == pytest.approx(0.5875) and "power at IC 0.04" in method
    p, method = pr.pass_probability("screen", "track_a", "cross_sectional", 0.2, 1, t)
    assert p == 0.975 and "above the largest studied" in method
    assert (
        pr.pass_probability("screen", "track_a", "cross_sectional", 0.05, 2, t)[0]
        == 0.775
    )
    p, method = pr.pass_probability("screen", "track_a", "cross_sectional", 0.05, 9, t)
    assert p == 0.775 and "past the largest studied count (7)" in method
    p, method = pr.pass_probability("condition", "track_a", "time_series", 0.05, 5, t)
    assert p == 0.6 and "past the largest studied count (3)" in method
    with pytest.raises(pr.PriorError, match="outside"):
        pr.pass_probability("screen", "track_a", "cross_sectional", -0.01, 1, t)
    with pytest.raises(pr.PriorError, match="no screen rows"):
        pr.pass_probability("screen", "theme104", "time_series", 0.05, 1, t)


def test_the_tracked_up8_table_reads():
    t = pr.load_power_table()
    for test in ("screen", "condition"):
        for universe in pr.UNIVERSES:
            for scope in pr.SCOPES:
                grid = t[(test, universe, scope)]
                assert grid and all(0.0 <= v["power"] <= 1.0 for _, v in grid)


# ------------------------------------------------------------ gate rule sets (UP-26)

SET_2_TABLE = """# generated
## Rule set 2 as factory_config.yaml defines it
| setting | value |
|:--|:--|
| IC t-stat method | newey_west_andrews |

## Quick screen
| universe | scope | target_ic | n | power | power_lo | power_n3 | power_n7 |
|:--|:--|--:|--:|--:|--:|--:|--:|
| track_a | cross_sectional | 0.000 | 300 | 0.040 | 0.025 | 0.020 | 0.010 |
| track_a | cross_sectional | 0.050 | 40 | 0.850 | 0.709 | 0.800 | 0.800 |
"""


def test_a_rule_set_table_holds_the_quick_screen_only(tmp_path):
    path = tmp_path / "set2.md"
    path.write_text(SET_2_TABLE)
    t = pr.load_power_table(path, tests=("screen",))
    assert list(t) == [("screen", "track_a", "cross_sectional")]
    assert t[("screen", "track_a", "cross_sectional")][1] == (
        0.05,
        {"power": 0.85, "power_n3": 0.8, "power_n7": 0.8},
    )
    with pytest.raises(pr.PriorError, match="Conditional gate"):
        pr.load_power_table(path)  # every section is asked for
    with pytest.raises(pr.PriorError, match="test must be one of"):
        pr.load_power_table(path, tests=("review",))


def test_each_screen_rule_set_reads_its_own_tracked_table():
    old, how_old = pr.pass_probability(
        "screen", "track_a", "time_series", 0.03, gate_rules=1
    )
    new, how_new = pr.pass_probability(
        "screen", "track_a", "time_series", 0.03, gate_rules=2
    )
    assert how_old.startswith("UP-8 screen table, track_a, time_series")
    assert how_new.startswith("UP-26 rule set 2 screen table, track_a, time_series")
    # what DX50 was for: a true timing signal passes more often under rule set 2
    assert new > old
    # the conditional test has no rule sets
    assert pr.pass_probability(
        "condition", "track_a", "time_series", 0.05, gate_rules=2
    ) == pr.pass_probability("condition", "track_a", "time_series", 0.05)
    assert pr.power_table_path("condition", 2) == pr.power_table_path("condition", 1)
    with pytest.raises(
        pr.PriorError, match="no quick-screen power table for gate rule set 4"
    ):
        pr.pass_probability("screen", "track_a", "time_series", 0.03, gate_rules=4)


def test_every_screen_rule_set_in_the_config_has_a_power_table(live_factory_config):
    # A rule set a new spec can declare needs its table, or no prior can be written.
    for version in live_factory_config.rule_set_versions("screen"):
        assert pr.power_table_path("screen", version).exists()
        assert pr.table_source("screen", version) in pr.TABLE_SOURCES.values()
        t = pr.load_power_table(
            pr.power_table_path("screen", version), tests=("screen",)
        )
        for universe in pr.UNIVERSES:
            for scope in pr.SCOPES:
                grid = t[("screen", universe, scope)]
                # every table has the no-edge row and IC 0.02-0.05 (set 3 stops at 0.05)
                assert {0.0, 0.02, 0.03, 0.05} <= {ic for ic, _ in grid}
                for _, values in grid:
                    assert set(values) == {"power", "power_n3", "power_n7"}
                    assert all(0.0 <= v <= 1.0 for v in values.values())


def test_the_tracked_rule_set_2_table_was_judged_under_the_configs_set_2(
    live_factory_config,
):
    # The table states the rules its runs were judged under. If the config's set 2 or the
    # p limit ever differs from them, the table is stale: regenerate it from studies run
    # under the new values (python -m alpha_research.planted rule-set-power).
    rules = live_factory_config.screen_rules(2)
    p_max = live_factory_config.quick_screen_p_max()
    stated = {}
    for line in pr.power_table_path("screen", 2).read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 2:
            stated[cells[0]] = cells[1]
    assert (
        stated["BH-adjusted p limit, time series"]
        == f"{rules.p_max('time_series', p_max):g}"
    )
    assert (
        stated["BH-adjusted p limit, cross-sectional"]
        == f"{rules.p_max('cross_sectional', p_max):g}"
    )
    assert stated["baseline rule, time series"] == rules.baseline_rule("time_series")
    assert (
        stated["minimum spanning-alpha t, time series"]
        == f"{rules.spanning_min_tstat('time_series'):g}"
    )
    assert stated["baseline rule, cross-sectional"] == rules.baseline_rule(
        "cross_sectional"
    )
    assert stated["IC t-stat method"] == rules.ic_tstat_method
    assert (
        stated["minimum t of the non-overlapping subsample"]
        == f"{rules.nonoverlap_tstat_min:g}"
    )


def test_nearest_universe_by_log_breadth():
    assert [pr.nearest_universe(n) for n in (4, 14, 15, 43, 44)] == [
        "equity12",
        "equity12",
        "track_a",
        "track_a",
        "theme104",
    ]


# --------------------------------------------------------------------------- prior.json


def spec(covered=True, kind="signal", n_names=20, asset="futures"):
    return pr.SpecInfo(
        path="alpha_research/research/signals/demo/signal.yaml",
        kind=kind,
        spec_id="demo",
        spec_hash="h-demo",
        n_trials=1,
        scope="cross_sectional" if covered else None,
        n_names=n_names,
        asset_class=asset,
        covered=covered,
        why_not_covered="" if covered else "a book judged on sharpe",
    )


@pytest.fixture
def repo(tmp_path, monkeypatch):
    (tmp_path / "alpha_research/research/signals/demo").mkdir(parents=True)
    monkeypatch.setattr(pr, "repo_root", lambda: tmp_path)
    return tmp_path


def test_write_prior_reads_the_table(repo, table):
    out, prior = pr.write_prior(
        "unused",
        expected_ic=0.04,
        ic_source="paper X table 3, halved",
        info=spec(),
        table_path=table,
        ledger_hashes=[],
        written_by="test",
    )
    assert out == repo / "alpha_research/research/signals/demo/prior.json"
    saved = pr.parse_prior(json.loads(out.read_text()))
    assert saved == prior
    assert (prior.source, prior.universe, prior.pass_probability) == (
        "up8_table",
        "track_a",
        0.5875,
    )
    assert prior.powered and prior.spec_hash == "h-demo"
    assert "futures differ" in prior.universe_note


REAL_REPO = Path(pr.__file__).resolve().parents[2]


@pytest.fixture
def repo_with_tables(repo):
    """The temporary repo with the tracked power tables in place."""
    for rel in set(pr.SCREEN_POWER_TABLES.values()):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_bytes((REAL_REPO / rel).read_bytes())
    return repo


def ts_spec(gate_rules, kind="signal", universe_rules=1):
    return dataclasses.replace(
        spec(kind=kind, n_names=18, asset="etf"),
        scope="time_series",
        gate_rules=gate_rules,
        universe_rules=universe_rules,
    )


def test_a_prior_is_read_under_the_rule_set_the_spec_declares(
    repo_with_tables, record_under_live_rule_sets, live_factory_config
):
    current = live_factory_config.screen_rules_version()
    assert current == 3  # DX95 (set 2: DX51); a later set needs its own table and test
    out, prior = pr.write_prior(
        "unused",
        expected_ic=0.03,
        ic_source="paper X table 3, halved",
        info=ts_spec(current, universe_rules=2),  # G184
        ledger_hashes=[],
        written_by="test",
    )
    table = repo_with_tables / pr.SCREEN_POWER_TABLES[3]
    assert (prior.gate_rules, prior.source) == (3, "rule_set_3_table")
    assert prior.method.startswith(
        "UP-29 rule set 3 screen table, track_a, time_series"
    )
    assert prior.power_table_sha256 == hashlib.sha256(table.read_bytes()).hexdigest()
    assert (
        prior.pass_probability
        == pr.pass_probability(
            "screen",
            "track_a",
            "time_series",
            0.03,
            1,
            pr.load_power_table(table, tests=("screen",)),
        )[0]
    )
    assert pr.parse_prior(json.loads(out.read_text())) == prior
    # a spec left on the earlier rule set cannot be a new trial: no prior, and the fix
    with pytest.raises(pr.PriorError, match="set `gate_rules: 3` in the spec"):
        pr.write_prior(
            "unused", expected_ic=0.03, ic_source="s", info=ts_spec(2), ledger_hashes=[]
        )
    # a spec with a recorded trial is never told to change: the ledger answers first
    with pytest.raises(pr.PriorError, match="after its trial") as refused:
        pr.write_prior(
            "unused",
            expected_ic=0.03,
            ic_source="s",
            info=ts_spec(1),
            ledger_hashes=[ts_spec(1).spec_hash],
        )
    assert "gate_rules" not in str(refused.value)
    # the conditional test has no rule sets: the UP-8 table, whatever is current
    _, cond = pr.write_prior(
        "unused",
        expected_ic=0.05,
        ic_source="s",
        info=ts_spec(1, kind="condition", universe_rules=2),
        ledger_hashes=[],
        written_by="test",
    )
    assert (cond.gate_rules, cond.source) == (1, "up8_table")
    assert cond.method.startswith("UP-8 condition table")


def test_a_prior_refuses_a_rule_set_that_is_not_current(repo_with_tables):
    # the tests record under rule set 1 (conftest): a spec declaring 2 is refused there
    with pytest.raises(pr.PriorError, match="judged under rule set 1"):
        pr.write_prior(
            "unused", expected_ic=0.03, ic_source="s", info=ts_spec(2), ledger_hashes=[]
        )


def test_a_prior_names_the_table_of_its_rule_set():
    raw = prior_json("h", 0.4)  # no gate_rules: a file written before rule sets existed
    assert pr.parse_prior(raw).gate_rules == 1
    assert (
        pr.parse_prior(dict(raw, gate_rules=2, source="rule_set_2_table")).gate_rules
        == 2
    )
    for bad in (dict(raw, gate_rules=2), dict(raw, source="rule_set_2_table")):
        with pytest.raises(pr.PriorError, match="is not the table of gate rule set"):
            pr.parse_prior(bad)
    with pytest.raises(pr.PriorError, match="no gate rule sets"):
        pr.parse_prior(
            dict(
                raw,
                spec_kind="condition",
                test="condition",
                scope="time_series",
                gate_rules=2,
            )
        )


def test_spec_info_reads_the_rule_set_a_signal_declares():
    path = REAL_REPO / "alpha_research/research/signals/tsmom_12_1_track_a/signal.yaml"
    assert (
        pr.spec_info(path).gate_rules == 1
    )  # recorded before rule sets: set 1 for life


def test_the_power_command_reads_the_current_rule_set(
    capsys, record_under_live_rule_sets
):
    args = [
        "power",
        "--test",
        "screen",
        "--universe",
        "track_a",
        "--scope",
        "time_series",
    ]
    assert main(args + ["--ic", "0.03"]) == 0
    assert "UP-29 rule set 3 screen table" in capsys.readouterr().out
    assert main(args + ["--ic", "0.03", "--gate-rules", "1"]) == 0
    assert "UP-8 screen table" in capsys.readouterr().out
    assert main(args + ["--ic", "0.03", "--gate-rules", "4"]) == 1
    assert "no quick-screen power table" in capsys.readouterr().out


def test_write_prior_refuses_after_the_trial_and_without_a_source(repo, table):
    with pytest.raises(pr.PriorError, match="after its trial"):
        pr.write_prior(
            "x",
            expected_ic=0.04,
            ic_source="s",
            info=spec(),
            table_path=table,
            ledger_hashes=["h-demo"],
        )
    with pytest.raises(pr.PriorError, match="--ic-source"):
        pr.write_prior(
            "x", expected_ic=0.04, info=spec(), table_path=table, ledger_hashes=[]
        )
    with pytest.raises(pr.PriorError, match="--universe-note"):
        pr.write_prior(
            "x",
            expected_ic=0.04,
            ic_source="s",
            universe="track_a",
            info=spec(),
            table_path=table,
            ledger_hashes=[],
        )


def test_uncovered_tests_take_a_manual_probability_with_reasoning(repo):
    info = spec(covered=False, kind="condition")
    with pytest.raises(pr.PriorError, match="--pass-probability"):
        pr.write_prior(
            "x", expected_ic=0.04, ic_source="s", info=info, ledger_hashes=[]
        )
    with pytest.raises(pr.PriorError, match="--method"):
        pr.write_prior("x", manual_probability=0.3, info=info, ledger_hashes=[])
    _, prior = pr.write_prior(
        "x",
        manual_probability=0.3,
        manual_method="crisis-month record of the gate",
        info=info,
        ledger_hashes=[],
    )
    assert (prior.source, prior.test, prior.pass_probability) == (
        "manual",
        "condition",
        0.3,
    )


def test_a_covered_test_never_takes_a_typed_probability(repo):
    with pytest.raises(pr.PriorError, match="covers this test"):
        pr.write_prior(
            "x",
            manual_probability=0.9,
            manual_method="I think it works",
            info=spec(),
            ledger_hashes=[],
        )
    with pytest.raises(pr.PriorError, match="manual pass probability"):
        pr.parse_prior(prior_json("h", 0.9, source="manual"))


# --------------------------------------------------------------------------- scoreboard

T0 = datetime(
    2026, 12, 1, 2, 0, tzinfo=timezone.utc
)  # Tuesday of the week of 2026-11-30


def prior_json(spec_hash, p, source="up8_table", spec_id="x"):
    raw = {
        "spec_path": f"alpha_research/research/signals/{spec_id}/signal.yaml",
        "spec_kind": "signal",
        "spec_id": spec_id,
        "spec_hash": spec_hash,
        "test": "screen",
        "scope": "cross_sectional",
        "n_names": 18,
        "asset_class": "etf",
        "universe": "track_a",
        "expected_ic": 0.04,
        "ic_source": "s",
        "n_trials": 1,
        "pass_probability": p,
        "source": source,
        "method": "m",
        "written_at": "2026-11-30T00:00:00+00:00",
        "written_by": "test",
    }
    return raw


def index_of(*versions, on_disk=()):
    index = sb.PriorIndex()
    for raw, committed_at in versions:
        index.add(raw, committed_at)
    index.on_disk.update(on_disk)
    return index


def test_powered_needs_a_prior_for_the_hash_committed_before_the_trial():
    before, after = T0 - timedelta(hours=1), T0 + timedelta(hours=1)
    names = ["a", "b", "c", "d", "e", "f"]
    rows = [
        LedgerRow(
            n, f"h-{n}", "PASS" if n == "a" else "FAIL", (), T0.replace(tzinfo=None)
        )
        for n in names
    ]
    specs = [
        SpecFile(
            "signal", n, f"h-{n}", f"alpha_research/research/signals/{n}/signal.yaml"
        )
        for n in names
    ]
    priors = index_of(
        (prior_json("h-a", 0.5, spec_id="a"), before),
        (prior_json("h-b", 0.1, spec_id="b"), before),
        (prior_json("h-c", 0.5, spec_id="c"), after),
        (prior_json("h-e-older-spec", 0.5, spec_id="e"), before),
        on_disk={"h-f"},
    )
    trials = sb.build_trials(rows, specs, priors)
    status = {t.signal_id: t.prior_status for t in trials}
    assert status == {
        "a": "registered",
        "b": "registered",
        "c": "prior committed after the trial",
        "d": "no prior",
        "e": "prior written for another spec hash",
        "f": "prior not committed",
    }
    [week] = sb.summarize(trials, [date(2026, 11, 30)])
    assert week == {
        "week_start": "2026-11-30",
        "trials": 6,
        "quick": 6,
        "conditional": 0,
        "powered": 1,
        "with_prior": 2,
        "expected_passes": 0.6,
        "passes": 1,
        "passes_with_prior": 1,
    }
    text = sb.render(sb.summarize(trials, [date(2026, 11, 30)]), trials, T0)
    assert "| 2026-11-30 (to date) | 6 | 1 | 2 | 0.60 | 1 |" in text
    assert "a [signal] PASS — powered: registered, p=0.50 (up8_table)" in text


def test_the_pretrial_line_is_the_one_in_force_when_the_prior_was_written():
    """DX130: 10% for priors written from 2026-12-13 01:30 SGT, 20% for every older one."""
    last_old = datetime(2026, 12, 13, 1, 29, 59, tzinfo=SGT)
    first_new = datetime(2026, 12, 13, 1, 30, tzinfo=SGT)
    assert (lp.powered_min(last_old), lp.powered_min(first_new)) == (0.20, 0.10)
    assert lp.powered_min(datetime(2026, 12, 12, 17, 30)) == 0.10  # naive is UTC

    def prior(p, at):
        return pr.parse_prior(dict(prior_json("h", p), written_at=at.isoformat()))

    assert not prior(0.15, last_old).powered and prior(0.15, first_new).powered
    assert not prior(0.0999, first_new).powered and prior(0.10, first_new).powered


def test_the_scoreboard_judges_each_trial_by_its_own_prior_s_line():
    """The same 15% in the same week: powered only when the prior was written under DX130."""
    old = datetime(2026, 12, 12, 9, tzinfo=SGT)
    new = old + timedelta(days=1)
    ran = new + timedelta(hours=2)
    rows = [LedgerRow(n, f"h-{n}", "FAIL", (), ran) for n in ("old", "new")]
    priors = index_of(
        *(
            (
                dict(prior_json(f"h-{n}", 0.15, spec_id=n), written_at=at.isoformat()),
                at,
            )
            for n, at in (("old", old), ("new", new))
        )
    )
    trials = sb.build_trials(rows, [], priors)
    assert {t.signal_id: (t.pretrial_line, t.powered) for t in trials} == {
        "old": (0.20, False),
        "new": (0.10, True),
    }
    week = sb.summarize(trials, [date(2026, 12, 7)])
    assert (week[0]["trials"], week[0]["powered"]) == (2, 1)
    text = sb.render(week, trials, ran)
    assert "old [signal] FAIL — not powered: registered, p=0.15 (up8_table)" in text
    assert "line 20%" in text and "line 10%" in text
    assert ">= 10% (DX130), or 20% for a prior written before 2026-12-13 01:30" in text


def test_an_older_prior_for_the_hash_still_counts_after_a_later_rewrite():
    rows = [LedgerRow("a", "h-a", "FAIL", (), T0)]
    specs = [SpecFile("signal", "a", "h-a2", "s/a/signal.yaml")]
    priors = index_of(
        (prior_json("h-a2", 0.6, spec_id="a"), T0 + timedelta(days=2)),  # a new spec
        (prior_json("h-a", 0.3, spec_id="a"), T0 - timedelta(days=1)),
        (prior_json("h-a", 0.3, spec_id="a"), T0 + timedelta(days=3)),  # moved later
    )
    [trial] = sb.build_trials(rows, specs, priors)
    assert (
        trial.prior_status,
        trial.pass_probability,
        trial.powered,
        trial.kind,
    ) == ("registered", 0.3, True, "signal")


def test_a_manual_probability_never_counts_for_a_quick_screen():
    rows = [LedgerRow("a", "h-a", "FAIL", (), T0)]
    typed = prior_json("h-a", 0.9, source="manual", spec_id="a")
    [trial] = sb.build_trials(rows, [], index_of((typed, T0 - timedelta(days=1))))
    assert (trial.prior_status, trial.powered, trial.kind) == (
        "no valid prior for this spec hash",
        False,
        "signal",
    )


def test_a_rerun_is_not_a_new_trial():
    week1 = datetime(2026, 11, 24, 3, 0)
    rows = [
        LedgerRow("a", "h-a", "FAIL", (), week1),
        LedgerRow("a", "h-a", "PASS", (), T0.replace(tzinfo=None)),
        # a research-pack re-run whose verdict flipped, held for the owner
        LedgerRow("a", "h-a:rerun1", "HELD:FAIL", (), T0.replace(tzinfo=None)),
        LedgerRow("b", "h-b", "FAIL", (), T0.replace(tzinfo=None)),
    ]
    assert sb.trials_in_week(rows, date(2026, 11, 23)) == 1
    assert sb.trials_in_week(rows, date(2026, 11, 30)) == 1
    trials = sb.build_trials(rows, [], sb.PriorIndex())
    assert sorted(t.spec_hash for t in trials) == ["h-a", "h-b"]
    a = next(t for t in trials if t.signal_id == "a")
    assert a.week == date(2026, 11, 23) and a.verdict == "PASS" and a.kind == "unknown"


def test_git_index_keeps_every_version_across_rewrites_and_moves(tmp_path):
    def git(*args, when=None):
        env = dict(os.environ)
        if when:
            env.update(GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when)
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            env=env,
        )

    git("init", "-q")
    signals = tmp_path / "alpha_research" / "research" / "signals"
    (signals / "a").mkdir(parents=True)
    path = signals / "a" / "prior.json"
    path.write_text(json.dumps(prior_json("h-a", 0.3, spec_id="a")))
    git("add", ".")
    git("commit", "-qm", "v1", when="2026-11-30T10:00:00+08:00")
    path.write_text(json.dumps(prior_json("h-a2", 0.6, spec_id="a")))
    git("commit", "-qam", "v2", when="2026-12-02T10:00:00+08:00")
    git(
        "mv",
        "alpha_research/research/signals/a",
        "alpha_research/research/signals/a_moved",
    )
    git("commit", "-qm", "move", when="2026-12-03T10:00:00+08:00")
    (signals / "b").mkdir()
    (signals / "b" / "prior.json").write_text(json.dumps(prior_json("h-b", 0.4)))

    index = sb.git_prior_index(tmp_path)
    utc = timezone.utc
    assert [v[1] for v in index.versions("h-a")] == [
        datetime(2026, 11, 30, 2, tzinfo=utc)
    ]
    assert [v[1] for v in index.versions("h-a2")] == [
        datetime(2026, 12, 3, 2, tzinfo=utc),
        datetime(2026, 12, 2, 2, tzinfo=utc),
    ]
    assert index.on_disk == {"h-a2", "h-b"} and index.spec_ids == {"a"}
    # the trial ran after v2 and before the move: the move does not make the prior late
    rows = [LedgerRow("a_moved", "h-a2", "FAIL", (), datetime(2026, 12, 2, 12, 0))]
    [trial] = sb.build_trials(rows, [], index)
    assert (trial.prior_status, trial.pass_probability) == ("registered", 0.6)


@pytest.fixture
def config_at_candidate_set_3(tmp_path, monkeypatch):
    """The repo's config with the UP-29 candidate block: screen rule set 3 is current."""
    import yaml

    from alpha_research.factory import config as fc

    raw = yaml.safe_load(fc.CONFIG_PATH.read_text()) or {}
    cand = REAL_REPO / "docs/calibration/UP-29_candidate_rule_set_3.yaml"
    raw["gate_rules"] = yaml.safe_load(cand.read_text())["gate_rules"]
    path = tmp_path / "factory_config.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False))
    monkeypatch.setattr(fc, "CONFIG_PATH", path)
    fc._load.cache_clear()
    yield
    fc._load.cache_clear()


def test_a_set_3_spec_reads_the_set_3_table(
    repo_with_tables, config_at_candidate_set_3
):
    # UP-29 (DX95): once set 3 is current, a new spec declares it and its prior is read
    # on the set-3 table; a spec still on set 2 is refused, as set 1 was under set 2
    _, prior = pr.write_prior(
        "unused",
        expected_ic=0.03,
        ic_source="paper X table 3, halved",
        info=ts_spec(3),
        ledger_hashes=[],
        written_by="test",
    )
    table = repo_with_tables / pr.SCREEN_POWER_TABLES[3]
    assert (prior.gate_rules, prior.source) == (3, "rule_set_3_table")
    assert prior.method.startswith(
        "UP-29 rule set 3 screen table, track_a, time_series"
    )
    assert prior.power_table_sha256 == hashlib.sha256(table.read_bytes()).hexdigest()
    assert (
        prior.pass_probability
        == pr.pass_probability(
            "screen",
            "track_a",
            "time_series",
            0.03,
            1,
            pr.load_power_table(table, tests=("screen",)),
        )[0]
    )
    with pytest.raises(pr.PriorError, match="set `gate_rules: 3` in the spec"):
        pr.write_prior(
            "unused", expected_ic=0.03, ic_source="s", info=ts_spec(2), ledger_hashes=[]
        )
