"""
store.py
--------
Database access layer. Replaces load_database() / save_database() in
routes/main.py.

Design goal: routes/main.py and static/js/app.js should not need to care
that storage changed. Every function here returns the same dict shapes
the JSON file produced, so /api/database keeps returning exactly what the
frontend already parses.

The old pattern was read-whole-file, mutate in Python, write-whole-file.
That is replaced by targeted queries and writes, which fixes two real
bugs at once:

  * Lost updates. Two requests arriving together both read the file, both
    mutated their own copy, and whichever wrote last erased the other's
    change. A bottle scan and a batch creation at the same moment meant
    one of them silently never happened.
  * Data loss on deploy. The file sat on an ephemeral filesystem.
"""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from models import (
    db, Batch, Bottle, VerificationEvent, Gateway, Device, Reading,
    HarvestRecord, Meta,
)

SCHEMA_VERSION = "1.0-postgres"
NOTE = "Postgres (Supabase). Lid codes are stored server-side and never served to clients."


def display_now() -> str:
    return datetime.now().strftime("%d %b %Y, %H:%M")


def display_date() -> str:
    return datetime.now().strftime("%d %b %Y")


# --------------------------------------------------------------------------
# Whole-database view (what /api/database returns)
# --------------------------------------------------------------------------

def public_database(owner_id: str | None = None, is_admin: bool = False) -> dict:
    """Return only records owned by the operator; admins can see all records."""
    if is_admin:
        batches = Batch.query.order_by(Batch.created_at).all()
        gateways = Gateway.query.all()
        harvest_query = HarvestRecord.query
    else:
        if not owner_id:
            raise ValueError("owner_id is required for non-admin database access")
        batches = Batch.query.filter_by(owner_id=owner_id).order_by(Batch.created_at).all()
        gateways = Gateway.query.filter_by(owner_id=owner_id).all()
        harvest_query = HarvestRecord.query.filter_by(owner_id=owner_id)

    batch_ids = [b.id for b in batches]
    gateway_ids = [g.id for g in gateways]
    bottles = Bottle.query.filter(Bottle.batch.in_(batch_ids)).order_by(Bottle.created_at).all() if batch_ids else []
    devices = Device.query.filter(Device.gateway.in_(gateway_ids)).all() if gateway_ids else []
    return {
        "schema_version": SCHEMA_VERSION,
        "note": NOTE,
        "batches": [b.to_dict() for b in batches],
        "bottles": [b.to_dict() for b in bottles],
        "gateways": [g.to_dict() for g in gateways],
        "devices": [d.to_dict() if is_admin else
                    {**d.to_dict(include_readings=False), "readings": recent_readings(d.id, since=owner_since(d.id))}
                    for d in devices],
    }


# --------------------------------------------------------------------------
# Lookups
# --------------------------------------------------------------------------

def owner_since(device_id: str):
    """Earliest reading time the device's current owner may see (None = all)."""
    return (db.session.query(Gateway.owner_since)
            .join(Device, Device.gateway == Gateway.id)
            .filter(Device.id == device_id).scalar())


def hive_owned_by_other(hive, owner_id) -> bool:
    """True if a registered device places this hive on someone else's gateway."""
    if not hive:
        return False
    owners = {str(o) for (o,) in db.session.query(Gateway.owner_id)
              .join(Device, Device.gateway == Gateway.id)
              .filter(Device.hive == str(hive), Gateway.owner_id.isnot(None))}
    return bool(owners) and str(owner_id) not in owners


def find_bottle(token: str) -> Bottle | None:
    if not token:
        return None
    return db.session.get(Bottle, token)


def find_batch(batch_id: str) -> Batch | None:
    if not batch_id:
        return None
    return db.session.get(Batch, batch_id)


def find_device(device_id: str) -> Device | None:
    if not device_id:
        return None
    return db.session.get(Device, device_id)


# --------------------------------------------------------------------------
# Writes
# --------------------------------------------------------------------------

def create_batch(payload: dict, owner_id: str | None = None) -> Batch:
    batch = Batch(
        id=payload.get("id") or ("HC-" + uuid4().hex[:8].upper()),
        hive=payload.get("hive", ""),
        location=payload.get("location", ""),
        qty=payload.get("qty"),
        date=payload.get("date") or display_date(),
        quality=payload.get("quality", "Verified Demo"),
        owner_id=owner_id,
    )
    db.session.add(batch)
    db.session.commit()
    return batch


def create_bottle(payload: dict) -> Bottle:
    bottle = Bottle(
        token="HTV-" + uuid4().hex[:9].upper(),
        batch=payload.get("batch"),
        harvest=payload.get("harvest") or payload.get("batch"),
        hive=payload.get("hive", ""),
        product=payload.get("product", "Honey"),
        origin=payload.get("origin", ""),
        harvest_date=payload.get("harvestDate") or display_date(),
        moisture=payload.get("moisture"),
        status=payload.get("status", "ACTIVE"),
        scans=0,
    )
    bottle.set_code(f"{uuid4().hex[:4].upper()}-{uuid4().hex[:4].upper()}")
    db.session.add(bottle)
    db.session.commit()
    return bottle


