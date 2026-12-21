"""Daily consensus snapshot (DATA-5): parsing, append-only days, gaps that stay gaps, and the verifier, on made-up
answers, never the network."""

from __future__ import annotations

import copy
import json
import os
import plistlib
import shutil
import socket
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from alpha_research.quant_data import tracker
from alpha_research.quant_data import verify_earnings_estimates as ve
from alpha_research.quant_data import verify_kit
from alpha_research.quant_data.connectors import yahoo_estimates as ye
from alpha_research.quant_data.pipelines import ingest_earnings_estimates as ie
from alpha_research.quant_data.qconfig import QuantDataSettings

REPO = Path(__file__).resolve().parents[2]
TICKERS = ["AAA", "BBB", "CCC", "DDD", "EEE"]
ENDS = {
    "0q": "2026-12-31",
    "+1q": "2027-03-31",
    "0y": "2026-12-31",
    "+1y": "2027-12-31",
}


def _raw(**values):
    return {
        k: {} if v is None else {"raw": v, "fmt": str(v)} for k, v in values.items()
    }


def _trend(eps: float, revenue: float, currency: str = "USD") -> list[dict]:
    return [
        {
            "period": period,
            "endDate": end,
            "earningsEstimate": {
                **_raw(avg=eps, low=eps - 1, high=eps + 1),
                **_raw(yearAgoEps=eps / 2, numberOfAnalysts=20, growth=1.0),
                "earningsCurrency": currency,
            },
            "revenueEstimate": {
                **_raw(avg=revenue, low=revenue * 0.9, high=revenue * 1.1),
                **_raw(yearAgoRevenue=revenue / 2, numberOfAnalysts=21, growth=1.0),
                "revenueCurrency": currency,
            },
            "epsTrend": {
                "current": {"raw": eps},
                **{f"{n}daysAgo": {"raw": eps} for n in (7, 30, 60, 90)},
                "epsTrendCurrency": currency,
            },
            "epsRevisions": {
                **_raw(upLast7days=1, upLast30days=4),
                **_raw(downLast30days=2, downLast7Days=0),
                "downLast90days": {},
                "epsRevisionsCurrency": currency,
            },
        }
        for period, end in ENDS.items()
    ]


def answer(gaap: float = 5.0, norm: float = 6.0, revenue: float = 1e9) -> dict:
    return {
        "earningsTrend": {
            "trend": _trend(norm, revenue),
            "defaultMethodology": "nongaap",
        },
        "earningsTrendGaap": {"trend": _trend(gaap, revenue)},
        "earningsTrendNonGaap": {"trend": _trend(norm, revenue)},
    }


class Yahoo:
    """A made-up Yahoo: ``down`` maps a company to the number of failures before it answers."""

    def __init__(self, down=None, error=None):
        self.down, self.calls = dict(down or {}), []
        self.error = error or ConnectionError("no network")

    def __call__(self, ticker):
        self.calls.append(ticker)
        if self.down.get(ticker, 0) > 0:
            self.down[ticker] -= 1
            raise self.error
        return answer()


class Clock:
    def __init__(self, start):
        self.t = pd.Timestamp(start, tz="UTC")

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.t += pd.Timedelta(seconds=seconds)


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def run(settings, start="2026-12-21 00:00:05", yahoo=None, tickers=TICKERS):
    clock = Clock(start)
    return ie.snapshot(
        fetch=yahoo or Yahoo(),
        tickers=tickers,
        settings=settings,
        now=clock.now,
        sleep=clock.sleep,
    )


def clean(settings):
    return ie.roots(settings)[1]


