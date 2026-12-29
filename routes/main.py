"""
routes/main.py
--------------
Same endpoints, same response shapes, Postgres underneath instead of
data/database.json.

static/js/app.js needs no changes for anything that already worked. The
only additions are the /api/harvests endpoints, which replace the
browser-local harvest history.
"""
from models import db, Device, DeviceKey, Gateway, Inspection, Reading
import device_auth
import real_anomaly


from pathlib import Path
from datetime import datetime, timezone
import io
import logging
import math
import os
import re
from uuid import uuid4

from flask import Blueprint, jsonify, request, send_file, g
import qrcode
import pandas as pd

import blockchain
import ml_predictor
import integrity
from sensor_quality import assess_sensor_quality
import store
from auth import require_identity, require_roles
from models import UserProfile
from rate_limit import allow
from public_url import public_base_url
from models import db

main_bp = Blueprint("main", __name__)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent


@main_bp.get("/api/sensor-data/<device_id>/anomaly")
@require_roles("admin", "beekeeper", "viewer")
def api_sensor_anomaly(device_id):
    operator = g.operator
    is_admin = operator["role"] == "admin"

    query = (
        db.session.query(Device)
        .join(Gateway, Device.gateway == Gateway.id)
        .filter(Device.id == device_id)
    )

    if not is_admin:
        query = query.filter(Gateway.owner_id == operator["id"])

    device = query.first()

    if not device:
        return jsonify({"error": "device_not_found"}), 404

    rows = (
        Reading.query
        .filter_by(device_id=device_id)
        .filter(Reading.created_at >= (_since(device_id) or datetime.min))
        .order_by(Reading.created_at.desc())
        .limit(1000)
        .all()
    )

    readings = [
        {
            "created_at": r.created_at,
            "temperature": r.temperature,
            "humidity": r.humidity,
            "weight": r.weight,
        }
        for r in rows
    ]

    if not readings:
        return jsonify({"error": "no_sensor_readings"}), 404

    try:
        return jsonify(real_anomaly.predict(readings))
    except Exception:
        logger.exception("Real-data anomaly prediction failed")
        return jsonify({"error": "anomaly_prediction_failed"}), 500


# --------------------------------------------------------------------------
# pages
# --------------------------------------------------------------------------

@main_bp.get("/")
def index():
    # Sent as a plain file so Jinja never parses the page's JavaScript.
    return send_file(BASE_DIR / "templates" / "home.html")


@main_bp.get("/app")
def operator_app():
    return send_file(BASE_DIR / "templates" / "home.html")


@main_bp.get("/api/auth/config")
def api_auth_config():
    """Expose only the public Supabase project URL and anon key to the browser."""
    return jsonify({
        "url": os.environ.get("SUPABASE_URL", "").rstrip("/"),
        "anon_key": os.environ.get("SUPABASE_ANON_KEY", ""),
    })


@main_bp.get("/api/me")
@require_roles("admin", "beekeeper", "viewer")
def api_current_operator():
    """Return the authenticated operator profile; role is resolved server-side."""
    from flask import g
    return jsonify({"authenticated": True, "operator": g.operator})


@main_bp.get("/api/health")
def health():
    """Also what the Supabase keepalive workflow pings -- it runs a real
    query, which is what counts as activity against the 7-day pause."""
    try:
        db.session.execute(db.text("SELECT 1"))
        database = "up"
    except Exception:                                    # noqa: BLE001
        logger.exception("Database health check failed")
        database = "down"

    return jsonify({
        "status": "ok" if database == "up" else "degraded",
        "service": "HiveTrust AI",
        "python_database": "Postgres (Supabase)",
        "database": database,
        "blockchain_configured": blockchain.is_configured(),
        "ml_model_loaded": ml_predictor.is_available(),
    }), (200 if database == "up" else 503)


@main_bp.get("/api/database")
@require_roles("admin", "beekeeper", "viewer")
def api_database():
    operator = g.operator
    return jsonify(store.public_database(owner_id=operator["id"], is_admin=operator["role"] == "admin"))


@main_bp.get("/api/stats")
@require_roles("admin", "beekeeper", "viewer")
def api_stats():
    operator = g.operator
    return jsonify(store.stats(owner_id=operator["id"], is_admin=operator["role"] == "admin"))


# --------------------------------------------------------------------------
# bottles
# --------------------------------------------------------------------------

@main_bp.get("/api/bottles/<token>")
def api_bottle(token):
    bottle = store.find_bottle(token)
    if not bottle:
        return jsonify({"error": "not_found"}), 404
    return jsonify(_basic_bottle(bottle))


def _basic_bottle(bottle):
    """What anyone holding the QR may see, before the lid code is checked."""
    data = bottle.to_dict()
    return {key: data[key] for key in
            ("token", "product", "origin", "batch", "harvest", "harvestDate")}


@main_bp.post("/api/bottles")
@require_roles("admin", "beekeeper")
def api_create_bottle():
    payload = request.get_json(silent=True) or {}
    if not payload.get("batch"):
        return jsonify({"error": "batch is required"}), 400

    batch = store.find_batch(payload["batch"])
    if not batch:
        return jsonify({"error": "unknown_batch"}), 404
    if g.operator["role"] != "admin" and batch.owner_id != g.operator["id"]:
        return jsonify({"error": "forbidden"}), 403
    if _not_your_hive(payload.get("hive")):
        return jsonify({"error": "forbidden"}), 403

    try:
        bottle = store.create_bottle(payload)
    except Exception:                                    # noqa: BLE001
        db.session.rollback()
        logger.exception("Failed to create bottle for batch %s",
                         payload.get("batch"))
        return jsonify({"error": "storage_failed"}), 500

    # The lid code IS returned here, once, because whoever registers the
    # bottle has to physically print it. It is never served again.
    return jsonify(bottle.to_dict(include_code=True)), 201


# --------------------------------------------------------------------------
# batches
# --------------------------------------------------------------------------

@main_bp.post("/api/batches")
@require_roles("admin", "beekeeper")
def api_create_batch():
    payload = request.get_json(silent=True) or {}
    batch_id = payload.get("id") or ("HC-" + uuid4().hex[:8].upper())

    if store.find_batch(batch_id):
        return jsonify({"error": "batch_id_exists"}), 409
    if _not_your_hive(payload.get("hive")):
        return jsonify({"error": "forbidden"}), 403

    try:
        batch = store.create_batch({**payload, "id": batch_id}, owner_id=g.operator["id"])
    except Exception:                                    # noqa: BLE001
        db.session.rollback()
        logger.exception("Failed to persist batch %s", batch_id)
        return jsonify({"error": "storage_failed"}), 500

    return jsonify(batch.to_dict()), 201


@main_bp.get("/api/batches/<batch_id>")
@require_roles("admin", "beekeeper", "viewer")
def api_get_batch(batch_id):
    batch = store.find_batch(batch_id)
    # Same answer for "missing" and "not yours", so ids cannot be probed.
    if not batch or (g.operator["role"] != "admin" and batch.owner_id != g.operator["id"]):
        return jsonify({"error": "not_found"}), 404
    return jsonify(batch.to_dict())


# --------------------------------------------------------------------------
# QR
# --------------------------------------------------------------------------

@main_bp.get("/api/qr/<token>")
def api_qr(token):
    if not store.find_bottle(token):
        return jsonify({"error": "not_found"}), 404

    base = public_base_url(os.environ.get("PUBLIC_BASE_URL"), request.host_url,
                           request.headers.get("X-Forwarded-Proto", ""))
    verify_url = f"{base}/?v={token}"
    img = qrcode.make(verify_url, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


# --------------------------------------------------------------------------
# inspections: what was really seen in the hive, kept as future training data
# --------------------------------------------------------------------------

@main_bp.post("/api/inspections")
@require_roles("admin", "beekeeper")
def api_create_inspection():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "invalid_json"}), 400
    hive = str(data.get("hive") or "").strip()
    health = str(data.get("health") or "").strip().lower()
    if not hive or len(hive) > 20 or health not in ("healthy", "weak", "sick"):
        return jsonify({"error": "hive_and_health_required"}), 400
    try:
        frames, harvest = (None if data.get(k) in (None, "") else float(data[k])
                           for k in ("bee_frames", "harvest_kg"))
        if any(v is not None and not 0 <= v <= 1000 for v in (frames, harvest)):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "invalid_numbers"}), 400
    row = Inspection(hive=hive, owner_id=g.operator["id"], health=health,
                     bee_frames=frames, harvest_kg=harvest,
                     notes=str(data.get("notes") or "")[:500])
    db.session.add(row)
    db.session.commit()
    return jsonify({"status": "Inspection saved", **row.to_dict()}), 201


@main_bp.get("/api/inspections")
@require_roles("admin", "beekeeper", "viewer")
def api_list_inspections():
    query = Inspection.query
    if g.operator["role"] != "admin":
        query = query.filter_by(owner_id=g.operator["id"])
    return jsonify([row.to_dict() for row in query.order_by(Inspection.id)])


# --------------------------------------------------------------------------
# sensors
# --------------------------------------------------------------------------

@main_bp.post("/api/sensor-data")
def api_sensor_data():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("device_id"), str) or not payload["device_id"].strip():
        return jsonify({"error": "invalid_json",
                        "detail": "device_id is required"}), 400

    # The key is checked against the device the reading claims to come from.
    if not device_auth.is_authorized(payload["device_id"], request.headers.get("X-Device-Key", "")):
        return jsonify({"error": "unauthorized"}), 401

    try:
        values = {
            "temperature": float(payload["temperature"]),
            "humidity": float(payload["humidity"]),
            "weight": float(payload["weight"]),
            # Optional: a node without an activity sensor leaves it out.
            "activity": None if payload.get("activity") is None else float(payload["activity"]),
        }
        if not all(math.isfinite(value) for value in values.values() if value is not None):
            raise ValueError("values must be finite")
        if not 0 <= values["humidity"] <= 100:
            raise ValueError("humidity must be between 0 and 100")
        if values["weight"] < 0 or (values["activity"] or 0) < 0:
            raise ValueError("weight and activity must be non-negative")
        temperature, humidity = values["temperature"], values["humidity"]
        weight, activity = values["weight"], values["activity"]
    except (KeyError, TypeError, ValueError) as exc:
        return jsonify({"error": "invalid_sensor_values", "detail": str(exc)}), 400

    device = store.find_device(payload["device_id"])
    if not device:
        return jsonify({"error": "unknown_device"}), 404

    prediction = None
    if activity is not None:  # the risk model cannot run without it
        try:
            prediction = ml_predictor.predict(temperature, humidity, weight, activity)
        except RuntimeError:
            pass      # model not trained yet; ingestion still succeeds

    try:
        reading = store.add_reading(
            device, temperature, humidity, weight, activity,
            battery=payload.get("battery"), prediction=prediction,
        )
    except Exception:                                    # noqa: BLE001
        db.session.rollback()
        logger.exception("Failed to persist reading for %s", device.id)
        return jsonify({"error": "storage_failed"}), 500

    return jsonify({"stored": True, "device_id": device.id,
                    "reading": reading, "prediction": prediction})


def _since(device_id):
    return None if g.operator["role"] == "admin" else store.owner_since(device_id)


def _not_your_hive(*hives):
    return g.operator["role"] != "admin" and any(
        store.hive_owned_by_other(h, g.operator["id"]) for h in hives)


def _can_read_device(device_id):
    """Admins may read any device; others only devices on their own gateway."""
    query = (
        db.session.query(Device.id)
        .join(Gateway, Device.gateway == Gateway.id)
        .filter(Device.id == device_id)
    )
    if g.operator["role"] != "admin":
        query = query.filter(Gateway.owner_id == g.operator["id"])
    return query.first() is not None


