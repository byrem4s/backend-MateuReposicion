from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    JSON
)

from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class AnalysisSnapshot(Base):

    __tablename__ = "analysis_snapshots"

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

    home_snapshot = Column(
        JSON_TYPE,
        nullable=True
    )

    alerts_snapshot = Column(
        JSON_TYPE,
        nullable=True
    )

    branches_snapshot = Column(
        JSON_TYPE,
        nullable=True
    )

    branch_details_snapshot = Column(
        JSON_TYPE,
        nullable=True
    )

    activity_snapshot = Column(
        JSON_TYPE,
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )
