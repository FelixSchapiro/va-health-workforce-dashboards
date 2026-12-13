"""Nightly refresh of the public data behind the Virginia health workforce dashboards.

Each source is fetched on its own. If one fails, its last good file is kept and the
failure is written to src/data/refresh_log.json, so one bad night never breaks the site.
Most sources need no key. CENSUS_API_KEY (repo secret) turns on the Census career
earnings and turnover data. Optional: BLS_API_KEY raises BLS's daily limits.
Slow-moving sources (yearly wage and projection data) are fetched at most once a week.
"""
import io
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

DATA = os.path.join(os.path.dirname(__file__), "..", "src", "data")
# BLS asks automated clients to identify themselves. An optional contact address can be
# added as the repository secret DATA_CONTACT_EMAIL; it is only sent in this header.
_contact = os.environ.get("DATA_CONTACT_EMAIL", "").strip()
UA = {"User-Agent": "virginia-health-workforce-dashboards/1.1 (public data refresh; "
      "+https://github.com/FelixSchapiro/va-health-workforce-dashboards" + (f"; {_contact}" if _contact else "") + ")"}
STATE_FIPS = "51"  # Virginia
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def path(name):
    return os.path.join(DATA, name)


def get(url, **kw):
    r = requests.get(url, headers=UA, timeout=120, **kw)
    r.raise_for_status()
    return r


# ---------------------------------------------------------------- HRSA shortage areas
HPSA = "https://gisportal.hrsa.gov/server/rest/services/Shortage/HealthProfessionalShortageAreas_FS/MapServer"
HPSA_LAYERS = {10: "Primary Care", 6: "Mental Health", 2: "Dental Health"}  # area (polygon) layers


def hpsa():
    rows = []
    for layer, discipline in HPSA_LAYERS.items():
        params = {
            "where": f"PRIMARY_STATE_FIPS_CD='{STATE_FIPS}' AND HPSA_STATUS_CD IN ('D','P')",
            "outFields": "*",
            "returnGeometry": "false",
            "resultRecordCount": 1000,
            "f": "json",
        }
        feats = get(f"{HPSA}/{layer}/query", params=params).json().get("features", [])
        if not feats:
            raise RuntimeError(f"no Virginia areas returned for layer {layer}")
        for f in feats:
            a = f["attributes"]
            rows.append({
                "discipline": discipline,
                "hpsa_id": a.get("HPSA_ID") or a.get("HPSA_SOURCE_ID"),
                "name": a.get("HPSA_NM"),
                "type": a.get("HPSA_TYP_DESC"),
                "status": a.get("HPSA_STATUS_CD"),
                "score": a.get("HPSA_SCORE"),
                "designation_pop": a.get("HPSA_DESIGNATION_POP"),
                "practitioners_needed": a.get("HPSA_SHORTAGE"),
                "fte_in_place": a.get("HPSA_FTE"),
                "underserved_pop": a.get("HPSA_ESTIMATED_UNDERSERVED_POP"),
                "rural_status": a.get("RURAL_STATUS_DESC"),
            })
    areas = pd.DataFrame(rows).drop_duplicates(["discipline", "hpsa_id"])
    areas = areas.sort_values(["discipline", "practitioners_needed"], ascending=[True, False])
    summary = (areas.groupby(["discipline", "rural_status", "status"], as_index=False)
               .agg(n=("hpsa_id", "count"), pop=("designation_pop", "sum"),
                    need=("practitioners_needed", "sum"), underserved=("underserved_pop", "sum")))
    areas.to_csv(path("hpsa_areas.csv"), index=False)
    summary.to_csv(path("hpsa_summary.csv"), index=False)
    return len(areas)


# ---------------------------------------------------------------- BLS OEWS wages
OCCUPATIONS = {
    "291141": "Registered nurses",
    "292061": "Licensed practical nurses",
    "311131": "Nursing assistants",
    "311120": "Home health and personal care aides",
    "291171": "Nurse practitioners",
    "291071": "Physician assistants",
    "291215": "Family medicine physicians",
    "291223": "Psychiatrists",
    "193033": "Clinical and counseling psychologists",
    "211018": "Substance abuse and mental health counselors",
    "211022": "Healthcare social workers",
    "291021": "General dentists",
    "291292": "Dental hygienists",
    "319091": "Dental assistants",
    "291051": "Pharmacists",
    "292052": "Pharmacy technicians",
    "291123": "Physical therapists",
    "291126": "Respiratory therapists",
    "292042": "Emergency medical technicians",
    "319092": "Medical assistants",
}
AREAS = {"Virginia": ("S", STATE_FIPS + "00000"), "United States": ("N", "0000000")}
DATATYPES = {"01": "employment", "04": "annual_mean_wage", "13": "annual_median_wage"}


def bls_fetch(ids, start=None, end=None):
    """Returns {series_id: [data points]} from the BLS API (v2 with a key, v1 without)."""
    key = os.environ.get("BLS_API_KEY")
    url = "https://api.bls.gov/publicAPI/" + ("v2" if key else "v1") + "/timeseries/data/"
    size = 50 if key else 25
    out = {}
    for i in range(0, len(ids), size):
        body = {"seriesid": ids[i:i + size]}
        if start:
            body.update(startyear=str(start), endyear=str(end))
        if key:
            body["registrationkey"] = key
        r = requests.post(url, json=body, headers=UA, timeout=120)
        r.raise_for_status()
        j = r.json()
        if j.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError("BLS API: " + "; ".join(j.get("message", [])))
        for s_ in j["Results"]["series"]:
            if s_["data"]:
                out[s_["seriesID"]] = s_["data"]
    return out


def num(v):
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None  # suppressed, top-coded or not published


# Virginia gets the full pay ladder (percentiles) and concentration; the US gets the basics.
VA_DATATYPES = {"01": "employment", "04": "annual_mean_wage", "11": "p10", "12": "p25",
                "13": "annual_median_wage", "14": "p75", "15": "p90", "17": "location_quotient"}
US_DATATYPES = {"01": "employment", "04": "annual_mean_wage", "13": "annual_median_wage"}


