"""Fuzzy matching strategy implementation."""

import logging
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from reconciliation.core.config import FuzzyMatchingConfig
from reconciliation.core.enums import MatchStatus, MismatchType
from reconciliation.core.models import MatchResult, MismatchDetail, Transaction

from .base import BaseMatcher

logger = logging.getLogger(__name__)


class FuzzyMatcher(BaseMatcher):
    """Fuzzy matching with tolerances and fallback keys."""

    def __init__(self, config: FuzzyMatchingConfig):
        self.config = config

    def match(
        self, source_transactions: list[Transaction], target_transactions: list[Transaction]
    ) -> list[MatchResult]:
        """Match transactions using fuzzy logic with tolerances."""
        primary_index = self._build_index(target_transactions, self.config.key_fields)
        fallback_indices = {
            key: self._build_index(target_transactions, [key]) for key in self.config.fallback_keys
        }
        source_keys_index = self._build_multi_index(source_transactions, self.config.key_fields)

        results = []
        matched_target_ids = set()

        for source_txn in source_transactions:
            primary_key = self._build_key(source_txn, self.config.key_fields)
            has_duplicates = len(source_keys_index[primary_key]) > 1

            target_txn, matched_by = self._find_match(
                source_txn, primary_index, fallback_indices, matched_target_ids
            )

            if target_txn is None:
                results.append(
                    MatchResult(
                        source_transaction=source_txn,
                        target_transaction=None,
                        status=MatchStatus.MISSING_IN_TARGET,
                        confidence=0.0,
                        matched_by="fuzzy",
                        has_duplicates=has_duplicates,
                    )
                )
            else:
                mismatches, confidence = self._compare_with_tolerance(source_txn, target_txn)

                if confidence < self.config.confidence_threshold:
                    results.append(
                        MatchResult(
                            source_transaction=source_txn,
                            target_transaction=target_txn,
                            status=MatchStatus.MISMATCHED,
                            mismatches=mismatches,
                            confidence=confidence,
                            matched_by=f"fuzzy:{matched_by}",
                            has_duplicates=has_duplicates,
                        )
                    )
                else:
                    status = MatchStatus.MATCHED if not mismatches else MatchStatus.MISMATCHED
                    results.append(
                        MatchResult(
                            source_transaction=source_txn,
                            target_transaction=target_txn,
                            status=status,
                            mismatches=mismatches,
                            confidence=confidence,
                            matched_by=f"fuzzy:{matched_by}",
                            has_duplicates=has_duplicates,
                        )
                    )

                matched_target_ids.add(id(target_txn))

        for target_txn in target_transactions:
            if id(target_txn) not in matched_target_ids:
                results.append(
                    MatchResult(
                        source_transaction=target_txn,
                        target_transaction=None,
                        status=MatchStatus.MISSING_IN_SOURCE,
                        confidence=0.0,
                        matched_by="fuzzy",
                        has_duplicates=False,
                    )
                )

        logger.info(
            f"Fuzzy matching completed: {len(source_transactions)} source, "
            f"{len(target_transactions)} target, {len(results)} results"
        )
        return results

    def _find_match(
        self,
        source_txn: Transaction,
        primary_index: dict,
        fallback_indices: dict,
        matched_target_ids: set,
    ) -> tuple[Transaction | None, str]:
        """Try to find match using primary key, then fallback keys."""
        primary_key = self._build_key(source_txn, self.config.key_fields)
        target = primary_index.get(primary_key)

        if target and id(target) not in matched_target_ids:
            return target, "primary"

        for fallback_field in self.config.fallback_keys:
            fallback_value = getattr(source_txn, fallback_field, None)
            if fallback_value:
                fallback_key = (fallback_value,)
                target = fallback_indices[fallback_field].get(fallback_key)
                if target and id(target) not in matched_target_ids:
                    return target, fallback_field

        return None, "none"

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

    def _compare_with_tolerance(
        self, source: Transaction, target: Transaction
    ) -> tuple[list[MismatchDetail], float]:
        """Compare transactions with tolerances and calculate confidence."""
        mismatches = []
        total_fields = len(self.config.compare_fields)
        exact_matches = 0
        tolerance_matches = 0

        for field in self.config.compare_fields:
            source_value = getattr(source, field)
            target_value = getattr(target, field)

            if source_value == target_value:
                exact_matches += 1
            elif self._within_tolerance(field, source_value, target_value):
                tolerance_matches += 1
            else:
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

        if total_fields == 0:
            confidence = 1.0
        else:
            confidence = (exact_matches + tolerance_matches * 0.8) / total_fields

        return mismatches, confidence

    def _within_tolerance(self, field: str, source_value, target_value) -> bool:
        """Check if values are within configured tolerance."""
        if field == "amount" and isinstance(source_value, Decimal) and isinstance(target_value, Decimal):
            tolerance = Decimal(str(self.config.tolerances.get("amount_abs", 0.01)))
            return abs(source_value - target_value) <= tolerance

        if field == "transaction_date" and isinstance(source_value, datetime) and isinstance(target_value, datetime):
            tolerance_seconds = self.config.tolerances.get("date_seconds", 60)
            diff_seconds = abs((source_value - target_value).total_seconds())
            return diff_seconds <= tolerance_seconds

        return False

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