@main_bp.get("/api/sensor-data/<device_id>")
@require_roles("admin", "beekeeper", "viewer")
def api_sensor_history(device_id):
    if not _can_read_device(device_id):
        return jsonify({"error": "unknown_device"}), 404
    try:
        limit = min(max(int(request.args.get("limit", 50)), 1), 500)
    except ValueError:
        return jsonify({"error": "invalid_limit"}), 400
    return jsonify({"device_id": device_id,
                    "readings": store.recent_readings(device_id, limit, _since(device_id))})


@main_bp.get("/api/sensor-data/<device_id>/quality")
@require_roles("admin", "beekeeper", "viewer")
def api_sensor_quality(device_id):
    """Screen recent telemetry for data-quality issues, not bee-health events."""
    if not _can_read_device(device_id):
        return jsonify({"error": "unknown_device"}), 404
    try:
        limit = min(max(int(request.args.get("limit", 200)), 10), 500)
    except (TypeError, ValueError):
        return jsonify({"error": "invalid_limit"}), 400

    readings = store.recent_readings(device_id, limit, _since(device_id))
    if not readings:
        return jsonify({"device_id": device_id, "assessed": 0,
                        "flagged": 0, "flag_counts": {}, "readings": []})

    frame = pd.DataFrame(readings)
    frame["time"] = pd.to_datetime(frame["time"], errors="coerce", utc=True)
    checked = assess_sensor_quality(frame)
    output = []
    for row in checked.to_dict(orient="records"):
        flags = [flag for flag in str(row.get("quality_flags", "")).split(";") if flag]
        output.append({
            "time": row["time"].isoformat() if pd.notna(row["time"]) else None,
            "weight": row.get("weight"),
            "gap_minutes": None if pd.isna(row.get("telemetry_gap_minutes")) else round(float(row["telemetry_gap_minutes"]), 2),
            "weight_change_kg": None if pd.isna(row.get("weight_change_kg")) else round(float(row["weight_change_kg"]), 2),
            "flags": flags,
            "note": row.get("quality_note", ""),
        })
    flagged = [row for row in output if row["flags"]]
    counts = {}
    for row in flagged:
        for flag in row["flags"]:
            counts[flag] = counts.get(flag, 0) + 1
    return jsonify({
        "device_id": device_id,
        "assessed": len(output),
        "flagged": len(flagged),
        "flag_counts": counts,
        "interpretation": "Telemetry screening only; flags do not diagnose bee health or identify physical causes.",
        "readings": output,
    })


# --------------------------------------------------------------------------
# verification
# --------------------------------------------------------------------------

@main_bp.post("/api/verify")
def api_verify():
    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "invalid_json"}), 400

    token = payload.get("token", "")
    code = (payload.get("code") or "").strip().upper()

    bottle = store.find_bottle(token)
    if not bottle:
        return jsonify({"error": "unknown_token"}), 404

    # Checked before any blockchain write, which costs gas on every call.
    if not (allow(("bottle", token), 5, 600) and allow("all", 60, 60)):
        return jsonify({"error": "too_many_attempts"}), 429

    session_id = "S-" + uuid4().hex[:8].upper()

    if not bottle.code_matches(code):
        result, note = "FAILED_CODE", "Incorrect hidden code"
    else:
        recent = bottle.events[-5:]
        suspicious = (
            sum(1 for e in recent
                if e.result in ("AUTHENTIC", "AUTHENTIC_FIRST_SCAN")) >= 2
            or (bottle.scans or 0) >= 4
        )
        result = "POSSIBLE_CLONE" if suspicious else "AUTHENTIC"
        note = ("Code used repeatedly; possible copy, needs a check" if suspicious
                else "Valid physical credential")

    # Anchor to Sepolia first so the tx hash is stored with the event
    # rather than floating loose. Best-effort: a slow testnet must never
    # break verification.
    blockchain_info = None
    tx_hash = None
    if blockchain.is_configured():
        try:
            blockchain_info = blockchain.add_record(
                "BOTTLE_VERIFICATION",
                {"token": token, "result": result,
                 "session": session_id, "time": store.display_now()},
            )
            tx_hash = blockchain_info.get("tx_hash")
        except Exception:                                # noqa: BLE001
            logger.exception("Blockchain write failed for %s", session_id)

    try:
        store.record_verification(bottle, result, session_id, note, tx_hash)
    except Exception:                                    # noqa: BLE001
        db.session.rollback()
        logger.exception("Failed to persist verification event")

    return jsonify({
        "result": result,
        "session": session_id,
        "note": note,
        "bottle": (_basic_bottle(bottle) if result == "FAILED_CODE"
                   else bottle.to_dict()),
        "batch": (None if result == "FAILED_CODE" or not (batch := store.find_batch(bottle.batch))
                  else batch.to_dict()),
        "blockchain": blockchain_info,
    })


