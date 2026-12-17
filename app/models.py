from pydantic import BaseModel


class PushKeys(BaseModel):
    p256dh: str
    auth: str


class SubscriptionIn(BaseModel):
    endpoint: str
    keys: PushKeys
    label: str | None = None


class StoredSubscription(BaseModel):
    endpoint: str
    p256dh: str
    auth: str
    user_sub: str
    label: str | None = None


class UnsubscribeIn(BaseModel):
    endpoint: str
