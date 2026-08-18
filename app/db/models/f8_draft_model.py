from datetime import UTC, datetime

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text
)

from sqlalchemy.orm import relationship

from app.db.base import Base


def _utcnow_naive() -> datetime:
    """Preserve the legacy naive-UTC columns without deprecated utcnow()."""
    return datetime.now(UTC).replace(tzinfo=None)


class F8Draft(Base):

    __tablename__ = "f8_drafts"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    execution_id = Column(
        Integer,
        nullable=False,
        unique=True,
        index=True
    )

    status = Column(
        String(30),
        nullable=False,
        default="DRAFT"
    )

    initial_report = Column(
        Text,
        nullable=True
    )

    final_report = Column(
        Text,
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=_utcnow_naive,
        nullable=False
    )

    updated_at = Column(
        DateTime,
        default=_utcnow_naive,
        onupdate=_utcnow_naive,
        nullable=False
    )

    confirmed_at = Column(
        DateTime,
        nullable=True
    )

    rows = relationship(
        "F8DraftRow",
        back_populates="draft",
        cascade="all, delete-orphan"
    )


class F8DraftRow(Base):

    __tablename__ = "f8_draft_rows"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    draft_id = Column(
        Integer,
        ForeignKey("f8_drafts.id"),
        nullable=False,
        index=True
    )

    row_order = Column(
        Integer,
        nullable=False,
        default=0
    )

    origin = Column(
        String(255),
        nullable=True
    )

    brand = Column(
        String(255),
        nullable=True
    )

    code = Column(
        String(255),
        nullable=True
    )

    article = Column(
        String(255),
        nullable=True
    )

    description = Column(
        Text,
        nullable=True
    )

    destination = Column(
        String(255),
        nullable=True
    )

    size = Column(
        String(100),
        nullable=True
    )

    quantity = Column(
        Integer,
        nullable=False,
        default=0
    )

    created_at = Column(
        DateTime,
        default=_utcnow_naive,
        nullable=False
    )

    updated_at = Column(
        DateTime,
        default=_utcnow_naive,
        onupdate=_utcnow_naive,
        nullable=False
    )

    draft = relationship(
        "F8Draft",
        back_populates="rows"
    )
