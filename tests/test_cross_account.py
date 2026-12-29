import os, unittest, uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
os.environ["DATABASE_URL"] = "sqlite:////tmp/hive-cross-test.db"  # never Supabase
os.environ.setdefault("HIVETRUST_SECRET_KEY", "test")
from app import app
from models import db, Batch, Bottle, Device, Gateway, Reading, UserProfile


def uid(prefix=""):
    return prefix + uuid.uuid4().hex[:10]


class CrossAccountTest(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            if db.engine.dialect.name != "sqlite":
                self.skipTest("refusing to write to a real database")
            db.create_all()
            self.a, self.b, self.admin = (str(uuid.uuid4()) for _ in range(3))
            self.gw, self.dev, self.hive, self.batch = uid("G"), uid("D"), uid("H"), uid("B")
            db.session.add_all([
                UserProfile(user_id=self.a, role="beekeeper"),
                UserProfile(user_id=self.b, role="beekeeper"),
                UserProfile(user_id=self.admin, role="admin"),
                Gateway(id=self.gw, owner_id=self.a),
                Device(id=self.dev, gateway=self.gw, hive=self.hive),
                Batch(id=self.batch, owner_id=self.a, hive=self.hive),
            ])
            db.session.flush()
            self.token = uid("T")
            db.session.add(Bottle(token=self.token, batch=self.batch, code="AAAA-BBBB", scans=7))
            old = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
            db.session.add(Reading(device_id=self.dev, time="old", temperature=34, humidity=60,
                                   weight=20, activity=1, created_at=old))
            db.session.commit()

    def call(self, user, url, body=None):
        with patch("auth._supabase_user", return_value={"id": user}):
            client, h = app.test_client(), {"Authorization": "Bearer t"}
            return client.get(url, headers=h) if body is None else client.post(url, headers=h, json=body)

    def test_other_owner_sees_nothing(self):
        for url in (f"/api/batches/{self.batch}", f"/api/sensor-data/{self.dev}",
                    f"/api/sensor-data/{self.dev}/quality", f"/api/sensor-data/{self.dev}/anomaly"):
            self.assertEqual(self.call(self.b, url).status_code, 404, url)
        data = self.call(self.b, "/api/database").get_json()
        self.assertEqual([data[k] for k in ("batches", "bottles", "gateways", "devices")], [[]] * 4)
        self.assertEqual(self.call(self.b, "/api/stats").get_json()["total_scans"], 0)

    def test_batch_needs_login(self):
        self.assertEqual(app.test_client().get(f"/api/batches/{self.batch}").status_code, 401)
        self.assertEqual(self.call(self.a, f"/api/batches/{self.batch}").status_code, 200)

    def test_other_owner_cannot_write(self):
        harvest = {"hives": [{"hive": self.hive, "before": 30, "after": 20}],
                   "extracted": 9, "recorded": 9, "moisture": 18}
        for url, body in (("/api/bottles", {"batch": self.batch}),
                          ("/api/batches", {"hive": self.hive}),
                          ("/api/harvests", harvest),
                          (f"/api/admin/gateways/{self.gw}", {"owner_id": self.b})):
            self.assertEqual(self.call(self.b, url, body).status_code, 403, url)

    def test_reassignment_hides_old_history(self):
        url = f"/api/sensor-data/{self.dev}"
        self.assertEqual(len(self.call(self.a, url).get_json()["readings"]), 1)
        r = self.call(self.admin, f"/api/admin/gateways/{self.gw}", {"owner_id": self.b})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.call(self.a, url).status_code, 404)
        self.assertEqual(self.call(self.b, url).get_json()["readings"], [])
        self.assertEqual(self.call(self.b, "/api/database").get_json()["devices"][0]["readings"], [])
        self.assertEqual(self.call(self.b, "/api/stats").get_json()["readings"], 0)
        self.assertEqual(len(self.call(self.admin, url).get_json()["readings"]), 1)
        # Batches stay with whoever created them.
        self.assertEqual(self.call(self.b, f"/api/batches/{self.batch}").status_code, 404)

    def test_gateway_only_goes_to_an_owner(self):
        r = self.call(self.admin, f"/api/admin/gateways/{self.gw}", {"owner_id": self.admin})
        self.assertNotEqual(r.status_code, 200)
