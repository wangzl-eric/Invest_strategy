"""Sign-off limits (G198): a study's declared reads may not go beyond what the dataset's sign-off states."""

import copy
import json

import pytest
import yaml

from alpha_research.quant_data import tracker
from knowledge.shared import signoff_limits as sl
from knowledge.shared import study_registry as reg

PST = "pysystemtrade/futures_chain/pst/native"
FLOW = "features/futures/flow_daily/cme/1d"
VIX = "yfinance/bars/vix_etp/1d"
NEW = "2026-12-22_toy"
OLD = "2026-12-16_toy"

LIMITS = [
    {
        "id": "SL-001",
        "dataset": PST,
        "signoff": {"ts": "2026-12-12T01:03:32+00:00", "by": "lead", "status": "WARN"},
        "quote": ["Use is limited to weekly and monthly returns"],
        "frequency": ["weekly", "monthly"],
        "to": "2010-05-31",
    },
    {
        "id": "SL-002",
        "dataset": FLOW,
        "signoff": {"ts": "2026-12-14T15:56:05+00:00", "by": "owner", "status": "WARN"},
        "quote": ["Studies read it to 2021-12-31 only."],
        "to": "2021-12-31",
        "series_allowed": ["ES", "NQ", "ZN"],
    },
    {
        "id": "SL-003",
        "dataset": VIX,
        "signoff": {"ts": "2026-12-13T08:05:36+00:00", "by": "owner", "status": "WARN"},
        "quote": ["VXZ IS EXCLUDED"],
        "series_excluded": ["VXZ"],
        "from": "2008-01-01",
    },
]
EXC = {
    "id": "SX-001",
    "study": NEW,
    "dataset": PST,
    "date": "2026-12-22",
    "reason": "the lead allowed it",
}
WAIVER = {
    "id": "WV-001",
    "study": OLD,
    "dataset": PST,
    "status": "not-judged",
    "found": "x",
    "source": "y",
}


def _inp(dataset=PST, **kw):
    return {"name": "n", "dataset": dataset, "check": "signed-off", **kw}


def _study(*inputs, cutoff="2010-05-31", **extra):
    return {"data_cutoff": cutoff, "inputs": list(inputs), **extra}


def _check(folder, study, exceptions=(), waivers=(), older=(OLD,)):
    return sl.check_study(
        folder, study, LIMITS, list(exceptions), list(waivers), list(older)
    )


def test_reads_inside_the_limit_pass():
    s = _study(_inp(frequency="monthly", series=["GOLD"], read_from="1990-01-01"))
    assert _check(NEW, s) == []
    s = _study(
        _inp(frequency=["weekly", "monthly"], series="all", read_from="1970-01-01")
    )
    assert _check(NEW, s) == []


@pytest.mark.parametrize(
    "inp,cutoff,needle",
    [
        (
            _inp(frequency="daily", series=["GOLD"], read_from="2000-01-01"),
            "2010-05-31",
            "frequency daily",
        ),
        (
            _inp(series=["GOLD"], read_from="2000-01-01"),
            "2010-05-31",
            "declares no `frequency`",
        ),
        (
            _inp(frequency="monthly", series=["GOLD"], read_from="2000-01-01"),
            "2011-05-31",
            "after the last usable day 2010-05-31",
        ),
        (
            _inp(
                frequency="monthly",
                series=["GOLD"],
                read_from="2011-01-01",
                read_to="2011-03-31",
            ),
            "2011-05-31",
            "starts 2011-01-01",
        ),
        (
            _inp(FLOW, series=["ES"], read_from="2010-06-07"),
            "2025-09-30",
            "after the last usable day 2021-12-31",
        ),
        (
            _inp(FLOW, series=["ES", "ZQ"], read_from="2010-06-07"),
            "2021-12-31",
            "ZQ are not among those signed off",
        ),
        (
            _inp(FLOW, series="all", read_from="2010-06-07"),
            "2021-12-31",
            "`series: all`",
        ),
        (_inp(FLOW, read_from="2010-06-07"), "2021-12-31", "declares no `series`"),
        (
            _inp(VIX, series=["VIXY", "VXZ"], read_from="2012-01-01"),
            "2021-12-31",
            "excluded by the sign-off",
        ),
        (
            _inp(VIX, series=["VIXY"], read_from="2007-01-01"),
            "2021-12-31",
            "before the first usable day 2008-01-01",
        ),
    ],
)
def test_a_new_study_beyond_the_sign_off_is_refused(inp, cutoff, needle):
    errors = _check(NEW, _study(inp, cutoff=cutoff))
    assert len(errors) == 1 and needle in errors[0]
    assert (
        "SIGNOFF_LIMITS.yaml" in errors[0] and "signoff_exception: SX-NNN" in errors[0]
    )