def oews():
    ids, meta = [], {}
    for occ in OCCUPATIONS:
        for area, kind, code, dts in (("Virginia", "S", STATE_FIPS + "00000", VA_DATATYPES),
                                      ("United States", "N", "0000000", US_DATATYPES)):
            for dt, col in dts.items():
                sid = f"OEU{kind}{code}000000{occ}{dt}"
                ids.append(sid)
                meta[sid] = (occ, area, col)
    rows = {}
    for sid, data in bls_fetch(ids).items():
        occ, area, col = meta[sid]
        r = rows.setdefault((occ, area), {"soc": f"{occ[:2]}-{occ[2:]}", "occupation": OCCUPATIONS[occ],
                                          "area": area, "year": data[0]["year"]})
        r[col] = num(data[0]["value"])
    if not rows:
        raise RuntimeError("BLS returned no OEWS values")
    pd.DataFrame(rows.values()).to_csv(path("oews.csv"), index=False)
    return len(rows)


# Virginia metro areas (OEWS uses the 5-digit CBSA code) and nonmetro areas.
METROS = {
    "0013980": "Blacksburg", "0016820": "Charlottesville", "0025500": "Harrisonburg",
    "0028700": "Kingsport-Bristol", "0031340": "Lynchburg", "0040060": "Richmond",
    "0040220": "Roanoke", "0044420": "Staunton", "0047260": "Virginia Beach-Norfolk",
    "0047900": "Washington DC metro (incl. Northern Virginia)", "0049020": "Winchester",
    "5100001": "Southwest Virginia (nonmetro)", "5100002": "Southside Virginia (nonmetro)",
    "5100003": "Northeastern Virginia (nonmetro)", "5100004": "Northwestern Virginia (nonmetro)",
}


def oews_metro():
    ids, meta = [], {}
    for code, name in METROS.items():
        for occ in OCCUPATIONS:
            sid = f"OEUM{code}000000{occ}13"
            ids.append(sid)
            meta[sid] = (occ, code, name)
    rows = []
    for sid, data in bls_fetch(ids).items():
        occ, code, name = meta[sid]
        rows.append({"soc": f"{occ[:2]}-{occ[2:]}", "occupation": OCCUPATIONS[occ], "area_code": code,
                     "area": name, "year": data[0]["year"], "annual_median_wage": num(data[0]["value"])})
    if not rows:
        raise RuntimeError("BLS returned no metro OEWS values")
    pd.DataFrame(rows).to_csv(path("oews_metro.csv"), index=False)
    return len(rows)


# ---------------------------------------------------------------- BLS JOLTS quits and separations
JOLTS = {
    ("620000", "00"): ("United States", "Health care and social assistance"),
    ("000000", "00"): ("United States", "All industries"),
    ("000000", STATE_FIPS): ("Virginia", "All industries"),
}
JOLTS_MEASURES = {"QU": "Quits", "TS": "Total separations", "JO": "Job openings"}


def jolts():
    ids, meta = [], {}
    for (ind, st), (area, industry) in JOLTS.items():
        for m, label in JOLTS_MEASURES.items():
            sid = f"JTS{ind}{st}00000" + "00" + f"{m}R"
            ids.append(sid)
            meta[sid] = (area, industry, label)
    this_year = datetime.now(timezone.utc).year
    rows = []
    for sid, data in bls_fetch(ids, this_year - 6, this_year).items():
        area, industry, label = meta[sid]
        for d in data:
            if d["period"].startswith("M") and d["period"] != "M13":
                rows.append({"area": area, "industry": industry, "measure": label, "year": int(d["year"]),
                             "month": int(d["period"][1:]), "rate": num(d["value"])})
    if not rows:
        raise RuntimeError("BLS returned no JOLTS values")
    pd.DataFrame(rows).sort_values(["area", "industry", "measure", "year", "month"]).to_csv(path("jolts.csv"), index=False)
    return len(rows)


# ---------------------------------------------------------------- BLS Employment Projections: who leaves each occupation
EP_FILE = "https://www.bls.gov/emp/ind-occ-matrix/occupation.xlsx"


def separations():
    raw = get(EP_FILE).content
    sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None, header=None)
    name = next((n for n in sheets if "1.10" in n), None)
    if name is None:
        raise RuntimeError("table 1.10 not found in BLS projections file; sheets: " + ", ".join(list(sheets)[:15]))
    t = sheets[name]
    hdr = next(i for i in range(min(10, len(t))) if any("code" in str(v).lower() for v in t.iloc[i]))
    t.columns = [str(c).replace("\n", " ").strip() for c in t.iloc[hdr]]
    t = t.iloc[hdr + 1:]

    def col(*needles):
        c = next((c for c in t.columns if all(n in c.lower() for n in needles)), None)
        if c is None:
            raise RuntimeError(f"column with {needles} not found; columns: {list(t.columns)}")
        return c

    code = col("code")
    t = t[t[code].astype(str).str.replace("-", "").isin(OCCUPATIONS)]
    if t.empty:
        raise RuntimeError("none of the tracked occupations found in table 1.10")
    years = [w for w in col("exit rate").split() if w[:2] == "20"]
    out = pd.DataFrame({
        "soc": t[code].astype(str),
        "occupation": t[code].astype(str).str.replace("-", "").map(OCCUPATIONS),
        "period": years[-1].strip(",") if years else "",
        "exit_rate": pd.to_numeric(t[col("exit rate")], errors="coerce"),
        "transfer_rate": pd.to_numeric(t[col("transfer rate")], errors="coerce"),
        "separations_rate": pd.to_numeric(t[col("separations rate")], errors="coerce"),
        "us_openings": pd.to_numeric(t[col("openings")], errors="coerce") * 1000,
    })
    out.to_csv(path("occ_separations.csv"), index=False)
    return len(out)


# ---------------------------------------------------------------- Census QWI: earnings and turnover by age
QWI_INDUSTRIES = {"62": "Health care and social assistance", "621": "Ambulatory health care",
                  "622": "Hospitals", "623": "Nursing and residential care", "624": "Social assistance"}
QWI_AGES = {"A00": "All ages", "A01": "14-18", "A02": "19-21", "A03": "22-24", "A04": "25-34",
            "A05": "35-44", "A06": "45-54", "A07": "55-64", "A08": "65+"}
QWI_VARS = ["Emp", "EmpS", "EarnS", "EarnHirNS", "HirN", "Sep", "TurnOvrS"]


