from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    JSON,
    String,
    Text
)

from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class ActivityLog(Base):

    __tablename__ = "activity_logs"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    event_type = Column(
        String(80),
        nullable=False,
        index=True
    )

    status = Column(
        String(40),
        nullable=False,
        default="INFO"
    )

    severity = Column(
        String(40),
        nullable=False,
        default="INFO"
    )

    source = Column(
        String(80),
        nullable=False,
        default="SYSTEM"
    )

    title = Column(
        String(255),
        nullable=False
    )

    description = Column(
        Text,
        nullable=True
    )

    execution_id = Column(
        Integer,
        nullable=True,
        index=True
    )

    draft_id = Column(
        Integer,
        nullable=True,
        index=True
    )

    row_id = Column(
        Integer,
        nullable=True,
        index=True
    )

    details = Column(
        JSON_TYPE,
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
        index=True
    )
