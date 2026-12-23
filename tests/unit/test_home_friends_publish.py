"""The friends' edition goes online only behind the login page, and only after a release (G283)."""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from alpha_research.research_pack.home import friends
from alpha_research.research_pack.home import friends_publish as fp
from alpha_research.research_pack.home import state
from core import paths

NOW = datetime(2026, 12, 23, 21, 30, tzinfo=timezone.utc)
HOST = "example.pages.dev"
WALL = (302, "https://team.cloudflareaccess.com/cdn-cgi/access/login/example")
CONFIG = {"project": "example", "host": HOST, "wrangler": "/x/wrangler", "node": "/x"}


def a_site(folder: Path, text: str = "one") -> Path:
    for name in (
        "index.html",
        "404.html",
        "robots.txt",
        "_headers",
        "card/IDEA-201.html",
        "reports/a.html",
        "assets/plotly.min.js",
    ):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")
    (folder / "made.json").write_text(json.dumps({"commit": "0" * 40, "made": text}))
    return folder


class Net:
    """The outside world: what each address answers, and what was uploaded in which order."""

    def __init__(self, answers=None):
        self.answers, self.uploads, self.asked = answers or {}, [], []

    def ask(self, url):
        self.asked.append(url)
        host = url.split("/")[2]
        got = self.answers.get(host, WALL)
        return got.pop(0) if isinstance(got, list) else got

    def upload(self, site, branch, commit):
        self.uploads.append((branch, sorted(p.name for p in site.iterdir())))
        name = f"{branch}-{len(self.uploads)}"
        return {"url": f"https://{name}.{HOST}", "deployment_id": name}


def go(tmp_path, net, state=None, upload=True):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    told = {} if state is None else state
    return fp.publish_round(
        a_site(tmp_path / "site"),
        CONFIG,
        told,
        net.upload if upload else None,
        "0" * 40,
        work,
        ask=net.ask,
        pause=lambda s: None,
    )


def test_an_empty_page_goes_to_a_trial_address_before_ours_goes_online(tmp_path):
    net, told = Net(), {}
    got = go(tmp_path, net, told)
    assert got.done == "uploaded" and [b for b, _ in net.uploads] == ["trial", "main"]
    assert net.uploads[0][1] == ["index.html"]
    assert told["upload"] == "main-2" and len(told["files"]) == 7
    assert f"https://main-2.{HOST}/card/IDEA-201" in net.asked
    assert f"https://trial.{HOST}/" in net.asked


def test_the_same_site_is_not_uploaded_twice(tmp_path):
    net, told = Net(), {}
    go(tmp_path, net, told)
    (tmp_path / "site" / "made.json").write_text("{}")
    again = go(tmp_path, net, told)
    assert again.done == "same as online" and len(net.uploads) == 2


def test_no_login_page_no_upload(tmp_path):
    net = Net({HOST: (200, "")})
    with pytest.raises(fp.Refused, match="login page does not stand"):
        go(tmp_path, net)
    assert net.uploads == []


@pytest.mark.parametrize(
    "answer", [(200, ""), (302, "https://elsewhere.example/login"), (0, ""), (404, "")]
)
def test_an_open_trial_address_stops_before_our_pages(tmp_path, answer):
    net = Net({f"trial-1.{HOST}": answer})
    with pytest.raises(fp.Refused, match="empty page stands open"):
        go(tmp_path, net)
    assert [b for b, _ in net.uploads] == ["trial"]


def test_an_open_address_after_the_upload_brings_the_empty_page_back(tmp_path):
    net, told = Net({f"main-2.{HOST}": (200, "")}), {}
    with pytest.raises(fp.Refused, match="removed by hand"):
        go(tmp_path, net, told)
    assert net.uploads[-1] == ("main", ["index.html"]) and told == {}


def test_a_new_address_is_asked_again_until_it_answers(tmp_path):
    net = Net({f"trial-1.{HOST}": [(0, ""), (522, ""), WALL]})
    assert go(tmp_path, net).done == "uploaded"


def test_half_a_site_is_refused(tmp_path):
    a_site(tmp_path / "site")
    (tmp_path / "site" / "_headers").unlink()
    with pytest.raises(fp.Refused, match="not a whole site"):
        fp.publish_round(tmp_path / "site", CONFIG, {}, None, "", tmp_path)


def test_only_the_two_values_are_read(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "OTHER=no\nexport CLOUDFLARE_API_TOKEN='made-up-token'\nCLOUDFLARE_ACCOUNT_ID=made-up-id\n"
    )
    assert fp.read_secrets(env) == {
        "CLOUDFLARE_API_TOKEN": "made-up-token",
        "CLOUDFLARE_ACCOUNT_ID": "made-up-id",
    }
    env.write_text("CLOUDFLARE_ACCOUNT_ID=made-up-id\n")
    with pytest.raises(fp.Refused, match="no CLOUDFLARE_API_TOKEN in the .env"):
        fp.read_secrets(env)


