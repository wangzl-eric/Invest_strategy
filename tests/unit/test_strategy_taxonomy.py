"""RF-TAXO-1 (2026-11-10): construction x style x asset on cards, specs and manifests.

The axes are descriptive: they must never move a spec hash, and the enums the integrity
checker (a standalone script) keeps must equal the package's.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from alpha_research.ideas import funnel
from alpha_research.kb_index import parser
from alpha_research.signals import taxonomy as tx

pytestmark = pytest.mark.unit

REPO = parser.ROOT
CHECKER = REPO / "scripts" / "check_ideas_integrity.py"
RESEARCH = REPO / "alpha_research" / "research"


def _module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def checker():
    return _module(CHECKER, "check_ideas_integrity_taxo")


@pytest.fixture
def ideas_snapshot():
    before = parser.IDEAS.read_bytes()
    try:
        yield
    finally:
        parser.IDEAS.write_bytes(before)


# -- enums ------------------------------------------------------------------------------


def test_checker_enums_equal_the_package(checker):
    assert checker.CONSTRUCTIONS == set(tx.CONSTRUCTIONS)
    assert checker.STYLES == set(tx.STYLES)
    assert checker.ASSETS == set(tx.ASSETS)
    assert set(tx.SCOPES) == set(tx.CONSTRUCTIONS)


@pytest.mark.parametrize(
    "role, axes, message",
    [
        ("alpha", ("time_series", "carry", "rates"), None),
        ("method", ("none", "none", "multi_asset"), None),
        ("alpha", ("", "", ""), "needs ' · construction"),
        ("alpha", ("trend", "carry", "rates"), "construction 'trend' not in"),
        ("conditioner", ("overlay", "beta", "equity"), "style 'beta' not in"),
        ("risk", ("allocation", "macro", "bonds"), "asset 'bonds' not in"),
        ("alpha", ("none", "carry", "rates"), "construction 'none' not in"),
        ("method", ("time_series", "none", "rates"), "'method' card has construction"),
        ("method", ("none", "carry", "rates"), "'method' card has style"),
    ],
)
def test_card_enum_validation(checker, role, axes, message):
    got = checker.taxonomy_problems("IDEA-999", role, *axes)
    pkg = tx.card_problems("IDEA-999", role, *axes) if axes[0] else got
    if message is None:
        assert got == [] and pkg == []
    else:
        assert any(message in p for p in got), got
        assert pkg, "the package rules must refuse what the checker refuses"


def test_checker_passes_and_every_card_has_axes():
    run = subprocess.run([sys.executable, str(CHECKER)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout
    for atom in parser.mechanisms():
        c = atom.card
        assert c and c.construction and c.style and c.asset, atom.id
        if c.role == "method":
            assert (c.construction, c.style) == ("none", "none"), atom.id
        else:
            assert c.construction in tx.CONSTRUCTIONS, atom.id
            assert c.style in tx.STYLES, atom.id
        assert c.asset in tx.ASSETS, atom.id


def test_conditioners_are_overlays():
    """A gate that only scales another book is an overlay; the backfill kept that."""
    for atom in parser.mechanisms():
        if atom.card.role == "conditioner":
            assert atom.card.construction == "overlay", atom.id


@pytest.mark.parametrize(
    "old, new, message",
    [
        (
            "construction `time_series` · style `carry` · asset `rates`",
            "construction `time_series` · style `carry` · asset `bonds`",
            "asset 'bonds' not in",
        ),
        (
            " · construction `time_series` · style `carry` · asset `rates`",
            "",
            "needs ' · construction",
        ),
    ],
)
def test_checker_refuses_a_bad_card(old, new, message, ideas_snapshot):
    text = parser.IDEAS.read_text(encoding="utf-8")
    assert old in text  # IDEA-049's card
    parser.IDEAS.write_text(text.replace(old, new, 1), encoding="utf-8")
    run = subprocess.run([sys.executable, str(CHECKER)], capture_output=True, text=True)
    assert run.returncode == 1 and message in run.stdout, run.stdout


# -- writers keep the tail -------------------------------------------------------------


def test_set_axes_and_set_role_keep_the_card_line(ideas_snapshot):
    funnel.set_axes("IDEA-047", "overlay", "macro", "multi_asset")
    c = next(m for m in parser.mechanisms() if m.id == "IDEA-047").card
    assert (c.construction, c.style, c.asset) == ("overlay", "macro", "multi_asset")
    funnel.set_role(
        "IDEA-047", "risk", date="2026-11-10", note="kept as a sizing input"
    )
    c = next(m for m in parser.mechanisms() if m.id == "IDEA-047").card
    assert c.role == "risk" and c.construction == "overlay"  # the tail survived


def test_set_axes_refusals_roll_back(ideas_snapshot):
    before = parser.IDEAS.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="not in"):
        funnel.set_axes("IDEA-049", "trend", "carry", "rates")
    with pytest.raises(ValueError, match="'method' card has construction"):
        funnel.set_axes("IDEA-002", "time_series", "none", "multi_asset")
    assert parser.IDEAS.read_text(encoding="utf-8") == before


# -- scope vs construction --------------------------------------------------------------


@pytest.mark.parametrize(
    "construction, scope, ok",
    [
        ("time_series", "time_series", True),
        ("time_series", "cross_sectional", False),
        ("cross_sectional", "cross_sectional", True),
        ("cross_sectional", "time_series", False),
        ("relative_value", "time_series", True),
        ("relative_value", "cross_sectional", True),
        ("overlay", "time_series", True),
        ("overlay", "cross_sectional", False),
        ("event", "cross_sectional", False),
        ("allocation", "cross_sectional", False),
    ],
)
def test_scope_problem(construction, scope, ok):
    assert (tx.scope_problem(construction, scope) is None) is ok


def _raw(rel: str) -> dict:
    return yaml.safe_load((RESEARCH / rel).read_text())


def test_signal_spec_scope_mismatch_is_an_error():
    from alpha_research.signals.spec import SignalManifest

    raw = _raw("signals/duration_carry_ts_idea049/signal.yaml")
    assert SignalManifest.model_validate(raw).taxonomy.construction == "time_series"
    bad = {**raw, "taxonomy": {**raw["taxonomy"], "construction": "cross_sectional"}}
    with pytest.raises(ValueError, match="contradicts construction"):
        SignalManifest.model_validate(bad)
    with pytest.raises(ValueError):
        SignalManifest.model_validate(
            {**raw, "taxonomy": {**raw["taxonomy"], "style": "beta"}}
        )


def test_condition_spec_is_always_an_overlay():
    from alpha_research.signals.condition import ConditionSpec

    raw = _raw("conditions/cond_vix_term_gate_equity_rp/condition.yaml")
    assert ConditionSpec.model_validate(raw).taxonomy.construction == "overlay"
    bad = {**raw, "taxonomy": {**raw["taxonomy"], "construction": "time_series"}}
    with pytest.raises(ValueError, match="'overlay'"):
        ConditionSpec.model_validate(bad)


def test_spec_checker_script():
    mod = _module(REPO / "scripts" / "check_strategy_taxonomy.py", "check_taxo")
    raw = _raw("signals/bab_equity_xs_idea008/signal.yaml")
    assert mod.problems_of("x/signal.yaml", raw) == []
    flipped = {**raw, "scope": "time_series"}
    assert "contradicts" in mod.problems_of("x/signal.yaml", flipped)[0]
    assert (
        "no taxonomy" in mod.problems_of("x/signal.yaml", {"scope": "time_series"})[0]
    )
    cond = _raw("conditions/cond_trend_gate_equity_rp/condition.yaml")
    cond["taxonomy"]["construction"] = "allocation"
    assert "'overlay'" in mod.problems_of("x/condition.yaml", cond)[0]
    assert mod.main() == 0


# -- descriptive only: no hash moves ------------------------------------------------------


def test_taxonomy_never_moves_a_spec_hash():
    from alpha_research.backtests.strategies.manifest import StrategyManifest
    from alpha_research.review.ledger import manifest_spec_hash
    from alpha_research.signals.condition import ConditionSpec
    from alpha_research.signals.spec import SignalManifest

    cases = [
        (SignalManifest, lambda m: m.spec_hash(), "signals/*/signal.yaml"),
        (ConditionSpec, lambda m: m.spec_hash(), "conditions/*/condition.yaml"),
        (StrategyManifest, manifest_spec_hash, "pool/*/manifest.yaml"),
    ]
    n = 0
    for cls, h, pattern in cases:
        for path in sorted(RESEARCH.glob(pattern)):
            raw = yaml.safe_load(path.read_text())
            assert raw.get("taxonomy"), path
            bare = {k: v for k, v in raw.items() if k != "taxonomy"}
            other = {
                **raw,
                "taxonomy": {
                    **raw["taxonomy"],
                    "style": "macro"
                    if raw["taxonomy"]["style"] != "macro"
                    else "carry",
                    "asset": "multi_asset"
                    if raw["taxonomy"]["asset"] != "multi_asset"
                    else "equity",
                },
            }
            hashes = {h(cls.model_validate(x)) for x in (raw, bare, other)}
            assert len(hashes) == 1, path
            n += 1
    assert n >= 20


def test_manifest_round_trips_the_block():
    from alpha_research.backtests.strategies.manifest import load_manifest

    m = load_manifest(RESEARCH / "pool/rp_trend_book_v1/manifest.yaml")
    assert m.taxonomy.label() == "allocation · momentum_trend · multi_asset"
    assert yaml.safe_load(m.to_yaml())["taxonomy"]["construction"] == "allocation"
    assert tx.of_spec(
        RESEARCH / "pool/sector_rotation_v1/manifest.yaml"
    ).construction == ("cross_sectional")


# -- views ------------------------------------------------------------------------------


def test_matches_and_counts():
    t = tx.Taxonomy(construction="event", style="macro", asset="rates")
    assert tx.matches(t, construction="event") and tx.matches(t)
    assert not tx.matches(t, asset="equity") and not tx.matches(None, style="macro")
    c = tx.group_counts(
        [("event", "PASS"), ("event", "FAIL"), ("event", "REVISE"), ("overlay", "KILL")]
    )
    assert c["event"] == {"tested": 3, "passed": 1, "failed": 1, "other": 1}
    assert c["overlay"]["failed"] == 1


def test_coverage_markdown():
    cov = tx.coverage(
        [("time_series", "rates"), ("time_series", "rates"), ("overlay", "equity")],
        [("time_series", "rates"), ("event", "vol")],
    )
    assert cov[("time_series", "rates")] == (2, 1) and cov[("event", "vol")] == (0, 1)
    md = tx.coverage_markdown(cov)
    assert md[0].startswith("| construction | equity | rates")
    row = next(line for line in md if line.startswith("| time_series |"))
    assert "2 (1)" in row and row.endswith("| **2** |")
    assert md[-1].endswith("| **3** |")  # total tests
    assert "| · |" in next(line for line in md if line.startswith("| allocation |"))


def test_queue_cli_filters(capsys):
    from alpha_research.ideas.__main__ import main

    assert main(["queue", "--all", "--construction", "time_series"]) == 0
    out = capsys.readouterr().out
    rows = [
        line for line in out.splitlines() if "IDEA-" in line and "in flight" not in line
    ]
    assert rows and all(" time_series " in line for line in rows)
    assert main(["coverage"]) == 0
    assert "| construction |" in capsys.readouterr().out


def test_index_groups_by_construction():
    from alpha_research.research_pack import index as ix

    tests = [
        ix.Test("quick_screen", "a", "a", "s", None, "PASS", "x").tag(
            tx.Taxonomy(construction="time_series", style="carry", asset="rates")
        ),
        ix.Test("conditional_screen", "b", "b", "s", None, "FAIL", "x").tag(
            tx.Taxonomy(construction="overlay", style="macro", asset="equity")
        ),
        ix.Test("formal_review", "c", "c", "s", None, "REVISE", "x"),
    ]
    got = [(con, [t.key for t in sel]) for con, _label, sel in ix.groups(tests)]
    assert got == [("time_series", ["a"]), ("overlay", ["b"]), (ix.UNTAGGED, ["c"])]
    per = ix.counts(tests)
    assert per["time_series"]["passed"] == 1 and per[ix.UNTAGGED]["other"] == 1
    assert ix.coverage(tests, cards=[])[("overlay", "equity")] == (1, 0)
