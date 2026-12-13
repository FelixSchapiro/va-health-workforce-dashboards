"""One-off check: can GitHub's servers reach each candidate data source? Writes probe_result.txt."""
import re, sys, requests
UA = {"User-Agent": "virginia-health-workforce-dashboards/1.1 (public data refresh; +https://github.com/FelixSchapiro/va-health-workforce-dashboards)"}
out = []
def p(*a):
    s = " ".join(str(x) for x in a); print(s); out.append(s)
def probe(label, url, method="get", show=300, links=False, **kw):
    try:
        r = requests.request(method, url, headers=UA, timeout=90, allow_redirects=True, **kw)
        p(f"\n### {label}\n{url}\nstatus={r.status_code} type={r.headers.get('content-type')} len={r.headers.get('content-length') or len(r.content)}")
        if method == "get":
            t = r.text
            if links:
                hrefs = re.findall(r'href="([^"]+)"', t)
                p("links:", hrefs[:80])
            else:
                p(t[:show].replace("\n", " | "))
        return r
    except Exception as e:
        p(f"\n### {label}\n{url}\nERROR {type(e).__name__}: {e}")
# Neighbor states: OEWS via BLS API (Maryland RN median wage)
try:
    r = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", json={"seriesid": ["OEUS240000000000029114113", "OEUS370000000000029114113"]}, headers=UA, timeout=90)
    p("\n### BLS OEWS neighbor state\nstatus", r.status_code, r.text[:400])
except Exception as e:
    p("BLS error", e)
# J2J (LEHD)
probe("LEHD J2J root", "https://lehd.ces.census.gov/data/j2j/latest_release/", links=True)
probe("LEHD J2J va", "https://lehd.ces.census.gov/data/j2j/latest_release/va/", links=True)
probe("LEHD J2J va/j2j", "https://lehd.ces.census.gov/data/j2j/latest_release/va/j2j/", links=True)
probe("LEHD J2J va/j2jod", "https://lehd.ces.census.gov/data/j2j/latest_release/va/j2jod/", links=True)
probe("LEHD J2J us", "https://lehd.ces.census.gov/data/j2j/latest_release/us/", links=True)
probe("LEHD J2J us/j2jod", "https://lehd.ces.census.gov/data/j2j/latest_release/us/j2jod/", links=True)
# IPEDS
probe("IPEDS completions zip", "https://nces.ed.gov/ipeds/datacenter/data/C2023_A.zip", method="head")
probe("IPEDS completions 2024 zip", "https://nces.ed.gov/ipeds/datacenter/data/C2024_A.zip", method="head")
probe("IPEDS HD zip", "https://nces.ed.gov/ipeds/datacenter/data/HD2023.zip", method="head")
probe("IPEDS data files page", "https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx?year=-1&sid=0", show=400)
probe("Urban IPEDS completions", "https://educationdata.urban.org/api/v1/college-university/ipeds/completions-cip-6/2022/?fips=51&cipcode=513801", show=600)
probe("Urban IPEDS directory", "https://educationdata.urban.org/api/v1/college-university/ipeds/directory/2022/?fips=51", show=300)
# Indeed Hiring Lab
probe("Indeed tracker US dir", "https://api.github.com/repos/hiring-lab/job_postings_tracker/contents/US", show=3000)
probe("Indeed tracker root", "https://api.github.com/repos/hiring-lab/job_postings_tracker/contents", show=2000)
probe("Indeed sector CSV", "https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/master/US/job_postings_by_sector_US.csv", show=600)
# NPI
probe("NPI registry API", "https://npiregistry.cms.hhs.gov/api/?version=2.1&state=VA&taxonomy_description=Nurse%20Practitioner&limit=2", show=500)
probe("NPPES files page", "https://download.cms.gov/nppes/NPI_Files.html", links=True)
probe("CMS data API", "https://data.cms.gov/data-api/v1/dataset/6fb0a5a6-4f1a-4af9-9e0e-b13f8ea1bdab/data?size=1", show=300)
open("probe_result.txt", "w").write("\n".join(out))
