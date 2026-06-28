"""Live source adapter for eBay (Browse API).

eBay -> fully implemented. Add EBAY_CLIENT_ID / EBAY_CLIENT_SECRET env vars; it
falls back to a deep link if credentials are missing, so the tool always runs.

Amazon is intentionally NOT here: its PA-API needs an approved Associates
account, so it's handled as a manual deep link in deeplinks.py instead.

Requires: pip install requests
"""

from __future__ import annotations
import os
import time
import base64
from dataclasses import asdict
from urllib.parse import quote_plus

import requests
from models import PartQuery, Listing
import cache


# --------------------------------------------------------------------------
# eBay Browse API  (https://developer.ebay.com/api-docs/buy/browse/overview.html)
# --------------------------------------------------------------------------
class EbaySource:
    name = "eBay"
    tier = 1
    OAUTH_URL = "https://api.ebay.com/identity/v1/oauth2/token"
    SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
    SCOPE = "https://api.ebay.com/oauth/api_scope"

    def __init__(self, client_id: str | None = None, client_secret: str | None = None,
                 use_cache: bool = True, cache_ttl: int = cache.DEFAULT_TTL):
        self.client_id = client_id or os.getenv("EBAY_CLIENT_ID")
        self.client_secret = client_secret or os.getenv("EBAY_CLIENT_SECRET")
        self.use_cache = use_cache
        self.cache_ttl = cache_ttl
        self._token = None
        self._token_exp = 0.0

    # ---- auth: client-credentials grant, cached until expiry ----
    def _get_token(self) -> str | None:
        if not (self.client_id and self.client_secret):
            return None
        if self._token and time.time() < self._token_exp - 60:
            return self._token
        basic = base64.b64encode(
            f"{self.client_id}:{self.client_secret}".encode()
        ).decode()
        resp = requests.post(
            self.OAUTH_URL,
            headers={"Authorization": f"Basic {basic}",
                     "Content-Type": "application/x-www-form-urlencoded"},
            data={"grant_type": "client_credentials", "scope": self.SCOPE},
            timeout=15,
        )
        resp.raise_for_status()
        j = resp.json()
        self._token = j["access_token"]
        self._token_exp = time.time() + int(j.get("expires_in", 7200))
        return self._token

    def _deep_link(self, query: PartQuery) -> list[Listing]:
        q = quote_plus(query.primary_term())
        return [Listing(
            source="eBay (link — set EBAY_CLIENT_ID/SECRET for live)",
            title=f"Search eBay for: {query.primary_term()}",
            brand=None, price=None, shipping=None, in_stock=None,
            url=f"https://www.ebay.com/sch/i.html?_nkw={q}",
        )]

    def search(self, query: PartQuery, limit: int = 10) -> list[Listing]:
        token = self._get_token()
        if not token:
            return self._deep_link(query)

        term = query.primary_term()
        ck = cache.key("ebay", term, limit)
        if self.use_cache:
            hit = cache.get(ck, self.cache_ttl)
            if hit is not None:
                return [Listing(**d) for d in hit]

        # Search on the precise part number when we have one (the "secret sauce"),
        # not the fuzzy 'year make model part' text.
        resp = requests.get(
            self.SEARCH_URL,
            headers={"Authorization": f"Bearer {token}",
                     # affiliate header optional; needed if you want commissions
                     "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
            params={"q": term, "limit": min(limit, 50),
                    "filter": "conditions:{NEW|USED}"},
            timeout=20,
        )
        resp.raise_for_status()
        items = resp.json().get("itemSummaries", []) or []

        out: list[Listing] = []
        for it in items[:limit]:
            price = _to_float(it.get("price", {}).get("value"))
            ship = _first_shipping(it.get("shippingOptions"))
            out.append(Listing(
                source="eBay",
                title=it.get("title", ""),
                brand=_brand_from(it),
                price=price,
                shipping=ship,
                in_stock=True,  # search only returns buyable listings
                url=it.get("itemWebUrl", ""),
                sku=it.get("legacyItemId"),
            ))
        if self.use_cache:
            cache.set(ck, [asdict(l) for l in out])
        return out


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _first_shipping(opts):
    if not opts:
        return None
    cost = opts[0].get("shippingCost", {}).get("value")
    return _to_float(cost)  # 0.0 == free shipping; None == unknown/calculated


def _brand_from(it):
    for asp in it.get("localizedAspects", []) or []:
        if asp.get("name", "").lower() in ("brand", "manufacturer"):
            return asp.get("value")
    return None
