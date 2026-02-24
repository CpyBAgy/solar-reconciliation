"""FastAPI application for reconciliation service."""

import logging
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from reconciliation.api.models import HealthResponse, PaginatedMismatchesResponse
from reconciliation.core import ReconciliationEngine
from reconciliation.core.config import AppConfig, Settings, load_config
from reconciliation.database import Database, ReconciliationRepository

logger = logging.getLogger(__name__)

settings = Settings()
config: AppConfig | None = None
db: Database | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI app."""
    global config, db

    config = load_config(settings.config_path)
    db = Database(settings.database_url)
    await db.create_tables()

    logger.info("Application started")
    yield

    await db.close()
    logger.info("Application shut down")


app = FastAPI(
    title="Reconciliation API",
    version="1.0.0",
    description="Transaction reconciliation service",
    lifespan=lifespan,
)


def get_db_session():
    """Dependency for database session."""
    if db is None:
        raise HTTPException(status_code=500, detail="Database not initialized")
    return db.get_session()


@app.post("/api/v1/reconcile")
async def reconcile(
    source_a: UploadFile = File(..., description="Source A CSV file"),
    source_b: UploadFile = File(..., description="Source B CSV file"),
    strategy: str = "strict",
    session=Depends(get_db_session),
):
    """
    Run reconciliation on two CSV files.

    - **source_a**: First CSV file (processing)
    - **source_b**: Second CSV file (payment system)
    - **strategy**: Matching strategy (strict or fuzzy)
    """
    async with session:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)

            source_a_path = tmpdir_path / source_a.filename
            source_b_path = tmpdir_path / source_b.filename

            with open(source_a_path, "wb") as f:
                f.write(await source_a.read())

            with open(source_b_path, "wb") as f:
                f.write(await source_b.read())

            engine = ReconciliationEngine(config)
            result = engine.run(source_a_path, source_b_path, strategy=strategy)

            repository = ReconciliationRepository(session)
            await repository.save(result)

            return {
                "job_id": result.job_id,
                "created_at": result.created_at,
                "metrics": result.metrics.model_dump(),
                "anomalies_count": len(result.anomalies),
                "report_path": result.report_path,
            }


@app.get("/api/v1/reports/{job_id}/download")
async def download_report(job_id: str, session=Depends(get_db_session)):
    """Download Excel report for a reconciliation job."""
    async with session:
        repository = ReconciliationRepository(session)
        job = await repository.get_by_job_id(job_id)

        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        if not job.report_path:
            raise HTTPException(status_code=404, detail="Report not found")

        report_path = Path(job.report_path)
        if not report_path.exists():
            raise HTTPException(status_code=404, detail="Report file not found")

        return FileResponse(
            path=report_path,
            filename=report_path.name,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


@app.get("/api/v1/reports/{job_id}/mismatches", response_model=PaginatedMismatchesResponse)
async def get_mismatches(
    job_id: str,
    page: int = 1,
    page_size: int = 50,
    session=Depends(get_db_session),
):
    """Get paginated mismatches for a reconciliation job."""
    async with session:
        repository = ReconciliationRepository(session)
        job = await repository.get_by_job_id(job_id)

        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        mismatches = [r for r in job.results if r.get("status") == "mismatched"]
        total = len(mismatches)

        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paginated_mismatches = mismatches[start_idx:end_idx]

        return PaginatedMismatchesResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=paginated_mismatches,
        )


@app.get("/api/v1/history")
async def get_history(limit: int = 100, session=Depends(get_db_session)):
    """Get reconciliation history."""
    async with session:
        repository = ReconciliationRepository(session)
        jobs = await repository.list_all(limit=limit)

        return [
            {
                "job_id": job.job_id,
                "created_at": job.created_at,
                "metrics": job.metrics,
                "anomalies_count": len(job.anomalies),
                "report_path": job.report_path,
            }
            for job in jobs
        ]


@app.get("/api/v1/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(status="ok", version="1.0.0")
