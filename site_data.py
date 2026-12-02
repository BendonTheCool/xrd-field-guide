"""Shared data access for the XRD Field Guide pages: the cached reference library, image credits and small
formatting helpers. Both pages import from here so the library is loaded once per server."""
import json
import os
import re

import streamlit as st

import xrd_core as xc

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("XRD_DATA_DIR", os.path.join(APP_DIR, "data"))
STATIC_DIR = os.path.join(APP_DIR, "static")
RRUFF_ID = re.compile(r"^R\d{6}$")


class LibraryMissing(Exception):
    """The reference library files are not where the app expects them."""


@st.cache_resource(show_spinner="Opening the reference library…")
def reference():
    """(X, meta, eval) — raises LibraryMissing or ValueError with a message safe to show."""
    try:
        return xc.load_reference(DATA_DIR)
    except FileNotFoundError as e:
        raise LibraryMissing(str(e)) from None


@st.cache_data
def image_credits():
    """Credits for the photos in static/img, keyed by file name (from static/img/credits.json)."""
    path = os.path.join(STATIC_DIR, "img", "credits.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {c["file"]: c for c in json.load(f)}


def pretty_formula(s):
    """RRUFF formula markup -> readable text: Ag_2_S -> Ag₂S, Cu^2+^ -> Cu²⁺."""
    sub_t = str.maketrans("0123456789+-.", "₀₁₂₃₄₅₆₇₈₉₊₋.")
    sup_t = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
    s = re.sub(r"_([^_]*)_", lambda m: m[1].translate(sub_t), str(s))
    s = re.sub(r"\^([^^]*)\^", lambda m: m[1].translate(sup_t), s)
    return s.replace("Â·", "·")


def rruff_link(rid):
    return f"https://www.rruff.net/odr/rruff_sample/{rid}" if RRUFF_ID.match(str(rid)) else None


HERO_JS = os.path.join(APP_DIR, "web", "hero.js")
HERO_CSS = os.path.join(APP_DIR, "web", "hero.css")


def hero_assets():
    """The built hero bundle (web/hero.js, web/hero.css) from frontend/, or None if it hasn't been built.
    Cached per file modification time, so a rebuild is picked up without restarting the server."""
    if not (os.path.exists(HERO_JS) and os.path.exists(HERO_CSS)):
        return None
    return _read_hero(os.path.getmtime(HERO_JS), os.path.getmtime(HERO_CSS))


@st.cache_resource(max_entries=2)
def _read_hero(js_mtime, css_mtime):   # (no leading underscores: Streamlit must hash these to re-read on change)
    js_path, css_path = HERO_JS, HERO_CSS
    with open(js_path, encoding="utf-8") as f:
        js = f.read()
    with open(css_path, encoding="utf-8") as f:
        css = f.read()
    # The bundle is inlined into an HTML document: make sure no "</script" inside it can end the script tag early.
    return js.replace("</script", "<\\/script"), css.replace("</style", "<\\/style")


def hero_document(data):
    """A self-contained HTML document for the hero iframe; `data` becomes window.HERO_DATA."""
    assets = hero_assets()
    if assets is None:
        return None
    js, css = assets
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{css}</style></head>'
            f'<body><div id="root"></div><script>window.HERO_DATA = {payload};</script>'
            f'<script>{js}</script></body></html>')


def static_url(rel):
    """URL Streamlit serves a file in static/ at (server.enableStaticServing = true)."""
    return f"app/static/{rel}"
