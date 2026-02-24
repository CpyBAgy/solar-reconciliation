"""Tests for core models and enums."""

from datetime import datetime
from decimal import Decimal

from reconciliation.core.enums import MatchStatus, MismatchType, TransactionStatus
from reconciliation.core.models import (
    AnomalyReport,
    MatchResult,
    MismatchDetail,
    ReconciliationMetrics,
    Transaction,
    ValidationResult,
)


def test_transaction_status_enum():
    assert TransactionStatus.APPROVED == "approved"
    assert TransactionStatus.DECLINED == "declined"
    assert TransactionStatus.REFUND == "refund"


def test_match_status_enum():
    assert MatchStatus.MATCHED == "matched"
    assert MatchStatus.MISMATCHED == "mismatched"
    assert MatchStatus.MISSING_IN_SOURCE == "missing_in_source"


def test_mismatch_type_enum():
    assert MismatchType.AMOUNT == "amount"
    assert MismatchType.STATUS == "status"
    assert MismatchType.DATE == "date"


def test_transaction_model():
    txn = Transaction(
        transaction_id="TXN001",
        merchant_id="M001",
        amount=Decimal("1500.50"),
        currency="RUB",
        transaction_date=datetime(2026, 2, 24, 12, 0, 0),
        status=TransactionStatus.APPROVED,
        source="test_source",
    )

    assert txn.transaction_id == "TXN001"
    assert txn.amount == Decimal("1500.50")
    assert txn.status == TransactionStatus.APPROVED


def test_transaction_serialization():
    txn = Transaction(
        transaction_id="TXN001",
        merchant_id="M001",
        amount=Decimal("1500.50"),
        currency="RUB",
        transaction_date=datetime(2026, 2, 24, 12, 0, 0),
        status=TransactionStatus.APPROVED,
        source="test_source",
    )

    data = txn.model_dump()
    assert data["amount"] == "1500.50"

    json_data = txn.model_dump(mode="json")
    assert json_data["amount"] == "1500.50"
    assert isinstance(json_data["transaction_date"], str)


def test_mismatch_detail_model():
    detail = MismatchDetail(
        field="amount",
        mismatch_type=MismatchType.AMOUNT,
        source_value="1500.00",
        target_value="1515.00",
        difference="+15.00",
    )

    assert detail.field == "amount"
    assert detail.mismatch_type == MismatchType.AMOUNT
    assert detail.difference == "+15.00"


def test_match_result_model():
    source_txn = Transaction(
        transaction_id="TXN001",
        merchant_id="M001",
        amount=Decimal("1500.00"),
        currency="RUB",
        transaction_date=datetime(2026, 2, 24, 12, 0, 0),
        status=TransactionStatus.APPROVED,
        source="source_a",
    )

    result = MatchResult(
        source_transaction=source_txn,
        target_transaction=None,
        status=MatchStatus.MISSING_IN_TARGET,
        confidence=1.0,
        matched_by="strict",
    )

    assert result.status == MatchStatus.MISSING_IN_TARGET
    assert result.confidence == 1.0
    assert result.has_duplicates is False


def test_reconciliation_metrics_model():
    metrics = ReconciliationMetrics(
        total_source=100,
        total_target=95,
        matched=90,
        mismatched=5,
        missing_in_source=0,
        missing_in_target=5,
        duplicates=0,
        match_rate=95.0,
        total_amount_source=Decimal("150000.00"),
        total_amount_target=Decimal("149500.00"),
        amount_difference=Decimal("500.00"),
        processing_time_seconds=2.5,
    )

    assert metrics.total_source == 100
    assert metrics.match_rate == 95.0
    assert metrics.amount_difference == Decimal("500.00")

    json_data = metrics.model_dump(mode="json")
    assert json_data["amount_difference"] == "500.00"


def test_anomaly_report_model():
    anomaly = AnomalyReport(
        anomaly_type="high_mismatch_merchant",
        description="Merchant M017 has 15.2% mismatches",
        severity="high",
        affected_count=38,
        details={"merchant_id": "M017", "mismatch_rate": 15.2},
    )

    assert anomaly.severity == "high"
    assert anomaly.affected_count == 38
    assert anomaly.details["merchant_id"] == "M017"


def test_validation_result_model():
    result = ValidationResult(
        is_valid=True,
        total_rows=100,
        valid_rows=98,
        invalid_rows=2,
    )

    assert result.is_valid is True
    assert result.valid_rows == 98


def test_validation_result_invalid():
    result = ValidationResult(
        is_valid=False,
        error_message="Too many invalid rows",
        total_rows=100,
        valid_rows=70,
        invalid_rows=30,
    )

    assert result.is_valid is False
    assert result.error_message == "Too many invalid rows"
