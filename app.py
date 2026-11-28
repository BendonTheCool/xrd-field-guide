"""XRD Mineral Matcher – Streamlit app.

Upload a powder X-ray diffraction pattern (2θ or d-spacing vs intensity). The app converts it to the
Cu Kα 2θ scale, preprocesses it the same way as the RRUFF reference library, and lists the closest
reference minerals by cosine similarity (k-nearest neighbours). Results are suggestions, not identifications.

Experimental scans and calculated patterns are ranked in two separate lists. Calculated patterns are
cleaner than any real measurement, so their scores run lower; side by side, a strong calculated match
is not hidden behind weaker experimental ones.

Run:  streamlit run app.py
"""
import os
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import xrd_core as xc

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("XRD_DATA_DIR", os.path.join(APP_DIR, "data"))
EXAMPLE_FILE = os.path.join(APP_DIR, "examples", "example_pattern.xy")
RRUFF_ID = re.compile(r"^R\d{6}$")
GROUPS = {  # list key -> (title, kinds, calibration tag, explanation)
    "exp": ("Closest experimental scans", ("xy_experimental",), "_exp",
            "Real RRUFF measurements. The most reliable list when the mineral has been measured by RRUFF."),
    "calc": ("Closest calculated patterns", xc.CALCULATED_KINDS, "_calc",
             "Computed from published crystal structures. Covers many more minerals, but calculated peaks "
             "are sharper and cleaner than real data, so scores here run lower."),
}

st.set_page_config(page_title="XRD Mineral Matcher", page_icon="🔬", layout="wide")


# ----------------------------------------------------------------------------- data
@st.cache_resource(show_spinner="Loading the reference library…")
def get_reference():
    X, meta, ev = xc.load_reference(DATA_DIR)
    return X, meta, ev, meta.name.to_numpy(dtype=object)


def pretty_formula(s: str) -> str:
    """RRUFF formula markup -> readable text: Ag_2_S -> Ag₂S, Cu^2+^ -> Cu²⁺."""
    sub = str.maketrans("0123456789+-.", "₀₁₂₃₄₅₆₇₈₉₊₋.")
    sup = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
    s = re.sub(r"_([^_]*)_", lambda m: m[1].translate(sub), str(s))
    s = re.sub(r"\^([^^]*)\^", lambda m: m[1].translate(sup), s)
    return s.replace("Â·", "·")


def rruff_link(rid: str):
    return f"https://www.rruff.net/odr/rruff_sample/{rid}" if RRUFF_ID.match(str(rid)) else None


try:
    X, META, EVAL, NAMES = get_reference()
except FileNotFoundError:
    st.title("🔬 XRD Mineral Matcher")
    st.error("The reference library was not found.")
    st.markdown(
        "Put these files in the app's `data/` folder (or set `XRD_DATA_DIR`):\n\n"
        "- `xrd_reference.npz`\n- `xrd_reference_meta.csv`\n- `evaluation_per_query.csv` (optional, for confidence hints)\n\n"
        "They are written by the Kaggle notebook (`/kaggle/working`) or by:\n\n"
        "```\npython build_reference.py --input DIF.zip XY_Processed.zip --out data\n```")
    st.stop()
except ValueError as e:
    st.error(f"The reference library could not be loaded: {e}")
    st.stop()

KIND = META.kind.to_numpy(dtype=object)


# ----------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Search settings")
    k = st.slider("Candidates per list", 3, 15, 5)
    tol = st.slider("Allowed 2θ offset (°)", 0.0, 0.30, 0.15, 0.05,
                    help="Small zero-offset or sample-height errors shift every peak. The search tries shifting your "
                         "pattern by up to this much and keeps the best match for each reference.")
    show = {g: st.checkbox(GROUPS[g][0], value=True,
                           help=f"{int(np.isin(KIND, GROUPS[g][1]).sum()):,} reference patterns. {GROUPS[g][3]}")
            for g in GROUPS}
    st.divider()
    st.caption(f"Library: {len(META):,} reference patterns, {META.name.nunique():,} minerals, "
               f"{META['sample'].nunique():,} RRUFF samples. Experimental scans cover "
               f"{META.name[META.kind == 'xy_experimental'].nunique():,} minerals.")
    if EVAL is not None and {"in_top5_exp", "in_top5_calc"} <= set(EVAL.columns):
        either = (EVAL.in_top5_exp.astype(bool) | EVAL.in_top5_calc.astype(bool)).mean()
        st.caption(f"Leave-one-sample-out test on {len(EVAL):,} RRUFF scans: the right mineral was in the top 5 "
                   f"of one of the two lists {either:.0%} of the time.")

shift_bins = int(round(tol / xc.STEP))


# ----------------------------------------------------------------------------- input
st.title("🔬 XRD Mineral Matcher")
st.markdown("Compare a powder X-ray diffraction pattern with the **RRUFF** reference library and see which minerals "
            "it most resembles. The app uses k-nearest neighbours with cosine similarity.")
st.info("Results are **suggestions**, not identifications. Measurement conditions, wavelength, 2θ range, noise, "
        "preferred orientation and mixtures of minerals all change how similar two patterns look. "
        "Confirm any match with other evidence.", icon="ℹ️")

tab_up, tab_paste, tab_ex = st.tabs(["📄 Upload a file", "✏️ Paste data", "🧪 Try a library example"])
raw, query, exclude, source, ex_row = None, None, None, None, None

with tab_up:
    up = st.file_uploader("Pattern file: two columns, 2θ (or d-spacing) and intensity",
                          type=["xy", "txt", "csv", "dat", "asc"],
                          help="Plain text. Columns may be separated by commas, tabs, spaces or semicolons. "
                               "Header and comment lines are ignored. Maximum 5 MB.")
    if up is not None:
        raw, source = up.getvalue(), "upload"
    if os.path.exists(EXAMPLE_FILE):
        with open(EXAMPLE_FILE, "rb") as f:
            st.download_button("Download a simulated example file", f.read(), "example_pattern.xy",
                               help="A simulated calcite scan, to see the expected format and try an upload.")

with tab_paste:
    txt = st.text_area("Paste two columns of numbers", height=180,
                       placeholder="5.00, 12.3\n5.02, 12.9\n5.04, 13.4\n…")
    if txt.strip() and source is None:
        raw, source = txt.encode("utf-8"), "paste"

with tab_ex:
    st.caption("Pick a real RRUFF scan. Its own sample is hidden from the search, so the app must recognise the "
               "mineral from *other* specimens, just like with a new upload.")
    exp_rows = META.index[META.kind == "xy_experimental"]
    ex_names = sorted(META.name[exp_rows].unique())
    if ex_names:
        c1, c2 = st.columns([3, 1])
        default = ex_names.index("Calcite") if "Calcite" in ex_names else 0
        ex_name = c1.selectbox("Mineral", ex_names, index=default)
        rows_for = list(exp_rows[META.name[exp_rows] == ex_name])
        pick_row = c2.selectbox("Sample", rows_for, format_func=lambda i: META.rruff_id.iat[i])
        use_example = st.toggle("Use this example as the query", value=True,
                                help="An uploaded file or pasted data takes priority over the example.")
        if use_example and source is None:
            ex_row = pick_row
            query, source = X[ex_row].copy(), "example"
            own = META["sample"].iat[ex_row]
            exclude = ((META["sample"] == own) | (META.refined_from == own)).to_numpy(dtype=bool)
    else:
        st.write("The library has no experimental scans.")

