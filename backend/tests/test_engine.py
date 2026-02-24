"""Tests for ReconciliationEngine."""

from pathlib import Path

import pytest

from reconciliation.core import ReconciliationEngine
from reconciliation.core.enums import MatchStatus
from reconciliation.core.exceptions import ReconciliationError


def test_engine_run_strict_strategy(app_config, tmp_path):
    """Test engine with strict matching strategy."""
    app_config.reports.output_dir = str(tmp_path)
    engine = ReconciliationEngine(app_config)

    processing_csv = Path(__file__).parent / "fixtures" / "source_processing.csv"
    payment_csv = Path(__file__).parent / "fixtures" / "source_payment_system.csv"

    result = engine.run(processing_csv, payment_csv, strategy="strict")

    assert result.job_id is not None
    assert result.created_at is not None
    assert result.metrics.total_source == 5
    assert result.metrics.total_target == 4
    assert result.metrics.matched == 4
    assert result.metrics.missing_in_target == 1
    assert result.metrics.match_rate == 80.0
    assert len(result.results) == 5


def test_engine_run_fuzzy_strategy(app_config, tmp_path):
    """Test engine with fuzzy matching strategy."""
    app_config.reports.output_dir = str(tmp_path)
    engine = ReconciliationEngine(app_config)

    processing_csv = Path(__file__).parent / "fixtures" / "source_processing.csv"
    payment_csv = Path(__file__).parent / "fixtures" / "source_payment_system.csv"

    result = engine.run(processing_csv, payment_csv, strategy="fuzzy")

    assert result.job_id is not None
    assert result.metrics.total_source == 5
    assert result.metrics.total_target == 4
    assert result.metrics.matched >= 4
    assert len(result.results) == 5


def test_engine_unknown_strategy(app_config):
    """Test engine with unknown matching strategy."""
    engine = ReconciliationEngine(app_config)

    processing_csv = Path(__file__).parent / "fixtures" / "source_processing.csv"
    payment_csv = Path(__file__).parent / "fixtures" / "source_payment_system.csv"

    with pytest.raises(ReconciliationError, match="Unknown matching strategy"):
        engine.run(processing_csv, payment_csv, strategy="unknown")


def test_engine_metrics_calculation(app_config, tmp_path):
    """Test that engine correctly calculates metrics."""
    app_config.reports.output_dir = str(tmp_path)
    engine = ReconciliationEngine(app_config)

    processing_csv = Path(__file__).parent / "fixtures" / "source_processing.csv"
    payment_csv = Path(__file__).parent / "fixtures" / "source_payment_system.csv"

    result = engine.run(processing_csv, payment_csv, strategy="strict")

    metrics = result.metrics
    assert metrics.total_source > 0
    assert metrics.total_target > 0
    assert metrics.matched + metrics.mismatched + metrics.missing_in_target == metrics.total_source
    assert metrics.match_rate >= 0.0
    assert metrics.match_rate <= 100.0
    assert metrics.processing_time_seconds > 0


def test_engine_result_structure(app_config, tmp_path):
    """Test that engine returns correct result structure."""
    app_config.reports.output_dir = str(tmp_path)
    engine = ReconciliationEngine(app_config)

    processing_csv = Path(__file__).parent / "fixtures" / "source_processing.csv"
    payment_csv = Path(__file__).parent / "fixtures" / "source_payment_system.csv"

    result = engine.run(processing_csv, payment_csv, strategy="strict")

    assert hasattr(result, "job_id")
    assert hasattr(result, "created_at")
    assert hasattr(result, "metrics")
    assert hasattr(result, "results")
    assert hasattr(result, "anomalies")
    assert hasattr(result, "report_path")

    assert isinstance(result.results, list)
    assert all(r.status in MatchStatus for r in result.results)


def test_engine_mismatches_by_type(app_config, tmp_path):
    """Test that engine tracks mismatches by type."""
    app_config.reports.output_dir = str(tmp_path)
    engine = ReconciliationEngine(app_config)

    processing_csv = Path(__file__).parent / "fixtures" / "source_processing.csv"
    payment_csv = Path(__file__).parent / "fixtures" / "source_payment_system.csv"

    result = engine.run(processing_csv, payment_csv, strategy="strict")

    assert isinstance(result.metrics.mismatches_by_type, dict)
    assert isinstance(result.metrics.mismatches_by_merchant, dict)
