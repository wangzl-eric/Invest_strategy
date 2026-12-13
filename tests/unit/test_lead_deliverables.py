"""The researcher deliverables of DX54: five levels a card climbs and the theme's final ones.

Every check runs on a scratch repo layout (``Paths(repo=tmp)``); the IDEAS integrity script,
git and the EDA gate are stubbed, since each has its own tests.
"""

from datetime import date
from pathlib import Path

import pytest

from alpha_research.lead import deliverables as d
from alpha_research.lead.__main__ import main
from alpha_research.lead.deliverables import (
    OPEN_CARD_CAP,
    Paths,
    check_card,
    check_eda,
    check_final,
    conclusion,
    level_reached,
    team_status,
)

pytestmark = pytest.mark.unit

FOLDER = "2026-12-01_eda_idea064_test"


def _card(
    n=64, *, power="0.226", extra="", eda=True, status="unvalidated", role="alpha"
):
    eda_line = (
        f"*eda:* 2026-12-01 · [EDA folder](../studies/{FOLDER.replace('064', f'{n:03d}')}/)"
        f"{extra}\n"
        if eda
        else ""
    )
    return (
        f"### IDEA-{n:03d} · test-card-{n}\n\n"
        f"`signal` · **status: {status}** · **12/15**\n"
        "*card:* tradable via `etf` · evidence `novel` · family `xs_momentum` · data `in_lake` "
        f"· role `{role}`\n"
        f"{eda_line}"
        "*triage:* **Written prior (DX23).** (1) *Expected effect:* IC 0.018 (a paper). "
        f"(2) *Power:* `python -m alpha_research.lead power` at IC 0.018 → **{power}** on "
        "`theme104`. Not a repeat: no card in the family. Live source: yfinance daily bars, "
        "verified.\n\n**Thesis.**\n- *Economic rationale:* x\n"
    )


def _repo(tmp_path, cards, theme_cards=None):
    (tmp_path / "knowledge" / "reports").mkdir(parents=True)
    (tmp_path / "knowledge" / "reports" / "IDEAS.md").write_text(
        "# Ideas\n\n" + "\n".join(cards) + "\n---\n"
    )
    t = tmp_path / "alpha_research" / "research" / "themes" / "etf-theme-xs"
    t.mkdir(parents=True)
    listed = theme_cards if theme_cards is not None else ["IDEA-064"]
    (t / "theme.yaml").write_text(
        "theme: etf-theme-xs\nresearcher: etf-theme-xs\nopened: 2026-12-01\n"
        f"status: open\noutcome: null\ncards: [{', '.join(listed)}]\n"
    )
    for base in ("signals", "conditions", "strategies"):
        (tmp_path / "alpha_research" / "research" / base).mkdir()
    return Paths(repo=tmp_path)


def _eda(paths, n=64, conclusion_text=None, plan=True):
    folder = paths.studies / FOLDER.replace("064", f"{n:03d}")
    folder.mkdir(parents=True, exist_ok=True)
    if plan:
        (folder / "eda_plan.md").write_text("# plan\n")
    (folder / "study.yaml").write_text(
        f"kind: eda\ncard: IDEA-{n:03d}\nstatus: complete\nverdict: chain holds\n"
        "next_step: a spec\n"
    )
    body = "# EDA\n\n## 7. Predictive looks\n\nPredictive looks: 0\n"
    if conclusion_text is not None:
        body += "\n## 8. Conclusion\n\n" + conclusion_text
    (folder / "eda.md").write_text(body)
    return folder


DONE = (
    "Recommendation: spec\n"
    "Reason: who and pressure held in 9 of 11 episodes, the trace was weaker; a spec as carded.\n"
    "Concluded: 2026-12-03\n"
    "Lead decision: pending\n"
)


@pytest.fixture(autouse=True)
def stubs(monkeypatch):
    monkeypatch.setattr(
        d, "_integrity", lambda paths: d.Item("IDEAS integrity", True, "OK")
    )
    monkeypatch.setattr(d, "_committed", lambda path, repo=None: True)
    monkeypatch.setattr(
        d, "eda_gate", lambda card, **kw: {"status": "ok", "findings": []}
    )


