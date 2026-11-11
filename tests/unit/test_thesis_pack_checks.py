"""Research packs keep up with the thesis (DX16 follow-up, 2026-11-08).

Every pack build runs the thesis fail test before writing the report, and
``research_pack check`` fails a pack whose report or fail test was built from an older
thesis, or whose fail test is missing. The thesis is outside the spec hash, so these are
the only checks that notice it changing.
"""

import json

import nbformat
import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.research_pack.build import build
from alpha_research.research_pack.check import check_screen, thesis_problems
from alpha_research.research_pack.precommit import PACK_FILE, pack_notebooks
from alpha_research.research_pack.stages import StageStore
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from alpha_research.signals.store import SIGNAL_RUNS_ENV, run_dir
from alpha_research.signals.thesis import Thesis, thesis_digest
from tests.unit.signal_fixtures import TICKERS, cleared, market

pytestmark = pytest.mark.unit

CLOCK = "2013-12-31"
THESIS = {
    "rationale": "Investors who must rebalance on a calendar trade without regard to price, "
    "so the planted signal is paid for absorbing their flow.",
    "earns": {
        "source": "risk_premium",
        "detail": "A liquidity premium paid by calendar rebalancers to whoever takes the "
        "other side of their trades.",
    },
    "fails_when": [
        {
            "when": "Volatility is high and liquidity providers step back",
            "proxy": "high_vol",
        },
        {
            "when": "Rebalancers change their calendar",
            "unmeasured": "no flow data for it",
        },
    ],
}


def _manifest(**over):
    return SignalManifest.model_validate(
        {
            "signal_id": "planted",
            "family": "test_family",
            "scope": "cross_sectional",
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            "description": "A planted signal for tests.",
            "thesis": THESIS,
            **over,
        }
    )


def _regime_loader():
    idx = pd.bdate_range("2005-01-03", "2014-12-31")
    n = len(idx)
    rng = np.random.default_rng(1)
    tr = pd.DataFrame(
        {
            "SPY": 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))),
            "IEF": 100 * np.exp(np.cumsum(rng.normal(0, 0.004, n))),
        },
        index=idx,
    )
    fred = pd.DataFrame(
        {"VIXCLS": np.where(np.arange(n) % 150 < 30, 32.0, 14.0)}, index=idx
    )

    def loader(etf_ids, fred_ids, clock, start):
        return {"tr_index": tr.loc[:clock]}, fred.loc[:clock, list(fred_ids)]

    return loader


@pytest.fixture
def pack(tmp_path, monkeypatch, test_db):
    """A recorded screen of a spec with a thesis, its pack built once."""
    monkeypatch.setenv(SIGNAL_RUNS_ENV, str(tmp_path / "runs"))
    ledger = SignalLedger(session=test_db)
    m = _manifest()
    spec_dir = tmp_path / "signals" / "planted"
    spec_dir.mkdir(parents=True)
    spec = spec_dir / "signal.yaml"
    spec.write_text(m.to_yaml())
    screen(m, clock=CLOCK, ledger=ledger, bundle=market(), precheck=cleared(m))
    loader = _regime_loader()

    def rebuild():
        out = build(spec, execute=False, regime_loader=loader)
        # stand in for the executed replay (nbk.execute runs a kernel)
        store = StageStore(run_dir(m))
        executed = nbformat.read(spec_dir / "notebook.ipynb", as_version=4)
        executed.metadata["research_pack"]["replay_verified"] = True
        nbformat.write(executed, store.run_dir / "notebook.executed.ipynb")
        return out

    rebuild()
    return {"spec": spec, "dir": spec_dir, "ledger": ledger, "rebuild": rebuild}


def _sharpen(spec):
    raw = yaml.safe_load(spec.read_text())
    raw["thesis"]["rationale"] += " The flow peaks at quarter ends."
    spec.write_text(yaml.safe_dump(raw, sort_keys=False))