class TestParse:
    AT = pd.Timestamp("2026-12-21 00:00:07", tz="UTC")

    def parse(self, modules):
        return ye.parse(
            "AAA", modules, as_of=pd.Timestamp("2026-12-21"), fetched_at=self.AT
        )

    def test_one_row_per_period_and_field_on_both_bases(self):
        out = self.parse(answer(gaap=5.0, norm=6.0))
        assert len(out) == ye.ROWS_PER_TICKER and not out.duplicated(ye.KEY).any()
        v = out[out["period"] == "+1y"].set_index("field")["value"]
        assert (v["eps_gaap_avg"], v["eps_norm_avg"], v["revenue_avg"]) == (5, 6, 1e9)
        assert (v["eps_norm_up_30d"], v["eps_norm_down_7d"]) == (4, 0)
        assert set(out["default_basis"]) == {"norm"}

    def test_period_end_and_currency(self):
        out = self.parse(answer()).set_index(["period", "field"])
        assert out.loc[("0q", "revenue_avg"), "period_end"] == pd.Timestamp(
            "2026-12-31"
        )
        assert out.loc[("0q", "revenue_avg"), "currency"] == "USD"
        assert pd.isna(out.loc[("0q", "revenue_analysts"), "currency"])

    def test_an_empty_field_keeps_its_row(self):
        m = answer()
        m["earningsTrendGaap"]["trend"][2]["earningsEstimate"]["avg"] = {}
        out = self.parse(m)
        assert len(out) == ye.ROWS_PER_TICKER
        assert list(out.loc[out["value"].isna(), "field"]) == ["eps_gaap_avg"]

    @pytest.mark.parametrize("what", ["period", "field", "basis"])
    def test_a_changed_format_is_an_error(self, what):
        m = answer()
        if what == "period":
            m["earningsTrendGaap"]["trend"].pop()
        elif what == "field":
            del m["earningsTrend"]["trend"][0]["revenueEstimate"]["avg"]
        else:
            m["earningsTrend"]["defaultMethodology"] = "other"
        with pytest.raises(ValueError):
            self.parse(m)


