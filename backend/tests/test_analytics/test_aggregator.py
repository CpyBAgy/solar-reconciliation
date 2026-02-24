"""Tests for Aggregator."""

from decimal import Decimal

import pytest

from reconciliation.analytics import Aggregator
from reconciliation.core.enums import MatchStatus, MismatchType
from reconciliation.core.models import MismatchDetail


def test_aggregator_basic_metrics(make_transaction, make_match_result):
    """Test basic metrics calculation."""
    aggregator = Aggregator()

    source = [
        make_transaction(transaction_id="TXN001"),
        make_transaction(transaction_id="TXN002"),
        make_transaction(transaction_id="TXN003"),
    ]

    target = [
        make_transaction(transaction_id="TXN001", source="source2"),
        make_transaction(transaction_id="TXN002", source="source2"),
    ]

    match_results = [
        make_match_result(source_transaction=source[0], target_transaction=target[0]),
        make_match_result(source_transaction=source[1], target_transaction=target[1]),
        make_match_result(
            source_transaction=source[2],
            target_transaction=None,
            status=MatchStatus.MISSING_IN_TARGET,
            confidence=0.0,
        ),
    ]

    metrics = aggregator.calculate_metrics(source, target, match_results, 0.5)

    assert metrics.total_source == 3
    assert metrics.total_target == 2
    assert metrics.matched == 2
    assert metrics.missing_in_target == 1
    assert metrics.match_rate == pytest.approx(66.66, rel=0.01)
    assert metrics.processing_time_seconds == 0.5


def test_aggregator_mismatches_by_type(make_transaction, make_match_result):
    """Test mismatch aggregation by type."""
    aggregator = Aggregator()

    source = [make_transaction(amount=Decimal("1000"))]
    target = [make_transaction(amount=Decimal("1100"), status="declined", source="source2")]

    match_results = [
        make_match_result(
            source_transaction=source[0],
            target_transaction=target[0],
            status=MatchStatus.MISMATCHED,
            confidence=0.5,
            mismatches=[
                MismatchDetail(
                    field="amount",
                    mismatch_type=MismatchType.AMOUNT,
                    source_value="1000",
                    target_value="1100",
                    difference="100",
                ),
                MismatchDetail(
                    field="status",
                    mismatch_type=MismatchType.STATUS,
                    source_value="approved",
                    target_value="declined",
                ),
            ],
        )
    ]

    metrics = aggregator.calculate_metrics(source, target, match_results, 0.1)

    assert metrics.mismatched == 1
    assert MismatchType.AMOUNT in metrics.mismatches_by_type
    assert MismatchType.STATUS in metrics.mismatches_by_type
    assert metrics.mismatches_by_type[MismatchType.AMOUNT] == 1
    assert metrics.mismatches_by_type[MismatchType.STATUS] == 1


def test_aggregator_mismatches_by_merchant(make_transaction, make_match_result):
    """Test mismatch aggregation by merchant."""
    aggregator = Aggregator()

    source = [
        make_transaction(merchant_id="M001", amount=Decimal("1000")),
        make_transaction(merchant_id="M002", transaction_id="TXN002", amount=Decimal("2000")),
        make_transaction(merchant_id="M001", transaction_id="TXN003", amount=Decimal("500")),
    ]

    target = [
        make_transaction(merchant_id="M001", amount=Decimal("1100"), source="source2"),
        make_transaction(
            merchant_id="M002", transaction_id="TXN002", amount=Decimal("2200"), source="source2"
        ),
        make_transaction(
            merchant_id="M001", transaction_id="TXN003", amount=Decimal("550"), source="source2"
        ),
    ]

    match_results = [
        make_match_result(
            source_transaction=source[0],
            target_transaction=target[0],
            status=MatchStatus.MISMATCHED,
            confidence=0.8,
        ),
        make_match_result(
            source_transaction=source[1],
            target_transaction=target[1],
            status=MatchStatus.MISMATCHED,
            confidence=0.8,
        ),
        make_match_result(
            source_transaction=source[2],
            target_transaction=target[2],
            status=MatchStatus.MISMATCHED,
            confidence=0.9,
        ),
    ]

    metrics = aggregator.calculate_metrics(source, target, match_results, 0.3)

    assert metrics.mismatched == 3
    assert "M001" in metrics.mismatches_by_merchant
    assert "M002" in metrics.mismatches_by_merchant
    assert metrics.mismatches_by_merchant["M001"] == 2
    assert metrics.mismatches_by_merchant["M002"] == 1


def test_aggregator_amount_calculations(make_transaction, make_match_result):
    """Test amount totals and difference calculation."""
    aggregator = Aggregator()

    source = [
        make_transaction(amount=Decimal("1000")),
        make_transaction(transaction_id="TXN002", amount=Decimal("2000")),
    ]

    target = [
        make_transaction(amount=Decimal("1000"), source="source2"),
        make_transaction(transaction_id="TXN002", amount=Decimal("2000"), source="source2"),
    ]

    match_results = [
        make_match_result(source_transaction=source[0], target_transaction=target[0]),
        make_match_result(source_transaction=source[1], target_transaction=target[1]),
    ]

    metrics = aggregator.calculate_metrics(source, target, match_results, 0.2)

    assert metrics.total_amount_source == Decimal("3000")
    assert metrics.total_amount_target == Decimal("3000")
    assert metrics.amount_difference == Decimal("0")


def test_aggregator_empty_results(make_transaction):
    """Test aggregator with empty match results."""
    aggregator = Aggregator()

    metrics = aggregator.calculate_metrics([], [], [], 0.0)

    assert metrics.total_source == 0
    assert metrics.total_target == 0
    assert metrics.matched == 0
    assert metrics.match_rate == 0.0
    assert metrics.total_amount_source == Decimal("0")
    assert metrics.total_amount_target == Decimal("0")
