"""End-to-end Flask API tests using an isolated in-memory SQLite database.

No Supabase, external network, or blockchain calls are made by this suite.
"""
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

# Config is evaluated at import time. Force a development-only test config
# before importing the app; each test still overrides the database to memory.
os.environ["FLASK_ENV"] = "development"
os.environ["HIVETRUST_SECRET_KEY"] = "test-only-secret"
os.environ["DATABASE_URL"] = "sqlite://"

from app import create_app
from auth import _supabase_user as original_supabase_user
from models import db, UserProfile, Batch, Bottle


class ApiEndToEndTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            SQLALCHEMY_DATABASE_URI="sqlite://",
            SQLALCHEMY_ENGINE_OPTIONS={"poolclass": __import__("sqlalchemy").pool.StaticPool},
        )
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

        self.user_id = str(uuid4())
        db.session.add(UserProfile(
            user_id=self.user_id,
            display_name="API Test Beekeeper",
            role="beekeeper",
            is_active=True,
        ))
        db.session.commit()

        self.auth_patch = patch(
            "auth._supabase_user",
            return_value={"id": self.user_id},
        )
        self.auth_patch.start()
        self.blockchain_patch = patch(
            "routes.main.blockchain.is_configured", return_value=False
        )
        self.blockchain_patch.start()

    def tearDown(self):
        self.blockchain_patch.stop()
        self.auth_patch.stop()
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def auth(self):
        return {"Authorization": "Bearer test-access-token"}

    def test_protected_create_routes_reject_anonymous_requests(self):
        batch = self.client.post("/api/batches", json={
            "id": "E2E-BATCH-001", "hive": "E2E-H001", "qty": 2.0,
        })
        harvest = self.client.post("/api/harvests", json={
            "hives": [{"hive": "E2E-H001", "before": 10, "after": 8}],
            "extracted": 2, "recorded": 2, "moisture": 18,
        })
        bottle = self.client.post("/api/bottles", json={
            "batch": "E2E-BATCH-001", "hive": "E2E-H001",
        })
        self.assertEqual(batch.status_code, 401)
        self.assertEqual(harvest.status_code, 401)
        self.assertEqual(bottle.status_code, 401)

    def test_batch_bottle_public_snapshot_and_verification_flow(self):
        batch_response = self.client.post("/api/batches", headers=self.auth(), json={
            "id": "E2E-BATCH-001", "hive": "E2E-H001",
            "location": "Test apiary", "qty": 2.0,
        })
        self.assertEqual(batch_response.status_code, 201)
        self.assertEqual(
            self.client.get("/api/batches/E2E-BATCH-001", headers=self.auth()).status_code, 200
        )

        bottle_response = self.client.post("/api/bottles", headers=self.auth(), json={
            "batch": "E2E-BATCH-001", "hive": "E2E-H001",
            "product": "Test honey", "origin": "Test apiary", "moisture": 18,
        })
        self.assertEqual(bottle_response.status_code, 201)
        bottle = bottle_response.get_json()
        self.assertTrue(bottle.get("code"))
        token = bottle["token"]

        public_bottle = self.client.get(f"/api/bottles/{token}").get_json()
        self.assertNotIn("code", public_bottle)
        snapshot = self.client.get("/api/database", headers=self.auth()).get_json()
        self.assertNotIn("code", snapshot["bottles"][0])

        verify = self.client.post("/api/verify", json={
            "token": token, "code": bottle["code"],
        })
        self.assertEqual(verify.status_code, 200)
        self.assertEqual(verify.get_json()["result"], "AUTHENTIC")
        self.assertEqual(verify.get_json()["bottle"]["scans"], 1)
        self.assertNotIn("scans", public_bottle)

    def test_harvest_is_evaluated_server_side_and_audit_reads_saved_data(self):
        response = self.client.post("/api/harvests", headers=self.auth(), json={
            "hives": [{"hive": "E2E-H002", "before": 50, "after": 42}],
            "extracted": 14,
            "recorded": 8,
            "moisture": 18,
            "status": "MATCH",  # must be ignored; server computes the verdict
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["status"], "MISMATCH")

        listed = self.client.get("/api/harvests", headers=self.auth()).get_json()
        self.assertEqual(len(listed["harvests"]), 1)
        self.assertEqual(listed["harvests"][0]["status"], "MISMATCH")

        audit = self.client.get("/api/integrity/audit", headers=self.auth())
        self.assertEqual(audit.status_code, 200)
        self.assertEqual(audit.get_json()["harvests_checked"], 1)

    def test_invalid_bottle_code_is_recorded_as_failed_verification(self):
        self.client.post("/api/batches", headers=self.auth(), json={
            "id": "E2E-BATCH-002", "hive": "E2E-H003", "qty": 1.0,
        })
        created = self.client.post("/api/bottles", headers=self.auth(), json={
            "batch": "E2E-BATCH-002", "hive": "E2E-H003",
        }).get_json()
        response = self.client.post("/api/verify", json={
            "token": created["token"], "code": "WRONG-CODE",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["result"], "FAILED_CODE")

    def test_stats_scan_total_is_scoped_to_authenticated_owner(self):
        own_batch = self.client.post("/api/batches", headers=self.auth(), json={
            "id": "E2E-OWN-BATCH", "hive": "OWN-HIVE", "qty": 2.0,
        })
        self.assertEqual(own_batch.status_code, 201)
        own_bottle = self.client.post("/api/bottles", headers=self.auth(), json={
            "batch": "E2E-OWN-BATCH", "hive": "OWN-HIVE",
        }).get_json()

        other_id = str(uuid4())
        db.session.add(UserProfile(
            user_id=other_id, display_name="Other Beekeeper",
            role="beekeeper", is_active=True,
        ))
        db.session.add(Batch(
            id="E2E-OTHER-BATCH", hive="OTHER-HIVE", qty=5,
            owner_id=other_id,
        ))
        db.session.flush()
        db.session.add(Bottle(
            token="HTV-OTHER-TEST", code="OTHER-CODE",
            batch="E2E-OTHER-BATCH", scans=99,
        ))
        own_record = db.session.get(Bottle, own_bottle["token"])
        own_record.scans = 2
        db.session.commit()

        stats = self.client.get("/api/stats", headers=self.auth())
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.get_json()["total_scans"], 2)

    def test_unknown_batch_and_unknown_bottle_return_404(self):
        self.assertEqual(
            self.client.get("/api/batches/DOES-NOT-EXIST", headers=self.auth()).status_code, 404
        )
        response = self.client.post("/api/bottles", headers=self.auth(), json={
            "batch": "DOES-NOT-EXIST", "hive": "E2E-H001",
        })
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            self.client.get("/api/bottles/DOES-NOT-EXIST").status_code, 404
        )


if __name__ == "__main__":
    unittest.main()
