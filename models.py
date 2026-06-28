"""Core types: the query that goes in, the listing that comes out, and the
adapter interface every source implements."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol, Optional


@dataclass
class PartQuery:
    """What the user typed, normalized."""
    year: int
    make: str
    model: str
    part: str
    # filled in by the crossref module: every known SKU for this part
    known_skus: list[str] = field(default_factory=list)
    # explicit, user-reviewed search terms; when set they override the
    # auto-resolved ones (lets you edit terms before generating results).
    terms: list[str] = field(default_factory=list)

    @property
    def vehicle(self) -> str:
        return f"{self.year} {self.make} {self.model}".strip()

    def search_text(self) -> str:
        return f"{self.vehicle} {self.part}".strip()

    def primary_term(self) -> str:
        """The single best string to feed a keyword API (eBay).

        Prefer a real part number over the fuzzy 'year make model part' text —
        searching '19200-RAA-A01' beats 'water pump' on every site. Falls back
        to the human text when no cross-ref SKU is known."""
        if self.terms:
            return self.terms[0]
        for sku in self.known_skus:
            if sku.lower() != self.part.lower():
                return sku
        return self.search_text()


@dataclass
class Listing:
    """One result from one source. Keep it flat and comparable."""
    source: str            # "eBay", "RockAuto", ...
    title: str
    brand: Optional[str]
    price: Optional[float]      # part price only
    shipping: Optional[float]   # None = unknown
    in_stock: Optional[bool]
    url: str
    sku: Optional[str] = None

    @property
    def total(self) -> Optional[float]:
        if self.price is None:
            return None
        return round(self.price + (self.shipping or 0.0), 2)

    def sort_key(self) -> tuple:
        # Unknown prices sort last; in-stock beats unknown beats out-of-stock.
        price = self.total if self.total is not None else float("inf")
        stock_rank = {True: 0, None: 1, False: 2}[self.in_stock]
        return (stock_rank, price)


class Source(Protocol):
    """Every store adapter implements this. That's the whole contract."""
    name: str
    tier: int  # 1 cooperative, 2 fragile-scrape, 3 deep-link-only

    def search(self, query: PartQuery, limit: int = 10) -> list[Listing]:
        ...
