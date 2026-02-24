"""Tests for FastAPI application."""

import io
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from reconciliation.api.main import app
from reconciliation.database.models import ReconciliationJob


@pytest.fixture
def sample_csv_a():
    """Sample CSV file for source A."""
    content = """ID операции;Код ТСП;Наименование ТСП;Сумма;Валюта;Дата операции;Статус;Номер карты;Код авторизации;RRN
TXN001;M001;Магазин А;100.50;RUB;24.02.2026 12:00:00;Одобрена;4111****1111;AUTH001;RRN001
TXN002;M002;Магазин Б;250.00;RUB;24.02.2026 13:00:00;Одобрена;5555****4444;AUTH002;RRN002
TXN003;M003;Магазин В;75.25;RUB;24.02.2026 14:00:00;Одобрена;3782****0005;AUTH003;RRN003
"""
    return io.BytesIO(content.encode())


@pytest.fixture
def sample_csv_b():
    """Sample CSV file for source B (payment system)."""
    content = """txn_id,mid,merchant,amount,currency,timestamp,status,auth_code,rrn
TXN001,M001,Магазин А,100.50,RUB,2026-02-24 12:00:00,approved,AUTH001,RRN001
TXN002,M002,Магазин Б,250.00,RUB,2026-02-24 13:00:00,approved,AUTH002,RRN002
TXN003,M003,Магазин В,75.25,RUB,2026-02-24 14:00:00,approved,AUTH003,RRN003
"""
    return io.BytesIO(content.encode())


@pytest.fixture
async def client(tmp_path, app_config, monkeypatch):
    """Create test client with mocked dependencies."""
    app_config.reports.output_dir = str(tmp_path / "reports")

    mock_db = MagicMock()
    mock_session = AsyncMock()
    mock_db.get_session.return_value = mock_session

    monkeypatch.setattr("reconciliation.api.main.config", app_config)
    monkeypatch.setattr("reconciliation.api.main.db", mock_db)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_check(client):
    """Test health check endpoint."""
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "1.0.0"


@pytest.mark.asyncio
async def test_reconcile_strict(client, sample_csv_a, sample_csv_b, monkeypatch):
    """Test reconciliation with strict strategy."""
    mock_save = AsyncMock()
    monkeypatch.setattr("reconciliation.api.main.ReconciliationRepository.save", mock_save)

    files = {
        "source_a": ("source_a.csv", sample_csv_a, "text/csv"),
        "source_b": ("source_b.csv", sample_csv_b, "text/csv"),
    }

    response = await client.post("/api/v1/reconcile?strategy=strict", files=files)
    assert response.status_code == 200

    data = response.json()
    assert "job_id" in data
    assert "created_at" in data
    assert "metrics" in data
    assert "anomalies_count" in data
    assert data["metrics"]["total_source"] == 3
    assert data["metrics"]["total_target"] == 3
    assert data["metrics"]["matched"] == 3
    assert mock_save.called


@pytest.mark.asyncio
async def test_reconcile_fuzzy(client, sample_csv_a, sample_csv_b, monkeypatch):
    """Test reconciliation with fuzzy strategy."""
    mock_save = AsyncMock()
    monkeypatch.setattr("reconciliation.api.main.ReconciliationRepository.save", mock_save)

    files = {
        "source_a": ("source_a.csv", sample_csv_a, "text/csv"),
        "source_b": ("source_b.csv", sample_csv_b, "text/csv"),
    }

    response = await client.post("/api/v1/reconcile?strategy=fuzzy", files=files)
    assert response.status_code == 200

    data = response.json()
    assert "job_id" in data
    assert data["metrics"]["total_source"] == 3


@pytest.mark.asyncio
async def test_get_history(client, monkeypatch):
    """Test getting reconciliation history."""
    mock_job = ReconciliationJob(
        id=1,
        job_id="test-job-id",
        created_at=datetime.now(),
        metrics={"total_transactions": 3, "matched": 3},
        results=[],
        anomalies=[],
        report_path="/tmp/report.xlsx",
    )

    mock_list_all = AsyncMock(return_value=[mock_job])
    monkeypatch.setattr("reconciliation.api.main.ReconciliationRepository.list_all", mock_list_all)

    response = await client.get("/api/v1/history")
    assert response.status_code == 200

    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["job_id"] == "test-job-id"


@pytest.mark.asyncio
async def test_get_history_with_limit(client, monkeypatch):
    """Test getting reconciliation history with limit."""
    mock_jobs = [
        ReconciliationJob(
            id=i,
            job_id=f"job-{i}",
            created_at=datetime.now(),
            metrics={},
            results=[],
            anomalies=[],
            report_path=None,
        )
        for i in range(5)
    ]

    mock_list_all = AsyncMock(return_value=mock_jobs[:1])
    monkeypatch.setattr("reconciliation.api.main.ReconciliationRepository.list_all", mock_list_all)

    response = await client.get("/api/v1/history?limit=1")
    assert response.status_code == 200

    data = response.json()
    assert len(data) == 1
    assert mock_list_all.call_args[1]["limit"] == 1


