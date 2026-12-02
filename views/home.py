"""XRD Field Guide – the Overview (landing) page: what the project is for, how it works, and who made it.

Numbers on this page are computed live from the reference library and the held-out test results, so they always
match the tool. Edit TEAM below with your names.
"""
import os
from html import escape

import numpy as np
import streamlit as st

import ui_landing as L
import xrd_core as xc
from site_data import (APP_DIR, LibraryMissing, hero_document, image_credits, pretty_formula, reference,
                       static_url)

# ---------------------------------------------------------------------------- edit me
TEAM = [
    ("[Student 1]", "Data and science lead",
     "Opened all 4,497 RRUFF files, wrote the parsers, and worked out which references are measured or calculated."),
    ("[Student 2]", "Model and testing lead",
     "Built the preprocessing and k-NN search, and designed the held-out test behind every number on this page."),
    ("[Student 3]", "App, design and safety lead",
     "Designed and built this website, its upload checks and safety settings, and published it."),
]
GALLERY = [("Calcite", "calcite.jpg"), ("Quartz", "quartz.jpg"), ("Almandine", "almandine.jpg"),
           ("Malachite", "malachite.jpg")]
GITHUB = "https://github.com/BendonTheCool/xrd-field-guide"


def html(s):
    """Render trusted page HTML. Lines must not start with spaces: markdown would turn them into code blocks."""
    st.markdown(" ".join(line.strip() for line in s.splitlines() if line.strip()), unsafe_allow_html=True)


def img(file, alt):
    return f'<img src="{static_url("img/" + file)}" alt="{escape(alt)}" loading="lazy">'


def credit(file):
    c = image_credits().get(file)
    if not c:
        return ""
    return (f'Photo: <a href="{escape(c["source"])}" target="_blank" rel="noopener noreferrer">{escape(c["author"])}</a>, '
            f'<a href="{escape(c["license_url"])}" target="_blank" rel="noopener noreferrer">{escape(c["license"])}</a>, '
            'via Wikimedia Commons')


@st.cache_data(show_spinner=False)
def demo():
    """Real data for the small drawings: the simulated calcite example run through the actual search."""
    X, meta, _ = reference()
    names = meta.name.to_numpy(dtype=object)
    kind = meta.kind.to_numpy(dtype=object)
    with open(os.path.join(APP_DIR, "examples", "example_pattern.xy"), "rb") as f:
        x, y, _ = xc.parse_user_pattern(f.read())
    q, _ = xc.query_vector(x, y)
    hits = xc.search(X, names, q, ref_mask=kind == "xy_experimental", k=3, shift_bins=3)

    def first_scan(mineral):
        rows = np.where((names == mineral) & (kind == "xy_experimental"))[0]
        return X[rows[0]] if len(rows) else None

    return {"q": q, "top": [(names[i], s) for i, s, _ in hits], "ref": X[hits[0][0]],
            "quartz": first_scan("Quartz"), "garnet": first_scan("Almandine")}


# ---------------------------------------------------------------------------- data
try:
    X, META, EVAL = reference()
except LibraryMissing:
    st.error("The reference library is missing, so this page can't show its figures. See the README to build it.")
    st.stop()

st.markdown(L.CSS, unsafe_allow_html=True)
kind = META.kind.to_numpy(dtype=object)
n_patterns, n_minerals = len(META), META.name.nunique()
top1 = float(EVAL.correct.mean()) if EVAL is not None else None
top5 = float(EVAL.in_top5.mean()) if EVAL is not None else None
d = demo()

# ---------------------------------------------------------------------------- hero
# The hero is a small React app (frontend/): a ShaderGradient background, a React Three Fiber crystal lattice and a
# Liquid Glass panel. It runs in an iframe; if the bundle hasn't been built, the static HTML hero below is used.
hero_doc = hero_document({
    "eyebrow": "Student project · X-ray diffraction",
    "title": "Every crystal has a fingerprint.",
    "lead": "XRD Field Guide reads a powder X-ray diffraction pattern and suggests which minerals it most "
            "resembles, with the evidence to check the answer yourself.",
    "meta": f"{n_patterns:,} reference patterns · {n_minerals:,} minerals · open RRUFF data",
    "primary": {"label": "Identify a pattern", "target": "identify"},
    "secondary": {"label": "See how it works", "target": "#how-it-works"},
})
if hero_doc:
    st.iframe(hero_doc, height=660)   # our own built bundle + server-computed numbers only (no user input)
    # A link the hero's glass buttons can click in this page (the top navigation collapses on phones).
    html('<a href="identify" target="_self" tabindex="-1" aria-hidden="true" '
         'style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)">Identify a pattern</a>')
