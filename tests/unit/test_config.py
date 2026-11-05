"""Unit tests for core.config: env vars outrank app_config.yaml for IBKR settings.

These build settings objects only; nothing here connects to IBKR.
"""

import pytest

from core.config import Settings

YAML = """
ibkr:
  host: "10.0.0.5"
  port: 7496
  client_id: 1
"""


@pytest.fixture
def yaml_path(tmp_path, monkeypatch):
    """A config file with no IBKR_* env vars set (the real .env may set some)."""
    for name in ("IBKR_HOST", "IBKR_PORT", "IBKR_CLIENT_ID"):
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / "app_config.yaml"
    path.write_text(YAML)
    return path


class TestIBKREnvOverYaml:
    """load_from_yaml keeps the YAML as a fallback beneath IBKR_* env vars."""

    def test_env_vars_win_over_yaml(self, yaml_path, monkeypatch):
        monkeypatch.setenv("IBKR_HOST", "127.0.0.1")
        monkeypatch.setenv("IBKR_PORT", "7497")

        ibkr = Settings.load_from_yaml(yaml_path).ibkr

        assert ibkr.host == "127.0.0.1"
        assert ibkr.port == 7497

    def test_yaml_used_when_no_env_var(self, yaml_path):
        ibkr = Settings.load_from_yaml(yaml_path).ibkr

        assert ibkr.host == "10.0.0.5"
        assert ibkr.port == 7496

    def test_env_var_only_overrides_its_own_key(self, yaml_path, monkeypatch):
        monkeypatch.setenv("IBKR_PORT", "7497")

        ibkr = Settings.load_from_yaml(yaml_path).ibkr

        assert ibkr.port == 7497
        assert ibkr.host == "10.0.0.5"
        assert ibkr.client_id == 1