def tool(tmp_path, code, stderr="", says=True):
    seen = {}

    def runner(command, env, **rest):
        seen.update(command=command, env=env)
        if says:
            Path(env["WRANGLER_OUTPUT_FILE_PATH"]).write_text(
                '{"type":"wrangler-session"}\n'
                '{"type":"pages-deploy-detailed","url":"https://a.example.pages.dev","deployment_id":"a"}\n'
            )
        return subprocess.CompletedProcess(command, code, "", stderr)

    secrets = {
        "CLOUDFLARE_API_TOKEN": "made-up-token",
        "CLOUDFLARE_ACCOUNT_ID": "made-up-id",
    }
    return fp.uploader(CONFIG, secrets, tmp_path, runner), seen


def test_the_secrets_go_into_the_tools_environment_only(tmp_path, monkeypatch):
    monkeypatch.setenv("SOMETHING_ELSE", "x")
    upload, seen = tool(tmp_path, 0)
    assert upload(tmp_path, "main", "0" * 40)["deployment_id"] == "a"
    assert "made-up" not in " ".join(seen["command"])
    assert (
        seen["env"]["CLOUDFLARE_API_TOKEN"] == "made-up-token"
        and "SOMETHING_ELSE" not in seen["env"]
    )


def test_a_failed_upload_never_shows_a_secret(tmp_path):
    upload, _ = tool(tmp_path, 1, "bad token made-up-token for made-up-id", says=False)
    with pytest.raises(fp.Refused) as error:
        upload(tmp_path, "main", "0" * 40)
    assert "made-up" not in str(error.value) and "ended with 1" in str(error.value)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """A folder with the settings, an export that writes a made-up site, and a network that keeps count."""
    folder, net, said = tmp_path / "cloudflare", Net(), {"bad": [], "text": "one"}
    folder.mkdir()
    (folder / fp.CONFIG).write_text(json.dumps(CONFIG))
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / ".env").write_text(
        "CLOUDFLARE_API_TOKEN=made-up-token\nCLOUDFLARE_ACCOUNT_ID=made-up-id\n"
    )
    monkeypatch.setattr(paths, "shared_path", lambda *parts: shared.joinpath(*parts))

    def export(home, out, now):
        a_site(out, said["text"])
        return None, said["bad"]

    real = fp.publish_round
    monkeypatch.setattr(friends, "export", export)
    monkeypatch.setattr(state, "Home", lambda *a, **k: None)
    monkeypatch.setattr(fp, "uploader", lambda *a: net.upload)
    monkeypatch.setattr(
        fp, "publish_round", lambda *a: real(*a, ask=net.ask, pause=lambda s: None)
    )
    day = iter(range(1, 28))

    def run(dry=False, release=False):
        return fp.run(
            tmp_path, "HEAD", NOW.replace(day=next(day)), dry, release, folder
        )

    return run, folder, net, said


def told(folder):
    return json.loads((folder / fp.STATE).read_text())


def test_nothing_goes_online_before_the_release(desk):
    run, folder, net, _ = desk
    assert run() == 0 and net.uploads == []
    assert "not released yet" in (folder / fp.LOG).read_text() and "files" not in told(
        folder
    )
    assert run(release=True) == 0 and [b for b, _ in net.uploads] == ["trial", "main"]


def test_after_the_release_only_a_change_is_uploaded_and_a_dry_run_never(desk):
    run, folder, net, said = desk
    run(release=True)
    assert (
        run() == 0
        and len(net.uploads) == 2
        and "same as online" in told(folder)["last"]
    )
    said["text"] = "two"
    before = told(folder)
    assert run(dry=True) == 0 and len(net.uploads) == 2 and told(folder) == before
    assert run() == 0 and len(net.uploads) == 4
    assert [p.name for p in (folder / "sites").iterdir()] == [told(folder)["folder"]]


def test_a_leak_keeps_the_old_version_online(desk):
    run, folder, net, said = desk
    run(release=True)
    online = told(folder)["files"]
    said.update(bad=["index.html:1: e-mail: …"], text="two")
    assert run() == 1 and len(net.uploads) == 2
    assert (
        told(folder)["files"] == online
        and "REFUSED: the leak check found 1 place" in told(folder)["last"]
    )
    assert oct((folder / fp.STATE).stat().st_mode)[-3:] == "600"
