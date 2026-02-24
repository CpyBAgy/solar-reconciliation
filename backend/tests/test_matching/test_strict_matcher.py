"""Tests for strict matching strategy."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from reconciliation.adapters import CsvAdapter
from reconciliation.core.config import load_config
from reconciliation.core.enums import MatchStatus, MismatchType
from reconciliation.core.models import Transaction
from reconciliation.matching import StrictMatcher


@pytest.fixture
def app_config():
    """Load application configuration."""
    config_path = Path(__file__).parent.parent.parent / "configs" / "default.yaml"
    return load_config(config_path)


@pytest.fixture
def strict_matcher(app_config):
    """Create StrictMatcher instance."""
    return StrictMatcher(app_config.matching.strict)


@pytest.fixture
def processing_transactions(app_config):
    """Load processing transactions from fixture CSV."""
    csv_path = Path(__file__).parent.parent / "fixtures" / "source_processing.csv"
    adapter = CsvAdapter(app_config.sources.processing)
    return adapter.read(csv_path)


@pytest.fixture
def payment_system_transactions(app_config):
    """Load payment system transactions from fixture CSV."""
    csv_path = Path(__file__).parent.parent / "fixtures" / "source_payment_system.csv"
    adapter = CsvAdapter(app_config.sources.payment_system)
    return adapter.read(csv_path)


def test_strict_matching_perfect_match(strict_matcher):
    """Test strict matching with identical transactions."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source1",
        )
    ]

    target = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source2",
        )
    ]

    results = strict_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].confidence == 1.0
    assert results[0].matched_by == "strict"
    assert len(results[0].mismatches) == 0
    assert results[0].has_duplicates is False


def test_strict_matching_with_mismatch(strict_matcher):
    """Test strict matching with field mismatches."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source1",
        )
    ]

    target = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1600.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="declined",
            source="source2",
        )
    ]

    results = strict_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISMATCHED
    assert results[0].confidence == 0.5
    assert len(results[0].mismatches) == 2

    mismatch_fields = {m.field for m in results[0].mismatches}
    assert "amount" in mismatch_fields
    assert "status" in mismatch_fields

    amount_mismatch = next(m for m in results[0].mismatches if m.field == "amount")
    assert amount_mismatch.mismatch_type == MismatchType.AMOUNT
    assert amount_mismatch.source_value == "1500.50"
    assert amount_mismatch.target_value == "1600.50"
    assert amount_mismatch.difference == "100.00"


def test_strict_matching_missing_in_target(strict_matcher):
    """Test transaction missing in target."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source1",
        )
    ]

    target = []

    results = strict_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISSING_IN_TARGET
    assert results[0].target_transaction is None
    assert results[0].confidence == 0.0


def test_strict_matching_missing_in_source(strict_matcher):
    """Test transaction missing in source."""
    source = []

    target = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source2",
        )
    ]

    results = strict_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISSING_IN_SOURCE
    assert results[0].target_transaction is None
    assert results[0].confidence == 0.0


def test_strict_matching_with_duplicates(strict_matcher):
    """Test duplicate detection in source transactions."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source1",
        ),
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source1",
        ),
    ]

    target = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source2",
        )
    ]

    results = strict_matcher.match(source, target)

    assert len(results) == 2
    assert results[0].has_duplicates is True
    assert results[1].has_duplicates is True


def test_strict_matching_real_fixtures(
    strict_matcher, processing_transactions, payment_system_transactions
):
    """Test strict matching with real fixture CSV data."""
    results = strict_matcher.match(processing_transactions, payment_system_transactions)

    assert len(results) == 5

    matched_count = sum(1 for r in results if r.status == MatchStatus.MATCHED)
    missing_in_target_count = sum(1 for r in results if r.status == MatchStatus.MISSING_IN_TARGET)
    missing_in_source_count = sum(1 for r in results if r.status == MatchStatus.MISSING_IN_SOURCE)

    assert matched_count == 4
    assert missing_in_target_count == 1
    assert missing_in_source_count == 0


def test_mismatch_type_detection_currency(strict_matcher):
    """Test currency mismatch detection."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source1",
        )
    ]

    target = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="USD",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source2",
        )
    ]

    results = strict_matcher.match(source, target)

    assert len(results[0].mismatches) == 1
    assert results[0].mismatches[0].mismatch_type == MismatchType.CURRENCY


def test_mismatch_type_detection_date(strict_matcher):
    """Test date mismatch detection with time difference."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source1",
        )
    ]

    target = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 1, 30),
            status="approved",
            source="source2",
        )
    ]

    results = strict_matcher.match(source, target)

    assert len(results[0].mismatches) == 1
    date_mismatch = results[0].mismatches[0]
    assert date_mismatch.mismatch_type == MismatchType.DATE
    assert date_mismatch.difference == "90.0s"
