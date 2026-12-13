import requests
UA = {"User-Agent": "va-health-workforce-dashboards"}
for u in ["https://www2.census.gov/geo/docs/maps-data/data/rel2020/place/",
          "https://www2.census.gov/geo/docs/maps-data/data/rel2020/place/tab20_place20_county20_natl.txt",
          "https://www2.census.gov/geo/docs/maps-data/data/rel2020/"]:
    r = requests.get(u, headers=UA, timeout=120); print(u, r.status_code, len(r.content))
    import re
    print("\n".join(sorted(set(re.findall(r'href="([^"?/][^"]*)"', r.text)))[:60]) if r.text.lstrip().startswith("<") else r.text[:600])
    if "natl.txt" in u and r.ok:
        print("\n".join(l for l in r.text.splitlines() if "Farmville" in l))
