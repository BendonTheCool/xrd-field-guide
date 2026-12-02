"""Core logic for the XRD mineral matcher: RRUFF parsers, preprocessing, the reference library and k-NN search.

The same preprocessing is used by the Kaggle notebook, so a library built there (xrd_reference.npz +
xrd_reference_meta.csv) and one built with build_reference.py are interchangeable.
"""
from __future__ import annotations

import collections
import glob
import io
import json
import os
import re
import zipfile

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, minimum_filter1d, uniform_filter1d

CU_KA = 1.541838                      # weighted Cu Kα wavelength (Å) used by RRUFF / XPOW
MO_KA = 0.71073
WAVELENGTHS = {                       # common anode wavelengths (weighted Kα, Å)
    "Cu Kα (1.5418 Å)": CU_KA,
    "Co Kα (1.7903 Å)": 1.790260,
    "Fe Kα (1.9373 Å)": 1.937355,
    "Cr Kα (2.2910 Å)": 2.291000,
    "Mo Kα (0.7107 Å)": MO_KA,
    "Ag Kα (0.5609 Å)": 0.560884,
}
TT_MIN, TT_MAX, STEP = 5.0, 90.0, 0.05
GRID = np.round(np.arange(TT_MIN, TT_MAX + STEP / 2, STEP), 4)
BASELINE_WINDOW_DEG, SMOOTH_SIGMA_BINS, DIF_FWHM_DEG = 2.0, 1.0, 0.15
NOISE_FLOOR_SIGMAS = 3.0              # subtract this many noise σ after baseline removal (tuned: 2–5 all similar)
BASELINE_METHOD = "opening"           # morphological opening; must match the library (checked in load_reference)
MAX_FILE_BYTES = 20_000_000

CALCULATED_KINDS = ("dif_calculated", "xy_calculated")
KIND_LABELS = {
    "xy_experimental": "Measured scan",
    "xy_calculated": "Calculated profile",
    "dif_calculated": "Calculated peak list",
    "xy_mixture": "Measured scan (mixture)",
    "xy_other": "Other (single crystal, etc.)",
}


# ----------------------------------------------------------------------------- RRUFF file parsers
FNAME = re.compile(r"^(?P<name>.+?)__(?P<rid>[RX]\d{6})(?:-(?P<suffix>\d+))?__(?P<kind>.+)__[0-9a-f]+\.(?:txt|rtf)$", re.I)
X_WL = re.compile(r"X-RAY WAVELENGTHS?:\s*([\d.]+)(?:\s+([\d.]+))?", re.I)
DIF_ROW = re.compile(r"^\s*(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\s*$")
DIF_ROW2 = re.compile(r"^\s*(\d+\.\d+)\s*/\s*(\d+\.\d+)\s+(\d+\.\d+)\s*/\s*(\d+\.\d+)\s+(\d+\.\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\s*$")
REFINED = re.compile(r"refined from (?:the )?(?:powder pattern|single crystal data) (?:of|for)\s+([RX]\d{6})", re.I)
IMPURE = re.compile(r"mix|\bwith\b|includes|contamina|\bminor\b|\btrace\b|sharp peak|another phase|"
                    r"amorphous|consistent with|also present|percent|%", re.I)


def parse_filename(fname: str) -> dict | None:
    """RRUFF file name -> mineral name, RRUFF ID, suffix and file type (None if not an RRUFF powder file)."""
    m = FNAME.match(os.path.basename(fname))
    if not m:
        return None
    kind = m["kind"].lower()
    ftype = ("dif" if "dif_file" in kind else "xy_raw" if "xy_raw" in kind
             else "xy_processed" if "xy_processed" in kind else None)
    if ftype is None:
        return None
    return {"name": m["name"].strip(), "rruff_id": m["rid"].upper(), "suffix": m["suffix"] or "",
            "ftype": ftype, "file": os.path.basename(fname)}


def rtf_to_text(rtf: str) -> str:
    """Minimal RTF -> plain text, enough for RRUFF's DIF .rtf files (one \\par per line)."""
    t = rtf.replace("\x00", "").replace("\r", "").replace("\n", "")
    t = re.sub(r"\{\\\*[^{}]*\}", "", t)
    t = re.sub(r"\{\\fonttbl(?:[^{}]|\{[^{}]*\})*\}", "", t)
    t = re.sub(r"\\par\b ?", "\n", t)
    t = re.sub(r"\\'[0-9a-fA-F]{2}", "", t)
    t = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", t)
    return t.replace("{", "").replace("}", "")


