"""Visual layer for the Overview (landing) page: styles and small SVG drawings made from real library data.

Layout rhythm borrowed from large editorial product pages (centred serif hero with captioned tiles around it,
numbered value points, soft story cards, a gallery, an FAQ); palette and type are the Field Guide's own.
Everything inserted into HTML is escaped; nothing a visitor types is ever rendered here.
"""
import re
from html import escape

import numpy as np

from ui import GRAPHITE, INK, MALACHITE, MALACHITE_WASH, MONO, MUTED, PAPER, RULE, SANS, SERIF, STONE

SAGE = "#DCE5DA"   # soft card fills
CLAY = "#EEDCCB"

CSS = f"""
<style>
  .lp-hero {{position: relative; min-height: 600px; display: flex; flex-direction: column; align-items: center;
             justify-content: center; text-align: center; padding: 3rem 0 2.5rem;}}
  .lp-eyebrow {{font-family: {SANS}; font-weight: 600; font-size: .74rem; letter-spacing: .16em;
                text-transform: uppercase; color: {MALACHITE}; margin-bottom: 1.1rem;}}
  .lp-hero h1 {{font-family: {SERIF}; font-weight: 600; font-size: clamp(2.7rem, 5.4vw, 4.7rem); line-height: 1.02;
                letter-spacing: -.02em; margin: 0 auto; max-width: 13ch; color: {INK}; padding: 0;}}
  .lp-lead {{font-family: {SANS}; font-size: 1.2rem; line-height: 1.55; color: {MUTED}; max-width: 42ch;
             margin: 1.3rem auto 1.9rem;}}
  .lp-cta {{display: flex; gap: .7rem; justify-content: center; flex-wrap: wrap;}}
  .lp-btn {{display: inline-block; padding: .75rem 1.3rem; border-radius: 10px; font-family: {SANS}; font-weight: 600;
            font-size: .98rem; text-decoration: none !important; transition: background .15s, border-color .15s;}}
  .lp-btn.primary {{background: {INK}; color: {PAPER} !important;}}
  .lp-btn.primary:hover {{background: {MALACHITE};}}
  .lp-btn.ghost {{border: 1px solid {RULE}; color: {INK} !important;}}
  .lp-btn.ghost:hover {{border-color: {INK};}}
  .lp-float {{position: absolute; width: 124px; text-align: left; font-family: {SANS}; font-size: .78rem;
              color: {MUTED}; line-height: 1.3;}}
  .lp-float .tile {{width: 124px; height: 100px; border-radius: 14px; overflow: hidden; background: {STONE};
                    margin-bottom: .4rem;}}
  .lp-float img {{width: 100%; height: 100%; object-fit: cover; display: block;}}
  .lp-f1 {{left: 1%; top: 6%;}}  .lp-f2 {{left: 8%; top: 50%;}}  .lp-f3 {{left: 0; top: 80%; width: 104px;}}
  .lp-f4 {{right: 1%; top: 4%;}} .lp-f5 {{right: 9%; top: 47%;}} .lp-f6 {{right: 0; top: 79%; width: 104px;}}
  .lp-f3 .tile, .lp-f6 .tile {{width: 104px; height: 84px;}}
  .lp-strip {{display: none; gap: .5rem; justify-content: center; margin: 2rem auto 0; max-width: 520px;}}
  .lp-strip img {{width: 23%; aspect-ratio: 1; object-fit: cover; border-radius: 12px;}}
  @media (max-width: 1100px) {{ .lp-float {{display: none;}} .lp-strip {{display: flex;}}
                                .lp-hero {{min-height: auto; padding-top: 1.5rem;}} }}

  .lp-stats {{display: grid; grid-template-columns: repeat(4, 1fr); border-top: 1px solid {INK};
              border-bottom: 1px solid {RULE}; margin: 1rem 0 1rem;}}
  .lp-stats > div {{padding: 1.2rem 1rem 1.1rem 0;}}
  .lp-stats .v {{font-family: {SERIF}; font-size: 2.3rem; font-weight: 600; color: {INK}; line-height: 1.1;}}
  .lp-stats .k {{font-family: {SANS}; font-size: .86rem; color: {MUTED}; margin-top: .25rem;}}
  @media (max-width: 760px) {{ .lp-stats {{grid-template-columns: repeat(2, 1fr);}} }}

  .lp-section {{margin: 4.4rem 0 1rem;}}
  .lp-kicker {{font-family: {MONO}; font-size: .8rem; color: {MALACHITE}; margin-bottom: .6rem;}}
  .lp-h2 {{font-family: {SERIF}; font-weight: 600; font-size: clamp(1.9rem, 3.2vw, 2.6rem); line-height: 1.1;
           letter-spacing: -.01em; color: {INK}; margin: 0 0 .7rem; max-width: 22ch; padding: 0;}}
  .lp-sub {{font-family: {SANS}; font-size: 1.06rem; line-height: 1.55; color: {MUTED}; max-width: 60ch; margin: 0 0 2rem;}}

  .lp-props {{display: grid; grid-template-columns: repeat(3, 1fr); gap: 2.2rem;}}
  .lp-props .n {{font-family: {MONO}; font-size: .85rem; color: {MALACHITE}; border-top: 1px solid {INK};
                 padding-top: .7rem; margin-bottom: .9rem;}}
  .lp-props h3 {{font-family: {SERIF}; font-weight: 600; font-size: 1.45rem; margin: 0 0 .5rem; color: {INK}; padding: 0;}}
  .lp-props p {{font-family: {SANS}; font-size: 1rem; line-height: 1.55; color: {MUTED}; margin: 0;}}

  .lp-split {{display: grid; grid-template-columns: 1.05fr 1fr; gap: 3rem; align-items: center;}}
  .lp-split p {{font-family: {SANS}; font-size: 1.04rem; line-height: 1.65; color: {INK}; margin: 0 0 1rem;}}
  .lp-figure {{margin: 0;}}
  .lp-figure img {{width: 100%; border-radius: 18px; display: block;}}
  .lp-figure figcaption {{font-family: {SANS}; font-size: .8rem; color: {MUTED}; margin-top: .55rem; line-height: 1.45;}}
  .lp-figure figcaption a {{color: {MUTED};}}

  .lp-stories {{display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.1rem;}}
  .lp-story {{border-radius: 20px; padding: 1.3rem 1.3rem 1.4rem; display: flex; flex-direction: column;}}
  .lp-story .t {{font-family: {MONO}; font-size: .76rem; color: {MUTED}; margin-bottom: .7rem;}}
  .lp-story h4 {{font-family: {SERIF}; font-weight: 600; font-size: 1.25rem; margin: 0 0 .45rem; color: {INK}; padding: 0;}}
  .lp-story p {{font-family: {SANS}; font-size: .95rem; line-height: 1.5; color: {INK}; opacity: .8; margin: 0 0 1.1rem;}}
  .lp-story .panel {{margin-top: auto; background: rgba(255,255,255,.55); border-radius: 14px; padding: .8rem .9rem;
                     height: 132px; display: flex; flex-direction: column; justify-content: center;}}
  .lp-rank {{font-family: {SANS}; font-size: .86rem; width: 100%; border-collapse: collapse;}}
  .lp-rank td {{padding: .25rem 0; border-bottom: 1px solid rgba(35,33,30,.12);}}
  .lp-rank tr:last-child td {{border-bottom: none;}}
  .lp-rank td.s {{font-family: {MONO}; text-align: right; color: {MUTED};}}
  .lp-rank tr:first-child td {{color: {MALACHITE}; font-weight: 600;}}

  .lp-steps {{display: grid; grid-template-columns: repeat(5, 1fr); border-top: 1px solid {INK};}}
  .lp-steps > div {{padding: 1rem 1.2rem 1.2rem 0;}}
  .lp-steps .n {{font-family: {MONO}; font-size: .78rem; color: {MALACHITE};}}
  .lp-steps h4 {{font-family: {SERIF}; font-weight: 600; font-size: 1.12rem; margin: .35rem 0 .35rem; color: {INK}; padding: 0;}}
  .lp-steps p {{font-family: {SANS}; font-size: .92rem; line-height: 1.5; color: {MUTED}; margin: 0;}}
  .lp-bragg {{display: grid; grid-template-columns: 1fr 1.25fr; gap: 2rem; align-items: center; background: {STONE};
              border-radius: 20px; padding: 1.6rem 1.8rem; margin-top: 1.6rem;}}
  .lp-bragg .eq {{font-family: {SERIF}; font-size: 2rem; color: {INK}; margin: .2rem 0 .6rem;}}
  .lp-bragg p {{font-family: {SANS}; font-size: .96rem; line-height: 1.55; color: {INK}; margin: 0;}}

  .lp-gallery {{display: grid; grid-template-columns: repeat(4, 1fr); gap: 1.1rem;}}
  .lp-mineral {{display: block; text-decoration: none !important; color: {INK} !important;}}
  .lp-mineral .ph {{aspect-ratio: 4 / 3; border-radius: 16px; overflow: hidden; background: {STONE};}}
  .lp-mineral img {{width: 100%; height: 100%; object-fit: cover; display: block; transition: transform .3s;}}
  .lp-mineral:hover img {{transform: scale(1.04);}}
  .lp-mineral h4 {{font-family: {SERIF}; font-weight: 600; font-size: 1.15rem; margin: .7rem 0 .1rem; padding: 0;}}
  .lp-mineral .f {{font-family: {SANS}; font-size: .9rem; color: {MUTED};}}
  .lp-mineral .go {{font-family: {SANS}; font-size: .88rem; color: {MALACHITE}; margin-top: .35rem; font-weight: 600;}}

  .lp-trust {{display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.1rem;}}
  .lp-trust > div {{background: {SAGE}; border-radius: 18px; padding: 1.3rem 1.3rem 1.4rem;}}
  .lp-trust h4 {{font-family: {SERIF}; font-weight: 600; font-size: 1.15rem; margin: 0 0 .4rem; color: {INK}; padding: 0;}}
  .lp-trust p {{font-family: {SANS}; font-size: .95rem; line-height: 1.5; color: {INK}; opacity: .82; margin: 0;}}
  .lp-team {{display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.6rem;}}
  .lp-team > div {{border-top: 1px solid {INK}; padding-top: .8rem;}}
  .lp-team .nm {{font-family: {SERIF}; font-weight: 600; font-size: 1.15rem; color: {INK};}}
  .lp-team .rl {{font-family: {SANS}; font-size: .9rem; color: {MALACHITE}; margin: .1rem 0 .4rem;}}
  .lp-team p {{font-family: {SANS}; font-size: .92rem; line-height: 1.5; color: {MUTED}; margin: 0;}}

  .lp-final {{background: {INK}; border-radius: 24px; padding: 3rem 2rem; text-align: center; margin: 4.5rem 0 2rem;}}
  .lp-final h2 {{font-family: {SERIF}; font-weight: 600; font-size: clamp(1.8rem, 3vw, 2.5rem); color: {PAPER};
                 margin: 0 0 .6rem; padding: 0;}}
  .lp-final p {{font-family: {SANS}; color: #CFC8BA; font-size: 1.05rem; margin: 0 0 1.5rem;}}
  .lp-final .lp-btn.primary {{background: {PAPER}; color: {INK} !important;}}
  .lp-final .lp-btn.primary:hover {{background: {SAGE};}}
  .lp-foot {{font-family: {SANS}; font-size: .8rem; line-height: 1.6; color: {MUTED}; border-top: 1px solid {RULE};
             padding-top: 1rem; margin-top: 2.5rem;}}
  .lp-foot a {{color: {MUTED};}}

  @media (max-width: 900px) {{
    .lp-props, .lp-split, .lp-stories, .lp-bragg, .lp-trust, .lp-team {{grid-template-columns: 1fr;}}
    .lp-gallery, .lp-steps {{grid-template-columns: repeat(2, 1fr);}}
  }}
</style>
"""


