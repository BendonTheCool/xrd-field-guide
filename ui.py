"""Visual layer for the XRD Field Guide: palette, typography, chart styling and HTML fragments.

Everything inserted into HTML here goes through html.escape. Visitor-supplied text (file contents, pasted data)
is never rendered as HTML anywhere in the app.
"""
from html import escape

import numpy as np
import plotly.graph_objects as go

import xrd_core as xc

# ---------------------------------------------------------------------------- palette (mineral field guide)
PAPER = "#F3EEE4"       # warm paper
STONE = "#E8E1D3"       # panel / unmeasured region
INK = "#23211E"         # charcoal text
MUTED = "#6B655C"       # secondary text
RULE = "#CDC3B1"        # hairlines
MALACHITE = "#1F6B52"   # the one accent: the visitor's own pattern and key highlights
MALACHITE_WASH = "rgba(31,107,82,0.10)"
GRAPHITE = "#4A4640"    # reference patterns
OCHRE = "#9C7A3C"       # cautions (not alarm red: these are notes, not errors)

SERIF = "'Source Serif 4','Source Serif Pro',Georgia,serif"
SANS = "'Source Sans 3','Source Sans Pro',system-ui,sans-serif"
MONO = "'Source Code Pro',Consolas,monospace"

CSS = f"""
<style>
  .block-container {{max-width: 1180px; padding-top: 2.4rem; padding-bottom: 4rem;}}
  header[data-testid="stHeader"] {{background: {PAPER}; border-bottom: 1px solid {RULE};}}
  .kicker {{font-family: {SANS}; font-weight: 600; font-size: .74rem; letter-spacing: .16em;
            text-transform: uppercase; color: {MALACHITE}; margin-bottom: .35rem;}}
  .masthead-title {{font-family: {SERIF}; font-weight: 600; font-size: 2.7rem; line-height: 1.05;
                    color: {INK}; margin: 0 0 .7rem 0; letter-spacing: -.01em;}}
  .dek {{font-family: {SERIF}; font-size: 1.12rem; line-height: 1.55; color: {INK}; max-width: 60ch; margin: 0;}}
  .libcard {{font-family: {MONO}; font-size: .78rem; line-height: 1.7; color: {MUTED};
             border-left: 1px solid {RULE}; padding-left: 1rem; margin-top: 1.6rem;}}
  .libcard b {{color: {INK}; font-weight: 600;}}
  .libcard .lbl {{font-family: {SANS}; letter-spacing: .14em; text-transform: uppercase; font-size: .68rem;
                  color: {INK}; font-weight: 600;}}
  .rule-heavy {{border-top: 2px solid {INK}; margin: 1.6rem 0 0 0;}}
  .sec {{display: flex; align-items: baseline; gap: .7rem; border-top: 1px solid {INK};
         padding-top: .55rem; margin: 2.2rem 0 .9rem 0;}}
  .sec.first {{margin-top: 1.2rem;}}
  .sec .num {{font-family: {MONO}; font-size: .8rem; color: {MALACHITE}; min-width: 1.4rem;}}
  .sec h2 {{font-family: {SERIF}; font-weight: 600; font-size: 1.45rem; margin: 0; padding: 0; color: {INK};}}
  .sec .aside {{margin-left: auto; font-family: {SANS}; font-size: .82rem; color: {MUTED};}}
  .sub {{font-family: {SANS}; font-weight: 600; font-size: .72rem; letter-spacing: .14em; text-transform: uppercase;
         color: {INK}; margin: 1.3rem 0 .35rem 0; padding-bottom: .25rem; border-bottom: 1px solid {RULE};}}
  .lede {{font-family: {SERIF}; font-size: 1.02rem; line-height: 1.55; color: {INK}; max-width: 70ch;}}
  .muted {{color: {MUTED}; font-size: .9rem; line-height: 1.5;}}
  .pick-hint {{margin: -.35rem 0 .6rem 0;}}
  /* segmented controls (Pattern source): wrap onto a second row instead of hiding buttons in a sideways scroll */
  [data-testid="stButtonGroup"] [role="radiogroup"] {{flex-wrap: wrap !important; overflow-x: visible !important;
    row-gap: .35rem;}}
  .readout {{font-family: {MONO}; font-size: .8rem; color: {MUTED}; display: flex; flex-wrap: wrap;
             gap: .15rem 1.5rem; padding: .45rem 0; border-top: 1px solid {RULE}; border-bottom: 1px solid {RULE};}}
  .readout b {{color: {INK}; font-weight: 600;}}
  .note {{border-left: 2px solid {GRAPHITE}; padding: .3rem 0 .3rem .8rem; margin: .55rem 0; font-size: .93rem;
          line-height: 1.5; color: {INK};}}
  .note.warn {{border-left-color: {OCHRE}; background: rgba(156,122,60,.07);}}
  .note .lbl {{font-family: {SANS}; font-weight: 600; font-size: .68rem; letter-spacing: .14em;
               text-transform: uppercase; color: {OCHRE}; margin-right: .5rem;}}
  .note.ok .lbl {{color: {MALACHITE};}}
  .note.ok {{border-left-color: {MALACHITE};}}
  .verdict {{font-family: {SERIF}; font-size: 1.02rem; line-height: 1.5; margin: .2rem 0 .6rem 0;}}
  .verdict b {{color: {MALACHITE};}}
  table.idx {{width: 100%; border-collapse: collapse; margin: .2rem 0 .4rem 0;}}
  table.idx td {{padding: .5rem .45rem .45rem 0; border-bottom: 1px solid {RULE}; vertical-align: top;}}
  table.idx tr:first-child td {{border-top: 1px solid {INK};}}
  table.idx .rank {{font-family: {MONO}; font-size: .8rem; color: {MUTED}; width: 1.9rem; padding-top: .62rem;}}
  table.idx .name {{font-family: {SERIF}; font-size: 1.08rem; font-weight: 600; color: {INK}; line-height: 1.25;}}
  table.idx .name a {{color: {INK}; text-decoration: none; border-bottom: 1px solid {RULE};}}
  table.idx .name a:hover {{border-bottom-color: {MALACHITE}; color: {MALACHITE};}}
  table.idx .meta {{font-family: {SANS}; font-size: .84rem; color: {MUTED}; margin-top: .1rem;}}
  table.idx .meta .id {{font-family: {MONO}; font-size: .76rem;}}
  table.idx .score {{width: 8.2rem; text-align: right; font-family: {MONO}; font-size: .9rem; color: {INK};
                     padding-top: .6rem;}}
  table.idx tr.lead .rank, table.idx tr.lead .score {{color: {MALACHITE}; font-weight: 600;}}
  .bar {{height: 3px; background: {RULE}; margin-top: .35rem;}}
  .bar > span {{display: block; height: 3px; background: {GRAPHITE};}}
  table.idx tr.lead .bar > span {{background: {MALACHITE};}}
  .plate {{font-family: {SANS}; font-size: .82rem; color: {MUTED}; margin-top: -.3rem; line-height: 1.45;}}
  .plate b {{font-weight: 600; letter-spacing: .12em; text-transform: uppercase; color: {INK}; font-size: .7rem;
             margin-right: .4rem;}}
  .empty {{border: 1px dashed {RULE}; padding: 2.2rem 1.4rem; text-align: center; color: {MUTED};
           font-family: {SERIF}; font-size: 1.05rem;}}
  ol.method {{padding-left: 1.2rem; margin: .2rem 0;}}
  ol.method li {{margin-bottom: .55rem; line-height: 1.5; font-size: .95rem;}}
  ol.method li b {{font-family: {SERIF};}}
  table.facts {{border-collapse: collapse; font-size: .88rem; width: 100%;}}
  table.facts td {{padding: .3rem .4rem .3rem 0; border-bottom: 1px solid {RULE};}}
  table.facts td.v {{font-family: {MONO}; text-align: right; color: {INK};}}
  .credit {{font-size: .82rem; color: {MUTED}; line-height: 1.5; margin-top: .8rem;}}
  table.idx .hz {{font-family: {SANS}; font-size: .8rem; color: {OCHRE}; margin-top: .2rem; line-height: 1.35;}}
  /* Streamlit's markdown table styles draw a full grid; these tables use horizontal rules only */
  table.idx, table.idx tr, table.idx td, table.facts, table.facts tr, table.facts td {{
    border-left: none !important; border-right: none !important; border-top: none !important;
    background: transparent !important;}}
  table.idx td, table.facts td {{border-bottom: 1px solid {RULE} !important;}}
  table.idx tr:first-child td {{border-top: 1px solid {INK} !important;}}
  @media (max-width: 640px) {{
    .sec {{flex-wrap: wrap;}}
    .sec .aside {{margin-left: 0; width: 100%; padding-left: 2.1rem;}}
  }}
</style>
"""


