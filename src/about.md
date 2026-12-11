---
title: About the data
---

# About the data

Every number here comes from a free public source that publishes on a schedule. A GitHub Actions job runs `scripts/refresh.py` every night, saves the new files, and rebuilds the site. If a source is down, the last good copy stays up and the Overview page says so.

| Dashboard | Source | Updates | Key needed |
|---|---|---|---|
| Shortage areas | HRSA Health Professional Shortage Areas (map service) | Daily | No |
| Jobs and pay | BLS Occupational Employment and Wage Statistics (API) | Yearly, each spring | No (optional key raises limits) |
| Health care employment | BLS Quarterly Census of Employment and Wages (CSV files) | Quarterly | No |

## Planned next

- **Nursing home staffing:** CMS staffing and turnover for every Virginia nursing home, once a source that allows automated downloads is in place.
- **Providers per person by county:** CMS provider registry with Census population (needs a free Census API key).
- **Training pipeline:** graduates by health program from IPEDS.
- **State license counts:** if license counts are published as a file or open-data table, they can feed the same refresh.
