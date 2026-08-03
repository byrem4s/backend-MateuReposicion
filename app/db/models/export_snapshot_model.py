from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
    Text
)

from app.db.base import Base


class ExportSnapshot(
    Base
):

    __tablename__ = "export_snapshots"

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

    analysis_report = Column(
        Text,
        nullable=True
    )

    transfer_report = Column(
        Text,
        nullable=True
    )

    analysis_file_name = Column(
        String(255),
        nullable=True
    )

    transfer_file_name = Column(
        String(255),
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )