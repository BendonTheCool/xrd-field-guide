"""XRD Field Guide – the "Identify a pattern" page.

A visitor uploads, pastes or picks a powder X-ray diffraction pattern. The app converts it to the Cu Kα 2θ scale,
preprocesses it exactly like the RRUFF reference library, and ranks the closest reference minerals by cosine
similarity (k-nearest neighbours). Measured RRUFF scans and calculated patterns are ranked in separate lists.
Results are candidates to check, not identifications.

Run the whole site with:  streamlit run app.py
"""
import os

import numpy as np
import pandas as pd
import streamlit as st

import ui
import xrd_core as xc
from site_data import APP_DIR, LibraryMissing, pretty_formula, reference, rruff_link

EXAMPLES = {
    "Calcite": ("example_pattern.xy", "A simulated scan of calcite, one mineral."),
    "Calcite + quartz mixture": ("example_mixture.xy", "A simulated scan of a calcite + quartz mixture."),
}
SOURCE_HINTS = {
    "Upload": "<b>Upload</b>: a full scan file from an X-ray instrument (hundreds of rows). "
              "Only have a short table of peaks? Use <b>Peak list</b>.",
    "Paste": "<b>Paste</b>: the same two columns as a scan file, copied as text.",
    "Peak list": "<b>Peak list</b>: a short table of the strongest peaks, e.g. from a book, data sheet or lab report.",
    "RRUFF scan": "<b>RRUFF scan</b>: no data of your own? Try a real library scan.",
    "Simulated": "<b>Simulated</b>: made-up example scans, including a two-mineral mixture.",
}
# Calcite's strongest lines (d-spacing, intensity) from a standard reference table, for the "Load an example" button
PEAK_EXAMPLE = "d, I\n3.035, 100\n3.86, 12\n2.495, 14\n2.285, 18\n2.095, 18\n1.913, 17\n1.875, 17\n"
LISTS = {
    "exp": dict(title="Measured references", kinds=("xy_experimental",), tag="_exp",
                blurb="Real RRUFF powder scans. The most trustworthy list when RRUFF has measured the mineral."),
    "calc": dict(title="Calculated references", kinds=xc.CALCULATED_KINDS, tag="_calc",
                 blurb="Computed from published crystal structures, not measured. They cover far more minerals, "
                       "but their peaks are cleaner than any real scan, so their scores run lower."),
}

# ============================================================================ data
try:
    X, META, EVAL = reference()
except LibraryMissing:
    st.markdown(ui.section("!", "The reference library is missing", first=True), unsafe_allow_html=True)
    st.markdown(
        "The app needs these files in its `data/` folder (or in the folder named by `XRD_DATA_DIR`):\n\n"
        "- `xrd_reference.npz`, `xrd_reference_meta.csv`\n"
        "- `evaluation_per_query.csv` and `xrd_config.json` (for the confidence notes)\n\n"
        "Build them from the RRUFF archives with\n\n"
        "```\npython build_reference.py --input DIF.zip XY_Processed.zip --out data\n```\n\n"
        "or copy them from the Kaggle notebook's output folder.")
    st.stop()
except ValueError as e:
    st.markdown(ui.section("!", "The reference library could not be used", first=True), unsafe_allow_html=True)
    st.write(str(e))
    st.stop()

NAMES = META.name.to_numpy(dtype=object)
KIND = META.kind.to_numpy(dtype=object)
SAMPLE = META["sample"].to_numpy(dtype=object)
REFINED = META.refined_from.to_numpy(dtype=object)


# ============================================================================ masthead
n_meas = int((KIND == "xy_experimental").sum())
ev_line = ""
if EVAL is not None and {"in_top5_exp", "in_top5_calc"} <= set(EVAL.columns):
    either = (EVAL.in_top5_exp.astype(bool) | EVAL.in_top5_calc.astype(bool)).mean()
    ev_line = f"Held-out test, {len(EVAL):,} scans: right mineral among the top five {either:.0%} of the time"
left, right = ui.masthead(len(META), META.name.nunique(), n_meas, META.name[KIND == "xy_experimental"].nunique(),
                          int(np.isin(KIND, xc.CALCULATED_KINDS).sum()), ev_line,
                          title="Identify a pattern", kicker="XRD Field Guide · the matching tool")
c1, c2 = st.columns([2.6, 1], gap="large")
c1.markdown(left, unsafe_allow_html=True)
c2.markdown(right, unsafe_allow_html=True)


# ============================================================================ 1 · specimen   |   2 · pattern
col_in, col_plot = st.columns([1, 1.75], gap="large")
query = exclude = x_cu = y_in = None
query_label = ""

with col_in:
    st.markdown(ui.section(1, "Specimen", first=True), unsafe_allow_html=True)
    source = st.segmented_control("Pattern source", ["Upload", "Paste", "Peak list", "RRUFF scan", "Simulated"],
                                  default="RRUFF scan", key="source") or "RRUFF scan"
    st.markdown(f'<div class="muted pick-hint">{SOURCE_HINTS[source]}</div>', unsafe_allow_html=True)
    raw = raw_peaks = None

    if source == "Upload":
        up = st.file_uploader("Pattern file", type=["xy", "txt", "csv", "dat", "asc"],
                              help="Plain text with two columns: 2θ (or d-spacing) and intensity. Commas, tabs, "
                                   "spaces or semicolons all work; header and comment lines are skipped. Max 5 MB.")
        st.markdown('<div class="muted">Two numeric columns: 2θ or d-spacing, then intensity. Instrument '
                    'files in binary formats (.raw, .brml, .xrdml) need exporting to text first.</div>',
                    unsafe_allow_html=True)
        if up is not None:
            raw, query_label = up.getvalue(), "your uploaded file"
    elif source == "Paste":
        txt = st.text_area("Two columns of numbers", height=170, placeholder="5.00, 12.3\n5.02, 12.9\n5.04, 13.4\n…")
        if txt.strip():
            raw, query_label = txt.encode("utf-8"), "your pasted data"
    elif source == "Peak list":
        up_peaks = st.file_uploader("Peak-list file", type=["txt", "csv", "dat"], key="peak_file",
                                    help="Plain text, one peak per line: position, then intensity (optional). "
                                         "Header and # comment lines are skipped.")
        txt = st.text_area("…or paste one peak per line: position, then intensity (optional)", height=170,
                           placeholder="3.035, 100\n2.285, 18\n2.095, 27\n1.913, 17\n…", key="peak_txt")
        b1, b2 = st.columns(2)
        b1.button("Try an example", help="Fills in calcite's strongest peaks.", on_click=lambda: st.session_state.update(peak_txt=PEAK_EXAMPLE),
                  width="stretch")
        b2.button("Clear", on_click=lambda: st.session_state.update(peak_txt=""), width="stretch",
                  disabled=not txt.strip())
        st.markdown('<div class="muted">For peak tables from a lab report, a data sheet or a textbook. Positions '
                    'can be d-spacings (usual in tables) or 2θ angles. A missing intensity counts as 100. Use the '
                    '10–20 strongest peaks if you have them.</div>', unsafe_allow_html=True)
        if txt.strip():
            raw_peaks, query_label = txt.encode("utf-8"), "your peak list"
        elif up_peaks is not None:
            raw_peaks, query_label = up_peaks.getvalue(), "your peak-list file"
    elif source == "Simulated":
        ex = st.radio("Simulated specimen", list(EXAMPLES), horizontal=False)
        fname, desc = EXAMPLES[ex]
        path = os.path.join(APP_DIR, "examples", fname)
        if os.path.exists(path):
            with open(path, "rb") as f:
                raw = f.read()
            query_label = f"the simulated {ex.lower()}"
            st.markdown(f'<div class="muted">{desc} It is built from calculated peak lists with added background '
                        'and counting noise, <em>not</em> a real measurement.</div>', unsafe_allow_html=True)
            st.download_button("Download this file", raw, fname, help="See the expected file format.")
        else:
            st.markdown(ui.note("The example files are missing from the app's examples/ folder.", "warn"),
                        unsafe_allow_html=True)
    else:  # RRUFF scan
        exp_rows = np.where(KIND == "xy_experimental")[0]
        ex_names = sorted(set(NAMES[exp_rows]))
        wanted = st.query_params.get("mineral", "Calcite")   # the Overview page links here with ?mineral=…
        start = wanted if wanted in ex_names else ("Calcite" if "Calcite" in ex_names else ex_names[0])
        mineral = st.selectbox("Mineral", ex_names, index=ex_names.index(start))
        rows_for = [int(i) for i in exp_rows if NAMES[i] == mineral]
        row = st.selectbox("RRUFF sample", rows_for, format_func=lambda i: META.rruff_id.iat[i])
        query = X[row].copy()
        exclude = (SAMPLE == SAMPLE[row]) | (REFINED == SAMPLE[row])
        query_label = f"RRUFF scan {META.rruff_id.iat[row]} ({mineral})"
        st.markdown('<div class="muted">A real RRUFF measurement. Its own sample is hidden from the search, so '
                    'the app has to recognise the mineral from <em>other</em> specimens, just as it would '
                    'with a new upload.</div>', unsafe_allow_html=True)

    if raw is not None or raw_peaks is not None:
        st.markdown(ui.sub("Measurement"), unsafe_allow_html=True)
        x_kind = st.radio("First column", ["2θ (degrees)", "d-spacing (Å)"], horizontal=True,
                          index=1 if raw_peaks is not None else 0, key=f"xkind_{source}")
        is_d = x_kind.startswith("d")
        if is_d:   # d-spacings are the same whatever the X-ray tube, so those settings don't apply
            wl, zero = xc.CU_KA, 0.0
            st.markdown('<div class="muted">d-spacings don\'t depend on the X-ray tube, so there is nothing else to '
                        'set. (If your numbers are angles between about 5 and 90, choose 2θ instead.)</div>',
                        unsafe_allow_html=True)
        else:
            wl_choice = st.selectbox("X-ray tube (wavelength)", list(xc.WAVELENGTHS) + ["Other…"],
                                     help="Your 2θ values are converted to the Cu Kα scale the library uses, "
                                          "through Bragg's law. A wrong wavelength shifts every peak. Most lab "
                                          "instruments use Cu Kα.")
            wl = (st.number_input("Wavelength (Å)", 0.1, 5.0, xc.CU_KA, 0.0001, format="%.4f")
                  if wl_choice == "Other…" else xc.WAVELENGTHS[wl_choice])
            zero = st.number_input("Zero-shift correction (° 2θ)", -2.0, 2.0, 0.0, 0.01,
                                   help="Added to every 2θ value. Leave at 0 unless you know your instrument's "
                                        "zero offset.")
        try:
            if raw_peaks is not None:
                pos, inten, info = xc.parse_peak_list(raw_peaks)
                query, _ = xc.query_from_peaks(pos, inten, "d" if is_d else "2theta", wl, zero)
                st.markdown(f'<div class="muted">Read {len(pos)} peaks. They are drawn as narrow peaks, the same '
                            "way as the library's calculated peak lists, so the calculated list is usually the "
                            'better guide here. In testing with the 15 strongest peaks of real scans, the right '
                            'mineral was in the top five 95% of the time.</div>', unsafe_allow_html=True)
            else:
                x_in, y_in, info = xc.parse_user_pattern(raw)
                query, x_cu = xc.query_vector(x_in, y_in, "d" if is_d else "2theta", wl, zero)
                alt = None if is_d else xc.wavelength_check(X, x_in, y_in, wl, zero_shift=zero)
                if alt:
                    tube, s_alt, s_now = alt
                    st.markdown(ui.note(
                        f"Your pattern matches the library much better as if it was measured with a "
                        f"<b>{ui.escape(tube)}</b> tube (best score {s_alt:.2f}, against {s_now:.2f} with the "
                        "current setting). Check which X-ray tube your instrument uses.", "warn", "Wavelength?"),
                        unsafe_allow_html=True)
            if info["skipped_lines"]:
                st.markdown(f'<div class="muted">Skipped {info["skipped_lines"]} line(s) that were not numbers '
                            '(headers, comments).</div>', unsafe_allow_html=True)
        except xc.PatternError as e:
            msg = ui.escape(str(e))
            if raw is not None and source in ("Upload", "Paste"):
                try:   # a short table of peaks given where a full scan is expected: say where it belongs
                    n_peaks = len(xc.parse_peak_list(raw)[0])
                except Exception:
                    n_peaks = None
                if n_peaks is not None and n_peaks < 50:
                    msg = (f"This has only {n_peaks} rows, so it looks like a <b>peak list</b> (the strongest peaks "
                           "only), not a full scan. Choose <b>Peak list</b> under Pattern source and upload or "
                           "paste it there.")
            st.markdown(ui.note(msg, "warn", "Cannot compare"), unsafe_allow_html=True)
            query = None
        except Exception:
            st.markdown(ui.note("This file could not be read as a diffraction pattern. Please use a plain-text "
                                "file with two numeric columns.", "warn", "Cannot compare"), unsafe_allow_html=True)
            query = None

    with st.expander("Search settings (optional)"):
        st.markdown('<div class="muted">The defaults work for most patterns.</div>', unsafe_allow_html=True)
        k = st.slider("Candidates per list (k)", 3, 15, 5,
                      help="How many minerals to list. The model is a k-nearest-neighbour search: it ranks "
                           "reference patterns by similarity and keeps the best one per mineral.")
        tol = st.select_slider("Allowed 2θ offset", options=[0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30], value=0.15,
                               format_func=lambda v: f"± {v:.2f}°",
                               help="Sample-height and zero errors shift every peak a little. The search also "
                                    "tries your pattern shifted by up to this much and keeps the best fit for each "
                                    "reference.")
        use_calc = st.checkbox("Include calculated references", value=True,
                               help="Patterns computed from crystal structures. They cover about three times as "
                                    "many minerals as the measured scans.")
