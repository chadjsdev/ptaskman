"""
Pydantic schemas for job-related API responses
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class JobItemSchema(BaseModel):
    """Schema for job item"""
    id: str
    job_run_id: str
    item_type: str
    item_id: str
    status: str
    processed_at: datetime
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


class JobRunSchema(BaseModel):
    """Schema for job run"""
    id: str
    job_type: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    items_processed: int = 0
    items_failed: int = 0
    error_message: Optional[str] = None
    extra_data: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class JobRunDetailSchema(JobRunSchema):
    """Schema for job run with items"""
    items: List[JobItemSchema] = []

    class Config:
        from_attributes = True


class JobStatsSchema(BaseModel):
    """Aggregated statistics for jobs"""
    total_runs: int
    successful_runs: int
    failed_runs: int
    running_runs: int
    total_items_processed: int
    success_rate: float = Field(..., ge=0, le=100)
    last_run_at: Optional[datetime] = None


class JobTypeStatsSchema(BaseModel):
    """Statistics per job type"""
    job_type: str
    stats: JobStatsSchema


class TriggerJobRequest(BaseModel):
    """Request to trigger a job"""
    job_type: str = Field(..., pattern="^(fastmail_to_notion|fastmail_to_sunsama|notion_to_sunsama|sunsama_to_notion|notion_to_sunsama_update)$")
    extra_data: Optional[Dict[str, Any]] = None


class TriggerJobResponse(BaseModel):
    """Response from triggering a job"""
    status: str
    job_run_id: str
    message: str
