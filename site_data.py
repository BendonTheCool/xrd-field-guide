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


def static_url(rel):
    """URL Streamlit serves a file in static/ at (server.enableStaticServing = true)."""
    return f"app/static/{rel}"