class _Ledger:
    def __init__(self, rows=None):
        self.rows = rows or {}

    def latest(self, spec_hash):
        return self.rows.get(spec_hash)


# ------------------------------------------------------------------ level card


def test_a_complete_card_passes(tmp_path):
    paths = _repo(tmp_path, [_card()])
    _eda(paths)
    rep = check_card("IDEA-064", paths)
    assert rep.ok, rep.lines()
    assert {i.name for i in rep.items} >= {
        "card line",
        "written prior",
        "lead power",
        "live source",
        "no repeat",
        "theme",
        "EDA plan",
        "open-card cap",
    }


@pytest.mark.parametrize(
    "drop, item",
    [
        ("Not a repeat: no card in the family. ", "no repeat"),
        ("Live source: yfinance daily bars, verified.", "live source"),
        ("**Written prior (DX23).** ", "written prior"),
        (" → **0.226**", "lead power"),
    ],
)
def test_each_missing_marker_is_named(tmp_path, drop, item):
    paths = _repo(tmp_path, [_card().replace(drop, "")])
    _eda(paths)
    rep = check_card("IDEA-064", paths)
    assert not rep.ok
    assert [i.name for i in rep.items if not i.ok] == [item]


def test_low_power_needs_what_could_raise_it(tmp_path):
    paths = _repo(tmp_path, [_card(power="0.081")])
    _eda(paths)
    low = {i.name: i for i in check_card("IDEA-064", paths).items}["lead power"]
    assert not low.ok and "could raise" in low.detail

    paths.ideas.write_text(
        paths.ideas.read_text().replace(
            "Not a repeat", "What could raise the power: more names. Not a repeat"
        )
    )
    assert check_card("IDEA-064", paths).ok


def test_a_card_at_the_dx130_line_needs_no_such_words(tmp_path):
    """0.15 was below the old 20% line; a new card is checked against the 10% line."""
    paths = _repo(tmp_path, [_card(power="0.150")])
    _eda(paths)
    assert check_card("IDEA-064", paths).ok


def test_a_team_card_must_sit_in_a_theme_and_have_its_plan(tmp_path):
    paths = _repo(tmp_path, [_card()], theme_cards=[])
    rep = {i.name: i for i in check_card("IDEA-064", paths).items}
    assert not rep["theme"].ok and not rep["EDA plan"].ok


def test_the_open_card_cap(tmp_path):
    cards = ["IDEA-064", "IDEA-065", "IDEA-066"]
    paths = _repo(tmp_path, [_card(n) for n in (64, 65, 66)], theme_cards=cards)
    for n in (64, 65, 66):
        _eda(paths, n)
    cap = {i.name: i for i in check_card("IDEA-066", paths).items}["open-card cap"]
    assert not cap.ok and f"cap {OPEN_CARD_CAP}" in cap.detail

    _eda(paths, 64, DONE)  # one concluded: two wait, at the cap
    assert check_card("IDEA-066", paths).ok


# ------------------------------------------------------------------ level eda


def test_conclusion_parsing():
    got = conclusion(
        "## 8. Conclusion\n\n" + DONE.replace("pending", "close (lead, 2026-12-04)")
    )
    assert got["recommendation"] == "spec" and got["concluded"] == "2026-12-03"
    assert got["lead_decision"] == "close"
    assert conclusion("## 7. Predictive looks\n") is None


def test_the_unfilled_template_never_passes():
    template = Path(d.REPO / "knowledge/shared/eda/templates/eda.md").read_text()
    got = conclusion(template)
    assert got is not None and got["recommendation"] == ""
    assert d._date(got["concluded"]) is None and d.REASON_PLACEHOLDER in got["reason"]


def test_a_complete_eda_conclusion_passes(tmp_path):
    paths = _repo(tmp_path, [_card(extra=" · **recommends spec**")])
    _eda(paths, conclusion_text=DONE)
    rep = check_eda("IDEA-064", paths)
    assert rep.ok, rep.lines()


def test_an_eda_without_a_conclusion_is_missing(tmp_path):
    paths = _repo(tmp_path, [_card()])
    _eda(paths)
    rep = {i.name: i for i in check_eda("IDEA-064", paths).items}
    assert not rep["conclusion"].ok and not rep["card line"].ok


