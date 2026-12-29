import os
import unittest
from unittest.mock import patch

import device_auth
from models import Bottle


class LidCodeTests(unittest.TestCase):
    def test_code_is_stored_hashed_and_still_matches(self):
        bottle = Bottle()
        bottle.set_code("AB12-CD34")
        self.assertNotIn("AB12", bottle.code)
        self.assertTrue(bottle.code_matches("AB12-CD34"))
        self.assertFalse(bottle.code_matches("AB12-CD35"))

    def test_old_plain_rows_still_verify(self):
        self.assertTrue(Bottle(code="ab12-cd34").code_matches("AB12-CD34"))
        self.assertFalse(Bottle(code=None).code_matches(""))


class SharedKeyTests(unittest.TestCase):
    def test_shared_key_is_off_in_production(self):
        env = {"DEVICE_INGEST_KEY": "shared", "FLASK_ENV": "production",
               "ALLOW_SHARED_DEVICE_KEY": ""}
        with patch.dict(os.environ, env), patch.object(device_auth.db, "session") as session:
            session.get.return_value = None
            self.assertFalse(device_auth.is_authorized("D1", "shared"))


if __name__ == "__main__":
    unittest.main()