x_cu = y_in = None
if source in ("upload", "paste"):
    with st.expander("Measurement settings", expanded=True):
        c1, c2, c3 = st.columns(3)
        x_kind = c1.radio("First column is", ["2θ (degrees)", "d-spacing (Å)"], horizontal=True)
        wl_names = list(xc.WAVELENGTHS) + ["Other…"]
        wl_choice = c2.selectbox("X-ray wavelength", wl_names, disabled=x_kind.startswith("d"),
                                 help="Used to convert your 2θ values to the Cu Kα scale of the library.")
        wl = (c2.number_input("Wavelength (Å)", 0.1, 5.0, xc.CU_KA, 0.0001, format="%.4f")
              if wl_choice == "Other…" else xc.WAVELENGTHS[wl_choice])
        zero = c3.number_input("Zero-shift correction (° 2θ)", -2.0, 2.0, 0.0, 0.01,
                               disabled=x_kind.startswith("d"), help="Added to every 2θ value before matching.")
    try:
        x_in, y_in, info = xc.parse_user_pattern(raw)
        query, x_cu = xc.query_vector(x_in, y_in, "d" if x_kind.startswith("d") else "2theta", wl, zero)
        if info["skipped_lines"]:
            st.caption(f"Ignored {info['skipped_lines']} non-numeric line(s).")
        lo, hi = float(np.nanmin(x_cu)), float(np.nanmax(x_cu))
        if lo > 20 or hi < 50:
            st.warning(f"Your pattern covers only {lo:.1f}–{hi:.1f}° 2θ (Cu Kα scale). "
                       "Matches are less reliable with a short range.")
    except xc.PatternError as e:
        st.error(str(e))
        query = None
    except Exception:
        st.error("The data could not be read. Please upload a plain-text file with two numeric columns.")
        query = None


# ----------------------------------------------------------------------------- results
def mirror_plot(q, ref, ref_label):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xc.GRID, y=q, mode="lines", name="Your pattern", line=dict(width=1.3)))
    fig.add_trace(go.Scatter(x=xc.GRID, y=-ref, mode="lines", name=ref_label, line=dict(width=1.3)))
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=1.08),
                      xaxis_title="2θ (°, Cu Kα)", yaxis_title="processed intensity (reference drawn downward)",
                      hovermode="x unified")
    fig.update_yaxes(showticklabels=False, zeroline=True)
    return fig


def results_table(hits):
    rows = []
    for rank, (i, sim, sb) in enumerate(hits, 1):
        rid = META.rruff_id.iat[i]
        rows.append({"Rank": rank, "Mineral": META.name.iat[i], "Similarity": round(sim, 4),
                     "Reference type": xc.KIND_LABELS.get(KIND[i], KIND[i]),
                     "Chemistry": pretty_formula(META.chemistry.iat[i]), "Crystal system": META.crystal_system.iat[i],
                     "Offset used (°)": round(-sb * xc.STEP, 2), "RRUFF ID": rid, "RRUFF page": rruff_link(rid)})
    return pd.DataFrame(rows)


def confidence_text(sim, tag):
    cal = xc.calibration(EVAL, sim, tag)
    if not cal:
        return None
    return (f"In testing on held-out RRUFF scans, a first-place score near **{sim:.2f}** in this list was the right "
            f"mineral **{cal['top1']:.0%}** of the time, and the right mineral was in this list's top 5 "
            f"**{cal['top5']:.0%}** of the time ({cal['n']} test scans).")


if query is None:
    st.caption("Upload a file, paste data, or pick a library example to start.")
    st.stop()
if not any(show.values()):
    st.warning("Select at least one result list in the sidebar.")
    st.stop()

if source == "example":
    st.caption(f"Query: RRUFF scan of **{META.name.iat[ex_row]}** ({META.rruff_id.iat[ex_row]}), own sample hidden.")

