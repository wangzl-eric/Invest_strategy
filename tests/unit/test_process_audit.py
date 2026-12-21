"""UP-18: the process audit — each rule against a planted error, then the readers, then the command."""

import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from alpha_research.audit import checks, sources
from alpha_research.audit.__main__ import main
from alpha_research.audit.checks import (
    FAIL,
    NOT_RUN,
    PASS,
    Card,
    CheckoutState,
    LedgerRow,
    OpenPR,
    ScreenLine,
    SpecFile,
)

pytestmark = pytest.mark.unit

NOW = datetime(2026, 11, 13, 1, 0, tzinfo=timezone.utc)
BEFORE_GATE = datetime(2026, 11, 8, 17, 3, tzinfo=timezone.utc)
AFTER_GATE = datetime(2026, 11, 12, 5, 3, tzinfo=timezone.utc)


def h(name: str) -> str:
    return hashlib.sha256(name.encode()).hexdigest()


def row(signal, verdict="FAIL", ideas=("IDEA-051",), when=BEFORE_GATE):
    return LedgerRow(signal, h(signal), verdict, tuple(ideas), when)


def spec(signal, kind="signal", **precheck):
    path = f"alpha_research/research/{kind}s/{signal}/{kind}.yaml"
    return SpecFile(kind, signal, h(signal), path, **precheck)


def line(signal, verdict="FAIL"):
    return ScreenLine(verdict, signal, h(signal)[:12])


def card(idea, status, *lines):
    return Card(idea, status, tuple(lines))


def world():
    """A small consistent research state: two ideas screened, one gate tested, one idea waiting."""
    rows = [
        row("carry_ts", "PASS", ["IDEA-049"]),
        row("carry_xs", "FAIL", ["IDEA-049"]),
        row("dollar_trend", "FAIL", ["IDEA-051"]),
        row("cond_vix_gate", "FAIL", ["IDEA-047"]),
    ]
    specs = [
        spec("carry_ts"),
        spec("carry_xs"),
        spec("dollar_trend"),
        spec("cond_vix_gate", kind="condition"),
    ]
    cards = [
        card(
            "IDEA-047", "unvalidated"
        ),  # a conditioner: the gate's verdict is not its own
        card("IDEA-049", "screened-pass", line("carry_ts", "PASS"), line("carry_xs")),
        card("IDEA-051", "screened-fail", line("dollar_trend")),
        card("IDEA-099", "unvalidated"),  # never screened
    ]
    return rows, specs, cards


def swap(cards, new):
    return [new if c.idea_id == new.idea_id else c for c in cards]


def said(result, *words):
    text = " | ".join(result.problems)
    return all(word in text for word in words)


# ---------------------------------------------------------------------------
# 1 — cards agree with the ledger
# ---------------------------------------------------------------------------


def test_cards_green():
    result = checks.check_cards(*world())
    assert result.status == PASS and not result.problems
    assert result.summary == "3 quick screens on 2 cards, 1 conditional"


def test_cards_planted_error_a_failed_idea_is_still_in_the_queue():
    """The error of 2026-11-11: the ledger holds the FAIL, the card on main still says ready."""
    rows, specs, cards = world()
    cards = swap(cards, card("IDEA-051", "unvalidated"))
    result = checks.check_cards(rows, specs, cards)
    assert result.status == FAIL
    assert said(result, "card IDEA-051 is `unvalidated`", "FAIL", "idea queue")
    assert said(result, "`dollar_trend`", "has no *screen:* line")


def test_cards_planted_error_the_record_has_not_landed_in_this_checkout():
    """Same error seen from a stale checkout: the row is in the shared ledger, its spec is not here."""
    rows, specs, cards = world()
    specs = [s for s in specs if s.spec_id != "dollar_trend"]
    cards = swap(cards, card("IDEA-051", "unvalidated"))
    result = checks.check_cards(rows, specs, cards)
    assert result.status == FAIL
    assert said(result, "`dollar_trend`", "no spec file with this hash")
    assert said(result, "card IDEA-051 is `unvalidated`")
    assert "1 without a spec file" in result.summary


def test_cards_planted_error_the_spec_was_edited_after_the_trial():
    rows, specs, cards = world()
    edited = SpecFile(
        "signal", "dollar_trend", h("dollar_trend, edited"), "x/signal.yaml"
    )
    specs = [edited if s.spec_id == "dollar_trend" else s for s in specs]
    result = checks.check_cards(rows, specs, cards)
    assert result.status == FAIL
    assert said(
        result, "`dollar_trend`", "x/signal.yaml now hashes to", "changed after"
    )


def test_cards_a_renamed_spec_is_the_same_trial():
    rows, specs, cards = world()
    renamed = SpecFile("signal", "dollar_trend_v2", h("dollar_trend"), "y/signal.yaml")
    specs = [renamed if s.spec_id == "dollar_trend" else s for s in specs]
    assert checks.check_cards(rows, specs, cards).status == PASS


