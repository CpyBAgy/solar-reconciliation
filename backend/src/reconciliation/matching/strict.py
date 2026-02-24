"""Strict matching strategy implementation."""

import logging
from collections import defaultdict
from datetime import datetime

from reconciliation.core.config import StrictMatchingConfig
from reconciliation.core.enums import MatchStatus, MismatchType
from reconciliation.core.models import MatchResult, MismatchDetail, Transaction
from reconciliation.matching.base import BaseMatcher

logger = logging.getLogger(__name__)


class StrictMatcher(BaseMatcher):
    """Exact field matching strategy."""

    def __init__(self, config: StrictMatchingConfig):
        self.config = config

    def match(
        self, source_transactions: list[Transaction], target_transactions: list[Transaction]
    ) -> list[MatchResult]:
        """Match transactions using strict equality on key fields."""
        target_index = self._build_index(target_transactions, self.config.key_fields)
        source_keys_index = self._build_multi_index(source_transactions, self.config.key_fields)

        results = []
        matched_target_ids = set()

        for source_txn in source_transactions:
            key = self._build_key(source_txn, self.config.key_fields)
            target_txn = target_index.get(key)
            has_duplicates = len(source_keys_index[key]) > 1

            if target_txn is None:
                mismatches = []
            else:
                mismatches = self._compare_transactions(source_txn, target_txn)
                matched_target_ids.add(id(target_txn))

            status = self._determine_status(target_txn, mismatches)
            confidence = self._calculate_confidence(target_txn, mismatches)

            results.append(
                MatchResult(
                    source_transaction=source_txn,
                    target_transaction=target_txn,
                    status=status,
                    mismatches=mismatches,
                    confidence=confidence,
                    matched_by="strict",
                    has_duplicates=has_duplicates,
                )
            )

        for target_txn in target_transactions:
            if id(target_txn) not in matched_target_ids:
                results.append(
                    MatchResult(
                        source_transaction=target_txn,
                        target_transaction=None,
                        status=MatchStatus.MISSING_IN_SOURCE,
                        confidence=0.0,
                        matched_by="strict",
                        has_duplicates=False,
                    )
                )

        logger.info(
            f"Strict matching completed: {len(source_transactions)} source, "
            f"{len(target_transactions)} target, {len(results)} results"
        )
        return results

    def _build_index(
        self, transactions: list[Transaction], key_fields: list[str]
    ) -> dict[tuple, Transaction]:
        """Build index for fast lookup by key fields."""
        index = {}
        for txn in transactions:
            key = self._build_key(txn, key_fields)
            if key in index:
                logger.warning(f"Duplicate key {key} in target transactions")
            else:
                index[key] = txn
        return index

    def _build_multi_index(
        self, transactions: list[Transaction], key_fields: list[str]
    ) -> dict[tuple, list[Transaction]]:
        """Build multi-value index for duplicate detection."""
        index = defaultdict(list)
        for txn in transactions:
            key = self._build_key(txn, key_fields)
            index[key].append(txn)
        return index

    def _build_key(self, transaction: Transaction, key_fields: list[str]) -> tuple:
        """Build composite key from transaction fields."""
        return tuple(getattr(transaction, field) for field in key_fields)

    def _determine_status(self, target_txn: Transaction | None, mismatches: list) -> MatchStatus:
        """Determine match status based on target presence and mismatches."""
        if target_txn is None:
            return MatchStatus.MISSING_IN_TARGET

        return MatchStatus.MATCHED if not mismatches else MatchStatus.MISMATCHED

    def _calculate_confidence(self, target_txn: Transaction | None, mismatches: list) -> float:
        """Calculate confidence score."""
        if target_txn is None:
            return 0.0

        return 1.0 if not mismatches else 0.5

    def _compare_transactions(
        self, source: Transaction, target: Transaction
    ) -> list[MismatchDetail]:
        """Compare transactions on configured fields."""
        mismatches = []

        for field in self.config.compare_fields:
            source_value = getattr(source, field)
            target_value = getattr(target, field)

            if source_value != target_value:
                mismatch_type, difference = self._determine_mismatch_type(
                    field, source_value, target_value
                )

                mismatches.append(
                    MismatchDetail(
                        field=field,
                        mismatch_type=mismatch_type,
                        source_value=str(source_value),
                        target_value=str(target_value),
                        difference=difference,
                    )
                )

        return mismatches

    def _determine_mismatch_type(
        self, field: str, source_value, target_value
    ) -> tuple[MismatchType, str | None]:
        """Determine mismatch type and calculate difference."""
        if field == "amount":
            diff = abs(source_value - target_value)
            return MismatchType.AMOUNT, str(diff)

        if field == "currency":
            return MismatchType.CURRENCY, None

        if field == "status":
            return MismatchType.STATUS, None

        if field == "transaction_date":
            if isinstance(source_value, datetime) and isinstance(target_value, datetime):
                diff_seconds = abs((source_value - target_value).total_seconds())
                return MismatchType.DATE, f"{diff_seconds}s"
            return MismatchType.DATE, None

        return MismatchType.OTHER, None
