"""Rendering: a plain-text table for the terminal and a neat, clickable HTML
table for the browser. Both take the same (query, listings) and split results
into live-priced rows (sorted cheapest-first) and manual-assisted deep links."""

from __future__ import annotations
import html
import os
import webbrowser

from models import PartQuery, Listing
import crossref


def _split(listings: list[Listing]) -> tuple[list[Listing], list[Listing]]:
    """(priced, deep_links). Priced = anything with a known price."""
    priced = sorted((l for l in listings if l.price is not None),
                    key=lambda l: l.sort_key())
    links = [l for l in listings if l.price is None]
    return priced, links


# --------------------------------------------------------------------------
# Terminal
# --------------------------------------------------------------------------
def render_text(query: PartQuery, listings: list[Listing], limit: int) -> None:
    label = crossref.label_for_query(query.part, query.make, query.model)
    print(f"\n  {query.vehicle}  —  {query.part}")
    if label:
        print(f"  cross-ref group: {label}")
        print(f"  known SKUs: {', '.join(query.known_skus)}")
    print("  " + "-" * 78)

    priced, links = _split(listings)

    if priced:
        fmt = "  {:<22} {:<9} {:<8} {:<8} {:<6} {}"
        print(fmt.format("SOURCE", "PRICE", "SHIP", "TOTAL", "STOCK", "BRAND/TITLE"))
        for l in priced[:limit]:
            price = f"${l.price:.2f}" if l.price is not None else "—"
            ship = f"${l.shipping:.2f}" if l.shipping is not None else "—"
            total = f"${l.total:.2f}" if l.total is not None else "—"
            stock = {True: "yes", False: "no", None: "?"}[l.in_stock]
            print(fmt.format(l.source[:22], price, ship, total, stock,
                             (l.brand or l.title)[:44]))
        print()

    if links:
        print("  Deep links (click to finish the search in your browser):")
        for l in links:
            print(f"    {l.source:<12} {l.sku or '':<22} {l.url}")
    print()


# --------------------------------------------------------------------------
# Browser
# --------------------------------------------------------------------------
CSS = """
:root { color-scheme: light dark; }
body { font: 15px/1.5 -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem;
       max-width: 1100px; }
h1 { font-size: 1.4rem; margin: 0 0 .2rem; }
.sub { color: #888; margin: 0 0 1.2rem; }
.meta { background: #f3f4f6; border-radius: 8px; padding: .6rem .9rem;
        margin-bottom: 1.4rem; font-size: .92rem; }
@media (prefers-color-scheme: dark) { .meta { background: #1f2937; } }
table { border-collapse: collapse; width: 100%; margin-bottom: 2rem; }
th, td { text-align: left; padding: .55rem .7rem; border-bottom: 1px solid #e5e7eb33; }
th { font-size: .75rem; letter-spacing: .04em; text-transform: uppercase; color: #888; }
tr:hover td { background: #00000008; }
.price { font-variant-numeric: tabular-nums; font-weight: 600; }
.muted { color: #999; }
a.btn { display: inline-block; padding: .3rem .7rem; border-radius: 6px;
        background: #2563eb; color: #fff; text-decoration: none; font-size: .85rem; }
a.btn:hover { background: #1d4ed8; }
.badge { font-size: .72rem; padding: .1rem .45rem; border-radius: 999px;
         background: #10b98122; color: #059669; }
"""


def _stock_cell(in_stock) -> str:
    return {True: '<span class="badge">in stock</span>',
            False: '<span class="muted">out</span>',
            None: '<span class="muted">?</span>'}[in_stock]


def render_fragment(query: PartQuery, listings: list[Listing]) -> str:
    """The meta block + result tables only — no <html>/<style> wrapper, so it
    can be embedded in the CLI page OR the web app page."""
    e = html.escape
    label = crossref.label_for_query(query.part, query.make, query.model)
    priced, links = _split(listings)

    meta = f"<strong>{e(query.vehicle)}</strong> — {e(query.part)}"
    if label:
        meta += (f'<br><span class="muted">cross-ref:</span> {e(label)}'
                 f'<br><span class="muted">known SKUs:</span> '
                 f'{e(", ".join(query.known_skus))}')

    parts = [f'<div class="meta">{meta}</div>']

    # Live-priced results
    if priced:
        parts.append("<h2>Live results</h2><table>")
        parts.append("<tr><th>Source</th><th>Item</th><th>Price</th>"
                     "<th>Ship</th><th>Total</th><th>Stock</th><th></th></tr>")
        for l in priced:
            price = f"${l.price:.2f}" if l.price is not None else "—"
            ship = f"${l.shipping:.2f}" if l.shipping is not None else "—"
            total = f"${l.total:.2f}" if l.total is not None else "—"
            title = e(l.brand or l.title)
            parts.append(
                f"<tr><td>{e(l.source)}</td><td>{title}</td>"
                f"<td class='price'>{price}</td><td>{ship}</td>"
                f"<td class='price'>{total}</td><td>{_stock_cell(l.in_stock)}</td>"
                f"<td><a class='btn' href='{e(l.url)}' target='_blank' "
                f"rel='noopener'>Open ▸</a></td></tr>")
        parts.append("</table>")

    # Deep links
    if links:
        parts.append("<h2>Search these stores</h2><table>")
        parts.append("<tr><th>Store</th><th>Search term</th><th></th></tr>")
        for l in links:
            parts.append(
                f"<tr><td>{e(l.source)}</td>"
                f"<td class='muted'>{e(l.sku or query.part)}</td>"
                f"<td><a class='btn' href='{e(l.url)}' target='_blank' "
                f"rel='noopener'>Open ▸</a></td></tr>")
        parts.append("</table>")

    return "".join(parts)


def render_html(query: PartQuery, listings: list[Listing]) -> str:
    """A complete, standalone HTML document for the CLI's --html output."""
    e = html.escape
    return ("<!doctype html><meta charset='utf-8'>"
            f"<title>PartFinder — {e(query.part)}</title>"
            f"<style>{CSS}</style>"
            "<h1>PartFinder</h1>"
            '<p class="sub">Click any link to open the prefilled search.</p>'
            + render_fragment(query, listings))


def write_and_open(html_str: str, path: str | None = None, open_browser: bool = True) -> str:
    """Write the HTML to `path` (default: results.html in CWD) and open it."""
    if path is None:
        path = os.path.join(os.getcwd(), "results.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html_str)
    if open_browser:
        webbrowser.open("file://" + os.path.abspath(path))
    return path
