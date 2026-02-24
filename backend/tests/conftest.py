"""Shared pytest fixtures."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from reconciliation.adapters import CsvAdapter
from reconciliation.core.config import load_config
from reconciliation.core.enums import MatchStatus
from reconciliation.core.models import MatchResult, Transaction


@pytest.fixture
def app_config():
    """Load application configuration."""
    config_path = Path(__file__).parent.parent / "configs" / "default.yaml"
    return load_config(config_path)


@pytest.fixture
def processing_transactions(app_config):
    """Load processing transactions from fixture CSV."""
    csv_path = Path(__file__).parent / "fixtures" / "source_processing.csv"
    adapter = CsvAdapter(app_config.sources.processing)
    return adapter.read(csv_path)


@pytest.fixture
def payment_system_transactions(app_config):
    """Load payment system transactions from fixture CSV."""
    csv_path = Path(__file__).parent / "fixtures" / "source_payment_system.csv"
    adapter = CsvAdapter(app_config.sources.payment_system)
    return adapter.read(csv_path)


@pytest.fixture
def make_transaction():
    """Factory fixture for creating transactions with custom fields."""
    def _make(**kwargs):
        defaults = {
            "transaction_id": "TXN001",
            "merchant_id": "M001",
            "amount": Decimal("1500.50"),
            "currency": "RUB",
            "transaction_date": datetime(2026, 2, 24, 12, 0, 0),
            "status": "approved",
            "source": "source1",
        }
        defaults.update(kwargs)
        return Transaction(**defaults)
    return _make


@pytest.fixture
def make_match_result(make_transaction):
    """Factory fixture for creating match results with custom fields."""
    def _make(**kwargs):
        defaults = {
            "source_transaction": make_transaction(),
            "target_transaction": make_transaction(source="source2"),
            "status": MatchStatus.MATCHED,
            "confidence": 1.0,
            "matched_by": "strict",
            "has_duplicates": False,
            "mismatches": [],
        }
        defaults.update(kwargs)
        return MatchResult(**defaults)
    return _make
