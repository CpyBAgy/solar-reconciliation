"""Tests for fuzzy matching strategy."""

from datetime import datetime
from decimal import Decimal

import pytest

from reconciliation.core.enums import MatchStatus
from reconciliation.matching import FuzzyMatcher


@pytest.fixture
def fuzzy_matcher(app_config):
    """Create FuzzyMatcher instance."""
    return FuzzyMatcher(app_config.matching.fuzzy)


def test_fuzzy_matching_exact_match(fuzzy_matcher, make_transaction):
    """Test fuzzy matching with exact match on primary key."""
    source = [make_transaction()]
    target = [make_transaction(source="source2")]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].confidence == 1.0
    assert results[0].matched_by == "fuzzy:primary"
    assert len(results[0].mismatches) == 0


def test_fuzzy_matching_fallback_rrn(fuzzy_matcher, make_transaction):
    """Test fuzzy matching using fallback RRN key."""
    source = [make_transaction(rrn="RRN999")]
    target = [make_transaction(transaction_id="TXN999", rrn="RRN999", source="source2")]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].matched_by == "fuzzy:rrn"
    assert results[0].confidence == 1.0


def test_fuzzy_matching_fallback_auth_code(fuzzy_matcher, make_transaction):
    """Test fuzzy matching using fallback auth_code key."""
    source = [make_transaction(auth_code="AUTH999")]
    target = [make_transaction(transaction_id="TXN999", auth_code="AUTH999", source="source2")]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].matched_by == "fuzzy:auth_code"


def test_fuzzy_matching_amount_tolerance(fuzzy_matcher, make_transaction):
    """Test fuzzy matching with amount within tolerance."""
    source = [make_transaction()]
    target = [make_transaction(amount=Decimal("1500.51"), source="source2")]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].confidence >= 0.8
    assert len(results[0].mismatches) == 0


def test_fuzzy_matching_date_tolerance(fuzzy_matcher, make_transaction):
    """Test fuzzy matching with date within tolerance."""
    source = [make_transaction()]
    target = [make_transaction(transaction_date=datetime(2026, 2, 24, 12, 0, 30), source="source2")]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MATCHED
    assert results[0].confidence >= 0.8
    assert len(results[0].mismatches) == 0


def test_fuzzy_matching_low_confidence(fuzzy_matcher, make_transaction):
    """Test fuzzy matching with confidence below threshold."""
    source = [make_transaction()]
    target = [make_transaction(
        amount=Decimal("2000.00"),
        currency="USD",
        transaction_date=datetime(2026, 2, 24, 15, 0, 0),
        status="declined",
        source="source2"
    )]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISMATCHED
    assert results[0].confidence < 0.8
    assert len(results[0].mismatches) > 0


def test_fuzzy_matching_missing_in_target(fuzzy_matcher, make_transaction):
    """Test transaction missing in target."""
    results = fuzzy_matcher.match([make_transaction()], [])

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISSING_IN_TARGET
    assert results[0].confidence == 0.0


def test_fuzzy_matching_missing_in_source(fuzzy_matcher, make_transaction):
    """Test transaction missing in source."""
    results = fuzzy_matcher.match([], [make_transaction()])

    assert len(results) == 1
    assert results[0].status == MatchStatus.MISSING_IN_SOURCE
    assert results[0].confidence == 0.0


def test_fuzzy_matching_with_duplicates(fuzzy_matcher, make_transaction):
    """Test duplicate detection in source transactions."""
    source = [make_transaction(), make_transaction()]
    target = [make_transaction(source="source2")]

    results = fuzzy_matcher.match(source, target)

    assert len(results) == 2
    assert results[0].has_duplicates is True
    assert results[1].has_duplicates is True


def test_fuzzy_confidence_calculation(fuzzy_matcher, make_transaction):
    """Test confidence calculation with partial matches."""
    source = [make_transaction()]
    target = [make_transaction(
        amount=Decimal("1500.51"),
        transaction_date=datetime(2026, 2, 24, 12, 0, 30),
        source="source2"
    )]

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
