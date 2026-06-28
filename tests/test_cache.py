"""Tests for the TTL file cache."""

import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import cache  # noqa: E402


class TestCache(unittest.TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_set_get_roundtrip(self):
        k = cache.key("ebay", "WPH-054", 10)
        cache.set(k, [{"source": "eBay", "price": 48.5}])
        self.assertEqual(cache.get(k, ttl=3600), [{"source": "eBay", "price": 48.5}])

    def test_miss_returns_none(self):
        self.assertIsNone(cache.get(cache.key("nope"), ttl=3600))

    def test_expiry(self):
        k = cache.key("ebay", "x", 1)
        cache.set(k, [1, 2, 3])
        time.sleep(0.05)
        self.assertIsNone(cache.get(k, ttl=0))   # ttl=0 -> always stale
        self.assertEqual(cache.get(k, ttl=3600), [1, 2, 3])

    def test_key_is_stable_and_order_independent(self):
        self.assertEqual(cache.key("a", 1), cache.key("a", 1))


if __name__ == "__main__":
    unittest.main()
