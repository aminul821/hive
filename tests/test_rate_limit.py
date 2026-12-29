import os, unittest, uuid
os.environ["DATABASE_URL"] = "sqlite:////tmp/hive-rate-test.db"  # never Supabase
os.environ.setdefault("HIVETRUST_SECRET_KEY", "test")
from app import app
from models import db
from rate_limit import allow


class RateLimitTests(unittest.TestCase):
    def setUp(self):
        self.ctx = app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)
        if db.engine.dialect.name != "sqlite":
            self.skipTest("refusing to write to a real database")
        db.create_all()

    def test_blocks_over_limit_then_recovers(self):
        k, t = uuid.uuid4().hex, 6_000_000_000
        self.assertTrue(all(allow(k, 3, 60, now=t + i) for i in range(3)))
        self.assertFalse(allow(k, 3, 60, now=t + 3))
        self.assertTrue(allow(k, 3, 60, now=t + 61))
