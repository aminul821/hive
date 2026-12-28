import unittest

from public_url import public_base_url


class PublicUrlTests(unittest.TestCase):
    def test_configured_address_wins(self):
        self.assertEqual(public_base_url("https://a.example/", "http://b/"), "https://a.example")

    def test_proxy_https_and_local_http(self):
        self.assertEqual(public_base_url(None, "http://b/", "https"), "https://b")
        self.assertEqual(public_base_url("", "http://127.0.0.1:5000/"), "http://127.0.0.1:5000")


if __name__ == "__main__":
    unittest.main()