def test_cards_a_screen_names_a_card_that_does_not_exist():
    rows, specs, cards = world()
    rows.append(row("oil_shock", "FAIL", ["IDEA-777"]))
    specs.append(spec("oil_shock"))
    result = checks.check_cards(rows, specs, cards)
    assert result.status == FAIL and said(result, "card IDEA-777 does not exist")


def test_cards_a_screen_names_no_card():
    rows, specs, cards = world()
    rows.append(row("orphan", "FAIL", []))
    specs.append(spec("orphan"))
    result = checks.check_cards(rows, specs, cards)
    assert result.status == FAIL and said(result, "`orphan`", "names no idea card")


def test_cards_line_missing_or_with_another_verdict():
    rows, specs, cards = world()
    no_line = swap(cards, card("IDEA-051", "screened-fail"))
    result = checks.check_cards(rows, specs, no_line)
    assert result.status == FAIL and said(result, "IDEA-051 has no *screen:* line")

    dry_run_only = swap(
        cards, card("IDEA-051", "screened-fail", line("dollar_trend", "PROVISIONAL"))
    )
    result = checks.check_cards(rows, specs, dry_run_only)
    assert result.status == FAIL and said(result, "IDEA-051 records PROVISIONAL")


def test_cards_a_pass_the_card_does_not_show():
    rows, specs, cards = world()
    cards = swap(
        cards,
        card("IDEA-049", "screened-fail", line("carry_ts", "PASS"), line("carry_xs")),
    )
    result = checks.check_cards(rows, specs, cards)
    assert result.status == FAIL
    assert said(result, "card IDEA-049 is `screened-fail`", "PASS for `carry_ts`")


@pytest.mark.parametrize(
    "status, ok",
    [
        ("screened-fail", True),
        ("graveyard", True),
        ("selected", True),  # picked again for a new spec
        ("screening", True),
        ("unvalidated", False),
        ("screened-pass", False),
        ("proposal", False),
        ("pooled", False),
    ],
)
def test_cards_status_after_a_fail(status, ok):
    rows, specs, cards = world()
    cards = swap(cards, card("IDEA-051", status, line("dollar_trend")))
    assert (checks.check_cards(rows, specs, cards).status == PASS) is ok


@pytest.mark.parametrize(
    "status, ok",
    [
        ("screened-pass", True),
        ("proposal", True),
        ("formal-review", True),
        ("pooled", True),
        ("graveyard", True),  # an adversarial no-go that found an artefact
        ("unvalidated", False),
        ("screening", False),
        ("screened-fail", False),
    ],
)
def test_cards_status_after_a_pass(status, ok):
    rows, specs, cards = world()
    cards = swap(
        cards, card("IDEA-049", status, line("carry_ts", "PASS"), line("carry_xs"))
    )
    assert (checks.check_cards(rows, specs, cards).status == PASS) is ok


def test_cards_a_card_claims_a_verdict_the_ledger_does_not_hold():
    rows, specs, cards = world()
    invented = swap(cards, card("IDEA-099", "screened-fail", line("never_ran")))
    result = checks.check_cards(rows, specs, invented)
    assert result.status == FAIL
    assert said(result, "IDEA-099 records a FAIL for `never_ran`", "no such screen")

    bare = swap(cards, card("IDEA-099", "screened-pass"))
    result = checks.check_cards(rows, specs, bare)
    assert result.status == FAIL
    assert said(result, "IDEA-099 is `screened-pass`", "no quick screen")

    bare_fail = swap(cards, card("IDEA-099", "screened-fail"))
    result = checks.check_cards(rows, specs, bare_fail)
    assert result.status == FAIL and said(result, "IDEA-099 is `screened-fail`")


def test_cards_a_conditional_fail_can_close_its_card():
    """A card set to screened-fail on a conditional FAIL (written back as PROVISIONAL) agrees."""
    rows, specs, cards = world()
    cards = swap(
        cards,
        card("IDEA-047", "screened-fail", line("cond_vix_gate", "PROVISIONAL")),
    )
    assert checks.check_cards(rows, specs, cards).status == PASS


def test_cards_a_conditional_pass_does_not_make_a_screened_pass():
    rows, specs, cards = world()
    rows = [
        r if r.signal_id != "cond_vix_gate" else row(r.signal_id, "PASS", r.idea_ids)
        for r in rows
    ]
    cards = swap(cards, card("IDEA-047", "screened-pass"))
    result = checks.check_cards(rows, specs, cards)
    assert result.status == FAIL and said(result, "IDEA-047 is `screened-pass`")


def test_cards_a_hash_less_line_matches_by_signal_id():
    rows, specs, cards = world()
    cards = swap(
        cards, card("IDEA-051", "screened-fail", ScreenLine("FAIL", "dollar_trend"))
    )
    assert checks.check_cards(rows, specs, cards).status == PASS


def test_cards_the_newest_row_of_a_spec_counts():
    rows, specs, cards = world()
    rows.append(row("dollar_trend", "PASS", ["IDEA-051"], AFTER_GATE))  # a re-run
    result = checks.check_cards(rows, specs, cards)
    assert result.status == FAIL and said(result, "IDEA-051", "PASS")