shift_bins = int(round(tol / xc.STEP))

with col_plot:
    st.markdown(ui.section(2, "The pattern", aside=query_label, first=True), unsafe_allow_html=True)
    if query is None:
        st.markdown('<div class="empty">Choose a pattern source on the left to begin.</div>', unsafe_allow_html=True)
    else:
        peaks, _ = xc.find_pattern_peaks(query)
        view = "Processed"
        if x_cu is not None:
            view = st.segmented_control("View", ["Processed", "As uploaded"], default="Processed",
                                        label_visibility="collapsed", key="view") or "Processed"
        if x_cu is not None:
            readout_d, checks = xc.assess_pattern(x_cu, y_in, query)
            lo, hi = readout_d["range"]
        else:
            nz = np.nonzero(query)[0]
            lo, hi = (float(xc.GRID[nz[0]]), float(xc.GRID[nz[-1]])) if len(nz) else (np.nan, np.nan)
            readout_d, checks = {"range": (lo, hi), "peaks": len(peaks)}, []
        fig = ui.pattern_figure(query, peaks, raw=(x_cu, y_in) if view == "As uploaded" else None, coverage=(lo, hi))
        st.plotly_chart(fig, theme=None, width="stretch", config={"displaylogo": False})
        items = [("range", f"{lo:.1f}–{hi:.1f}°"), ("peaks found", f"{readout_d['peaks']}")]
        if x_cu is not None:
            snr = readout_d["snr"]
            items[1:1] = [("points", f"{readout_d['points']:,}"), ("step", f"{readout_d['step']:.3f}°")]
            items.append(("signal / noise", "high" if snr >= 60 else "moderate" if snr >= 15 else "low"))
        st.markdown(ui.readout(items), unsafe_allow_html=True)
        st.markdown(ui.plate("Plate 1", "Processed pattern on the library's Cu Kα scale: background and noise floor "
                                        "removed, square-root intensity, scaled to unit length. Ticks mark detected "
                                        "peaks; hover for d-spacings. Shaded bands were not measured."
                             if view == "Processed" else
                             "Your data as uploaded, after converting 2θ to the Cu Kα scale."), unsafe_allow_html=True)
        for level, msg in checks:
            st.markdown(ui.note(ui.escape(msg), level), unsafe_allow_html=True)
        if x_cu is not None and not checks:
            st.markdown(ui.note("Range, step size, noise and peak count are all fine for comparison.", "ok"),
                            unsafe_allow_html=True)