def qwi():
    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        raise RuntimeError("needs the CENSUS_API_KEY repository secret")
    frames = []
    this_year = datetime.now(timezone.utc).year
    for year in range(this_year - 6, this_year + 1):
        for industry in [None] + list(QWI_INDUSTRIES):
            params = [("get", ",".join(QWI_VARS)), ("for", f"state:{STATE_FIPS}"), ("year", str(year)),
                      ("quarter", "1,2,3,4"), ("sex", "0"), ("ownercode", "A00"), ("seasonadj", "U"),
                      ("key", key)] + [("agegrp", a) for a in QWI_AGES]
            if industry:
                params.append(("industry", industry))
            r = requests.get("https://api.census.gov/data/timeseries/qwi/sa", params=params, headers=UA, timeout=120)
            if r.status_code == 204 or not r.text.strip():
                continue  # year not published yet
            if r.status_code != 200 or not r.text.lstrip().startswith("["):
                raise RuntimeError(f"Census API {r.status_code}: {r.text[:200]}")
            j = r.json()
            df = pd.DataFrame(j[1:], columns=j[0])
            df["industry_code"] = industry or "00"
            frames.append(df)
    if not frames:
        raise RuntimeError("Census returned no QWI rows")
    df = pd.concat(frames, ignore_index=True)
    for v in QWI_VARS:
        df[v] = pd.to_numeric(df[v], errors="coerce")
    out = pd.DataFrame({
        "year": df["year"].astype(int), "quarter": df["quarter"].astype(int),
        "industry_code": df["industry_code"],
        "industry": df["industry_code"].map({"00": "All industries", **QWI_INDUSTRIES}),
        "age": df["agegrp"].map(QWI_AGES),
        "employment": df["Emp"], "stable_employment": df["EmpS"],
        "monthly_earnings": df["EarnS"], "new_hire_monthly_earnings": df["EarnHirNS"],
        "new_hires": df["HirN"], "separations": df["Sep"], "turnover_rate": df["TurnOvrS"],
    }).sort_values(["industry_code", "age", "year", "quarter"])
    out.to_csv(path("qwi.csv"), index=False)
    return len(out)


# ---------------------------------------------------------------- BLS QCEW health care employment
QCEW_INDUSTRIES = {
    "10": "All industries",
    "62": "Health care and social assistance",
    "621": "Ambulatory health care",
    "622": "Hospitals",
    "623": "Nursing and residential care",
    "624": "Social assistance",
}


def qcew():
    frames = []
    this_year = datetime.now(timezone.utc).year
    for year in range(this_year - 5, this_year + 1):
        for q in (1, 2, 3, 4):
            url = f"https://data.bls.gov/cew/data/api/{year}/{q}/area/{STATE_FIPS}000.csv"
            try:
                df = pd.read_csv(io.StringIO(get(url).text), dtype={"industry_code": str, "own_code": str})
            except Exception:
                continue  # quarter not published yet
            df = df[df["industry_code"].isin(QCEW_INDUSTRIES)]
            df = df[((df["industry_code"] == "10") & (df["own_code"] == "0")) |
                    ((df["industry_code"] != "10") & (df["own_code"] == "5"))]
            frames.append(df)
    if not frames:
        raise RuntimeError("no QCEW quarters returned")
    df = pd.concat(frames)
    out = pd.DataFrame({
        "year": df["year"], "qtr": df["qtr"], "industry_code": df["industry_code"],
        "industry": df["industry_code"].map(QCEW_INDUSTRIES),
        "ownership": df["own_code"].map({"0": "All", "5": "Private"}),
        "employment": df["month3_emplvl"], "avg_weekly_wage": df["avg_wkly_wage"],
        "establishments": df["qtrly_estabs"],
    }).sort_values(["industry_code", "year", "qtr"])
    out.to_csv(path("qcew.csv"), index=False)
    return len(out)


# ---------------------------------------------------------------- CMS nursing home staffing
CMS_DATASET = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/4pq5-n9py"


def pick(cols, *needles):
    for c in cols:
        low = c.lower()
        if all(n in low for n in needles):
            return c
    return None


def nursing_homes():
    meta = get(CMS_DATASET).json()
    dist = meta["distribution"][0]
    url = dist.get("downloadURL") or dist.get("data", {}).get("downloadURL")
    df = pd.read_csv(io.StringIO(get(url).text), dtype=str, low_memory=False)
    state = pick(df.columns, "state")
    df = df[df[state] == "VA"]
    wanted = {
        "ccn": ("certification number",),
        "provider_name": ("provider name",),
        "city": ("city",),
        "county": ("county",),
        "certified_beds": ("number of certified beds",),
        "avg_residents": ("average number of residents",),
        "overall_rating": ("overall rating",),
        "rn_hours_per_resident": ("reported rn staffing hours per resident",),
        "total_nurse_hours_per_resident": ("reported total nurse staffing hours per resident",),
        "total_turnover_pct": ("total nursing staff turnover",),
        "rn_turnover_pct": ("registered nurse turnover",),
        "administrators_left": ("administrators who have left",),
    }
    out = pd.DataFrame()
    for name, needles in wanted.items():
        col = pick(df.columns, *needles)
        out[name] = df[col].values if col else None
    if out.empty:
        raise RuntimeError("no Virginia nursing homes in CMS file")
    out["data_issued"] = meta.get("modified") or meta.get("issued")
    out.to_csv(path("nursing_homes.csv"), index=False)
    return len(out)


# ---------------------------------------------------------------- BLS CES: monthly jobs
CES_INDUSTRIES = {
    "00000000": "All industries",
    "65620000": "Health care and social assistance",
    "65621000": "Ambulatory health care",
    "65622000": "Hospitals",
    "65623000": "Nursing and residential care",
    "65624000": "Social assistance",
}


def ces():
    ids, meta = [], {}
    for code, label in CES_INDUSTRIES.items():
        for adj, prefix in (("Seasonally adjusted", "SMS"), ("Not seasonally adjusted", "SMU")):
            sid = f"{prefix}{STATE_FIPS}00000{code}01"
            ids.append(sid)
            meta[sid] = ("Virginia", code, label, adj)
    for code, label in (("00000000", "All industries"), ("65620000", "Health care and social assistance")):
        sid = f"CES{code[:2]}{code[2:]}01"
        ids.append(sid)
        meta[sid] = ("United States", code, label, "Seasonally adjusted")
    this_year = datetime.now(timezone.utc).year
    rows = []
    for sid, data in bls_fetch(ids, this_year - 6, this_year).items():
        area, code, label, adj = meta[sid]
        for d in data:
            if d["period"].startswith("M") and d["period"] != "M13":
                rows.append({"area": area, "industry_code": code, "industry": label, "adjustment": adj,
                             "year": int(d["year"]), "month": int(d["period"][1:]),
                             "employment_thousands": num(d["value"]),
                             "preliminary": any((f or {}).get("code") == "P" for f in d.get("footnotes") or [])})
    if not rows:
        raise RuntimeError("BLS returned no CES values")
    pd.DataFrame(rows).sort_values(["area", "industry_code", "adjustment", "year", "month"]).to_csv(path("ces.csv"), index=False)
    return len(rows)


