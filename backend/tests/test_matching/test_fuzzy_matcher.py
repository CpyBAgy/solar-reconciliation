"""Tests for fuzzy matching strategy."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from reconciliation.adapters import CsvAdapter
from reconciliation.core.config import load_config
from reconciliation.core.enums import MatchStatus
from reconciliation.core.models import Transaction
from reconciliation.matching import FuzzyMatcher


@pytest.fixture
def app_config():
    """Load application configuration."""
    config_path = Path(__file__).parent.parent.parent / "configs" / "default.yaml"
    return load_config(config_path)


@pytest.fixture
def fuzzy_matcher(app_config):
    """Create FuzzyMatcher instance."""
    return FuzzyMatcher(app_config.matching.fuzzy)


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


def test_fuzzy_matching_exact_match(fuzzy_matcher):
    """Test fuzzy matching with exact match on primary key."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            rrn="RRN001",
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
            rrn="RRN001",
            source="source2",
        )
    ]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].confidence == 1.0
    assert results[0].matched_by == "fuzzy:primary"
    assert len(results[0].mismatches) == 0


def test_fuzzy_matching_fallback_rrn(fuzzy_matcher):
    """Test fuzzy matching using fallback RRN key."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            rrn="RRN999",
            source="source1",
        )
    ]

    target = [
        Transaction(
            transaction_id="TXN999",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            rrn="RRN999",
            source="source2",
        )
    ]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].matched_by == "fuzzy:rrn"
    assert results[0].confidence == 1.0


def test_fuzzy_matching_fallback_auth_code(fuzzy_matcher):
    """Test fuzzy matching using fallback auth_code key."""
    source = [
        Transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            auth_code="AUTH999",
            source="source1",
        )
    ]

    target = [
        Transaction(
            transaction_id="TXN999",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            auth_code="AUTH999",
            source="source2",
        )
    ]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].matched_by == "fuzzy:auth_code"


def test_fuzzy_matching_amount_tolerance(fuzzy_matcher):
    """Test fuzzy matching with amount within tolerance."""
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
            amount=Decimal("1500.51"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source2",
        )
    ]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].confidence >= 0.8
    assert len(results[0].mismatches) == 0


def test_fuzzy_matching_date_tolerance(fuzzy_matcher):
    """Test fuzzy matching with date within tolerance."""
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
            transaction_date=datetime(2026, 2, 24, 12, 0, 30),
            status="approved",
            source="source2",
        )
    ]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].confidence >= 0.8
    assert len(results[0].mismatches) == 0


def test_fuzzy_matching_low_confidence(fuzzy_matcher):
    """Test fuzzy matching with confidence below threshold."""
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
            amount=Decimal("2000.00"),
            currency="USD",
            transaction_date=datetime(2026, 2, 24, 15, 0, 0),
            status="declined",
            source="source2",
        )
    ]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISMATCHED
    assert results[0].confidence < 0.8
    assert len(results[0].mismatches) > 0


def test_fuzzy_matching_missing_in_target(fuzzy_matcher):
    """Test transaction missing in target."""
    source = [
        Transaction(
            transaction_id="TXN999",
            merchant_id="M001",
            amount=Decimal("1500.50"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 0),
            status="approved",
            source="source1",
        )
    ]

    target = []

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISSING_IN_TARGET
    assert results[0].confidence == 0.0


def test_fuzzy_matching_missing_in_source(fuzzy_matcher):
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

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISSING_IN_SOURCE
    assert results[0].confidence == 0.0


def test_fuzzy_matching_with_duplicates(fuzzy_matcher):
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

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 2
    assert results[0].has_duplicates is True
    assert results[1].has_duplicates is True


def test_fuzzy_confidence_calculation(fuzzy_matcher):
    """Test confidence calculation with partial matches."""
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
            amount=Decimal("1500.51"),
            currency="RUB",
            transaction_date=datetime(2026, 2, 24, 12, 0, 30),
            status="approved",
            source="source2",
        )
    ]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert 0.8 <= results[0].confidence <= 1.0


def test_fuzzy_matching_real_fixtures(
    fuzzy_matcher, processing_transactions, payment_system_transactions
):
    """Test fuzzy matching with real fixture CSV data."""
    results = fuzzy_matcher.match(processing_transactions, payment_system_transactions)

    assert len(results) == 5

    matched_count = sum(1 for r in results if r.status == MatchStatus.MATCHED)
    assert matched_count >= 4