else:
    html(f"""
<div class="lp-hero">
<div class="lp-float lp-f1"><div class="tile">{img("calcite.jpg", "A calcite crystal")}</div>Calcite · CaCO₃</div>
<div class="lp-float lp-f2"><div class="tile" style="background:{L.SAGE}">{L.spark_svg(d["quartz"], label="Diffraction pattern of quartz")}</div>Quartz, as X-rays see it</div>
<div class="lp-float lp-f3"><div class="tile">{img("malachite.jpg", "Malachite")}</div>Malachite</div>
<div class="lp-float lp-f4"><div class="tile">{img("quartz.jpg", "A cluster of quartz crystals")}</div>Quartz · SiO₂</div>
<div class="lp-float lp-f5"><div class="tile">{img("almandine.jpg", "An almandine garnet crystal")}</div>Almandine garnet</div>
<div class="lp-float lp-f6"><div class="tile" style="background:{L.CLAY}">{L.spark_svg(d["garnet"], color=L.GRAPHITE, fill="rgba(74,70,64,.10)", label="Diffraction pattern of almandine")}</div>Its fingerprint</div>
<div class="lp-eyebrow">A student science project · powder X-ray diffraction</div>
<h1>Every crystal has a fingerprint.</h1>
<p class="lp-lead">XRD Field Guide reads a powder X-ray diffraction pattern and suggests which minerals it most
resembles, with the evidence to check the answer yourself.</p>
<div class="lp-cta"><a class="lp-btn primary" href="identify" target="_self">Identify a pattern</a>
<a class="lp-btn ghost" href="#how-it-works" target="_self">See how it works</a></div>
<div class="lp-strip">{img("calcite.jpg", "Calcite")}{img("quartz.jpg", "Quartz")}{img("almandine.jpg", "Almandine garnet")}{img("malachite.jpg", "Malachite")}</div>
</div>
""")

stats = [(f"{n_patterns:,}", "reference patterns"), (f"{n_minerals:,}", "minerals")]
if top1 is not None:
    stats += [(f"{top1:.0%}", "right on the first try"), (f"{top5:.0%}", "right within the top five")]
html('<div class="lp-stats">' + "".join(f'<div><div class="v">{v}</div><div class="k">{escape(k)}</div></div>'
                                       for v, k in stats) + "</div>")
if EVAL is not None:
    html(f'<div class="lp-foot" style="border:none;margin:0;padding:0">Accuracy from a held-out test on '
         f'{len(EVAL):,} real RRUFF scans that the tool had never seen. Real-world scans usually score lower.</div>')

# ---------------------------------------------------------------------------- 01 / 02 / 03
html("""
<div class="lp-section">
<div class="lp-props">
<div><div class="n">01</div><h3>Read the fingerprint</h3><p>Upload a scan from any lab. The site converts it to a
common scale, removes the background and noise, and compares its whole shape with every reference.</p></div>
<div><div class="n">02</div><h3>See the evidence</h3><p>A mirror plot puts your pattern above a line and each
candidate below it, so you can check peak by peak whether a match really holds up.</p></div>
<div><div class="n">03</div><h3>Know how sure to be</h3><p>Every list says how often a score like yours was right
in testing, and flags close calls, weak matches and possible mixtures.</p></div>
</div></div>
""")

# ---------------------------------------------------------------------------- why
html(f"""
<div class="lp-section"><div class="lp-split">
<div>
<div class="lp-kicker">Why we built it</div>
<h2 class="lp-h2">Identifying a mineral shouldn't need an expert and a software licence.</h2>
<p>When X-rays hit a crystal, its layers of atoms scatter them at angles set by how the atoms are stacked. Plot
those angles and every mineral draws its own pattern of peaks. Scientists identify minerals by matching that
pattern against reference libraries, usually with licensed software and years of training.</p>
<p>The RRUFF Project publishes thousands of reference patterns for free. We built a tool on top of them, so
students, teachers and mineral clubs can turn a scan into a short, honest list of likely minerals.</p>
</div>
<figure class="lp-figure">{img("diffractometer.jpg", "An X-ray powder diffractometer")}
<figcaption>An X-ray diffractometer measures the angles at which a powdered sample scatters X-rays.
{credit("diffractometer.jpg")}</figcaption></figure>
</div></div>
""")