def test_the_refusal_quotes_the_sign_off_and_names_who_gave_it():
    (e,) = _check(
        NEW, _study(_inp(frequency="daily", series=["GOLD"], read_from="2000-01-01"))
    )
    assert (
        "2026-12-12 (lead, WARN)" in e
        and "Use is limited to weekly and monthly returns" in e
    )


def test_a_dataset_without_a_limit_is_left_alone():
    s = _study(
        _inp("fred/macro/global/native", series=["DGS10"], read_from="1962-01-02"),
        cutoff="2025-09-30",
    )
    assert _check(NEW, s) == []
    assert _check(NEW, {"inputs": [{"name": "paper", "source": "a paper"}]}) == []


def test_a_new_study_may_not_name_a_limited_dataset_under_source():
    """H4 (G201): `source: lake <slug>` hides a limited dataset from the check; a new study must declare it as `dataset`."""
    src = {"name": "saved", "source": f"lake {PST} (DX135)", "check": "unverified"}
    (e,) = _check(NEW, _study(src))
    assert f"`source` names `{PST}`" in e and "declared as `dataset`" in e
    assert _check(NEW, _study({**src, "source": "a paper"})) == []
    # a folder that existed before the register is on the frozen list and is not asked (train_bench names the VIX slug so)
    assert _check(OLD, _study({**src, "source": f"lake {VIX}"})) == []
    # a back-dated folder that is not on the list is a new one
    (e,) = _check("2026-12-19_toy", _study({**src, "source": f"lake {VIX}"}))
    assert f"`{VIX}`" in e


def test_an_empty_frequency_is_not_a_declaration():
    """H3 (G201): `frequency: []` on a limited dataset must not pass."""
    for empty in ([], "", [""], [" "]):
        (e,) = _check(
            NEW,
            _study(_inp(frequency=empty, series=["GOLD"], read_from="2000-01-01")),
        )
        assert "declares no `frequency`" in e, empty


def test_a_back_dated_folder_is_checked_as_new():
    """H2 (G201): newness rests on a frozen list of folders, not on the date in the folder name."""
    s = _study(_inp(frequency="daily", series=["GOLD"], read_from="2000-01-01"))
    assert _check(OLD, s)  # on the list: the dates it states are checked, nothing else
    assert sl.check_study("2026-12-19_toy", s, LIMITS, [], [], [OLD])
    (e,) = _check("2026-12-19_toy", _study(_inp(series=["GOLD"], cutoff=None)))
    assert (
        "declares no `frequency`" in e
    )  # "declares", the wording for a new study, not "states"
    assert "an exception" in _check("2026-12-19_toy", s)[0]
    # with no list at all (a bare unit call) the date decides, as before
    assert sl.check_study("2026-12-19_toy", s, LIMITS, [], []) != []


def test_a_waiver_needs_a_folder_on_the_frozen_list(tmp_path):
    path = _write(
        tmp_path,
        waivers=[{**WAIVER, "study": "2026-12-11_ghost"}],
    )
    assert any("is not on `older_studies`" in p for p in sl.load(path)[3])


def test_an_exception_given_to_this_study_lets_it_through():
    s = _study(
        _inp(frequency="daily", series=["GOLD"], read_from="2000-01-01"),
        signoff_exception="SX-001",
    )
    assert _check(NEW, s, [EXC]) == []


@pytest.mark.parametrize(
    "extra,exceptions,needle",
    [
        ({"signoff_exception": "SX-009"}, [EXC], "not in SIGNOFF_LIMITS.yaml"),
        (
            {"signoff_exception": "SX-001"},
            [{**EXC, "study": "2026-12-23_other"}],
            "was given to 2026-12-23_other",
        ),
        (
            {},
            [EXC],
            "frequency daily",
        ),  # the exception exists but the study does not cite it
    ],
)
def test_an_exception_must_exist_be_cited_and_be_this_studys(extra, exceptions, needle):
    s = _study(
        _inp(frequency="daily", series=["GOLD"], read_from="2000-01-01"), **extra
    )
    assert any(needle in e for e in _check(NEW, s, exceptions))