class TestSnapshot:
    def test_stores_one_day_and_records_it(self, settings):
        m = run(settings)
        day = ie.read_day(clean(settings), "2026-12-21")
        assert m.status == "success" and len(day) == 5 * ye.ROWS_PER_TICKER
        assert list(day.columns) == list(ye.COLUMNS)
        (event,) = tracker.read_events()
        assert (event["kind"], event["dataset"]) == ("ingest", ie.ESTIMATES_ID.slug())
        assert "720 rows" in event["summary"] or "rows 720" in event["summary"]

    def test_a_rerun_adds_nothing(self, settings):
        run(settings)
        files = sorted(clean(settings).rglob("*"))
        yahoo = Yahoo()
        assert run(settings, "2026-12-21 05:00", yahoo).status == "skipped"
        assert not yahoo.calls and sorted(clean(settings).rglob("*")) == files

    def test_a_short_outage_is_waited_out(self, settings):
        m = run(settings, yahoo=Yahoo(dict.fromkeys(TICKERS, 2)))
        assert m.status == "success" and not ie.read_gaps(clean(settings))

    def test_a_failed_company_is_a_gap(self, settings):
        m = run(settings, yahoo=Yahoo({"BBB": 99}))
        assert m.status == "partial"
        (gap,) = ie.read_gaps(clean(settings))
        assert (gap["as_of"], gap["ticker"]) == ("2026-12-21", "BBB")
        assert "GAP for BBB" in tracker.read_events()[-1]["summary"]

    def test_same_day_rerun_gets_only_the_missing_company(self, settings):
        run(settings, yahoo=Yahoo({"BBB": 99}))
        first = {p: p.read_bytes() for p in clean(settings).glob("date=*/*.parquet")}
        yahoo = Yahoo()
        assert run(settings, "2026-12-21 09:00", yahoo).status == "success"
        assert yahoo.calls == ["BBB"]
        assert all(p.read_bytes() == b for p, b in first.items())
        day = ie.read_day(clean(settings), "2026-12-21")
        assert not day.duplicated(ye.KEY).any() and day["ticker"].nunique() == 5
        assert not ie.read_gaps(clean(settings))

    def test_a_gap_is_never_filled_on_a_later_day(self, settings):
        run(settings, yahoo=Yahoo({"BBB": 99}))
        run(settings, "2026-12-22 00:00:05")
        assert "BBB" not in set(ie.read_day(clean(settings), "2026-12-21")["ticker"])
        assert [g["ticker"] for g in ie.read_gaps(clean(settings))] == ["BBB"]

    def test_missed_days_are_logged_once(self, settings):
        run(settings)
        m = run(settings, "2026-12-24 03:00")
        assert m.outputs["missed_days"] == ["2026-12-22", "2026-12-23"]
        run(settings, "2026-12-25 00:00:05")
        gaps = ie.read_gaps(clean(settings))
        assert [(g["as_of"], g["ticker"]) for g in gaps] == [
            ("2026-12-22", "*"),
            ("2026-12-23", "*"),
        ]
        assert ie.snapshot_days(clean(settings)) == [
            "2026-12-21",
            "2026-12-24",
            "2026-12-25",
        ]

    def test_stops_when_the_utc_day_ends(self, settings):
        # the retry after 30 s falls on the next day, whose answer must not be filed under this one
        m = run(settings, "2026-12-21 23:59:40", yahoo=Yahoo({"BBB": 1}))
        assert m.status == "partial" and "BBB" in m.outputs["failed"]
        day = ie.read_day(clean(settings), "2026-12-21")
        assert set(pd.to_datetime(day["fetched_at"]).dt.day) == {21}
        assert ie.snapshot_days(clean(settings)) == ["2026-12-21"]

    def test_an_unknown_symbol_is_not_retried(self, settings):
        yahoo = Yahoo({"BBB": 99}, ye.NoEstimates("404"))
        run(settings, yahoo=yahoo)
        assert yahoo.calls.count("BBB") == 1

    def test_total_failure_stores_no_rows(self, settings):
        m = run(settings, yahoo=Yahoo(dict.fromkeys(TICKERS, 99)))
        assert m.status == "failed" and not ie.snapshot_days(clean(settings))
        assert len(ie.read_gaps(clean(settings))) == 5

    def test_an_answer_that_does_not_parse_is_kept_raw(self, settings):
        def fetch(ticker):
            m = answer()
            if ticker == "BBB":
                m["earningsTrendGaap"]["trend"].pop()
            return m

        m = run(settings, yahoo=fetch)
        assert m.status == "partial"
        assert m.outputs["failed"]["BBB"].startswith("not parsed")
        assert ve.verify(settings=settings).get("rows_from_raw").status == "PASS"


