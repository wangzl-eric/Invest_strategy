"""WP-2.4: IDEAS card fields, the queue, lifecycle writers and the parser/checker agreement.

Card role (owner decision 2026-10-24): alpha / conditioner / risk / method, the inputs view.
"""

import importlib.util
import re
import subprocess
import sys

import pytest

from alpha_research.factory.config import load_factory_config
from alpha_research.ideas import funnel
from alpha_research.kb_index import parser

pytestmark = pytest.mark.unit

CHECKER = parser.ROOT / "scripts" / "check_ideas_integrity.py"


def _fresh_card() -> str:
    """An alpha card nobody has screened yet. The real pool keeps getting screened, so the
    writer tests pick one rather than name a card that a later screen changes."""
    for m in parser.mechanisms():
        if (
            m.status == "unvalidated"
            and m.card
            and not m.card.screens
            and m.card.role == "alpha"
        ):
            return m.id
    raise RuntimeError(
        "IDEAS.md has no unscreened alpha card left for the writer tests"
    )


FRESH = _fresh_card()


def _checker_module():
    spec = importlib.util.spec_from_file_location("check_ideas_integrity", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def ideas_copy(tmp_path, monkeypatch):
    """Writers edit a temporary copy of the pool, never the committed file.

    Editing the real file and restoring it afterwards left the edit visible to anything
    reading the checkout mid-run (a commit, another session) and on disk if the run was
    killed. The checker reads the copy through ``--ideas``.
    """
    real = parser.IDEAS
    before = real.read_bytes()
    copy = tmp_path / "IDEAS.md"
    copy.write_bytes(before)
    monkeypatch.setattr(parser, "IDEAS", copy)
    yield copy
    assert real.read_bytes() == before, "a test wrote the committed IDEAS.md"


def _atom(
    nnn,
    *,
    status="unvalidated",
    via="etf",
    family="macro_regime",
    data="in_lake",
    kind="signal",
    econ=4,
    role="alpha",
):
    return parser.Atom(
        id=f"IDEA-{nnn}",
        type="mechanism",
        slug=f"idea-{nnn}",
        path="x",
        kind=kind,
        status=status,
        econ=econ,
        dur=4,
        test=4,
        total=econ + 8,
        card=parser.Card(via, "novel", family, data, role, sketch="s"),
    )


def _screen(idea_id, verdict, signal_id):
    funnel.record_screen(
        idea_id,
        date="2026-10-28",
        verdict=verdict,
        signal_id=signal_id,
        spec_hash="d" * 64,
        summary="x",
    )


class TestPoolIntegrity:
    def test_checker_passes_on_the_committed_pool(self):
        run = subprocess.run(
            [sys.executable, str(CHECKER)], capture_output=True, text=True
        )
        assert run.returncode == 0, run.stdout

    def test_parser_and_checker_count_alike(self):
        a = parser.agreement()
        assert a["entries_parser"] == a["entries_checker"]
        assert a["edges_parser"] == a["edges_checker"]
        assert a["cards_parser"] == a["cards_checker"] == a["entries_parser"]
        assert a["scores_sum_ok"] == a["entries_parser"]
        assert a["inputs_parser"] == a["inputs_checker"] > 0

    def test_lifecycle_grammar_is_shared(self):
        mod = _checker_module()
        assert tuple(mod.STATUSES) == funnel.STATUSES
        assert mod.MAX_IN_FLIGHT == funnel.MAX_IN_FLIGHT
        assert set(funnel.DATA_LEVEL) == mod.DATA_STATES
        assert set(funnel.ROLES) == mod.ROLES

    def test_every_card_parses(self):
        mechs = list(parser.mechanisms())
        assert all(m.card is not None and m.card.sketch for m in mechs)
        tsmom = next(m for m in mechs if m.id == "IDEA-037")
        assert tsmom.status == "screened-fail"
        assert tsmom.card.screens[0][:2] == ("2026-10-24", "FAIL")

    def test_screen_lines_parse_signal_spec_and_summary(self):
        tsmom = next(m for m in parser.mechanisms() if m.id == "IDEA-037")
        sc = tsmom.card.screens[0]
        assert (sc.signal, sc.spec) == ("tsmom_12_1_track_a", "f2314dd5bfc8")
        assert sc.summary.startswith("IC 0.037") and sc.summary.endswith("not timing")

    def test_show_prints_each_screen(self, capsys):
        from alpha_research.ideas.__main__ import main

        assert main(["show", "IDEA-037"]) == 0
        out = capsys.readouterr().out
        assert "screen 2026-10-24: FAIL · tsmom_12_1_track_a" in out
        assert "IC 0.037 (NW t 1.55" in out
        assert "role: 2026-10-24 · the 12-month trend sign" in out

    def test_role_backfill(self):
        cards = {m.id: m.card for m in parser.mechanisms()}
        for c in cards.values():
            assert (c.role == "method") <= (c.tradable_via == "process")
            assert c.role != "alpha" or c.tradable_via != "process"
        assert cards["IDEA-037"].role == "conditioner"
        assert (
            "track_a_trend_overlay_2026-10-24/results.md" in cards["IDEA-037"].role_note
        )
        assert cards["IDEA-009"].role == "risk"
        assert cards["IDEA-047"].role == "conditioner"


class TestRoleChecker:
    """The checker refuses role mistakes: mutate the pool (restored afterwards) and run it."""

    @pytest.mark.parametrize(
        "old, new, message",
        [
            # 017 is an etf card (data reachable since its 2026-10-25 re-score): method needs process
            (
                "family `value` · data `reachable` · role `alpha`",
                "family `value` · data `reachable` · role `method`",
                "role 'method' needs tradable via 'process'",
            ),
            # 002 is a process card: never alpha
            (
                "family `process` · data `in_lake` · role `method`",
                "family `process` · data `in_lake` · role `alpha`",
                "not a standalone return stream",
            ),
            (
                "data `reachable` · role `conditioner`",
                "data `reachable` · role `hedge`",
                "card role 'hedge'",
            ),
            # a screened-out input without its evidence reads as dead
            (
                "*role:* 2026-10-24 · the 12-month",
                "the 12-month",
                "needs a *role:* line",
            ),
        ],
    )
    def test_rejects(self, old, new, message, ideas_copy):
        text = parser.IDEAS.read_text(encoding="utf-8")
        assert old in text
        parser.IDEAS.write_text(text.replace(old, new, 1), encoding="utf-8")
        run = subprocess.run(
            [sys.executable, str(CHECKER), "--ideas", str(parser.IDEAS)],
            capture_output=True,
            text=True,
        )
        assert run.returncode == 1 and message in run.stdout, run.stdout


class TestPoolPick:
    """The ``*pool pick:*`` line (DX186): the owner's word that a card passed, i.e. may go into the pool."""

    GOOD = "*pool pick:* 2026-12-23 · it may go into the pool; alone it is weak."

    @pytest.mark.parametrize(
        "lines, status, screens, message",
        [
            ([], "graveyard", [], ""),  # no line, nothing to check
            ([GOOD], "screened-pass", ["FAIL", "PASS"], ""),
            # closed in the morning, the owner's word later that day
            (["*closed:* 2026-12-23 (lead): closed.", GOOD], "pooled", ["PASS"], ""),
            ([GOOD, GOOD], "screened-pass", ["PASS"], "at most one"),
            (["*pool pick:* yes"], "screened-pass", ["PASS"], "YYYY-MM-DD"),
            ([GOOD], "screened-pass", ["FAIL"], "needs a PASS"),
            ([GOOD], "graveyard", ["PASS"], "turned down"),
            ([GOOD], "screened-fail", ["PASS"], "turned down"),
            (
                [GOOD, "*closed:* 2026-12-24 (lead): closed."],
                "screened-pass",
                ["PASS"],
                "closed after",
            ),
        ],
    )
    def test_grammar(self, lines, status, screens, message):
        got = _checker_module().pick_problems(
            "IDEA-001", "\n".join(lines), status, screens
        )
        assert (len(got) == 1 and message in got[0]) if message else not got

    def test_the_checker_reads_it_on_the_committed_pool(self, ideas_copy):
        text = parser.IDEAS.read_text(encoding="utf-8")
        old = "basket-momentum-pauses-after-a-losing-month\n\n`regime` · **status: screened-pass**"
        assert old in text and "\n*pool pick:* " in text
        parser.IDEAS.write_text(
            text.replace(old, old.replace("screened-pass", "graveyard"), 1),
            encoding="utf-8",
        )
        run = subprocess.run(
            [sys.executable, str(CHECKER), "--ideas", str(parser.IDEAS)],
            capture_output=True,
            text=True,
        )
        assert run.returncode == 1, run.stdout
        assert "'graveyard' card with a *pool pick:* line" in run.stdout


class TestQueue:
    def test_ranks_only_screenable_cards(self):
        atoms = [
            _atom("001"),
            _atom("002", via="process", family="process", kind="method", role="method"),
            _atom("003", status="screened-fail"),
        ]
        ids = [e.idea_id for e in funnel.queue(load_factory_config(), atoms)]
        assert ids == ["IDEA-001"]

    def test_crowded_family_and_gap_and_slots(self):
        cfg = load_factory_config()
        atoms = [
            _atom("001", family="carry"),
            _atom("002", family="value", status="screening"),
            _atom("003", family="value"),  # its family is already in flight
            _atom("004", data="gap"),
            _atom("005", family="credit", econ=5),
            _atom("006", family="rates_curve", econ=5),
        ]
        q = {e.idea_id: e for e in funnel.queue(cfg, atoms)}
        assert q["IDEA-003"].components["diversification"] == funnel.CROWDED_FAMILY
        assert q["IDEA-001"].components["diversification"] == 1.0
        assert not q["IDEA-004"].dispatchable  # data gap
        # one card in flight leaves two slots, filled best-first
        assert sum(e.dispatchable for e in q.values()) == funnel.MAX_IN_FLIGHT - 1
        assert q["IDEA-005"].dispatchable and q["IDEA-006"].dispatchable

    def test_inputs_are_not_queued_and_do_not_crowd(self):
        atoms = [
            _atom("001", family="carry"),
            _atom("002", family="value", role="conditioner"),
            _atom("003", family="value"),
            _atom("004", family="carry", status="screening", role="risk"),
        ]
        q = {e.idea_id: e for e in funnel.queue(load_factory_config(), atoms)}
        assert set(q) == {"IDEA-001", "IDEA-003"}
        # a risk card in flight takes a slot but not its family
        assert q["IDEA-001"].components["diversification"] == 1.0

    def test_inputs_view(self):
        atoms = [
            _atom("001"),
            _atom("002", role="risk"),
            _atom("003", role="conditioner"),
            _atom("004", role="conditioner", status="screened-fail"),
            _atom("005", via="process", family="process", role="method"),
        ]
        atoms[3].card.screens = (parser.Screen("2026-10-24", "FAIL"),)
        ids = [e.idea_id for e in funnel.inputs(atoms)]
        assert ids == ["IDEA-004", "IDEA-003", "IDEA-002"]

    def test_score_is_the_weighted_sum(self):
        cfg = load_factory_config()
        e = funnel.queue(cfg, [_atom("001")])[0]
        w = cfg.queue_weights()
        assert e.score == pytest.approx(
            sum(w[k] * e.components[k] for k in w), abs=1e-4
        )


class TestWriters:
    def test_status_change_and_rollback_on_queue_cap(self, ideas_copy):
        for nnn in ("001", "008", "017"):
            funnel.set_status(f"IDEA-{nnn}", "selected")
        before = parser.IDEAS.read_text(encoding="utf-8")
        with pytest.raises(ValueError, match="at most 3"):
            funnel.set_status("IDEA-005", "selected")
        assert parser.IDEAS.read_text(encoding="utf-8") == before  # rolled back
        with pytest.raises(ValueError):
            funnel.set_status("IDEA-005", "approved")

    def test_record_screen_writes_line_and_status(self, ideas_copy):
        funnel.record_screen(
            "IDEA-047",
            date="2026-10-25",
            verdict="PASS",
            signal_id="vix_term_gate",
            spec_hash="ab" * 32,
            summary="IC 0.050 (NW t 2.10, BH p 0.04)",
        )
        atom = next(m for m in parser.mechanisms() if m.id == "IDEA-047")
        assert atom.status == "screened-pass"
        assert atom.card.screens[-1] == parser.Screen(
            "2026-10-25",
            "PASS",
            "vix_term_gate",
            "abababababab",
            "IC 0.050 (NW t 2.10, BH p 0.04)",
        )
        assert "spec `abababababab`" in atom.body

    def test_set_role_writes_and_keeps_note(self, ideas_copy):
        funnel.set_role(
            "IDEA-047", "risk", date="2026-10-25", note="cuts drawdown in 2008 and 2020"
        )
        c = next(m for m in parser.mechanisms() if m.id == "IDEA-047").card
        assert (c.role, c.role_note) == (
            "risk",
            "2026-10-25 · cuts drawdown in 2008 and 2020",
        )
        funnel.set_role(
            "IDEA-047", "conditioner"
        )  # note kept when only the role changes
        c = next(m for m in parser.mechanisms() if m.id == "IDEA-047").card
        assert c.role == "conditioner" and c.role_note.startswith("2026-10-25")
        # a later screen goes above the role note, which stays one line
        funnel.record_screen(
            "IDEA-047",
            date="2026-10-26",
            verdict="FAIL",
            signal_id="vix_gate",
            spec_hash="c" * 64,
            summary="x",
        )
        c = next(m for m in parser.mechanisms() if m.id == "IDEA-047").card
        assert c.screens[-1][:2] == ("2026-10-26", "FAIL") and c.role_note
        # the note sits right under *card:*, so appended screens never touch it (merge-safe)
        body = next(m for m in parser.mechanisms() if m.id == "IDEA-047").body
        assert re.search(r"^\*card:\* .*\n\*role:\* 2026-10-25 · ", body, re.M)

    def test_set_role_refusals(self, ideas_copy):
        before = parser.IDEAS.read_text(encoding="utf-8")
        with pytest.raises(ValueError, match="not in"):
            funnel.set_role("IDEA-047", "hedge")
        with pytest.raises(ValueError, match="needs date"):
            funnel.set_role("IDEA-047", "risk", note="x")
        with pytest.raises(ValueError, match="not a standalone return stream"):
            funnel.set_role("IDEA-002", "alpha")  # a process card
        assert parser.IDEAS.read_text(encoding="utf-8") == before

    def test_provisional_leaves_status(self, ideas_copy):
        funnel.record_screen(
            FRESH,
            date="2026-10-25",
            verdict="PROVISIONAL",
            signal_id="x",
            spec_hash="0" * 64,
            summary="dry run",
        )
        atom = next(m for m in parser.mechanisms() if m.id == FRESH)
        assert atom.status == "unvalidated"

    def test_spec_link_is_relative_to_the_committed_pool(self, ideas_copy):
        """The copy lives in a temp dir; the link it gets must still resolve from
        knowledge/reports/, or the checker (and the committed file) would see it dead.
        """
        spec = parser.ROOT / "alpha_research/research/signals/bab_equity_xs_idea008"
        funnel.record_screen(
            FRESH,
            date="2026-11-30",
            verdict="PROVISIONAL",
            signal_id="x",
            spec_hash="0" * 64,
            summary="link",
            manifest_path=str(spec / "signal.yaml"),
        )
        text = parser.IDEAS.read_text(encoding="utf-8")
        assert (
            "](../../alpha_research/research/signals/bab_equity_xs_idea008/signal.yaml)"
            in text
        )

    @pytest.mark.parametrize(
        "verdicts, status",
        [
            (["PASS"], "screened-pass"),
            (["FAIL"], "screened-fail"),
            (["PASS", "FAIL"], "screened-pass"),  # a later spec keeps the PASS
            (["FAIL", "PASS"], "screened-pass"),  # any spec may lift the card
            (["FAIL", "FAIL"], "screened-fail"),
            (["PASS", "FAIL", "PROVISIONAL"], "screened-pass"),
            (["FAIL", "PROVISIONAL"], "screened-fail"),
        ],
    )
    def test_screen_status_across_specs(self, ideas_copy, verdicts, status):
        funnel.set_status(FRESH, "screening")
        for i, verdict in enumerate(verdicts):
            _screen(FRESH, verdict, f"spec_{i}")
        atom = next(m for m in parser.mechanisms() if m.id == FRESH)
        assert atom.status == status
        assert [s.verdict for s in atom.card.screens] == verdicts

    def test_kept_pass_still_occupies_its_family(self, ideas_copy):
        for verdict in ("PASS", "FAIL"):
            _screen(FRESH, verdict, verdict.lower())
        atom = next(m for m in parser.mechanisms() if m.id == FRESH)
        assert atom.status in funnel.OCCUPIES_FAMILY

    @pytest.mark.parametrize("status", ["selected", "screening"])
    def test_first_verdict_leaves_the_quick_screen_queue(self, ideas_copy, status):
        funnel.set_status(FRESH, status)
        _screen(FRESH, "FAIL", "spec")
        atom = next(m for m in parser.mechanisms() if m.id == FRESH)
        assert atom.status == "screened-fail"

    @pytest.mark.parametrize(
        "status", ["proposal", "formal-review", "pooled", "graveyard"]
    )
    @pytest.mark.parametrize("verdict", ["PASS", "FAIL", "PROVISIONAL"])
    def test_screen_line_never_regresses_a_later_status(
        self, ideas_copy, status, verdict
    ):
        funnel.set_status(FRESH, status)
        _screen(FRESH, verdict, "late_spec")
        atom = next(m for m in parser.mechanisms() if m.id == FRESH)
        assert atom.status == status
        assert atom.card.screens[-1].verdict == verdict

    def test_screen_summary(self):
        result = {
            "gate_statistic": "ic",
            "primary": {"mean": 0.0373, "tstat": 1.55},
            "fdr": {"bh_adjusted_p": 0.0604},
            "checks": {
                "baselines": {"failed": ["equal_weight"]},
                "half_life": {"passed": True},
            },
        }
        assert funnel.screen_summary(result) == (
            "IC 0.037 (NW t 1.55, BH p 0.06); loses to equal_weight"
        )
