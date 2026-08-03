from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text
)

from app.db.base import Base


class ReportAutomationConfig(Base):

    __tablename__ = "report_automation_config"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    enabled = Column(
        Boolean,
        default=False,
        nullable=False
    )

    frequency = Column(
        String(30),
        default="DAILY",
        nullable=False
    )

    hour = Column(
        Integer,
        default=8,
        nullable=False
    )

    minute = Column(
        Integer,
        default=30,
        nullable=False
    )

    weekday = Column(
        Integer,
        nullable=True
    )

    last_run_at = Column(
        DateTime,
        nullable=True
    )

    next_run_at = Column(
        DateTime,
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )


class ReportAutomationRun(Base):

    __tablename__ = "report_automation_runs"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    execution_id = Column(
        Integer,
        nullable=True,
        index=True
    )

    status = Column(
        String(40),
        nullable=False,
        default="RUNNING"
    )

    message = Column(
        Text,
        nullable=True
    )

    started_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    finished_at = Column(
        DateTime,
        nullable=True
    )

    duration_seconds = Column(
        Float,
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )