"""Pydantic models for reconciliation module."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from reconciliation.core.enums import MatchStatus, MismatchType, TransactionStatus


class Transaction(BaseModel):
    """Single transaction model."""

    model_config = ConfigDict(str_strip_whitespace=True)

    transaction_id: str
    merchant_id: str
    merchant_name: str | None = None
    amount: Decimal
    currency: str
    transaction_date: datetime
    status: TransactionStatus
    card_mask: str | None = None
    auth_code: str | None = None
    terminal_id: str | None = None
    payment_system: str | None = None
    rrn: str | None = None
    source: str

    @field_serializer("amount")
    def serialize_decimal(self, value: Decimal) -> str:
        return str(value)


class MismatchDetail(BaseModel):
    """Details of a single field mismatch."""

    field: str
    mismatch_type: MismatchType
    source_value: str
    target_value: str
    difference: str | None = None


class MatchResult(BaseModel):
    """Result of matching two transactions."""

    source_transaction: Transaction
    target_transaction: Transaction | None = None
    status: MatchStatus
    mismatches: list[MismatchDetail] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    matched_by: str
    has_duplicates: bool = False


class ReconciliationMetrics(BaseModel):
    """Aggregated reconciliation metrics."""

    total_source: int
    total_target: int
    matched: int
    mismatched: int
    missing_in_source: int
    missing_in_target: int
    duplicates: int
    match_rate: float = Field(ge=0.0, le=100.0)
    total_amount_source: Decimal
    total_amount_target: Decimal
    amount_difference: Decimal
    mismatches_by_type: dict[MismatchType, int] = Field(default_factory=dict)
    mismatches_by_merchant: dict[str, int] = Field(default_factory=dict)
    processing_time_seconds: float
    skipped_rows: int = 0

    @field_serializer("total_amount_source", "total_amount_target", "amount_difference")
    def serialize_decimal(self, value: Decimal) -> str:
        return str(value)


class AnomalyReport(BaseModel):
    """Detected anomaly report."""

    anomaly_type: str
    description: str
    severity: str
    affected_count: int
    details: dict = Field(default_factory=dict)


class ReconciliationResult(BaseModel):
    """Complete reconciliation result."""

    job_id: str
    created_at: datetime
    metrics: ReconciliationMetrics
    anomalies: list[AnomalyReport] = Field(default_factory=list)
    results: list[MatchResult] = Field(default_factory=list)
    report_path: Path | None = None


class ValidationResult(BaseModel):
    """Result of source validation."""

    is_valid: bool
    error_message: str | None = None
    total_rows: int = 0
    valid_rows: int = 0
    invalid_rows: int = 0