if query is None:
    st.stop()


# ============================================================================ 3 · candidates
def run_search(key):
    spec = LISTS[key]
    return xc.search(X, NAMES, query, ref_mask=np.isin(KIND, spec["kinds"]), k=k, shift_bins=shift_bins,
                     exclude=exclude)


def confidence_sentence(sim, tag):
    cal = xc.calibration(EVAL, sim, tag)
    if not cal:
        return ""
    return (f"In held-out testing, a first place scoring near <b>{sim:.2f}</b> in this list was the right mineral "
            f"in <b>{cal['top1']:.0%}</b> of {cal['n']} test scans. The right mineral was somewhere in the top five "
            f"in {cal['top5']:.0%} of them.")


active = ["exp"] + (["calc"] if use_calc else [])
results = {key: run_search(key) for key in active}
st.session_state["_top"] = {key: [NAMES[i] for i, _, _ in hits] for key, hits in results.items()}

st.markdown(ui.section(3, "Candidate minerals", aside="ranked by cosine similarity · 1.000 = same shape"),
            unsafe_allow_html=True)

def summary_note():
    """One plain sentence on what the two lists say, before the detail."""
    tops = {key: results[key][0] for key in active if results[key]}
    if not tops:
        return None
    name = {key: NAMES[h[0]] for key, h in tops.items()}
    score = {key: h[1] for key, h in tops.items()}
    if len(tops) == 2 and name["exp"] == name["calc"]:
        return ui.note(f"<b>{ui.escape(name['exp'])}</b> is first in both lists (scores {score['exp']:.3f} measured, "
                       f"{score['calc']:.3f} calculated). When both agree, that is the candidate to check first.",
                       "ok", "Top candidate")
    if len(tops) == 2:
        return ui.note(f"The lists disagree: <b>{ui.escape(name['exp'])}</b> is first among measured scans "
                       f"({score['exp']:.3f}) and <b>{ui.escape(name['calc'])}</b> among calculated patterns "
                       f"({score['calc']:.3f}). Check both in the Compare plot below.", "note", "Top candidates")
    key = next(iter(tops))
    return ui.note(f"<b>{ui.escape(name[key])}</b> is first (score {score[key]:.3f}).", "note", "Top candidate")


