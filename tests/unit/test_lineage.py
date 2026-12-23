"""alpha_research.lineage (G146): the model registry, the cards' inspired-by lines and the Obsidian export."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from alpha_research.lineage import export, ideas, registry

ROOT = Path(__file__).resolve().parents[2]

CARDS = """# ideas

### IDEA-001 · first-idea
`regime` · **status: unvalidated** · **10/15**
*source:* a paper, Smith (2001, Journal of Finance)
*related:* [IDEA-002](#idea-002) the follow-up: the same read on bonds

### IDEA-002 · second-idea
`regime` · **status: graveyard** · **9/15**
*source:* the IDEA-001 EDA and the recorded run of rp_trend_book_v1
*related:* [IDEA-001](#idea-001) the parent

### IDEA-003 · third-idea
`regime` · **status: unvalidated** · **8/15**
*source:* nothing named
*related:* [IDEA-002](#idea-002) a neighbour on the same data
"""


def model(mid, parent=None, **kw):
    row = {
        "id": mid,
        "name": f"测试账本{mid}",
        "kind": "book",
        "parent": parent,
        "change": "一行说明",
        "card": None,
        "studies": [],
        "prs": [],
        "status": "tested",
        "first_seen": "2026-12-16",
    }
    row.update(kw)
    return row


def write(tmp_path, rows, cards=CARDS):
    reg = tmp_path / "models.yaml"
    reg.write_text(yaml.safe_dump(rows, allow_unicode=True), encoding="utf-8")
    ide = tmp_path / "IDEAS.md"
    ide.write_text(cards, encoding="utf-8")
    return reg, ide


def test_the_repo_registry_and_cards_pass():
    assert registry.check() == []
    assert ideas.check() == []
    models = registry.model_ids()
    assert len(models) >= 43
    assert models["M-010"].extra["strategy_id"] == "rp_trend_book_v1"
    assert models["M-030"].parent == "M-010" and models["M-030"].card == "IDEA-095"
    assert all(
        m.status == "tested"
        for k, m in models.items()
        if "R1" <= m.name.split("：")[0][-2:] <= "R5"
    )
    # every pool manifest has a model
    pool = {
        p.name
        for p in (ROOT / "alpha_research/research/pool").iterdir()
        if (p / "manifest.yaml").exists()
    }
    assert pool <= {m.extra.get("strategy_id") for m in models.values()}


@pytest.mark.parametrize(
    "rows, says",
    [
        ([model("M-001"), model("M-001")], "used twice"),
        ([model("M-001", parent="M-009")], "parent M-009 is not in the registry"),
        ([model("M-001", parent="M-002"), model("M-002", parent="M-001")], "loops"),
        ([model("M-001", name="第一名")], "rank or a code"),
        ([model("M-001", name="候选主角")], "rank or a code"),
        ([model("M-001", name="旧底仓里的第二名")], "names a rank"),
        ([model("M-001", kind="strategy")], "kind"),
        ([model("M-001", status="good")], "status"),
        ([model("M-001", card="IDEA-777")], "not an IDEAS card"),
        (
            [model("M-001", studies=["knowledge/studies/no_such_study"])],
            "does not exist",
        ),
        ([model("M-1")], "id must look like"),
        ([model("M-001", first_seen="soon")], "not a date"),
        ([model("M-001", uncertain="")], "needs its reason"),
        ([model("M-001", short="base book")], "is Chinese, at most"),
        ([model("M-001", short="很" * 13)], "is Chinese, at most"),
        ([model("M-001", curve="x/daily.csv#a")], "needs the entry's run"),
        ([model("M-001", run="late:G1", curve="no/such.csv#a")], "must be <path"),
        ([model("M-001", run="late:G1", curve="data.txt#a")], "must be <path"),
        ([model("M-001", run="late:G1", curve="daily.csv")], "must be <path"),
        (
            [model("M-001", run="late:G1", curve="daily.csv#zzz")],
            "column 'zzz' is not in daily.csv",
        ),
        (
            [model("M-001", run="late:G1", curve="daily.csv#zzz:excess")],
            "column 'zzz' is not in daily.csv",
        ),
        (
            [model("M-001", run="late:G1", curve="daily.csv#a:exces")],
            "column 'a:exces' is not in daily.csv",
        ),
    ],
)
def test_registry_check_refuses(tmp_path, rows, says):
    (tmp_path / "daily.csv").write_text("date,a,b\n2020-01-01,0.1,0.2\n")
    (tmp_path / "data.txt").write_text("x")
    reg, ide = write(tmp_path, rows)
    problems = registry.check(reg, ide, root=tmp_path)
    assert any(says in p for p in problems), problems


def test_a_named_line_of_a_run_needs_the_run_itself(tmp_path):
    """G277: the home page looks a card's book up under the bare run; IDEA-070's sat under "#signal", so no chart."""
    path, ideas = write(tmp_path, [model("M-001", run="sig@abc#signal")])
    got = [p for p in registry.check(path, ideas, tmp_path) if "no entry for" in p]
    assert len(got) == 1 and "M-001" in got[0]
    rows = [model("M-001", run="sig@abc"), model("M-002", run="sig@abc#对照")]
    path, ideas = write(tmp_path, rows)
    assert not [p for p in registry.check(path, ideas, tmp_path) if "no entry for" in p]


def test_a_curve_with_its_run_file_and_columns_passes(tmp_path):
    import gzip

    with gzip.open(tmp_path / "daily.csv.gz", "wt") as fh:
        fh.write("date,60/40,cash\n2020-01-01,0.1,0.0\n")
    for spec in (
        "daily.csv.gz#60/40",
        "daily.csv.gz#60/40-cash",
        "daily.csv.gz#60/40:excess",
        "daily.csv.gz#cash@2020-01-01:2020-12-31",
        "daily.csv.gz#60/40:excess@2020-01-01:2020-12-31",
    ):
        reg, ide = write(tmp_path, [model("M-001", run="late:G1", curve=spec)])
        assert registry.check(reg, ide, root=tmp_path) == [], spec


def test_a_study_on_an_unmerged_branch_is_allowed(tmp_path):
    reg, ide = write(
        tmp_path,
        [model("M-001", studies=["knowledge/studies/x"], on_branch="claude/x")],
    )
    assert registry.check(reg, ide, root=tmp_path) == []


def test_backfill_reads_the_source_line_and_marks_what_it_infers(tmp_path):
    reg, ide = write(tmp_path, [model("M-010")])
    lines = ideas.backfill(ideas.cards(ide), {"M-010"})
    assert lines["IDEA-001"] == " 来源：论文 （补记）"
    # IDEA-002: its source names IDEA-001 and the recorded book; IDEA-001's related line also calls it the follow-up
    assert lines["IDEA-002"].startswith(" [IDEA-001](#idea-001) · M-010 · 来源：")
    # IDEA-003 names nothing and no card calls it a follow-up or a parent
    assert lines["IDEA-003"] == " 来源：卡片没有写明 （补记）"
    assert ideas.write_backfill(ide, {"M-010"}) == 3
    assert ideas.check(ide, {"M-010"}) == []
    assert ideas.write_backfill(ide, {"M-010"}) == 0  # cards with a line are left alone
    c = ideas.cards(ide)
    assert c["IDEA-002"].links == ["IDEA-001", "M-010"] and c["IDEA-002"].inferred == []


def test_inferred_links_come_from_the_follow_up_phrase(tmp_path):
    text = CARDS.replace(
        "*source:* the IDEA-001 EDA and the recorded run of rp_trend_book_v1",
        "*source:* a study",
    )
    reg, ide = write(tmp_path, [model("M-010")], text)
    lines = ideas.backfill(ideas.cards(ide), {"M-010"})
    assert lines["IDEA-002"].startswith(" [IDEA-001](#idea-001)（推断）")
    assert ideas.parse(lines["IDEA-002"]) == (["IDEA-001"], ["IDEA-001"])


def test_card_check_refuses_links_that_do_not_exist(tmp_path):
    text = CARDS.replace(
        "*source:* nothing named",
        "*source:* nothing named\n*inspired by:* [IDEA-009](#idea-009) · M-077 （补记）",
    )
    reg, ide = write(tmp_path, [model("M-010")], text)
    ideas.write_backfill(ide, {"M-010"})
    problems = ideas.check(ide, {"M-010"})
    assert any("IDEA-009, which is not a card" in p for p in problems)
    assert any("M-077, which is not in the model registry" in p for p in problems)
    assert ideas.check(ROOT / "knowledge/reports/IDEAS.md") == []


def test_export_writes_notes_and_never_touches_a_foreign_folder(tmp_path):
    vault = tmp_path / "vault"
    n = export.export(vault)
    models = registry.load()
    assert n["models"] == len(models) and n["cards"] == len(ideas.cards())
    note = (
        vault
        / export.MODEL_DIR
        / f"{export.model_note(registry.model_ids()['M-030'])}.md"
    ).read_text()
    head = yaml.safe_load(note.split("---")[1])
    assert head["kind"] == "candidate" and head["parent"].startswith("[[M-010 ")
    assert any(c.startswith("[[M-031 ") for c in head["children"])
    assert head["inspired_by"][0].startswith("[[IDEA-095 ")
    assert "kind/candidate" in head["tags"]
    assert (vault / export.INDEX_NOTE).exists()
    graph = vault / ".obsidian" / "graph.json"
    assert json.loads(graph.read_text())["colorGroups"][0]["query"] == "tag:#kind/book"
    # The owner's own colours are kept; a stale note is removed; the export is idempotent.
    graph.write_text('{"colorGroups": []}')
    stale = vault / export.MODEL_DIR / "M-999 已删掉的模型.md"
    stale.write_text("x")
    assert export.export(vault)["removed"] == 1 and not stale.exists()
    assert graph.read_text() == '{"colorGroups": []}'
    foreign = tmp_path / "Obsidian Vault"
    foreign.mkdir()
    (foreign / "my note.md").write_text("mine")
    with pytest.raises(ValueError, match="not made by this exporter"):
        export.export(foreign)
    with pytest.raises(ValueError, match="outside the repo"):
        export.export(ROOT / "docs" / "vault")
    assert (foreign / "my note.md").read_text() == "mine"


def test_cli_check_and_integrity_script():
    out = subprocess.run(
        [sys.executable, "-m", "alpha_research.lineage", "check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0 and out.stdout.startswith("OK"), out.stdout + out.stderr
    out = subprocess.run(
        [sys.executable, "scripts/check_ideas_integrity.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0 and "inspired-by links exist" in out.stdout, out.stdout


def test_studies_pages_and_digests_in_the_vault(tmp_path):
    """G152: one note per study, linked both ways to cards and models; a report index with pages and digests."""
    from alpha_research.lineage import studies

    digests = tmp_path / "digests"
    digests.mkdir()
    (digests / "2026-12-03.md").write_text("主题：日报 2026-12-03\n\n一句话", encoding="utf-8")
    (digests / "20261214_observations.html").write_text(
        "<title>观察</title>", encoding="utf-8"
    )
    (digests / "README.txt").write_text("not a digest")
    vault = tmp_path / "vault"
    n = export.export(vault, digests=digests)
    all_studies = studies.load_studies()
    assert (
        n["studies"] == len(all_studies) > 50 and n["digests"] == 2 and n["pages"] > 30
    )
    assert all(
        s.pages for s in all_studies
    )  # every study shows at least its own report
    note = (vault / export.STUDY_DIR / "2026-12-16_eda_modular-book.md").read_text(
        encoding="utf-8"
    )
    head = yaml.safe_load(note.split("---")[1])
    assert (
        head["kind"] == "eda"
        and "study" in head["tags"]
        and "study/eda" in head["tags"]
    )
    assert head["cards"][0].startswith("[[IDEA-096 ") and any(
        m.startswith("[[M-050 ") for m in head["models"]
    )
    # both ways: the card and the model link back to the study
    card = next((vault / export.CARD_DIR).glob("IDEA-096 *.md")).read_text(
        encoding="utf-8"
    )
    assert "[[2026-12-16_eda_modular-book]]" in card
    model = next((vault / export.MODEL_DIR).glob("M-050 *.md")).read_text(
        encoding="utf-8"
    )
    assert "[[2026-12-16_eda_modular-book]]" in model.split("---")[1]
    index = (vault / export.REPORT_NOTE).read_text(encoding="utf-8")
    dates = [
        ln.split(" | ")[0][2:]
        for ln in index.split("## ")[0].splitlines()
        if ln.startswith("| 20")
    ]
    assert dates == sorted(dates, reverse=True)  # newest first
    assert "\\|IDEA-096]]" in index  # the alias bar is escaped inside the table
    assert "主题：日报 2026-12-03" in index and "20261214_observations.html" in index
    assert "[[报告索引]]" in (vault / export.INDEX_NOTE).read_text(encoding="utf-8")
    # idempotent, and a study note that is gone is removed
    stale = vault / export.STUDY_DIR / "2020-01-01_gone.md"
    stale.write_text("x")
    again = export.export(vault, digests=digests)
    assert again["removed"] == 1 and not stale.exists()
    groups = [
        g["query"]
        for g in json.loads((vault / ".obsidian" / "graph.json").read_text())[
            "colorGroups"
        ]
    ]
    assert "tag:#study" in groups and len(groups) == len(set(groups))


def test_a_vault_from_before_g152_gains_only_the_new_colour_groups(tmp_path):
    vault = tmp_path / "vault"
    export.export(vault)
    (
        vault / ".lineage-graph"
    ).unlink()  # as a G146 vault: no record of what was offered
    graph = vault / ".obsidian" / "graph.json"
    graph.write_text(
        '{"colorGroups": [{"query": "tag:#mine", "color": {"a": 1, "rgb": 1}}]}'
    )
    export.export(vault)
    queries = [g["query"] for g in json.loads(graph.read_text())["colorGroups"]]
    assert queries == [
        "tag:#mine",
        "tag:#study",
        "tag:#report",
    ]  # the owner's group kept, model colours not re-added
    export.export(vault)
    assert [
        g["query"] for g in json.loads(graph.read_text())["colorGroups"]
    ] == queries  # offered once only
