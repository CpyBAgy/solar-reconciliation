"""Tests for configuration loading and validation."""

from pathlib import Path
from tempfile import NamedTemporaryFile

import pytest

from reconciliation.core.config import AppConfig, load_config
from reconciliation.core.exceptions import ConfigurationError


def test_load_valid_config():
    """Test loading valid configuration."""
    config_path = Path(__file__).parent.parent / "configs" / "default.yaml"
    config = load_config(config_path)

    assert isinstance(config, AppConfig)
    assert config.matching.default_strategy == "strict"
    assert "transaction_id" in config.matching.strict.key_fields
    assert config.sources.processing.adapter == "csv"
    assert config.sources.processing.delimiter == ";"
    assert config.sources.payment_system.delimiter == ","


def test_config_matching_settings():
    """Test matching configuration settings."""
    config_path = Path(__file__).parent.parent / "configs" / "default.yaml"
    config = load_config(config_path)

    assert config.matching.strict.key_fields == ["transaction_id"]
    assert "amount" in config.matching.strict.compare_fields
    assert config.matching.fuzzy.confidence_threshold == 0.8
    assert config.matching.fuzzy.tolerances["date_seconds"] == 60


def test_config_source_field_mapping():
    """Test source field mapping configuration."""
    config_path = Path(__file__).parent.parent / "configs" / "default.yaml"
    config = load_config(config_path)

    processing_mapping = config.sources.processing.field_mapping
    assert processing_mapping["transaction_id"] == "ID операции"
    assert processing_mapping["amount"] == "Сумма"

    payment_mapping = config.sources.payment_system.field_mapping
    assert payment_mapping["transaction_id"] == "txn_id"
    assert payment_mapping["amount"] == "amount"


def test_config_status_mapping():
    """Test status mapping configuration."""
    config_path = Path(__file__).parent.parent / "configs" / "default.yaml"
    config = load_config(config_path)

    status_mapping = config.sources.processing.status_mapping
    assert status_mapping["Одобрена"] == "approved"
    assert status_mapping["Отклонена"] == "declined"
    assert status_mapping["Возврат"] == "refund"


def test_config_file_not_found():
    """Test error when configuration file does not exist."""
    with pytest.raises(ConfigurationError, match="not found"):
        load_config("nonexistent.yaml")


def test_config_invalid_yaml():
    """Test error with invalid YAML syntax."""
    with NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("invalid: yaml: syntax:\n  - broken")
        temp_path = f.name

    try:
        with pytest.raises(ConfigurationError, match="Failed to parse YAML"):
            load_config(temp_path)
    finally:
        Path(temp_path).unlink()


def test_config_empty_file():
    """Test error with empty configuration file."""
    with NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("")
        temp_path = f.name

    try:
        with pytest.raises(ConfigurationError, match="empty"):
            load_config(temp_path)
    finally:
        Path(temp_path).unlink()


def test_config_missing_required_fields():
    """Test error when required fields are missing."""
    with NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("matching:\n  default_strategy: strict\n")
        temp_path = f.name

    try:
        with pytest.raises(ConfigurationError, match="validation failed"):
            load_config(temp_path)
    finally:
        Path(temp_path).unlink()


def test_config_analytics_settings():
    """Test analytics configuration."""
    config_path = Path(__file__).parent.parent / "configs" / "default.yaml"
    config = load_config(config_path)

    assert config.analytics.anomaly_detection.enabled is True
    assert config.analytics.anomaly_detection.min_transactions == 100
    assert config.analytics.anomaly_detection.merchant_mismatch_sigma == 2.0


def test_config_reports_settings():
    """Test reports configuration."""
    config_path = Path(__file__).parent.parent / "configs" / "default.yaml"
    config = load_config(config_path)

    assert config.reports.output_dir == "/app/reports"
    assert "summary" in config.reports.excel["sheets"]
    assert "mismatches" in config.reports.excel["sheets"]


def test_config_invalid_rows_threshold():
    """Test invalid rows threshold configuration."""
    config_path = Path(__file__).parent.parent / "configs" / "default.yaml"
    config = load_config(config_path)

    assert config.invalid_rows_threshold == 0.2