def parse_dif(text: str) -> dict:
    """DIF peak list -> dict. A Kα1/Kα2 doublet row becomes one peak at the Kα1 position, intensity I1 + I2."""
    m = X_WL.search(text)
    wl = float(m[1]) if m else None
    peaks, fmt, seen = [], None, set()
    for line in text.splitlines():
        key = line.strip()
        if key in seen:
            continue
        a, b = DIF_ROW.match(line), DIF_ROW2.match(line)
        if a:
            peaks.append((float(a[1]), float(a[2]))); fmt = fmt or "single"
        elif b:
            peaks.append((float(b[1]), float(b[3]) + float(b[4]))); fmt = "doublet"
        else:
            continue
        seen.add(key)
    r = REFINED.search(text)
    return {"peaks": peaks, "wavelength": wl or CU_KA, "wavelength_stated": wl, "dif_format": fmt,
            "refined_from": r[1].upper() if r else ""}


def parse_xy(text: str):
    """RRUFF XY profile -> (header dict, sorted unique x, clipped y)."""
    meta, xs, ys = {}, [], []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("##"):
            k, _, v = s[2:].partition("=")
            if k.strip().upper() != "END":
                meta[k.strip().upper()] = v.strip()
            continue
        p = re.split(r"[,;\s]+", s)
        if len(p) < 2:
            continue
        try:
            x, y = float(p[0]), float(p[1])
        except ValueError:
            continue
        if np.isfinite(x) and np.isfinite(y):
            xs.append(x); ys.append(y)
    x, y = np.asarray(xs), np.asarray(ys)
    order = np.argsort(x, kind="stable"); x, y = x[order], y[order]
    x, first = np.unique(x, return_index=True)
    return meta, x, np.clip(y[first], 0, None)


def classify_xy(meta: dict) -> str:
    d = meta.get("DIFFRACTION SAMPLE DESCRIPTION", "").strip()
    low = d.lower()
    if "mo radiation" in low:
        return "mo"
    if "calculat" in low or "computed" in low:
        return "calculated"
    if IMPURE.search(d):
        return "mixture"
    if not low.startswith("powder"):
        return "other"
    return "experimental"


def decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def iter_rruff_files(paths):
    """Yield (basename, bytes) for every RRUFF powder file in the given zips / folders / files."""
    seen = set()
    files = []
    for p in paths:
        files += sorted(glob.glob(os.path.join(p, "**", "*"), recursive=True)) if os.path.isdir(p) else [p]
    for p in files:
        if not os.path.isfile(p):
            continue
        low = p.lower()
        if low.endswith((".txt", ".rtf")):
            b = os.path.basename(p)
            if b in seen or not parse_filename(b) or os.path.getsize(p) > MAX_FILE_BYTES:
                continue
            seen.add(b)
            with open(p, "rb") as f:
                yield b, f.read()
        elif low.endswith(".zip"):
            with zipfile.ZipFile(p) as zf:
                for info in zf.infolist():
                    b = os.path.basename(info.filename)
                    if info.is_dir() or b in seen or not parse_filename(b) or info.file_size > MAX_FILE_BYTES:
                        continue
                    seen.add(b)
                    yield b, zf.read(info)


def load_records(paths):
    records, skipped = [], collections.Counter()
    for fname, raw in iter_rruff_files(paths):
        info = parse_filename(fname)
        text = decode(raw)
        if fname.lower().endswith(".rtf"):
            text = rtf_to_text(text)
        if info["ftype"] == "dif":
            d = parse_dif(text)
            if not d["peaks"]:
                skipped["DIF without intensities"] += 1
                continue
            records.append({**info, **d, "category": "dif", "meta": {}, "x": np.array([]), "y": np.array([])})
        else:
            meta, x, y = parse_xy(text)
            if len(x) < 50:
                skipped["XY with < 50 points"] += 1
                continue
            cat = classify_xy(meta)
            records.append({**info, "meta": meta, "x": x, "y": y, "category": cat, "peaks": [],
                            "wavelength": MO_KA if cat == "mo" else CU_KA, "wavelength_stated": None,
                            "dif_format": None, "refined_from": ""})
    return records, skipped