def test_two_recommendations_are_not_one(tmp_path):
    paths = _repo(tmp_path, [_card(extra=" · recommends spec")])
    _eda(paths, conclusion_text=DONE.replace("spec\n", "spec or narrow\n", 1))
    rec = {i.name: i for i in check_eda("IDEA-064", paths).items}["recommendation"]
    assert not rec.ok


# ------------------------------------------------------------------ level spec


@pytest.mark.parametrize(
    "decision, spec_name, ok",
    [
        ("pending", "signal.yaml", False),
        ("close (lead, 2026-12-04)", "signal.yaml", False),
        ("spec (lead, 2026-12-04)", "signal.yaml", True),
        ("narrow (lead, 2026-12-04)", "signal.yaml", True),
        ("conditioner (lead, 2026-12-04)", "signal.yaml", False),
        ("conditioner (lead, 2026-12-04)", "condition.yaml", True),
    ],
)
def test_a_spec_needs_the_leads_decision(tmp_path, decision, spec_name, ok):
    paths = _repo(tmp_path, [_card()])
    _eda(paths, conclusion_text=DONE.replace("pending", decision))
    item = d._lead_allows("IDEA-064", tmp_path / "x" / spec_name, paths)
    assert item.ok is ok, item.detail


# ------------------------------------------------------------------ DX106: risk cards need an EDA


def test_a_risk_card_needs_its_eda_plan_at_card_level(tmp_path):
    paths = _repo(tmp_path, [_card(role="risk", eda=False)])
    items = {i.name: i for i in check_card("IDEA-064", paths).items}
    assert "EDA plan" in items and not items["EDA plan"].ok
    paths = _repo(tmp_path / "with", [_card(role="risk")])
    _eda(paths)
    items = {i.name: i for i in check_card("IDEA-064", paths).items}
    assert items["EDA plan"].ok, items["EDA plan"].detail


def test_a_method_card_still_needs_no_eda_plan(tmp_path):
    paths = _repo(tmp_path, [_card(role="method", eda=False)])
    assert "EDA plan" not in {i.name for i in check_card("IDEA-064", paths).items}


def test_a_risk_card_at_eda_level(tmp_path):
    paths = _repo(tmp_path, [_card(role="risk", extra=" · **recommends spec**")])
    _eda(paths, conclusion_text=DONE)
    rep = check_eda("IDEA-064", paths)
    assert rep.ok, rep.lines()
    paths = _repo(tmp_path / "without", [_card(role="risk", eda=False)])
    rep = {i.name: i for i in check_eda("IDEA-064", paths).items}
    assert not rep["conclusion"].ok


@pytest.mark.parametrize(
    "role, with_eda, ok",
    [
        ("risk", False, False),  # DX106: a risk card's spec waits for its EDA
        ("risk", True, True),
        ("method", False, True),  # still exempt
    ],
)
def test_a_risk_card_spec_needs_the_eda(tmp_path, role, with_eda, ok):
    paths = _repo(tmp_path, [_card(role=role, eda=with_eda)])
    if with_eda:
        _eda(paths, conclusion_text=DONE.replace("pending", "spec (lead, 2026-12-11)"))
    item = d._lead_allows("IDEA-064", tmp_path / "x" / "signal.yaml", paths)
    assert item.ok is ok, item.detail


# ------------------------------------------------------------------ final


def _final(paths, outcome="closed", figures=3, cards=("IDEA-064",)):
    folder = paths.themes / "etf-theme-xs"
    status = "closed" if outcome == "closed" else "open"
    (folder / "theme.yaml").write_text(
        f"theme: etf-theme-xs\nopened: 2026-12-01\nstatus: {status}\noutcome: {outcome}\n"
        f"cards: [{', '.join(cards)}]\n"
    )
    names = " ".join(cards)
    (folder / "close_memo.md").write_text(
        "".join(f"## {s}\n\n{names}\n\n" for s in d.CLOSE_SECTIONS)
    )
    (folder / "fig").mkdir(exist_ok=True)
    figs = ""
    for i in range(figures):
        (folder / "fig" / f"{i}.png").write_bytes(b"png")
        figs += f"![图 {i}](fig/{i}.png)\n"
    (folder / "share_report.md").write_text(
        "".join(f"## {s}\n\n{names}\n\n" for s in d.SHARE_SECTIONS) + figs
    )
    return folder


