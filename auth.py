"""Supabase Auth token validation and database-backed role checks.

The access token is validated by Supabase Auth's /user endpoint. No JWT
signature is trusted locally and no service-role secret is exposed.
"""
from functools import wraps
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json
import os

from flask import g, jsonify, request
from models import UserProfile


def _supabase_user(token):
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_ANON_KEY", "")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_ANON_KEY are required for operator auth")
    req = Request(
        f"{url}/auth/v1/user",
        headers={"apikey": key, "Authorization": f"Bearer {token}"},
        method="GET",
    )
    try:
        with urlopen(req, timeout=8) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise ValueError("Invalid or expired Supabase access token") from exc


def require_roles(*roles):
    """Require a valid Supabase access token and an active profile role."""
    allowed = set(roles)

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            scheme, _, token = header.partition(" ")
            if scheme.lower() != "bearer" or not token.strip():
                return jsonify({"error": "authentication_required"}), 401
            try:
                identity = _supabase_user(token.strip())
            except RuntimeError:
                return jsonify({"error": "auth_not_configured"}), 503
            except ValueError:
                return jsonify({"error": "invalid_or_expired_token"}), 401

            user_id = identity.get("id")
            if not user_id:
                return jsonify({"error": "invalid_auth_identity"}), 401

            profile = UserProfile.query.filter_by(user_id=user_id, is_active=True).first()
            if profile is None:
                return jsonify({"error": "operator_profile_not_found"}), 403
            if profile.role not in allowed:
                return jsonify({"error": "insufficient_permissions"}), 403

            g.operator = {
                "id": str(profile.user_id),
                "role": profile.role,
                "display_name": profile.display_name,
            }
            return view(*args, **kwargs)
        return wrapped
    return decorator


def require_identity(view):
    """A valid Supabase token, with or without a profile (used by owner signup)."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return jsonify({"error": "authentication_required"}), 401
        try:
            g.identity = _supabase_user(token.strip())
        except RuntimeError:
            return jsonify({"error": "auth_not_configured"}), 503
        except ValueError:
            return jsonify({"error": "invalid_or_expired_token"}), 401
        if not g.identity.get("id"):
            return jsonify({"error": "invalid_auth_identity"}), 401
        return view(*args, **kwargs)
    return wrapped
