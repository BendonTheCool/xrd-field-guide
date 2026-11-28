# XRD Field Guide

A Streamlit website that compares a powder X-ray diffraction (XRD) pattern with the RRUFF reference library using
k-nearest neighbours (cosine similarity) and lists the closest reference minerals.

Every result is a **candidate to check**, not an identification. Measurement conditions, wavelength, 2θ range,
noise, preferred orientation and mixtures all affect how similar two patterns look.

## Run it locally

```powershell
pip install -r requirements.txt
```

```powershell
streamlit run app.py
```

The reference library (`data/`, about 20 MB) is included. To rebuild it from the RRUFF archives (about 10 minutes):

```powershell
python build_reference.py --input path\to\DIF.zip path\to\XY_Processed.zip --out data
```

Tests: `python tests/test_core.py` (parsers, conversions, search) and `python tests/test_app.py` (the whole page,
run headless).

## The page

1. **Specimen.** Choose a pattern source:
   - **Upload** a plain-text file (`.xy`, `.txt`, `.csv`, `.dat`, `.asc`, up to 5 MB).
   - **Paste** two columns of numbers.
   - **RRUFF scan**: a real measurement, with its own sample hidden from the search.
   - **Simulated**: a simulated calcite scan, or a calcite + quartz mixture. Both are clearly labelled as
     simulated.

   Then set the first column (2θ or d-spacing), the X-ray tube wavelength and any zero-shift correction. Search
   settings: **k** (candidates per list), the allowed 2θ offset, and whether to include calculated references.
2. **The pattern.** The processed pattern on the library's Cu Kα scale, with detected peaks (hover for
   d-spacings) and unmeasured regions shaded. A readout shows range, points, step, peak count and
   signal-to-noise. Plain-language cautions flag a short range, a coarse step, heavy noise or too few peaks.
3. **Candidate minerals.** Two ranked lists. *Measured references* are real RRUFF scans; *calculated references*
   are computed from crystal structures. Each list opens with a confidence note from held-out testing, e.g. "a
   first place scoring near 0.97 was the right mineral in 100% of 113 test scans". Candidates can be downloaded
   as CSV.
4. **Compare.** A mirror plot of your pattern above the axis against any candidate below it. Strong peaks with
   no counterpart in the candidate are marked. Below the plot, a **two-mineral check** shows the best non-negative
   fit of two references, and how unusual its improvement is compared with single-mineral test scans.
5. **How this works.** The method in five plain steps, test results, limits, and the data credit.

## Data: what the RRUFF archives actually contain

Checked file by file (RRUFF's download guide was not reachable):

| Archive | Contents | Use here |
|---|---|---|
| `DIF.zip` | **Calculated** peak lists (XPOW): 2θ, intensity, d, hkl, computed from a published structure with the cell refined from that RRUFF sample. Single-line and Kα1/Kα2 doublet formats, plus 35 `.rtf` files. | Calculated references |
| `XY_Processed.zip` | Processed profiles. Each file's `DIFFRACTION SAMPLE DESCRIPTION` says what it is: ~1,160 **measured** Cu powder scans, ~200 **calculated** profiles, 53 Mo-radiation scans, ~50 mixtures, ~26 single-crystal/other. | Measured scans → measured references and test queries; calculated profiles → calculated references; Mo, mixtures and other files left out |

- **Matching:** DIF and XY files are matched by RRUFF ID. 1,310 IDs appear in both, and every matched pair
  carries the same mineral name.
- **Labels:** the mineral label comes from the file name. In about 350 DIF files the first line names a
  *different* mineral, the one whose structure was used for the calculation.
- **Mo scans:** Mo-radiation samples are left out, because several of their DIF files state the Cu wavelength.
- **Samples:** one RRUFF ID is treated as one physical sample.

## Preprocessing and model, in brief

- **Same scale:** Bragg's law converts every pattern to the Cu Kα 2θ scale; d-spacings are converted directly.
- **Same grid:** patterns are resampled onto 5–90° in 0.05° steps, and unmeasured parts stay empty.
- **Background and noise:** the background is removed by morphological opening, a rolling minimum followed by a
  rolling maximum over 2°. It follows steep sloping backgrounds exactly but can't climb into narrower peaks.
  Then 3× the robust noise level is subtracted. The noise step lifted top-1 accuracy from 70% to 82%. The opening
  (it replaced a plain rolling minimum) removed a false low-angle hump and raised a clean calcite scan's score from
  0.85 to 0.94.
- **Intensities:** a square root lets small peaks count, and L2 normalisation makes the intensity scale
  irrelevant.
- **k-NN:** cosine similarity with every reference. The best pattern per mineral is kept, the top *k* minerals
  are listed, and shifts within the allowed 2θ offset are also tried.

## Test results (leave-one-sample-out, 888 measured scans of 396 minerals)

| | Top-1 | Top-5 |
|---|---|---|
| Whole library, one list | 82.1% | 94.3% |
| Measured list (mineral has another measured scan) | 86.7% | – |
| Calculated list (mineral has a calculated pattern) | 79.5% | – |
| Right mineral among the top five of either list | – | 95.0% |
| …for minerals with no other measured scan (165) | – | 87.9% |

These are clean library scans, so real uploads will usually score lower. The two-mineral check is a lead, not a
detector. A second reference improves almost any fit: the median gain on single-mineral test scans is about 0.02,
and 1 in 10 gain more than 0.06.

## Files

| File | Purpose |
|---|---|
| `app.py` | Page structure and interaction |
| `ui.py` | Field-guide visual layer: palette, typography, chart styling, escaped HTML fragments |
| `xrd_core.py` | RRUFF parsers, preprocessing, upload parser and checks, k-NN search, two-mineral fit, calibration |
| `build_reference.py` | Builds `data/` and runs the held-out test |
| `examples/` | Simulated example patterns and the script that generates them |
| `.streamlit/config.toml` | Theme, 5 MB upload limit, error details hidden from visitors |
| `DEPLOY.md` | Streamlit Community Cloud steps |

## Data credit

RRUFF Project. Lafuente B, Downs R T, Yang H, Stone N (2015) *The power of databases: the RRUFF project.* In:
Highlights in Mineralogical Crystallography, T Armbruster and R M Danisi, eds. Berlin, Germany, W. De Gruyter,
pp 1–30. Check RRUFF's terms before redistributing their data in a public deployment.