def test_a_closed_theme_with_memo_and_share_report_passes(tmp_path):
    paths = _repo(tmp_path, [_card()])
    _final(paths)
    rep = check_final("etf-theme-xs", paths)
    assert rep.ok, rep.lines()


def test_a_theme_closed_before_any_card_passes(tmp_path):
    paths = _repo(tmp_path, [_card()], theme_cards=[])
    _final(paths, cards=())
    rep = check_final("etf-theme-xs", paths)
    assert rep.ok, rep.lines()
    record = {i.name: i for i in rep.items}["theme record"]
    assert "closed before any card" in record.detail


@pytest.mark.parametrize("outcome", ["proposal", "null"])
def test_a_theme_with_no_card_needs_to_be_closed(tmp_path, outcome):
    paths = _repo(tmp_path, [_card()], theme_cards=[])
    _final(paths, outcome=outcome, cards=())
    rep = {i.name: i for i in check_final("etf-theme-xs", paths).items}
    assert not rep["theme record"].ok


def test_final_names_what_is_missing(tmp_path):
    paths = _repo(tmp_path, [_card()])
    folder = _final(paths, figures=2)
    (folder / "share_report.md").write_text(
        (folder / "share_report.md").read_text().replace("## 关键图", "## 图")
        + "![gone](fig/gone.png)\n"
    )
    rep = {i.name: i for i in check_final("etf-theme-xs", paths).items}
    assert not rep["share report"].ok and "关键图" in rep["share report"].detail
    assert not rep["figures"].ok and "fig/gone.png" in rep["figures"].detail


def test_a_proposal_outcome_needs_a_go(tmp_path):
    paths = _repo(tmp_path, [_card(status="proposal")])
    _final(paths, outcome="proposal")
    prop = paths.strategies / "theme_52w_2026-12-10"
    prop.mkdir()
    (prop / "proposal.md").write_text(
        "# 2026-12-10: adversarial review of the IDEA-064 PASS\n\n**Recommendation: NO-GO.**\n"
    )
    assert not check_final("etf-theme-xs", paths).ok
    (prop / "proposal.md").write_text(
        "# 2026-12-10: adversarial review of the IDEA-064 PASS\n\n**Recommendation: GO.**\n"
    )
    assert check_final("etf-theme-xs", paths).ok


# ------------------------------------------------------------------ team view


def test_team_status_counts_the_week_and_the_levels(tmp_path):
    cards = ["IDEA-064", "IDEA-065", "IDEA-066"]
    paths = _repo(tmp_path, [_card(n) for n in (64, 65, 66)], theme_cards=cards)
    _eda(paths, 64, DONE)  # concluded Thursday 2026-12-03
    _eda(paths, 65, DONE.replace("pending", "close (lead, 2026-12-04)"))
    _eda(paths, 66)
    ledger = _Ledger()

    (row,) = team_status(paths, ledger, today=date(2026, 12, 5))
    levels = {r["card"]: r["level"] for r in row["cards"]}
    assert levels == {"IDEA-064": "eda", "IDEA-065": "closed", "IDEA-066": "card"}
    assert row["eda_this_week"] == 2 and not row["below_floor"]
    assert row["waiting_for_eda"] == ["IDEA-066"] and not row["over_cap"]

    (row,) = team_status(paths, ledger, today=date(2026, 12, 9))  # the next week
    assert row["eda_this_week"] == 0 and row["below_floor"]
    assert level_reached("IDEA-099", paths, ledger) == "missing"


# ------------------------------------------------------------------ CLI


def test_cli_refuses_a_final_check_without_a_theme(capsys):
    assert main(["deliverable", "--level", "final"]) == 2
    assert "needs --theme" in capsys.readouterr().out
    assert main(["deliverable", "--level", "spec", "IDEA-064"]) == 2