def test_an_exception_for_another_dataset_does_not_excuse_this_one():
    s = _study(
        _inp(frequency="daily", series=["GOLD"], read_from="2000-01-01"),
        signoff_exception="SX-001",
    )
    assert _check(NEW, s, [{**EXC, "dataset": FLOW}])


def test_an_older_study_inside_the_limit_passes_on_what_it_states():
    # no frequency can be read from it, so a frequency limit needs a waiver; a date limit does not
    assert _check(OLD, _study(_inp(FLOW, name="f"), cutoff="2021-12-31")) == []
    assert _check(OLD, _study(_inp(VIX, series=["VIXY"]), cutoff="2025-09-30")) == []


def test_an_older_study_beyond_the_limit_needs_a_waiver():
    s = _study(_inp(), cutoff="2021-12-31")
    (e,) = _check(OLD, s)
    assert "states no `frequency`" in e and "after the last usable day 2010-05-31" in e
    assert "waiver the research lead records" in e
    assert _check(OLD, s, waivers=[WAIVER]) == []
    assert _check(
        OLD, s, waivers=[{**WAIVER, "dataset": FLOW}]
    )  # another dataset's waiver does not apply
    assert _check(OLD, s, waivers=[{**WAIVER, "study": "2026-12-15_other"}])


def test_a_waiver_does_not_excuse_a_new_study():
    s = _study(_inp(frequency="daily", series=["GOLD"], read_from="2000-01-01"))
    assert _check(NEW, s, waivers=[{**WAIVER, "study": NEW}])


def test_a_waiver_for_a_folder_that_is_missing_is_a_warning_only():
    assert sl.waiver_warnings([WAIVER], ["2026-12-15_x"]) and not sl.waiver_warnings(
        [WAIVER], [OLD]
    )


# ------------------------------------------------------------------ the register file


def _write(tmp_path, **change):
    data = {
        "limits": copy.deepcopy(LIMITS),
        "older_studies": [OLD],
        "exceptions": [EXC],
        "waivers": [WAIVER],
    }
    data.update(change)
    path = tmp_path / sl.REGISTER
    path.write_text(yaml.safe_dump(data))
    return path


def test_a_good_register_loads(tmp_path):
    limits, exceptions, waivers, problems, older = sl.load(_write(tmp_path))
    assert (
        problems == []
        and len(limits) == 3
        and len(exceptions) == 1
        and len(waivers) == 1
        and older == [OLD]
    )


@pytest.mark.parametrize(
    "mutate,needle",
    [
        (lambda d: d["limits"][0].pop("quote"), "missing `quote`"),
        (lambda d: d["limits"][0].update(color="red"), "unknown key `color`"),
        (lambda d: d["limits"][0].update(id="X-1"), "id is not SL-NNN"),
        (
            lambda d: d["limits"][0].update(frequency=["hourly"]),
            "`frequency` must list values",
        ),
        (lambda d: d["limits"][0].update(to="never"), "`to` must be a date"),
        (lambda d: d["limits"][2].update(to="2007-01-01"), "`to` is before `from`"),
        (lambda d: d["limits"][0].update(quote=[]), "`quote` must list"),
        (
            lambda d: d["limits"][0].update(signoff={"ts": "x"}),
            "`signoff` needs exactly",
        ),
        (
            lambda d: [d["limits"][0].pop(k) for k in ("frequency", "to")],
            "states at least one of",
        ),
        (
            lambda d: d["limits"].append({**d["limits"][0], "id": "SL-009"}),
            "more than one entry",
        ),
        (lambda d: d["exceptions"][0].update(id="EXC-1"), "is not SX-NNN"),
        (lambda d: d["exceptions"][0].update(reason=""), "needs a date and a reason"),
        (lambda d: d["exceptions"][0].update(dataset="nope/x"), "has no limit entry"),
        (lambda d: d["waivers"][0].update(status="fine"), "status `fine`"),
        (lambda d: d["waivers"].append(copy.deepcopy(d["waivers"][0])), "used twice"),
        (lambda d: d["waivers"][0].pop("found"), "needs exactly"),
        (lambda d: d.pop("older_studies"), "`older_studies` must list"),
        (lambda d: d["older_studies"].clear(), "is not on `older_studies`"),
    ],
)
def test_a_broken_entry_is_reported(tmp_path, mutate, needle):
    data = {
        "limits": copy.deepcopy(LIMITS),
        "older_studies": [OLD],
        "exceptions": [copy.deepcopy(EXC)],
        "waivers": [copy.deepcopy(WAIVER)],
    }
    mutate(data)
    path = tmp_path / sl.REGISTER
    path.write_text(yaml.safe_dump(data))
    assert any(needle in p for p in sl.load(path)[3])


