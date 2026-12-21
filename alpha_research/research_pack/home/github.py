"""GitHub's list of merged PRs, for the ones main's own history cannot show (G196).

A PR that reached ``main`` through another PR has no merge commit of its own on ``main``'s first-parent line, so the
merge records miss it. ``gh pr list`` names them all. The page reads it on the same schedule as ``git fetch`` (never per
request), and when ``gh`` is missing, signed out or offline the page says so and counts only the merge records.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import AbstractSet, Dict, List, Tuple

from alpha_research.research_pack.home import effort
from alpha_research.research_pack.home.gitsrc import Commit, when

LIMIT = 500


def read(repo: Path, timeout: int = 90) -> Tuple[List[Dict], str]:
    """(PRs, '') or ([], why it could not be read). Reads only; changes nothing on GitHub."""
    try:
        done = subprocess.run(
            [
                "gh",
                "pr",
                "list",
                "--state",
                "merged",
                "--limit",
                str(LIMIT),
                "--json",
                "number,title,mergedAt,files,mergeCommit",
            ],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return [], "没有安装 gh"
    except subprocess.TimeoutExpired:
        return [], "gh 超时"
    except OSError as exc:
        return [], f"gh 起不来（{type(exc).__name__}）"
    if done.returncode != 0:
        return [], "gh 报错：" + (done.stderr.strip().splitlines() or ["没有说明"])[-1][:120]
    try:
        data = json.loads(done.stdout)
    except ValueError:
        return [], "gh 的输出读不出来"
    return (data, "") if isinstance(data, list) else ([], "gh 的输出不是列表")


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
