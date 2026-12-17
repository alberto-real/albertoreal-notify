from app.models import PushKeys, SubscriptionIn
from app.repository import SubscriptionRepository

def _sub(endpoint: str, label: str | None = None) -> SubscriptionIn:
    return SubscriptionIn(
        endpoint=endpoint, keys=PushKeys(p256dh="p-" + endpoint, auth="a-" + endpoint), label=label
    )


def test_upsert_then_for_user(repo):
    repo.upsert("user-a", _sub("https://push/1", "phone"))

    stored = repo.for_user("user-a")

    assert [(s.endpoint, s.user_sub, s.p256dh, s.auth, s.label) for s in stored] == [
        ("https://push/1", "user-a", "p-https://push/1", "a-https://push/1", "phone")
    ]


def test_upsert_same_endpoint_other_user_reassigns(repo):
    repo.upsert("user-a", _sub("https://push/1"))
    repo.upsert("user-b", _sub("https://push/1"))

    assert len(repo.all()) == 1
    assert repo.for_user("user-a") == []
    assert [s.user_sub for s in repo.for_user("user-b")] == ["user-b"]


def test_user_can_have_multiple_devices(repo):
    repo.upsert("user-a", _sub("https://push/1"))
    repo.upsert("user-a", _sub("https://push/2"))

    assert {s.endpoint for s in repo.for_user("user-a")} == {"https://push/1", "https://push/2"}


def test_delete_only_removes_own_subscription(repo):
    repo.upsert("user-a", _sub("https://push/1"))

    assert repo.delete("user-b", "https://push/1") is False
    assert len(repo.all()) == 1
    assert repo.delete("user-a", "https://push/1") is True
    assert repo.all() == []


def test_delete_by_endpoint(repo):
    repo.upsert("user-a", _sub("https://push/1"))
    repo.upsert("user-b", _sub("https://push/2"))

    repo.delete_by_endpoint("https://push/1")

    assert [s.endpoint for s in repo.all()] == ["https://push/2"]