def record_verification(bottle: Bottle, result: str, session: str,
                        note: str, tx_hash: str | None = None) -> dict:
    """
    Append a scan event and bump the counters, in one transaction.

    Under the old file store these three mutations could interleave with
    another request's write and be lost. Here they commit together or not
    at all.
    """
    now = display_now()

    # Increment in the database, not in Python. A read-modify-write such as
    # bottle.scans += 1 loses increments when two workers scan concurrently.
    # SQL's atomic expression serializes the updates at the row level.
    updated = (
        db.session.query(Bottle)
        .filter(Bottle.token == bottle.token)
        .update(
            {
                Bottle.scans: db.func.coalesce(Bottle.scans, 0) + 1,
                Bottle.last_scan: now,
            },
            synchronize_session=False,
        )
    )
    if updated != 1:
        db.session.rollback()
        raise LookupError("Bottle disappeared while recording verification")

    event = VerificationEvent(
        bottle_token=bottle.token, time=now, result=result,
        session=session, note=note, tx_hash=tx_hash,
    )
    db.session.add(event)
    # Counter update and event insert commit together or roll back together.
    db.session.commit()

    # The caller may still hold the Bottle instance loaded before the UPDATE.
    # Expire it so subsequent serialization reads the committed counter.
    db.session.expire(bottle)
    return event.to_dict()


def add_reading(device: Device, temperature: float, humidity: float,
                weight: float, activity: float,
                battery=None, prediction=None) -> dict:
    now = display_now()
    reading = Reading(
        device_id=device.id, time=now, temperature=temperature,
        humidity=humidity, weight=weight, activity=activity,
        prediction=prediction,
    )
    db.session.add(reading)
    device.last_reading = now
    device.status = "ONLINE"
    if battery is not None:
        try:
            device.battery = float(battery)
        except (TypeError, ValueError):
            pass
    db.session.commit()
    return reading.to_dict()


def recent_readings(device_id: str, limit: int = 50, since=None) -> list[dict]:
    """
    The old store capped at 50 by slicing the list before writing, which
    threw history away permanently. Here everything is kept and the cap
    applies only to what we return.
    """
    query = Reading.query.filter_by(device_id=device_id)
    if since:
        query = query.filter(Reading.created_at >= since)
    rows = (query.order_by(Reading.created_at.desc()).limit(limit).all())
    return [r.to_dict() for r in reversed(rows)]


# --------------------------------------------------------------------------
# Harvest records — previously localStorage only
# --------------------------------------------------------------------------

def list_harvests(limit: int = 500, owner_id: str | None = None, is_admin: bool = False) -> list[dict]:
    query = HarvestRecord.query if is_admin else HarvestRecord.query.filter_by(owner_id=owner_id)
    rows = query.order_by(HarvestRecord.created_at.desc()).limit(limit).all()
    return [h.to_dict() for h in reversed(rows)]


def create_harvest(payload: dict, status: str, reasons: list[str],
                   block_hash: str | None = None,
                   tx_hash: str | None = None,
                   owner_id: str | None = None) -> HarvestRecord:
    record = HarvestRecord(
        id=payload.get("id") or ("HI-" + uuid4().hex[:8].upper()),
        time=payload.get("time") or display_now(),
        hives=payload.get("hives") or [],
        drop=payload.get("drop"),
        extracted=payload.get("extracted"),
        recorded=payload.get("recorded"),
        moisture=payload.get("moisture"),
        status=status,
        reasons=reasons,
        block_hash=block_hash,
        tx_hash=tx_hash,
        owner_id=owner_id,
    )
    db.session.add(record)
    db.session.commit()
    return record


def hive_mismatch_counts(owner_id: str | None = None, is_admin: bool = False) -> dict:
    """
    How many mismatched harvests each hive appears in.

    Used by the Alerts page to surface repeat offenders. Computed
    server-side now, so it reflects every operator's records rather than
    only what this browser happens to have stored.
    """
    counts: dict[str, int] = {}
    query = HarvestRecord.query.filter_by(status="MISMATCH")
    if not is_admin:
        query = query.filter_by(owner_id=owner_id)
    for record in query.all():
        for entry in (record.hives or []):
            hive = entry.get("hive") if isinstance(entry, dict) else None
            if hive:
                counts[hive] = counts.get(hive, 0) + 1
    return counts


# --------------------------------------------------------------------------
# Stats
# --------------------------------------------------------------------------

def _readings_since(device_id, since) -> int:
    query = Reading.query.filter_by(device_id=device_id)
    return (query.filter(Reading.created_at >= since) if since else query).count()


def stats(owner_id: str | None = None, is_admin: bool = False) -> dict:
    batch_q = Batch.query if is_admin else Batch.query.filter_by(owner_id=owner_id)
    gateway_q = Gateway.query if is_admin else Gateway.query.filter_by(owner_id=owner_id)
    harvest_q = HarvestRecord.query if is_admin else HarvestRecord.query.filter_by(owner_id=owner_id)
    batch_ids = [row.id for row in batch_q.all()]
    gateway_ids = [row.id for row in gateway_q.all()]
    bottle_q = Bottle.query.filter(Bottle.batch.in_(batch_ids)) if batch_ids else Bottle.query.filter(False)
    device_q = Device.query.filter(Device.gateway.in_(gateway_ids)) if gateway_ids else Device.query.filter(False)
    total_harvests = harvest_q.count()
    mismatches = harvest_q.filter_by(status="MISMATCH").count()
    return {
        "batches": batch_q.count(),
        "bottles": bottle_q.count(),
        "devices": device_q.count(),
        "gateways": gateway_q.count(),
        "readings": sum(
            _readings_since(d.id, None if is_admin else owner_since(d.id)) for d in device_q.all()),
        "harvests": total_harvests,
        "harvest_mismatches": mismatches,
        # Scan totals must follow the same tenant boundary as bottle_q.
        # A global SUM here exposed every operator's aggregate activity.
        "total_scans": bottle_q.with_entities(
            db.func.coalesce(db.func.sum(Bottle.scans), 0)
        ).scalar(),
    }
