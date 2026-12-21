"""The research tracker (G220, DX172): frozen history, one entry file per PR, one chronological view."""

import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from alpha_research.research_tracker import entries as en
from alpha_research.research_tracker import migrate as mg
from alpha_research.research_tracker.__main__ import main

REPO = Path(__file__).resolve().parents[2]

GOOD = """---
section: Process
---

### 2026-12-21 — RF-TEAM G220: one entry file per PR (researcher session bond-state)
- What and why
- Files: alpha_research/research_tracker/
- Status: COMPLETE

### 2026-12-22 — RF-TEAM G220: a later fix on the same branch
- Status: COMPLETE
"""
NAME = "2026-12-21_G220_rf-team-g220-tracker-entries.md"


# --------------------------------------------------------------------------- the repo itself


def test_the_repo_passes_the_check():
    """Runs on every PR: a change to the frozen history, or a malformed entry file, fails CI."""
    assert en.check(REPO) == []


def test_the_frozen_history_keeps_its_entries():
    entries = en.parse((REPO / en.HISTORY).read_text(encoding="utf-8"), en.HISTORY)
    assert len(entries) >= 345
    assert min(e.date for e in entries).startswith("2026-0")
    assert any(e.heading.startswith("2026-12-21 — RF-TEAM G211") for e in entries)


# --------------------------------------------------------------------------- entry files


def test_a_good_entry_file():
    assert en.check_entry_file(NAME, GOOD) == []
    got = en.parse(en.FRONT.sub("", GOOD), NAME, en.front_matter(GOOD)["section"])
    assert [(e.date, e.section) for e in got] == [
        ("2026-12-21", "Process"),
        ("2026-12-22", "Process"),
    ]


def test_the_new_command_writes_a_file_the_check_accepts():
    text = en.new_entry("2026-12-21", "G220", "bond-state", "one entry file per PR")
    assert (
        en.check_entry_file(en.entry_name("2026-12-21", "G220", "claude/x"), text) == []
    )
    assert en.entry_name("2026-12-13", "G101/G114", "rf-ml-lit-basis-IDEA091") == (
        "2026-12-13_G101_rf-ml-lit-basis-idea091.md"
    )


@pytest.mark.parametrize(
    "name, text, said",
    [
        ("G220.md", GOOD, "the name must be"),
        (
            NAME,
            GOOD.replace("- Status: COMPLETE\n\n###", "\n###"),
            "no `- Status:` line",
        ),
        (NAME, "a note first\n" + GOOD, "text before the first"),
        (NAME, GOOD + "## A section\n", "a `#` or `##` heading"),
        ("2026-12-20_G220_x.md", GOOD, "the file name 2026-12-20"),
        ("2026-12-21_G221_x.md", GOOD, "does not name G221"),
        (
            NAME,
            GOOD.replace("2026-12-22 —", "2026-12-22:"),
            "must read `### YYYY-MM-DD",
        ),
        (NAME, "---\nsection: x\n---\n", "no entry"),
    ],
)
def test_a_malformed_entry_file_is_named(name, text, said):
    assert any(said in p for p in en.check_entry_file(name, text))


