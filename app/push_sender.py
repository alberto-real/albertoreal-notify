import json

from pywebpush import WebPushException, webpush

from app.config import settings
from app.models import SendRequest, SendResult, StoredSubscription
from app.repository import SubscriptionRepository

_GONE_STATUSES = (404, 410)


def build_payload(req: SendRequest) -> str:
    """Payload in the Angular service-worker format, so `ngsw` shows it and opens `req.url` on tap."""
    return json.dumps(
        {
            "notification": {
                "title": req.title,
                "body": req.body,
                "data": {
                    "onActionClick": {
                        "default": {"operation": "navigateLastFocusedOrOpen", "url": req.url}
                    }
                },
            }
        }
    )


def _status(exc: WebPushException) -> int | None:
    return getattr(exc.response, "status_code", None)


def send_to(
    subs: list[StoredSubscription],
    req: SendRequest,
    repo: SubscriptionRepository,
    push=webpush,
) -> SendResult:
    """Send `req` to every subscription. Never raises: gone endpoints are pruned,
    transient failures are retried once and then counted as failed."""
    payload = build_payload(req)
    sent = pruned = failed = 0
    for sub in subs:
        info = {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}
        for attempt in (1, 2):
            try:
                push(
                    subscription_info=info,
                    data=payload,
                    vapid_private_key=settings.vapid_private_key,
                    vapid_claims={"sub": settings.vapid_subject},
                )
                sent += 1
                break
            except WebPushException as exc:
                if _status(exc) in _GONE_STATUSES:
                    repo.delete_by_endpoint(sub.endpoint)
                    pruned += 1
                    break
                if attempt == 2:
                    failed += 1
            except Exception:
                if attempt == 2:
                    failed += 1
    return SendResult(sent=sent, pruned=pruned, failed=failed)
