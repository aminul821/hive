import os, unittest, uuid
from unittest.mock import patch
os.environ["DATABASE_URL"] = "sqlite:////tmp/hive-device-test.db"  # never Supabase
os.environ.setdefault("HIVETRUST_SECRET_KEY", "test")
from app import app
from models import db, Device, UserProfile


class DeviceKeyTest(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            if db.engine.dialect.name != "sqlite":
                self.skipTest("refusing to write to a real database")
            db.create_all()
            self.a, self.b = ("D" + uuid.uuid4().hex[:12] for _ in range(2))
            self.admin = str(uuid.uuid4())
            db.session.add_all([Device(id=self.a), Device(id=self.b),
                                UserProfile(user_id=self.admin, role="admin")])
            db.session.commit()
        env = patch.dict(os.environ, {"DEVICE_INGEST_KEY": "shared", "FLASK_ENV": "production",
                                      "ALLOW_SHARED_DEVICE_KEY": "true"})
        env.start()
        self.addCleanup(env.stop)

    def send(self, device, key):
        return app.test_client().post("/api/sensor-data", headers={"X-Device-Key": key}, json={
            "device_id": device, "temperature": 34, "humidity": 60, "weight": 20, "activity": 1}).status_code

    def test_admin_can_add_a_device_once(self):
        body = {"device_id": "N" + uuid.uuid4().hex[:8], "hive": "H1",
                "gateway_id": "G" + uuid.uuid4().hex[:8]}
        with patch("auth._supabase_user", return_value={"id": self.admin}):
            client, head = app.test_client(), {"Authorization": "Bearer t"}
            codes = [client.post("/api/admin/devices", json=b, headers=head).status_code
                     for b in (body, body, {**body, "device_id": "bad id"})]
        self.assertEqual(codes, [201, 409, 400])
        self.assertEqual(app.test_client().post("/api/admin/devices", json=body).status_code, 401)

    def admin_post(self, path):
        with patch("auth._supabase_user", return_value={"id": self.admin}):
            return app.test_client().post(path, headers={"Authorization": "Bearer t"})

    def key_for(self, device):
        return self.admin_post(f"/api/admin/devices/{device}/key").get_json()["key"]

    def test_key_works_only_for_its_device(self):
        key = self.key_for(self.a)
        self.key_for(self.b)
        self.assertEqual(self.send(self.a, key), 200)
        self.assertEqual(self.send(self.b, key), 401)
        self.assertEqual(self.send(self.a, "shared"), 401)

    def test_rotate_and_revoke(self):
        old = self.key_for(self.a)
        new = self.key_for(self.a)
        self.assertEqual(self.send(self.a, old), 401)
        self.assertEqual(self.send(self.a, new), 200)
        self.admin_post(f"/api/admin/devices/{self.a}/revoke")
        self.assertEqual(self.send(self.a, new), 401)
        self.assertEqual(self.send(self.a, "shared"), 401)

    def test_unmigrated_device_uses_shared_key(self):
        self.assertEqual(self.send(self.a, "shared"), 200)
        self.assertEqual(self.send(self.a, "wrong"), 401)

    def test_admin_only(self):
        r = app.test_client().post(f"/api/admin/devices/{self.a}/key")
        self.assertEqual(r.status_code, 401)
