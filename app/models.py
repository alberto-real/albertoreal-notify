from pydantic import BaseModel, Field, model_validator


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
