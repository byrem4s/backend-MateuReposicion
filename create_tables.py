from app.db.database import (
    engine
)

from app.db.base import Base

from app.db.models.execution_log_model import (
    ExecutionLog
)

from app.db.models.export_snapshot_model import (
    ExportSnapshot
)


Base.metadata.create_all(
    bind=engine
)

print(
    "Database tables created"
)