# ----------------------------------------------------------------------------- preprocessing
def to_cu_2theta(tt, wl):
    """Convert 2θ measured at wavelength wl to the Cu Kα equivalent via Bragg's law (same d-spacing)."""
    tt = np.asarray(tt, float)
    if wl is None or abs(wl - CU_KA) < 1e-4:
        return tt
    s = CU_KA / wl * np.sin(np.radians(tt / 2))
    out = np.full_like(tt, np.nan)
    ok = (s > 0) & (s < 1)
    out[ok] = 2 * np.degrees(np.arcsin(s[ok]))
    return out


def d_to_cu_2theta(d):
    d = np.asarray(d, float)
    s = CU_KA / (2 * d)
    out = np.full_like(d, np.nan)
    ok = (d > 0) & (s < 1)
    out[ok] = 2 * np.degrees(np.arcsin(s[ok]))
    return out


def finish(v, smooth_bins=SMOOTH_SIGMA_BINS):
    v = np.clip(v, 0, None)
    if smooth_bins:
        v = gaussian_filter1d(v, smooth_bins)
    v = np.sqrt(v)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


def pattern_from_xy(x, y, wl=None, x_is_cu=False):
    """Experimental profile -> unit vector on GRID (Cu Kα 2θ), baseline removed, sqrt-scaled."""
    x = np.asarray(x, float) if x_is_cu else to_cu_2theta(x, wl)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y); x, y = x[ok], y[ok]
    x, idx = np.unique(x, return_index=True); y = y[idx]
    if len(x) < 20:
        return None
    v = np.interp(GRID, x, y, left=np.nan, right=np.nan)
    inside = np.isfinite(v)
    if inside.sum() < 50:
        return None
    vi = v[inside]
    win = max(3, int(round(BASELINE_WINDOW_DEG / STEP)))
    # Background by morphological opening (rolling min, then rolling max), lightly smoothed and kept below the
    # data. Unlike a plain rolling minimum it follows steep sloping backgrounds (e.g. at low angles) exactly,
    # while still not climbing into peaks narrower than the window.
    opened = maximum_filter1d(minimum_filter1d(vi, win), win)
    vi = vi - np.minimum(uniform_filter1d(opened, win), vi)
    # Remove the noise floor before the sqrt. Otherwise sqrt inflates noise into a raised "floor" over the
    # whole range, which matches other noisy scans better than the clean peaks of calculated patterns.
    sigma = 1.4826 * np.median(np.abs(np.diff(vi))) / np.sqrt(2)     # robust point-to-point noise estimate
    vi = vi - NOISE_FLOOR_SIGMAS * sigma
    out = np.zeros_like(GRID); out[inside] = vi
    return finish(out)


def pattern_from_peaks(peaks, wl=None, fwhm=DIF_FWHM_DEG):
    """Stick pattern (2θ, I) -> continuous unit vector on GRID with Gaussian peaks."""
    if not len(peaks):
        return None
    tt, I = np.array(peaks, float).T
    tt = to_cu_2theta(tt, wl); ok = np.isfinite(tt); tt, I = tt[ok], I[ok]
    if not len(tt):
        return None
    sig = fwhm / 2.3548
    v = (I[:, None] * np.exp(-0.5 * ((GRID[None, :] - tt[:, None]) / sig) ** 2)).sum(0)
    return finish(v, smooth_bins=0)


# ----------------------------------------------------------------------------- reference library
KIND = {"dif": "dif_calculated", "experimental": "xy_experimental", "calculated": "xy_calculated",
        "mixture": "xy_mixture", "other": "xy_other", "mo": "xy_mo"}


