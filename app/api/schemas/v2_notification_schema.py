from datetime import datetime

from pydantic import BaseModel


class UserNotificationSchema(BaseModel):
    id: int
    notification_type: str
    title: str
    message: str
    severity: str
    batch_id: int | None
    transfer_id: int | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class UnreadNotificationCountSchema(BaseModel):
    count: int


class NotificationPreferenceSchema(BaseModel):
    notification_type: str
    title: str
    enabled: bool


class NotificationPreferenceUpdateSchema(BaseModel):
    enabled: bool