def test_cards_a_spec_that_does_not_load_is_a_problem():
    rows, specs, cards = world()
    result = checks.check_cards(rows, specs, cards, ["x/signal.yaml does not load"])
    assert result.status == FAIL and said(result, "does not load")


# ---------------------------------------------------------------------------
# 2 — no research PR open longer than 48 hours
# ---------------------------------------------------------------------------


def pr(number, hours, branch="claude/up-18-process-audit", files=()):
    return OpenPR(
        number, f"PR {number}", branch, NOW - timedelta(hours=hours), tuple(files)
    )


def test_prs_planted_error_an_autopilot_pr_left_open_for_days():
    old = pr(108, 96, branch="claude/rf-auto-20261108-am")
    result = checks.check_open_prs([old, pr(121, 3)], NOW)
    assert result.status == FAIL and said(result, "#108", "4.0 days")
    assert result.summary.startswith("1 research PR open, 1 longer than 48 h (2 open")


def test_prs_a_fresh_research_pr_is_fine():
    result = checks.check_open_prs(
        [pr(120, 10, branch="claude/rf-auto-20261112-pm")], NOW
    )
    assert result.status == PASS


def test_prs_an_old_tooling_pr_is_not_a_research_pr():
    files = [
        "alpha_research/audit/checks.py",
        "alpha_research/research/STRATEGY_TRACKER.md",
    ]
    result = checks.check_open_prs([pr(121, 500, files=files)], NOW)
    assert result.status == PASS
    assert result.summary.startswith("0 research PRs open")


@pytest.mark.parametrize(
    "path, research",
    [
        ("knowledge/reports/IDEAS.md", True),
        ("knowledge/brain/VERDICTS.md", True),
        ("alpha_research/research/RESEARCH_INDEX.md", True),
        ("alpha_research/research/signals/oil_shock_idea054/signal.yaml", True),
        ("alpha_research/research/conditions/cond_x/report.md", True),
        ("alpha_research/research/pool/sector_rotation_v1/manifest.yaml", True),
        ("alpha_research/research/strategies/x/proposal.md", True),
        ("alpha_research/research/STRATEGY_TRACKER.md", False),
        ("alpha_research/research/tracker/2026-12-21_G220_rf-team-g220-x.md", False),
        ("alpha_research/signals/library/oil.py", False),
        ("knowledge/reports/IDEAS.md.bak", False),
    ],
)
def test_prs_what_counts_as_a_research_record(path, research):
    assert checks.is_research_pr(pr(1, 1, files=[path])) is research


def test_prs_the_48_hour_edge():
    assert (
        checks.check_open_prs(
            [pr(1, 47.9, files=["knowledge/reports/IDEAS.md"])], NOW
        ).status
        == PASS
    )
    assert (
        checks.check_open_prs(
            [pr(1, 48.1, files=["knowledge/reports/IDEAS.md"])], NOW
        ).status
        == FAIL
    )


# ---------------------------------------------------------------------------
# 3 — a clear pre-check for every recorded screen
# ---------------------------------------------------------------------------


def cleared(signal, when=AFTER_GATE - timedelta(hours=2), **over):
    fields = {
        "precheck_status": "clear",
        "precheck_spec_hash": h(signal),
        "precheck_checked_at": when,
    }
    return spec(signal, **{**fields, **over})


def test_prechecks_screens_before_the_gate_are_counted_not_judged():
    rows, specs, _ = world()
    result = checks.check_prechecks(rows, specs)
    assert result.status == PASS
    assert result.summary == "no screen recorded since the pre-check gate (2026-11-11)"
    assert result.notes == [
        "4 screens recorded before the gate have no pre-check; counted, not judged"
    ]


def test_prechecks_green_since_the_gate():
    rows = [row("oil_shock", when=AFTER_GATE)]
    result = checks.check_prechecks(rows, [cleared("oil_shock")])
    assert result.status == PASS and "1 with a clear pre-check" in result.summary


@pytest.mark.parametrize(
    "spec_file, words",
    [
        (spec("oil_shock"), ["no precheck.json beside"]),
        (cleared("oil_shock", precheck_status="hold"), ["`hold`", "was recorded"]),
        (
            spec("oil_shock", precheck_status="invalid", precheck_detail="bad json"),
            ["not a valid pre-check", "bad json"],
        ),
        (
            cleared("oil_shock", precheck_spec_hash=h("another spec")),
            ["cleared spec", "not the recorded one"],
        ),
        (
            cleared("oil_shock", when=AFTER_GATE + timedelta(minutes=5)),
            ["not dated before the trial"],
        ),
        (cleared("oil_shock", when=None), ["not dated before the trial"]),
        (None, ["no spec file with this hash"]),
    ],
)
def test_prechecks_planted_errors(spec_file, words):
    rows = [row("oil_shock", when=AFTER_GATE)]
    result = checks.check_prechecks(rows, [spec_file] if spec_file else [])
    assert result.status == FAIL and said(result, "`oil_shock`", *words)