def build_library(records, reference_xy_categories=("experimental", "calculated"), exclude_mo=True):
    """records -> (X, meta). X rows are unit vectors on GRID; meta has one row per pattern."""
    mo_samples = {r["rruff_id"] for r in records
                  if r["category"] == "mo" or (r["ftype"] == "dif" and r["wavelength_stated"]
                                               and abs(r["wavelength_stated"] - MO_KA) < 0.01)}
    cs_of, chem_of = {}, {}
    for r in records:
        m = re.search(r"crystal system:\s*([A-Za-z\-]+)", r["meta"].get("CELL PARAMETERS", ""))
        if m:
            cs_of.setdefault(r["rruff_id"], m[1].lower())
        if r["meta"].get("IDEAL CHEMISTRY"):
            chem_of.setdefault(r["rruff_id"], r["meta"]["IDEAL CHEMISTRY"])
    rows, vecs = [], []
    for ri, r in enumerate(records):
        if exclude_mo and r["rruff_id"] in mo_samples:
            continue
        if r["ftype"] != "dif" and r["category"] not in reference_xy_categories:
            continue
        v = (pattern_from_peaks(r["peaks"], r["wavelength"]) if r["ftype"] == "dif"
             else pattern_from_xy(r["x"], r["y"], r["wavelength"]))
        if v is None or not np.any(v):
            continue
        vecs.append(v.astype(np.float32))
        x = r["x"]
        rows.append({"rec_i": ri, "name": r["name"], "rruff_id": r["rruff_id"],
                     "key": r["rruff_id"] + (f"-{r['suffix']}" if r["suffix"] else ""), "kind": KIND[r["category"]],
                     "file": r["file"], "wavelength": r["wavelength"],
                     "tt_min": float(x.min()) if len(x) else np.nan, "tt_max": float(x.max()) if len(x) else np.nan,
                     "n_points": len(x), "n_peaks": len(r["peaks"]), "refined_from": r["refined_from"],
                     "crystal_system": cs_of.get(r["rruff_id"], "unknown"), "chemistry": chem_of.get(r["rruff_id"], ""),
                     "description": r["meta"].get("DIFFRACTION SAMPLE DESCRIPTION", "")})
    X = np.vstack(vecs)
    meta = pd.DataFrame(rows)
    meta["sample"] = meta.rruff_id
    for col, fill in (("crystal_system", "unknown"), ("chemistry", "")):
        known = meta[meta[col] != fill].groupby("name")[col].agg(lambda s: s.mode()[0])
        meta.loc[meta[col] == fill, col] = meta.name.map(known).fillna(fill)
    return X, meta


# ----------------------------------------------------------------------------- user uploads
class PatternError(ValueError):
    """Raised with a message that is safe to show to the user."""


COMMENT = re.compile(r"^\s*(#|;|!|//|%|\*)")
NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
ROW = re.compile(rf"^\s*({NUM})\s*[,;\t ]\s*({NUM})(?:\s*[,;\t ]\s*.*)?$")


def parse_user_pattern(raw: bytes, max_rows: int = 200_000):
    """Uploaded/pasted bytes -> (x, y, header). Accepts two-or-more column text (comma, tab, space or
    semicolon separated), with comment/header lines anywhere, including RRUFF '##KEY=value' files.
    Never executes or unpickles anything; anything that is not plain numeric text is rejected."""
    if not raw:
        raise PatternError("The file is empty.")
    if len(raw) > MAX_FILE_BYTES:
        raise PatternError("The file is larger than 20 MB.")
    if b"\x00" in raw[:4096]:
        raise PatternError("This looks like a binary file. Please upload a plain-text two-column file (2θ, intensity).")
    text = decode(raw)
    header, xs, ys, skipped = {}, [], [], 0
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("##"):
            k, _, v = s[2:].partition("=")
            if k.strip():
                header[k.strip().upper()[:60]] = v.strip()[:300]
            continue
        if COMMENT.match(s):
            continue
        m = ROW.match(s.replace("\u2212", "-"))
        if not m:
            skipped += 1
            continue
        xs.append(float(m[1])); ys.append(float(m[2]))
        if len(xs) > max_rows:
            raise PatternError(f"More than {max_rows:,} data rows – please downsample the pattern.")
    x, y = np.asarray(xs), np.asarray(ys)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 50:
        raise PatternError(f"Found only {len(x)} numeric (x, y) rows; at least 50 are needed. "
                           "Expected two columns: 2θ (or d-spacing) and intensity.")
    order = np.argsort(x, kind="stable")
    x, y = x[order], y[order]
    x, first = np.unique(x, return_index=True)
    y = y[first]
    return x, y, {"header": header, "skipped_lines": skipped}


