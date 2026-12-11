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


SOURCES = {"hpsa": hpsa, "oews": oews, "oews_metro": oews_metro, "qcew": qcew, "jolts": jolts,
           "separations": separations, "qwi": qwi, "nursing_homes": nursing_homes}
# Yearly sources are fetched at most once a week (keeps within BLS's daily limits).
# Bump a schema number when a source's output columns change, to force a fresh fetch.
WEEKLY = {"oews": 2, "oews_metro": 1, "separations": 1}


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
    for name, fn in SOURCES.items():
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
            if name in WEEKLY:
                entry["schema"] = WEEKLY[name]
            print(f"{name}: ok, {entry['rows']} rows")
        except Exception as e:  # keep the last good file
            failures += 1
            entry["error"] = f"{type(e).__name__}: {e}"[:300]
            print(f"{name}: FAILED, kept last good file: {entry['error']}", file=sys.stderr)
        log[name] = entry
    json.dump(log, open(log_path, "w"), indent=2)
    return 0 if failures < len(SOURCES) else 1


if __name__ == "__main__":
    sys.exit(main())
