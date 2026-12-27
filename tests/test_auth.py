"""Tests for Supabase-backed operator role enforcement."""
import unittest
from unittest.mock import patch
from flask import Flask, jsonify
from models import db, UserProfile
from auth import require_roles


class OperatorAuthTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(
            TESTING=True,
            SQLALCHEMY_DATABASE_URI="sqlite://",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(self.app)
        with self.app.app_context():
            db.create_all()
            db.session.add(UserProfile(
                user_id="11111111-1111-1111-1111-111111111111",
                display_name="Test Beekeeper",
                role="beekeeper",
                is_active=True,
            ))
            db.session.commit()

        @self.app.get("/operator")
        @require_roles("admin", "beekeeper")
        def operator():
            from flask import g
            return jsonify(g.operator)

        @self.app.get("/admin")
        @require_roles("admin")
        def admin():
            return jsonify({"ok": True})

        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    @patch("auth._supabase_user", return_value={
        "id": "11111111-1111-1111-1111-111111111111"
    })
    def test_missing_token_is_rejected(self, _):
        response = self.client.get("/operator")
        self.assertEqual(response.status_code, 401)

    @patch("auth._supabase_user", side_effect=ValueError("expired"))
    def test_invalid_token_is_rejected(self, _):
        response = self.client.get(
            "/operator", headers={"Authorization": "Bearer expired"}
        )
        self.assertEqual(response.status_code, 401)

    @patch("auth._supabase_user", return_value={
        "id": "11111111-1111-1111-1111-111111111111"
    })
    def test_beekeeper_can_access_operator_route(self, _):
        response = self.client.get(
            "/operator", headers={"Authorization": "Bearer valid"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["role"], "beekeeper")

    @patch("auth._supabase_user", return_value={
        "id": "11111111-1111-1111-1111-111111111111"
    })
    def test_beekeeper_cannot_access_admin_route(self, _):
        response = self.client.get(
            "/admin", headers={"Authorization": "Bearer valid"}
        )
        self.assertEqual(response.status_code, 403)

    @patch("auth._supabase_user", return_value={
        "id": "22222222-2222-2222-2222-222222222222"
    })
    def test_missing_profile_is_rejected(self, _):
        response = self.client.get(
            "/operator", headers={"Authorization": "Bearer valid"}
        )
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