def query_vector(x, y, x_kind="2theta", wavelength=CU_KA, zero_shift=0.0):
    """User pattern -> (unit vector on GRID, x converted to Cu 2θ). x_kind: '2theta' or 'd'."""
    if x_kind == "d":
        if np.nanmax(x) > 100 or np.nanmin(x) <= 0:
            raise PatternError("d-spacings must be positive values in Å (typically 1–30 Å).")
        x_cu = d_to_cu_2theta(x)
    else:
        if np.nanmin(x) < 0 or np.nanmax(x) > 180:
            raise PatternError("2θ values must be between 0 and 180°.")
        x_cu = to_cu_2theta(x + zero_shift, wavelength)
    ok = np.isfinite(x_cu)
    q = pattern_from_xy(x_cu[ok], y[ok], x_is_cu=True)
    if q is None or not np.any(q):
        raise PatternError("After converting to Cu Kα, too little of the pattern lies within 5–90° 2θ to compare.")
    return q.astype(np.float32), x_cu


def search(X, names, q, ref_mask=None, k=5, shift_bins=0, exclude=None):
    """Cosine k-NN over reference rows. Returns a list of (row_index, similarity, best_shift_bins), best row
    per mineral, for the top k minerals. shift_bins > 0 also tries shifting the query by ±shift_bins grid steps
    (tolerates a small zero-offset error) and keeps the best similarity for each reference."""
    sims = np.full(len(X), -np.inf, dtype=np.float32)
    best_shift = np.zeros(len(X), dtype=int)
    for s in range(-shift_bins, shift_bins + 1):
        qs = np.roll(q, s)
        if s > 0:
            qs[:s] = 0
        elif s < 0:
            qs[s:] = 0
        n = np.linalg.norm(qs)
        if n == 0:
            continue
        cur = X @ (qs / n)
        better = cur > sims
        sims[better], best_shift[better] = cur[better], s
    if ref_mask is not None:
        sims[~ref_mask] = -np.inf
    if exclude is not None:
        sims[exclude] = -np.inf
    out, seen = [], set()
    for i in np.argsort(-sims):
        if not np.isfinite(sims[i]):
            break
        if names[i] in seen:
            continue
        seen.add(names[i])
        out.append((int(i), float(sims[i]), int(best_shift[i])))
        if len(out) == k:
            break
    return out


def load_reference(data_dir):
    """Load the library written by the notebook or build_reference.py."""
    npz = np.load(os.path.join(data_dir, "xrd_reference.npz"), allow_pickle=False)
    X, grid = npz["X"].astype(np.float32), npz["grid"]
    if len(grid) != len(GRID) or not np.allclose(grid, GRID):
        raise ValueError("The reference grid does not match this app's grid (5–90°, 0.05° steps).")
    cfg_path = os.path.join(data_dir, "xrd_config.json")
    if os.path.exists(cfg_path):
        with open(cfg_path) as f:
            cfg = json.load(f)
        if (cfg.get("noise_floor_sigmas") != NOISE_FLOOR_SIGMAS
                or cfg.get("baseline_method", "rolling_min") != BASELINE_METHOD):
            raise ValueError("this library was built with different preprocessing (noise floor or baseline method). "
                             "Rebuild it with build_reference.py or the current notebook.")
    meta = pd.read_csv(os.path.join(data_dir, "xrd_reference_meta.csv"), keep_default_na=False)
    if len(meta) != len(X):
        raise ValueError("xrd_reference_meta.csv and xrd_reference.npz have different numbers of rows.")
    ev_path = os.path.join(data_dir, "evaluation_per_query.csv")
    ev = pd.read_csv(ev_path) if os.path.exists(ev_path) else None
    return X, meta, ev