class TestVerify:
    def edit(self, settings, change):
        """Store a day whose answer for BBB was changed, and verify it."""

        def fetch(ticker):
            m = answer()
            if ticker == "BBB":
                change(m)
            return m

        run(settings, yahoo=fetch)
        return ve.verify(settings=settings)

    def test_a_clean_first_day_only_lacks_a_previous_one(self, settings):
        run(settings)
        checks = ve.verify(settings=settings)
        assert [c.name for c in checks.items if c.status != "PASS"] == [
            "against_previous"
        ]
        assert checks.status == "WARN"

    def test_a_clean_second_day_passes(self, settings):
        run(settings)
        run(settings, "2026-12-22 00:00:05")
        checks = ve.verify(settings=settings)
        assert checks.status == "PASS" and checks.run_date == "2026-12-22"

    def test_tampered_raw_and_duplicate_rows_fail(self, settings):
        run(settings)
        raw, root = ie.roots(settings)
        (part,) = root.glob("date=*/*.parquet")
        (part.parent / "copy.parquet").write_bytes(part.read_bytes())
        next(raw.rglob("*.json.gz")).unlink()
        checks = ve.verify(settings=settings)
        assert checks.get("unique_keys").status == "FAIL"
        assert checks.get("raw_sha256").status == "FAIL"

    @pytest.mark.parametrize("down, status", [(["BBB"], "WARN"), (TICKERS[:3], "FAIL")])
    def test_missing_companies(self, settings, down, status):
        run(settings, yahoo=Yahoo(dict.fromkeys(down, 99)))
        check = ve.verify(settings=settings).get("companies")
        assert check.status == status and check.detail["missing"] == sorted(down)

    def test_no_analyst_behind_the_headline(self, settings):
        def change(m):
            block = m["earningsTrendNonGaap"]["trend"][2]["earningsEstimate"]
            block["numberOfAnalysts"] = {"raw": 0}

        check = self.edit(settings, change).get("headline_usable")
        assert check.status == "WARN"
        assert check.detail["not_usable"] == ["BBB 0y eps_norm"]

    def test_average_outside_low_and_high(self, settings):
        def change(m):
            m["earningsTrendGaap"]["trend"][0]["earningsEstimate"]["avg"] = {"raw": 99}

        checks = self.edit(settings, change)
        assert checks.get("low_avg_high").detail["outside"] == ["BBB 0q eps_gaap"]
        assert checks.get("avg_is_trend").status == "WARN"

    def test_impossible_values_fail(self, settings):
        def change(m):
            item = m["earningsTrend"]["trend"][0]["revenueEstimate"]
            item["avg"], item["numberOfAnalysts"] = {"raw": -1}, {"raw": 2.5}
            item["revenueCurrency"] = None

        checks = self.edit(settings, change)
        for name in ("ranges", "counts", "currency"):
            assert checks.get(name).status == "FAIL", name

    def test_a_quarter_yahoo_has_not_rolled(self, settings):
        def change(m):
            for module in m.values():
                for item, end in zip(module["trend"], ("2026-09-30", "2026-12-31")):
                    item["endDate"] = end

        check = self.edit(settings, change).get("current_quarter")
        assert check.status == "WARN" and check.detail["over_60_days"] == {"BBB": 82}

    def test_a_jump_and_a_basis_change_since_yesterday(self, settings):
        run(settings)
        new = answer(norm=9.0)
        new["earningsTrend"]["defaultMethodology"] = "gaap"
        fetch = lambda t: copy.deepcopy(new) if t == "BBB" else answer()  # noqa: E731
        run(settings, "2026-12-22 00:00:05", yahoo=fetch)
        check = ve.verify(settings=settings).get("against_previous")
        assert check.status == "WARN"
        assert check.detail["basis_changed"] == ["BBB"]
        assert check.detail["moved_over_25pct"] == ["BBB eps_norm_avg"]

    def test_a_rolled_label_is_not_a_jump(self, settings):
        # the same forecast moves from "+1q" to "0q": matched by period end, so nothing moved
        run(settings)

        def fetch(ticker):
            m = answer()
            for module in m.values():
                ends = ("2027-03-31", "2027-06-30", "2026-12-31", "2027-12-31")
                for item, end in zip(module["trend"], ends):
                    item["endDate"] = end
                for item in module["trend"][1:2]:
                    item["revenueEstimate"]["avg"] = {"raw": 1.05e9}
            return m

        run(settings, "2026-12-22 00:00:05", yahoo=fetch)
        assert ve.verify(settings=settings).get("against_previous").status == "PASS"

    @pytest.mark.parametrize("days, status", [(6, "PASS"), (8, "WARN")])
    def test_an_unfolded_spool_shows_in_the_report(
        self, settings, monkeypatch, days, status
    ):
        spool = settings.data_lake_root / tracker.SPOOL_DIR / "earnings_watch.jsonl"
        with monkeypatch.context() as m:
            m.setenv(tracker.SPOOL_ENV, str(spool))
            run(settings)
        at = pd.Timestamp(json.loads(spool.read_text())["ts"])
        now = at + pd.Timedelta(days=days)
        check = ve.verify(settings=settings, now=now).get("ledger_spool")
        assert (check.status, check.detail["not_folded"]) == (status, 1)
        tracker.fold([spool])
        check = ve.verify(settings=settings, now=now).get("ledger_spool")
        assert (check.status, check.detail["not_folded"]) == ("PASS", 0)

    def test_an_unreadable_spool_fails_without_a_local_path(self, settings):
        run(settings)
        spool = settings.data_lake_root / tracker.SPOOL_DIR / "earnings_watch.jsonl"
        spool.parent.mkdir()
        spool.write_text("{broken\n")
        check = ve.verify(settings=settings).get("ledger_spool")
        assert check.status == "FAIL"
        assert check.detail == "earnings_watch.jsonl, line 1: not a spooled event"

    def test_report_is_written_and_recorded(self, settings, tmp_path):
        run(settings)
        assert verify_kit.finish(ve.verify(settings=settings), out=tmp_path / "r") == 0
        report = json.loads((tmp_path / "r" / "report.json").read_text())
        assert report["dataset"] == ie.ESTIMATES_ID.slug()
        assert tracker.read_events()[-1]["kind"] == "verify"