# ---------------------------------------------------------------------------- HTML fragments
def masthead(n_patterns, n_minerals, n_measured, n_measured_minerals, n_calc, ev_summary,
             title="XRD Field Guide", kicker="RRUFF powder diffraction · nearest-neighbour comparison"):
    left = (
        f'<div class="kicker">{escape(kicker)}</div>'
        f'<div class="masthead-title">{escape(title)}</div>'
        f'<p class="dek">Compare a powder X-ray diffraction pattern with {n_patterns:,} reference patterns of '
        f'{n_minerals:,} minerals and see which it most resembles. Every result is a <em>candidate to check</em>, '
        'not an identification.</p>')
    right = (
        '<div class="libcard"><span class="lbl">Reference library</span><br>'
        f'<b>{n_measured:,}</b> measured scans &middot; {n_measured_minerals:,} minerals<br>'
        f'<b>{n_calc:,}</b> calculated patterns<br>'
        f'{escape(ev_summary)}</div>')
    return left, right


def section(num, title, aside="", first=False):
    a = f'<span class="aside">{escape(aside)}</span>' if aside else ""
    return (f'<div class="sec{" first" if first else ""}"><span class="num">{escape(str(num))}</span>'
            f'<h2>{escape(title)}</h2>{a}</div>')


def sub(title):
    return f'<div class="sub">{escape(title)}</div>'


