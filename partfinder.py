#!/usr/bin/env python3
"""PartFinder CLI.

    python partfinder.py "2008 acura tsx" "water pump"
    python partfinder.py "2008 acura tsx" "battery" --limit 10
    python partfinder.py "2008 acura tsx" "water pump" --html   # clickable table

Ties it together: parse -> crossref expand -> fan out to live sources + deep
links -> merge, de-dupe, rank -> render (text table or clickable HTML).
"""

from __future__ import annotations
import argparse
import re
import sys

try:  # load EBAY_* creds from a local .env if python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from models import PartQuery, Listing
import crossref
import deeplinks
import render
from sources_live import EbaySource


def parse_vehicle(text: str) -> tuple[int, str, str]:
    """'2008 acura tsx' -> (2008, 'Acura', 'Tsx'). Forgiving on purpose."""
    m = re.match(r"\s*(\d{4})\s+(\S+)\s+(.+)", text.strip())
    if not m:
        raise SystemExit(f"Couldn't parse vehicle from: {text!r}\n"
                         f"Use: \"YEAR MAKE MODEL\"  e.g. \"2008 acura tsx\"")
    year, make, model = m.groups()
    return int(year), make.title(), model.title()


def build_query(vehicle: str, part: str) -> PartQuery:
    year, make, model = parse_vehicle(vehicle)
    q = PartQuery(year=year, make=make, model=model, part=part.strip())
    # Pull in every known equivalent SKU (by SKU OR vehicle-scoped part name).
    q.known_skus = crossref.skus_for_query(q.part, q.make, q.model)
    return q


def gather(query: PartQuery, limit: int, ebay: EbaySource | None = None) -> list[Listing]:
    results: list[Listing] = []

    # Tier 1 — eBay live (or self-fallback to a single deep link if no creds).
    src = ebay or EbaySource()
    try:
        results.extend(src.search(query, limit=limit))
    except Exception as e:  # one bad source shouldn't kill the run
        print(f"  ! {getattr(src, 'name', '?')} failed: {e}")

    # Tier 3 — deep links for every other store (incl. Amazon), skipping eBay.
    results.extend(deeplinks.build_links(query, exclude=deeplinks.LIVE_STORES))
    return results


def review_terms(query: PartQuery, terms: list[str]) -> list[str]:
    """Let the user inspect and edit the search terms before results are built.

    Commands: [Enter] accept · a <term> add · d <n> delete · r <a,b,c> replace.
    Non-interactive (piped) input just accepts the defaults."""
    terms = list(terms)
    label = crossref.label_for_query(query.part, query.make, query.model)
    print(f"\n  {query.vehicle}  —  {query.part}")
    if label:
        print(f"  cross-ref: {label}")
    while True:
        print("\n  Search terms that will be used:")
        for i, t in enumerate(terms, 1):
            print(f"    {i}. {t}")
        print("  Edit: [Enter]=accept  |  a <term>=add  |  d <n>=delete  |  "
              "r <c,o,m,m,a>=replace all")
        try:
            cmd = input("  > ").strip()
        except EOFError:        # non-interactive stdin
            return terms
        if not cmd:
            return terms
        op, _, rest = cmd.partition(" ")
        rest = rest.strip()
        if op == "a" and rest:
            terms.append(rest)
        elif op == "d" and rest.isdigit() and 1 <= int(rest) <= len(terms):
            terms.pop(int(rest) - 1)
        elif op == "r" and rest:
            terms = [t.strip() for t in rest.split(",") if t.strip()]
        else:
            print("  ? didn't understand that — try again.")


def dedupe(listings: list[Listing]) -> list[Listing]:
    seen, out = set(), []
    for l in listings:
        key = (l.source, l.title, l.total, l.url)
        if key not in seen:
            seen.add(key)
            out.append(l)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Search auto parts across sources.")
    ap.add_argument("vehicle", help='"YEAR MAKE MODEL", e.g. "2008 acura tsx"')
    ap.add_argument("part", help='e.g. "water pump" or a SKU like WPH-054')
    ap.add_argument("--limit", type=int, default=10,
                    help="max live-priced rows to show (default 10)")
    ap.add_argument("--html", action="store_true",
                    help="write results.html and open it in your browser")
    ap.add_argument("--no-open", action="store_true",
                    help="with --html, write the file but don't auto-open it")
    ap.add_argument("--terms",
                    help="comma-separated search terms to use, skipping review")
    ap.add_argument("--no-review", action="store_true",
                    help="use auto-resolved terms without the interactive editor")
    ap.add_argument("--no-cache", action="store_true",
                    help="bypass the eBay response cache for this run")
    args = ap.parse_args()

    query = build_query(args.vehicle, args.part)

    # Decide the search terms BEFORE building results so you can edit them.
    default_terms = deeplinks.resolve_terms(query)
    if args.terms:
        query.terms = [t.strip() for t in args.terms.split(",") if t.strip()]
    elif not args.no_review and sys.stdin.isatty():
        query.terms = review_terms(query, default_terms)
    else:
        query.terms = default_terms

    ebay = EbaySource(use_cache=not args.no_cache)
    listings = dedupe(gather(query, args.limit, ebay=ebay))

    if args.html:
        html_str = render.render_html(query, listings)
        path = render.write_and_open(html_str, open_browser=not args.no_open)
        print(f"\n  Wrote clickable table -> {path}\n")
    else:
        render.render_text(query, listings, args.limit)


if __name__ == "__main__":
    main()
