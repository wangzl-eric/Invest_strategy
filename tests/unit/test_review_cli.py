"""Tests for the one-call review CLI (alpha_research.review.__main__)."""
import json

import pytest

import alpha_research.review.__main__ as review_cli
from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT


def _stub_result():
    return {
        "run_id": "abcd1234",
        "verdict": "PASS",
        "qc_status": "pass",
        "metrics": {"sharpe_ratio": 1.234},
        "timings": {"total_s": 1.5},
        "artifacts": {"run_dir": "/tmp/runs/abcd1234"},
    }


@pytest.fixture
def captured_run_review(monkeypatch):
    """Replace run_review with a stub recording the kwargs it was called with."""
    calls = {}

    def _stub(manifest, **kwargs):
        calls["manifest"] = manifest
        calls.update(kwargs)
        return _stub_result()

    monkeypatch.setattr(review_cli, "run_review", _stub)
    monkeypatch.setattr(review_cli, "_require_thesis", lambda path: None)
    return calls


def test_review_refuses_a_manifest_without_a_thesis(tmp_path):
    """DX16: a review (a trial) needs the strategy's thesis first."""
    from alpha_research.backtests.strategies.manifest import load_manifest

    src = "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
    m = load_manifest(src)
    review_cli._require_thesis(src)  # the committed manifest states one
    bare = tmp_path / "manifest.yaml"
    bare.write_text(m.model_copy(update={"thesis": None}).to_yaml())
    with pytest.raises(SystemExit, match="DX16"):
        review_cli._require_thesis(str(bare))


@pytest.mark.unit
class TestReviewCLI:
    def test_run_defaults(self, captured_run_review, capsys):
        rc = review_cli.main(["run", "path/to/manifest.yaml"])
        assert rc == 0
        assert captured_run_review["manifest"] == "path/to/manifest.yaml"
        # Defaults: force off, tearsheet/register on
        assert captured_run_review["force"] is False
        assert captured_run_review["tearsheet"] is True
        assert captured_run_review["register"] is True
        assert (
            captured_run_review["output_dir"] == DEFAULT_RUN_ROOT
        )  # shared main-checkout root

        printed = json.loads(capsys.readouterr().out)
        assert printed["run_id"] == "abcd1234"
        assert printed["verdict"] == "PASS"
        assert printed["qc_status"] == "pass"
        assert printed["sharpe_ratio"] == 1.234
        assert printed["artifacts"] == {"run_dir": "/tmp/runs/abcd1234"}

    def test_sweep_and_workers_passthrough(self, captured_run_review, capsys):
        assert review_cli.main(["run", "m.yaml", "--sweep", "--workers", "3"]) == 0
        assert captured_run_review["sweep"] is True
        assert captured_run_review["workers"] == 3
        assert json.loads(capsys.readouterr().out)["seconds"] == 1.5

    def test_flags_passthrough(self, captured_run_review, capsys):
        rc = review_cli.main(
            [
                "run",
                "m.yaml",
                "--force",
                "--no-tearsheet",
                "--no-register",
                "--output-dir",
                "/custom/out",
            ]
        )
        assert rc == 0
        assert captured_run_review["force"] is True
        assert captured_run_review["tearsheet"] is False
        assert captured_run_review["register"] is False
        assert captured_run_review["output_dir"] == "/custom/out"
        capsys.readouterr()  # drain

    def test_missing_subcommand_errors(self, captured_run_review):
        with pytest.raises(SystemExit):
            review_cli.main([])

    def test_unknown_subcommand_errors(self, captured_run_review):
        with pytest.raises(SystemExit):
            review_cli.main(["frobnicate"])
