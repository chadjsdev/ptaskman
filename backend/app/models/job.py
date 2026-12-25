"""
Job tracking database models
"""

from datetime import datetime
from uuid import uuid4
from sqlalchemy import Column, String, Integer, DateTime, Text, JSON, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base


class JobRun(Base):
    """Job execution tracking"""
    __tablename__ = "job_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_type = Column(String(50), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="running", index=True)
    started_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    completed_at = Column(DateTime, nullable=True)
    items_processed = Column(Integer, default=0)
    items_failed = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    extra_data = Column(JSON, nullable=True)  # Renamed from metadata to avoid SQLAlchemy conflict

    # Relationship to job items
    items = relationship("JobItem", back_populates="job_run", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<JobRun {self.job_type} {self.status}>"


class JobItem(Base):
    """Individual items processed within a job"""
    __tablename__ = "job_items"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_run_id = Column(String(36), ForeignKey("job_runs.id"), nullable=False, index=True)
    item_type = Column(String(50), nullable=False)
    item_id = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, default="success")
    processed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    error_message = Column(Text, nullable=True)

    # Relationship to job run
    job_run = relationship("JobRun", back_populates="items")

    def __repr__(self):
        return f"<JobItem {self.item_type}:{self.item_id} {self.status}>"
