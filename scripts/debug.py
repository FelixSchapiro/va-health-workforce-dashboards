import os, requests
key = os.environ.get("CENSUS_API_KEY") or ""
base = "https://api.census.gov/data/2020/dec/pl"
for q in ["for=county%20(or%20part):*&in=state:51%20place:*", "for=county%20(or%20part):*&in=state:51&in=place:27440",
          "for=place%20(or%20part):*&in=state:51%20county:*"]:
    r = requests.get(f"{base}?get=NAME,P1_001N&{q}" + (f"&key={key}" if key else ""), timeout=120)
    print(q, r.status_code, len(r.text)); print(r.text[:300])
    if r.ok: print("\n".join(l for l in r.text.splitlines() if "Farmville" in l))