summary = summary_note()
if summary:
    st.markdown(summary, unsafe_allow_html=True)
st.markdown('<p class="lede">Each list shows the closest reference minerals, best first. A high score means the '
            'peaks fall in the same places with similar relative heights. Read the top few as a shortlist to '
            'check, not as an answer: related minerals often score almost the same.</p>', unsafe_allow_html=True)

cols = st.columns(len(active), gap="large")
table_rows = []
for col, key in zip(cols, active):
    spec, hits = LISTS[key], results[key]
    with col:
        st.markdown(ui.sub(f"{spec['title']} · {int(np.isin(KIND, spec['kinds']).sum()):,} patterns"),
                    unsafe_allow_html=True)
        st.markdown(f'<div class="muted">{ui.escape(spec["blurb"])}</div>', unsafe_allow_html=True)
        if not hits:
            st.markdown(ui.note("No reference patterns of this type to compare.", "warn"), unsafe_allow_html=True)
            continue
        top_sim = hits[0][1]
        sentence = confidence_sentence(top_sim, spec["tag"])
        if sentence:
            st.markdown(f'<div class="verdict">{sentence}</div>', unsafe_allow_html=True)
        if len(hits) > 1 and hits[0][1] - hits[1][1] < 0.005:
            st.markdown(ui.note("The first two are nearly tied. They are often related minerals that XRD alone "
                                "cannot always separate.", "note", "Close call"), unsafe_allow_html=True)
        if key == "exp" and top_sim < 0.85:
            st.markdown(ui.note("No measured scan is very similar. RRUFF may not have measured this mineral (check "
                                "the calculated list), the sample may be a mixture, or the wavelength or 2θ "
                                "settings may be wrong.", "warn"), unsafe_allow_html=True)
        rows = []
        for rank, (i, sim, sb) in enumerate(hits, 1):
            rid = META.rruff_id.iat[i]
            cs = META.crystal_system.iat[i]
            hazard = xc.hazard_note(NAMES[i], META.chemistry.iat[i])
            rows.append({"rank": rank, "name": NAMES[i], "formula": pretty_formula(META.chemistry.iat[i]),
                         "system": "" if cs == "unknown" else cs,
                         "kind": "" if key == "exp" else xc.KIND_LABELS.get(KIND[i], KIND[i]),
                         "rid": rid, "link": rruff_link(rid), "sim": sim, "hazard": hazard})
            table_rows.append({"List": spec["title"], "Rank": rank, "Mineral": NAMES[i], "Similarity": round(sim, 4),
                               "Reference type": xc.KIND_LABELS.get(KIND[i], KIND[i]), "RRUFF ID": rid,
                               "Chemistry": pretty_formula(META.chemistry.iat[i]), "Crystal system": cs,
                               "2θ offset used (°)": round(-sb * xc.STEP, 2), "Handling note": hazard or ""})
        st.markdown(ui.index_table(rows), unsafe_allow_html=True)

