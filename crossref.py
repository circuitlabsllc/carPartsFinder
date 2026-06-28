"""Part-number cross-reference graph + part-name resolution.

The same physical part wears many SKUs. Given any one — OR a plain part NAME
scoped to a vehicle — return all of them so a search isn't fragmented. Seeded by
hand for now; later you can back this with a local JSON/SQLite file you grow over
time (or import a cross-ref dataset).

Design: union-find style groups. Each "group" is a set of equivalent SKUs plus
a human label. Look up by any member SKU, or by a part name + vehicle.
"""

from __future__ import annotations

# Each entry: canonical label -> list of equivalent SKUs (any brand/format).
_GROUPS: dict[str, list[str]] = {
    "Water Pump - Honda K24 (04-08 TSX / Accord / CR-V / Element)": [
        "WPH-054", "WPH054",
        "19200-RAA-A01", "19200RAAA01",
        "19200-RAD-003", "19200RAD003",
        "19200-RBB-013", "19200RBB013",
        "H-52", "H52", "AW9461", "135-1500", "131-2284",
    ],
    # Batteries are matched by GROUP SIZE, not a single SKU.
    # NOTE: group size is YEAR-dependent on the TSX (see VEHICLE_BATTERY below),
    # so for batteries prefer resolve_battery_group() over a flat SKU lookup.
    "Battery - BCI Group 51R": [
        "51R", "GROUP-51R", "51R-EFB", "51R-AGM",
    ],
}

# Part-NAME aliases -> group label, GATED by vehicle so "water pump" on a Ford
# doesn't return Honda SKUs. Empty makes/models set = match any vehicle.
# (label, makes, models, name aliases)
_NAME_RULES: list[tuple[str, set[str], set[str], list[str]]] = [
    (
        "Water Pump - Honda K24 (04-08 TSX / Accord / CR-V / Element)",
        {"Acura", "Honda"},
        {"Tsx", "Accord", "Cr-V", "Element"},
        ["water pump", "waterpump", "coolant pump"],
    ),
]

# Battery group size by (make, model, year-range). The 'R' = reversed terminals.
VEHICLE_BATTERY = {
    ("Acura", "Tsx"): [
        (2004, 2014, "51R"),   # base size across the whole run
        (2009, 2014, "34R"),   # some 09-14 trims
        (2010, 2014, "24F"),   # some later trims
    ],
}


def resolve_battery_group(make: str, model: str, year: int) -> list[str]:
    """Return the candidate battery group size(s) for a vehicle/year."""
    rows = VEHICLE_BATTERY.get((make.title(), model.title()), [])
    hits = [grp for lo, hi, grp in rows if lo <= year <= hi]
    return hits or ["(unknown - verify fitment)"]


# Build a reverse index once: normalized SKU -> group label.
def _norm(s: str) -> str:
    return s.upper().replace(" ", "").replace("-", "")


def _norm_name(s: str) -> str:
    """Collapse a part NAME to a comparable form: lowercase, single-spaced."""
    return " ".join(s.lower().split())


_INDEX: dict[str, str] = {}
for label, skus in _GROUPS.items():
    for sku in skus:
        _INDEX[_norm(sku)] = label


def label_for_name(part: str, make: str = "", model: str = "") -> str | None:
    """Resolve a part NAME ('water pump') to a group label, scoped to a vehicle.

    Returns None when the name is unknown or doesn't fit the given make/model."""
    p = _norm_name(part)
    mk, md = make.title(), model.title()
    for label, makes, models, names in _NAME_RULES:
        if p not in names:
            continue
        if makes and mk and mk not in makes:
            continue
        if models and md and md not in models:
            continue
        return label
    return None


def label_for_query(part: str, make: str = "", model: str = "") -> str | None:
    """Group label whether the user typed a SKU OR a vehicle-scoped part name."""
    return _INDEX.get(_norm(part)) or label_for_name(part, make, model)


def skus_for_query(part: str, make: str = "", model: str = "") -> list[str]:
    """Every known equivalent SKU for what the user typed.

    Accepts a SKU ('WPH-054') or a part name ('water pump') + vehicle. Returns
    just the input when we have no cross-ref for it yet."""
    label = label_for_query(part, make, model)
    if not label:
        return [part]
    return list(_GROUPS[label])


def expand(sku_or_term: str) -> list[str]:
    """SKU-only expansion (no vehicle context). Given any known SKU return every
    equivalent SKU; returns just the input if we have no cross-ref for it yet."""
    label = _INDEX.get(_norm(sku_or_term))
    if not label:
        return [sku_or_term]
    return list(_GROUPS[label])


def label_for(sku_or_term: str) -> str | None:
    return _INDEX.get(_norm(sku_or_term))


def add_equivalence(label: str, skus: list[str]) -> None:
    """Grow the graph at runtime (e.g. after a successful lookup)."""
    _GROUPS.setdefault(label, [])
    for sku in skus:
        if _norm(sku) not in _INDEX:
            _GROUPS[label].append(sku)
            _INDEX[_norm(sku)] = label