def test_prechecks_of_two_files_with_one_hash_the_rows_own_id_wins():
    rows = [row("oil_shock", when=AFTER_GATE)]
    twin = SpecFile("signal", "oil_shock_copy", h("oil_shock"), "copy/signal.yaml")
    for specs in ([twin, cleared("oil_shock")], [cleared("oil_shock"), twin]):
        assert checks.check_prechecks(rows, specs).status == PASS
    assert (
        checks.check_prechecks(rows, [twin]).status == FAIL
    )  # the copy has no pre-check


def test_prechecks_planted_error_the_spec_was_edited_after_the_trial():
    rows = [row("oil_shock", when=AFTER_GATE)]
    edited = cleared("oil_shock")
    edited = SpecFile(
        "signal",
        "oil_shock",
        h("oil_shock, edited"),
        "x/signal.yaml",
        "clear",
        h("oil_shock, edited"),
        edited.precheck_checked_at,
    )
    result = checks.check_prechecks(rows, [edited])
    assert result.status == FAIL and said(
        result, "now hashes to", "no pre-check can be shown"
    )


def test_prechecks_a_rerun_after_the_gate_needs_one():
    rows = [row("dollar_trend"), row("dollar_trend", when=AFTER_GATE)]
    assert checks.check_prechecks(rows, [spec("dollar_trend")]).status == FAIL
    assert checks.check_prechecks(rows, [cleared("dollar_trend")]).status == PASS


def test_prechecks_a_row_without_a_time_is_judged():
    rows = [row("oil_shock", when=None)]
    assert checks.check_prechecks(rows, [spec("oil_shock")]).status == FAIL


# ---------------------------------------------------------------------------
# 4 — ledger, research index and Notion Experiments agree on the count
# ---------------------------------------------------------------------------


def test_index_green():
    rows, _, _ = world()
    ids = ["cond_vix_gate", "carry_xs", "carry_ts", "dollar_trend"]
    result = checks.check_index(rows, ids)
    assert result.status == PASS and result.summary == "ledger 4, research index 4"


def test_index_planted_error_a_screen_missing_from_the_index():
    rows, _, _ = world()
    result = checks.check_index(rows, ["carry_ts", "carry_xs", "cond_vix_gate"])
    assert result.status == FAIL
    assert said(result, "in the ledger, not in the index: `dollar_trend`")
    assert result.summary == "ledger 4, research index 3"


def test_index_planted_error_a_test_the_ledger_does_not_hold():
    rows, _, _ = world()
    ids = ["carry_ts", "carry_xs", "cond_vix_gate", "dollar_trend", "dry_run_only"]
    result = checks.check_index(rows, ids)
    assert result.status == FAIL
    assert said(result, "in the index, not in the ledger: `dry_run_only`")


def test_index_same_count_other_screens_still_fails():
    rows, _, _ = world()
    ids = ["carry_ts", "carry_xs", "cond_vix_gate", "something_else"]
    assert checks.check_index(rows, ids).status == FAIL


def test_index_file_missing():
    rows, _, _ = world()
    result = checks.check_index(rows, None)
    assert result.status == FAIL and said(result, "RESEARCH_INDEX.md is not in")


def test_notion_count():
    rows, _, _ = world()
    assert checks.check_notion_count(rows, 4).status == PASS
    wrong = checks.check_notion_count(rows, 5)
    assert wrong.status == FAIL and said(wrong, "ledger 4, Notion Experiments 5")
    missing = checks.check_notion_count(rows, None)
    assert missing.status == NOT_RUN and "--notion-experiments" in missing.summary


def test_notion_count_is_compared_with_the_number_of_trials():
    rows, _, _ = world()
    rows.append(row("dollar_trend", when=AFTER_GATE))  # a re-run: same spec, same trial
    assert checks.check_notion_count(rows, 4).status == PASS
    rows.append(
        LedgerRow("dollar_trend", h("dollar_trend, edited"), "FAIL", ("IDEA-051",))
    )
    assert (
        checks.check_notion_count(rows, 5).status == PASS
    )  # an edited spec is a new trial
    assert checks.check_index(rows, checks.screen_ids(rows)).status == PASS


def test_a_rerun_is_one_screen():
    rows, _, _ = world()
    rows.append(row("dollar_trend", when=AFTER_GATE))
    assert checks.screen_ids(rows) == [
        "carry_ts",
        "carry_xs",
        "cond_vix_gate",
        "dollar_trend",
    ]


# ---------------------------------------------------------------------------
# 5 — research_pack check --all
# ---------------------------------------------------------------------------


def test_research_pack_green():
    out = "OK   carry_ts: f2dd76946b9c2d4b\nSKIP old@0f63c0e1: legacy run\n"
    result = checks.check_research_pack(0, out)
    assert result.status == PASS and result.summary == "1 OK, 0 failed, 1 skipped"


