from datetime import datetime

from typing import List, Optional

from pydantic import BaseModel


class F8DraftRowBaseSchema(BaseModel):

    origin: Optional[str] = ""
    brand: Optional[str] = ""
    code: Optional[str] = ""
    article: Optional[str] = ""
    description: Optional[str] = ""
    destination: Optional[str] = ""
    size: Optional[str] = ""
    quantity: int = 0


class F8DraftRowCreateSchema(F8DraftRowBaseSchema):

    row_order: Optional[int] = None


class F8DraftRowUpdateSchema(BaseModel):

    origin: Optional[str] = None
    brand: Optional[str] = None
    code: Optional[str] = None
    article: Optional[str] = None
    description: Optional[str] = None
    destination: Optional[str] = None
    size: Optional[str] = None
    quantity: Optional[int] = None
    row_order: Optional[int] = None


class F8DraftRowSchema(F8DraftRowBaseSchema):

    id: int
    draft_id: int
    row_order: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class F8DraftSchema(BaseModel):

    id: int
    execution_id: int
    status: str
    initial_report: Optional[str] = None
    final_report: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    confirmed_at: Optional[datetime] = None
    rows: List[F8DraftRowSchema]

    class Config:
        from_attributes = True