class TestJob:
    def test_universe_file(self):
        tickers = ie.load_universe()
        assert len(tickers) == 26 and {"MSFT", "TSM", "SMCI"} <= set(tickers)

    def test_duplicate_company_is_refused(self, tmp_path):
        path = tmp_path / "u.yaml"
        path.write_text("companies:\n- {ticker: A}\n- {ticker: A}\n")
        with pytest.raises(ValueError):
            ie.load_universe(path)

    def test_plist_runs_the_runner_at_half_past_eight(self):
        label = "com.pa-investment.earnings-watch"
        path = REPO / "scripts" / "launchd" / f"{label}.plist.template"
        plist = plistlib.loads(path.read_bytes())
        assert plist["Label"] == label
        assert plist["StartCalendarInterval"] == {"Hour": 8, "Minute": 30}
        runner = plist["ProgramArguments"][1]
        assert (REPO / runner.replace("__REPO__/", "")).exists()


LABEL = "com.pa-investment.earnings-watch"
EVENTS_LABEL = "com.pa-investment.events-news"
HOME_LABEL = "com.pa-investment.research-home"
JOB_FILES = [
    "scripts/jobs_checkout.sh",
    "scripts/conda_env.sh",
    "scripts/run_earnings_watch.sh",
    "scripts/setup_earnings_watch.sh",
    f"scripts/launchd/{LABEL}.plist.template",
    "scripts/run_events_news.sh",
    "scripts/setup_events_news.sh",
    f"scripts/launchd/{EVENTS_LABEL}.plist.template",
    "scripts/run_research_home.sh",
    "scripts/setup_research_home.sh",
    f"scripts/launchd/{HOME_LABEL}.plist.template",
]


