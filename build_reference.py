"""Build the app's reference library from the RRUFF archives.

    python build_reference.py --input path/to/DIF.zip path/to/XY_Processed.zip --out data

Writes the same files as the Kaggle notebook (you can use either):
  xrd_reference.npz          X (patterns x grid) and grid
  xrd_reference_meta.csv     one row per reference pattern
  evaluation_per_query.csv   leave-one-sample-out test results, used for the confidence hints in the app
  xrd_config.json            preprocessing settings
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

import xrd_core as xc


def evaluate(X, meta, chunk=512):
    """Leave-one-sample-out k-NN: each experimental scan vs every reference from *other* samples."""
    names = meta.name.to_numpy(dtype=object)
    sample_str = meta["sample"].to_numpy(dtype=object)
    codes, uniques = pd.factorize(meta["sample"])
    lookup = {s: i for i, s in enumerate(uniques)}
    samples = np.asarray(codes)
    refined = np.array([lookup.get(s, -1) if s else -1 for s in meta.refined_from], dtype=int)
    spm = meta.groupby("name")["sample"].nunique()
    q_rows = meta.index[(meta.kind == "xy_experimental") & meta.name.map(spm).ge(2)].values
    is_calc = meta.kind.isin(xc.CALCULATED_KINDS).to_numpy()

    def ranked_names(row, cand):
        out = []
        for c in cand:
            if not np.isfinite(row[c]):
                break
            if names[c] not in out:
                out.append(names[c])
            if len(out) == 10:
                break
        return out

    rows = []
    for s in range(0, len(q_rows), chunk):
        qr = q_rows[s:s + chunk]
        S = X[qr] @ X.T
        own = samples[qr][:, None]
        S[(own == samples[None, :]) | (own == refined[None, :])] = -np.inf
        S_calc = np.where(is_calc[None, :], S, -np.inf)
        S_exp = np.where(~is_calc[None, :], S, -np.inf)
        for qi, row, rc, re_ in zip(qr, S, S_calc, S_exp):
            t = names[qi]
            rec = {"row": int(qi), "truth": t, "sample": sample_str[qi]}
            # whole library, then experimental-only and calculated-only lists (the app shows the last two)
            for tag, r in (("", row), ("_exp", re_), ("_calc", rc)):
                cand = np.argsort(-r)[:300]
                rk = ranked_names(r, cand)
                best = cand[0]
                ok = np.isfinite(r[best])
                rec.update({f"pred{tag}": names[best] if ok else None, f"sim1{tag}": float(r[best]) if ok else np.nan,
                            f"correct{tag}": bool(ok and names[best] == t), f"in_top5{tag}": t in rk[:5],
                            f"truth_available{tag}": bool(np.any(np.isfinite(r) & (names == t)))})
            rec["pred_kind"] = meta.kind.iat[int(np.argmax(row))]
            rows.append(rec)
    return pd.DataFrame(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", nargs="+", required=True, help="RRUFF zip files and/or folders")
    ap.add_argument("--out", default="data")
    ap.add_argument("--include-mixtures", action="store_true", help="also use XY scans of mixtures as references")
    ap.add_argument("--keep-mo", action="store_true", help="keep Mo-radiation samples (their wavelength is ambiguous)")
    a = ap.parse_args(argv)

    records, skipped = xc.load_records(a.input)
    if not records:
        sys.exit("No RRUFF powder files found in the given inputs.")
    cats = ["experimental", "calculated"] + (["mixture"] if a.include_mixtures else [])
    X, meta = xc.build_library(records, reference_xy_categories=cats, exclude_mo=not a.keep_mo)
    print(f"read {len(records)} files (skipped {dict(skipped)}) -> library {X.shape}, {meta.name.nunique()} minerals")
    print(meta.kind.value_counts().to_string())

    ev = evaluate(X, meta)
    # How much a two-mineral fit "improves" single-mineral scans: the baseline for the app's mixture check
    names = meta.name.to_numpy(dtype=object)
    samples = meta["sample"].to_numpy(dtype=object)
    gains = []
    for r in ev.row:
        # same search as the app's default (±0.15° offset tolerance = 3 grid steps)
        fit = xc.two_phase_fit_shifted(X, names, X[r], mask=samples != samples[r], shift_bins=3)
        gains.append(fit["gain"] if fit else 0.0)
    ev["pair_gain"] = gains
    print("two-mineral fit gain on single-mineral scans: median %.3f, 90th pct %.3f" %
          (np.median(gains), np.percentile(gains, 90)))
    print(f"leave-one-sample-out: {len(ev)} experimental queries over {ev.truth.nunique()} minerals, "
          f"top-1 {ev.correct.mean():.3f}, top-5 {ev.in_top5.mean():.3f}")
    two = ev.in_top5_exp | ev.in_top5_calc
    only_calc = ~ev.truth_available_exp
    print(f"two lists (top 5 experimental + top 5 calculated): right mineral in either {two.mean():.3f}; "
          f"for minerals with no other experimental scan {two[only_calc].mean():.3f} ({only_calc.sum()} queries)")

    os.makedirs(a.out, exist_ok=True)
    np.savez_compressed(os.path.join(a.out, "xrd_reference.npz"), X=X.astype(np.float32), grid=xc.GRID)
    meta.drop(columns=["rec_i"]).to_csv(os.path.join(a.out, "xrd_reference_meta.csv"), index=False)
    ev.to_csv(os.path.join(a.out, "evaluation_per_query.csv"), index=False)
    with open(os.path.join(a.out, "xrd_config.json"), "w") as f:
        json.dump({"wavelength_ref": xc.CU_KA, "tt_min": xc.TT_MIN, "tt_max": xc.TT_MAX, "step": xc.STEP,
                   "baseline_window_deg": xc.BASELINE_WINDOW_DEG, "smooth_sigma_bins": xc.SMOOTH_SIGMA_BINS,
                   "intensity_transform": "sqrt", "normalisation": "L2", "metric": "cosine",
                   "dif_fwhm_deg": xc.DIF_FWHM_DEG, "noise_floor_sigmas": xc.NOISE_FLOOR_SIGMAS,
                   "baseline_method": xc.BASELINE_METHOD,
                   "reference_xy_categories": cats, "exclude_mo": not a.keep_mo,
                   "top1_accuracy": float(ev.correct.mean()), "top5_accuracy": float(ev.in_top5.mean()),
                   "queries": int(len(ev))}, f, indent=2)
    print("wrote", sorted(os.listdir(a.out)))


if __name__ == "__main__":
    main()
