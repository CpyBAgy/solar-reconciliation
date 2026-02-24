"""Tests for AnomalyDetector."""

from datetime import datetime
from decimal import Decimal

from reconciliation.analytics import AnomalyDetector
from reconciliation.core.config import AnomalyDetectionConfig
from reconciliation.core.enums import MatchStatus, MismatchType
from reconciliation.core.models import MismatchDetail


def test_anomaly_detector_disabled(make_match_result):
    """Test that no anomalies are detected when disabled."""
    config = AnomalyDetectionConfig(enabled=False)
    detector = AnomalyDetector(config)

    match_results = [make_match_result() for _ in range(10)]
    anomalies = detector.detect(match_results)

    assert anomalies == []


def test_anomaly_detector_too_few_transactions(make_match_result):
    """Test that no anomalies are detected with too few transactions."""
    config = AnomalyDetectionConfig(enabled=True, min_transactions=100)
    detector = AnomalyDetector(config)

    match_results = [make_match_result() for _ in range(10)]
    anomalies = detector.detect(match_results)

    assert anomalies == []


def test_detect_problematic_merchants(make_transaction, make_match_result):
    """Test detection of merchants with high mismatch rates."""
    config = AnomalyDetectionConfig(
        enabled=True,
        min_transactions=10,
        merchant_mismatch_sigma=2.0,
    )
    detector = AnomalyDetector(config)

    # Create baseline with multiple merchants with normal mismatch rates (5-10%)
    match_results = []

    # Create 5 normal merchants with ~5% mismatch rate
    for merchant_idx in range(5):
        merchant_id = f"NORMAL_M{merchant_idx:03d}"
        # 1 mismatch out of 20 = 5%
        for i in range(1):
            match_results.append(
                make_match_result(
                    source_transaction=make_transaction(
                        merchant_id=merchant_id, transaction_id=f"TXN_{merchant_id}_{i}"
                    ),
                    status=MatchStatus.MISMATCHED,
                )
            )
        for i in range(19):
            match_results.append(
                make_match_result(
                    source_transaction=make_transaction(
                        merchant_id=merchant_id, transaction_id=f"TXN_{merchant_id}_OK_{i}"
                    ),
                    status=MatchStatus.MATCHED,
                )
            )

    # Add problematic merchant with 80% mismatch rate (clearly an outlier)
    for i in range(16):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    merchant_id="BAD_MERCHANT", transaction_id=f"TXN_BAD_{i}"
                ),
                status=MatchStatus.MISMATCHED,
            )
        )
    for i in range(4):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    merchant_id="BAD_MERCHANT", transaction_id=f"TXN_BAD_OK_{i}"
                ),
                status=MatchStatus.MATCHED,
            )
        )

    anomalies = detector.detect(match_results)

    # Should detect BAD_MERCHANT as problematic
    problematic_merchant_anomalies = [
        a for a in anomalies if a.anomaly_type == "problematic_merchant"
    ]
    assert len(problematic_merchant_anomalies) > 0
    assert problematic_merchant_anomalies[0].details["merchant_id"] == "BAD_MERCHANT"
    assert problematic_merchant_anomalies[0].affected_count == 16


def test_detect_systematic_amount_differences(make_transaction, make_match_result):
    """Test detection of systematic amount differences."""
    config = AnomalyDetectionConfig(
        enabled=True,
        min_transactions=10,
        systematic_amount_diff_threshold=0.01,
    )
    detector = AnomalyDetector(config)

    # Create merchant with consistent 5% amount difference
    match_results = []
    for i in range(5):
        source_amount = Decimal("1000")
        target_amount = Decimal("1050")  # Exactly 5% more

        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    merchant_id="M001",
                    transaction_id=f"TXN{i}",
                    amount=source_amount,
                ),
                target_transaction=make_transaction(
                    merchant_id="M001",
                    transaction_id=f"TXN{i}",
                    amount=target_amount,
                    source="source2",
                ),
                status=MatchStatus.MISMATCHED,
                mismatches=[
                    MismatchDetail(
                        field="amount",
                        mismatch_type=MismatchType.AMOUNT,
                        source_value=str(source_amount),
                        target_value=str(target_amount),
                        difference=str(target_amount - source_amount),
                    )
                ],
            )
        )

    # Add some normal transactions
    for i in range(10):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(transaction_id=f"NORMAL{i}"),
                status=MatchStatus.MATCHED,
            )
        )

    anomalies = detector.detect(match_results)

    systematic_anomalies = [
        a for a in anomalies if a.anomaly_type == "systematic_amount_difference"
    ]
    assert len(systematic_anomalies) > 0
    assert systematic_anomalies[0].details["merchant_id"] == "M001"
    assert systematic_anomalies[0].affected_count == 5