def note(text, level="note", label=None):
    """text may contain <b>/<em> from trusted app strings only; callers escape any data they insert."""
    lbl = label or {"warn": "Caution", "ok": "Check", "note": "Note"}[level]
    return f'<div class="note {level}"><span class="lbl">{escape(lbl)}</span>{text}</div>'


def readout(items):
    return '<div class="readout">' + "".join(f"<span>{escape(k)} <b>{escape(v)}</b></span>" for k, v in items) + "</div>"


def index_table(rows):
    """rows: dicts with rank, name, formula, system, kind, rid, link, sim. Rendered as a ruled field-guide index."""
    out = ['<table class="idx">']
    for r in rows:
        name = escape(r["name"])
        if r.get("link"):
            name = f'<a href="{escape(r["link"])}" target="_blank" rel="noopener noreferrer">{name}</a>'
        bits = [escape(b) for b in (r.get("formula"), r.get("system"), r.get("kind")) if b]
        meta = " &middot; ".join(bits)
        if r.get("rid"):
            meta += f' &middot; <span class="id">{escape(r["rid"])}</span>'
        if r.get("hazard"):
            meta += f'<div class="hz">▲ {escape(r["hazard"])}</div>'
        pct = max(0.0, min(1.0, float(r["sim"]))) * 100
        out.append(
            f'<tr class="{"lead" if r["rank"] == 1 else ""}"><td class="rank">{r["rank"]:02d}</td>'
            f'<td><div class="name">{name}</div><div class="meta">{meta}</div></td>'
            f'<td class="score">{r["sim"]:.3f}<div class="bar"><span style="width:{pct:.1f}%"></span></div></td></tr>')
    out.append("</table>")
    return "".join(out)


def plate(label, text):
    return f'<div class="plate"><b>{escape(label)}</b>{text}</div>'


# ---------------------------------------------------------------------------- charts
def _style(fig, height):
    fig.update_layout(
        height=height, margin=dict(l=6, r=6, t=10, b=44), paper_bgcolor=PAPER, plot_bgcolor=PAPER,
        font=dict(family=SANS, size=13, color=INK), showlegend=False, hovermode="x unified",
        hoverlabel=dict(bgcolor=PAPER, bordercolor=RULE, font=dict(family=MONO, size=12, color=INK)))
    fig.update_xaxes(
        range=[xc.TT_MIN, xc.TT_MAX], dtick=10, showline=True, linecolor=INK, linewidth=1, mirror=False,
        ticks="outside", tickcolor=INK, ticklen=5, tickfont=dict(family=MONO, size=11, color=MUTED),
        minor=dict(ticks="outside", ticklen=2, dtick=2, tickcolor=RULE), showgrid=True,
        gridcolor="rgba(35,33,30,0.07)", zeroline=False,
        title=dict(text="2θ (degrees, Cu Kα scale)", font=dict(size=12, color=MUTED), standoff=8),
        hoverformat=".2f")
    fig.update_yaxes(showticklabels=False, showgrid=False, zeroline=False, fixedrange=True)
    return fig