# ---------------------------------------------------------------------------- stories
rank_rows = "".join(f'<tr><td>{escape(n)}</td><td class="s">{s:.3f}</td></tr>' for n, s in d["top"])
html(f"""
<div class="lp-section">
<div class="lp-kicker">From sample to shortlist</div>
<h2 class="lp-h2">One afternoon in the lab</h2>
<p class="lp-sub">What a student sees using the site, drawn from a real run of our simulated calcite example.</p>
<div class="lp-stories">
<div class="lp-story" style="background:{L.SAGE}"><div class="t">1:05 PM · Lab</div><h4>Scan a sample</h4>
<p>A diffractometer measures the powdered sample and saves two columns: angle and intensity.</p>
<div class="panel">{L.spark_svg(d["q"], w=300, h=112, label="The uploaded calcite pattern")}</div></div>
<div class="lp-story" style="background:{L.CLAY}"><div class="t">1:12 PM · Upload</div><h4>Get a shortlist</h4>
<p>In about a second the site ranks the closest measured minerals and says how sure to be.</p>
<div class="panel"><table class="lp-rank">{rank_rows}</table></div></div>
<div class="lp-story" style="background:{L.STONE}"><div class="t">1:13 PM · Check</div><h4>Compare peak by peak</h4>
<p>The mirror plot lines the scan up against the top candidate, so the match can be checked by eye.</p>
<div class="panel">{L.mirror_svg(d["q"], d["ref"], label="Your pattern above the line, calcite below")}</div></div>
</div></div>
""")

# ---------------------------------------------------------------------------- how it works
html(f"""
<div class="lp-section" id="how-it-works">
<div class="lp-kicker">How it works</div>
<h2 class="lp-h2">Five steps from a raw scan to ranked candidates</h2>
<p class="lp-sub">The same steps run on your pattern and on all {n_patterns:,} references, so every comparison
is like for like. The method is k-nearest neighbours, a machine-learning technique.</p>
<div class="lp-steps">
<div><div class="n">1</div><h4>Same scale</h4><p>Bragg's law converts angles from any X-ray tube to the copper scale the
library uses.</p></div>
<div><div class="n">2</div><h4>Same grid</h4><p>Every pattern is placed on 1,701 points from 5° to 90°. Gaps stay
empty.</p></div>
<div><div class="n">3</div><h4>Clean</h4><p>The background is traced from below and removed, then the noise
floor.</p></div>
<div><div class="n">4</div><h4>Fair</h4><p>Intensities are square-rooted so small peaks count, and scaled so only
shape matters.</p></div>
<div><div class="n">5</div><h4>Compare</h4><p>Cosine similarity with every reference; the best match per mineral is
ranked.</p></div>
</div>
<div class="lp-bragg">
<div><div class="lp-kicker">The physics</div><div class="eq">nλ = 2d sin θ</div>
<p>X-rays of wavelength λ reflect strongly only at angles θ where waves bouncing off neighbouring layers of
atoms, a distance d apart, line up. Each mineral's spacings d give its own set of angles: its fingerprint.</p></div>
<div>{L.bragg_svg()}</div>
</div></div>
""")

# ---------------------------------------------------------------------------- gallery
cards = []
for name, file in GALLERY:
    rows = META[META.name == name]
    if not len(rows):
        continue
    n_meas = int((rows.kind == "xy_experimental").sum())
    formula = pretty_formula(rows.chemistry.iloc[0])
    go = (f'<div class="go">Try a real {escape(name.lower())} scan →</div>' if n_meas else "")
    href = f"identify?mineral={escape(name)}" if n_meas else "identify"
    cards.append(f'<a class="lp-mineral" href="{href}" target="_self"><div class="ph">{img(file, name)}</div>'
                 f'<h4>{escape(name)}</h4><div class="f">{escape(formula)} · {n_meas} measured, {len(rows)} total '
                 f'references</div>{go}</a>')
