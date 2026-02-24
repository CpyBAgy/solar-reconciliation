"""Configuration models and loader."""

import logging
from pathlib import Path

import yaml
from pydantic import BaseModel, Field
from pydantic import ValidationError as PydanticValidationError
from pydantic_settings import BaseSettings

from reconciliation.core.exceptions import ConfigurationError

logger = logging.getLogger(__name__)


class StrictMatchingConfig(BaseModel):
    """Strict matching strategy configuration."""

    key_fields: list[str] = Field(default_factory=lambda: ["transaction_id"])
    compare_fields: list[str] = Field(
        default_factory=lambda: ["amount", "currency", "status", "transaction_date"]
    )


class FuzzyMatchingConfig(BaseModel):
    """Fuzzy matching strategy configuration."""

    key_fields: list[str] = Field(default_factory=lambda: ["transaction_id"])
    fallback_keys: list[str] = Field(default_factory=lambda: ["rrn", "auth_code"])
    tolerances: dict[str, float] = Field(
        default_factory=lambda: {"date_seconds": 60, "amount_abs": 0.01}
    )
    confidence_threshold: float = 0.8
    compare_fields: list[str] = Field(
        default_factory=lambda: ["amount", "currency", "status", "transaction_date"]
    )


class MatchingConfig(BaseModel):
    """Matching configuration."""

    default_strategy: str = "strict"
    strict: StrictMatchingConfig = Field(default_factory=StrictMatchingConfig)
    fuzzy: FuzzyMatchingConfig = Field(default_factory=FuzzyMatchingConfig)
    duplicate_handling: str = "flag"


class SourceConfig(BaseModel):
    """Configuration for a single data source."""

    adapter: str
    encoding: str = "utf-8"
    delimiter: str = ","
    date_format: str = "%Y-%m-%d %H:%M:%S"
    field_mapping: dict[str, str] = Field(default_factory=dict)
    status_mapping: dict[str, str] = Field(default_factory=dict)


class SourcesConfig(BaseModel):
    """Configuration for all data sources."""

    processing: SourceConfig
    payment_system: SourceConfig


class ReportsConfig(BaseModel):
    """Reports configuration."""

    output_dir: str = "/app/reports"
    excel: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "sheets": ["summary", "mismatches", "missing", "anomalies", "by_merchant"]
        }
    )


class AnomalyDetectionConfig(BaseModel):
    """Anomaly detection configuration."""

    enabled: bool = True
    min_transactions: int = 100
    merchant_mismatch_sigma: float = 2.0
    systematic_amount_diff_threshold: float = 0.005


class AnalyticsConfig(BaseModel):
    """Analytics configuration."""

    anomaly_detection: AnomalyDetectionConfig = Field(default_factory=AnomalyDetectionConfig)


class ServerConfig(BaseModel):
    """Server configuration."""

    host: str = "0.0.0.0"
    port: int = 8000


class LoggingConfig(BaseModel):
    """Logging configuration."""

    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    output: str = "stdout"
    file_path: str | None = None


class AppConfig(BaseModel):
    """Main application configuration."""

    matching: MatchingConfig = Field(default_factory=MatchingConfig)
    sources: SourcesConfig
    reports: ReportsConfig = Field(default_factory=ReportsConfig)
    analytics: AnalyticsConfig = Field(default_factory=AnalyticsConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    invalid_rows_threshold: float = 0.2


class Settings(BaseSettings):
    """Environment-based settings."""

    model_config = {"env_file": ".env", "case_sensitive": False}

    config_path: str = "configs/default.yaml"
    database_url: str = "postgresql+asyncpg://reconciliation:reconciliation@localhost:5432/reconciliation"


def load_config(config_path: str | Path) -> AppConfig:
    """Load and validate configuration from YAML file."""
    path = Path(config_path)

    if not path.exists():
        raise ConfigurationError(f"Configuration file not found: {path}")

    try:
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ConfigurationError(f"Failed to parse YAML configuration: {e}") from e
    except OSError as e:
        raise ConfigurationError(f"Failed to read configuration file: {e}") from e

    if not data:
        raise ConfigurationError("Configuration file is empty")

    try:
        config = AppConfig(**data)
    except PydanticValidationError as e:
        raise ConfigurationError(f"Configuration validation failed: {e}") from e

    logger.info(f"Configuration loaded from {path}")
    return config


def setup_logging(config: LoggingConfig) -> None:
    """Setup logging based on configuration."""
    level = getattr(logging, config.level.upper(), logging.INFO)

    handlers = []

    if config.output == "stdout" or config.output == "both":
        handlers.append(logging.StreamHandler())

    if config.file_path and (config.output == "file" or config.output == "both"):
        handlers.append(logging.FileHandler(config.file_path))

    logging.basicConfig(
        level=level,
        format=config.format,
        handlers=handlers,
        force=True,
    )
