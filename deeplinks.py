"""Manual-but-assisted deep links — the single deep-link engine.

No scraping, no API, no auth — just builds prefilled search URLs for every
store, so one query lays out a click-ready table. Works on EVERY retailer
because you never hit their servers programmatically; the user clicks.

The smart part: each store is searched on the actual PART NUMBER (and every
known equivalent from crossref), not the fuzzy 'year make model part' text.
Searching '19200-RAA-A01' beats 'water pump' on every site.
"""

from __future__ import annotations
from urllib.parse import quote_plus
from models import PartQuery, Listing
import crossref


# Each store: how to turn a search term into a URL. {q} is url-encoded.
STORES: dict[str, str] = {
    "RockAuto":  "https://www.rockauto.com/en/partsearch/?partnum={q}",
    "Amazon":    "https://www.amazon.com/s?k={q}",
    "eBay":      "https://www.ebay.com/sch/i.html?_nkw={q}",
    "AutoZone":  "https://www.autozone.com/searchresult?searchText={q}",
    "O'Reilly":  "https://www.oreillyauto.com/search?q={q}",
    "NAPA":      "https://www.napaonline.com/en/search?text={q}",
    "Advance":   "https://shop.advanceautoparts.com/find/{q}",
    "Walmart":   "https://www.walmart.com/search?q={q}",
}

# Stores that have a live-pricing adapter (sources_live). The CLI excludes these
# from the deep-link pass so they aren't listed twice. (Amazon is deep-link-only
# now — its PA-API needs Associates approval, so it stays a manual link.)
LIVE_STORES = {"eBay"}


def resolve_terms(query: PartQuery) -> list[str]:
    """The search terms to offer, best-first, de-duped on normalized SKU.

    If the query carries explicit user-reviewed `terms`, those win verbatim.
    Otherwise auto-resolve:
    1) Each known SKU/equivalent (most precise).
    2) For batteries: the resolved, year-aware group size(s).
    3) Fallback: the plain 'vehicle + part' text.
    """
    if query.terms:
        return list(query.terms)

    terms: list[str] = []

    # crossref SKUs (water pump -> WPH-054, 19200-RAA-A01, ...)
    terms.extend(s for s in query.known_skus if s.lower() != query.part.lower())

    # battery group sizes are year-aware
    if "batter" in query.part.lower():
        for grp in crossref.resolve_battery_group(query.make, query.model, query.year):
            terms.append(f"{grp} battery")

    # always include the human fallback
    terms.append(query.search_text())

    # de-dupe: treat WPH-054 and WPH054 as the same term; preserve order
    seen, out = set(), []
    for t in terms:
        key = t.upper().replace(" ", "").replace("-", "")
        if t and key not in seen:
            seen.add(key)
            out.append(t)
    return out


def build_links(query: PartQuery, exclude: set[str] = frozenset()) -> list[Listing]:
    """One Listing per (store x term). Listings carry the URL; price is unknown
    by design (manual-assisted), so they sort after any live-priced results.

    `exclude` skips stores already covered elsewhere (e.g. live eBay)."""
    out: list[Listing] = []
    terms = resolve_terms(query)
    for store, tmpl in STORES.items():
        if store in exclude:
            continue
        for term in terms:
            out.append(Listing(
                source=store,
                title=f"{store}: search '{term}'",
                brand=None, price=None, shipping=None, in_stock=None,
                url=tmpl.format(q=quote_plus(term)),
                sku=term,
            ))
    return out


def print_links(query: PartQuery) -> None:
    """Human-friendly grouped output: by store, best term first."""
    terms = resolve_terms(query)
    label = crossref.label_for_query(query.part, query.make, query.model)
    print(f"\n  {query.vehicle}  —  {query.part}")
    if label:
        print(f"  cross-ref: {label}")
    print(f"  searching on: {', '.join(terms)}")
    print("  " + "-" * 76)
    for store, tmpl in STORES.items():
        print(f"\n  {store}")
        for term in terms:
            print(f"    {term:<28} {tmpl.format(q=quote_plus(term))}")
    print()