# ---------------------------------------------------------------- Census ACS: who the workforce is
# Occupation groups are matched on the Census occupation labels, so new code lists still work.
ACS_GROUPS = [
    ("Registered nurses", r"registered nurses"),
    ("Nurse practitioners and midwives", r"nurse practitioners|nurse midwives"),
    ("Licensed practical nurses", r"licensed practical"),
    ("Nursing assistants and orderlies", r"nursing assistants|orderlies"),
    ("Home health and personal care aides", r"home health aides|personal care aides"),
    ("Physicians and surgeons", r"^(?:physicians|surgeons)|other physicians"),
    ("Physician assistants", r"physician assistants"),
    ("Pharmacists and pharmacy technicians", r"pharmacists|pharmacy technicians"),
    ("Dentists, hygienists and dental assistants", r"dentists|dental hygienists|dental assistants"),
    ("Therapists", r"therapists"),
    ("Behavioral health workers", r"psychologists|substance abuse|mental health|healthcare social workers"),
    ("Medical assistants", r"^medical assistants"),
    ("EMTs and paramedics", r"emergency medical|paramedics"),
]
AGE_BANDS = [(16, 24, "Under 25"), (25, 34, "25-34"), (35, 44, "35-44"), (45, 54, "45-54"),
             (55, 64, "55-64"), (65, 200, "65+")]


def census_get(url, params):
    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        raise RuntimeError("needs the CENSUS_API_KEY repository secret")
    r = requests.get(url, params=list(params) + [("key", key)], headers=UA, timeout=300)
    if r.status_code == 204 or r.status_code == 404 or not r.text.strip():
        return None
    if r.status_code != 200 or not r.text.lstrip().startswith(("[", "{")):
        raise RuntimeError(f"Census API {r.status_code}: {r.text[:200]}")
    return r.json()


def acs_people():
    import re
    this_year = datetime.now(timezone.utc).year
    for year in range(this_year - 1, this_year - 5, -1):
        base = f"https://api.census.gov/data/{year}/acs/acs1/pums"
        j = census_get(base, [("get", "PWGTP,AGEP,SEX,RAC1P,HISP,NATIVITY,OCCP,ESR"), ("for", f"state:{STATE_FIPS}")])
        if j:
            break
    else:
        raise RuntimeError("no ACS 1-year microdata found for the last four years")
    labels = requests.get(f"{base}/variables/OCCP.json", headers=UA, timeout=120).json()["values"]["item"]
    df = pd.DataFrame(j[1:], columns=j[0])
    for c in ["PWGTP", "AGEP", "SEX", "RAC1P", "ESR"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["ESR"].isin([1, 2, 4, 5]) & (df["AGEP"] >= 16)].copy()  # employed civilians and armed forces
    df["label"] = df["OCCP"].map(lambda c: labels.get(str(c), labels.get(str(c).zfill(4), "")))
    df["clean"] = df["label"].str.replace(r"^[A-Z]{3}-", "", regex=True).str.strip().str.lower()
    df["health"] = df["label"].str.match(r"^(MED|HLS)-") | df["clean"].str.contains(
        r"psychologists|substance abuse|mental health|healthcare social workers")
    hisp = pd.to_numeric(df["HISP"], errors="coerce") != 1
    race = df["RAC1P"].map({1: "White", 2: "Black", 6: "Asian"}).fillna("Other or multiracial")
    df["race"] = race.where(~hisp, "Hispanic")
    df["band"] = pd.cut(df["AGEP"], [b[0] - 1 for b in AGE_BANDS] + [200], labels=[b[2] for b in AGE_BANDS])

    groups = [("All Virginia workers", df.index == df.index), ("All health care workers", df["health"])]
    for name, pat in ACS_GROUPS:
        groups.append((name, df["clean"].str.contains(pat, regex=True) & df["health"]))
    prof, ages = [], []
    for name, mask in groups:
        g = df[mask]
        if len(g) < 60:
            continue  # too few survey responses to report
        w = g["PWGTP"]
        tot = w.sum()
        srt = g.sort_values("AGEP")
        median_age = float(srt["AGEP"][srt["PWGTP"].cumsum() >= tot / 2].iloc[0])
        row = {"group": name, "year": year, "records": len(g), "workers": round(tot),
               "median_age": median_age,
               "share_55_plus": w[g["AGEP"] >= 55].sum() / tot,
               "share_65_plus": w[g["AGEP"] >= 65].sum() / tot,
               "share_female": w[g["SEX"] == 2].sum() / tot,
               "share_foreign_born": w[g["NATIVITY"] == "2"].sum() / tot}
        for r_ in ["White", "Black", "Hispanic", "Asian", "Other or multiracial"]:
            row["share_" + r_.lower().replace(" ", "_")] = w[g["race"] == r_].sum() / tot
        prof.append(row)
        for b in [b[2] for b in AGE_BANDS]:
            ages.append({"group": name, "year": year, "age": b, "share": w[g["band"] == b].sum() / tot})
    pd.DataFrame(prof).to_csv(path("acs_profile.csv"), index=False)
    pd.DataFrame(ages).to_csv(path("acs_ages.csv"), index=False)
    return len(prof)


