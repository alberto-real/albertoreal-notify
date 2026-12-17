from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator, model_validator

from app.config import settings


class PushKeys(BaseModel):
    p256dh: str = Field(min_length=1, max_length=512)
    auth: str = Field(min_length=1, max_length=512)


class SubscriptionIn(BaseModel):
    endpoint: str
    keys: PushKeys
    label: str | None = None


class SubscriptionRequest(SubscriptionIn):
    """A subscription as received over HTTP: the endpoint must be a known push service."""

    endpoint: str = Field(max_length=2048)
    label: str | None = Field(default=None, max_length=200)

    @field_validator("endpoint")
    @classmethod
    def _endpoint_is_a_known_push_service(cls, value: str) -> str:
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        allowed = any(host == h or host.endswith("." + h) for h in settings.allowed_push_hosts)
        if parsed.scheme != "https" or not allowed:
            raise ValueError("endpoint must be an https URL of a known push service")
        return value


class StoredSubscription(BaseModel):
    endpoint: str
    p256dh: str
    auth: str
    user_sub: str
    label: str | None = None


class UnsubscribeIn(BaseModel):
    endpoint: str


class SendTarget(BaseModel):
    user: str | None = None
    all: bool = False

    @model_validator(mode="after")
    def _exactly_one_audience(self) -> "SendTarget":
        if bool(self.user) == self.all:
            raise ValueError("Set exactly one of `user` or `all`")
        return self


class SendRequest(BaseModel):
    title: str = Field(min_length=1)
    body: str = ""
    url: str = "/"
    target: SendTarget


class SendResult(BaseModel):
    sent: int
    pruned: int
    failed: int
