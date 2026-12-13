---
title: Providers by county
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
import {areasFrom} from "./components/areas.js";
import * as topojson from "npm:topojson-client";
const counts = FileAttachment("data/npi_county.csv").csv({typed: true});
const state = FileAttachment("data/npi_state.csv").csv({typed: true});
const meta = FileAttachment("data/npi_meta.json").json();
const localities = FileAttachment("data/acs_localities.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
const us = fetch(import.meta.resolve("npm:us-atlas/counties-10m.json")).then((r) => r.json());
```

# Where do Virginia's clinicians practice?

```js
display(asOf(log, "nppes"));
const f0 = d3.format(",.0f"), f1 = d3.format(",.1f");
const areas = areasFrom(localities);
const totalPop = d3.sum(areas, (d) => d.population);
const groups = [...state].sort((a, b) => b.providers - a.providers);
const countOf = d3.rollup(counts, (v) => d3.sum(v, (d) => d.providers), (d) => d.group, (d) => String(d.fips).padStart(5, "0"));
const rateFor = (group) => areas.map((a) => {
  const n = d3.sum(a.members, (f) => countOf.get(group)?.get(f) ?? 0);
  return {fips: a.id, members: a.members, locality: a.name, population: a.population, providers: n, rate: a.population ? n / a.population * 10000 : null};
});
const pc = rateFor("Primary care physicians");
const pcState = d3.sum(pc, (d) => d.providers) / totalPop * 10000;
const pcNone = pc.filter((d) => d.providers === 0);
const pcLow = pc.filter((d) => d.population >= 10000 && d.providers > 0).sort((a, b) => a.rate - b.rate);
```

```js
display(meta?.providers ? html`<p class="lede"><b>${f0(meta.providers)}</b> physicians, nurse practitioners, physician assistants, dentists, pharmacists, therapists and behavioral health clinicians list a Virginia practice address in the ${meta.month} national provider file. Statewide there are <b>${f1(pcState)}</b> primary care physicians for every 10,000 residents${pcLow.length ? html`, but only ${f1(pcLow[0].rate)} in ${pcLow[0].locality}` : ""}${pcNone.length ? html`, and <b>${pcNone.length}</b> areas have none listed at all` : ""}.</p>` : empty());
```

```js
const group = view(Inputs.select(groups.map((d) => d.group), {label: "Clinician type", value: "Primary care physicians"}));
```

```js
const rates = rateFor(group);
const byFips = new Map(rates.flatMap((d) => d.members.map((f) => [f, d])));
const stateRate = d3.sum(rates, (d) => d.providers) / totalPop * 10000;
const vaGeo = topojson.feature(us, {type: "GeometryCollection", geometries: us.objects.counties.geometries.filter((g) => String(g.id).startsWith("51"))});
const none = rates.filter((d) => d.providers === 0).sort((a, b) => b.population - a.population);
const lowest = rates.filter((d) => d.population >= 10000 && d.providers > 0).sort((a, b) => a.rate - b.rate).slice(0, 12);
```

<div class="card">
  <h2>${group} per 10,000 residents</h2>
  <h3>By county of practice address, with independent cities counted together with the county around them where their addresses overlap. Statewide: ${f1(stateRate)} per 10,000. Gray means none listed.</h3>
  ${rates.length ? resize((width) => Plot.plot({
    width, height: Math.min(560, Math.round(width * 0.48)),
    projection: {type: "mercator", domain: vaGeo},
    color: {type: "quantile", n: 5, scheme: "blues", label: `${group} per 10,000 residents`, legend: true, tickFormat: ".1f"},
    marks: [
      Plot.geo(vaGeo, {fill: (f) => { const d = byFips.get(String(f.id)); return d && d.providers > 0 ? d.rate : null; }, stroke: "var(--theme-background)", strokeWidth: 0.5,
        title: (f) => { const d = byFips.get(String(f.id)); return d ? `${d.locality}\n${f0(d.providers)} ${group.toLowerCase()}\n${f1(d.rate)} per 10,000 residents` : f.properties.name; }, tip: true}),
      Plot.geo(vaGeo.features.filter((f) => byFips.get(String(f.id))?.providers === 0), {fill: "var(--theme-foreground-faintest)", stroke: "var(--theme-background)", strokeWidth: 0.5})
    ]
  })) : empty()}
</div>

<div class="card">
  <h2>Fewest per resident</h2>
  <h3>${group}, areas with 10,000 or more residents and at least one listed. Dashed line is the statewide rate.</h3>
  ${lowest.length ? resize((width) => { const narrow = width < 640; return Plot.plot({
    width, height: (narrow ? 40 : 26) * lowest.length + 40,
    marginLeft: narrow ? 8 : 300, marginRight: 60, marginTop: narrow ? 18 : 10,
    x: {label: "Per 10,000 residents", grid: true, ticks: 4},
    y: {label: null, domain: lowest.map((d) => d.locality), axis: narrow ? null : "left"},
    marks: [
      narrow ? Plot.text(lowest, {y: "locality", text: (d) => `${d.locality} (${f0(d.providers)})`, frameAnchor: "left", textAnchor: "start", dy: -13, fontSize: 12, fill: "currentColor"}) : null,
      Plot.barX(lowest, {y: "locality", x: "rate", fill: "var(--theme-red)", fillOpacity: 0.8, insetTop: narrow ? 12 : 4, insetBottom: narrow ? 10 : 4}),
      Plot.text(lowest, {y: "locality", x: "rate", text: (d) => f1(d.rate), textAnchor: "start", dx: 4, dy: narrow ? 1 : 0, fontSize: 11, fill: "currentColor"}),
      Plot.ruleX([stateRate], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "4,3"})
    ]
  }); }) : empty()}
  ${none.length ? html`<p class="sub"><b>None listed (${none.length}):</b> ${none.map((d) => `${d.locality} (${f0(d.population)} residents)`).join(", ")}.</p>` : ""}
</div>

<div class="card">
  <h2>Clinicians with a Virginia practice address</h2>
  <h3>${meta?.month ?? ""} provider file, by main specialty</h3>
  ${groups.length ? resize((width) => { const narrow = width < 640; return Plot.plot({
    width, height: (narrow ? 40 : 26) * groups.length + 40,
    marginLeft: narrow ? 8 : 260, marginRight: 70, marginTop: narrow ? 18 : 10,
    x: {label: "Clinicians", grid: true, ticks: 4},
    y: {label: null, domain: groups.map((d) => d.group), axis: narrow ? null : "left"},
    marks: [
      narrow ? Plot.text(groups, {y: "group", text: "group", frameAnchor: "left", textAnchor: "start", dy: -13, fontSize: 12, fill: "currentColor"}) : null,
      Plot.barX(groups, {y: "group", x: "providers", fill: (d) => d.group === group ? "var(--theme-foreground-focus)" : "var(--theme-foreground-faint)", insetTop: narrow ? 12 : 4, insetBottom: narrow ? 10 : 4}),
      Plot.text(groups, {y: "group", x: "providers", text: (d) => f0(d.providers), textAnchor: "start", dx: 4, dy: narrow ? 1 : 0, fontSize: 11, fill: "currentColor"}),
      Plot.ruleX([0])
    ]
  }); }) : empty()}
</div>

Sources: the Centers for Medicare & Medicaid Services National Plan and Provider Enumeration System monthly file of National Provider Identifiers (NPIs), with Census five-year population estimates and the Census ZIP code to county relationship file. Each clinician is counted once, at the practice address and main specialty they report, with each ZIP code placed in the county or city that holds most of its land, unless the address names a town in another of the ZIP code's counties (a town that crosses a county line goes to the county where most of its residents live). Where an independent city and the county around it share mailing addresses, such as Williamsburg and James City County, they are shown as one area, following the Bureau of Economic Analysis. Clinicians update their own records, so some listed addresses are out of date, some clinicians work at more than one site, and some no longer see patients. Registered and practical nurses and dental hygienists are left out because many do not have an NPI. Places that host hospitals often show high rates because their clinicians also serve the places around them.