def test_research_pack_planted_error_a_stale_report():
    out = "OK   carry_ts: f2dd\nFAIL carry_xs: 54aa · report.md is older than the stages\n"
    result = checks.check_research_pack(1, out)
    assert result.status == FAIL and said(result, "FAIL carry_xs", "older than")
    assert result.summary == "1 OK, 1 failed, 0 skipped"


def test_research_pack_crash_and_no_run():
    crash = checks.check_research_pack(1, "", "Traceback ...\nImportError: boom")
    assert crash.status == FAIL and said(crash, "exit code 1: ImportError: boom")
    assert checks.check_research_pack(None, "", "did not finish").status == NOT_RUN


# ---------------------------------------------------------------------------
# 6 — the main checkout is not behind origin/main
# ---------------------------------------------------------------------------


def checkout(label="main checkout", behind=0, **over):
    fields = {"path": "/repo", "branch": "main", "head": "a50fbaa", "behind": behind}
    return CheckoutState(label, **{**fields, **over})


def test_not_behind_green():
    states = [checkout(), checkout("audited checkout", branch="claude/up-18")]
    result = checks.check_not_behind(states)
    assert (
        result.status == PASS
        and "main checkout at a50fbaa (main), 0 behind" in result.summary
    )


def test_not_behind_planted_error_a_stale_main_checkout():
    result = checks.check_not_behind([checkout(behind=7)])
    assert result.status == FAIL
    assert said(result, "the main checkout is 7 commits behind origin/main")


def test_not_behind_planted_error_the_audited_checkout_is_stale():
    states = [checkout(), checkout("audited checkout", behind=1, branch="")]
    result = checks.check_not_behind(states)
    assert result.status == FAIL
    assert said(result, "the audited checkout is 1 commit behind origin/main")


def test_not_behind_cannot_tell():
    assert checks.check_not_behind([checkout()], "no network").status == NOT_RUN
    broken = [checkout(behind=None, error="not a git checkout")]
    assert checks.check_not_behind(broken).status == NOT_RUN
    assert checks.check_not_behind([]).status == NOT_RUN


# ---------------------------------------------------------------------------
# Red or green
# ---------------------------------------------------------------------------


def res(status):
    return checks.CheckResult("1", "t", status, "s")


def test_verdict():
    assert checks.verdict([res(PASS), res(PASS)])[:2] == ("green", 0)
    assert checks.verdict([res(PASS), res(FAIL), res(NOT_RUN)])[:2] == ("red", 1)
    assert checks.verdict([res(PASS), res(NOT_RUN)])[:2] == ("incomplete", 2)
    assert checks.verdict([res(PASS), res(NOT_RUN)], True)[:2] == ("green", 0)
    assert checks.verdict([res(FAIL)], allow_not_run=True)[:2] == ("red", 1)
    assert checks.verdict([res(PASS), res(FAIL)])[2] == "RED — 1 failed, 1 passed"


# ---------------------------------------------------------------------------
# Readers
# ---------------------------------------------------------------------------


def test_read_ledger(test_db):
    from core.models import SignalLedger

    test_db.add_all(
        [
            SignalLedger(
                signal_id="dollar_trend",
                family="macro_regime",
                spec_hash=h("dollar_trend"),
                verdict="FAIL",
                idea_ids="IDEA-051, IDEA-052",
                created_at=datetime(2026, 11, 8, 17, 3, 21),
            ),
            SignalLedger(
                signal_id="carry_ts",
                family="rates_curve",
                spec_hash=h("carry_ts"),
                verdict="PASS",
                idea_ids="",
            ),
        ]
    )
    test_db.commit()
    rows, why = sources.read_ledger(test_db)
    assert why == "" and [r.signal_id for r in rows] == ["dollar_trend", "carry_ts"]
    assert rows[0].idea_ids == ("IDEA-051", "IDEA-052") and rows[1].idea_ids == ()
    assert rows[0].created_at == datetime(2026, 11, 8, 17, 3, 21, tzinfo=timezone.utc)
    assert rows[1].verdict == "PASS" and rows[1].created_at.tzinfo is timezone.utc


def test_read_ledger_without_the_table():
    session = sessionmaker(bind=create_engine("sqlite:///:memory:"))()
    try:
        rows, why = sources.read_ledger(session)
    finally:
        session.close()
    assert rows is None and "cannot be read" in why


def test_a_missing_sqlite_file_is_not_created(tmp_path):
    there = tmp_path / "ledger.db"
    there.write_bytes(b"")
    missing = tmp_path / "none.db"
    assert sources.ledger_database_missing(make_url(f"sqlite:///{there}")) == ""
    assert "no ledger database" in sources.ledger_database_missing(
        make_url(f"sqlite:///{missing}")
    )
    assert not missing.exists()
    assert sources.ledger_database_missing(make_url("sqlite:///:memory:")) == ""
    assert sources.ledger_database_missing(make_url("postgresql://u@h/db")) == ""


