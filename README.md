# PartFinder

Type in a **year / make / model + part** and get back a ranked, de-duplicated
list of listings across the sources you actually buy from — as a **neat,
clickable HTML table** (or a terminal table).

```bash
python partfinder.py "2008 acura tsx" "water pump" --html   # opens results.html
python partfinder.py "2008 acura tsx" "battery"             # terminal table
python partfinder.py "2008 acura tsx" "water pump" --limit 15
```

### Editing the search terms first

By default the tool shows the cross-referenced search terms and lets you tweak
them **before** building results — add, delete, or replace:

```
Search terms that will be used:
  1. WPH-054
  2. 19200-RAA-A01
Edit: [Enter]=accept | a <term>=add | d <n>=delete | r <c,o,m,m,a>=replace all
```

Skip the editor with `--no-review`, or supply terms outright with
`--terms "WPH-054, Aisin K24"`.

## How it works (the honest version)

Some retailers (RockAuto, AutoZone, O'Reilly, NAPA, Advance) actively discourage
automated access and don't publish public APIs. So sources are split into tiers:

- **Tier 1 — cooperative / has data feeds:** eBay (real Browse API). Live price,
  shipping, stock.
- **Tier 3 — TOS-restricted / no usable API:** RockAuto, AutoZone, O'Reilly,
  NAPA, Advance, Walmart, **and Amazon**. We don't scrape them — we build a
  **prefilled deep-link** so a human finishes the search in-browser.

Both kinds land in one table. Live-priced rows sort cheapest-first on top; the
deep links sit below as one-click "Open ▸" buttons.

## The secret sauce: part-number cross-reference

The same pump is WPH-054 AND 19200-RAA-A01 AND H-52 AND AW9461... A search on
ANY of those should surface ALL matching listings. The `crossref` module holds
that graph — and now resolves a plain **part name** ("water pump") to that SKU
group too, scoped to the vehicle so a Ford search never returns Honda numbers.
Batteries resolve to a **year-aware** BCI group size (e.g. Group 51R on a TSX).

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env        # then add your eBay keys for live pricing
```

Without keys the tool still runs — every source falls back to a deep link.

## Layout

| File | Role |
|------|------|
| `partfinder.py` | CLI entrypoint: parse → crossref → gather → dedupe → render |
| `models.py` | `PartQuery` / `Listing` types |
| `crossref.py` | SKU graph + part-name + battery resolution |
| `sources_live.py` | eBay (live) Browse API adapter |
| `deeplinks.py` | the single deep-link engine for every store |
| `render.py` | text table + clickable HTML table |
| `tests/` | `python -m pytest` (or `python -m unittest discover tests`) |

## Roadmap

- ✅ v0.1: query model + crossref + eBay + deep links for every store
- ✅ v0.1: clickable HTML table (`--html`)
- ✅ v0.1: part-name → SKU resolution (the secret sauce, wired)
- ✅ v0.1: review/edit search terms before results (`--terms`, `--no-review`)
- v0.2: caching, async concurrency, real eBay key (signed up — pending)
- v0.3: local-pickup awareness, price history, watchlist, web search box
