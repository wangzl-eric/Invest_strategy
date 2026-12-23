"""Put the friends' edition of the research home page online, or refuse (G283, owner decision DX192, 2026-12-23).

``python -m alpha_research.research_pack home publish`` does one round:

1. export the site from ``origin/main`` into a fresh folder and run its leak check (``friends.export``);
2. compare it with what is online; nothing new, nothing to do;
3. look at the site from outside, without a login: every address must send the visitor to the login page;
4. on a round that uploads: first a page with nothing on it to a trial address, and the same look at that address, so
   that no page of ours is ever the first thing behind an untested door;
5. upload, then the same look at the main address and at the upload's own address;
6. one line in the log, and what is online in the state file.

Any refusal keeps the old version online, writes why, and ends with exit code 1. Nothing is uploaded before somebody has
released the edition once (``--release``, after the owner's word). The project, the address, the folder of the upload tool
and the release mark are kept outside this public repo, in ``~/.claude/research-lead/cloudflare/``; the token and the account id
come from the ``.env`` of the main checkout, go to the upload tool's environment only and are never printed or logged.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import ssl
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import quote, urlsplit

FOLDER = Path.home() / ".claude" / "research-lead" / "cloudflare"
CONFIG = "friends.json"  # project, host, wrangler, node
STATE = "friends_state.json"
LOG = "friends_publish.log"
SECRETS = ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")
LOGIN = ".cloudflareaccess.com"  # every visitor without a login is sent to a host under this name
PRODUCTION = "main"
TRIAL = "trial"  # the branch name of the empty page's upload: its address is not the main one
EMPTY = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>空页</title><p>空页</p></html>\n'
# seconds between looks at an address that does not answer yet
WAITS = (0, 3, 5, 8, 12, 15, 20)
_STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d{6}")  # the name of a folder this script makes
# changes with every export and says nothing to a reader
NOT_TOLD = frozenset({"made.json"})

Look = Callable[[str], Tuple[int, str]]
Upload = Callable[[Path, str, str], dict]


class Refused(Exception):
    """Why nothing was uploaded, or what was taken back."""


@dataclass
class Round:
    """What one round did, for the log line and the caller."""

    done: str = ""  # 'uploaded', 'same as online', 'would upload', 'not released yet'
    files: int = 0
    changed: List[str] = field(default_factory=list)
    address: str = ""


def read_secrets(env_file: Path) -> Dict[str, str]:
    """The two values the upload tool needs, and nothing else of the file."""
    found: Dict[str, str] = {}
    for line in Path(env_file).read_text(encoding="utf-8").splitlines():
        name, eq, value = line.strip().removeprefix("export ").partition("=")
        if eq and name.strip() in SECRETS:
            found[name.strip()] = value.strip().strip("'\"")
    missing = [n for n in SECRETS if not found.get(n)]
    if missing:
        raise Refused(f"no {' and no '.join(missing)} in the .env of the main checkout")
    return found


def digests(site: Path) -> Dict[str, str]:
    """File by file what the site holds. ``made.json`` is left out: it changes with every export."""
    return {
        p.relative_to(site).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(site).rglob("*"))
        if p.is_file() and p.relative_to(site).as_posix() not in NOT_TOLD
    }


def differs(new: Dict[str, str], online: Dict[str, str]) -> List[str]:
    return sorted(k for k in new.keys() | online.keys() if new.get(k) != online.get(k))


def look(url: str) -> Tuple[int, str]:
    """One request without a login and without following: the status and where it points. Status 0: no answer."""
    parts = urlsplit(url)
    link = http.client.HTTPSConnection(
        parts.netloc, timeout=15, context=ssl.create_default_context()
    )
    try:
        link.request("GET", parts.path or "/", headers={"User-Agent": "Mozilla/5.0"})
        answer = link.getresponse()
        return answer.status, answer.getheader("Location") or ""
    except (OSError, http.client.HTTPException):
        return 0, ""
    finally:
        link.close()


def behind_login(answer: Tuple[int, str]) -> bool:
    status, where = answer
    host = urlsplit(where).hostname or ""
    return status in (302, 303, 307) and host.endswith(LOGIN)


def open_doors(
    host: str, paths: Sequence[str], ask: Look, pause: Callable[[float], None]
) -> List[str]:
    """The addresses of ``host`` that do not send a stranger to the login page. An address that does not answer yet
    (a new upload needs some seconds) is asked again; one that hands out a page is reported at once.
    """
    bad = []
    for path in paths:
        url = f"https://{host}/{quote(path)}"
        answer = (0, "")
        for wait in WAITS:
            if wait:
                pause(wait)
            answer = ask(url)
            if behind_login(answer) or 200 <= answer[0] < 300 or answer[0] == 304:
                break
        if not behind_login(answer):
            bad.append(f"{url} answered {answer[0] or 'nothing'}")
    return bad


def samples(files: Sequence[str]) -> List[str]:
    """The first page, one of each kind and one without an extension, as a visitor would ask for them."""
    picks = ["", "made.json"]
    for start in ("card/", "reports/", "assets/"):
        picks += [f for f in files if f.startswith(start)][:1]
    picks += [
        p.removesuffix(".html") for p in picks if p.startswith("card/")
    ]  # Pages answers both
    return picks


def uploader(
    config: dict, secrets: Dict[str, str], work: Path, runner=subprocess.run
) -> Upload:
    """The upload tool with a small environment of its own. Returns what it says about the new upload."""
    node = str(Path(config["node"]).expanduser())
    tool = str(Path(config["wrangler"]).expanduser())

    def tell(text: str) -> str:
        for value in secrets.values():
            text = text.replace(value, "…")
        return text

    def upload(site: Path, branch: str, commit: str) -> dict:
        told = work / f"upload_{branch}.ndjson"
        told.unlink(missing_ok=True)
        env = {
            "PATH": f"{node}:/usr/bin:/bin",
            "HOME": str(Path.home()),
            "CI": "1",
            "WRANGLER_SEND_METRICS": "false",
            "WRANGLER_OUTPUT_FILE_PATH": str(told),
            **secrets,
        }
        got = runner(
            [
                tool,
                "pages",
                "deploy",
                str(site),
                "--project-name",
                config["project"],
                "--branch",
                branch,
                "--commit-hash",
                commit,
                "--commit-message",
                "friends edition",
                "--commit-dirty=true",
            ],
            env=env,
            cwd=str(work),
            capture_output=True,
            text=True,
            timeout=900,
        )
        if got.returncode:
            last = tell((got.stderr or got.stdout or "").strip())[-400:]
            raise Refused(f"the upload tool ended with {got.returncode}: {last}")
        for line in told.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            if entry.get("type") == "pages-deploy-detailed":
                return entry
        raise Refused("the upload tool did not say where the upload is")

    return upload


def publish_round(
    site: Path,
    config: dict,
    state: dict,
    upload: Optional[Upload],
    commit: str,
    work: Path,
    ask: Look = look,
    pause: Callable[[float], None] = time.sleep,
) -> Round:
    """Steps 2 to 5 for an exported and checked folder. ``upload`` None: say what would happen, upload nothing."""
    now = digests(site)
    if not {"index.html", "404.html", "robots.txt", "_headers"} <= now.keys():
        raise Refused("the exported folder is not a whole site")
    out = Round(files=len(now), changed=differs(now, state.get("files") or {}))
    if not out.changed:
        out.done = "same as online"
        return out
    host = config["host"]
    paths = samples(sorted(now))
    bad = open_doors(host, paths[:2], ask, pause)
    if bad:
        raise Refused(
            "the login page does not stand in front of the site: " + "; ".join(bad)
        )
    if upload is None:
        out.done = "would upload"
        return out

    empty = work / "empty"
    empty.mkdir(exist_ok=True)
    (empty / "index.html").write_text(EMPTY, encoding="utf-8")
    trial = urlsplit(upload(empty, TRIAL, commit)["url"]).hostname or ""
    bad = open_doors(trial, [""], ask, pause) + open_doors(
        f"{TRIAL}.{host}", [""], ask, pause
    )
    if bad:
        raise Refused(
            "a trial upload with an empty page stands open: " + "; ".join(bad)
        )

    told = upload(site, PRODUCTION, commit)
    out.address = urlsplit(told["url"]).hostname or ""
    bad = open_doors(host, paths, ask, pause) + open_doors(
        out.address, paths, ask, pause
    )
    if bad:
        upload(empty, PRODUCTION, commit)  # the main address shows an empty page again
        raise Refused(
            f"an address stood open after the upload {told.get('deployment_id', '')}; the main address shows the empty page "
            f"again, the upload itself must be removed by hand: {'; '.join(bad)}"
        )
    state.update(files=now, commit=commit, upload=told.get("deployment_id", ""))
    out.done = "uploaded"
    return out


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _write(path: Path, value: dict) -> None:
    fresh = path.with_name(path.name + ".new")
    fresh.write_text(
        json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    os.chmod(fresh, 0o600)
    fresh.replace(path)


def run(
    root: Path,
    ref: str,
    now: datetime,
    dry: bool,
    release: bool,
    folder: Path = FOLDER,
) -> int:
    """One round from the command line. Exit 0: online or nothing to do; 1: refused, the old version stays."""
    from alpha_research.research_pack.home import friends
    from alpha_research.research_pack.home import state as home_state
    from core.paths import shared_path

    config = _read(folder / CONFIG)
    lacking = [k for k in ("project", "host", "wrangler", "node") if not config.get(k)]
    if lacking:
        print(f"no {', '.join(lacking)} in {folder / CONFIG}: nothing to do")
        return 1
    told = _read(folder / STATE)
    if release:
        told["released"] = now.isoformat(timespec="seconds")
    stamp = f"{now:%Y-%m-%dT%H%M%S}"
    work = folder / "sites" / stamp
    site = work / "site"
    work.mkdir(parents=True)
    home = home_state.Home(
        root, shared_path("ibkr_analytics.db"), ref=ref, data=shared_path("data")
    )
    result, why, commit = Round(), "", ""
    try:
        _, bad = friends.export(home, site, now)
        commit = json.loads((site / "made.json").read_text(encoding="utf-8"))["commit"]
        if bad:
            raise Refused(f"the leak check found {len(bad)} place(s); first: {bad[0]}")
        live = bool(told.get("released")) and not dry
        upload = (
            uploader(config, read_secrets(shared_path(".env")), work) if live else None
        )
        result = publish_round(site, config, told, upload, commit, work)
        if not told.get("released") and result.done == "would upload":
            result.done = "not released yet"
    except (
        Refused,
        ValueError,
        OSError,
        KeyError,
        subprocess.TimeoutExpired,
    ) as error:
        why = re.sub(r"\s+", " ", str(error)) or type(error).__name__
    line = (
        f"{now:%Y-%m-%d %H:%M} | {commit[:8] or 'no commit'} | {'REFUSED: ' + why if why else result.done}"
        f" | {result.files} files, {len(result.changed)} changed"
    )
    with open(folder / LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line)
    if result.done == "uploaded":
        told["folder"] = stamp
    if not dry:
        told["last"] = line
        _write(folder / STATE, told)
    _tidy(folder / "sites", keep={stamp, told.get("folder", "")})
    return 1 if why else 0


def _tidy(sites: Path, keep: Set[str]) -> None:
    """The folder that is online and the newest one stay; the others are this script's own copies."""
    for old in sorted(sites.iterdir()):
        if old.is_dir() and old.name not in keep and _STAMP.fullmatch(old.name):
            shutil.rmtree(old)