# Streamlit's own markdown styles (heading sizes from the theme, paragraph and table rules) are more specific than
# these classes, so the landing page's type sizes are marked !important, and its table borders reset.
CSS = re.sub(r"(font-size|line-height): ([^;}]+?)(\s*[;}])", r"\1: \2 !important\3", CSS)
CSS = CSS.replace("</style>", f"""
  .lp-rank, .lp-rank tr, .lp-rank td {{border: none !important; background: transparent !important;}}
  .lp-rank td {{border-bottom: 1px solid rgba(35,33,30,.12) !important; padding: .25rem 0 !important;}}
  .lp-rank tr:last-child td {{border-bottom: none !important;}}
  .lp-h2 {{max-width: 24ch;}}
</style>""")


def _downsample_max(v, n):
    """Keep peaks visible when drawing a 1,701-point pattern in a small space: max of each bucket."""
    v = np.asarray(v, float)
    edges = np.linspace(0, len(v), n + 1).astype(int)
    return np.array([v[a:b].max() if b > a else 0.0 for a, b in zip(edges[:-1], edges[1:])])


def spark_svg(v, w=124, h=100, color=MALACHITE, fill=MALACHITE_WASH, pad=8, label="diffraction pattern"):
    """A tiny diffraction pattern drawn from real data (hero tiles and story cards)."""
    d = _downsample_max(v, 120)
    top = d.max() if d.max() > 0 else 1.0
    xs = np.linspace(pad, w - pad, len(d))
    ys = h - pad - d / top * (h - 2 * pad)
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area = f"{pad},{h - pad} {line} {w - pad},{h - pad}"
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="100%" role="img" aria-label="{escape(label)}" '
            f'preserveAspectRatio="none"><polygon points="{area}" fill="{fill}"/>'
            f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.3" stroke-linejoin="round"/></svg>')


