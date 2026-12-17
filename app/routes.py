from fastapi import APIRouter, Depends, Response
from pywebpush import webpush

from app.auth import require_sender, require_user
from app.config import settings
from app.models import SendRequest, SendResult, SubscriptionRequest, UnsubscribeIn
from app.push_sender import send_to
from app.repository import SubscriptionRepository

router = APIRouter()


def get_repository() -> SubscriptionRepository:
    return SubscriptionRepository(settings.database_url)


def get_push():
    return webpush


@router.get("/vapid-public-key")
def vapid_public_key() -> dict[str, str]:
    return {"publicKey": settings.vapid_public_key}


@router.put("/subscriptions", status_code=204)
def put_subscription(
    body: SubscriptionRequest,
    user_sub: str = Depends(require_user),
    repo: SubscriptionRepository = Depends(get_repository),
) -> Response:
    repo.upsert(user_sub, body)
    return Response(status_code=204)


@router.delete("/subscriptions", status_code=204)
def delete_subscription(
    body: UnsubscribeIn,
    user_sub: str = Depends(require_user),
    repo: SubscriptionRepository = Depends(get_repository),
) -> Response:
    repo.delete(user_sub, body.endpoint)
    return Response(status_code=204)


@router.post("/notifications", dependencies=[Depends(require_sender)])
def send_notification(
    body: SendRequest,
    repo: SubscriptionRepository = Depends(get_repository),
    push=Depends(get_push),
) -> SendResult:
    target = body.target
    subs = repo.all() if target.all else repo.for_user(target.user)
    return send_to(subs, body, repo, push=push)
