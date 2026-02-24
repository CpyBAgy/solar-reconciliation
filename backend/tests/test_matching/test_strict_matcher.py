"""Tests for strict matching strategy."""

from datetime import datetime
from decimal import Decimal

import pytest

from reconciliation.core.enums import MatchStatus, MismatchType
from reconciliation.matching import StrictMatcher


@pytest.fixture
def strict_matcher(app_config):
    """Create StrictMatcher instance."""
    return StrictMatcher(app_config.matching.strict)


def test_strict_matching_perfect_match(strict_matcher, make_transaction):
    """Test strict matching with identical transactions."""
    source = [make_transaction()]
    target = [make_transaction(source="source2")]

    results = strict_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].confidence == 1.0
    assert results[0].matched_by == "strict"
    assert len(results[0].mismatches) == 0
    assert results[0].has_duplicates is False


def test_strict_matching_with_mismatch(strict_matcher, make_transaction):
    """Test strict matching with field mismatches."""
    source = [make_transaction()]
    target = [make_transaction(amount=Decimal("1600.50"), status="declined", source="source2")]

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


def test_strict_matching_missing_in_target(strict_matcher, make_transaction):
    """Test transaction missing in target."""
    results = strict_matcher.match([make_transaction()], [])

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISSING_IN_TARGET
    assert results[0].target_transaction is None
    assert results[0].confidence == 0.0


def test_strict_matching_missing_in_source(strict_matcher, make_transaction):
    """Test transaction missing in source."""
    results = strict_matcher.match([], [make_transaction()])

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISSING_IN_SOURCE
    assert results[0].target_transaction is None
    assert results[0].confidence == 0.0


def test_strict_matching_with_duplicates(strict_matcher, make_transaction):
    """Test duplicate detection in source transactions."""
    source = [make_transaction(), make_transaction()]
    target = [make_transaction(source="source2")]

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


def test_mismatch_type_detection_currency(strict_matcher, make_transaction):
    """Test currency mismatch detection."""
    source = [make_transaction()]
    target = [make_transaction(currency="USD", source="source2")]

    results = strict_matcher.match(source, target)

    assert len(results[0].mismatches) == 1
    assert results[0].mismatches[0].mismatch_type == MismatchType.CURRENCY


def test_mismatch_type_detection_date(strict_matcher, make_transaction):
    """Test date mismatch detection with time difference."""
    source = [make_transaction()]
    target = [make_transaction(transaction_date=datetime(2026, 2, 24, 12, 1, 30), source="source2")]

    results = strict_matcher.match(source, target)

    assert len(results[0].mismatches) == 1
    date_mismatch = results[0].mismatches[0]
    assert date_mismatch.mismatch_type == MismatchType.DATE
    assert date_mismatch.difference == "90.0s"