def _tree(tmp_path, history="# Strategy Tracker\n", files=None):
    (tmp_path / en.HISTORY).parent.mkdir(parents=True)
    (tmp_path / en.HISTORY).write_text(history, encoding="utf-8")
    (tmp_path / en.ENTRY_DIR).mkdir()
    for name, text in (files or {}).items():
        (tmp_path / en.ENTRY_DIR / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_a_changed_history_is_refused(tmp_path, monkeypatch):
    root = _tree(tmp_path, "# Strategy Tracker\n")
    monkeypatch.setattr(en, "HISTORY_SHA256", en.sha256("# Strategy Tracker\n"))
    assert en.check(root) == []
    (root / en.HISTORY).write_text(
        "# Strategy Tracker\n### 2026-12-22 — late\n", encoding="utf-8"
    )
    assert "is frozen since 2026-12-21" in en.check(root)[0]


def test_a_rendered_file_and_a_folder_are_refused(tmp_path, monkeypatch):
    root = _tree(tmp_path, files={"README.md": "about the folder"})
    (root / en.ENTRY_DIR / "old").mkdir()
    monkeypatch.setattr(en, "HISTORY_SHA256", en.sha256("# Strategy Tracker\n"))
    got = en.check(root, ["data/research_tracker/STRATEGY_TRACKER.md", "README.md"])
    assert len(got) == 2
    assert "no folders" in got[0] and "never committed" in got[1]


# --------------------------------------------------------------------------- one chronological view

HISTORY = """# Strategy Tracker

## Topic A

### 2026-12-01 — RF-TEAM G1: first (researcher x)
- Status: COMPLETE

### 2026-12-21 — RF-TEAM G9: last of the old file (researcher x)
- Status: COMPLETE
"""


def test_the_view_is_one_chronological_list():
    files = {
        en.HISTORY: HISTORY,
        f"{en.ENTRY_DIR}/{NAME}": GOOD,
        f"{en.ENTRY_DIR}/notes.txt": "not an entry file",
    }
    got = en.chronological(en.from_texts(files))
    assert [e.heading[:22] for e in got] == [
        "2026-12-22 — RF-TEAM G",
        "2026-12-21 — RF-TEAM G",  # the entry file before the history on the same day
        "2026-12-21 — RF-TEAM G",
        "2026-12-01 — RF-TEAM G",
    ]
    assert got[1].path.endswith(NAME) and got[2].path == en.HISTORY
    text = en.render(got, datetime(2026, 12, 21, tzinfo=timezone.utc))
    assert (
        text.index("## 2026-12-22")
        < text.index("## 2026-12-21")
        < text.index("## 2026-12-01")
    )
    assert "*Topic A · STRATEGY_TRACKER.md (frozen)*" in text
    assert "1 entry files" in text
    assert [
        e.heading[15:25].split(":")[0][-2:]
        for e in en.filtered(got, since="2026-12-02", grep="g9")
    ] == ["G9"]


# --------------------------------------------------------------------------- migrate-branch


def _git(root, *args):
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout


BASE = """# Strategy Tracker
# 2026-12-01: RF-TEAM G1 — first

## Topic A

### 2026-12-01 — RF-TEAM G1: first (researcher x)
- Status: COMPLETE

## Topic B

### 2026-12-02 — RF-TEAM G2: second (researcher y)
- one bullet
- Status: COMPLETE
"""


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / en.HISTORY).parent.mkdir(parents=True)
    _git(tmp_path, "init", "-q", "-b", "main", str(root))
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    (root / en.HISTORY).write_text(BASE, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def _branch(root, text):
    _git(root, "checkout", "-q", "-b", "claude/rf-team-g7-work")
    (root / en.HISTORY).write_text(text, encoding="utf-8")
    _git(root, "commit", "-qam", "branch adds to the tracker")


def _freeze_main(root):
    _git(root, "checkout", "-q", "main")
    frozen = BASE.replace(
        "# Strategy Tracker\n", "# Strategy Tracker\n\n> Frozen.\n\n", 1
    )
    (root / en.HISTORY).write_text(frozen, encoding="utf-8")
    _git(root, "commit", "-qam", "freeze")
    _git(root, "checkout", "-q", "claude/rf-team-g7-work")
    return frozen


def test_migrate_moves_a_branch_and_main_then_merges_clean(repo):
    added = BASE.replace(
        "# 2026-12-01: RF-TEAM G1 — first\n",
        "# 2026-12-21: RF-TEAM G7 — the work\n# 2026-12-01: RF-TEAM G1 — first\n",
    ).replace(
        "- one bullet\n",
        "- one bullet\n- Same day: a fix added later\n",
    )
    added += "\n### 2026-12-21 — RF-TEAM G7: the work (researcher session z)\n- did it\n- Status: COMPLETE\n"
    _branch(repo, added)
    frozen = _freeze_main(repo)

    p = mg.migrate_branch(repo, "main")
    assert (
        p.name == "2026-12-21_G7_rf-team-g7-work.md"
    )  # named after the first new entry, which comes first
    assert p.n_entries == 2 and p.dropped == ["# 2026-12-21: RF-TEAM G7 — the work"]
    assert p.text.startswith(
        "---\nsection: Topic B\n---\n\n### 2026-12-21 — RF-TEAM G7: the work (researcher session z)\n"
        "- did it\n- Status: COMPLETE\n\n### 2026-12-02 — added to the entry 'RF-TEAM G2: second (researcher y)'"
    )
    assert p.text.endswith(
        "- Same day: a fix added later\n- Status: see the entry above (moved from STRATEGY_TRACKER.md by migrate-branch)\n"
    )
    assert en.check_entry_file(p.name, p.text) == []

    target = mg.apply(repo, p, "main", commit=True)
    assert target.read_text(encoding="utf-8") == p.text
    assert (repo / en.HISTORY).read_text(encoding="utf-8") == frozen
    _git(repo, "merge", "-q", "--no-edit", "main")  # raises on a conflict
    assert (repo / en.HISTORY).read_text(encoding="utf-8") == frozen
    assert "- Same day: a fix added later" not in (repo / en.HISTORY).read_text(
        encoding="utf-8"
    )


def test_migrate_names_the_file_after_the_first_new_entry(repo):
    _branch(
        repo,
        BASE
        + "\n### 2026-12-21 — RF-TEAM G7: the work (researcher z)\n- Status: COMPLETE\n",
    )
    p = mg.migrate_branch(repo, "main")
    assert p.name == "2026-12-21_G7_rf-team-g7-work.md"
    assert en.check_entry_file(p.name, p.text) == []


def test_migrate_turns_a_lone_header_line_into_an_entry(repo):
    _branch(
        repo,
        BASE.replace(
            "# Strategy Tracker\n",
            "# Strategy Tracker\n# 2026-12-21: RF-TEAM G7 — only a line\n",
        ),
    )
    p = mg.migrate_branch(repo, "main")
    assert (
        p.text
        == "### 2026-12-21 — RF-TEAM G7 — only a line\n- Status: COMPLETE (moved from the tracker's header line)\n"
    )
    assert p.dropped == []


def test_migrate_refuses_changed_lines_and_no_lines(repo):
    _branch(repo, BASE.replace("- one bullet\n", "- one bullet, reworded\n"))
    with pytest.raises(
        mg.MigrateError, match="changed lines of the entry '### 2026-12-02"
    ):
        mg.migrate_branch(repo, "main")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "checkout", "-q", "-b", "claude/other")
    with pytest.raises(mg.MigrateError, match="did not change"):
        mg.migrate_branch(repo, "main")


