"""
Job management API routes
"""

from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from app.core.database import get_db
from app.models.job import JobRun, JobItem
from app.schemas.job import (
    JobRunSchema,
    JobRunDetailSchema,
    JobStatsSchema,
    JobTypeStatsSchema,
    TriggerJobRequest,
    TriggerJobResponse
)
import httpx
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/jobs", tags=["jobs"])


# Cloud Function URLs (will be configured via environment)
FUNCTION_URLS = {
    "fastmail_to_notion": "http://localhost:8080",  # Update with actual Cloud Function URLs
    "fastmail_to_sunsama": "http://localhost:8081",
    "notion_to_sunsama": "http://localhost:8082",
    "sunsama_to_notion": "http://localhost:8083",
    "notion_to_sunsama_update": "http://localhost:8084",
}


@router.get("/status", response_model=List[JobRunSchema])
async def get_job_status(
    job_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(50, le=200),
    db: Session = Depends(get_db)
):
    """
    Get recent job runs with optional filtering.

    Args:
        job_type: Filter by job type
        status: Filter by status (running, success, failed)
        limit: Maximum number of results
        db: Database session

    Returns:
        List of job runs
    """
    query = db.query(JobRun)

    if job_type:
        query = query.filter(JobRun.job_type == job_type)

    if status:
        query = query.filter(JobRun.status == status)

    jobs = query.order_by(desc(JobRun.started_at)).limit(limit).all()

    return jobs


@router.get("/{job_id}", response_model=JobRunDetailSchema)
async def get_job_details(job_id: str, db: Session = Depends(get_db)):
    """
    Get detailed information about a specific job run.

    Args:
        job_id: Job run ID
        db: Database session

    Returns:
        Job run with items
    """
    job = db.query(JobRun).filter(JobRun.id == job_id).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return job


@router.get("/stats/overview", response_model=JobStatsSchema)
async def get_overall_stats(
    since_hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db)
):
    """
    Get overall job statistics.

    Args:
        since_hours: Calculate stats for last N hours
        db: Database session

    Returns:
        Aggregated statistics
    """
    since_time = datetime.utcnow() - timedelta(hours=since_hours)

    total_runs = db.query(func.count(JobRun.id)).filter(
        JobRun.started_at >= since_time
    ).scalar() or 0

    successful_runs = db.query(func.count(JobRun.id)).filter(
        JobRun.started_at >= since_time,
        JobRun.status == "success"
    ).scalar() or 0

    failed_runs = db.query(func.count(JobRun.id)).filter(
        JobRun.started_at >= since_time,
        JobRun.status == "failed"
    ).scalar() or 0

    running_runs = db.query(func.count(JobRun.id)).filter(
        JobRun.started_at >= since_time,
        JobRun.status == "running"
    ).scalar() or 0

    total_items = db.query(func.sum(JobRun.items_processed)).filter(
        JobRun.started_at >= since_time
    ).scalar() or 0

    last_run = db.query(JobRun.started_at).order_by(
        desc(JobRun.started_at)
    ).first()

    success_rate = (successful_runs / total_runs * 100) if total_runs > 0 else 0

    return JobStatsSchema(
        total_runs=total_runs,
        successful_runs=successful_runs,
        failed_runs=failed_runs,
        running_runs=running_runs,
        total_items_processed=int(total_items),
        success_rate=round(success_rate, 2),
        last_run_at=last_run[0] if last_run else None
    )


@router.get("/stats/by-type", response_model=List[JobTypeStatsSchema])
async def get_stats_by_type(
    since_hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db)
):
    """
    Get statistics grouped by job type.

    Args:
        since_hours: Calculate stats for last N hours
        db: Database session

    Returns:
        List of statistics per job type
    """
    since_time = datetime.utcnow() - timedelta(hours=since_hours)

    job_types = db.query(JobRun.job_type).distinct().all()
    result = []

    for (job_type,) in job_types:
        total = db.query(func.count(JobRun.id)).filter(
            JobRun.job_type == job_type,
            JobRun.started_at >= since_time
        ).scalar() or 0

        successful = db.query(func.count(JobRun.id)).filter(
            JobRun.job_type == job_type,
            JobRun.started_at >= since_time,
            JobRun.status == "success"
        ).scalar() or 0

        failed = db.query(func.count(JobRun.id)).filter(
            JobRun.job_type == job_type,
            JobRun.started_at >= since_time,
            JobRun.status == "failed"
        ).scalar() or 0

        running = db.query(func.count(JobRun.id)).filter(
            JobRun.job_type == job_type,
            JobRun.started_at >= since_time,
            JobRun.status == "running"
        ).scalar() or 0

        items = db.query(func.sum(JobRun.items_processed)).filter(
            JobRun.job_type == job_type,
            JobRun.started_at >= since_time
        ).scalar() or 0

        last_run = db.query(JobRun.started_at).filter(
            JobRun.job_type == job_type
        ).order_by(desc(JobRun.started_at)).first()

        success_rate = (successful / total * 100) if total > 0 else 0

        result.append(JobTypeStatsSchema(
            job_type=job_type,
            stats=JobStatsSchema(
                total_runs=total,
                successful_runs=successful,
                failed_runs=failed,
                running_runs=running,
                total_items_processed=int(items),
                success_rate=round(success_rate, 2),
                last_run_at=last_run[0] if last_run else None
            )
        ))

    return result


@router.post("/trigger", response_model=TriggerJobResponse)
async def trigger_job(request: TriggerJobRequest):
    """
    Manually trigger a Cloud Function job.

    Args:
        request: Job trigger request

    Returns:
        Job trigger response
    """
    function_url = FUNCTION_URLS.get(request.job_type)

    if not function_url:
        raise HTTPException(status_code=400, detail=f"Unknown job type: {request.job_type}")

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                function_url,
                json=request.extra_data or {},
                timeout=300.0  # 5 minute timeout for long-running jobs
            )
            response.raise_for_status()
            data = response.json()

        return TriggerJobResponse(
            status="triggered",
            job_run_id=data.get("job_run_id", "unknown"),
            message=f"Successfully triggered {request.job_type}"
        )

    except httpx.HTTPError as e:
        logger.error(f"Failed to trigger job {request.job_type}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to trigger job: {str(e)}"
        )
