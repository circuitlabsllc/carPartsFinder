"""Tests for rendering + deep-link wiring: HTML escapes, the table contains
clickable links, and the CLI fans out to every store."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import deeplinks  # noqa: E402
import render  # noqa: E402
import partfinder  # noqa: E402
from models import PartQuery, Listing  # noqa: E402


def _query():
    q = partfinder.build_query("2008 acura tsx", "water pump")
    return q


class TestDeepLinks(unittest.TestCase):
    def test_excludes_only_ebay(self):
        q = _query()
        sources = {l.source for l in deeplinks.build_links(q, exclude=deeplinks.LIVE_STORES)}
        self.assertNotIn("eBay", sources)       # eBay is the live source
        self.assertIn("Amazon", sources)        # Amazon is now deep-link-only
        self.assertIn("RockAuto", sources)
        self.assertIn("NAPA", sources)

    def test_searches_on_part_number(self):
        q = _query()
        urls = [l.url for l in deeplinks.build_links(q)]
        # at least one deep link must carry a real cross-ref part number
        self.assertTrue(any("19200" in u for u in urls))

    def test_user_terms_override_resolution(self):
        q = _query()
        q.terms = ["custom widget", "ZZ-999"]
        self.assertEqual(deeplinks.resolve_terms(q), ["custom widget", "ZZ-999"])
        # those terms, and nothing auto-resolved, drive the links
        urls = [l.url for l in deeplinks.build_links(q)]
        self.assertTrue(any("ZZ-999" in u for u in urls))
        self.assertFalse(any("19200" in u for u in urls))
        # and the primary term feeds the live (eBay) query too
        self.assertEqual(q.primary_term(), "custom widget")


class TestHtml(unittest.TestCase):
    def test_html_has_clickable_links_and_escapes(self):
        q = _query()
        listings = [
            # brand=None so the title (with angle brackets) is what renders
            Listing("eBay", "Aisin Water Pump <K24>", None, 48.5, 0.0, True,
                    "https://ebay.com/itm/123?a=1&b=2", sku="123"),
        ] + deeplinks.build_links(q, exclude=deeplinks.LIVE_STORES)
        out = render.render_html(q, listings)
        self.assertIn("<table>", out)
        self.assertIn("href=", out)
        self.assertIn("&amp;", out)          # URL ampersand escaped
        self.assertIn("&lt;K24&gt;", out)    # title angle brackets escaped


if __name__ == "__main__":
    unittest.main()
