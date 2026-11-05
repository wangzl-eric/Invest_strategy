"""Configuration management for the application."""
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings

from core.paths import repo_root, shared_path

# Load .env file if it exists (for environment variables like FLEX_TOKEN).
# A worktree has no .env of its own (gitignored), so fall back to the main checkout's.
try:
    from dotenv import load_dotenv

    for env_path in (repo_root() / ".env", shared_path(".env")):
        if env_path.exists():
            load_dotenv(env_path)
            break
except ImportError:
    # python-dotenv not installed, skip
    pass


class IBKRConfig(BaseSettings):
    """IBKR API configuration."""

    host: str = Field(default="127.0.0.1", description="IBKR TWS/Gateway host")
    port: int = Field(
        default=4002,
        description="IB Gateway 4002 paper / 4001 live; TWS 7497 paper / 7496 live",
    )
    client_id: int = Field(
        default=3, description="Client ID when no component is given (research)"
    )
    # One fixed client id per component: two connections with the same id kick each
    # other off (IB error 326). Override with IBKR_CLIENT_ID_<COMPONENT>.
    client_id_dashboard: int = Field(default=1)
    client_id_scheduler: int = Field(default=2)
    client_id_research: int = Field(default=3)
    client_id_execution: int = Field(default=10)
    readonly: bool = Field(
        default=True,
        description="Connect read-only (no orders). Also enable Read-Only API in Gateway.",
    )
    market_data_type: int = Field(
        default=3,
        description="1 live, 2 frozen, 3 delayed (free), 4 delayed-frozen",
    )
    timeout: int = Field(default=30, description="Connection timeout in seconds")

    def client_id_for(self, component: Optional[str]) -> int:
        """Client id of a component (dashboard, scheduler, research, execution)."""
        if not component:
            return self.client_id
        return int(getattr(self, f"client_id_{component}"))

    class Config:
        env_prefix = "IBKR_"

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        # load_from_yaml passes the YAML as init kwargs, which outrank env vars by
        # default. Env goes first so IBKR_PORT=7497 is not silently replaced by the
        # YAML port; the YAML stays the fallback.
        return env_settings, init_settings, dotenv_settings, file_secret_settings


class DatabaseConfig(BaseSettings):
    """Database configuration."""

    # Absolute path in the main checkout, so every worktree and CWD shares one DB
    # (pool state + trial ledger). Override with DB_URL.
    url: str = Field(
        default=f"sqlite:///{shared_path('ibkr_analytics.db')}",
        description="Database connection URL",
    )
    echo: bool = Field(default=False, description="Echo SQL queries")

    class Config:
        env_prefix = "DB_"


class AppConfig(BaseSettings):
    """Application configuration."""

    debug: bool = Field(default=False, description="Debug mode")
    log_level: str = Field(default="INFO", description="Logging level")
    update_interval_minutes: int = Field(
        default=15, description="Data update interval in minutes"
    )

    class Config:
        env_prefix = "APP_"


@dataclass
class FlexQueryDefinition:
    """Definition of a single Flex Query report."""

    id: str
    name: str
    type: str
    description: str = ""


class FlexQueryConfig(BaseSettings):
    """IBKR Flex Query Web Service configuration."""

    token: str = Field(default="", description="Flex Web Service token")
    queries: List[dict] = Field(
        default_factory=list, description="List of Flex Query definitions"
    )

    # Legacy fields for backwards compatibility
    trade_query_id: str = Field(
        default="", description="Query ID for trade history (deprecated)"
    )
    position_query_id: str = Field(
        default="", description="Query ID for positions (deprecated)"
    )
    activity_query_id: str = Field(
        default="", description="Combined activity query ID (deprecated)"
    )

    # One scheduled fetch each morning, Hong Kong time (dashboard plan A8). Never
    # retried: failures wait for the next morning (core.flex_fetch).
    scheduled_fetch_enabled: bool = Field(
        default=True, description="Fetch all queries once each morning (HKT)"
    )
    schedule_time_hkt: str = Field(
        default="08:30", description="HH:MM, Asia/Hong_Kong, of the daily fetch"
    )

    class Config:
        env_prefix = "FLEX_"

    @property
    def is_configured(self) -> bool:
        """Check if Flex Query is properly configured."""
        return bool(
            self.token
            and (self.queries or self.trade_query_id or self.activity_query_id)
        )

    def get_all_queries(self) -> List[FlexQueryDefinition]:
        """Get all configured Flex Queries as FlexQueryDefinition objects."""
        result = []

        # New format: queries list
        for q in self.queries:
            result.append(
                FlexQueryDefinition(
                    id=q.get("id", ""),
                    name=q.get("name", f"Query {q.get('id', 'Unknown')}"),
                    type=q.get("type", "activity"),
                    description=q.get("description", ""),
                )
            )

        # Legacy format fallback (if no queries defined)
        if not result:
            if self.activity_query_id:
                result.append(
                    FlexQueryDefinition(
                        id=self.activity_query_id,
                        name="Activity Statement",
                        type="activity",
                    )
                )
            if self.trade_query_id and self.trade_query_id != self.activity_query_id:
                result.append(
                    FlexQueryDefinition(
                        id=self.trade_query_id, name="Trade History", type="trades"
                    )
                )
            if self.position_query_id and self.position_query_id not in [
                self.activity_query_id,
                self.trade_query_id,
            ]:
                result.append(
                    FlexQueryDefinition(
                        id=self.position_query_id, name="Positions", type="positions"
                    )
                )

        return result