class Home:
    """A made-up home: an origin, a main checkout with a lake, and stand-ins for launchctl and conda."""

    def __init__(self, root: Path):
        self.root = root
        self.origin = root / "origin"
        self.main = root / "PA Investment" / "Invest_strategy"
        self.jobs = root / "PA Investment" / "Invest_strategy_jobs"
        self.plist = root / "Library" / "LaunchAgents" / f"{LABEL}.plist"
        self.calls = root / "calls.txt"
        self.extra_env = {}
        for name in JOB_FILES:
            (self.origin / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / name, self.origin / name)
        (self.origin / ".gitignore").write_text("data_lake/\nlogs/\n")
        self.git(self.origin, "init", "--quiet", "--initial-branch=main")
        self.commit(self.origin, "first")
        self.git(root, "clone", "--quiet", str(self.origin), str(self.main))
        (self.main / "data_lake").mkdir()
        self.stub(
            root / "bin" / "launchctl", 'echo "launchctl $*" >> "$HOME/calls.txt"'
        )
        self.stub(
            root / "miniforge3" / "bin" / "conda",
            'echo "$IBKR_SHARED_ROOT|$DATA_TRACKER_SPOOL|${*: -2}" >> "$HOME/calls.txt"',
        )

    def stub(self, path, body):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"#!/bin/bash\n{body}\n")
        path.chmod(0o755)

    def env(self):
        return {
            "HOME": str(self.root),
            # not the caller's PATH, which can hold the real conda
            "PATH": f"{self.root / 'bin'}:/usr/bin:/bin",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            **self.extra_env,
        }

    def git(self, where, *args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=where,
            env=self.env(),
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def commit(self, where, text):
        (where / "note.txt").write_text(text)
        self.git(where, "add", "-A")
        self.git(where, "commit", "--quiet", "-m", text)

    def bash(self, checkout, script, *args):
        return subprocess.run(
            ["bash", str(checkout / "scripts" / script), *args],
            env=self.env(),
            capture_output=True,
            text=True,
        )

    def setup(self, checkout, *args):
        return self.bash(checkout, "setup_earnings_watch.sh", *args)


@pytest.fixture
def home(tmp_path):
    return Home(tmp_path)


@pytest.fixture
def installed(home):
    assert home.setup(home.main).returncode == 1
    done = home.setup(home.jobs)
    assert done.returncode == 0, done.stderr
    return home


class TestJobsCheckout:
    def test_main_checkout_and_worktree_only_create_the_clone(self, home):
        worktree = home.root / "worktree"
        home.git(home.main, "worktree", "add", "--quiet", str(worktree))
        for checkout in (home.main, worktree):
            done = home.setup(checkout)
            assert done.returncode == 1 and "Not installed from here" in done.stderr
            assert (home.jobs / ".git").is_dir()  # a full clone, not a worktree
        assert not home.plist.exists() and not home.calls.exists()

    def test_install_from_the_jobs_checkout(self, installed):
        plist = plistlib.loads(installed.plist.read_bytes())
        runner = Path(plist["ProgramArguments"][1])
        assert runner == installed.jobs / "scripts" / "run_earnings_watch.sh"
        assert runner.exists() and Path(plist["StandardOutPath"]).parent.is_dir()
        assert f"launchctl load {installed.plist}" in installed.calls.read_text()

    @pytest.mark.parametrize("state", ["edited", "committed", "branch"])
    def test_a_checkout_someone_worked_in_is_refused(self, installed, state):
        installed.plist.unlink()
        if state == "edited":
            (installed.jobs / "note.txt").write_text("by hand")
        elif state == "committed":
            installed.commit(installed.jobs, "by hand")
        else:
            installed.git(installed.jobs, "switch", "--quiet", "-c", "work")
        head = installed.git(installed.jobs, "rev-parse", "HEAD")
        installed.commit(installed.origin, "second")
        for mode in ((), ("update",)):
            assert installed.setup(installed.jobs, *mode).returncode == 1
        assert not installed.plist.exists()
        assert installed.git(installed.jobs, "rev-parse", "HEAD") == head

    def test_update_fast_forwards_from_anywhere(self, installed):
        installed.commit(installed.origin, "second")
        done = installed.setup(installed.main, "update")
        assert done.returncode == 0, done.stderr
        assert "schedule changed" not in done.stdout
        assert (installed.jobs / "note.txt").read_text() == "second"
        assert (installed.main / "note.txt").read_text() == "first"

    def test_update_says_when_the_schedule_changed(self, installed):
        name = f"scripts/launchd/{LABEL}.plist.template"
        path = installed.origin / name
        path.write_text(path.read_text().replace(">30<", ">45<"))
        installed.commit(installed.origin, "second")
        assert "schedule changed" in installed.setup(installed.jobs, "update").stdout

    def test_remove_keeps_the_checkout(self, installed):
        assert installed.setup(installed.main, "remove").returncode == 0
        assert not installed.plist.exists() and installed.jobs.exists()

    def test_the_run_uses_the_shared_lake_and_the_spool(self, installed):
        installed.calls.unlink()
        done = installed.bash(installed.jobs, "run_earnings_watch.sh")
        assert done.returncode == 0, done.stderr
        commit = installed.git(installed.jobs, "rev-parse", "--short=12", "HEAD")
        assert f"commit {commit}" in done.stdout
        lake = installed.main / "data_lake"
        first, second = installed.calls.read_text().splitlines()
        where = f"{installed.main}|{lake}/{tracker.SPOOL_DIR}/earnings_watch.jsonl|"
        assert first == where + (
            "-m alpha_research.quant_data.pipelines.ingest_earnings_estimates"
        )
        assert second == where + (
            "alpha_research.quant_data.verify_earnings_estimates --to-lake"
        )

    def test_a_run_elsewhere_keeps_the_ledger(self, installed):
        installed.calls.unlink()
        installed.bash(installed.main, "run_earnings_watch.sh")
        assert installed.calls.read_text().startswith("||")

    def test_no_second_lake(self, installed):
        (installed.main / "data_lake").rmdir()
        done = installed.bash(installed.jobs, "run_earnings_watch.sh")
        assert done.returncode == 1 and "no data lake" in done.stderr


class TestEventsNewsJob:
    """G221: the events + news job runs from the same jobs checkout, with the same installer pieces."""

    def events(self, home, checkout, *args):
        return home.bash(checkout, "setup_events_news.sh", *args)

    def test_installs_from_the_jobs_checkout_only(self, home):
        done = self.events(home, home.main)
        assert done.returncode == 1 and "Not installed from here" in done.stderr
        assert "setup_events_news.sh" in done.stderr
        done = self.events(home, home.jobs)
        assert done.returncode == 0, done.stderr
        plist_path = home.root / "Library" / "LaunchAgents" / f"{EVENTS_LABEL}.plist"
        plist = plistlib.loads(plist_path.read_bytes())
        assert plist["StartCalendarInterval"] == {"Hour": 8, "Minute": 15}
        runner = Path(plist["ProgramArguments"][1])
        assert runner == home.jobs / "scripts" / "run_events_news.sh"
        assert runner.exists() and Path(plist["StandardOutPath"]).parent.is_dir()
        assert f"launchctl load {plist_path}" in home.calls.read_text()

    def test_update_and_remove_work_from_anywhere(self, home):
        assert self.events(home, home.main).returncode == 1
        assert self.events(home, home.jobs).returncode == 0
        home.commit(home.origin, "second")
        done = self.events(home, home.main, "update")
        assert done.returncode == 0, done.stderr
        assert (home.jobs / "note.txt").read_text() == "second"
        assert self.events(home, home.main, "remove").returncode == 0
        assert not (
            home.root / "Library" / "LaunchAgents" / f"{EVENTS_LABEL}.plist"
        ).exists()
        assert home.jobs.exists()

    def test_the_run_uses_the_shared_lake_and_its_own_spool(self, home):
        assert self.events(home, home.main).returncode == 1  # creates the clone
        done = home.bash(home.jobs, "run_events_news.sh")
        assert done.returncode == 0, done.stderr
        commit = home.git(home.jobs, "rev-parse", "--short=12", "HEAD")
        assert f"commit {commit}" in done.stdout and "== exit 0" in done.stdout
        where = f"{home.main}|{home.main / 'data_lake'}/{tracker.SPOOL_DIR}/events_news.jsonl|"
        first, second = home.calls.read_text().splitlines()
        assert first == where + "-m alpha_research.quant_data.pipelines.ingest_events"
        assert second == where + "--catch-up 7"

    def test_a_run_elsewhere_keeps_the_ledger(self, home):
        done = home.bash(home.main, "run_events_news.sh")
        assert done.returncode == 0, done.stderr
        assert all(
            line.startswith("||") for line in home.calls.read_text().splitlines()
        )


class TestResearchHomeAgent:
    """G223: the home page server is an always-on agent of the same jobs checkout."""

    @pytest.fixture
    def agent(self, home):
        # a free port, so that the checks never meet the real server on 8765
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            home.port = probe.getsockname()[1]
        home.extra_env["RESEARCH_HOME_PORT"] = str(home.port)
        home.plist_home = home.root / "Library" / "LaunchAgents" / f"{HOME_LABEL}.plist"
        return home

    def run_setup(self, home, checkout, *args):
        return home.bash(checkout, "setup_research_home.sh", *args)

    def test_plist_is_always_on(self):
        path = REPO / "scripts" / "launchd" / f"{HOME_LABEL}.plist.template"
        plist = plistlib.loads(path.read_bytes())
        assert plist["Label"] == HOME_LABEL
        assert plist["RunAtLoad"] is True and plist["KeepAlive"] is True
        assert plist["ThrottleInterval"] == 30
        assert "StartCalendarInterval" not in plist
        runner = plist["ProgramArguments"][1]
        assert (REPO / runner.replace("__REPO__/", "")).exists()

    def test_installs_from_the_jobs_checkout_only(self, agent):
        done = self.run_setup(agent, agent.main)
        assert done.returncode == 1 and "Not installed from here" in done.stderr
        assert "setup_research_home.sh" in done.stderr
        done = self.run_setup(agent, agent.jobs)
        assert done.returncode == 0, done.stderr
        assert f"http://localhost:{agent.port}/" in done.stdout
        plist = plistlib.loads(agent.plist_home.read_bytes())
        runner = Path(plist["ProgramArguments"][1])
        assert runner == agent.jobs / "scripts" / "run_research_home.sh"
        assert Path(plist["StandardOutPath"]).parent.is_dir()
        assert f"launchctl load {agent.plist_home}" in agent.calls.read_text()

    def test_a_taken_port_stops_the_install(self, agent):
        with socket.socket() as server:
            server.bind(("127.0.0.1", agent.port))
            server.listen()
            assert (
                self.run_setup(agent, agent.main).returncode == 1
            )  # creates the clone
            done = self.run_setup(agent, agent.jobs)
        assert done.returncode == 1 and "already in use" in done.stderr
        assert not agent.plist_home.exists()
        assert "launchctl load" not in (
            agent.calls.read_text() if agent.calls.exists() else ""
        )

    def test_update_says_to_restart_and_remove_keeps_the_checkout(self, agent):
        assert self.run_setup(agent, agent.main).returncode == 1
        assert self.run_setup(agent, agent.jobs).returncode == 0
        agent.commit(agent.origin, "second")
        done = self.run_setup(agent, agent.main, "update")
        assert done.returncode == 0, done.stderr
        assert "kickstart -k" in done.stdout and HOME_LABEL in done.stdout
        assert (agent.jobs / "note.txt").read_text() == "second"
        assert self.run_setup(agent, agent.main, "remove").returncode == 0
        assert not agent.plist_home.exists() and agent.jobs.exists()

    def test_the_run_serves_with_the_shared_data_and_replaces_itself(self, agent):
        assert self.run_setup(agent, agent.main).returncode == 1
        done = agent.bash(agent.jobs, "run_research_home.sh")
        assert done.returncode == 0, done.stderr
        spool = f"{agent.main / 'data_lake'}/{tracker.SPOOL_DIR}/research_home.jsonl"
        assert agent.calls.read_text().splitlines() == [
            f"{agent.main}|{spool}|--port {agent.port}"
        ]

    def test_a_run_elsewhere_has_no_shared_data(self, agent):
        done = agent.bash(agent.main, "run_research_home.sh")
        assert done.returncode == 0, done.stderr
        assert agent.calls.read_text().startswith("||")