def test_a_missing_or_unreadable_register_is_an_error(tmp_path):
    assert sl.load(tmp_path / sl.REGISTER)[3]
    (tmp_path / sl.REGISTER).write_text("limits: [unclosed")
    assert "not valid YAML" in sl.load(tmp_path / sl.REGISTER)[3][0]
    (tmp_path / sl.REGISTER).write_text("- a\n- b\n")
    assert "not a mapping" in sl.load(tmp_path / sl.REGISTER)[3][0]


def test_the_quote_must_be_in_the_ledger_row():
    row = {
        "kind": "signoff",
        "dataset": PST,
        "ts": "2026-12-12T01:03:32+00:00",
        "summary": "x. Use is limited to weekly and monthly returns and to the history.",
    }
    assert sl.ledger_errors([LIMITS[0]], [row]) == []
    errors = sl.ledger_errors(
        [LIMITS[0]], [{**row, "summary": "Use is limited to monthly returns"}]
    )
    assert "are not in that sign-off row" in errors[0]
    assert (
        "no sign-off row"
        in sl.ledger_errors([LIMITS[0]], [{**row, "ts": "2026-01-01T00:00:00+00:00"}])[
            0
        ]
    )
    assert (
        "no sign-off row"
        in sl.ledger_errors([LIMITS[0]], [{**row, "kind": "verify"}])[0]
    )


# ------------------------------------------------------------------ the real register and the registry check


def test_the_real_register_is_valid_and_quotes_only_recorded_words():
    limits, exceptions, waivers, problems, older = sl.load(reg.STUDIES / sl.REGISTER)
    assert problems == []
    assert sl.datasets(limits) <= set(reg.ledger_state())
    assert sl.ledger_errors(limits, tracker.read_events()) == []
    assert {x["id"] for x in limits} >= {"SL-001", "SL-002", "SL-003"}


def test_every_real_series_code_is_in_the_quote_or_in_a_record_the_entry_names():
    """No series list without words behind it: a code is in the sign-off's quote or in a file the entry cites."""
    limits = sl.load(reg.STUDIES / sl.REGISTER)[0]
    assert sl.source_errors(limits, reg.REPO) == []
    # the 8 OECD series of G160 were excluded until the owner signed them off on 2026-12-22 (ledger row)
    fred = {x["dataset"]: x for x in limits}["fred/macro/global/native"]
    assert "series_excluded" not in fred
    rows = [
        e
        for e in tracker.read_events()
        if e["kind"] == "signoff" and "IRLTLT01DEM156N" in e.get("summary", "")
    ]
    assert rows and rows[-1]["status"] == "WARN"


def test_a_series_code_found_nowhere_is_refused(tmp_path):
    (tmp_path / "rec.py").write_text("ABC = 1  # the series\n")
    lim = {
        **LIMITS[1],
        "quote": ["no codes here"],
        "series_allowed": ["ABC", "XYZ"],
        "series_from": ["rec.py"],
    }
    errors = sl.source_errors([lim], tmp_path)
    assert len(errors) == 1 and "XYZ" in errors[0] and "ABC" not in errors[0]
    assert (
        "does not exist"
        in sl.source_errors([{**lim, "series_from": ["nope.py"]}], tmp_path)[0]
    )
    ok = {**lim, "series_allowed": ["ABC"]}
    assert sl.source_errors([ok], tmp_path) == []


