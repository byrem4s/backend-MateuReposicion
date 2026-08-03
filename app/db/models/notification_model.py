from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint
)

from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class Notification(Base):

    __tablename__ = "notifications"

    __table_args__ = (
        UniqueConstraint(
            "dedupe_key",
            name="uq_notifications_dedupe_key"
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    notification_type = Column(
        String(80),
        nullable=False,
        index=True
    )

    title = Column(
        String(255),
        nullable=False
    )

    message = Column(
        Text,
        nullable=True
    )

    severity = Column(
        String(40),
        nullable=False,
        default="INFO",
        index=True
    )

    source = Column(
        String(80),
        nullable=False,
        default="SYSTEM"
    )

    is_read = Column(
        Boolean,
        default=False,
        nullable=False,
        index=True
    )

    read_at = Column(
        DateTime,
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

    risk_key = Column(
        String(255),
        nullable=True,
        index=True
    )

    action_url = Column(
        String(255),
        nullable=True
    )

    dedupe_key = Column(
        String(255),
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
