# Deploying to Streamlit Community Cloud

The app needs no secrets, no database and no build step: `data/` (about 20 MB) is committed with the code.

## 1. Put the code on GitHub

1. On github.com, create a **new empty repository**, e.g. `xrd-mineral-matcher`. Don't add a README, license or
   .gitignore; this folder already has them. Public or private both work with Community Cloud.
2. In this folder, run:

```powershell
git remote add origin https://github.com/<your-username>/xrd-mineral-matcher.git
```

```powershell
git push -u origin main
```

## 2. Deploy

1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. Click **Create app**, then **Deploy a public app from GitHub**.
3. Repository: `<your-username>/xrd-mineral-matcher`. Branch: `main`. Main file path: `app.py`.
4. Under **Advanced settings**, choose a **Python version**. It was tested on 3.14; any version that
   `requirements.txt` installs on (3.11 or newer) should work.
5. Click **Deploy**. The first start installs the packages and takes a few minutes. Later visits load the
   library once and cache it.

## 3. Check the live site

- The *Try a library example* tab should show **Calcite** at the top of both lists.
- Upload `examples/example_pattern.xy`. Calcite should come first.
- Upload any non-numeric text file. You should get a friendly error, not a traceback.

## Updating

- **Code changes:** commit and push. Community Cloud redeploys automatically.
- **New reference library:** re-run `build_reference.py`, or copy the Kaggle notebook's `xrd_reference.npz`,
  `xrd_reference_meta.csv`, `evaluation_per_query.csv` and `xrd_config.json` into `data/`, then commit and push.
  The app refuses a library built with different preprocessing; the `noise_floor_sigmas` and `baseline_method`
  values in `xrd_config.json` must match `xrd_core.py`.

## Before making it public

- **Data terms.** `data/` holds patterns derived from the RRUFF database. Check RRUFF's terms of use before
  publishing them, and keep the citation that appears in the app and README.
- **Who can see it.** You can restrict a Community Cloud app to chosen viewers in its settings (*Sharing*).
- **Abuse limits.** Uploads are capped at 5 MB, parsed in memory as plain text, and never stored or executed.
  Error details are hidden from visitors. Community Cloud has no per-user rate limiting, which is fine for a
  class project; put a proxy with rate limits in front of a high-traffic deployment.