def calibration(ev: pd.DataFrame | None, sim: float, tag: str = "", window: float = 0.01):
    """How often, in leave-one-sample-out testing, a top-1 answer with a similar score was right.
    tag: '' = whole library, '_exp' = experimental-only list, '_calc' = calculated-only list. Only test queries
    whose true mineral was present in that list are counted."""
    s_col, c_col, t5_col, av_col = f"sim1{tag}", f"correct{tag}", f"in_top5{tag}", f"truth_available{tag}"
    if ev is None or s_col not in ev or c_col not in ev or not len(ev):
        return None
    ev = ev[ev[av_col].astype(bool)] if av_col in ev else ev
    w = window
    while True:
        sel = ev[(ev[s_col] >= sim - w) & (ev[s_col] <= sim + w)]
        if len(sel) >= 30 or w > 0.2:
            break
        w *= 1.5
    if len(sel) < 10:
        return None
    return {"n": int(len(sel)), "top1": float(sel[c_col].astype(bool).mean()),
            "top5": float(sel[t5_col].astype(bool).mean()) if t5_col in sel else None, "window": w}


# ----------------------------------------------------------------------------- reliability checks
def find_pattern_peaks(v, rel_prominence=0.08):
    """Peak positions (2θ on GRID) and heights of a processed pattern."""
    from scipy.signal import find_peaks
    v = np.asarray(v, float)
    if not np.any(v):
        return np.array([]), np.array([])
    idx, _ = find_peaks(v, prominence=rel_prominence * v.max(), distance=max(1, int(round(0.15 / STEP))))
    return GRID[idx], v[idx]


def assess_pattern(x_cu, y, q):
    """Plain-language checks on how reliably an uploaded pattern can be compared.
    Returns (readout dict, list of (level, message)), level in {'warn', 'note'}."""
    x_cu = np.asarray(x_cu, float); y = np.asarray(y, float)
    ok = np.isfinite(x_cu)
    x_cu, y = x_cu[ok], y[ok]
    inside = (x_cu >= TT_MIN) & (x_cu <= TT_MAX)
    lo, hi = (float(x_cu[inside].min()), float(x_cu[inside].max())) if inside.any() else (np.nan, np.nan)
    step = float(np.median(np.diff(x_cu))) if len(x_cu) > 1 else np.nan
    # noise: robust point-to-point scatter relative to the tallest feature above the lowest 5 %
    yi = y[inside] if inside.any() else y
    sigma = 1.4826 * np.median(np.abs(np.diff(yi))) / np.sqrt(2) if len(yi) > 2 else np.nan
    span = np.percentile(yi, 99.5) - np.percentile(yi, 5) if len(yi) else np.nan
    snr = float(span / sigma) if sigma and np.isfinite(sigma) and sigma > 0 else np.inf
    peaks, _ = find_pattern_peaks(q)
    readout = {"range": (lo, hi), "points": int(inside.sum()), "step": step, "snr": snr, "peaks": int(len(peaks))}
    notes = []
    if np.isfinite(lo) and (hi - lo) < 30:
        notes.append(("warn", f"Only {lo:.1f}–{hi:.1f}° 2θ (Cu Kα scale) overlaps the library's 5–90° range. "
                              "Fewer peaks can be compared, so several minerals may fit equally well."))
    elif np.isfinite(lo) and (lo > 20 or hi < 50):
        notes.append(("note", f"Your pattern covers {lo:.1f}–{hi:.1f}°. Many minerals have strong peaks between "
                              "20° and 50°, so a range that misses part of that window gives weaker evidence."))
    if np.isfinite(step) and step > 0.1:
        notes.append(("warn", f"The step size is {step:.2f}°. Sharp peaks may fall between points; 0.02–0.05° "
                              "steps compare best."))
    if snr < 15:
        notes.append(("warn", "The pattern is very noisy compared with its peaks. Small peaks may be lost, so "
                              "treat the ranking with extra caution."))
    if len(peaks) < 3:
        notes.append(("warn", f"Only {len(peaks)} clear peak(s) found. Many minerals share one or two peak "
                              "positions, so a match on so few peaks is weak evidence."))
    return readout, notes


def unexplained_peaks(q, ref, shift_bins=0, rel_height=0.25, window_deg=0.2, ref_rel=0.05):
    """Strong peaks of the query that the reference has (almost) nothing at, after the best shift.
    Returns a list of (2θ, relative height) sorted by height. Many strong unexplained peaks suggest
    a mixture, or that the candidate is wrong."""
    qs = np.roll(np.asarray(q, float), shift_bins)
    pos, h = find_pattern_peaks(qs)
    if not len(pos):
        return []
    ref = np.asarray(ref, float)
    rmax = ref.max() if ref.max() > 0 else 1.0
    w = int(round(window_deg / STEP))
    out = []
    for p, hh in zip(pos, h):
        if hh < rel_height * qs.max():
            continue
        i = int(np.argmin(np.abs(GRID - p)))
        if ref[max(0, i - w):i + w + 1].max() < ref_rel * rmax:
            out.append((float(p), float(hh / qs.max())))
    return sorted(out, key=lambda t: -t[1])


