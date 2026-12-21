"""G217: the CI shards cover every unit test file exactly once, and the combined coverage keeps pytest.ini's rules."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "ci_test_shards", ROOT / "scripts" / "ci_test_shards.py"
)
shards_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shards_mod)


@pytest.mark.parametrize("of", [1, 2, 3, 4, 7])
def test_every_file_is_in_exactly_one_shard(of):
    files = shards_mod.test_files()
    split = shards_mod.shards(of)
    taken = [f for shard in split for f in shard]
    assert len(split) == of
    assert sorted(taken) == files
    assert len(taken) == len(set(taken))
    assert Path(__file__).name in taken


def test_the_split_is_the_same_every_time():
    assert shards_mod.shards(3) == shards_mod.shards(3)


def test_a_file_without_a_timing_still_gets_a_shard(tmp_path, monkeypatch):
    table = tmp_path / "durations.json"
    table.write_text(json.dumps({"test_ci_test_shards.py": 1.0}))
    monkeypatch.setattr(shards_mod, "DURATIONS", table)
    taken = [f for shard in shards_mod.shards(3) for f in shard]
    assert sorted(taken) == shards_mod.test_files()


def test_the_combined_coverage_uses_pytest_ini_sources_and_threshold():
    addopts = (ROOT / "pytest.ini").read_text()
    cfg = shards_mod.coverage_settings()
    assert cfg["source"] and all(f"--cov={s}" in addopts for s in cfg["source"])
    assert addopts.count("--cov=") == len(cfg["source"])
    assert f"--cov-fail-under={cfg['fail_under']}" in addopts
    rc = shards_mod.coveragerc()
    assert f"fail_under = {cfg['fail_under']}" in rc
    assert all(f"    {s}\n" in rc for s in cfg["source"])
