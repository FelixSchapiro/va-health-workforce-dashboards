---
title: About the data
---

# About the data

Every number here comes from a free public source that publishes on a schedule. A GitHub Actions job runs `scripts/refresh.py` every night, saves the new files, and rebuilds the site. If a source is down, the last good copy stays up and the Overview page says so.

| Dashboard | Source | Updates | Key needed |
|---|---|---|---|
| Shortage areas | HRSA Health Professional Shortage Areas (map service) | Daily | No |
| Future shortages | HRSA National Center for Health Workforce Analysis, Health Workforce Projections (Excel download): supply and demand by occupation | Yearly | No |
| Providers by county | CMS National Plan and Provider Enumeration System, monthly National Provider Identifier file: clinicians by practice address and specialty | Monthly | No |
| Providers by county | Census ZIP code to county relationship file, place by county list and 2020 Census town populations (API) | Every ten years | Yes (free) |
| Training pipeline | NCES Integrated Postsecondary Education Data System (IPEDS) completions and institution files: graduates by program, credential and school | Yearly | No |
| Who the workforce is | Census American Community Survey 1-year Public Use Microdata Sample (API): age, sex, race and ethnicity, birthplace by occupation | Yearly | Yes, free Census key |
| Who the workforce is | Census American Community Survey 5-year estimates (API): health workers by county and city of residence, population | Yearly | Yes, free Census key |
| Jobs and pay | BLS Occupational Employment and Wage Statistics (API): pay ranges, jobs and pay by region | Yearly, each spring | No (optional key raises limits) |
| Jobs and pay | BLS Employment Projections: share of workers leaving each occupation (national) | Yearly | No |
| Virginia and its neighbors | BLS Occupational Employment and Wage Statistics for Virginia, Maryland, DC, North Carolina, Tennessee, Kentucky and West Virginia (API): median pay, workers per 1,000 jobs | Yearly, each spring | No |
| Virginia and its neighbors | Census Job-to-Job Flows (CSV files): health care workers moving between states | Quarterly | No |
| Careers and turnover | Census Quarterly Workforce Indicators (API): pay and turnover by age and sector | Quarterly | Yes, free Census key |
| Careers and turnover | BLS Job Openings and Labor Turnover Survey (API): quits, separations, openings | Monthly | No |
| Health care employment | BLS Current Employment Statistics (API): monthly jobs, Virginia and US | Monthly | No |
| Health care employment | BLS Quarterly Census of Employment and Wages (CSV files) | Quarterly | No |
| Job postings | Indeed Hiring Lab Job Postings Index (CSV files, Creative Commons Attribution 4.0): postings by job type (US), state and metro area | Weekly | No |

## Planned next

- **Nursing home staffing:** CMS staffing and turnover for every Virginia nursing home, once a source that allows automated downloads is in place.
- **State license counts:** if license counts are published as a file or open-data table, they can feed the same refresh.