def two_phase_fit(X, names, q, mask=None, n_first=10, min_share=0.15):
    """Best non-negative combination a·X[i] + b·X[j] of two *different* minerals, for a possible mixture.
    i is taken from the n_first best single matches; j from the whole (masked) library.
    Returns a dict (single and pair cosine similarity, gain, indices, share of j) or None.
    The 'share' is the second mineral's share of the fitted processed pattern, NOT a weight fraction."""
    s = X @ q
    if mask is not None:
        s = np.where(mask, s, -np.inf)
    order = np.argsort(-s)
    if not np.isfinite(s[order[0]]):
        return None
    single_i, single = int(order[0]), float(s[order[0]])
    best = None
    for i in order[:n_first]:
        if not np.isfinite(s[i]):
            break
        g = X @ X[i]
        den = np.clip(1.0 - g ** 2, 1e-6, None)
        a = (s[i] - g * s) / den
        b = (s - g * s[i]) / den
        with np.errstate(invalid="ignore"):
            share = b / (a + b)
            n2 = (s[i] ** 2 + s ** 2 - 2 * g * s[i] * s) / den
            ok = np.isfinite(s) & (a > 0) & (b > 0) & (names != names[i]) & (share >= min_share) & (share <= 1 - min_share)
        n2 = np.where(ok, n2, -np.inf)
        j = int(np.argmax(n2))
        if np.isfinite(n2[j]) and (best is None or n2[j] > best["pair"] ** 2):
            best = {"i": int(i), "j": j, "pair": float(np.sqrt(n2[j])), "share_j": float(share[j]),
                    "a": float(a[j]), "b": float(b[j])}
    if best is None or best["pair"] <= single:
        return None
    best.update(single=single, single_i=single_i, gain=best["pair"] - single)
    return best


def two_phase_fit_shifted(X, names, q, mask=None, shift_bins=0, n_first=6):
    """two_phase_fit over query shifts of -shift_bins..+shift_bins grid steps; keeps the best pair fit.
    The returned 'single' is the best single match at that same shift, so 'gain' compares like with like."""
    best = None
    for s in range(-shift_bins, shift_bins + 1):
        qs = np.roll(q, s)
        if s > 0:
            qs[:s] = 0
        elif s < 0:
            qs[s:] = 0
        n = np.linalg.norm(qs)
        if n == 0:
            continue
        fit = two_phase_fit(X, names, qs / n, mask=mask, n_first=n_first)
        if fit and (best is None or fit["pair"] > best["pair"]):
            best = {**fit, "shift": s}
    return best


# ----------------------------------------------------------------------------- peak lists (from reports or books)
PEAK_ROW = re.compile(rf"^\s*({NUM})(?:\s*[,;\t ]\s*({NUM}))?(?:\s*[,;\t ].*)?$")


def parse_peak_list(raw: bytes, max_peaks: int = 500):
    """'position[, intensity]' per line -> (positions, intensities). A missing intensity counts as 100.
    Comment and header lines are skipped. Raises PatternError with a message safe to show."""
    if not raw or not raw.strip():
        raise PatternError("The peak list is empty.")
    if len(raw) > 1_000_000 or b"\x00" in raw[:4096]:
        raise PatternError("This doesn't look like a plain-text peak list.")
    pos, inten, skipped = [], [], 0
    for line in decode(raw).splitlines():
        s = line.strip()
        if not s or s.startswith("##") or COMMENT.match(s):
            continue
        m = PEAK_ROW.match(s.replace("−", "-"))
        if not m:
            skipped += 1
            continue
        p, i = float(m[1]), float(m[2]) if m[2] is not None else 100.0
        if not (np.isfinite(p) and np.isfinite(i)) or p <= 0 or i < 0:
            skipped += 1
            continue
        pos.append(p); inten.append(i)
        if len(pos) > max_peaks:
            raise PatternError(f"More than {max_peaks} peaks – is this a full scan? Use Upload or Paste instead.")
    if len(pos) < 3:
        raise PatternError(f"Found {len(pos)} peak(s); at least 3 are needed. Expected one peak per line: "
                           "position, then intensity (optional).")
    return np.asarray(pos), np.asarray(inten), {"skipped_lines": skipped}