if table_rows:
    st.download_button("Download these candidates (CSV)", xc.to_csv_bytes(pd.DataFrame(table_rows)),
                       "xrd_candidates.csv", "text/csv")


# ============================================================================ 4 · compare
st.markdown(ui.section(4, "Compare", aside="your pattern above the line, the reference below"),
            unsafe_allow_html=True)
choices = [(key, h) for key in active for h in results[key]]
# Best two-reference fit over the same allowed 2θ offsets as the search
fit = xc.two_phase_fit_shifted(X, NAMES, query, mask=None if exclude is None else ~exclude, shift_bins=shift_bins)
fit_shift = fit["shift"] if fit else 0
pair_choice = ("pair", None) if fit and fit["gain"] >= 0.005 else None
options = choices + ([pair_choice] if pair_choice else [])


def fmt(opt):
    key, h = opt
    if key == "pair":
        return f"Two-mineral fit · {NAMES[fit['i']]} + {NAMES[fit['j']]} ({fit['pair']:.3f})"
    return f"{'Measured' if key == 'exp' else 'Calculated'} · {NAMES[h[0]]} ({h[1]:.3f})"


c_sel, c_note = st.columns([1.4, 1], gap="large")
with c_sel:
    pick = st.selectbox("Reference to compare", options, format_func=fmt)
key, h = pick
if key == "pair":
    ref = fit["a"] * X[fit["i"]] + fit["b"] * X[fit["j"]]
    ref = ref / np.linalg.norm(ref)
    sb, ref_label = fit_shift, f"{NAMES[fit['i']]} + {NAMES[fit['j']]} (fitted)"
else:
    i, sim, sb = h
    ref = X[i]
    ref_label = f"{NAMES[i]} · {xc.KIND_LABELS.get(KIND[i], KIND[i]).lower()} · {META.rruff_id.iat[i]}"
q_shown = np.roll(query, sb)
missing = xc.unexplained_peaks(query, ref, sb)
st.plotly_chart(ui.mirror_figure(q_shown, ref, ref_label, missing), theme=None, width="stretch",
                config={"displaylogo": False})
cap = "Peaks that line up above and below the line support the match."
if sb:
    cap += f" Your pattern is drawn shifted {-sb * xc.STEP:+.2f}° to its best alignment with this reference."
st.markdown(ui.plate("Plate 2", cap), unsafe_allow_html=True)
with c_note:
    if missing:
        shown = ", ".join(f"{p:.1f}°" for p, _ in missing[:6])
        st.markdown(ui.note(f"{len(missing)} strong peak(s) in your pattern have no counterpart in this reference "
                            f"(▼ on the plot): {ui.escape(shown)}. The sample may contain a second mineral, or "
                            "this candidate may be wrong.", "warn", "Unexplained peaks"), unsafe_allow_html=True)
    else:
        st.markdown(ui.note("Every strong peak in your pattern has a counterpart in this reference.", "ok"),
                    unsafe_allow_html=True)