def _signal_yaml(signal_id, variant=None):
    from alpha_research.signals.spec import SignalManifest
    from tests.unit.signal_fixtures import TICKERS
    from tests.unit.test_strategy_thesis import GOOD

    return SignalManifest.model_validate(
        {
            "signal_id": signal_id,
            "family": "test_family",
            "scope": "cross_sectional",
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            "thesis": GOOD,
            "params": {"variant": variant or signal_id},
        }
    )


def test_the_spec_hash_leaves_out_the_id():
    """Why rows are matched to spec files by hash: renaming a spec is not a new trial."""
    assert (
        _signal_yaml("a", "same").spec_hash() == _signal_yaml("b", "same").spec_hash()
    )
    assert _signal_yaml("a").spec_hash() != _signal_yaml("b").spec_hash()


def test_read_specs_and_their_prechecks(tmp_path):
    """The reader against real spec files and pre-checks written the way the checker writes them."""
    from alpha_research.signals.precheck import precheck_path
    from tests.unit.signal_fixtures import cleared as real_precheck

    folder = tmp_path / "alpha_research" / "research" / "signals"
    paths = {}
    for name in ("with_clear", "with_hold", "with_none", "with_junk"):
        paths[name] = folder / name / "signal.yaml"
        paths[name].parent.mkdir(parents=True)
        paths[name].write_text(_signal_yaml(name).to_yaml())
    precheck_path(paths["with_clear"]).write_text(
        real_precheck(paths["with_clear"]).model_dump_json()
    )
    precheck_path(paths["with_hold"]).write_text(
        real_precheck(paths["with_hold"], hold=["look_ahead"]).model_dump_json()
    )
    precheck_path(paths["with_junk"]).write_text(json.dumps({"status": "clear"}))
    broken = folder / "broken" / "signal.yaml"
    broken.parent.mkdir()
    broken.write_text("signal_id: broken\n")

    specs, errors = sources.read_specs(tmp_path)
    by_id = {s.spec_id: s for s in specs}
    assert sorted(by_id) == ["with_clear", "with_hold", "with_junk", "with_none"]
    assert len(errors) == 1 and "signals/broken/signal.yaml does not load" in errors[0]

    clear = by_id["with_clear"]
    assert clear.kind == "signal"
    assert clear.spec_hash == _signal_yaml("with_clear").spec_hash()
    assert clear.path == "alpha_research/research/signals/with_clear/signal.yaml"
    assert (
        clear.precheck_status == "clear" and clear.precheck_spec_hash == clear.spec_hash
    )
    assert clear.precheck_checked_at.tzinfo is timezone.utc
    assert by_id["with_hold"].precheck_status == "hold"
    assert by_id["with_none"].precheck_status == "missing"
    assert by_id["with_junk"].precheck_status == "invalid"
    assert "not a valid pre-check" in by_id["with_junk"].precheck_detail
    assert (
        str(tmp_path) not in by_id["with_junk"].precheck_detail
    )  # the reason, not a long path

    # and the rule on top: recorded after the gate, only the cleared spec passes
    soon = datetime.now(timezone.utc) + timedelta(minutes=5)
    for name, ok in (("with_clear", True), ("with_hold", False), ("with_none", False)):
        recorded = [LedgerRow(name, by_id[name].spec_hash, "FAIL", ("IDEA-051",), soon)]
        assert (checks.check_prechecks(recorded, specs).status == PASS) is ok


def test_read_index_ids_from_the_generated_file(tmp_path, monkeypatch):
    """Parse what the index generator really writes, so a change of its format shows up here."""
    from alpha_research.research_pack import index

    monkeypatch.setattr(index, "repo_root", lambda: tmp_path)
    (tmp_path / index.RESEARCH).mkdir(parents=True)
    pack = "alpha_research/research/signals/carry_ts"
    index.write_markdown(
        [
            index.Test(
                "quick_screen",
                "screen__carry_ts",
                "carry_ts",
                "s",
                pack,
                "PASS",
                "IC 0.2",
            ),
            index.Test(
                "quick_screen",
                "screen__carry_xs",
                "carry_xs",
                "s",
                None,
                "FAIL",
                "IC 0.0",
            ),
            index.Test(
                "conditional_screen",
                "cond__g",
                "cond_vix_gate",
                "s",
                None,
                "FAIL",
                "t 0.4",
            ),
            index.Test(
                "formal_review",
                "review__r",
                "book_v1 · run cc1feaca",
                "s",
                None,
                "KILL",
                "x",
            ),
        ]
    )
    assert sources.read_index_ids(tmp_path) == ["carry_ts", "carry_xs", "cond_vix_gate"]
    assert sources.read_index_ids(tmp_path / "nowhere") is None


def test_read_cards_from_the_real_idea_pool():
    from alpha_research.ideas.funnel import STATUSES

    cards = sources.read_cards()
    assert cards and all(c.idea_id.startswith("IDEA-") for c in cards)
    assert all(c.status in STATUSES for c in cards)
    lines = [ln for c in cards for ln in c.screens]
    assert lines and all(ln.verdict in ("PASS", "FAIL", "PROVISIONAL") for ln in lines)
    assert any(len(ln.spec) == 12 and ln.signal for ln in lines)


