"""Reconciliation engine orchestrator."""

import logging
import time
import uuid
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from reconciliation.core.config import AppConfig
from reconciliation.core.enums import MatchStatus
from reconciliation.core.exceptions import ReconciliationError
from reconciliation.core.models import ReconciliationMetrics, ReconciliationResult
from reconciliation.matching.fuzzy import FuzzyMatcher
from reconciliation.matching.strict import StrictMatcher

logger = logging.getLogger(__name__)


class ReconciliationEngine:
    """Central orchestrator for reconciliation process."""

    def __init__(self, config: AppConfig):
        self.config = config

    def run(
        self, source_a_path: Path, source_b_path: Path, strategy: str = "strict"
    ) -> ReconciliationResult:
        """
        Execute full reconciliation cycle.

        Args:
            source_a_path: Path to first CSV file (processing)
            source_b_path: Path to second CSV file (payment system)
            strategy: Matching strategy ('strict' or 'fuzzy')

        Returns:
            ReconciliationResult with metrics and match results
        """
        start_time = time.time()
        job_id = str(uuid.uuid4())

        logger.info(f"Starting reconciliation job {job_id} with strategy={strategy}")

        source_a_transactions = self._load_transactions(
            source_a_path, self.config.sources.processing
        )
        source_b_transactions = self._load_transactions(
            source_b_path, self.config.sources.payment_system
        )

        logger.info(
            f"Loaded {len(source_a_transactions)} from source A, "
            f"{len(source_b_transactions)} from source B"
        )

        matcher = self._create_matcher(strategy)
        match_results = matcher.match(source_a_transactions, source_b_transactions)

        processing_time = time.time() - start_time
        metrics = self._calculate_metrics(
            source_a_transactions, source_b_transactions, match_results, processing_time
        )

        logger.info(
            f"Reconciliation job {job_id} completed in {processing_time:.2f}s. "
            f"Match rate: {metrics.match_rate:.2f}%"
        )

        return ReconciliationResult(
            job_id=job_id,
            created_at=datetime.now(),
            metrics=metrics,
            results=match_results,
            anomalies=[],
            report_path=None,
        )

    def _load_transactions(self, file_path: Path, source_config):
        """Load transactions from CSV file using adapter."""
        from reconciliation.adapters.csv_adapter import CsvAdapter

        adapter = CsvAdapter(source_config)
        return adapter.read(file_path)

    def _create_matcher(self, strategy: str):
        """Create matcher based on strategy."""
        if strategy == "strict":
            return StrictMatcher(self.config.matching.strict)
        if strategy == "fuzzy":
            return FuzzyMatcher(self.config.matching.fuzzy)
        raise ReconciliationError(f"Unknown matching strategy: {strategy}")

    def _calculate_metrics(
        self, source_a, source_b, match_results, processing_time
    ) -> ReconciliationMetrics:
        """Calculate basic reconciliation metrics."""
        matched = sum(1 for r in match_results if r.status == MatchStatus.MATCHED)
        mismatched = sum(1 for r in match_results if r.status == MatchStatus.MISMATCHED)
        missing_in_source = sum(
            1 for r in match_results if r.status == MatchStatus.MISSING_IN_SOURCE
        )
        missing_in_target = sum(
            1 for r in match_results if r.status == MatchStatus.MISSING_IN_TARGET
        )
        duplicates = sum(1 for r in match_results if r.has_duplicates)

        total_source = len(source_a)
        total_target = len(source_b)

        match_rate = (matched / total_source * 100) if total_source > 0 else 0.0

        total_amount_source = sum(t.amount for t in source_a)
        total_amount_target = sum(t.amount for t in source_b)
        amount_difference = abs(total_amount_source - total_amount_target)

        mismatches_by_type = {}
        for result in match_results:
            for mismatch in result.mismatches:
                mismatch_type = mismatch.mismatch_type
                mismatches_by_type[mismatch_type] = (
                    mismatches_by_type.get(mismatch_type, 0) + 1
                )

        mismatches_by_merchant = {}
        for result in match_results:
            if result.status == MatchStatus.MISMATCHED:
                merchant_id = result.source_transaction.merchant_id
                mismatches_by_merchant[merchant_id] = (
                    mismatches_by_merchant.get(merchant_id, 0) + 1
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