# --------------------------------------------------------------------------
# harvest integrity -- previously localStorage only
# --------------------------------------------------------------------------

@main_bp.get("/api/harvests")
@require_roles("admin", "beekeeper", "viewer")
def api_list_harvests():
    operator = g.operator
    is_admin = operator["role"] == "admin"
    return jsonify({
        "harvests": store.list_harvests(owner_id=operator["id"], is_admin=is_admin),
        "mismatch_counts": store.hive_mismatch_counts(owner_id=operator["id"], is_admin=is_admin),
    })


@main_bp.post("/api/register-owner")
@require_identity
def api_register_owner():
    """Turn a new signup into a hive owner. This can never grant admin."""
    meta = g.identity.get("user_metadata") or {}
    if meta.get("account_type") != "hive_owner":
        return jsonify({"error": "not_an_owner_signup"}), 403
    profile = db.session.get(UserProfile, g.identity["id"])
    if profile is None:
        profile = UserProfile(user_id=g.identity["id"], role="viewer", is_active=True,
                              display_name=str(meta.get("display_name", ""))[:120])
        db.session.add(profile)
    if not profile.is_active:
        return jsonify({"error": "account_disabled"}), 403
    if profile.role == "viewer":
        profile.role = "beekeeper"
    db.session.commit()
    return jsonify({"role": profile.role})


@main_bp.get("/api/admin/overview")
@require_roles("admin")
def api_admin_overview():
    users = UserProfile.query.order_by(UserProfile.created_at).all()
    return jsonify({
        "users": [{"id": str(u.user_id), "name": u.display_name, "role": u.role,
                   "active": u.is_active} for u in users],
        "gateways": [{"id": x.id, "apiary": x.apiary,
                      "owner_id": str(x.owner_id) if x.owner_id else ""}
                     for x in Gateway.query.order_by(Gateway.id).all()],
    })


@main_bp.post("/api/admin/users/<user_id>")
@require_roles("admin")
def api_admin_set_active(user_id):
    active = (request.get_json(silent=True) or {}).get("active")
    profile = db.session.get(UserProfile, user_id)
    if profile is None or not isinstance(active, bool):
        return jsonify({"error": "invalid_request"}), 400
    if profile.role == "admin":
        return jsonify({"error": "cannot_change_admin"}), 400
    profile.is_active = active
    db.session.commit()
    return jsonify({"ok": True})


@main_bp.get("/api/admin/devices")
@require_roles("admin")
def api_admin_devices():
    keys = {k.device_id: k.key_hash for k in DeviceKey.query.all()}
    return jsonify({"devices": [
        {"id": d.id, "gateway": d.gateway,
         "key": "shared" if d.id not in keys else "active" if keys[d.id] else "revoked"}
        for d in Device.query.order_by(Device.id).all()]})


