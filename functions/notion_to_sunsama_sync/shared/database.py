"""
Shared database utilities for job tracking and logging.
"""

import logging
from datetime import datetime
from typing import Optional, Dict, Any
from uuid import uuid4
from sqlalchemy import create_engine, Column, String, Integer, DateTime, Boolean, Text, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager

from .config import get_settings

logger = logging.getLogger(__name__)

Base = declarative_base()


class JobRun(Base):
    """Track execution of each job/function run"""
    __tablename__ = "job_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_type = Column(String(50), nullable=False, index=True)  # e.g., 'fastmail_to_notion'
    status = Column(String(20), nullable=False, default="running")  # running, success, failed
    started_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    items_processed = Column(Integer, default=0)
    items_failed = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    extra_data = Column(JSON, nullable=True)  # Additional context as JSON (renamed from metadata to avoid SQLAlchemy conflict)

    def __repr__(self):
        return f"<JobRun {self.job_type} {self.status}>"


class JobItem(Base):
    """Track individual items processed within a job"""
    __tablename__ = "job_items"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_run_id = Column(String(36), nullable=False, index=True)
    item_type = Column(String(50), nullable=False)  # e.g., 'email', 'task'
    item_id = Column(String(255), nullable=False)  # External ID (message_id, task_id, etc.)
    status = Column(String(20), nullable=False, default="success")  # success, failed, skipped
    processed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    error_message = Column(Text, nullable=True)

    def __repr__(self):
        return f"<JobItem {self.item_type}:{self.item_id} {self.status}>"


class DatabaseManager:
    """Manages database connections and sessions"""

    def __init__(self, database_url: Optional[str] = None):
        self.database_url = database_url or get_settings().database_url
        self.engine = create_engine(
            self.database_url,
            pool_pre_ping=True,  # Verify connections before using
            pool_size=5,
            max_overflow=10
        )
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)

    @contextmanager
    def get_session(self) -> Session:
        """Context manager for database sessions"""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            session.close()

    def create_tables(self):
        """Create all tables (for development/testing)"""
        Base.metadata.create_all(bind=self.engine)


class NoOpJobTracker:
    """No-op tracker when database is not available"""

    def __init__(self, job_type: str):
        self.job_type = job_type
        self.job_run_id = str(uuid4())

    def start(self) -> str:
        logger.info(f"Started job run (no-op): {self.job_run_id} ({self.job_type})")
        return self.job_run_id

    def complete_success(self, items_processed: int = 0):
        logger.info(f"Job completed (no-op): {self.job_run_id} ({items_processed} items)")

    def complete_failure(self, error_message: str, items_processed: int = 0, items_failed: int = 0):
        logger.error(f"Job failed (no-op): {self.job_run_id} - {error_message}")

    def track_item(self, item_type: str, item_id: str, status: str = "success", error_message: Optional[str] = None):
        logger.debug(f"Tracked item (no-op): {item_type}:{item_id} - {status}")


class JobTracker:
    """Helper class for tracking job execution and items"""

    def __init__(self, db_manager: 'DatabaseManager', job_type: str, extra_data: Optional[Dict[str, Any]] = None):
        self.db_manager = db_manager
        self.job_type = job_type
        self.job_run_id = str(uuid4())
        self.extra_data = extra_data or {}

    def start(self) -> str:
        """Start tracking a new job run"""
        with self.db_manager.get_session() as session:
            job_run = JobRun(
                id=self.job_run_id,
                job_type=self.job_type,
                status="running",
                started_at=datetime.utcnow(),
                extra_data=self.extra_data
            )
            session.add(job_run)
        logger.info(f"Started job run: {self.job_run_id} ({self.job_type})")
        return self.job_run_id

    def complete_success(self, items_processed: int = 0):
        """Mark job as successfully completed"""
        with self.db_manager.get_session() as session:
            job_run = session.query(JobRun).filter(JobRun.id == self.job_run_id).first()
            if job_run:
                job_run.status = "success"
                job_run.completed_at = datetime.utcnow()
                job_run.items_processed = items_processed
        logger.info(f"Job completed successfully: {self.job_run_id} ({items_processed} items)")

    def complete_failure(self, error_message: str, items_processed: int = 0, items_failed: int = 0):
        """Mark job as failed"""
        with self.db_manager.get_session() as session:
            job_run = session.query(JobRun).filter(JobRun.id == self.job_run_id).first()
            if job_run:
                job_run.status = "failed"
                job_run.completed_at = datetime.utcnow()
                job_run.items_processed = items_processed
                job_run.items_failed = items_failed
                job_run.error_message = error_message
        logger.error(f"Job failed: {self.job_run_id} - {error_message}")

    def track_item(self, item_type: str, item_id: str, status: str = "success", error_message: Optional[str] = None):
        """Track a single item processed in this job"""
        with self.db_manager.get_session() as session:
            job_item = JobItem(
                job_run_id=self.job_run_id,
                item_type=item_type,
                item_id=item_id,
                status=status,
                error_message=error_message
            )
            session.add(job_item)
        logger.debug(f"Tracked item: {item_type}:{item_id} - {status}")


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None
_db_checked: bool = False


def get_db_manager() -> Optional[DatabaseManager]:
    """Get or create the global database manager instance. Returns None if DATABASE_URL not set."""
    global _db_manager, _db_checked
    if not _db_checked:
        _db_checked = True
        try:
            settings = get_settings()
            if settings.database_url:
                _db_manager = DatabaseManager(settings.database_url)
            else:
                logger.info("DATABASE_URL not set, database tracking disabled")
        except Exception as e:
            logger.warning(f"Could not initialize database: {e}")
            _db_manager = None
    return _db_manager