class MarketDataConfig(BaseSettings):
    """Market data configuration."""

    fred_api_key: str = Field(default="", description="FRED API key for economic data")

    class Config:
        env_prefix = ""
        env_mapping = {"fred_api_key": "FRED_API_KEY"}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.fred_api_key:
            self.fred_api_key = os.getenv("FRED_API_KEY", "")


class LLMConfig(BaseSettings):
    """LLM configuration for attribution and summaries.

    Both providers speak the OpenAI-compatible chat API; ``llm_provider`` picks
    which key / model / base URL / max_tokens the clients use. Temperature is
    shared.
    """

    llm_provider: str = Field(
        default="qwen", description="Active provider: qwen | deepseek"
    )

    qwen_api_key: str = Field(default="", description="Qwen/DashScope API key")
    qwen_model: str = Field(default="qwen-turbo", description="Qwen model to use")
    qwen_base_url: str = Field(
        default="https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        description="API base URL (use dashscope-intl for Singapore)",
    )
    qwen_max_tokens: int = Field(default=1000, description="Max tokens in response")
    qwen_temperature: float = Field(
        default=0.3, description="Temperature for generation"
    )

    deepseek_api_key: str = Field(default="", description="DeepSeek API key")
    deepseek_model: str = Field(
        default="deepseek-flash",
        description="DeepSeek model: deepseek-flash | deepseek-v4-pro",
    )
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com", description="DeepSeek API base URL"
    )
    # deepseek-v4-pro reasons before answering and its reasoning counts against
    # max_tokens: 2,000 went entirely on reasoning in the 2026-10-25 live test.
    deepseek_max_tokens: int = Field(
        default=8000, description="Max tokens in response, reasoning included"
    )

    class Config:
        env_prefix = ""
        env_mapping = {
            "qwen_api_key": "QWEN_API_KEY",
            "deepseek_api_key": "DEEPSEEK_API_KEY",
        }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.qwen_api_key:
            self.qwen_api_key = os.getenv("QWEN_API_KEY", "")
        if not self.deepseek_api_key:
            self.deepseek_api_key = os.getenv("DEEPSEEK_API_KEY", "")

    def _provider_field(self, name: str) -> str:
        provider = self.llm_provider.lower()
        if provider not in ("qwen", "deepseek"):
            raise ValueError(
                f"Unknown LLM_PROVIDER {self.llm_provider!r}; use qwen or deepseek"
            )
        return getattr(self, f"{provider}_{name}")

    @property
    def api_key(self) -> str:
        return self._provider_field("api_key")

    @property
    def model(self) -> str:
        return self._provider_field("model")

    @property
    def base_url(self) -> str:
        return self._provider_field("base_url")

    @property
    def max_tokens(self) -> int:
        return self._provider_field("max_tokens")

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)


class DataSourceConfig(BaseSettings):
    """Data source prioritization configuration."""

    equity: str = Field(default="ibkr", description="Primary source for equities")
    fx: str = Field(default="ibkr", description="Primary source for FX")
    futures: str = Field(default="ibkr", description="Primary source for futures")
    commodity: str = Field(default="ibkr", description="Primary source for commodities")
    rate: str = Field(default="fred", description="Primary source for rates")

    class Config:
        env_prefix = "DATA_SOURCE_"


