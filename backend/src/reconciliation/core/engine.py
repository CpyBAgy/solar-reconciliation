"""Reconciliation engine orchestrator."""

import logging
import time
import uuid
from datetime import datetime
from pathlib import Path

from reconciliation.analytics import Aggregator, AnomalyDetector
from reconciliation.core.config import AppConfig
from reconciliation.core.exceptions import ReconciliationError
from reconciliation.core.models import ReconciliationResult
from reconciliation.matching.fuzzy import FuzzyMatcher
from reconciliation.matching.strict import StrictMatcher
from reconciliation.reports import ExcelReportGenerator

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

        aggregator = Aggregator()
        metrics = aggregator.calculate_metrics(
            source_a_transactions, source_b_transactions, match_results, processing_time
        )

        anomaly_detector = AnomalyDetector(self.config.analytics.anomaly_detection)
        anomalies = anomaly_detector.detect(match_results)

        result = ReconciliationResult(
            job_id=job_id,
            created_at=datetime.now(),
            metrics=metrics,
            results=match_results,
            anomalies=anomalies,
            report_path=None,
        )

        report_generator = ExcelReportGenerator(self.config.reports.output_dir)
        report_path = report_generator.generate(result)
        result.report_path = str(report_path)

        logger.info(
            f"Reconciliation job {job_id} completed in {processing_time:.2f}s. "
            f"Match rate: {metrics.match_rate:.2f}%, Anomalies detected: {len(anomalies)}"
        )

        return result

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