def mirror_svg(q, r, w=300, h=112, pad=6, label="your pattern above the line, a reference below"):
    """The mirror-plot idea in miniature: your pattern above the line, a reference below."""
    a, b = _downsample_max(q, 150), _downsample_max(r, 150)
    a, b = a / (a.max() or 1), b / (b.max() or 1)
    mid = h / 2
    xs = np.linspace(pad, w - pad, len(a))
    up = " ".join(f"{x:.1f},{mid - y * (mid - pad):.1f}" for x, y in zip(xs, a))
    dn = " ".join(f"{x:.1f},{mid + y * (mid - pad):.1f}" for x, y in zip(xs, b))
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="100%" role="img" aria-label="{escape(label)}">'
            f'<line x1="{pad}" x2="{w - pad}" y1="{mid}" y2="{mid}" stroke="{INK}" stroke-width="1"/>'
            f'<polyline points="{up}" fill="none" stroke="{MALACHITE}" stroke-width="1.3"/>'
            f'<polyline points="{dn}" fill="none" stroke="{GRAPHITE}" stroke-width="1.3"/></svg>')


def bragg_svg():
    """Original diagram of Bragg reflection: two rows of atoms a distance d apart, X-rays in and out at angle θ."""
    atoms = "".join(f'<circle cx="{40 + i * 46}" cy="{y}" r="7" fill="{GRAPHITE}" fill-opacity=".85"/>'
                    for y in (150, 205) for i in range(9))
    return (f'<svg viewBox="0 0 460 250" width="100%" role="img" '
            f'aria-label="Bragg reflection: X-rays reflecting off two layers of atoms a distance d apart">'
            f'<line x1="20" x2="440" y1="150" y2="150" stroke="{RULE}" stroke-dasharray="4 4"/>'
            f'<line x1="20" x2="440" y1="205" y2="205" stroke="{RULE}" stroke-dasharray="4 4"/>{atoms}'
            f'<polyline points="60,40 224,150 388,40" fill="none" stroke="{MALACHITE}" stroke-width="2.4"/>'
            f'<polyline points="40,80 224,205 408,80" fill="none" stroke="{MALACHITE}" stroke-width="2.4" stroke-opacity=".45"/>'
            f'<text x="52" y="30" font-family="{SANS}" font-size="13" fill="{INK}">incoming X-rays</text>'
            f'<text x="330" y="30" font-family="{SANS}" font-size="13" fill="{INK}">scattered</text>'
            f'<path d="M 182 150 A 44 44 0 0 1 187 124" fill="none" stroke="{INK}" stroke-width="1.2"/>'
            f'<text x="162" y="142" font-family="{SERIF}" font-style="italic" font-size="17" fill="{INK}">θ</text>'
            f'<line x1="448" x2="448" y1="150" y2="205" stroke="{INK}" stroke-width="1.2"/>'
            f'<text x="430" y="184" font-family="{SERIF}" font-style="italic" font-size="17" fill="{INK}">d</text></svg>')
