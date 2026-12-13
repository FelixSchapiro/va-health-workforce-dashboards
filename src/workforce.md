---
title: Who the workforce is
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
import * as topojson from "npm:topojson-client";
const profile = FileAttachment("data/acs_profile.csv").csv({typed: true});
const ages = FileAttachment("data/acs_ages.csv").csv({typed: true});
const localities = FileAttachment("data/acs_localities.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
const us = fetch(import.meta.resolve("npm:us-atlas/counties-10m.json")).then((r) => r.json());
```

# Who works in Virginia health care?

```js
display(asOf(log, "acs_people"));
const fPct = d3.format(".0%"), f0 = d3.format(",.0f");
const ALL = "All Virginia workers", HC = "All health care workers";
const prof = new Map(profile.map((d) => [d.group, d]));
const all = prof.get(ALL), hc = prof.get(HC);
const occs = profile.filter((d) => d.group !== ALL && d.group !== HC);
const order = [HC, ...occs.sort((a, b) => b.share_55_plus - a.share_55_plus).map((d) => d.group), ALL];
const year = all?.year ?? hc?.year;
const oldest = occs[0];
```

```js
display(hc && all ? html`<p class="lede">About <b>${f0(hc.workers)}</b> Virginians worked in health care occupations in ${year}. <b>${fPct(hc.share_female)}</b> are women, against ${fPct(all.share_female)} of all workers. <b>${fPct(hc.share_55_plus)}</b> are 55 or older${oldest ? html`, rising to <b>${fPct(oldest.share_55_plus)}</b> among ${oldest.group.toLowerCase()}` : ""}, the people most likely to retire in the next ten years.</p>` : empty());
```

<div class="card">
  <h2>Age of the workforce</h2>
  <h3>Share of workers in each age band, ${year ?? ""}. Groups ordered by share aged 55 and older.</h3>
  ${(() => {
    const AGE_ORDER = ["Under 25", "25-34", "35-44", "45-54", "55-64", "65+"];
    const data = ages.filter((d) => order.includes(d.group));
    if (!data.length) return empty();
    return resize((width) => { const narrow = width < 640; return Plot.plot({
      width, height: (narrow ? 46 : 30) * order.length + 70,
      marginLeft: narrow ? 8 : 280, marginRight: 16, marginTop: narrow ? 18 : 10,
      x: {label: null, tickFormat: ".0%", axis: "top", ticks: narrow ? 4 : 10},
      y: {label: null, domain: order, axis: narrow ? null : "left", tickFormat: (g) => g === HC || g === ALL ? g.toUpperCase() : g},
      color: {legend: true, domain: AGE_ORDER, scheme: "blues"},
      marks: [
        narrow ? Plot.text(order, {y: (d) => d, text: (d) => d === HC || d === ALL ? d.toUpperCase() : d, frameAnchor: "left", textAnchor: "start", dy: -15, fontSize: 12, fill: "currentColor"}) : null,
        Plot.barX(data, Plot.stackX({y: "group", x: "share", fill: "age", order: AGE_ORDER, insetTop: narrow ? 14 : 4, insetBottom: narrow ? 12 : 4, tip: true, title: (d) => `${d.group}\n${d.age}: ${fPct(d.share)}`})),
        Plot.ruleX([0])
      ]
    }); });
  })()}
</div>

<div class="grid grid-cols-2">
  <div class="card">
    <h2>Race and ethnicity</h2>
    <h3>Share of workers, ${year ?? ""}. Hispanic workers of any race are counted once, as Hispanic.</h3>
    ${(() => {
      const RACES = [["share_white", "White"], ["share_black", "Black"], ["share_hispanic", "Hispanic"], ["share_asian", "Asian"], ["share_other_or_multiracial", "Other or multiracial"]];
      const groupsShown = order;
      const data = groupsShown.flatMap((g) => { const p = prof.get(g); return p ? RACES.map(([k, label]) => ({group: g, race: label, share: p[k]})) : []; });
      if (!data.length) return empty();
      return resize((width) => { const narrow = width < 640; return Plot.plot({
        width, height: (narrow ? 46 : 30) * groupsShown.length + 70,
        marginLeft: narrow ? 8 : 280, marginRight: 16, marginTop: narrow ? 18 : 10,
        x: {label: null, tickFormat: ".0%", axis: "top", ticks: 4},
        y: {label: null, domain: groupsShown, axis: narrow ? null : "left", tickFormat: (g) => g === HC || g === ALL ? g.toUpperCase() : g},
        color: {legend: true, domain: RACES.map((d) => d[1]), scheme: "tableau10"},
        marks: [
          narrow ? Plot.text(groupsShown, {y: (d) => d, text: (d) => d === HC || d === ALL ? d.toUpperCase() : d, frameAnchor: "left", textAnchor: "start", dy: -15, fontSize: 12, fill: "currentColor"}) : null,
          Plot.barX(data, Plot.stackX({y: "group", x: "share", fill: "race", insetTop: narrow ? 14 : 4, insetBottom: narrow ? 12 : 4, title: (d) => `${d.group}\n${d.race}: ${fPct(d.share)}`, tip: true}))
        ]
      }); });
    })()}
  </div>
  <div class="card">
    <h2>Women and immigrants</h2>
    <h3>Share of workers in each group, ${year ?? ""}</h3>
    ${(() => {
      const list = order.map((g) => prof.get(g)).filter(Boolean);
      if (!list.length) return empty();
      return Inputs.table(list, {
        columns: ["group", "share_female", "share_foreign_born", "median_age", "workers"],
        header: {group: "Group", share_female: "Women", share_foreign_born: "Born abroad", median_age: "Median age", workers: "Workers"},
        format: {share_female: fPct, share_foreign_born: fPct, median_age: (d) => d, workers: f0},
        align: {share_female: "right", share_foreign_born: "right", median_age: "right", workers: "right"},
        width: {group: 220}, rows: list.length + 1, select: false
      });
    })()}
  </div>
</div>

```js
const locYear = localities[0]?.year;
const vaGeo = topojson.feature(us, {type: "GeometryCollection", geometries: us.objects.counties.geometries.filter((g) => String(g.id).startsWith("51"))});
const byFips = new Map(localities.map((d) => [String(d.fips).padStart(5, "0"), d]));
const ranked = [...localities].sort((a, b) => b.per_1000_residents - a.per_1000_residents);
const stateRate = d3.sum(localities, (d) => d.health_workers) / d3.sum(localities, (d) => d.population) * 1000;
```

<div class="grid grid-cols-2">
  <div class="card">
    <h2>Health workers per 1,000 residents</h2>
    <h3>By the county or city where workers live, ${locYear ? `${locYear - 4} to ${locYear}` : ""}. Statewide: ${stateRate ? stateRate.toFixed(0) : "—"} per 1,000.</h3>
    ${localities.length ? resize((width) => Plot.plot({
      width, height: Math.round(width * 0.5),
      projection: {type: "mercator", domain: vaGeo},
      color: {type: "quantile", n: 5, scheme: "blues", label: "Health workers per 1,000 residents", legend: true, tickFormat: ".0f"},
      marks: [
        Plot.geo(vaGeo, {fill: (f) => byFips.get(String(f.id))?.per_1000_residents, stroke: "var(--theme-background)", strokeWidth: 0.5,
          title: (f) => { const d = byFips.get(String(f.id)); return d ? `${d.locality}\n${d.per_1000_residents.toFixed(0)} per 1,000 residents\n${f0(d.health_workers)} health workers` : f.properties.name; }, tip: true})
      ]
    })) : empty()}
  </div>
  <div class="card">
    <h2>Highest and lowest</h2>
    <h3>Health workers per 1,000 residents, counties and cities with 10,000 or more residents</h3>
    ${(() => {
      const big = ranked.filter((d) => d.population >= 10000);
      const list = [...big.slice(0, 8).map((d) => ({...d, end: "Highest"})), ...big.slice(-8).map((d) => ({...d, end: "Lowest"}))];
      if (!list.length) return empty();
      return resize((width) => { const narrow = width < 640; return Plot.plot({
        width, height: (narrow ? 40 : 24) * list.length + 40,
        marginLeft: narrow ? 8 : 190, marginRight: 40, marginTop: narrow ? 18 : 10,
        x: {label: "Per 1,000 residents", grid: true, ticks: 4},
        y: {label: null, domain: list.map((d) => d.locality), axis: narrow ? null : "left"},
        marks: [
          narrow ? Plot.text(list, {y: "locality", text: "locality", frameAnchor: "left", textAnchor: "start", dy: -13, fontSize: 12, fill: "currentColor"}) : null,
          Plot.barX(list, {y: "locality", x: "per_1000_residents", fill: (d) => d.end === "Highest" ? "var(--theme-foreground-focus)" : "var(--theme-red)", insetTop: narrow ? 12 : 4, insetBottom: narrow ? 10 : 4}),
          Plot.text(list, {y: "locality", x: "per_1000_residents", text: (d) => d.per_1000_residents.toFixed(0), textAnchor: "start", dx: 4, dy: narrow ? 1 : 0, fontSize: 11, fill: "currentColor"}),
          Plot.ruleX([stateRate], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "4,3"})
        ]
      }); });
    })()}
  </div>
</div>

Sources: Census Bureau American Community Survey. Age, race, ethnicity, sex and birthplace come from the ${year ?? ""} one-year Public Use Microdata Sample for employed Virginians, grouped by occupation; small groups such as EMTs rest on fewer survey responses and can shift from year to year. County and city counts come from the five-year estimates (occupation by place of residence), so a hospital worker who lives in Chesterfield and works in Richmond counts in Chesterfield. Health workers here means healthcare practitioners and technical occupations plus healthcare support occupations.
