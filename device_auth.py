"""Per-device ingest keys.

A device with its own key (or a revoked one) never accepts the shared
DEVICE_INGEST_KEY. In production the shared key is ignored unless
ALLOW_SHARED_DEVICE_KEY=true, for use while migrating old devices.
"""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timezone

from models import db, DeviceKey


def _hash(key: str) -> str:
    # Keys are 256 random bits, so a fast hash is enough.
    return hashlib.sha256(key.encode()).hexdigest()


def _same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def is_authorized(device_id: str, supplied: str) -> bool:
    row = db.session.get(DeviceKey, device_id)
    if row is not None:
        return bool(row.key_hash) and _same(_hash(supplied), row.key_hash)
    development = os.environ.get("FLASK_ENV", "production") == "development"
    shared = os.environ.get("DEVICE_INGEST_KEY")
    # In production the shared key works only if explicitly switched back on.
    if shared and (development or os.environ.get("ALLOW_SHARED_DEVICE_KEY") == "true"):
        return _same(supplied, shared)
    return development and not shared


def _save(device_id: str, key_hash):
    row = db.session.get(DeviceKey, device_id) or DeviceKey(device_id=device_id)
    row.key_hash = key_hash
    row.updated_at = datetime.now(timezone.utc)
    db.session.add(row)
    db.session.commit()


def issue_key(device_id: str) -> str:
    """Create or rotate. The old key stops working at once."""
    key = secrets.token_urlsafe(32)
    _save(device_id, _hash(key))
    return key


def revoke_key(device_id: str):
    _save(device_id, None)