@pytest.mark.asyncio
async def test_download_report(client, tmp_path, monkeypatch):
    """Test downloading Excel report."""
    report_path = tmp_path / "test_report.xlsx"
    report_path.write_bytes(b"fake excel content")

    mock_job = ReconciliationJob(
        id=1,
        job_id="test-job-id",
        created_at=datetime.now(),
        metrics={},
        results=[],
        anomalies=[],
        report_path=str(report_path),
    )

    mock_get_by_job_id = AsyncMock(return_value=mock_job)
    monkeypatch.setattr(
        "reconciliation.api.main.ReconciliationRepository.get_by_job_id", mock_get_by_job_id
    )

    response = await client.get("/api/v1/reports/test-job-id/download")
    assert response.status_code == 200
    assert (
        response.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@pytest.mark.asyncio
async def test_download_report_not_found(client, monkeypatch):
    """Test downloading non-existent report."""
    mock_get_by_job_id = AsyncMock(return_value=None)
    monkeypatch.setattr(
        "reconciliation.api.main.ReconciliationRepository.get_by_job_id", mock_get_by_job_id
    )

    response = await client.get("/api/v1/reports/nonexistent/download")
    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found"


@pytest.mark.asyncio
async def test_download_report_no_report_path(client, monkeypatch):
    """Test downloading report when report_path is None."""
    mock_job = ReconciliationJob(
        id=1,
        job_id="test-job-id",
        created_at=datetime.now(),
        metrics={},
        results=[],
        anomalies=[],
        report_path=None,
    )

    mock_get_by_job_id = AsyncMock(return_value=mock_job)
    monkeypatch.setattr(
        "reconciliation.api.main.ReconciliationRepository.get_by_job_id", mock_get_by_job_id
    )

    response = await client.get("/api/v1/reports/test-job-id/download")
    assert response.status_code == 404
    assert response.json()["detail"] == "Report not found"


@pytest.mark.asyncio
async def test_get_mismatches(client, monkeypatch, make_match_result):
    """Test getting mismatches for a job."""
    mock_job = ReconciliationJob(
        id=1,
        job_id="test-job-id",
        created_at=datetime.now(),
        metrics={},
        results=[
            make_match_result(status="matched").model_dump(),
            make_match_result(status="mismatched").model_dump(),
        ],
        anomalies=[],
        report_path=None,
    )

    mock_get_by_job_id = AsyncMock(return_value=mock_job)
    monkeypatch.setattr(
        "reconciliation.api.main.ReconciliationRepository.get_by_job_id", mock_get_by_job_id
    )

    response = await client.get("/api/v1/reports/test-job-id/mismatches")
    assert response.status_code == 200

    data = response.json()
    assert data["total"] == 1
    assert data["page"] == 1
    assert data["page_size"] == 50
    assert len(data["items"]) == 1


@pytest.mark.asyncio
async def test_get_mismatches_pagination(client, monkeypatch, make_match_result):
    """Test pagination of mismatches."""
    mismatches = [make_match_result(status="mismatched").model_dump() for _ in range(60)]

    mock_job = ReconciliationJob(
        id=1,
        job_id="test-job-id",
        created_at=datetime.now(),
        metrics={},
        results=mismatches,
        anomalies=[],
        report_path=None,
    )

    mock_get_by_job_id = AsyncMock(return_value=mock_job)
    monkeypatch.setattr(
        "reconciliation.api.main.ReconciliationRepository.get_by_job_id", mock_get_by_job_id
    )

    response = await client.get("/api/v1/reports/test-job-id/mismatches?page=1&page_size=20")
    assert response.status_code == 200

    data = response.json()
    assert data["total"] == 60
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert len(data["items"]) == 20

    response_page2 = await client.get("/api/v1/reports/test-job-id/mismatches?page=2&page_size=20")
    assert response_page2.status_code == 200
    data_page2 = response_page2.json()
    assert len(data_page2["items"]) == 20


@pytest.mark.asyncio
async def test_get_mismatches_not_found(client, monkeypatch):
    """Test getting mismatches for non-existent job."""
    mock_get_by_job_id = AsyncMock(return_value=None)
    monkeypatch.setattr(
        "reconciliation.api.main.ReconciliationRepository.get_by_job_id", mock_get_by_job_id
    )

    response = await client.get("/api/v1/reports/nonexistent/mismatches")
    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found"
