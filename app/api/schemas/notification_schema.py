from datetime import datetime

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class NotificationSchema(BaseModel):

    id: int

    notification_type: str

    title: str
    message: Optional[str] = None

    severity: str
    source: str

    is_read: bool
    read_at: Optional[datetime] = None

    execution_id: Optional[int] = None
    draft_id: Optional[int] = None
    risk_key: Optional[str] = None

    action_url: Optional[str] = None

    details: Dict[str, Any] = {}

    created_at: datetime
    time: str


class NotificationsSummarySchema(BaseModel):

    total: int
    unread: int
    critical: int
    warnings: int
    info: int


class NotificationsResponseSchema(BaseModel):

    summary: NotificationsSummarySchema
    notifications: List[NotificationSchema]


class NotificationUnreadCountSchema(BaseModel):

    unread: int


class MarkAllNotificationsReadSchema(BaseModel):

    updated: int