"""Tests for CSV adapter."""

from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

import pytest

from reconciliation.adapters import CsvAdapter
from reconciliation.core.config import load_config
from reconciliation.core.enums import TransactionStatus
from reconciliation.core.exceptions import AdapterError, ValidationError


@pytest.fixture
def processing_config():
    """Load processing source configuration."""
    config_path = Path(__file__).parent.parent.parent / "configs" / "default.yaml"
    app_config = load_config(config_path)
    return app_config.sources.processing


@pytest.fixture
def payment_system_config():
    """Load payment system source configuration."""
    config_path = Path(__file__).parent.parent.parent / "configs" / "default.yaml"
    app_config = load_config(config_path)
    return app_config.sources.payment_system


@pytest.fixture
def processing_csv_path():
    """Path to processing test CSV file."""
    return Path(__file__).parent.parent / "fixtures" / "source_processing.csv"


@pytest.fixture
def payment_system_csv_path():
    """Path to payment system test CSV file."""
    return Path(__file__).parent.parent / "fixtures" / "source_payment_system.csv"


@pytest.fixture
def temp_csv():
    """Create temporary CSV file."""
    temp_file = NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8")
    temp_file.close()
    yield Path(temp_file.name)
    Path(temp_file.name).unlink(missing_ok=True)


def test_validate_source_success(processing_config, processing_csv_path):
    """Test successful source validation."""
    adapter = CsvAdapter(processing_config)
    result = adapter.validate_source(processing_csv_path)

    assert result.is_valid is True
    assert result.total_rows == 5
    assert result.error_message is None


def test_validate_source_file_not_found(processing_config):
    """Test validation with non-existent file."""
    adapter = CsvAdapter(processing_config)
    result = adapter.validate_source("nonexistent.csv")

    assert result.is_valid is False
    assert "not found" in result.error_message.lower()


def test_validate_source_missing_fields(processing_config, temp_csv):
    """Test validation with missing required fields."""
    temp_csv.write_text("ID операции;Код ТСП\nTXN001;M001\n", encoding="utf-8")

    adapter = CsvAdapter(processing_config)
    result = adapter.validate_source(temp_csv)

    assert result.is_valid is False
    assert "missing required fields" in result.error_message.lower()


def test_read_processing_csv(processing_config, processing_csv_path):
    """Test reading processing CSV file."""
    adapter = CsvAdapter(processing_config)
    transactions = adapter.read(processing_csv_path)

    assert len(transactions) == 5

    txn1 = transactions[0]
    assert txn1.transaction_id == "TXN001"
    assert txn1.merchant_id == "M001"
    assert txn1.merchant_name == "Магазин Альфа"
    assert txn1.amount == Decimal("1500.50")
    assert txn1.currency == "RUB"
    assert txn1.status == TransactionStatus.APPROVED
    assert txn1.source == "source_processing.csv"


def test_read_payment_system_csv(payment_system_config, payment_system_csv_path):
    """Test reading payment system CSV file."""
    adapter = CsvAdapter(payment_system_config)
    transactions = adapter.read(payment_system_csv_path)

    assert len(transactions) == 4

    txn1 = transactions[0]
    assert txn1.transaction_id == "TXN001"
    assert txn1.merchant_id == "M001"
    assert txn1.amount == Decimal("1500.50")
    assert txn1.status == TransactionStatus.APPROVED


def test_parse_amount_with_comma(processing_config, processing_csv_path):
    """Test parsing amount with comma separator."""
    adapter = CsvAdapter(processing_config)
    transactions = adapter.read(processing_csv_path)

    txn2 = transactions[1]
    assert txn2.amount == Decimal("2300.75")


def test_status_mapping(processing_config, processing_csv_path):
    """Test status mapping from Russian to English."""
    adapter = CsvAdapter(processing_config)
    transactions = adapter.read(processing_csv_path)

    assert transactions[0].status == TransactionStatus.APPROVED
    assert transactions[2].status == TransactionStatus.DECLINED
    assert transactions[4].status == TransactionStatus.REFUND


def test_read_file_not_found(processing_config):
    """Test reading non-existent file."""
    adapter = CsvAdapter(processing_config)

    with pytest.raises(AdapterError, match="validation failed"):
        adapter.read("nonexistent.csv")


def test_read_invalid_rows_under_threshold(processing_config, temp_csv):
    """Test reading file with invalid rows under 20% threshold."""
    content = (
        "ID операции;Код ТСП;Наименование ТСП;Сумма;Валюта;Дата операции;Статус;Номер карты;Код авторизации;RRN\n"
        "TXN001;M001;Магазин;1500.50;RUB;24.02.2026 12:00:00;Одобрена;4111****1111;AUTH001;RRN001\n"
        "TXN002;M002;Магазин;INVALID;RUB;24.02.2026 13:00:00;Одобрена;5555****4444;AUTH002;RRN002\n"
        "TXN003;M003;Магазин;2000.00;RUB;24.02.2026 14:00:00;Одобрена;3782****0005;AUTH003;RRN003\n"
        "TXN004;M004;Магазин;3000.00;RUB;24.02.2026 15:00:00;Одобрена;6011****1234;AUTH004;RRN004\n"
        "TXN005;M005;Магазин;4000.00;RUB;24.02.2026 16:00:00;Одобрена;3530****5678;AUTH005;RRN005\n"
        "TXN006;M006;Магазин;5000.00;RUB;24.02.2026 17:00:00;Одобрена;3566****9012;AUTH006;RRN006\n"
    )
    temp_csv.write_text(content, encoding="utf-8")

    adapter = CsvAdapter(processing_config)
    transactions = adapter.read(temp_csv)

    assert len(transactions) == 5


def test_read_invalid_rows_over_threshold(processing_config, temp_csv):
    """Test reading file with invalid rows over 20% threshold."""
    content = (
        "ID операции;Код ТСП;Наименование ТСП;Сумма;Валюта;Дата операции;Статус;Номер карты;Код авторизации;RRN\n"
        "TXN001;M001;Магазин;1500.50;RUB;24.02.2026 12:00:00;Одобрена;4111****1111;AUTH001;RRN001\n"
        "TXN002;M002;Магазин;INVALID;RUB;24.02.2026 13:00:00;Одобрена;5555****4444;AUTH002;RRN002\n"
        "TXN003;M003;Магазин;INVALID;RUB;24.02.2026 14:00:00;Одобрена;3782****0005;AUTH003;RRN003\n"
    )
    temp_csv.write_text(content, encoding="utf-8")

    adapter = CsvAdapter(processing_config)

    with pytest.raises(ValidationError, match="Too many invalid rows"):
        adapter.read(temp_csv)


def test_empty_csv_file(processing_config, temp_csv):
    """Test reading empty CSV file."""
    content = "ID операции;Код ТСП;Наименование ТСП;Сумма;Валюта;Дата операции;Статус;Номер карты;Код авторизации;RRN\n"
    temp_csv.write_text(content, encoding="utf-8")

    adapter = CsvAdapter(processing_config)

    with pytest.raises(AdapterError, match="No data rows found"):
        adapter.read(temp_csv)
