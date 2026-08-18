from datetime import datetime

from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict


class AnalysisSnapshotSchema(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    execution_id: int

    home_snapshot: Optional[Dict[str, Any]] = None
    alerts_snapshot: Optional[Dict[str, Any]] = None
    branches_snapshot: Optional[Dict[str, Any]] = None
    branch_details_snapshot: Optional[Dict[str, Any]] = None
    activity_snapshot: Optional[Dict[str, Any]] = None

    created_at: datetime