@main_bp.post("/api/admin/devices")
@require_roles("admin")
def api_admin_add_device():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "invalid_json"}), 400
    device_id, gateway_id, hive = (str(data.get(k) or "").strip()
                                   for k in ("device_id", "gateway_id", "hive"))
    limits = ((device_id, 30), (gateway_id, 30), (hive, 20))
    if not all(re.fullmatch(r"[A-Za-z0-9_-]+", v) and len(v) <= n for v, n in limits):
        return jsonify({"error": "letters_digits_dash_only"}), 400
    if db.session.get(Device, device_id) is not None:
        return jsonify({"error": "device_already_exists"}), 409
    if db.session.get(Gateway, gateway_id) is None:
        apiary = str(data.get("apiary") or "").strip()[:120]
        db.session.add(Gateway(id=gateway_id, apiary=apiary, status="ONLINE"))
        db.session.flush()
    db.session.add(Device(id=device_id, hive=hive, gateway=gateway_id, status="OFFLINE"))
    db.session.commit()
    logger.info("Device %s added by admin %s", device_id, g.operator["id"])
    return jsonify({"id": device_id, "gateway": gateway_id}), 201


@main_bp.post("/api/admin/devices/<device_id>/<action>")
@require_roles("admin")
def api_admin_device_key(device_id, action):
    if action not in ("key", "revoke") or db.session.get(Device, device_id) is None:
        return jsonify({"error": "not_found"}), 404
    logger.info("Device %s: %s by admin %s", device_id, action, g.operator["id"])
    if action == "revoke":
        device_auth.revoke_key(device_id)
        return jsonify({"key_status": "revoked"})
    response = jsonify({"key": device_auth.issue_key(device_id)})   # shown once
    response.headers["Cache-Control"] = "no-store"
    return response, 201


@main_bp.post("/api/admin/gateways/<gateway_id>")
@require_roles("admin")
def api_admin_assign_gateway(gateway_id):
    owner_id = (request.get_json(silent=True) or {}).get("owner_id") or None
    gateway = db.session.get(Gateway, gateway_id)
    if gateway is None or (owner_id and db.session.get(UserProfile, owner_id) is None):
        return jsonify({"error": "invalid_request"}), 400
    if owner_id:
        profile = db.session.get(UserProfile, owner_id)
        if profile.role != "beekeeper" or not profile.is_active:
            return jsonify({"error": "not_an_active_owner"}), 400
    if str(gateway.owner_id or "") != str(owner_id or ""):
        gateway.owner_since = datetime.now(timezone.utc).replace(tzinfo=None)
    gateway.owner_id = owner_id
    db.session.commit()
    return jsonify({"ok": True})


@main_bp.post("/api/harvests")
@require_roles("admin", "beekeeper")
def api_create_harvest():
    """
    Record a harvest and run the integrity rules server-side.

    The verdict is computed here, not in the browser. Previously the
    operator being audited could edit the audit; now the status and
    reasons are assigned by the server and the client cannot override
    them -- any `status` in the request body is ignored.
    """
    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "invalid_json"}), 400

    hives = payload.get("hives") or []
    if not hives:
        return jsonify({"error": "at least one hive is required"}), 400

    # The integrity engine recomputes aggregate weight drop from the
    # individual hive readings. Never persist or anchor a client-supplied
    # aggregate that could disagree with those source measurements.
    status, reasons, evidence = integrity.evaluate(payload)
    # Missing drop_kg means the payload failed structural validation.
    # Do not persist malformed values or index absent keys.
    if "drop_kg" not in evidence:
        return jsonify({
            "error": "invalid_harvest",
            "status": status,
            "reasons": reasons,
            "evidence": evidence,
        }), 400

    payload["drop"] = evidence["drop_kg"]
    if _not_your_hive(*[h.get("hive") for h in hives]):
        return jsonify({"error": "forbidden"}), 403

    tx_hash = None
    blockchain_info = None
    if blockchain.is_configured():
        try:
            blockchain_info = blockchain.add_record(
                "HARVEST_VERIFICATION",
                {"hives": hives, "drop": evidence["drop_kg"],
                 "extracted": evidence["extracted_kg"],
                 "recorded": evidence["recorded_kg"],
                 "moisture": evidence.get("moisture_pct"),
                 "status": status, "time": store.display_now()},
            )
            tx_hash = blockchain_info.get("tx_hash")
        except Exception:                                # noqa: BLE001
            logger.exception("Blockchain write failed for harvest")

    try:
        record = store.create_harvest(
            payload, status, reasons,
            block_hash=(blockchain_info or {}).get("data_hash"),
            tx_hash=tx_hash,
            owner_id=g.operator["id"],
        )
    except Exception:                                    # noqa: BLE001
        db.session.rollback()
        logger.exception("Failed to persist harvest record")
        return jsonify({"error": "storage_failed"}), 500

    return jsonify({
        "harvest": record.to_dict(),
        "status": status,
        "reasons": reasons,
        "evidence": evidence,
        "blockchain": blockchain_info,
    }), 201


