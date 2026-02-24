"""Tests for ExcelReportGenerator."""

from datetime import datetime
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from reconciliation.core.enums import MatchStatus, MismatchType
from reconciliation.core.models import (
    AnomalyReport,
    MismatchDetail,
    ReconciliationMetrics,
    ReconciliationResult,
)
from reconciliation.reports import ExcelReportGenerator


@pytest.fixture
def sample_result(make_transaction, make_match_result):
    """Create sample reconciliation result for testing."""
    source_txns = [
        make_transaction(transaction_id="TXN001", merchant_id="M001", amount=Decimal("1000")),
        make_transaction(transaction_id="TXN002", merchant_id="M001", amount=Decimal("2000")),
        make_transaction(transaction_id="TXN003", merchant_id="M002", amount=Decimal("1500")),
    ]

    target_txns = [
        make_transaction(
            transaction_id="TXN001",
            merchant_id="M001",
            amount=Decimal("1100"),
            source="source2",
        ),
        make_transaction(
            transaction_id="TXN002",
            merchant_id="M001",
            amount=Decimal("2000"),
            source="source2",
        ),
    ]

    match_results = [
        make_match_result(
            source_transaction=source_txns[0],
            target_transaction=target_txns[0],
            status=MatchStatus.MISMATCHED,
            mismatches=[
                MismatchDetail(
                    field="amount",
                    mismatch_type=MismatchType.AMOUNT,
                    source_value="1000",
                    target_value="1100",
                    difference="100",
                )
            ],
        ),
        make_match_result(
            source_transaction=source_txns[1], target_transaction=target_txns[1]
        ),
        make_match_result(
            source_transaction=source_txns[2],
            target_transaction=None,
            status=MatchStatus.MISSING_IN_TARGET,
            confidence=0.0,
        ),
    ]

    metrics = ReconciliationMetrics(
        total_source=3,
        total_target=2,
        matched=1,
        mismatched=1,
        missing_in_source=0,
        missing_in_target=1,
        duplicates=0,
        match_rate=33.33,
        total_amount_source=Decimal("4500"),
        total_amount_target=Decimal("3100"),
        amount_difference=Decimal("1400"),
        mismatches_by_type={MismatchType.AMOUNT: 1},
        mismatches_by_merchant={"M001": 1},
        processing_time_seconds=0.5,
    )

    anomalies = [
        AnomalyReport(
            anomaly_type="problematic_merchant",
            description="Merchant M001 has high mismatch rate",
            severity="high",
            affected_count=1,
            details={"merchant_id": "M001", "rate": "50%"},
        )
    ]

    return ReconciliationResult(
        job_id="test-job-123",
        created_at=datetime(2026, 2, 24, 12, 0, 0),
        metrics=metrics,
        results=match_results,
        anomalies=anomalies,
        report_path=None,
    )


def test_excel_generator_creates_file(sample_result, tmp_path):
    """Test that Excel file is created."""
    generator = ExcelReportGenerator(tmp_path)

    filepath = generator.generate(sample_result)

    assert filepath.exists()
    assert filepath.suffix == ".xlsx"
    assert filepath.parent == tmp_path


def test_excel_generator_has_all_sheets(sample_result, tmp_path):
    """Test that all 5 sheets are present."""
    generator = ExcelReportGenerator(tmp_path)
    filepath = generator.generate(sample_result)

    wb = load_workbook(filepath)
    sheet_names = wb.sheetnames

    assert "Сводка" in sheet_names
    assert "Расхождения" in sheet_names
    assert "Отсутствующие" in sheet_names
    assert "Аномалии" in sheet_names
    assert "По мерчантам" in sheet_names


def test_summary_sheet_content(sample_result, tmp_path):
    """Test summary sheet contains correct data."""
    generator = ExcelReportGenerator(tmp_path)
    filepath = generator.generate(sample_result)

    wb = load_workbook(filepath)
    ws = wb["Сводка"]

    assert ws["A1"].value == "Отчёт по реконсиляции"

    found_job_id = False
    for row in ws.iter_rows(min_row=3, max_row=10, min_col=1, max_col=2):
        if row[0].value == "ID задачи:":
            assert row[1].value == "test-job-123"
            found_job_id = True
            break

    assert found_job_id


def test_mismatches_sheet_content(sample_result, tmp_path):
    """Test mismatches sheet contains correct data."""
    generator = ExcelReportGenerator(tmp_path)
    filepath = generator.generate(sample_result)

    wb = load_workbook(filepath)
    ws = wb["Расхождения"]

    assert ws["A1"].value == "ID транзакции"
    assert ws["B1"].value == "Мерчант"
    assert ws["A2"].value == "TXN001"
    assert ws["B2"].value == "M001"


def test_missing_sheet_content(sample_result, tmp_path):
    """Test missing sheet contains correct data."""
    generator = ExcelReportGenerator(tmp_path)
    filepath = generator.generate(sample_result)

    wb = load_workbook(filepath)
    ws = wb["Отсутствующие"]

    assert ws["A1"].value == "ID транзакции"
    assert ws["F1"].value == "Отсутствует в"
    assert ws["A2"].value == "TXN003"
    assert ws["F2"].value == "B"


def test_anomalies_sheet_content(sample_result, tmp_path):
    """Test anomalies sheet contains correct data."""
    generator = ExcelReportGenerator(tmp_path)
    filepath = generator.generate(sample_result)

    wb = load_workbook(filepath)
    ws = wb["Аномалии"]

    assert ws["A1"].value == "Тип"
    assert ws["C1"].value == "Уровень"
    assert ws["A2"].value == "problematic_merchant"
    assert ws["C2"].value == "high"


def test_by_merchant_sheet_content(sample_result, tmp_path):
    """Test by merchant sheet contains correct data."""
    generator = ExcelReportGenerator(tmp_path)
    filepath = generator.generate(sample_result)

    wb = load_workbook(filepath)
    ws = wb["По мерчантам"]

    assert ws["A1"].value == "Мерчант"
    assert ws["B1"].value == "Всего транзакций"

    merchants = {ws[f"A{row}"].value for row in range(2, 4)}
    assert "M001" in merchants
    assert "M002" in merchants


def test_excel_generator_empty_anomalies(make_transaction, make_match_result, tmp_path):
    """Test report generation with no anomalies."""
    match_results = [
        make_match_result(
            source_transaction=make_transaction(),
            target_transaction=make_transaction(source="source2"),
        )
    ]

    metrics = ReconciliationMetrics(
        total_source=1,
        total_target=1,
        matched=1,
        mismatched=0,
        missing_in_source=0,
        missing_in_target=0,
        duplicates=0,
        match_rate=100.0,
        total_amount_source=Decimal("1000"),
        total_amount_target=Decimal("1000"),
        amount_difference=Decimal("0"),
        mismatches_by_type={},
        mismatches_by_merchant={},
        processing_time_seconds=0.1,
    )

    result = ReconciliationResult(
        job_id="test-job-empty",
        created_at=datetime.now(),
        metrics=metrics,
        results=match_results,
        anomalies=[],
        report_path=None,
    )

    generator = ExcelReportGenerator(tmp_path)
    filepath = generator.generate(result)

    wb = load_workbook(filepath)
    ws = wb["Аномалии"]

    assert ws["A1"].value == "Тип"
    assert ws["A2"].value is None


def test_filename_format(sample_result, tmp_path):
    """Test that filename has correct format."""
    generator = ExcelReportGenerator(tmp_path)
    filepath = generator.generate(sample_result)

    filename = filepath.name
    assert filename.startswith("reconciliation_test-job")
    assert filename.endswith(".xlsx")