def test_digest_follows_the_thesis_text():
    a = Thesis.model_validate(THESIS)
    b = Thesis.model_validate({**THESIS, "rationale": THESIS["rationale"] + " More."})
    assert thesis_digest(a) == thesis_digest(Thesis.model_validate(THESIS))
    assert thesis_digest(a) != thesis_digest(b) and len(thesis_digest(a)) == 12
    assert thesis_digest(None) is None


def test_build_runs_the_fail_test_and_the_report_links_it(pack):
    d = pack["dir"]
    assert (d / "failtest.md").exists() and (d / "failtest.json").exists()
    want = thesis_digest(Thesis.model_validate(THESIS))
    rec = json.loads((d / "failtest.json").read_text())
    assert rec["thesis"] == want
    assert [r["proxy"] for r in rec["rows"]] == ["high_vol", None]
    report = (d / "report.md").read_text()
    assert f"<!-- thesis: {want} -->" in report and "(failtest.md)" in report
    assert f"<!-- thesis: {want} -->" in (d / "failtest.md").read_text()
    ok = check_screen(pack["spec"], ledger=pack["ledger"])
    assert ok["ok"], ok["problems"]


def test_check_fails_a_pack_built_from_an_older_thesis_until_rebuilt(pack):
    spec = pack["spec"]
    _sharpen(spec)  # outside the spec hash: same run, same fingerprint
    stale = check_screen(spec, ledger=pack["ledger"])
    assert not stale["ok"]
    assert any(p.startswith("report.md thesis") for p in stale["problems"])
    assert any(p.startswith("failtest.json thesis") for p in stale["problems"])
    assert not any("spec hash" in p for p in stale["problems"])
    pack["rebuild"]()
    again = check_screen(spec, ledger=pack["ledger"])
    assert again["ok"], again["problems"]


def test_check_fails_a_pack_without_its_fail_test(pack):
    (pack["dir"] / "failtest.json").unlink()
    out = check_screen(pack["spec"], ledger=pack["ledger"])
    assert not out["ok"] and any("fail test missing" in p for p in out["problems"])


def test_thesis_problems_compares_run_and_link(tmp_path):
    t = Thesis.model_validate(THESIS)
    want = thesis_digest(t)
    (tmp_path / "report.md").write_text(f"<!-- thesis: {want} -->\nno link here\n")
    (tmp_path / "failtest.md").write_text("x")
    (tmp_path / "failtest.json").write_text(
        json.dumps({"fingerprint": "other", "thesis": want})
    )
    problems = thesis_problems(tmp_path, t, "fp")
    assert any("does not link failtest.md" in p for p in problems)
    assert any(p.startswith("failtest.json fingerprint other") for p in problems)
    assert thesis_problems(tmp_path, None, "fp") == []  # left to check_strategy_thesis


def test_precommit_checks_the_pack_of_a_staged_spec(tmp_path):
    for name in ("signal.yaml", "condition.yaml", "failtest.md", "failtest.json"):
        assert PACK_FILE.search(f"alpha_research/research/x/{name}")
    assert PACK_FILE.search("alpha_research/research/pool/s/manifest.yaml")
    spec_dir = tmp_path / "signals" / "a"
    spec_dir.mkdir(parents=True)
    (spec_dir / "signal.yaml").write_text("")
    assert pack_notebooks(spec_dir / "signal.yaml") == []  # pre-registered, not run
    (spec_dir / "notebook.ipynb").write_text("{}")
    assert pack_notebooks(spec_dir / "signal.yaml") == [spec_dir / "notebook.ipynb"]
    pool = tmp_path / "pool" / "s"
    for run in ("r2", "r1"):
        (pool / "runs" / run).mkdir(parents=True)
        (pool / "runs" / run / "notebook.ipynb").write_text("{}")
    (pool / "manifest.yaml").write_text("")
    assert pack_notebooks(pool / "manifest.yaml") == [
        pool / "runs" / "r1" / "notebook.ipynb",
        pool / "runs" / "r2" / "notebook.ipynb",
    ]