all_hits, tables = [], []
cols = st.columns(sum(show.values()))
for col, g in zip(cols, [g for g in GROUPS if show[g]]):
    title, kinds, tag, expl = GROUPS[g]
    hits = xc.search(X, NAMES, query, ref_mask=np.isin(KIND, kinds), k=k, shift_bins=shift_bins, exclude=exclude)
    with col:
        st.subheader(title)
        st.caption(expl)
        if not hits:
            st.write("No reference patterns of this type.")
            continue
        top_i, top_sim, _ = hits[0]
        lead = top_sim - hits[1][1] if len(hits) > 1 else np.nan
        m1, m2 = st.columns(2)
        m1.metric("Top candidate", META.name.iat[top_i], f"similarity {top_sim:.3f}", delta_color="off")
        m2.metric("Lead over 2nd", f"{lead:.3f}" if np.isfinite(lead) else "–",
                  help="A small lead means several minerals fit almost equally well.")
        txt_conf = confidence_text(top_sim, tag)
        if txt_conf:
            st.markdown(txt_conf)
        if g == "exp" and top_sim < 0.85:
            st.warning("No experimental scan is very similar. The mineral may not have been measured by RRUFF, so "
                       "check the calculated list. The sample may also be a mixture, or the settings may be wrong.")
        if np.isfinite(lead) and lead < 0.005:
            st.caption("The top candidates are nearly tied. They are often related minerals (same structure type or "
                       "solid solution), which XRD alone cannot always tell apart.")
        table = results_table(hits)
        st.dataframe(table.drop(columns=["Reference type"]) if g == "exp" else table, hide_index=True,
                     width="stretch",
                     column_config={"Similarity": st.column_config.ProgressColumn("Similarity", min_value=0.0,
                                                                                   max_value=1.0, format="%.3f"),
                                    "RRUFF page": st.column_config.LinkColumn("RRUFF page", display_text="open")})
    all_hits += [(g, h) for h in hits]
    tables.append(table.assign(List=title))

if tables:
    out = pd.concat(tables, ignore_index=True).drop(columns=["RRUFF page"])
    st.download_button("Download results (CSV)", xc.to_csv_bytes(out[["List"] + [c for c in out if c != "List"]]),
                       "xrd_matches.csv", "text/csv")

if all_hits:
    st.subheader("Compare patterns")
    pick = st.selectbox("Candidate", range(len(all_hits)),
                        format_func=lambda j: f"{GROUPS[all_hits[j][0]][0].split()[1]}: "
                                              f"{META.name.iat[all_hits[j][1][0]]} ({all_hits[j][1][1]:.3f})")
    _, (i, sim, sb) = all_hits[pick]
    st.plotly_chart(mirror_plot(np.roll(query, sb), X[i],
                                f"{META.name.iat[i]} – {xc.KIND_LABELS.get(KIND[i], '')} ({META.rruff_id.iat[i]})"),
                    width="stretch")
    if sb:
        st.caption(f"Your pattern is drawn shifted by {-sb * xc.STEP:+.2f}° to its best alignment with this reference.")

if x_cu is not None:
    with st.expander("Your data as uploaded (converted to Cu Kα 2θ)"):
        fig = go.Figure(go.Scatter(x=x_cu, y=y_in, mode="lines", line=dict(width=1)))
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="2θ (°, Cu Kα)",
                          yaxis_title="intensity")
        st.plotly_chart(fig, width="stretch")

with st.expander("How it works and its limits"):
    st.markdown(
        "1. Your 2θ values are converted to the **Cu Kα** scale with Bragg's law (same d-spacings), or computed "
        "from d-spacings directly.\n"
        "2. The pattern is placed on a 5–90° grid (0.05° steps). A rolling-minimum baseline and the noise floor "
        "are removed, intensities are square-rooted so that small peaks count, and the pattern is scaled to "
        "unit length.\n"
        "3. The **cosine similarity** with every reference pattern is computed. The best reference of each "
        "mineral is kept, and minerals are ranked (k-nearest neighbours). Experimental scans and calculated "
        "patterns are ranked separately, because calculated patterns always score lower against real data.\n\n"
        "**Limits.** A mixture of minerals is compared as if it were one phase. Minerals missing from RRUFF "
        "cannot be found. Strong preferred orientation, very broad peaks, a large zero shift, or the wrong "
        "wavelength all lower similarity. Related minerals (e.g. garnets, amphiboles, apatites) are often "
        "confused with each other.")
    st.markdown(
        "**Data:** RRUFF Project powder diffraction data (DIF peak lists and processed XY profiles). "
        "Lafuente B, Downs R T, Yang H, Stone N (2015) *The power of databases: the RRUFF project.* In: "
        "Highlights in Mineralogical Crystallography, T Armbruster and R M Danisi, eds. Berlin, Germany, "
        "W. De Gruyter, pp 1–30.")
