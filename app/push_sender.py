import json
import logging
from urllib.parse import urlparse

from pywebpush import WebPushException, webpush

from app.config import settings
from app.models import SendRequest, SendResult, StoredSubscription
from app.repository import SubscriptionRepository

_GONE_STATUSES = (404, 410)

logger = logging.getLogger(__name__)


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


def _log_failure(reason: str, endpoint: str) -> None:
    # Only the push service host is logged: the endpoint path is a per-device secret.
    logger.warning("push failed: %s (host=%s)", reason, urlparse(endpoint).hostname)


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
                    timeout=settings.push_timeout_seconds,
                )
                sent += 1
                break
            except WebPushException as exc:
                status = _status(exc)
                if status in _GONE_STATUSES:
                    try:
                        repo.delete_by_endpoint(sub.endpoint)
                        pruned += 1
                    except Exception:
                        failed += 1
                        _log_failure("could not prune gone subscription", sub.endpoint)
                    break
                if attempt == 2:
                    failed += 1
                    _log_failure(f"status={status}", sub.endpoint)
            except Exception as exc:
                if attempt == 2:
                    failed += 1
                    _log_failure(f"error={type(exc).__name__}", sub.endpoint)
    return SendResult(sent=sent, pruned=pruned, failed=failed)
