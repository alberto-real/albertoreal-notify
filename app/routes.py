from fastapi import APIRouter, Depends, Response

from app.auth import require_user
from app.config import settings
from app.models import SubscriptionIn, UnsubscribeIn
from app.repository import SubscriptionRepository

router = APIRouter()


def get_repository() -> SubscriptionRepository:
    return SubscriptionRepository(settings.database_url)


@router.get("/vapid-public-key")
def vapid_public_key() -> dict[str, str]:
    return {"publicKey": settings.vapid_public_key}


@router.put("/subscriptions", status_code=204)
def put_subscription(
    body: SubscriptionIn,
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
