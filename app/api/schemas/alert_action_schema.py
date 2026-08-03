from typing import Optional

from pydantic import BaseModel

from app.api.schemas.f8_draft_schema import (
    F8DraftSchema
)


class AlertRecommendationSchema(BaseModel):

    risk_key: str

    priority: str
    action_type: str

    title: str
    reason: str
    confidence: str

    branch: str
    product_code: str
    size: str

    sold: int
    stock: int
    needed: int
    residual_need: int

    suggested_origin: str
    suggested_destination: str
    suggested_quantity: int

    can_add_to_f8: bool
    already_added: bool = False
    action_message: Optional[str] = None
    draft_id: Optional[int] = None


class AddAlertRecommendationToF8Schema(BaseModel):

    draft_id: Optional[int] = None

    origin: Optional[str] = None
    destination: Optional[str] = None
    quantity: Optional[int] = None
    size: Optional[str] = None

    description: Optional[str] = None


class AlertActionResultSchema(BaseModel):

    recommendation: AlertRecommendationSchema
    draft: F8DraftSchema
    message: Optional[str] = None