def acs_localities():
    import re
    this_year = datetime.now(timezone.utc).year
    for year in range(this_year - 1, this_year - 5, -1):
        base = f"https://api.census.gov/data/{year}/acs/acs5"
        j = census_get(base, [("get", "group(C24010)"), ("for", "county:*"), ("in", f"state:{STATE_FIPS}")])
        if j:
            pop = census_get(base, [("get", "NAME,B01003_001E"), ("for", "county:*"), ("in", f"state:{STATE_FIPS}")])
            break
    else:
        raise RuntimeError("no ACS 5-year county tables found for the last four years")
    meta = requests.get(f"{base}/groups/C24010.json", headers=UA, timeout=120).json()["variables"]
    want = {"practitioners": [], "support": []}
    for var, m in meta.items():
        if not var.endswith("E"):
            continue
        last = m["label"].rstrip(":").split("!!")[-1].strip().rstrip(":").lower()
        if last == "healthcare practitioners and technical occupations":
            want["practitioners"].append(var)
        elif last == "healthcare support occupations":
            want["support"].append(var)
    if not want["practitioners"] or not want["support"]:
        raise RuntimeError("could not find the health occupation lines in table C24010")
    df = pd.DataFrame(j[1:], columns=j[0])
    df = df.loc[:, ~df.columns.duplicated()].drop(columns=["NAME"], errors="ignore")
    p_ = pd.DataFrame(pop[1:], columns=pop[0])[["NAME", "B01003_001E", "county"]]
    df = df.merge(p_, on="county")
    cols = want["practitioners"] + want["support"] + ["C24010_001E", "B01003_001E"]
    df[cols] = df[cols].apply(pd.to_numeric, errors="coerce")
    out = pd.DataFrame({
        "fips": df["state"] + df["county"],
        "locality": df["NAME"].str.replace(", Virginia", "", regex=False),
        "year": year,
        "population": df["B01003_001E"],
        "employed_residents": df["C24010_001E"],
        "health_practitioners": df[want["practitioners"]].sum(axis=1),
        "health_support": df[want["support"]].sum(axis=1),
    })
    out["health_workers"] = out["health_practitioners"] + out["health_support"]
    out["per_1000_residents"] = out["health_workers"] / out["population"] * 1000
    out["share_of_employed"] = out["health_workers"] / out["employed_residents"]
    out.sort_values("fips").to_csv(path("acs_localities.csv"), index=False)
    return len(out)


# ---------------------------------------------------------------- HRSA workforce projections
HRSA_PAGES = ["https://data.hrsa.gov/topics/health-workforce/workforce-projections",
              "https://data.hrsa.gov/data/download"]


def hrsa_projections():
    import re
    from urllib.parse import urljoin
    link, seen = None, []
    for page in HRSA_PAGES:
        try:
            html = get(page).text
        except Exception as e:
            seen.append(f"{page}: {e}")
            continue
        hrefs = re.findall(r'href="([^"]+?\.xlsx[^"]*)"', html, flags=re.I)
        seen.append(f"{page}: {len(hrefs)} xlsx links {hrefs[:6]}")
        hits = [h for h in hrefs if re.search(r"proj", h, re.I)]
        if hits:
            link = urljoin(page, hits[0].replace("&amp;", "&"))
            break
    if not link:
        raise RuntimeError("projections file link not found. " + " | ".join(seen)[:250])
    book = pd.read_excel(io.BytesIO(get(link).content), sheet_name=None, header=None)
    frames = []
    for sheet, raw in book.items():
        # find the header row: the first row that names a state/geography column
        hdr = None
        for i in range(min(30, len(raw))):
            vals = [str(v).strip().lower() for v in raw.iloc[i].tolist()]
            if any(v in ("state", "geography", "state name", "geography name") for v in vals):
                hdr = i
                break
        if hdr is None:
            continue
        df = raw.iloc[hdr + 1:].copy()
        df.columns = [str(c).strip() for c in raw.iloc[hdr].tolist()]
        geo = next(c for c in df.columns if c.strip().lower() in ("state", "geography", "state name", "geography name"))
        df = df[df[geo].astype(str).str.strip().isin(["Virginia", "United States", "National", "US"])]
        if len(df):
            df.insert(0, "sheet", sheet)
            frames.append(df)
    if not frames:
        raise RuntimeError(f"no Virginia rows found in {link} sheets {list(book)[:8]}")
    out = pd.concat(frames, ignore_index=True)
    out = out.loc[:, [c for c in out.columns if c and c.lower() != "nan"]].dropna(axis=1, how="all")
    # Keep the long definition text in its own small file so the main table stays light for phones.
    defs = [c for c in out.columns if c.lower().endswith("definition")]
    if "Profession" in out.columns and defs:
        out[["Profession", *defs]].drop_duplicates("Profession").to_csv(path("hrsa_projection_definitions.csv"), index=False)
        out = out.drop(columns=defs)
    out.to_csv(path("hrsa_projections.csv"), index=False)
    return len(out)


# ---------------------------------------------------------------- Virginia vs neighbor states
NEIGHBORS = {"51": "Virginia", "24": "Maryland", "11": "District of Columbia", "37": "North Carolina",
             "47": "Tennessee", "21": "Kentucky", "54": "West Virginia"}
RUN_FETCHED = set()  # sources fetched in this run (BLS allows few requests a day without a key)


class Deferred(Exception):
    """A source chose to wait for another night; not a failure."""


def oews_states():
    if not os.environ.get("BLS_API_KEY") and RUN_FETCHED & {"oews", "oews_metro"}:
        raise Deferred("waiting a night so BLS's daily request limit isn't exceeded")
    ids, meta = [], {}
    for fips, state in NEIGHBORS.items():
        for occ in OCCUPATIONS:
            for dt, col in (("13", "annual_median_wage"), ("16", "per_1000_jobs")):
                sid = f"OEUS{fips}00000000000{occ}{dt}"
                ids.append(sid)
                meta[sid] = (occ, fips, state, col)
    rows = {}
    for sid, data in bls_fetch(ids).items():
        occ, fips, state, col = meta[sid]
        r = rows.setdefault((occ, fips), {"soc": f"{occ[:2]}-{occ[2:]}", "occupation": OCCUPATIONS[occ],
                                          "fips": fips, "state": state, "year": data[0]["year"]})
        r[col] = num(data[0]["value"])
    if len({k[1] for k in rows}) < 5:
        raise RuntimeError("BLS returned too few states")
    pd.DataFrame(rows.values()).to_csv(path("oews_states.csv"), index=False)
    return len(rows)


J2J = "https://lehd.ces.census.gov/data/j2j/latest_release/va/j2jod/"


