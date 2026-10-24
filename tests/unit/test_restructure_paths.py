from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_market_data_store_uses_repo_root_data_dir():
    from core import market_data_store

    assert market_data_store._BASE_DIR == REPO_ROOT / "data" / "market_data"


def test_research_duckdb_uses_repo_root_data_dir():
    from alpha_research.features import duckdb_utils

    assert duckdb_utils.DATA_DIR == REPO_ROOT / "data" / "market_data"


def test_quant_data_settings_default_to_shared_root_data_lake(monkeypatch):
    monkeypatch.delenv("DATA_LAKE_ROOT", raising=False)
    monkeypatch.delenv("QDATA_META_DB_URL", raising=False)
    monkeypatch.delenv("QDATA_DUCKDB_PATH", raising=False)

    from alpha_research.quant_data.qconfig import QuantDataSettings
    from core.paths import shared_root

    # The lake is gitignored state of the main checkout, shared by every worktree.
    settings = QuantDataSettings.from_env()
    assert settings.data_lake_root == shared_root() / "data_lake"
    assert settings.duckdb_path == shared_root() / "data_lake" / "research.duckdb"