html(f"""
<div class="lp-section">
<div class="lp-kicker">In the library</div>
<h2 class="lp-h2">Meet a few minerals</h2>
<p class="lp-sub">Pick one to open a real RRUFF scan of it in the tool, with its own sample hidden from the search.</p>
<div class="lp-gallery">{"".join(cards)}</div></div>
""")

# ---------------------------------------------------------------------------- trust
html("""
<div class="lp-section">
<div class="lp-kicker">Built to be honest</div>
<h2 class="lp-h2">Candidates to check, never verdicts</h2>
<div class="lp-trust">
<div><h4>Nothing is stored</h4><p>Uploads are read in memory as plain numbers and discarded. No accounts, no
sign-in, no tracking.</p></div>
<div><h4>It shows its uncertainty</h4><p>Each list says how often a score like yours was right in testing, and
flags close calls between related minerals.</p></div>
<div><h4>It says what each reference is</h4><p>Real measurements and patterns calculated from crystal structures are
labelled and ranked separately.</p></div>
</div></div>
""")

# ---------------------------------------------------------------------------- team
html('<div class="lp-section"><div class="lp-kicker">The team</div><h2 class="lp-h2">Who built it</h2>'
     '<div class="lp-team">' + "".join(
         f'<div><div class="nm">{escape(n)}</div><div class="rl">{escape(r)}</div><p>{escape(b)}</p></div>'
         for n, r, b in TEAM) + "</div></div>")

# ---------------------------------------------------------------------------- FAQ (native, accessible)
html('<div class="lp-section"><div class="lp-kicker">Questions</div><h2 class="lp-h2">Frequently asked</h2></div>')
faq = [
    ("What is X-ray diffraction?",
     "A way to see how atoms are arranged inside a crystal. A beam of X-rays hits a powdered sample, and a detector "
     "records how strongly the X-rays scatter at each angle. The peaks in that pattern come from the spacing of the "
     "layers of atoms, so each mineral gives its own pattern."),
    ("Is the top result an identification?",
     "No. It is the closest match in our library, and a strong lead. Related minerals, such as different garnets, "
     "can look almost the same. Mixtures, a short scan range, heavy noise or the wrong wavelength setting can all "
     "mislead the search. Confirm any match with other evidence."),
    ("What files can I upload?",
     "Plain text with two columns: the angle 2θ (or the d-spacing) and the intensity, separated by commas, tabs, "
     "spaces or semicolons. Header and comment lines are fine, and the limit is 5 MB. Files from instruments in "
     "binary formats need exporting to text first."),
    ("What if my sample is a mixture?",
     "The main lists compare your pattern as if it were one mineral. A two-mineral check below them looks for the "
     "best pair of references and says how unusual the improvement is, so you can judge whether a mixture is likely."),
    ("Where does the data come from?",
     "From the RRUFF Project's free powder diffraction files: measured scans of real samples, plus patterns "
     "calculated from published crystal structures. The site labels which is which."),
    ("How was this built?",
     "In Python, with NumPy, SciPy, pandas, Plotly and Streamlit. We used an SI coding assistant (Claude) during "
     "development and checked its work with automated tests and our own held-out evaluation. The code is on "
     f"[GitHub]({GITHUB})."),
]
for q_text, a_text in faq:
    with st.expander(q_text):
        st.markdown(a_text)

# ---------------------------------------------------------------------------- final CTA + credits
html("""
<div class="lp-final"><h2>Have a pattern? See what it resembles.</h2>
<p>Upload a scan, paste two columns of numbers, or try a real library sample.</p>
<a class="lp-btn primary" href="identify" target="_self">Identify a pattern</a></div>
""")
photo_credits = " · ".join(f"{escape(f.split('.')[0].capitalize())}: {credit(f)}" for _, f in GALLERY
                           if f in image_credits())
html(f"""
<div class="lp-foot">
<b>Data:</b> RRUFF Project. Lafuente B, Downs R T, Yang H, Stone N (2015) The power of databases: the RRUFF project.
In: Highlights in Mineralogical Crystallography, T Armbruster and R M Danisi, eds. De Gruyter, pp 1–30.<br>
<b>Photos:</b> {photo_credits}.<br>
Drawings and charts on this page are original, made from the RRUFF data. Results are suggestions, not
identifications.
</div>
""")