@main_bp.get("/api/integrity/audit")
@require_roles("admin", "beekeeper", "viewer")
def api_integrity_audit():
    """
    Supply-chain-wide audit.

    Everything under /api/harvests asks "was THIS harvest honest?". This
    asks a different and harder question: "where in this supply chain
    does the arithmetic fail?"

    The checks are cross-record, which is the point. An individual
    harvest can be made internally consistent by anyone willing to write
    three numbers that agree. A whole season of records that still agree
    with each other, and with the number of hives on the ground, is much
    harder to fabricate.
    """
    try:
        operator = g.operator
        is_admin = operator["role"] == "admin"
        harvests = store.list_harvests(
            owner_id=operator["id"], is_admin=is_admin
        )
        batches = store.public_database(
            owner_id=operator["id"], is_admin=is_admin
        )["batches"]
        report = integrity.audit_all(harvests, batches)
        report["batches_checked"] = len(batches)
        report["harvests_checked"] = len(harvests)
        report["generated_at"] = datetime.now(timezone.utc).isoformat()
        return jsonify(report)
    except Exception:  # noqa: BLE001
        db.session.rollback()
        logger.exception("Supply-chain integrity audit failed")
        return jsonify({
            "error": "integrity_audit_failed",
            "detail": "The audit could not be completed. Please retry.",
        }), 503


@main_bp.post("/api/harvests/evaluate")
def api_evaluate_harvest():
    """Dry run: check a harvest without saving it, for live UI feedback."""
    payload = request.get_json(silent=True) or {}
    status, reasons, evidence = integrity.evaluate(payload)
    return jsonify({"status": status, "reasons": reasons,
                    "evidence": evidence})


# --------------------------------------------------------------------------
# blockchain + ML
# --------------------------------------------------------------------------

@main_bp.get("/api/blockchain/status")
def api_blockchain_status():
    problem = blockchain.config_problem()
    if problem:
        # 200, not an error status: the app is working fine, on-chain
        # anchoring is simply switched off. The UI says so plainly.
        return jsonify({"configured": False, "reason": problem})
    try:
        return jsonify({"configured": True,
                        "total_records": blockchain.get_total_records()})
    except Exception as exc:                             # noqa: BLE001
        logger.warning("Blockchain unreachable: %s", exc)
        return jsonify({"configured": True, "error": "unreachable"}), 503


@main_bp.post("/api/predict")
def api_predict():
    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "invalid_json"}), 400
    try:
        temperature = float(payload["temperature"])
        humidity = float(payload["humidity"])
        weight = float(payload["weight"])
        activity = float(payload["activity"])
        if not all(math.isfinite(v) for v in (temperature, humidity, weight, activity)):
            raise ValueError("values must be finite")
        if not 0 <= humidity <= 100 or weight < 0 or activity < 0:
            raise ValueError("humidity must be 0-100; weight and activity must be non-negative")
    except (KeyError, TypeError, ValueError) as exc:
        return jsonify({"error": "invalid_prediction_input", "detail": str(exc)}), 400

    try:
        return jsonify(ml_predictor.predict(temperature, humidity,
                                            weight, activity))
    except RuntimeError as exc:
        logger.error("ML model not available: %s", exc)
        return jsonify({"error": "model_not_trained", "detail": str(exc)}), 503
    except Exception:                                    # noqa: BLE001
        logger.exception("Prediction failed")
        return jsonify({"error": "prediction_failed"}), 500