def test_a_limit_word_without_an_entry_is_a_warning_never_an_error():
    rows = [
        {
            "kind": "signoff",
            "dataset": "a/b",
            "ts": "2026-12-01T00:00:00+00:00",
            "summary": "Use is limited to weekly returns.",
        },
        {
            "kind": "signoff",
            "dataset": "c/d",
            "ts": "2026-12-01T00:00:00+00:00",
            "summary": "Fine, no caveat.",
        },
        {
            "kind": "verify",
            "dataset": "e/f",
            "ts": "2026-12-01T00:00:00+00:00",
            "summary": "only a check",
        },
        {
            "kind": "signoff",
            "dataset": PST,
            "ts": "2026-12-12T01:03:32+00:00",
            "summary": "limited to weekly",
        },  # covered
        {
            "kind": "signoff",
            "dataset": PST,
            "ts": "2026-12-30T00:00:00+00:00",
            "summary": "now not for monthly",
        },  # newer
    ]
    warnings = sl.unregistered_words(LIMITS, rows)
    assert len(warnings) == 2
    assert (
        "`a/b`" in warnings[0]
        and "limited to weekly returns" in warnings[0]
        and "no limit entry covers it" in warnings[0]
    )
    assert "2026-12-30" in warnings[1] and "`" + PST + "`" in warnings[1]


def test_a_covered_sign_off_row_is_not_listed_again():
    """H5 (G201): adding an entry, as the warning asks, takes the row off the list; the test names no real row."""
    row = {
        "kind": "signoff",
        "dataset": "eia/x/1d",
        "ts": "2026-11-16T13:15:00+00:00",
        "summary": "Frozen: history only, no update path.",
    }
    assert len(sl.unregistered_words(LIMITS, [row])) == 1
    entry = {
        **LIMITS[0],
        "dataset": "eia/x/1d",
        "signoff": {**LIMITS[0]["signoff"], "ts": row["ts"]},
    }
    assert sl.unregistered_words([*LIMITS, entry], [row]) == []


def test_the_real_tree_has_no_error_from_the_warning_check():
    out = reg.check_all()
    assert out.errors == []
    assert all(
        "no limit entry covers it" in w for w in out.warnings if "sign-off of" in w
    )


def test_the_pysystemtrade_limit_is_the_one_in_g197():
    lim = {x["dataset"]: x for x in sl.load(reg.STUDIES / sl.REGISTER)[0]}[PST]
    assert lim["frequency"] == ["weekly", "monthly"] and str(lim["to"]) == "2010-05-31"
    assert "not for daily signals" in lim["quote"][0]


def test_the_whole_studies_tree_passes_the_registry_check():
    out = reg.check_all()
    assert out.errors == []


def test_the_registry_check_refuses_a_new_study_beyond_the_sign_off(tmp_path):
    """End to end on a toy tree: an older folder beside it stays clean, the new one is refused."""
    (tmp_path / sl.REGISTER).write_text(
        yaml.safe_dump(
            {
                "limits": copy.deepcopy(LIMITS[:1]),
                "older_studies": ["2026-12-19_toy"],
                "exceptions": [],
                "waivers": [],
            }
        )
    )
    for day, extra in (("2026-12-19", {}), ("2026-12-22", {"frequency": "daily"})):
        folder = tmp_path / f"{day}_toy"
        folder.mkdir()
        inp = {
            "name": "n",
            "dataset": PST,
            "series": ["GOLD"],
            "read_from": "2000-01-01",
            "check": "unverified",
            **extra,
        }
        entry = {
            "id": folder.name,
            "date": day,
            "title": "Toy",
            "question": "?",
            "status": "active",
            "data_cutoff": "2010-05-31",
            "inputs": [inp],
            "report": None,
            "ideas": [],
            "verdict": "",
            "next_step": "none",
        }
        (folder / "study.yaml").write_text(yaml.safe_dump(entry))
    reg.write_index(tmp_path)
    errors = reg.check_all(tmp_path, links={}, state={PST: {}}).errors
    assert len(errors) == 2
    assert (
        errors[0].startswith("2026-12-19_toy/study.yaml")
        and "states no `frequency`" in errors[0]
    )
    assert (
        errors[1].startswith("2026-12-22_toy/study.yaml")
        and "frequency daily" in errors[1]
    )


def test_a_new_eda_folder_asks_for_frequency_in_its_template(tmp_path):
    import datetime as dt

    from knowledge.shared.eda.scaffold import new_eda

    folder = new_eda("IDEA-070", "x", root=tmp_path, date=dt.date(2026, 12, 22))
    assert "frequency" in (folder / "study.yaml").read_text()


def test_the_ledger_rows_the_register_cites_are_real_json():
    """The ledger is read as it is on disk, not through a fixture."""
    path = reg.REPO / "docs" / "data" / "ledger.jsonl"
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert any(r["kind"] == "signoff" and r["dataset"] == PST for r in rows)
