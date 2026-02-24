"""Metrics aggregation for reconciliation results."""

import logging
from decimal import Decimal

from reconciliation.core.enums import MatchStatus
from reconciliation.core.models import MatchResult, ReconciliationMetrics, Transaction

logger = logging.getLogger(__name__)


class Aggregator:
    """Aggregates match results into reconciliation metrics."""

    def calculate_metrics(
        self,
        source_transactions: list[Transaction],
        target_transactions: list[Transaction],
        match_results: list[MatchResult],
        processing_time: float,
    ) -> ReconciliationMetrics:
        """
        Calculate comprehensive reconciliation metrics.

        Args:
            source_transactions: Source transaction list
            target_transactions: Target transaction list
            match_results: List of match results
            processing_time: Processing time in seconds

        Returns:
            ReconciliationMetrics with aggregated data
        """
        matched = sum(1 for r in match_results if r.status == MatchStatus.MATCHED)
        mismatched = sum(1 for r in match_results if r.status == MatchStatus.MISMATCHED)
        missing_in_source = sum(
            1 for r in match_results if r.status == MatchStatus.MISSING_IN_SOURCE
        )
        missing_in_target = sum(
            1 for r in match_results if r.status == MatchStatus.MISSING_IN_TARGET
        )
        duplicates = sum(1 for r in match_results if r.has_duplicates)

        total_source = len(source_transactions)
        total_target = len(target_transactions)

        match_rate = (matched / total_source * 100) if total_source > 0 else 0.0

        total_amount_source = sum(t.amount for t in source_transactions)
        total_amount_target = sum(t.amount for t in target_transactions)
        amount_difference = abs(total_amount_source - total_amount_target)

        mismatches_by_type = self._aggregate_by_type(match_results)
        mismatches_by_merchant = self._aggregate_by_merchant(match_results)

        logger.info(
            f"Metrics calculated: {matched}/{total_source} matched ({match_rate:.1f}%), "
            f"{len(mismatches_by_type)} mismatch types, "
            f"{len(mismatches_by_merchant)} merchants affected"
        )

        return ReconciliationMetrics(
            total_source=total_source,
            total_target=total_target,
            matched=matched,
            mismatched=mismatched,
            missing_in_source=missing_in_source,
            missing_in_target=missing_in_target,
            duplicates=duplicates,
            match_rate=match_rate,
            total_amount_source=Decimal(str(total_amount_source)),
            total_amount_target=Decimal(str(total_amount_target)),
            amount_difference=Decimal(str(amount_difference)),
            mismatches_by_type=mismatches_by_type,
            mismatches_by_merchant=mismatches_by_merchant,
            processing_time_seconds=processing_time,
        )

    def _aggregate_by_type(self, match_results: list[MatchResult]) -> dict:
        """Aggregate mismatches by type."""
        mismatches_by_type = {}
        for result in match_results:
            for mismatch in result.mismatches:
                mismatch_type = mismatch.mismatch_type
                mismatches_by_type[mismatch_type] = (
                    mismatches_by_type.get(mismatch_type, 0) + 1
                )
        return mismatches_by_type

    def _aggregate_by_merchant(self, match_results: list[MatchResult]) -> dict[str, int]:
        """Aggregate mismatches by merchant_id."""
        mismatches_by_merchant = {}
        for result in match_results:
            if result.status == MatchStatus.MISMATCHED:
                merchant_id = result.source_transaction.merchant_id
                mismatches_by_merchant[merchant_id] = (
                    mismatches_by_merchant.get(merchant_id, 0) + 1
                )
        return mismatches_by_merchant
