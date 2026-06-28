#!/usr/bin/env python3
"""PartFinder web app — a search box for Firefox (or any browser).

    python app.py          # serves http://127.0.0.1:5000 and opens it

Flow mirrors the CLI: enter vehicle + part -> review/edit the cross-referenced
search terms -> get the clickable results table. Reuses the same crossref,
gather pipeline, eBay cache, and HTML renderer as the CLI.
"""

from __future__ import annotations
import html
import os
import shutil
import threading
import webbrowser

try:  # load EBAY_* creds from a local .env if python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from flask import Flask, request, redirect, url_for

import deeplinks
import render
import partfinder
from sources_live import EbaySource

app = Flask(__name__)

# One shared eBay source so the OAuth token + response cache persist across
# requests (instead of re-authing every page load).
EBAY = EbaySource()

EXTRA_CSS = """
.card { background:#f3f4f6; border-radius:10px; padding:1.2rem 1.4rem;
        margin-bottom:1.6rem; }
@media (prefers-color-scheme: dark){ .card{ background:#1f2937; } }
.card label { display:block; margin:.5rem 0 .15rem; font-size:.8rem;
        text-transform:uppercase; letter-spacing:.04em; color:#888; }
.card input, .card textarea { width:100%; padding:.55rem .7rem; font:inherit;
        border:1px solid #8884; border-radius:7px; background:transparent;
        color:inherit; box-sizing:border-box; }
.row { display:flex; gap:1rem; } .row > div { flex:1; }
button { margin-top:1rem; padding:.6rem 1.1rem; font:inherit; font-weight:600;
        border:0; border-radius:8px; background:#2563eb; color:#fff;
        cursor:pointer; } button:hover { background:#1d4ed8; }
.err { color:#dc2626; font-weight:600; }
a.back { display:inline-block; margin-bottom:1rem; color:#2563eb;
        text-decoration:none; }
"""


def page(body: str, title: str = "PartFinder") -> str:
    return ("<!doctype html><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{title}</title><style>{render.CSS}{EXTRA_CSS}</style>"
            "<h1>PartFinder</h1>" + body)


def _search_form(vehicle: str = "", part: str = "", limit: str = "10") -> str:
    e = html.escape
    return f"""
    <form class="card" action="/terms" method="get">
      <div class="row">
        <div><label>Vehicle</label>
          <input name="vehicle" placeholder="2008 acura tsx"
                 value="{e(vehicle)}" autofocus required></div>
        <div><label>Part</label>
          <input name="part" placeholder="water pump" value="{e(part)}" required></div>
      </div>
      <label>Max live results</label>
      <input name="limit" type="number" min="1" value="{e(limit)}" style="max-width:8rem">
      <button>Review terms &#9656;</button>
    </form>"""


@app.get("/")
def index():
    return page(_search_form())


@app.get("/terms")
def terms():
    e = html.escape
    vehicle = request.args.get("vehicle", "").strip()
    part = request.args.get("part", "").strip()
    limit = request.args.get("limit", "10").strip()
    if not vehicle or not part:
        return redirect(url_for("index"))
    try:
        query = partfinder.build_query(vehicle, part)
    except (SystemExit, Exception) as ex:
        return page(_search_form(vehicle, part, limit)
                    + f'<p class="err">{e(str(ex))}</p>')

    resolved = deeplinks.resolve_terms(query)
    body = f"""
    <a class="back" href="/">&#8592; start over</a>
    <form class="card" action="/results" method="get">
      <input type="hidden" name="vehicle" value="{e(vehicle)}">
      <input type="hidden" name="part" value="{e(part)}">
      <input type="hidden" name="limit" value="{e(limit)}">
      <p><strong>{e(query.vehicle)}</strong> &mdash; {e(part)}<br>
         Edit the search terms below (one per line) before searching:</p>
      <textarea name="terms" rows="{max(4, len(resolved) + 1)}">{e(chr(10).join(resolved))}</textarea>
      <button>Find parts &#9656;</button>
    </form>"""
    return page(body, f"PartFinder — {part}")


@app.get("/results")
def results():
    e = html.escape
    vehicle = request.args.get("vehicle", "").strip()
    part = request.args.get("part", "").strip()
    limit = request.args.get("limit", "10").strip()
    raw_terms = request.args.get("terms", "")
    if not vehicle or not part:
        return redirect(url_for("index"))
    try:
        query = partfinder.build_query(vehicle, part)
        n = int(limit) if limit.isdigit() else 10
    except (SystemExit, Exception) as ex:
        return page(_search_form(vehicle, part, limit)
                    + f'<p class="err">{e(str(ex))}</p>')

    chosen = [t.strip() for t in raw_terms.splitlines() if t.strip()]
    query.terms = chosen or deeplinks.resolve_terms(query)

    listings = partfinder.dedupe(partfinder.gather(query, n, ebay=EBAY))
    fragment = render.render_fragment(query, listings)

    back = (f'/terms?vehicle={e(vehicle)}&part={e(part)}&limit={e(limit)}')
    body = (f'<a class="back" href="{back}">&#8592; edit terms</a>'
            f'<a class="back" href="/" style="margin-left:1rem">+ new search</a>'
            + fragment)
    return page(body, f"PartFinder — {part}")


def _firefox():
    """Locate firefox.exe on PATH or in standard install dirs, else None."""
    path = shutil.which("firefox")
    if path:
        return path
    for base in (os.environ.get("ProgramFiles", ""),
                 os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("LOCALAPPDATA", "")):
        cand = os.path.join(base, "Mozilla Firefox", "firefox.exe")
        if base and os.path.exists(cand):
            return cand
    return None


def _open_browser():
    url = "http://127.0.0.1:5000/"
    ff = _firefox()
    if ff:
        webbrowser.register("firefox", None, webbrowser.BackgroundBrowser(ff))
        webbrowser.get("firefox").open(url)
    else:
        webbrowser.open(url)   # system default (e.g. Edge) until Firefox exists


if __name__ == "__main__":
    threading.Timer(1.0, _open_browser).start()
    app.run(host="127.0.0.1", port=5000, debug=False)
