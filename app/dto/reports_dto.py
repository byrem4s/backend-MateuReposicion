from typing import List, Optional

from pydantic import BaseModel


class ReportDTO(BaseModel):

    id: str
    file_name: str
    created_at: str

    type: str

    sheets: str
    size: str

    status: str
    execution_id: Optional[int] = None

    file_path: str
    download_url: str


class ReportsConfigurationDTO(BaseModel):

    schedule: str
    notifications: bool


class ReportsResponseDTO(BaseModel):

    latest: Optional[ReportDTO]
    history: List[ReportDTO]
    configuration: ReportsConfigurationDTO