@pytest.mark.parametrize(
    "edit, said",
    [
        (
            lambda t: t.replace("## Topic B\n", "## Topic B, renamed\n"),
            "outside the dated entries",
        ),
        (lambda t: t.split("\n### 2026-12-02")[0] + "\n", "removed 1 entries"),
    ],
)
def test_migrate_refuses_edits_outside_new_lines(repo, edit, said):
    _branch(repo, edit(BASE))
    with pytest.raises(mg.MigrateError, match=said):
        mg.migrate_branch(repo, "main")


def test_migrate_refuses_a_name_already_on_main(repo):
    _branch(
        repo,
        BASE
        + "\n### 2026-12-21 — RF-TEAM G7: the work (researcher z)\n- Status: COMPLETE\n",
    )
    p = mg.migrate_branch(repo, "main")
    _git(repo, "checkout", "-q", "main")
    (repo / en.ENTRY_DIR).mkdir()
    (repo / en.ENTRY_DIR / p.name).write_text("other\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "same name on main")
    _git(repo, "checkout", "-q", "claude/rf-team-g7-work")
    with pytest.raises(mg.MigrateError, match="exists already; pass --tag"):
        mg.apply(repo, p, "main")


def test_the_command_dry_run_changes_nothing(repo, monkeypatch, capsys):
    _branch(
        repo,
        BASE
        + "\n### 2026-12-21 — RF-TEAM G7: the work (researcher z)\n- Status: COMPLETE\n",
    )
    monkeypatch.chdir(repo)
    assert main(["migrate-branch", "--base", "main", "--dry-run"]) == 0
    assert (
        "would write alpha_research/research/tracker/2026-12-21_G7_rf-team-g7-work.md"
        in capsys.readouterr().out
    )
    assert not (repo / en.ENTRY_DIR).exists()
    assert main(["migrate-branch", "--base", "main", "--head", "main"]) == 1


def test_a_detached_head_needs_a_tag(repo, monkeypatch, capsys):
    """Detached, git names the branch HEAD: refused, not ``..._head.md`` (G220 follow-up, #388)."""
    _branch(
        repo,
        BASE
        + "\n### 2026-12-21 — RF-TEAM G7: the work (researcher z)\n- Status: COMPLETE\n",
    )
    _git(repo, "checkout", "-q", "--detach")
    with pytest.raises(mg.MigrateError, match=r"detached HEAD\): pass --tag"):
        mg.migrate_branch(repo, "main")
    p = mg.migrate_branch(repo, "main", tag="claude/rf-team-g7-work")
    assert p.name == "2026-12-21_G7_rf-team-g7-work.md"

    monkeypatch.chdir(repo)
    assert main(["migrate-branch", "--base", "main", "--dry-run"]) == 1
    assert "detached HEAD" in capsys.readouterr().err
    args = ["new", "G8", "--session", "z", "--title", "t", "--date", "2026-12-22"]
    assert main(args) == 1
    assert not (repo / en.ENTRY_DIR).exists()
    assert main(args + ["--tag", "rf-team-g8-x"]) == 0
    assert (repo / en.ENTRY_DIR / "2026-12-22_G8_rf-team-g8-x.md").exists()


def test_the_tag_is_the_branch_name_or_the_given_tag():
    assert mg.branch_tag("claude/rf-team-g7-work") == "rf-team-g7-work"
    assert mg.branch_tag("origin/claude/Rf-X") == "rf-x"
    assert mg.branch_tag("HEAD", "claude/rf-y") == "rf-y"
    for detached in ("HEAD", ""):
        with pytest.raises(mg.MigrateError):
            mg.branch_tag(detached)
