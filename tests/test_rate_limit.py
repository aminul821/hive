import unittest

from rate_limit import allow


class RateLimitTests(unittest.TestCase):
    def test_blocks_over_limit_then_recovers(self):
        self.assertTrue(all(allow("k", 3, 60, now=t) for t in (0, 1, 2)))
        self.assertFalse(allow("k", 3, 60, now=3))
        self.assertTrue(allow("k", 3, 60, now=61))


if __name__ == "__main__":
    unittest.main()