def query_from_peaks(pos, inten, x_kind="d", wavelength=CU_KA, zero_shift=0.0):
    """Peak list -> (unit vector on GRID, peak positions on the Cu 2θ scale). Drawn the same way as the
    library's calculated DIF peak lists, so it compares like for like."""
    pos, inten = np.asarray(pos, float), np.asarray(inten, float)
    if x_kind == "d":
        if pos.max() > 100:
            raise PatternError("d-spacings must be in Å (typically 1–30 Å).")
        tt = d_to_cu_2theta(pos)
    else:
        if pos.max() > 180:
            raise PatternError("2θ values must be between 0 and 180°.")
        tt = to_cu_2theta(pos + zero_shift, wavelength)
    ok = np.isfinite(tt) & (tt >= TT_MIN) & (tt <= TT_MAX)
    if ok.sum() < 3:
        raise PatternError("Fewer than 3 peaks fall between 5° and 90° 2θ on the Cu Kα scale, so they can't be compared.")
    q = pattern_from_peaks(list(zip(tt[ok], inten[ok])), CU_KA)
    return q.astype(np.float32), tt[ok]


# ----------------------------------------------------------------------------- wavelength sanity check
def best_score(X, q, mask=None, shift_bins=3):
    """Highest cosine similarity of q against the (masked) library, allowing small shifts."""
    hits = search(X, np.arange(len(X)).astype(object), q, ref_mask=mask, k=1, shift_bins=shift_bins)
    return hits[0][1] if hits else float("nan")


def wavelength_check(X, x, y, chosen_wl, mask=None, x_kind="2theta", zero_shift=0.0, min_gain=0.08):
    """If the pattern matches the library much better under another common X-ray tube, return
    (tube name, its best score, the chosen tube's best score). Otherwise None. d-spacing input needs no check."""
    if x_kind == "d":
        return None
    scores = {}
    for name, wl in WAVELENGTHS.items():
        try:
            q, _ = query_vector(x, y, "2theta", wl, zero_shift)
        except PatternError:
            continue
        scores[name] = best_score(X, q, mask)
    chosen = next((n for n, wl in WAVELENGTHS.items() if abs(wl - chosen_wl) < 1e-4), None)
    if chosen is None or chosen not in scores or not scores:
        return None
    best = max(scores, key=scores.get)
    if best != chosen and scores[best] - scores[chosen] >= min_gain:
        return best, scores[best], scores[chosen]
    return None


# ----------------------------------------------------------------------------- handling hazards
HAZARD_ELEMENTS = {"As": "arsenic", "Pb": "lead", "Hg": "mercury", "Tl": "thallium", "Cd": "cadmium",
                   "Be": "beryllium", "U": "uranium (radioactive)", "Th": "thorium (radioactive)"}
ASBESTIFORM = {"Tremolite", "Actinolite", "Ferro-actinolite", "Anthophyllite", "Riebeckite", "Grunerite",
               "Cummingtonite", "Chrysotile"}
_ELEMENT = re.compile(r"[A-Z][a-z]?")


def hazard_note(name: str, chemistry: str):
    """A short handling warning for minerals that are risky to grind or handle, or None."""
    found = []
    for sym in dict.fromkeys(_ELEMENT.findall(str(chemistry))):
        if sym in HAZARD_ELEMENTS:
            found.append(HAZARD_ELEMENTS[sym])
    parts = []
    if str(name) in ASBESTIFORM:
        parts.append("can occur as asbestos fibres")
    if found:
        parts.append("contains " + ", ".join(found))
    return ("Handle with care: " + "; ".join(parts) + ". Don't breathe the dust.") if parts else None


def tt_to_d(tt):
    """Cu Kα 2θ (degrees) -> d-spacing (Å)."""
    return CU_KA / (2 * np.sin(np.radians(np.asarray(tt, float) / 2)))


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")
