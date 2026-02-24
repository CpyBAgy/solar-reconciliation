"""Anomaly detection for reconciliation results."""

import logging
from collections import defaultdict
from statistics import mean, stdev

from reconciliation.core.config import AnomalyDetectionConfig
from reconciliation.core.enums import MatchStatus, MismatchType
from reconciliation.core.models import AnomalyReport, MatchResult

logger = logging.getLogger(__name__)


class AnomalyDetector:
    """Detects systematic patterns in reconciliation mismatches."""

    def __init__(self, config: AnomalyDetectionConfig):
        self.config = config

    def detect(self, match_results: list[MatchResult]) -> list[AnomalyReport]:
        """
        Detect anomalies in match results.

        Args:
            match_results: List of match results to analyze

        Returns:
            List of detected anomalies
        """
        if not self.config.enabled:
            logger.info("Anomaly detection is disabled in config")
            return []

        if len(match_results) < self.config.min_transactions:
            logger.info(
                f"Too few transactions ({len(match_results)}) for anomaly detection. "
                f"Minimum: {self.config.min_transactions}"
            )
            return []

        anomalies = []

        anomalies.extend(self._detect_problematic_merchants(match_results))
        anomalies.extend(self._detect_systematic_amount_differences(match_results))
        anomalies.extend(self._detect_temporal_patterns(match_results))
        anomalies.extend(self._detect_problematic_terminals(match_results))

        logger.info(f"Detected {len(anomalies)} anomalies")
        return anomalies

    def _detect_problematic_merchants(
        self, match_results: list[MatchResult]
    ) -> list[AnomalyReport]:
        """Detect merchants with abnormally high mismatch rates."""
        merchant_stats = defaultdict(lambda: {"total": 0, "mismatched": 0})

        for result in match_results:
            merchant_id = result.source_transaction.merchant_id
            merchant_stats[merchant_id]["total"] += 1
            if result.status == MatchStatus.MISMATCHED:
                merchant_stats[merchant_id]["mismatched"] += 1

        mismatch_rates = []
        for stats in merchant_stats.values():
            if stats["total"] > 0:
                rate = stats["mismatched"] / stats["total"]
                mismatch_rates.append(rate)

        if len(mismatch_rates) < 2:
            return []

        avg_rate = mean(mismatch_rates)
        std_rate = stdev(mismatch_rates) if len(mismatch_rates) > 1 else 0
        threshold = avg_rate + self.config.merchant_mismatch_sigma * std_rate

        anomalies = []
        for merchant_id, stats in merchant_stats.items():
            rate = stats["mismatched"] / stats["total"] if stats["total"] > 0 else 0
            if rate > threshold and stats["mismatched"] > 1:
                severity = "high" if rate > threshold * 1.5 else "medium"
                anomalies.append(
                    AnomalyReport(
                        anomaly_type="problematic_merchant",
                        description=f"Merchant {merchant_id} has abnormally high mismatch rate: {rate:.1%}",
                        severity=severity,
                        affected_count=stats["mismatched"],
                        details={
                            "merchant_id": merchant_id,
                            "mismatch_rate": f"{rate:.2%}",
                            "avg_rate": f"{avg_rate:.2%}",
                            "threshold": f"{threshold:.2%}",
                        },
                    )
                )

        return anomalies

    def _detect_systematic_amount_differences(
        self, match_results: list[MatchResult]
    ) -> list[AnomalyReport]:
        """Detect systematic amount differences (same delta across multiple transactions)."""
        merchant_deltas = defaultdict(list)

        for result in match_results:
            if result.status != MatchStatus.MISMATCHED:
                continue

            amount_mismatch = next(
                (m for m in result.mismatches if m.mismatch_type == MismatchType.AMOUNT), None
            )

            if amount_mismatch and result.target_transaction:
                source_amount = result.source_transaction.amount
                target_amount = result.target_transaction.amount
                delta_percent = abs((source_amount - target_amount) / source_amount)

                merchant_id = result.source_transaction.merchant_id
                merchant_deltas[merchant_id].append(float(delta_percent))

        anomalies = []
        for merchant_id, deltas in merchant_deltas.items():
            if len(deltas) < 3:
                continue

            avg_delta = mean(deltas)
            std_delta = stdev(deltas) if len(deltas) > 1 else 0

            if std_delta < self.config.systematic_amount_diff_threshold and avg_delta > 0.001:
                severity = "high" if avg_delta > 0.05 else "medium"
                anomalies.append(
                    AnomalyReport(
                        anomaly_type="systematic_amount_difference",
                        description=f"Merchant {merchant_id} has systematic amount difference: {avg_delta:.2%}",
                        severity=severity,
                        affected_count=len(deltas),
                        details={
                            "merchant_id": merchant_id,
                            "avg_delta_percent": f"{avg_delta:.4%}",
                            "std_delta": f"{std_delta:.6f}",
                        },
                    )
                )

        return anomalies

    def _detect_temporal_patterns(self, match_results: list[MatchResult]) -> list[AnomalyReport]:
        """Detect time-based patterns in mismatches."""
        hourly_mismatches = defaultdict(int)
        hourly_total = defaultdict(int)

        for result in match_results:
            hour = result.source_transaction.transaction_date.hour
            hourly_total[hour] += 1
            if result.status == MatchStatus.MISMATCHED:
                hourly_mismatches[hour] += 1

        if not hourly_total:
            return []

        anomalies = []
        for hour, mismatch_count in hourly_mismatches.items():
            total = hourly_total[hour]
            rate = mismatch_count / total if total > 0 else 0

            if rate > 0.5 and mismatch_count >= 5:
                anomalies.append(
                    AnomalyReport(
                        anomaly_type="temporal_pattern",
                        description=f"High mismatch rate during hour {hour}:00-{hour}:59: {rate:.1%}",
                        severity="medium",
                        affected_count=mismatch_count,
                        details={"hour": hour, "mismatch_rate": f"{rate:.2%}"},
                    )
                )

        return anomalies

    def _detect_problematic_terminals(
        self, match_results: list[MatchResult]
    ) -> list[AnomalyReport]:
        """Detect terminals with high mismatch rates."""
        terminal_stats = defaultdict(lambda: {"total": 0, "mismatched": 0})

        for result in match_results:
            terminal_id = result.source_transaction.terminal_id
            if not terminal_id:
                continue

            terminal_stats[terminal_id]["total"] += 1
            if result.status == MatchStatus.MISMATCHED:
                terminal_stats[terminal_id]["mismatched"] += 1

        anomalies = []
        for terminal_id, stats in terminal_stats.items():
            if stats["total"] < 5:
                continue

            rate = stats["mismatched"] / stats["total"]
            if rate > 0.3 and stats["mismatched"] >= 3:
                severity = "high" if rate > 0.7 else "medium"
                anomalies.append(
                    AnomalyReport(
                        anomaly_type="problematic_terminal",
                        description=f"Terminal {terminal_id} has high mismatch rate: {rate:.1%}",
                        severity=severity,
                        affected_count=stats["mismatched"],
                        details={
                            "terminal_id": terminal_id,
                            "mismatch_rate": f"{rate:.2%}",
                            "total_transactions": stats["total"],
                        },
                    )
                )

        return anomalies