st.markdown(ui.sub("Two-mineral check"), unsafe_allow_html=True)
if fit and fit["gain"] >= 0.005:
    share = fit["share_j"]
    txt = (f"The best fit using <em>two</em> references is <b>{ui.escape(NAMES[fit['i']])}</b> + "
           f"<b>{ui.escape(NAMES[fit['j']])}</b>, with the second making up about {share:.0%} of the fitted "
           f"pattern. Similarity rises from {fit['single']:.3f} for the best single reference to {fit['pair']:.3f} "
           f"(+{fit['gain']:.3f}).")
    if EVAL is not None and "pair_gain" in EVAL:
        pct = float((EVAL.pair_gain < fit["gain"]).mean())
        txt += (f" But adding a second reference improves almost any fit: in single-mineral test scans, "
                f"{1 - pct:.0%} improved at least this much. ")
        txt += ("An improvement this large is unusual, so a mixture is worth considering."
                if pct >= 0.9 else "So this is a lead to check, not evidence of a mixture.")
    st.markdown(f'<p class="lede">{txt}</p>', unsafe_allow_html=True)
    st.markdown('<div class="muted">Pick “Two-mineral fit” in the menu above to see it plotted. The share is of the '
                'processed pattern, not a weight percentage.</div>', unsafe_allow_html=True)
else:
    st.markdown('<p class="lede">No combination of two references fits noticeably better than the best single '
                'reference, so there is no sign here of a second mineral.</p>', unsafe_allow_html=True)


# ============================================================================ 5 · how this works
st.markdown(ui.section(5, "How this works"), unsafe_allow_html=True)
m1, m2 = st.columns([1.5, 1], gap="large")
with m1:
    st.markdown("""
<ol class="method">
<li><b>Same scale.</b> Instruments use different X-ray wavelengths, so the same mineral gives peaks at different
2θ angles. Bragg's law (λ = 2d sin θ) converts every pattern to the angles Cu Kα radiation would give.
d-spacings are converted directly.</li>
<li><b>Same grid.</b> Patterns are measured with different step sizes and ranges. Each one is resampled onto 5–90°
in 0.05° steps. Unmeasured parts stay empty, so they neither help nor hurt a match.</li>
<li><b>Background and noise removed.</b> The background is traced from below the pattern, so it follows even a
steep slope without cutting into peaks, and is subtracted. Then the typical noise level is subtracted. Without the
noise step, noisy scans resemble each other more than they resemble the right mineral. Adding it raised top-1
accuracy from 70% to 82%.</li>
<li><b>Fair intensities.</b> Intensities are square-rooted so that small peaks still count, and every pattern is
scaled to the same length. Counting time and detector units therefore don't matter, only the shape.</li>
<li><b>k-nearest neighbours.</b> The cosine similarity between your pattern and every reference is computed
(1.000 = identical shape). The best reference of each mineral is kept, and the top <i>k</i> minerals are listed.
Small 2θ offsets are tolerated by also trying slightly shifted copies.</li>
</ol>""", unsafe_allow_html=True)
with m2:
    facts = [("Reference patterns", f"{len(META):,}"), ("Minerals", f"{META.name.nunique():,}"),
             ("Measured scans", f"{n_meas:,}")]
    if EVAL is not None:
        facts += [("Held-out test scans", f"{len(EVAL):,}"), ("Top-1 (one list)", f"{EVAL.correct.mean():.1%}"),
                  ("Top-5 (one list)", f"{EVAL.in_top5.mean():.1%}")]
    st.markdown('<table class="facts">' + "".join(f'<tr><td>{a}</td><td class="v">{b}</td></tr>' for a, b in facts)
                + "</table>", unsafe_allow_html=True)
    st.markdown("""<div class="credit"><b>Limits.</b> A mixture is compared as if it were one mineral (see the
two-mineral check). Minerals missing from RRUFF cannot be found. Preferred orientation, very broad peaks and a wrong
wavelength all lower scores. The test used clean library scans, so real uploads will usually score lower.<br><br>
<b>Data.</b> RRUFF Project powder diffraction files: <i>DIF</i> peak lists (calculated from crystal structures) and
<i>XY_Processed</i> profiles (mostly measured scans; some are calculated, as their headers state). Lafuente B, Downs
R T, Yang H, Stone N (2015) <i>The power of databases: the RRUFF project.</i> In: Highlights in Mineralogical
Crystallography, T Armbruster &amp; R M Danisi, eds. De Gruyter, pp 1–30.</div>""", unsafe_allow_html=True)