def _label(fig, x, y, text, color, anchor="left", yanchor="top"):
    fig.add_annotation(x=x, y=y, xref="x", yref="y", text=text, showarrow=False, xanchor=anchor, yanchor=yanchor,
                       font=dict(family=SANS, size=12, color=color))


def pattern_figure(q, peaks=(), raw=None, coverage=None, height=330):
    """The visitor's pattern. raw=(x_cu, y) draws the data as uploaded instead of the processed pattern."""
    fig = go.Figure()
    if coverage and np.all(np.isfinite(coverage)):
        lo, hi = coverage
        for a, b in ((xc.TT_MIN, lo), (hi, xc.TT_MAX)):
            if b - a > 0.2:
                fig.add_vrect(x0=a, x1=b, fillcolor=STONE, line_width=0, layer="below")
        if raw is None and lo - xc.TT_MIN > 9:
            _label(fig, (xc.TT_MIN + lo) / 2, 1.0, "not measured", MUTED, "center")
    if raw is not None:
        x, y = raw
        ok = (x >= xc.TT_MIN) & (x <= xc.TT_MAX)
        fig.add_trace(go.Scatter(x=x[ok], y=y[ok], mode="lines", line=dict(color=MALACHITE, width=1.1),
                                 name="as uploaded", hovertemplate="%{y:.0f}<extra>intensity</extra>"))
        fig.update_yaxes(showticklabels=True, tickfont=dict(family=MONO, size=10, color=MUTED))
    else:
        top = float(np.max(q)) if np.any(q) else 1.0
        fig.add_trace(go.Scatter(x=xc.GRID, y=q / top, mode="lines", line=dict(color=MALACHITE, width=1.3),
                                 fill="tozeroy", fillcolor=MALACHITE_WASH, name="processed",
                                 hovertemplate="%{y:.2f}<extra>processed</extra>"))
        if len(peaks):
            pos = np.asarray(peaks)
            fig.add_trace(go.Scatter(
                x=pos, y=np.full(len(pos), -0.045), mode="markers", name="peaks",
                marker=dict(symbol="line-ns", size=9, line=dict(width=1.4, color=INK)),
                customdata=xc.tt_to_d(pos), hovertemplate="peak %{x:.2f}° · d = %{customdata:.3f} Å<extra></extra>"))
        fig.update_yaxes(range=[-0.09, 1.08])
    return _style(fig, height)


def mirror_figure(q, ref, ref_label, unexplained=(), height=400, ref_color=GRAPHITE):
    """Visitor's pattern above the axis, reference below: the shapes line up peak for peak if they match."""
    tq = float(np.max(q)) if np.any(q) else 1.0
    tr = float(np.max(ref)) if np.any(ref) else 1.0
    fig = go.Figure()
    fig.add_hline(y=0, line=dict(color=INK, width=1))
    fig.add_trace(go.Scatter(x=xc.GRID, y=q / tq, mode="lines", line=dict(color=MALACHITE, width=1.25),
                             fill="tozeroy", fillcolor=MALACHITE_WASH, name="your pattern",
                             hovertemplate="%{y:.2f}<extra>your pattern</extra>"))
    fig.add_trace(go.Scatter(x=xc.GRID, y=-ref / tr, mode="lines", line=dict(color=ref_color, width=1.15),
                             fill="tozeroy", fillcolor="rgba(74,70,64,0.08)", name="reference",
                             customdata=ref / tr, hovertemplate="%{customdata:.2f}<extra>reference</extra>"))
    if len(unexplained):
        pos = np.array([p for p, _ in unexplained])
        h = np.array([v for _, v in unexplained])
        fig.add_trace(go.Scatter(
            x=pos, y=h + 0.07, mode="markers", name="unexplained",
            marker=dict(symbol="triangle-down", size=9, color=OCHRE), customdata=xc.tt_to_d(pos),
            hovertemplate="no counterpart at %{x:.2f}° (d = %{customdata:.3f} Å)<extra></extra>"))
    _label(fig, xc.TT_MIN + 0.8, 1.12, "YOUR PATTERN", MALACHITE)
    _label(fig, xc.TT_MIN + 0.8, -1.12, escape(ref_label).upper(), ref_color, yanchor="bottom")
    fig.update_yaxes(range=[-1.18, 1.18])
    return _style(fig, height)
