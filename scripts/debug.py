import io, requests, pandas as pd
UA = {"User-Agent": "va-health-workforce-dashboards"}
pl = requests.get("https://www2.census.gov/geo/docs/reference/codes2020/national_place_by_county2020.txt", headers=UA, timeout=120)
print("place status", pl.status_code, len(pl.text)); print(pl.text[:400])
d = pd.read_csv(io.StringIO(pl.text), sep="|", dtype=str); print(d.columns.tolist())
print(d[d.iloc[:, 0].astype(str).str.contains("51|VA")].head(3).to_string())
print(d[d.apply(lambda r: "Farmville" in " ".join(map(str, r.values)), axis=1)].to_string())
xw = pd.read_csv(io.StringIO(requests.get("https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt", headers=UA, timeout=120).text), sep="|", dtype=str)
print(xw[xw["GEOID_ZCTA5_20"].isin(["23901", "23909"])][["GEOID_ZCTA5_20", "GEOID_COUNTY_20", "NAMELSAD_COUNTY_20", "AREALAND_PART"]].to_string())
