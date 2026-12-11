"""Nightly refresh of the public data behind the Virginia health workforce dashboards.

Each source is fetched on its own. If one fails, its last good file is kept and the
failure is written to src/data/refresh_log.json, so one bad night never breaks the site.
No API keys are needed. Optional: BLS_API_KEY raises BLS's daily limits.
"""
import io
import json
import os
import sys
from datetime import datetime, timezone

import pandas as pd
import requests

DATA = os.path.join(os.path.dirname(__file__), "..", "src", "data")
UA = {"User-Agent": "virginia-health-workforce-dashboards/1.0 (public data refresh)"}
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


def bls_series(ids):
    key = os.environ.get("BLS_API_KEY")
    url = "https://api.bls.gov/publicAPI/" + ("v2" if key else "v1") + "/timeseries/data/"
    size = 50 if key else 25
    out = {}
    for i in range(0, len(ids), size):
        body = {"seriesid": ids[i:i + size]}
        if key:
            body["registrationkey"] = key
        r = requests.post(url, json=body, headers=UA, timeout=120)
        r.raise_for_status()
        j = r.json()
        if j.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError("BLS API: " + "; ".join(j.get("message", [])))
        for s in j["Results"]["series"]:
            if s["data"]:
                d = s["data"][0]
                out[s["seriesID"]] = (d["year"], d["value"])
    return out


def oews():
    ids, meta = [], {}
    for occ in OCCUPATIONS:
        for area, (kind, code) in AREAS.items():
            for dt in DATATYPES:
                sid = f"OEU{kind}{code}000000{occ}{dt}"
                ids.append(sid)
                meta[sid] = (occ, area, dt)
    values = bls_series(ids)
    rows = {}
    for sid, (year, value) in values.items():
        occ, area, dt = meta[sid]
        r = rows.setdefault((occ, area), {"soc": f"{occ[:2]}-{occ[2:]}", "occupation": OCCUPATIONS[occ], "area": area, "year": year})
        try:
            r[DATATYPES[dt]] = float(value.replace(",", ""))
        except ValueError:
            r[DATATYPES[dt]] = None  # suppressed or not published
    if not rows:
        raise RuntimeError("BLS returned no OEWS values")
    pd.DataFrame(rows.values()).to_csv(path("oews.csv"), index=False)
    return len(rows)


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


SOURCES = {"hpsa": hpsa, "oews": oews, "qcew": qcew, "nursing_homes": nursing_homes}


def main():
    log_path = path("refresh_log.json")
    log = json.load(open(log_path)) if os.path.exists(log_path) else {}
    failures = 0
    for name, fn in SOURCES.items():
        entry = log.get(name, {})
        entry["last_attempt"] = NOW
        try:
            entry["rows"] = fn()
            entry["last_success"] = NOW
            entry["error"] = None
            entry.pop("note", None)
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
