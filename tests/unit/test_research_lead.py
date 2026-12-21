"""Research lead (UP-24, DX44): weekly plan, scoreboard, the retired pass-chance tables."""

import json
from datetime import date, datetime, timedelta, timezone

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


def test_a_trial_goal_needs_no_pass_chance_and_an_old_plan_still_loads():
    """DX165: the number is not asked for; a plan saved with one is still a plan."""
    raw = plan_dict()
    assert lp.parse_plan(raw).goals[0].pass_probability == 0.4
    del raw["goals"][0]["pass_probability"]
    assert lp.parse_plan(raw).goals[0].pass_probability is None


@pytest.mark.parametrize("command", ["prior", "power"])
def test_the_pass_chance_commands_refuse(command, capsys):
    """Whatever options an old note gives, nothing is computed or written (DX165)."""
    assert main([command, "some/signal.yaml", "--ic", "0.04", "--test", "screen"]) == 2
    out = capsys.readouterr().out
    assert "DX165" in out and "economic_case" in out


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


# ------------------------------------- pass-chance tables, kept to replay finished studies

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


# --------------------------------------------------------------------------- scoreboard

T0 = datetime(
    2026, 12, 1, 2, 0, tzinfo=timezone.utc
)  # Tuesday of the week of 2026-11-30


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
    trials = sb.build_trials(rows, [])
    assert sorted(t.spec_hash for t in trials) == ["h-a", "h-b"]
    a = next(t for t in trials if t.signal_id == "a")
    assert a.week == date(2026, 11, 23) and a.verdict == "PASS" and a.kind == "unknown"


def test_the_scoreboard_counts_trials_and_passes():
    """The powered and expected columns went with the pass chance; the count did not move."""
    rows = [
        LedgerRow(
            n, f"h-{n}", "PASS" if n == "a" else "FAIL", (), T0.replace(tzinfo=None)
        )
        for n in "abc"
    ]
    specs = [SpecFile("condition", "b", "h-b", "c/b/condition.yaml")]
    specs += [SpecFile("signal", n, f"h-{n}", f"s/{n}/signal.yaml") for n in "ac"]
    trials = sb.build_trials(rows, specs)
    [week] = sb.summarize(trials, [date(2026, 11, 30)])
    assert week == {
        "week_start": "2026-11-30",
        "trials": 3,
        "quick": 2,
        "conditional": 1,
        "passes": 1,
    }
    assert sb.trials_in_week(rows, date(2026, 11, 30)) == 3  # what the cap is held to
    text = sb.render([week], trials, T0)
    assert "| 2026-11-30 (to date) | 3 | 1 |" in text
    assert "a [signal] PASS" in text and "powered" not in text.lower()
