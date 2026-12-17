import psycopg
from psycopg.rows import class_row

from app.models import StoredSubscription, SubscriptionIn

_COLUMNS = "endpoint, p256dh, auth, user_sub, label"


class SubscriptionRepository:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self._database_url, autocommit=True)

    def upsert(self, user_sub: str, sub: SubscriptionIn) -> None:
        """Store a device subscription; an existing endpoint is reassigned to `user_sub`."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO subscriptions (endpoint, user_sub, p256dh, auth, label)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (endpoint) DO UPDATE SET
                    user_sub = EXCLUDED.user_sub,
                    p256dh = EXCLUDED.p256dh,
                    auth = EXCLUDED.auth,
                    label = EXCLUDED.label,
                    last_seen = now()
                """,
                (sub.endpoint, user_sub, sub.keys.p256dh, sub.keys.auth, sub.label),
            )

    def delete(self, user_sub: str, endpoint: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM subscriptions WHERE endpoint = %s AND user_sub = %s",
                (endpoint, user_sub),
            )
            return cur.rowcount > 0

    def delete_by_endpoint(self, endpoint: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM subscriptions WHERE endpoint = %s", (endpoint,))

    def for_user(self, user_sub: str) -> list[StoredSubscription]:
        with self._connect() as conn, conn.cursor(row_factory=class_row(StoredSubscription)) as cur:
            cur.execute(f"SELECT {_COLUMNS} FROM subscriptions WHERE user_sub = %s", (user_sub,))
            return cur.fetchall()

    def all(self) -> list[StoredSubscription]:
        with self._connect() as conn, conn.cursor(row_factory=class_row(StoredSubscription)) as cur:
            cur.execute(f"SELECT {_COLUMNS} FROM subscriptions")
            return cur.fetchall()
