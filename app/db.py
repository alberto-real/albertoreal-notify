import psycopg

_SCHEMA = """
CREATE TABLE IF NOT EXISTS subscriptions (
    endpoint   TEXT PRIMARY KEY,
    user_sub   TEXT NOT NULL,
    p256dh     TEXT NOT NULL,
    auth       TEXT NOT NULL,
    label      TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS subscriptions_user_sub_idx ON subscriptions (user_sub);
"""


def init_db(database_url: str) -> None:
    """Create the schema if it does not exist yet. Safe to call on every start."""
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute(_SCHEMA)
