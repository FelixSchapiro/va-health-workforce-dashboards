# Virginia health workforce dashboards

Open-source dashboards on Virginia's health workforce, built only from free public data that refreshes on a schedule. No license costs: the site is static and the nightly refresh runs on GitHub Actions' free tier.

## Dashboards

| Page | Question it answers | Source | Updates |
|---|---|---|---|
| Shortage areas | Where is Virginia short of primary care, mental health and dental clinicians? | HRSA shortage-area map service | Daily |
| Jobs and pay | How does Virginia's pay for 20 health occupations compare with the US? | BLS OEWS API | Yearly |
| Health care employment | Is health care employment growing, and in which sectors? | BLS QCEW files | Quarterly |
| Nursing home staffing (hidden) | How stable is nursing home staffing? | CMS Provider Data | Monthly. CMS blocks downloads from GitHub, so the page sits in `drafts/` until a working source is found. |

## How it works

- `scripts/refresh.py` downloads each source and writes CSV files to `src/data/`. If a source fails, its last good file is kept and `src/data/refresh_log.json` records the error.
- `.github/workflows/refresh.yml` runs the refresh every night, commits any new data, and builds the site with [Observable Framework](https://observablehq.com/framework/) (open source, ISC license).
- Each run keeps a private copy of the built site under the run's Artifacts. Nothing is published until you turn it on.

## Public site

The site is published with GitHub Pages after every run. Pages needs the repository to be public on a free account, and its Source set to "GitHub Actions" under Settings, Pages. To take the site down, set Pages' source to None or make the repository private.

## Optional keys (Settings, Secrets and variables, Actions, Secrets)

- `CENSUS_API_KEY`: for the planned per-person county rates.
- `BLS_API_KEY`: raises BLS's daily request limit. Not needed today.

## Run it on your own computer

```
pip install pandas requests
npm install
npm run refresh   # pull the latest data
npm run dev       # preview at http://localhost:3000
```

The files in `src/data/` at first commit are a starting snapshot from December 11, 2026. The shortage totals are complete, the area list holds the top 10 per discipline, and the other pages fill in on the first refresh.
