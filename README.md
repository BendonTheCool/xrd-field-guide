# XRD Mineral Matcher

A Streamlit website that compares a powder X-ray diffraction (XRD) pattern with the RRUFF reference library using
k-nearest neighbours (cosine similarity) and suggests possible mineral matches.

Results are **suggestions**, not identifications. Measurement conditions, wavelength, 2θ range, noise, preferred
orientation and mixtures all affect similarity.

## What visitors can do

- **Upload** a plain-text pattern (`.xy`, `.txt`, `.csv`, `.dat`, `.asc`; two columns: 2θ or d-spacing, and
  intensity). Commas, tabs, spaces or semicolons all work, and header or comment lines are ignored.
- **Paste** two columns of numbers.
- **Try a library example**: a real RRUFF scan with its own sample hidden from the search.
- **Set** the X-ray wavelength (Cu, Co, Fe, Cr, Mo, Ag or custom), a zero-shift correction, and how much 2θ offset
  the search should tolerate.
- **See** two ranked lists: the closest *experimental* scans and the closest *calculated* patterns. Each has a
  similarity score, a confidence hint taken from leave-one-sample-out testing, chemistry, crystal system and a
  link to the RRUFF sample page.
- **Compare** the upload with any candidate in a mirror plot, and download the results as CSV.

Why two lists? Calculated patterns are cleaner than any real scan, so their scores run lower: the median best score
in testing was 0.84, against 0.90 for experimental scans. Showing the two kinds side by side keeps a strong
calculated match from hiding behind weaker experimental ones, and makes clear which kind of evidence each
suggestion rests on.

## Test results

Leave-one-sample-out test: 888 experimental RRUFF scans of 396 minerals, with each query's own sample hidden.

| | Top-1 | Top-5 |
|---|---|---|
| Whole library, one list | 82.0% | 94.3% |
| Experimental list (mineral has another experimental scan) | 86.7% | – |
| Calculated list (mineral has a calculated pattern) | 79.6% | – |
| Right mineral in the top 5 of either list | – | 94.7% |
| …for minerals with no other experimental scan (165 queries) | – | 86.1% |

The biggest accuracy gain came from subtracting the noise floor before the square-root step. Top-1 rose from 70%
to 82%, and calculated-list top-1 from 36% to 80%. These are clean library scans, so expect real uploads to do worse.

## Run it locally

```powershell
pip install -r requirements.txt
```

Build the reference library from the RRUFF archives. This takes about 3 minutes and writes `data/`:

```powershell
python build_reference.py --input path\to\DIF.zip path\to\XY_Processed.zip --out data
```

```powershell
streamlit run app.py
```

Instead of running `build_reference.py`, you can copy the Kaggle notebook's outputs from `/kaggle/working`
into `data/`: `xrd_reference.npz`, `xrd_reference_meta.csv` and `evaluation_per_query.csv`. Both use the same
preprocessing and file format.

## Files

| File | Purpose |
|---|---|
| `app.py` | The Streamlit website |
| `xrd_core.py` | RRUFF parsers, preprocessing, upload parser, k-NN search, confidence calibration |
| `build_reference.py` | Builds `data/` from the RRUFF zips and runs the leave-one-sample-out test |
| `tests/test_core.py` | Checks for parsing, wavelength conversion, upload validation and search (`python tests/test_core.py`) |
| `examples/example_pattern.xy` | A **simulated** calcite scan for trying an upload |
| `.streamlit/config.toml` | 5 MB upload limit, tracebacks hidden from visitors, usage stats off |

## How the data are used

- **DIF.zip**: calculated peak lists (XPOW), drawn as Gaussian peaks. Both the single-line format and the
  Kα1/Kα2 doublet format are read, as are the `.rtf` files.
- **XY_Processed.zip**: sorted by each file's `DIFFRACTION SAMPLE DESCRIPTION`.
  - **Experimental Cu powder scans**: the reference set and the test queries.
  - **Calculated profiles**: added to the calculated list.
  - **Mixtures and single-crystal/other files**: left out.
  - **Mo-radiation samples**: left out, because the wavelength stated in their files is inconsistent.
- One RRUFF ID is treated as one physical sample. Testing hides all files of the query's sample, plus any DIF whose
  cell was refined from it.

## Deploying

See **[DEPLOY.md](DEPLOY.md)** for step-by-step Streamlit Community Cloud instructions. The app also runs on any
host that can run `streamlit run app.py`. The `data/` folder is about 20 MB and is committed with the code. Uploads are parsed in memory as plain text and never saved or executed. Streamlit has no built-in rate
limiting, so put a public deployment behind a proxy or platform that limits request rates.

## Data credit

RRUFF Project. Lafuente B, Downs R T, Yang H, Stone N (2015) *The power of databases: the RRUFF project.* In:
Highlights in Mineralogical Crystallography, T Armbruster and R M Danisi, eds. Berlin, Germany, W. De Gruyter,
pp 1–30. Check RRUFF's terms before redistributing their data in a public deployment.
