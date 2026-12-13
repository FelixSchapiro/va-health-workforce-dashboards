"""One-off check, round 2: sizes and shapes of candidate sources. Writes probe_result.txt."""
import gzip, io, zipfile, requests, pandas as pd
UA = {"User-Agent": "virginia-health-workforce-dashboards/1.1 (public data refresh; +https://github.com/FelixSchapiro/va-health-workforce-dashboards)"}
out = []
def p(*a):
    s = " ".join(str(x) for x in a); print(s); out.append(s)
def head(url):
    try:
        r = requests.head(url, headers=UA, timeout=60, allow_redirects=True)
        p(f"HEAD {r.status_code} len={r.headers.get('content-length')} {url}")
    except Exception as e:
        p("HEAD ERROR", url, e)
def get(url):
    r = requests.get(url, headers=UA, timeout=300); r.raise_for_status(); return r
J = "https://lehd.ces.census.gov/data/j2j/latest_release/"
for f in ["va/j2jod/j2jod_va_d_fs_gs_ns_oslp_u.csv.gz", "va/j2jod/j2jod_va_d_f_gs_ns_oslp_u.csv.gz", "va/j2jod/j2jod_va_all.csv.gz",
          "va/j2j/j2j_va_d_fs_gs_ns_oslp_u.csv.gz", "va/j2jr/", "va/j2jod/version_j2jod.txt"]:
    head(J + f)
try:
    t = get(J + "va/j2jod/version_j2jod.txt").text; p("version:", t[:300])
    df = pd.read_csv(io.BytesIO(get(J + "va/j2jod/j2jod_va_d_fs_gs_ns_oslp_u.csv.gz").content), compression="gzip", nrows=200000, dtype=str)
    p("j2jod cols:", list(df.columns)); p(df.head(3).to_string())
    for c in ["geography", "geography_orig", "industry", "industry_orig", "year", "agg_level", "seasonadj", "ownercode"]:
        if c in df: p(c, sorted(df[c].unique())[:40])
except Exception as e:
    p("j2jod ERROR", e)
for f in ["label_industry.csv", "label_agg_level_j2j.csv", "variables_j2jod.csv"]:
    head("https://lehd.ces.census.gov/data/schema/latest/" + f)
# Indeed
try:
    lst = get("https://api.github.com/repos/hiring-lab/job_postings_tracker/contents/US").json()
    p("Indeed US files:", [(x["name"], x["size"]) for x in lst])
    a = pd.read_csv(io.StringIO(get("https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/master/US/aggregate_job_postings_US.csv").text))
    p("aggregate cols", list(a.columns), a.tail(3).to_string())
    s = pd.read_csv(io.StringIO(get("https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/master/US/job_postings_by_sector_US.csv").text))
    p("sectors:", sorted(s.display_name.unique())); p("last date", s.date.max())
    for x in lst:
        if x["name"] not in ("aggregate_job_postings_US.csv", "job_postings_by_sector_US.csv") and x["name"].endswith(".csv"):
            d = pd.read_csv(io.StringIO(get(x["download_url"]).text), nrows=5); p(x["name"], list(d.columns)); p(d.head(3).to_string())
except Exception as e:
    p("Indeed ERROR", e)
# NPPES
for m in ["December_2026", "November_2026"]:
    for suf in ["", "_V2"]:
        head(f"https://download.cms.gov/nppes/NPPES_Data_Dissemination_{m}{suf}.zip")
head("https://download.cms.gov/nppes/NPPES_Deactivated_NPI_Report_120826.zip")
head("https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt")
head("https://download.cms.gov/nppes/NPI_Files.html")
try:
    t = get("https://download.cms.gov/nppes/NPI_Files.html").text; p("NPI page text:", t[:2500].replace("\n", " "))
except Exception as e:
    p(e)
# BLS neighbor
r = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", json={"seriesid": ["OEUS240000000000029114113"], "startyear": "2024", "endyear": "2026"}, headers=UA, timeout=90)
p("BLS MD RN:", r.text[:500])
# IPEDS
try:
    z = zipfile.ZipFile(io.BytesIO(get("https://nces.ed.gov/ipeds/datacenter/data/C2024_A.zip").content))
    p("C2024_A files", z.namelist())
    c = pd.read_csv(z.open([n for n in z.namelist() if n.lower().endswith(".csv")][0]), dtype=str, encoding="latin-1")
    p("cols", list(c.columns)[:30], len(c))
    head("https://nces.ed.gov/ipeds/datacenter/data/HD2024.zip"); head("https://nces.ed.gov/ipeds/datacenter/data/C2025_A.zip")
except Exception as e:
    p("IPEDS ERROR", e)
open("probe_result.txt", "w").write("\n".join(out))
