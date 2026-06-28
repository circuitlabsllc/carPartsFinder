"""Tests for the crossref fix: a plain part NAME now resolves to its SKU group,
but only for the right vehicle. Run with: python -m pytest  (or python -m unittest)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import crossref  # noqa: E402


class TestNameResolution(unittest.TestCase):
    def test_part_name_expands_for_matching_vehicle(self):
        skus = crossref.skus_for_query("water pump", "Acura", "Tsx")
        self.assertIn("19200-RAA-A01", skus)
        self.assertIn("WPH-054", skus)

    def test_part_name_does_not_expand_for_wrong_make(self):
        # "water pump" on a Ford must NOT return Honda SKUs.
        skus = crossref.skus_for_query("water pump", "Ford", "Focus")
        self.assertEqual(skus, ["water pump"])

    def test_sku_still_expands_without_vehicle(self):
        skus = crossref.skus_for_query("WPH-054")
        self.assertIn("19200-RAA-A01", skus)

    def test_unknown_part_returns_itself(self):
        self.assertEqual(crossref.skus_for_query("flux capacitor", "Acura", "Tsx"),
                         ["flux capacitor"])

    def test_battery_group_is_year_aware(self):
        self.assertIn("51R", crossref.resolve_battery_group("Acura", "Tsx", 2008))
        self.assertIn("24F", crossref.resolve_battery_group("Acura", "Tsx", 2012))


if __name__ == "__main__":
    unittest.main()