def done(stdout="", stderr="", returncode=0):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def test_read_open_prs():
    payload = [
        {
            "number": 120,
            "title": "RF-AUTO run 11 pm",
            "headRefName": "claude/rf-auto-20261112-pm",
            "createdAt": "2026-11-12T05:10:00Z",
            "files": [
                {"path": "knowledge/reports/IDEAS.md", "additions": 3, "deletions": 1}
            ],
        }
    ]
    seen = {}

    def run(cmd, **kwargs):
        seen["cmd"] = cmd
        return done(json.dumps(payload))

    prs, why = sources.read_open_prs(run)
    assert why == "" and seen["cmd"][:3] == ["gh", "pr", "list"]
    assert prs == [
        OpenPR(
            120,
            "RF-AUTO run 11 pm",
            "claude/rf-auto-20261112-pm",
            datetime(2026, 11, 12, 5, 10, tzinfo=timezone.utc),
            ("knowledge/reports/IDEAS.md",),
        )
    ]
    assert sources.read_open_prs(lambda cmd, **k: done("[]")) == ([], "")


def test_read_open_prs_cannot_tell():
    def no_gh(cmd, **kwargs):
        raise FileNotFoundError("gh")

    assert sources.read_open_prs(no_gh) == (
        None,
        "the GitHub CLI (gh) is not installed",
    )
    prs, why = sources.read_open_prs(
        lambda cmd, **k: done(stderr="error connecting to api.github.com", returncode=1)
    )
    assert prs is None and "error connecting" in why
    prs, why = sources.read_open_prs(lambda cmd, **k: done("<html>"))
    assert prs is None and "JSON" in why


def fake_git(behind="0", fetch_code=0):
    def run(cmd, **kwargs):
        args = cmd[3:]
        if args[0] == "fetch":
            return done(
                stderr="fatal: unable to access" if fetch_code else "",
                returncode=fetch_code,
            )
        if args[:2] == ["rev-parse", "--short"]:
            return done("a50fbaa\n")
        if args[:2] == ["rev-parse", "--abbrev-ref"]:
            return done("main\n")
        if args[0] == "rev-list":
            return done(f"{behind}\n")
        raise AssertionError(cmd)

    return run


def test_read_checkouts(monkeypatch, tmp_path):
    monkeypatch.setattr(sources, "shared_root", lambda: tmp_path)
    monkeypatch.setattr(sources, "repo_root", lambda: tmp_path)
    states, fetch_error = sources.read_checkouts(fake_git(behind="3"))
    assert fetch_error == ""
    assert states == [
        CheckoutState("main checkout", str(tmp_path), "main", "a50fbaa", 3)
    ]

    worktree = tmp_path / "worktree"
    worktree.mkdir()
    monkeypatch.setattr(sources, "repo_root", lambda: worktree)
    states, _ = sources.read_checkouts(fake_git())
    assert [s.label for s in states] == ["main checkout", "audited checkout"]

    _, fetch_error = sources.read_checkouts(fake_git(fetch_code=128))
    assert "unable to access" in fetch_error


def test_utc():
    assert sources._utc("2026-11-12T05:10:00Z") == datetime(
        2026, 11, 12, 5, 10, tzinfo=timezone.utc
    )
    assert sources._utc("2026-11-12T13:10:00+08:00") == sources._utc(
        "2026-11-12T05:10:00Z"
    )
    assert sources._utc(datetime(2026, 11, 12, 5, 10)).tzinfo is timezone.utc
    assert sources._utc("yesterday") is None and sources._utc(None) is None


# ---------------------------------------------------------------------------
# The command
# ---------------------------------------------------------------------------


@pytest.fixture
def planted(monkeypatch):
    """Feed the command a research state; tests bend one source to plant an error."""
    rows, specs, cards = world()
    state = {
        "ledger": (rows, ""),
        "cards": cards,
        "specs": (specs, []),
        "index": [r.signal_id for r in rows],
        "prs": ([], ""),
        "pack": (0, "OK   carry_ts: f2dd\n", ""),
        "checkouts": ([checkout()], ""),
        "tracker": [],
        "reports": [],
    }
    monkeypatch.setattr(sources, "read_ledger", lambda: state["ledger"])
    monkeypatch.setattr(sources, "read_cards", lambda: state["cards"])
    monkeypatch.setattr(sources, "read_specs", lambda: state["specs"])
    monkeypatch.setattr(sources, "read_index_ids", lambda: state["index"])
    monkeypatch.setattr(sources, "read_open_prs", lambda: state["prs"])
    monkeypatch.setattr(sources, "run_research_pack_check", lambda: state["pack"])
    monkeypatch.setattr(sources, "read_checkouts", lambda: state["checkouts"])
    monkeypatch.setattr(sources, "read_tracker_problems", lambda: state["tracker"])
    monkeypatch.setattr(sources, "read_report_problems", lambda: state["reports"])
    return state


