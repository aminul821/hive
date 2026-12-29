import unittest
from unittest.mock import patch

from tests.test_api_end_to_end import ApiEndToEndTests as Base


class InspectionTests(Base):
    def test_save_list_and_validate(self):
        body = {"hive": "HIVE-1", "health": "healthy", "bee_frames": 6}
        self.assertEqual(self.client.post("/api/inspections", json=body).status_code, 401)
        saved = self.client.post("/api/inspections", headers=self.auth(), json=body)
        self.assertEqual(saved.status_code, 201)
        rows = self.client.get("/api/inspections", headers=self.auth()).get_json()
        self.assertEqual([r["bee_frames"] for r in rows], [6.0])
        bad = self.client.post("/api/inspections", headers=self.auth(),
                               json={**body, "health": "great"})
        self.assertEqual(bad.status_code, 400)


# Only run the test defined here, not the inherited ones a second time.
for _name in [n for n in dir(Base) if n.startswith("test_")]:
    setattr(InspectionTests, _name, None)
del Base
