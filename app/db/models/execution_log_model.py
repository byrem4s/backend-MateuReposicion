from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
    Text
)

from app.db.base import Base


class ExecutionLog(Base):

    __tablename__ = "execution_logs"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    status = Column(
        String(30),
        nullable=False,
        default="PENDING"
    )

    message = Column(
        Text,
        nullable=True
    )

    error_code = Column(
        String(100),
        nullable=True
    )

    analysis_report = Column(
        Text,
        nullable=True
    )

    transfer_report = Column(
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
        Integer,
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