def test_command_green(planted, capsys):
    assert main(["--notion-experiments", "4"]) == 0
    out = capsys.readouterr().out
    assert "GREEN — 9 passed" in out and "FAIL" not in out and "NOT RUN" not in out
    assert [ln[9:11].strip() for ln in out.splitlines() if ln.startswith("PASS")] == [
        "1",
        "2",
        "3",
        "4a",
        "4b",
        "5",
        "6",
        "7",
        "8",
    ]


def test_command_red_when_a_tested_card_has_no_report(planted, capsys):
    planted["reports"] = ["IDEA-051: no HTML report"]
    assert main(["--notion-experiments", "4"]) == 1
    out = capsys.readouterr().out
    assert "FAIL     8   every tested card has its one HTML report" in out
    assert "IDEA-051: no HTML report" in out and "RED — 1 failed, 8 passed" in out


def test_command_red_names_the_failed_check(planted, capsys):
    planted["cards"] = swap(planted["cards"], card("IDEA-051", "unvalidated"))
    assert main(["--notion-experiments", "4"]) == 1
    out = capsys.readouterr().out
    assert "FAIL     1   cards agree with the ledger" in out
    assert "card IDEA-051 is `unvalidated`" in out
    assert "RED — 1 failed, 8 passed" in out


def test_command_without_the_notion_count_is_not_green(planted, capsys):
    assert main([]) == 2
    out = capsys.readouterr().out
    assert "NOT RUN  4b" in out and "INCOMPLETE — 1 not run, 8 passed" in out
    assert main(["--allow-not-run"]) == 0
    assert "GREEN — 1 not run, 8 passed" in capsys.readouterr().out


def test_command_a_failure_beats_allow_not_run(planted):
    planted["index"] = planted["index"][:-1]
    assert main(["--allow-not-run"]) == 1


def test_command_without_a_ledger(planted, capsys):
    planted["ledger"] = (None, "no ledger database at /repo/ibkr_analytics.db")
    assert main(["--notion-experiments", "4"]) == 2
    out = capsys.readouterr().out
    for check_id in ("1 ", "3 ", "4a", "4b"):
        assert f"NOT RUN  {check_id}" in out
    assert "no ledger database" in out and "PASS     5" in out


def test_command_json(planted, capsys):
    planted["prs"] = (None, "the GitHub CLI (gh) is not installed")
    assert main(["--json", "--notion-experiments", "4"]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["result"] == "incomplete" and report["exit_code"] == 2
    assert [c["check_id"] for c in report["checks"]] == list(checks.TITLES)
    by_id = {c["check_id"]: c for c in report["checks"]}
    assert by_id["2"]["status"] == NOT_RUN and "gh" in by_id["2"]["summary"]
    assert by_id["1"]["status"] == PASS and by_id["1"]["problems"] == []


def test_command_a_crashed_check_is_red_and_the_others_still_run(
    planted, monkeypatch, capsys
):
    def boom():
        raise RuntimeError("IDEAS.md is unreadable")

    monkeypatch.setattr(sources, "read_cards", boom)
    assert main(["--notion-experiments", "4"]) == 1
    out = capsys.readouterr().out
    assert "FAIL     1 " in out and "the check crashed: RuntimeError" in out
    assert "PASS     6 " in out


# ---------------------------------------------------------------------------
# 7 — the research tracker (G220)
# ---------------------------------------------------------------------------


def test_tracker_green_when_nothing_edits_the_history():
    prs = [pr(5, 3, files=["alpha_research/research/tracker/2026-12-21_G1_x.md"])]
    result = checks.check_tracker([], prs)
    assert result.status == PASS
    assert (
        result.summary
        == "0 problem(s) in the checkout; 0 open PR(s) edit the frozen history"
    )


def test_tracker_names_each_open_pr_that_edits_the_history():
    files = ["alpha_research/research/STRATEGY_TRACKER.md"]
    result = checks.check_tracker([], [pr(9, 3, files=files), pr(4, 3, files=files)])
    assert result.status == FAIL
    assert [p.split(" ", 1)[0] for p in result.problems] == ["#4", "#9"]
    assert "migrate-branch" in result.problems[0]


def test_tracker_local_problems_are_red_and_unread_prs_are_a_note():
    result = checks.check_tracker(["STRATEGY_TRACKER.md changed"], None, "gh missing")
    assert result.status == FAIL and result.problems == ["STRATEGY_TRACKER.md changed"]
    assert result.notes == ["open PRs not read: gh missing"]


def test_command_red_when_an_open_pr_edits_the_history(planted, capsys):
    planted["prs"] = (
        [pr(7, 3, files=["alpha_research/research/STRATEGY_TRACKER.md"])],
        "",
    )
    assert main(["--notion-experiments", "4"]) == 1
    out = capsys.readouterr().out
    assert "FAIL     7   the tracker: history frozen, no open PR edits it" in out
    assert "#7 " in out and "PASS     2 " in out
