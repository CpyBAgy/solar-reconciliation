"""Repository for reconciliation jobs."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from reconciliation.core.models import ReconciliationResult
from reconciliation.database.models import ReconciliationJob

logger = logging.getLogger(__name__)


class ReconciliationRepository:
    """Repository for reconciliation jobs."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def save(self, result: ReconciliationResult) -> ReconciliationJob:
        """Save reconciliation result to database."""
        job = ReconciliationJob(
            job_id=result.job_id,
            created_at=result.created_at,
            metrics=result.metrics.model_dump(mode='json'),
            results=[r.model_dump(mode='json') for r in result.results],
            anomalies=[a.model_dump(mode='json') for a in result.anomalies],
            report_path=str(result.report_path) if result.report_path else None,
        )

        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)

        logger.info(f"Saved reconciliation job {result.job_id} to database")
        return job

    async def get_by_job_id(self, job_id: str) -> ReconciliationJob | None:
        """Get reconciliation job by job_id."""
        stmt = select(ReconciliationJob).where(ReconciliationJob.job_id == job_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_all(self, limit: int = 100) -> list[ReconciliationJob]:
        """Get all reconciliation jobs, sorted by created_at descending."""
        stmt = (
            select(ReconciliationJob)
            .order_by(ReconciliationJob.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
