import os, unittest, uuid
from unittest.mock import patch
os.environ["DATABASE_URL"] = "sqlite:////tmp/hive-signup-test.db"  # never Supabase
os.environ.setdefault("HIVETRUST_SECRET_KEY", "test")
from app import app
from models import db, UserProfile

H = {"Authorization": "Bearer t"}


class OwnerSignupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with app.app_context():
            if db.engine.dialect.name != "sqlite":
                raise unittest.SkipTest("refusing to write to a real database")
            db.create_all()

    def call(self, meta, method="post", url="/api/register-owner", uid=None):
        identity = {"id": uid or str(uuid.uuid4()), "user_metadata": meta}
        with patch("auth._supabase_user", return_value=identity):
            return getattr(app.test_client(), method)(url, headers=H)

    def test_owner_becomes_beekeeper_never_admin(self):
        r = self.call({"account_type": "hive_owner", "role": "admin"})
        self.assertEqual(r.get_json(), {"role": "beekeeper"})

    def test_other_signup_refused(self):
        self.assertEqual(self.call({}).status_code, 403)

    def test_disabled_owner_stays_disabled(self):
        uid = str(uuid.uuid4())
        with app.app_context():
            db.session.add(UserProfile(user_id=uid, role="beekeeper", is_active=False))
            db.session.commit()
        self.assertEqual(self.call({"account_type": "hive_owner"}, uid=uid).status_code, 403)

    def test_owner_cannot_open_admin(self):
        uid = str(uuid.uuid4())
        self.call({"account_type": "hive_owner"}, uid=uid)
        self.assertEqual(self.call({}, "get", "/api/admin/overview", uid).status_code, 403)