class DataSourceFallback(BaseSettings):
    """Fallback data sources when primary is unavailable."""

    equity: str = Field(default="yfinance")
    fx: str = Field(default="yfinance")
    futures: str = Field(default="yfinance")
    commodity: str = Field(default="yfinance")
    rate: str = Field(default="yfinance")


class DuckDBConfig(BaseSettings):
    """DuckDB research configuration."""

    read_parquet_direct: bool = Field(
        default=True, description="Read Parquet directly without copying"
    )
    memory_limit: int = Field(default=4096, description="Memory limit in MB")

    class Config:
        env_prefix = "DUCKDB_"


class MLflowConfig(BaseSettings):
    """MLflow experiment tracking configuration."""

    tracking_uri: str = Field(
        default="http://localhost:5000", description="MLflow tracking server URI"
    )
    experiment_name: str = Field(
        default="quant_research", description="Default experiment name"
    )
    disabled: str = Field(default="", description="Set to any value to disable MLflow")

    class Config:
        env_prefix = "MLFLOW_"

    @property
    def is_enabled(self) -> bool:
        return not self.disabled


class FeatureConfig(BaseSettings):
    """Feature registry configuration."""

    momentum_periods: List[int] = Field(default_factory=lambda: [20, 60, 120, 252])
    volatility_periods: List[int] = Field(default_factory=lambda: [20, 60, 252])
    correlation_periods: List[int] = Field(default_factory=lambda: [60, 120, 252])

    class Config:
        env_prefix = "FEATURE_"


class BacktestConfig(BaseSettings):
    """Backtest default configuration."""

    default_initial_capital: float = Field(default=100000)
    default_commission: float = Field(default=0.001)  # 0.1%
    default_slippage: float = Field(default=0.0005)  # 0.05%

    class Config:
        env_prefix = "BACKTEST_"


class ResearchConfig(BaseSettings):
    """Research layer configuration."""

    duckdb: DuckDBConfig = Field(default_factory=DuckDBConfig)
    mlflow: MLflowConfig = Field(default_factory=MLflowConfig)
    features: FeatureConfig = Field(default_factory=FeatureConfig)
    backtest: BacktestConfig = Field(default_factory=BacktestConfig)

    class Config:
        env_prefix = "RESEARCH_"


class Settings:
    """Application settings."""

    def __init__(self):
        self.ibkr = IBKRConfig()
        self.database = DatabaseConfig()
        self.app = AppConfig()
        self.flex_query = FlexQueryConfig()
        self.market_data = MarketDataConfig()
        self.llm = LLMConfig()
        self.data_sources = DataSourceConfig()
        self.research = ResearchConfig()

    @classmethod
    def load_from_yaml(cls, config_path: Optional[Path] = None) -> "Settings":
        """Load configuration from YAML file."""
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config" / "app_config.yaml"

        settings = cls()

        if config_path.exists():
            with open(config_path, "r") as f:
                config_data = yaml.safe_load(f) or {}

            if "ibkr" in config_data:
                settings.ibkr = IBKRConfig(**config_data["ibkr"])
            if "database" in config_data:
                settings.database = DatabaseConfig(**config_data["database"])
            if "app" in config_data:
                settings.app = AppConfig(**config_data["app"])
            if "flex_query" in config_data:
                # SECURITY:
                # Never load secrets (Flex token) from YAML. Secrets should come from env:
                #   FLEX_TOKEN=...
                flex_cfg = dict(config_data.get("flex_query") or {})
                flex_cfg.pop("token", None)
                settings.flex_query = FlexQueryConfig(**flex_cfg)

            # Load data source configuration
            if "data_sources" in config_data:
                ds_cfg = config_data["data_sources"]
                settings.data_sources = DataSourceConfig(**ds_cfg.get("primary", {}))
                if "fallback" in ds_cfg:
                    settings.data_sources_fallback = DataSourceFallback(
                        **ds_cfg["fallback"]
                    )

            # Load research configuration
            if "research" in config_data:
                rcfg = config_data["research"]
                if "duckdb" in rcfg:
                    settings.research.duckdb = DuckDBConfig(**rcfg["duckdb"])
                if "mlflow" in rcfg:
                    settings.research.mlflow = MLflowConfig(**rcfg["mlflow"])
                if "features" in rcfg:
                    settings.research.features = FeatureConfig(**rcfg["features"])
                if "backtest" in rcfg:
                    settings.research.backtest = BacktestConfig(**rcfg["backtest"])

        return settings


# Global settings instance
settings = Settings.load_from_yaml()
