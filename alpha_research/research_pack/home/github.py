"""GitHub's list of merged PRs, for the ones main's own history cannot show (G196).

A PR that reached ``main`` through another PR has no merge commit of its own on ``main``'s first-parent line, so the
merge records miss it. ``gh pr list`` names them all. The page reads it on the same schedule as ``git fetch`` (never per
request), and when ``gh`` is missing, signed out or offline the page says so and counts only the merge records.

The list is asked for without the files: with them GitHub gave up on 442 PRs (HTTP 502 after 18 s, 2026-12-23), without
them it answers in 4 s. The files are read once, and only for the few PRs the merge records miss (``files``).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import AbstractSet, Any, Dict, List, Sequence, Tuple

from alpha_research.research_pack.home import effort
from alpha_research.research_pack.home.gitsrc import Commit, when

LIMIT = 500
BATCH = 40  # PRs per request for their files
# The page runs as a launchd service, whose PATH has none of these folders: ``gh`` looked "not installed" there.
PLACES = ("/opt/homebrew/bin/gh", "/usr/local/bin/gh")


def program() -> str:
    return (
        shutil.which("gh") or next((p for p in PLACES if Path(p).is_file()), "") or "gh"
    )


def _ask(repo: Path, args: Sequence[str], timeout: int) -> Tuple[Any, str]:
    """(what ``gh`` answered, '') or (None, why not)."""
    try:
        done = subprocess.run(
            [program(), *args],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return None, "找不到 gh"
    except subprocess.TimeoutExpired:
        return None, "gh 超时"
    except OSError as exc:
        return None, f"gh 起不来（{type(exc).__name__}）"
    if done.returncode != 0:
        said = done.stderr.strip().splitlines() or ["没有说明"]
        return None, "gh 报错：" + said[-1][:120]
    try:
        return json.loads(done.stdout), ""
    except ValueError:
        return None, "gh 的输出读不出来"


def read(repo: Path, timeout: int = 60) -> Tuple[List[Dict], str]:
    """(PRs without their files, '') or ([], why it could not be read). Reads only; changes nothing on GitHub."""
    data, why = _ask(
        repo,
        ["pr", "list", "--state", "merged", "--limit", str(LIMIT)]
        + ["--json", "number,title,mergedAt,mergeCommit"],
        timeout,
    )
    if why:
        return [], why
    return (data, "") if isinstance(data, list) else ([], "gh 的输出不是列表")


def files(
    repo: Path, numbers: Sequence[int], timeout: int = 60
) -> Tuple[Dict[int, List[Dict]], str]:
    """The files each PR changed (the first 100), and why some are missing, or ''."""
    out: Dict[int, List[Dict]] = {}
    for k in range(0, len(numbers), BATCH):
        some = numbers[k : k + BATCH]
        each = " ".join(
            f"p{int(n)}: pullRequest(number: {int(n)}) {{ files(first: 100) {{ nodes {{ path }} }} }}"
            for n in some
        )
        query = (
            "query($owner: String!, $name: String!) "
            f"{{ repository(owner: $owner, name: $name) {{ {each} }} }}"
        )
        data, why = _ask(
            repo,
            ["api", "graphql", "-F", "owner={owner}", "-F", "name={repo}"]
            + ["-f", f"query={query}"],
            timeout,
        )
        if why:
            return out, why
        try:
            found = data["data"]["repository"]
            for n in some:
                out[int(n)] = list(found[f"p{int(n)}"]["files"]["nodes"])
        except (KeyError, TypeError):
            return out, "gh 的输出读不出来"
    return out, ""


def extra(listed: List[Dict], known: AbstractSet[int]) -> List[effort.MergedPR]:
    """The merged PRs GitHub lists that have no merge commit on main's first-parent line, classified like the others."""
    out = []
    for p in listed:
        try:
            n = int(p["number"])
            if n in known:
                continue
            paths = [("M", str(f["path"])) for f in p.get("files") or []]
            sha = str((p.get("mergeCommit") or {}).get("oid") or f"pr{n}")
            commit = Commit(sha, when(str(p["mergedAt"])), str(p["title"]), n, paths)
        except (KeyError, TypeError, ValueError):
            continue
        out.append(effort.to_pr(commit, source="github"))
    return out
