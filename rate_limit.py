"""Fixed-window limiter stored in the database, shared by every worker.

A burst across a window boundary can reach twice the limit.
"""
import logging
import time

from models import db, RateLimit

_UPSERT = db.text(
    "INSERT INTO rate_limits (bucket, hits, expires_at) VALUES (:b, 1, :e) "
    "ON CONFLICT (bucket) DO UPDATE SET hits = rate_limits.hits + 1 RETURNING hits")


def allow(key, limit, seconds, now=None):
    now = time.time() if now is None else now
    window = int(now // seconds)
    bucket = f"{key}:{window}"[:160]
    try:
        with db.engine.begin() as conn:
            conn.execute(db.delete(RateLimit).where(RateLimit.expires_at < now))
            hits = conn.execute(_UPSERT, {"b": bucket, "e": (window + 1) * seconds}).scalar_one()
    except Exception:  # noqa: BLE001 - fail closed: verification can cost gas
        logging.getLogger(__name__).exception("Rate limit store unavailable")
        return False
    return hits <= limit
