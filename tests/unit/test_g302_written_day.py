"""The line over a folded original says the day the text was written, not the later day in a page's name (G302)."""

import os
import subprocess

from alpha_research.research_pack.home import mdhtml

FOLDER = "alpha_research/research/signals/x_idea051"


def _commit(root, day):
    env = {
        **os.environ,
        "GIT_AUTHOR_DATE": f"{day}T12:00:00",
        "GIT_COMMITTER_DATE": f"{day}T12:00:00",
    }
    for args in (
        ["add", "-A"],
        [
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "commit",
            "-qm",
            "x",
            "--no-verify",
        ],
    ):
        subprocess.run(["git", "-C", str(root), *args], check=True, env=env)


def test_the_written_day_is_never_later_than_the_first_commit_of_the_markdown(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    folder = tmp_path / FOLDER
    folder.mkdir(parents=True)
    (folder / "report.md").write_text("# x\n", encoding="utf-8")
    page, md = folder / "2026-11-12_IDEA-051_x_筛选.html", f"{FOLDER}/report.md"
    # not committed yet: the day in the page's name stands
    assert mdhtml._written(page, tmp_path, md) == "2026-11-12"
    _commit(tmp_path, "2026-11-09")
    assert mdhtml._written(page, tmp_path, md) == "2026-11-09"
    assert mdhtml._written(page, tmp_path) == "2026-11-12"
    # a day in the name that is earlier than the first commit stays
    assert (
        mdhtml._written(folder / "2026-11-04_IDEA-051_x_评审.html", tmp_path, md)
        == "2026-11-04"
    )
    # no day in any name: none is made up
    assert mdhtml._written(tmp_path / "x.html", tmp_path, md) == ""
