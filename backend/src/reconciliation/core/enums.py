"""Enumerations for reconciliation module."""

from enum import StrEnum


class TransactionStatus(StrEnum):
    """Transaction status."""

    APPROVED = "approved"
    DECLINED = "declined"
    REFUND = "refund"
    CHARGEBACK = "chargeback"
    PENDING = "pending"
    REVERSED = "reversed"


class MatchStatus(StrEnum):
    """Match result status."""

    MATCHED = "matched"
    MISMATCHED = "mismatched"
    MISSING_IN_SOURCE = "missing_in_source"
    MISSING_IN_TARGET = "missing_in_target"
    DUPLICATE = "duplicate"


class MismatchType(StrEnum):
    """Type of mismatch between transactions."""

    AMOUNT = "amount"
    STATUS = "status"
    DATE = "date"
    CURRENCY = "currency"
    MULTIPLE = "multiple"