def j2j():
    """Census job-to-job flows: health care workers moving between Virginia and other states."""
    version = get(J2J + "version_j2jod.txt").text.strip()
    raw = get(J2J + "j2jod_va_d_f_gs_ns_oslp_u.csv.gz").content
    keep = []
    totals = dict(periodicity="Q", seasonadj="U", geo_level="S", geo_level_orig="S", ownercode="A00", sex="0",
                  agegrp="A00", race="A0", ethnicity="A0", education="E0", firmage="0", firmsize="0", industry="62")
    for chunk in pd.read_csv(io.BytesIO(raw), compression="gzip", dtype=str, chunksize=250_000):
        m = pd.Series(True, index=chunk.index)
        for c, v in totals.items():
            if c in chunk:
                m &= chunk[c] == v
        m &= chunk["industry_orig"].isin(["62", "00"])
        keep.append(chunk[m])
    df = pd.concat(keep, ignore_index=True)
    if df.empty:
        raise RuntimeError("no health care flows found in the Census file")
    for c in ["EE", "AQHire", "EESEarn_Orig", "EESEarn_Dest"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    out = pd.DataFrame({
        "year": df["year"].astype(int), "quarter": df["quarter"].astype(int),
        "from_fips": df["geography_orig"].str.zfill(2), "to_fips": df["geography"].str.zfill(2),
        "from_industry": df["industry_orig"].map({"62": "Health care and social assistance", "00": "Any industry"}),
        "direct_moves": df["EE"], "moves_after_short_break": df["AQHire"],
        "earnings_before": df["EESEarn_Orig"], "earnings_after": df["EESEarn_Dest"],
    })
    out["moves"] = out["direct_moves"].fillna(0) + out["moves_after_short_break"].fillna(0)
    out = out[(out["from_fips"] == "51") | (out["to_fips"] == "51")]
    out = out[out["year"] >= out["year"].max() - 6].sort_values(["year", "quarter", "from_fips", "to_fips"])
    out.to_csv(path("j2j_flows.csv"), index=False)
    json.dump({"release": version}, open(path("j2j_meta.json"), "w"))
    return len(out)


# ---------------------------------------------------------------- IPEDS: the training pipeline
IPEDS = "https://nces.ed.gov/ipeds/datacenter/data/"
# Plain-language program groups, matched on the start of the CIP code (longest match wins).
CIP_GROUPS = [
    ("51.0912", "Physician assistants"),
    ("51.38", "Registered nursing"), ("51.39", "Practical nursing and nursing assistants"),
    ("51.12", "Medicine (MD and DO)"), ("51.19", "Medicine (MD and DO)"),
    ("51.04", "Dentistry"), ("51.05", "Dentistry"), ("51.06", "Dental hygiene and assisting"),
    ("51.20", "Pharmacy"), ("51.23", "Therapy and rehabilitation"), ("51.02", "Therapy and rehabilitation"),
    ("51.15", "Behavioral health"), ("51.08", "Medical assisting and health aides"),
    ("51.26", "Medical assisting and health aides"), ("51.09", "Imaging, surgical and emergency care"),
    ("51.10", "Clinical laboratory science"), ("51.07", "Health administration and records"),
    ("51.27", "Health administration and records"), ("51.22", "Public health"),
]
CIP_SKIP = ("51.11", "51.24", "51.25")  # pre-health preparatory and veterinary programs
AWARD_LEVELS = {"1": "Certificate", "2": "Certificate", "4": "Certificate", "20": "Certificate", "21": "Certificate",
                "3": "Associate degree", "5": "Bachelor's degree", "6": "Graduate certificate",
                "8": "Graduate certificate", "7": "Master's degree", "17": "Doctorate", "18": "Doctorate",
                "19": "Doctorate"}
CONTROL = {"1": "Public", "2": "Private nonprofit", "3": "Private for-profit"}


def ipeds_csv(name):
    import zipfile
    r = requests.get(IPEDS + name + ".zip", headers=UA, timeout=300)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    files = [n for n in z.namelist() if n.lower().endswith(".csv")]
    files.sort(key=lambda n: ("_rv" not in n.lower(), n))  # prefer the revised file when there is one
    df = pd.read_csv(z.open(files[0]), dtype=str, encoding="latin-1")
    df.columns = [c.replace("ï»¿", "").replace("﻿", "").strip().upper() for c in df.columns]
    return df


def cip_group(cip):
    if not cip.startswith("51.") or cip.startswith(CIP_SKIP):
        return None
    best = max((k for k, _ in CIP_GROUPS if cip.startswith(k)), key=len, default=None)
    return dict(CIP_GROUPS)[best] if best else "Other health programs"


def ipeds():
    this_year = datetime.now(timezone.utc).year
    frames, hd = [], None
    for year in range(this_year, this_year - 12, -1):
        c = ipeds_csv(f"C{year}_A")
        if c is None:
            continue
        if hd is None:
            hd = ipeds_csv(f"HD{year}")
            if hd is not None:
                hd = hd[hd["STABBR"] == "VA"]
        for col in ("MAJORNUM", "AWLEVEL"):  # older files pad codes ("03"), newer ones don't
            c[col] = pd.to_numeric(c[col], errors="coerce").astype("Int64").astype(str)
        c["CIPCODE"] = c["CIPCODE"].str.strip()
        c = c[(c["MAJORNUM"] == "1") & c["CIPCODE"].str.startswith("51.")].copy()
        c["year"] = year
        frames.append(c)
        if len(frames) == 6:
            break
    if not frames or hd is None:
        raise RuntimeError("no IPEDS completions files found")
    c = pd.concat(frames, ignore_index=True)
    c = c[c["UNITID"].isin(hd["UNITID"])]
    c["program_group"] = c["CIPCODE"].map(cip_group)
    c["award_level"] = c["AWLEVEL"].map(AWARD_LEVELS)
    c["graduates"] = pd.to_numeric(c["CTOTALT"], errors="coerce").fillna(0)
    c = c.dropna(subset=["program_group", "award_level"])
    g = (c.groupby(["year", "UNITID", "program_group", "award_level"], as_index=False)["graduates"].sum())
    hd = hd.assign(control=hd["CONTROL"].map(CONTROL))
    g = g.merge(hd[["UNITID", "INSTNM", "CITY", "COUNTYCD", "control"]], on="UNITID", how="left")
    g = g.rename(columns={"UNITID": "unitid", "INSTNM": "institution", "CITY": "city", "COUNTYCD": "county_fips"})
    g["school_year"] = (g["year"] - 1).astype(str) + "-" + g["year"].astype(str).str[-2:]
    g = g[g["graduates"] > 0].sort_values(["year", "program_group", "institution"])
    g.to_csv(path("ipeds_completions.csv"), index=False)
    return len(g)


# ---------------------------------------------------------------- Indeed Hiring Lab job postings
INDEED = "https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/master/US/"
INDEED_SECTORS = ["Nursing", "Physicians & Surgeons", "Personal Care & Home Health", "Therapy", "Pharmacy",
                  "Dental", "Medical Technician", "Medical Information"]
INDEED_STATES = {"VA": "Virginia", "MD": "Maryland", "DC": "District of Columbia", "NC": "North Carolina",
                 "TN": "Tennessee", "KY": "Kentucky", "WV": "West Virginia"}


def weekly(df, by):
    """Keep one reading a week (Indeed's index is already a 7-day average)."""
    df["date"] = pd.to_datetime(df["date"])
    last = df["date"].max()
    return df[(last - df["date"]).dt.days % 7 == 0].sort_values([by, "date"])


def indeed():
    s = pd.read_csv(io.StringIO(get(INDEED + "job_postings_by_sector_US.csv").text))
    s = s[(s["variable"] == "total postings") & s["display_name"].isin(INDEED_SECTORS)]
    s = s.rename(columns={"display_name": "series", "indeed_job_postings_index": "index"})[["date", "series", "index"]]
    a = pd.read_csv(io.StringIO(get(INDEED + "aggregate_job_postings_US.csv").text))
    a = a[a["variable"] == "total postings"].rename(columns={"indeed_job_postings_index_SA": "index"})
    a = a.assign(series="All jobs")[["date", "series", "index"]]
    sectors = weekly(pd.concat([a, s], ignore_index=True), "series")
    if sectors["series"].nunique() < 5:
        raise RuntimeError("Indeed sector file is missing health sectors")
    st = pd.read_csv(io.StringIO(get(INDEED + "state_job_postings_us.csv").text))
    st["state"] = st["state"].str.upper()
    st = st[st["state"].isin(INDEED_STATES)].assign(area=lambda d: d["state"].map(INDEED_STATES), kind="State")
    mt = pd.read_csv(io.StringIO(get(INDEED + "metro_job_postings_us.csv").text), dtype={"cbsa_code": str})
    mt = mt[mt["metro"].str.contains(r"\bVA\b", regex=True)].assign(area=lambda d: d["metro"], kind="Metro area")
    regions = pd.concat([st[["date", "area", "kind", "indeed_job_postings_index"]],
                         mt[["date", "area", "kind", "indeed_job_postings_index"]]], ignore_index=True)
    regions = weekly(regions.rename(columns={"indeed_job_postings_index": "index"}), "area")
    for d in (sectors, regions):
        d["date"] = d["date"].dt.strftime("%Y-%m-%d")
    sectors.to_csv(path("indeed_sectors.csv"), index=False)
    regions.to_csv(path("indeed_regions.csv"), index=False)
    return len(sectors) + len(regions)


# ---------------------------------------------------------------- NPPES: where clinicians practice
NPPES = "https://download.cms.gov/nppes/"
PLACE_COUNTY = "https://www2.census.gov/geo/docs/reference/codes2020/national_place_by_county2020.txt"
ZCTA_COUNTY = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt"
# Primary taxonomy code prefixes (longest match wins). Nurses (RN, LPN) are left out: many have no NPI.
TAXONOMY_GROUPS = [
    ("207Q", "Primary care physicians"), ("207R00000X", "Primary care physicians"),
    ("207RG0300X", "Primary care physicians"), ("208000000X", "Primary care physicians"),
    ("208D", "Primary care physicians"), ("2084P08", "Psychiatrists"), ("207V", "OB-GYNs"),
    ("207", "Other physicians"), ("208", "Other physicians"),
    ("363L", "Nurse practitioners"), ("363A", "Physician assistants"),
    ("367", "Nurse anesthetists and midwives"), ("1223", "Dentists"),
    ("1835", "Pharmacists"), ("103T", "Psychologists"), ("101Y", "Counselors and therapists (behavioral)"),
    ("106H", "Counselors and therapists (behavioral)"), ("1041", "Social workers"),
    ("2251", "Physical therapists"), ("225X", "Occupational therapists"), ("235Z", "Speech-language pathologists"),
]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def nppes_url():
    now = datetime.now(timezone.utc)
    for back in range(0, 4):
        y, m = now.year, now.month - back
        while m < 1:
            m, y = m + 12, y - 1
        for suf in ("_V2", ""):
            name = f"NPPES_Data_Dissemination_{MONTHS[m - 1]}_{y}{suf}.zip"
            r = requests.head(NPPES + name, headers=UA, timeout=60, allow_redirects=True)
            if r.status_code == 200:
                return name, f"{MONTHS[m - 1]} {y}"
    raise RuntimeError("no NPPES monthly file found for the last four months")


def taxonomy_group(code):
    code = code or ""
    best = max((k for k, _ in TAXONOMY_GROUPS if code.startswith(k)), key=len, default=None)
    return dict(TAXONOMY_GROUPS)[best] if best else None


def nppes():
    import tempfile, zipfile
    name, label = nppes_url()
    meta_path = path("npi_meta.json")
    if os.path.exists(meta_path) and json.load(open(meta_path)).get("file") == name and \
            json.load(open(meta_path)).get("schema") == WEEKLY["nppes"] and os.path.exists(path("npi_county.csv")):
        return len(pd.read_csv(path("npi_county.csv")))  # this month's file is already in
    tmp = os.path.join(tempfile.gettempdir(), name)
    with requests.get(NPPES + name, headers=UA, timeout=600, stream=True) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for block in r.iter_content(1 << 22):
                f.write(block)
    z = zipfile.ZipFile(tmp)
    main_csv = [n for n in z.namelist() if n.lower().startswith("npidata_pfile") and "fileheader" not in n.lower()][0]
    state_col = "Provider Business Practice Location Address State Name"
    zip_col = "Provider Business Practice Location Address Postal Code"
    city_col = "Provider Business Practice Location Address City Name"
    base = {"NPI", "Entity Type Code", state_col, zip_col, city_col, "NPI Deactivation Date", "NPI Reactivation Date"}
    want = lambda c: c in base or c.startswith(("Healthcare Provider Taxonomy Code_", "Healthcare Provider Primary Taxonomy Switch_"))
    rows = []
    for chunk in pd.read_csv(z.open(main_csv), dtype=str, usecols=want, chunksize=250_000):
        chunk = chunk[(chunk["Entity Type Code"] == "1") & (chunk[state_col] == "VA")]
        active = chunk["NPI Deactivation Date"].isna() | chunk["NPI Reactivation Date"].notna()
        chunk = chunk[active]
        if chunk.empty:
            continue
        primary = chunk["Healthcare Provider Taxonomy Code_1"].copy()
        for i in range(15, 0, -1):
            sw, code = f"Healthcare Provider Primary Taxonomy Switch_{i}", f"Healthcare Provider Taxonomy Code_{i}"
            if sw in chunk:
                primary = primary.where(chunk[sw] != "Y", chunk[code])
        rows.append(pd.DataFrame({"zip": chunk[zip_col].str[:5], "city": chunk[city_col].fillna("").str.upper().str.strip(),
                                 "taxonomy": primary}))
    os.remove(tmp)
    df = pd.concat(rows, ignore_index=True)
    df["group"] = df["taxonomy"].map(taxonomy_group)
    df = df.dropna(subset=["group"])
    xw = pd.read_csv(io.StringIO(get(ZCTA_COUNTY).text), sep="|", dtype=str)
    xw["land"] = pd.to_numeric(xw["AREALAND_PART"], errors="coerce")
    xw = xw.dropna(subset=["GEOID_ZCTA5_20", "GEOID_COUNTY_20"]).sort_values("land", ascending=False)
    zip_county = xw.drop_duplicates("GEOID_ZCTA5_20").set_index("GEOID_ZCTA5_20")["GEOID_COUNTY_20"]
    df["fips"] = df["zip"].map(zip_county)
    # A ZIP code can cross county lines. When the address names a town that lies in one of the
    # ZIP code's counties, use that county (largest land area alone puts most city and town practices
    # in the surrounding county).
    va = xw[xw["GEOID_COUNTY_20"].str.startswith("51")]
    land = {(z, c): l for z, c, l in zip(va["GEOID_ZCTA5_20"], va["GEOID_COUNTY_20"], va["land"])}
    zip_counties = va.groupby("GEOID_ZCTA5_20")["GEOID_COUNTY_20"].apply(set).to_dict()
    place_counties, place_main = {}, {}
    try:  # towns and other places, with the counties they lie in
        pl = pd.read_csv(io.StringIO(get(PLACE_COUNTY).text), sep="|", dtype=str)
        pl.columns = [c.upper() for c in pl.columns]
        # Towns only: independent cities share postal names with the counties around them
        # (a Richmond address can be in Henrico), so those stay with the ZIP code's main county.
        pl = pl[(pl["STATEFP"] == "51") & ~pl["COUNTYNAME"].str.endswith(" city")]
        for pname, st, co in zip(pl["PLACENAME"], pl["STATEFP"], pl["COUNTYFP"]):
            base = re.sub(r" (town|city|CDP)$", "", str(pname)).upper()
            place_counties.setdefault(base, set()).add(st + co)
        # For a town that crosses a county line, find the county where most of its people live.
        key = os.environ.get("CENSUS_API_KEY") or ""
        multi = pl.groupby(["PLACEFP", "PLACENAME"])["COUNTYFP"].nunique()
        for (fp, pname), n in multi[multi > 1].items():
            try:
                rows = requests.get("https://api.census.gov/data/2020/dec/pl", timeout=60, params={
                    "get": "P1_001N", "for": "county (or part):*", "in": ["state:51", f"place:{fp}"],
                    **({"key": key} if key else {})}).json()[1:]
                top = max(rows, key=lambda r: int(r[0]))
                place_main[re.sub(r" (town|city|CDP)$", "", pname).upper()] = "51" + top[-1]
            except Exception:
                pass
    except Exception as e:
        print("  place file not used:", e)
    def pick(z, city):
        cands = zip_counties.get(z, set()) & place_counties.get(city, set())
        if place_main.get(city) in cands:
            return place_main[city]
        return max(cands, key=lambda c: land.get((z, c), 0)) if cands else None
    pairs = {pc: pick(*pc) for pc in set(zip(df["zip"], df["city"]))}
    by_place = pd.Series([pairs[pc] for pc in zip(df["zip"], df["city"])], index=df.index)
    df["fips"] = by_place.fillna(df["fips"])
    matched = df[df["fips"].fillna("").str.startswith("51")]
    county = matched.groupby(["fips", "group"], as_index=False).size().rename(columns={"size": "providers"})
    state = df.groupby("group", as_index=False).size().rename(columns={"size": "providers"})
    county.to_csv(path("npi_county.csv"), index=False)
    state.to_csv(path("npi_state.csv"), index=False)
    json.dump({"file": name, "schema": WEEKLY["nppes"], "month": label, "providers": int(len(df)), "matched_to_locality": int(len(matched))},
              open(meta_path, "w"))
    return len(county)


SOURCES = {"hpsa": hpsa, "oews": oews, "oews_metro": oews_metro, "qcew": qcew, "jolts": jolts,
           "separations": separations, "qwi": qwi, "nursing_homes": nursing_homes,
           "ces": ces, "acs_people": acs_people, "acs_localities": acs_localities,
           "hrsa_projections": hrsa_projections, "oews_states": oews_states, "j2j": j2j, "ipeds": ipeds,
           "indeed": indeed, "nppes": nppes}
# Yearly sources are fetched at most once a week (keeps within BLS's daily limits).
# Bump a schema number when a source's output columns change, to force a fresh fetch.
WEEKLY = {"oews": 2, "oews_metro": 1, "separations": 1, "acs_people": 1, "acs_localities": 1,
          "hrsa_projections": 1, "oews_states": 1, "j2j": 1, "ipeds": 2, "nppes": 6}


def fresh(name, entry):
    if name not in WEEKLY or entry.get("schema") != WEEKLY[name] or entry.get("error"):
        return False
    last = entry.get("last_success")
    if not last:
        return False
    age = datetime.now(timezone.utc) - datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return age < timedelta(days=6)


def main():
    log_path = path("refresh_log.json")
    log = json.load(open(log_path)) if os.path.exists(log_path) else {}
    failures = 0
    only = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else None
    for name, fn in SOURCES.items():
        if only and name not in only:
            continue
        entry = log.get(name, {})
        if fresh(name, entry):
            print(f"{name}: fetched this week, skipped")
            continue
        entry["last_attempt"] = NOW
        try:
            entry["rows"] = fn()
            entry["last_success"] = NOW
            entry["error"] = None
            entry.pop("note", None)
            RUN_FETCHED.add(name)
            if name in WEEKLY:
                entry["schema"] = WEEKLY[name]
            print(f"{name}: ok, {entry['rows']} rows")
        except Deferred as e:
            entry["note"] = str(e)
            print(f"{name}: {e}")
        except Exception as e:  # keep the last good file
            failures += 1
            entry["error"] = f"{type(e).__name__}: {e}"[:300]
            print(f"{name}: FAILED, kept last good file: {entry['error']}", file=sys.stderr)
        log[name] = entry
    json.dump(log, open(log_path, "w"), indent=2)
    return 0 if failures < len(SOURCES) else 1


if __name__ == "__main__":
    sys.exit(main())