def test_detect_temporal_patterns(make_transaction, make_match_result):
    """Test detection of time-based mismatch patterns."""
    config = AnomalyDetectionConfig(enabled=True, min_transactions=10)
    detector = AnomalyDetector(config)

    match_results = []

    # Create 10 mismatches at hour 14 (2 PM)
    for i in range(10):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    transaction_id=f"TXN_14_{i}",
                    transaction_date=datetime(2026, 2, 24, 14, i, 0),
                ),
                status=MatchStatus.MISMATCHED,
            )
        )

    # Create 10 successful matches at hour 10
    for i in range(10):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    transaction_id=f"TXN_10_{i}",
                    transaction_date=datetime(2026, 2, 24, 10, i, 0),
                ),
                status=MatchStatus.MATCHED,
            )
        )

    anomalies = detector.detect(match_results)

    temporal_anomalies = [a for a in anomalies if a.anomaly_type == "temporal_pattern"]
    assert len(temporal_anomalies) > 0
    assert temporal_anomalies[0].details["hour"] == 14
    assert temporal_anomalies[0].affected_count == 10


def test_detect_problematic_terminals(make_transaction, make_match_result):
    """Test detection of terminals with high mismatch rates."""
    config = AnomalyDetectionConfig(enabled=True, min_transactions=10)
    detector = AnomalyDetector(config)

    match_results = []

    # Terminal T001: 8 mismatches out of 10 (80% mismatch rate) - should be "high" severity
    for i in range(8):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    transaction_id=f"TXN_T001_{i}", terminal_id="T001"
                ),
                status=MatchStatus.MISMATCHED,
            )
        )
    for i in range(2):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    transaction_id=f"TXN_T001_OK_{i}", terminal_id="T001"
                ),
                status=MatchStatus.MATCHED,
            )
        )

    # Terminal T002: 1 mismatch out of 10 (10% mismatch rate)
    for i in range(1):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    transaction_id=f"TXN_T002_{i}", terminal_id="T002"
                ),
                status=MatchStatus.MISMATCHED,
            )
        )
    for i in range(9):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    transaction_id=f"TXN_T002_OK_{i}", terminal_id="T002"
                ),
                status=MatchStatus.MATCHED,
            )
        )

    anomalies = detector.detect(match_results)

    terminal_anomalies = [
        a for a in anomalies if a.anomaly_type == "problematic_terminal"
    ]
    assert len(terminal_anomalies) > 0
    assert terminal_anomalies[0].details["terminal_id"] == "T001"
    assert terminal_anomalies[0].affected_count == 8
    assert terminal_anomalies[0].severity == "high"


def test_no_anomalies_detected(make_match_result):
    """Test that no anomalies are detected when everything is normal."""
    config = AnomalyDetectionConfig(enabled=True, min_transactions=10)
    detector = AnomalyDetector(config)

    # Create 20 perfectly matched transactions
    match_results = [
        make_match_result(status=MatchStatus.MATCHED) for _ in range(20)
    ]

    anomalies = detector.detect(match_results)

    assert anomalies == []


def test_multiple_anomaly_types_detected(make_transaction, make_match_result):
    """Test that multiple anomaly types can be detected simultaneously."""
    config = AnomalyDetectionConfig(
        enabled=True,
        min_transactions=10,
        merchant_mismatch_sigma=1.5,
    )
    detector = AnomalyDetector(config)

    match_results = []

    # Create baseline with 5 normal merchants (~5% mismatch rate each)
    for merchant_idx in range(5):
        merchant_id = f"NORMAL_M{merchant_idx:03d}"
        for i in range(1):
            match_results.append(
                make_match_result(
                    source_transaction=make_transaction(
                        merchant_id=merchant_id, transaction_id=f"TXN_{merchant_id}_{i}"
                    ),
                    status=MatchStatus.MISMATCHED,
                )
            )
        for i in range(19):
            match_results.append(
                make_match_result(
                    source_transaction=make_transaction(
                        merchant_id=merchant_id,
                        transaction_id=f"TXN_{merchant_id}_OK_{i}",
                    ),
                    status=MatchStatus.MATCHED,
                )
            )

    # Problematic merchant with very high mismatch rate
    for i in range(18):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    merchant_id="BAD_MERCHANT",
                    transaction_id=f"TXN_BAD_{i}",
                ),
                status=MatchStatus.MISMATCHED,
            )
        )
    for i in range(2):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    merchant_id="BAD_MERCHANT",
                    transaction_id=f"TXN_BAD_OK_{i}",
                ),
                status=MatchStatus.MATCHED,
            )
        )

    # Problematic terminal with high mismatch rate
    for i in range(8):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    merchant_id="M_TERMINAL",
                    transaction_id=f"TXN_TERMINAL_{i}",
                    terminal_id="BAD_TERMINAL",
                ),
                status=MatchStatus.MISMATCHED,
            )
        )
    for i in range(2):
        match_results.append(
            make_match_result(
                source_transaction=make_transaction(
                    merchant_id="M_TERMINAL",
                    transaction_id=f"TXN_TERMINAL_OK_{i}",
                    terminal_id="BAD_TERMINAL",
                ),
                status=MatchStatus.MATCHED,
            )
        )

    anomalies = detector.detect(match_results)

    # Should detect both problematic merchant and problematic terminal
    anomaly_types = {a.anomaly_type for a in anomalies}
    assert "problematic_merchant" in anomaly_types
    assert "problematic_terminal" in anomaly_types
