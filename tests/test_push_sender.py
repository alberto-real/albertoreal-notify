import json

import pytest
from pydantic import ValidationError
from pywebpush import WebPushException

from app.models import PushKeys, SendRequest, SendTarget, StoredSubscription, SubscriptionIn
from app.push_sender import build_payload, send_to


def _req(**overrides) -> SendRequest:
    data = {"title": "Hola", "body": "Es el teu torn", "url": "/games/1", "target": {"all": True}}
    return SendRequest(**{**data, **overrides})


def _stored(endpoint: str) -> StoredSubscription:
    return StoredSubscription(endpoint=endpoint, p256dh="p", auth="a", user_sub="u")


class _Response:
    def __init__(self, status_code: int):
        self.status_code = status_code


class FakePush:
    """Stands in for the browser vendors' push services, which tests cannot call."""

    def __init__(self, failures: dict[str, list[int]] | None = None):
        self.failures = {k: list(v) for k, v in (failures or {}).items()}
        self.calls: list[str] = []
        self.timeouts: list[float | None] = []

    def __call__(self, subscription_info, data, vapid_private_key, vapid_claims, timeout=None):
        endpoint = subscription_info["endpoint"]
        self.calls.append(endpoint)
        self.timeouts.append(timeout)
        queue = self.failures.get(endpoint)
        if queue:
            raise WebPushException("boom", response=_Response(queue.pop(0)))


def test_build_payload_uses_angular_format():
    payload = json.loads(build_payload(_req()))

    assert payload == {
        "notification": {
            "title": "Hola",
            "body": "Es el teu torn",
            "data": {
                "onActionClick": {
                    "default": {"operation": "navigateLastFocusedOrOpen", "url": "/games/1"}
                }
            },
        }
    }


def test_send_to_counts_sent(repo):
    push = FakePush()

    result = send_to([_stored("e1"), _stored("e2")], _req(), repo, push=push)

    assert (result.sent, result.pruned, result.failed) == (2, 0, 0)
    assert push.calls == ["e1", "e2"]


def test_410_prunes_only_that_subscription_and_continues(repo):
    repo.upsert("u", SubscriptionIn(endpoint="gone", keys=PushKeys(p256dh="p", auth="a")))
    repo.upsert("u", SubscriptionIn(endpoint="ok", keys=PushKeys(p256dh="p", auth="a")))
    push = FakePush({"gone": [410]})

    result = send_to([_stored("gone"), _stored("ok")], _req(), repo, push=push)

    assert (result.sent, result.pruned, result.failed) == (1, 1, 0)
    assert [s.endpoint for s in repo.all()] == ["ok"]


def test_404_also_prunes(repo):
    repo.upsert("u", SubscriptionIn(endpoint="gone", keys=PushKeys(p256dh="p", auth="a")))

    result = send_to([_stored("gone")], _req(), repo, push=FakePush({"gone": [404]}))

    assert result.pruned == 1 and repo.all() == []


def test_500_retries_once_then_counts_failed_and_continues(repo):
    push = FakePush({"bad": [500, 500]})

    result = send_to([_stored("bad"), _stored("ok")], _req(), repo, push=push)

    assert (result.sent, result.pruned, result.failed) == (1, 0, 1)
    assert push.calls == ["bad", "bad", "ok"]


def test_500_then_success_counts_sent(repo):
    result = send_to([_stored("flaky")], _req(), repo, push=FakePush({"flaky": [500]}))

    assert (result.sent, result.failed) == (1, 0)


def test_no_subscriptions_returns_zeroes(repo):
    result = send_to([], _req(), repo, push=FakePush())

    assert (result.sent, result.pruned, result.failed) == (0, 0, 0)


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": ""},
        {"target": {"user": "u", "all": True}},
        {"target": {}},
    ],
)
def test_invalid_requests_are_rejected(overrides):
    with pytest.raises(ValidationError):
        _req(**overrides)


def test_target_user_only_is_valid():
    assert SendTarget(user="u").all is False


def test_every_push_has_a_timeout(repo):
    push = FakePush()

    send_to([_stored("e1")], _req(), repo, push=push)

    assert push.timeouts == [10]


class _BrokenRepo:
    """A repository whose prune fails, to prove the batch still continues."""

    def delete_by_endpoint(self, endpoint: str) -> None:
        raise RuntimeError("db down")


def test_a_failing_prune_does_not_abort_the_batch():
    push = FakePush({"gone": [410]})

    result = send_to([_stored("gone"), _stored("ok")], _req(), _BrokenRepo(), push=push)

    assert (result.sent, result.pruned, result.failed) == (1, 0, 1)
    assert push.calls == ["gone", "ok"]


def test_failures_are_logged_with_status_and_host_only(repo, caplog):
    sub = _stored("https://fcm.googleapis.com/fcm/send/SECRET-TOKEN")
    push = FakePush({sub.endpoint: [500, 500]})

    with caplog.at_level("WARNING"):
        send_to([sub], _req(), repo, push=push)

    text = " ".join(r.getMessage() for r in caplog.records)
    assert "500" in text and "fcm.googleapis.com" in text
    assert "SECRET-TOKEN" not in text
