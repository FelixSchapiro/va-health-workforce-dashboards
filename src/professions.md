---
title: Profession profiles
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
import {areasFrom} from "./components/areas.js";
import {PROFESSIONS} from "./components/professions.js";
import * as topojson from "npm:topojson-client";
const oews = FileAttachment("data/oews.csv").csv({typed: true});
const metro = FileAttachment("data/oews_metro.csv").csv({typed: true});
const states = FileAttachment("data/oews_states.csv").csv({typed: true});
const acsProfile = FileAttachment("data/acs_profile.csv").csv({typed: true});
const acsAges = FileAttachment("data/acs_ages.csv").csv({typed: true});
const hrsa = FileAttachment("data/hrsa_projections.csv").csv({typed: true});
const ipeds = FileAttachment("data/ipeds_completions.csv").csv().then((rows) => rows.map((d) => ({...d, year: +d.year, graduates: +d.graduates})));
const indeed = FileAttachment("data/indeed_sectors.csv").csv({typed: true});
const npiCounty = FileAttachment("data/npi_county.csv").csv({typed: true});
const npiState = FileAttachment("data/npi_state.csv").csv({typed: true});
const npiMeta = FileAttachment("data/npi_meta.json").json();
const hpsa = FileAttachment("data/hpsa_summary.csv").csv({typed: true});
const localities = FileAttachment("data/acs_localities.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
const us = fetch(import.meta.resolve("npm:us-atlas/counties-10m.json")).then((r) => r.json());
```

# One profession at a time

<p class="sub" style="margin-top:-0.5rem">Everything the other dashboards gather for a single occupation: how many work in Virginia, what they earn, who they are, where they practice, how many are being trained, how hiring is moving and whether Virginia will have enough of them.</p>

```js
display(asOf(log, "oews"));
const bySoc = new Map(PROFESSIONS.map((p) => [p.soc, p]));
const fromHash = decodeURIComponent(location.hash.slice(1));
const areaOrder = [...new Set(PROFESSIONS.map((p) => p.area))];
const sorted = areaOrder.flatMap((a) => PROFESSIONS.filter((p) => p.area === a));
const picker = Inputs.select(sorted, {label: "Profession", format: (p) => `${p.name} (${p.area.toLowerCase()})`, value: bySoc.get(fromHash) ?? bySoc.get("29-1141")});
const prof = view(picker);
```

```js
if (location.hash.slice(1) !== prof.soc) history.replaceState(null, "", `#${prof.soc}`);
const f0 = d3.format(",.0f"), f1 = d3.format(",.1f"), fPct = d3.format(".0%"), fUsd = d3.format("$,.0f"), fK = (v) => `$${Math.round(v / 1000)}K`;
const card = (title, sub, body, note) => html`<div class="card"><h2>${title}</h2>${sub ? html`<h3>${sub}</h3>` : ""}${body}${note ? html`<p class="sub">${note}</p>` : ""}</div>`;

// Pay and employment
const va = oews.find((d) => d.soc === prof.soc && d.area === "Virginia");
const usRow = oews.find((d) => d.soc === prof.soc && d.area === "United States");
const payGap = va?.annual_median_wage && usRow?.annual_median_wage ? va.annual_median_wage / usRow.annual_median_wage - 1 : null;
const nbr = states.filter((d) => d.soc === prof.soc && d.annual_median_wage != null).sort((a, b) => b.annual_median_wage - a.annual_median_wage);
const payRank = nbr.findIndex((d) => d.state === "Virginia") + 1;
const dens = states.filter((d) => d.soc === prof.soc && d.per_1000_jobs != null).sort((a, b) => b.per_1000_jobs - a.per_1000_jobs);
const densRank = dens.findIndex((d) => d.state === "Virginia") + 1;
const metros = metro.filter((d) => d.soc === prof.soc && d.annual_median_wage != null).sort((a, b) => b.annual_median_wage - a.annual_median_wage);

// HRSA projections (summed when a profession spans more than one HRSA group)
const proj = d3.rollups(hrsa.filter((d) => d.State === "Virginia" && (d.Rurality ?? "Total") === "Total" && prof.hrsa?.includes(d.Profession) && d.Demand != null),
  (v) => ({demand: d3.sum(v, (d) => d.Demand), supply: v.length === prof.hrsa.length && v.every((d) => d.Supply != null) ? d3.sum(v, (d) => d.Supply) : null}), (d) => d.Year)
  .map(([year, v]) => ({year, ...v, adequacy: v.supply != null ? v.supply / v.demand : null})).sort((a, b) => a.year - b.year);
const thisYear = new Date().getFullYear();
const p0 = proj.find((d) => d.year === thisYear) ?? proj[0], p1 = proj.at(-1);
const hasSupply = proj.some((d) => d.supply != null);

// Workforce profile
const profile = prof.acs ? acsProfile.find((d) => d.group === prof.acs) : null;
const allWorkers = acsProfile.find((d) => d.group === "All Virginia workers");
const ages = prof.acs ? acsAges.filter((d) => d.group === prof.acs || d.group === "All Virginia workers") : [];

// Training pipeline
const grads = prof.ipeds ? ipeds.filter((d) => d.program_group === prof.ipeds.group && (!prof.ipeds.levels || prof.ipeds.levels.includes(d.award_level))) : [];
const gradYears = d3.rollups(grads, (v) => d3.sum(v, (d) => d.graduates), (d) => d.year).sort((a, b) => a[0] - b[0]);
const gradLast = gradYears.at(-1), gradFirst = gradYears[0];
const schoolYear = (y) => `${y - 1}-${String(y).slice(-2)}`;

// Job postings
const postings = prof.indeed ? indeed.filter((d) => d.series === prof.indeed || d.series === "All jobs").map((d) => ({...d, date: new Date(d.date)})) : [];
const postLast = postings.filter((d) => d.series === prof.indeed).at(-1);

// Providers and shortage areas
const areas = areasFrom(localities);
const totalPop = d3.sum(areas, (d) => d.population);
const npiTotal = prof.npi ? npiState.find((d) => d.group === prof.npi)?.providers : null;
const hp = prof.hpsa ? hpsa.filter((d) => d.discipline === prof.hpsa && d.status !== "P") : [];
const hpN = d3.sum(hp, (d) => d.n), hpPop = d3.sum(hp, (d) => d.underserved), hpNeed = d3.sum(hp, (d) => d.need);
```

```js
const parts = [];
if (va?.employment) parts.push(html`Virginia employers report about <b>${f0(va.employment)}</b> jobs for ${prof.name.toLowerCase()}${va.annual_median_wage ? html`, with a median pay of <b>${fUsd(va.annual_median_wage)}</b> a year${payGap != null ? html`, ${fPct(Math.abs(payGap))} ${payGap >= 0 ? "above" : "below"} the national median` : ""}` : ""}.`);
if (p0 && p1 && hasSupply && p1.adequacy != null) parts.push(html` HRSA projects Virginia's supply will meet <b>${fPct(p0.adequacy)}</b> of demand in ${p0.year} and <b>${fPct(p1.adequacy)}</b> by ${p1.year}.`);
else if (p0 && p1) parts.push(html` HRSA projects demand will ${p1.demand >= p0.demand ? "grow" : "change"} <b>${fPct(p1.demand / p0.demand - 1)}</b> between ${p0.year} and ${p1.year}.`);
if (gradLast) parts.push(html` Virginia schools awarded <b>${f0(gradLast[1])}</b> credentials in ${prof.ipeds.label} in ${schoolYear(gradLast[0])}.`);
display(parts.length ? html`<p class="lede">${parts}</p>` : empty());
```

```js
const stat = (label, big, sub) => html`<div class="card"><h2>${label}</h2><div class="big">${big}</div><div class="sub">${sub}</div></div>`;
display(html`<div class="grid grid-cols-4">
  ${stat("Jobs in Virginia", va?.employment ? f0(va.employment) : "n/a", va?.location_quotient ? html`Wage and salary jobs, not counting the self-employed. ${d3.format(".2f")(va.location_quotient)}× the national share of jobs${densRank ? html`; ${ordinal(densRank)} of ${dens.length} in the region per 1,000 jobs` : ""}` : "BLS estimate")}
  ${stat("Median pay", va?.annual_median_wage ? fUsd(va.annual_median_wage) : "n/a", usRow?.annual_median_wage ? html`US median ${fUsd(usRow.annual_median_wage)}${payRank ? html`; ${ordinal(payRank)} of ${nbr.length} in the region` : ""}` : "")}
  ${hasSupply && p1?.adequacy != null
    ? stat(`Enough workers by ${p1.year}?`, fPct(p1.adequacy), html`of projected demand met, vs ${fPct(p0.adequacy)} in ${p0.year} (HRSA)`)
    : p1 ? stat(`Demand growth to ${p1.year}`, `${p1.demand >= p0.demand ? "+" : ""}${fPct(p1.demand / p0.demand - 1)}`, `HRSA demand projection${prof.hrsaNote ? `, ${prof.hrsaNote}` : ""}; no supply projection`) : stat("Future need", "n/a", "HRSA does not project this occupation")}
  ${gradLast ? stat(`Graduates, ${schoolYear(gradLast[0])}`, f0(gradLast[1]), gradFirst && gradFirst !== gradLast ? html`${gradLast[1] >= gradFirst[1] ? "up" : "down"} ${fPct(Math.abs(gradLast[1] / gradFirst[1] - 1))} since ${schoolYear(gradFirst[0])}` : "Virginia programs")
    : profile ? stat("Age 55 or older", fPct(profile.share_55_plus), `of ${prof.acsNote ?? prof.name.toLowerCase()} in Virginia, vs ${fPct(allWorkers?.share_55_plus)} of all workers`) : stat("Graduates", "n/a", "No matching Virginia degree programs")}
</div>`);
function ordinal(n) { const s = ["th", "st", "nd", "rd"], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); }
```

## Pay and employment

```js
const payRange = va?.p10 != null ? card("Pay from entry level to experienced", `Annual pay in Virginia at the 10th, 25th, 50th (median), 75th and 90th percentiles${usRow?.annual_median_wage ? ". Dashed line is the US median." : ""}`, resize((width) => {
  const narrow = width < 640;
  const pts = [["10th", va.p10], ["25th", va.p25], ["Median", va.annual_median_wage], ["75th", va.p75], ["90th", va.p90]].filter((d) => d[1] != null).map(([k, v]) => ({k, v}));
  const lo = d3.min(pts, (d) => d.v), hi = d3.max([...pts.map((d) => d.v), usRow?.annual_median_wage ?? 0]);
  return Plot.plot({width, height: 150, marginLeft: 20, marginRight: 20, marginTop: 34, marginBottom: 30,
    x: {domain: [lo * 0.92, hi * 1.05], tickFormat: fK, label: null, ticks: narrow ? 4 : 8},
    y: {axis: null, domain: [0, 1]},
    marks: [
      Plot.ruleY([0.5], {x1: va.p10 ?? va.p25, x2: va.p90 ?? va.p75, stroke: "var(--theme-foreground-faint)", strokeWidth: 4}),
      va.p25 != null && va.p75 != null ? Plot.ruleY([0.5], {x1: va.p25, x2: va.p75, stroke: "var(--theme-foreground-focus)", strokeWidth: 12, strokeOpacity: 0.5}) : null,
      Plot.dot(pts, {x: "v", y: 0.5, r: (d) => d.k === "Median" ? 7 : 4, fill: "var(--theme-foreground-focus)"}),
      Plot.text(pts.filter((d, i) => i % 2 === 0), {x: "v", y: 0.5, text: (d) => `${d.k}\n${fK(d.v)}`, dy: -24, fontSize: 11, fill: "currentColor"}),
      Plot.text(pts.filter((d, i) => i % 2 === 1), {x: "v", y: 0.5, text: (d) => `${d.k}\n${fK(d.v)}`, dy: 24, fontSize: 11, fill: "currentColor"}),
      usRow?.annual_median_wage ? Plot.ruleX([usRow.annual_median_wage], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "4,3"}) : null,
      usRow?.annual_median_wage ? Plot.text([usRow.annual_median_wage], {x: (d) => d, y: 0.97, text: () => "US median", dx: 4, textAnchor: "start", fontSize: 10, fill: "var(--theme-foreground-muted)"}) : null
    ]});
})) : null;
const metroCard = metros.length ? card("Median pay by Virginia area", `Metro and nonmetro areas, ${metros[0].year}. Dashed line is the statewide median.`, resize((width) => {
  const narrow = width < 640;
  return Plot.plot({width, height: (narrow ? 40 : 24) * metros.length + 40, marginLeft: narrow ? 8 : 260, marginRight: 60, marginTop: narrow ? 18 : 10,
    x: {label: "Median annual pay", tickFormat: fK, grid: true, ticks: 4},
    y: {label: null, domain: metros.map((d) => d.area), axis: narrow ? null : "left"},
    marks: [
      narrow ? Plot.text(metros, {y: "area", text: "area", frameAnchor: "left", textAnchor: "start", dy: -13, fontSize: 12, fill: "currentColor"}) : null,
      Plot.barX(metros, {y: "area", x: "annual_median_wage", fill: "var(--theme-foreground-focus)", fillOpacity: 0.8, insetTop: narrow ? 12 : 3, insetBottom: narrow ? 10 : 3}),
      Plot.text(metros, {y: "area", x: "annual_median_wage", text: (d) => fK(d.annual_median_wage), textAnchor: "start", dx: 4, dy: narrow ? 1 : 0, fontSize: 11, fill: "currentColor"}),
      va?.annual_median_wage ? Plot.ruleX([va.annual_median_wage], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "4,3"}) : null
    ]});
})) : null;
const nbrCard = nbr.length ? card("Virginia and its neighbors", `Median annual pay, ${nbr[0].year}. Virginia in blue. Labels show jobs per 1,000 of all jobs in the state.`, resize((width) => {
  const narrow = width < 640;
  return Plot.plot({width, height: (narrow ? 40 : 26) * nbr.length + 40, marginLeft: narrow ? 8 : 160, marginRight: 120, marginTop: narrow ? 18 : 10,
    x: {label: "Median annual pay", tickFormat: fK, grid: true, ticks: 4},
    y: {label: null, domain: nbr.map((d) => d.state), axis: narrow ? null : "left"},
    marks: [
      narrow ? Plot.text(nbr, {y: "state", text: "state", frameAnchor: "left", textAnchor: "start", dy: -13, fontSize: 12, fill: "currentColor"}) : null,
      Plot.barX(nbr, {y: "state", x: "annual_median_wage", fill: (d) => d.state === "Virginia" ? "var(--theme-foreground-focus)" : "var(--theme-foreground-faint)", insetTop: narrow ? 12 : 4, insetBottom: narrow ? 10 : 4}),
      Plot.text(nbr, {y: "state", x: "annual_median_wage", text: (d) => `${fK(d.annual_median_wage)}${d.per_1000_jobs != null ? ` · ${d3.format(d.per_1000_jobs < 1 ? ".2f" : ".1f")(d.per_1000_jobs)} per 1,000` : ""}`, textAnchor: "start", dx: 4, dy: narrow ? 1 : 0, fontSize: 11, fill: "currentColor"})
    ]});
})) : null;
display(payRange || metroCard || nbrCard ? html`${payRange ?? ""}<div class="grid grid-cols-2">${metroCard ?? ""}${nbrCard ?? ""}</div>` : empty("BLS pay data for this occupation arrives with the next refresh."));
```

## Future need

```js
display(proj.length ? card(hasSupply ? "Projected supply and demand" : "Projected demand", `Full-time equivalent workers in Virginia, HRSA projections${prof.hrsa.length > 1 ? ` (${prof.hrsa.join(" plus ").replace(/ \(LTC\)| \(MA\)/g, "")})` : ""}${prof.hrsaNote ? `, ${prof.hrsaNote}` : ""}.${hasSupply ? " Shading shows the gap where demand exceeds supply." : " HRSA does not publish a supply projection for this occupation."}`, resize((width) => Plot.plot({
  width, height: 300, marginLeft: 60, marginRight: 90,
  x: {label: null, tickFormat: "d", ticks: width < 640 ? 4 : 8},
  y: {label: "Workers", grid: true, tickFormat: "~s", zero: false},
  marks: [
    hasSupply ? Plot.areaY(proj.filter((d) => d.supply != null), {x: "year", y1: "supply", y2: (d) => Math.max(d.supply, d.demand), fill: "var(--theme-red)", fillOpacity: 0.15}) : null,
    Plot.lineY(proj, {x: "year", y: "demand", stroke: "var(--theme-red)", strokeWidth: 2, strokeDasharray: "6,3", tip: {format: {y: ",.0f"}}}),
    hasSupply ? Plot.lineY(proj.filter((d) => d.supply != null), {x: "year", y: "supply", stroke: "var(--theme-foreground-focus)", strokeWidth: 2.5, tip: {format: {y: ",.0f"}}}) : null,
    Plot.text([proj.at(-1)], {x: "year", y: "demand", text: () => "Demand", textAnchor: "start", dx: 6, fill: "var(--theme-red)", fontSize: 12}),
    hasSupply ? Plot.text([proj.filter((d) => d.supply != null).at(-1)], {x: "year", y: "supply", text: () => "Supply", textAnchor: "start", dx: 6, fill: "var(--theme-foreground-focus)", fontSize: 12}) : null
  ]
})), html`<a href="./future-shortages">All HRSA projections</a>`) : card("Projected supply and demand", null, empty("HRSA does not project this occupation.")));
```

## Who does this work

```js
display(ages.length ? html`<div class="grid grid-cols-2">${ageGrouped()}${profileCard()}</div>` : card("Who does this work", null, empty("The Census survey does not separate this occupation.")));
function ageGrouped() {
  return card("Age profile", `Share of workers in each age group: ${prof.acsNote ? `${prof.acsNote} (the Census survey groups these together)` : prof.acs.toLowerCase()} vs all Virginia workers`, resize((width) => Plot.plot({
    width, height: 280, marginLeft: 50, marginBottom: 36,
    fx: {label: null, domain: ["Under 25", "25-34", "35-44", "45-54", "55-64", "65+"], padding: 0.15},
    x: {axis: null, domain: [prof.acs, "All Virginia workers"]},
    y: {label: "Share of workers", tickFormat: ".0%", grid: true},
    color: {domain: [prof.acs, "All Virginia workers"], range: ["var(--theme-foreground-focus)", "var(--theme-foreground-faint)"], legend: true},
    marks: [Plot.barY(ages, {fx: "age", x: "group", y: "share", fill: "group", tip: {format: {y: ".1%", x: false}}}), Plot.ruleY([0])]
  })));
}
function profileCard() {
  if (!profile) return "";
  const row = (label, a, b) => html`<tr><td>${label}</td><td style="text-align:right"><b>${a}</b></td><td style="text-align:right" class="sub">${b}</td></tr>`;
  return card("Workforce at a glance", `Census American Community Survey, ${profile.year}, ${f0(profile.workers)} workers`, html`<table style="max-width:none">
    <thead><tr><th></th><th style="text-align:right">This group</th><th style="text-align:right">All workers</th></tr></thead>
    ${row("Median age", f0(profile.median_age), f0(allWorkers?.median_age))}
    ${row("Age 55 or older", fPct(profile.share_55_plus), fPct(allWorkers?.share_55_plus))}
    ${row("Age 65 or older", fPct(profile.share_65_plus), fPct(allWorkers?.share_65_plus))}
    ${row("Women", fPct(profile.share_female), fPct(allWorkers?.share_female))}
    ${row("Born outside the US", fPct(profile.share_foreign_born), fPct(allWorkers?.share_foreign_born))}
    ${row("Black", fPct(profile.share_black), fPct(allWorkers?.share_black))}
    ${row("Hispanic", fPct(profile.share_hispanic), fPct(allWorkers?.share_hispanic))}
    ${row("Asian", fPct(profile.share_asian), fPct(allWorkers?.share_asian))}
  </table>`, profile.records < 300 ? `Based on ${f0(profile.records)} survey responses, so treat small differences with care.` : null);
}
```

## Training and hiring

```js
const LEVELS = ["Certificate", "Associate degree", "Bachelor's degree", "Graduate certificate", "Master's degree", "Doctorate"];
const gradCard = grads.length ? card("Graduates of Virginia programs", `Credentials awarded each school year in ${prof.ipeds.label}, by level`, resize((width) => Plot.plot({
  width, height: 280, marginLeft: 50,
  x: {label: null, tickFormat: (y) => schoolYear(y), type: "band"},
  y: {label: "Credentials awarded", grid: true},
  color: {domain: LEVELS.filter((l) => grads.some((d) => d.award_level === l)), scheme: "blues", legend: true},
  marks: [Plot.barY(grads, Plot.groupX({y: "sum"}, {x: "year", y: "graduates", fill: "award_level", order: LEVELS, tip: true})), Plot.ruleY([0])]
})), html`<a href="./pipeline">Schools and programs</a>`) : card("Graduates of Virginia programs", null, empty("Virginia degree data does not separate programs for this occupation."));
const postCard = postings.length ? card("Job postings", `Indeed postings for ${prof.indeed.toLowerCase()} jobs in the US, compared with all jobs. 100 means the level of February 1, 2020.${postLast ? ` Latest: ${f0(postLast.index)} on ${postLast.date.toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"})}.` : ""}`, resize((width) => Plot.plot({
  width, height: 280, marginLeft: 40, marginRight: width < 640 ? 70 : 90,
  x: {label: null, ticks: width < 640 ? 4 : 8},
  y: {label: "Index", grid: true},
  marks: [
    Plot.ruleY([100], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "4,3"}),
    Plot.lineY(postings, {x: "date", y: "index", z: "series", stroke: (d) => d.series === "All jobs" ? "var(--theme-foreground-faint)" : "var(--theme-foreground-focus)", strokeWidth: 2, tip: true}),
    Plot.text(postings, Plot.selectLast({x: "date", y: "index", z: "series", text: (d) => d.series === "All jobs" ? "All jobs" : prof.indeed, textAnchor: "start", dx: 4, fontSize: 11, fill: "currentColor"}))
  ]
})), html`<a href="./postings">More on job postings</a>`) : card("Job postings", null, empty("Indeed does not publish a posting series for this occupation."));
display(html`<div class="grid grid-cols-2">${gradCard}${postCard}</div>`);
```

## Where they practice

```js
const countOf = new Map(npiCounty.filter((d) => d.group === prof.npi).map((d) => [String(d.fips).padStart(5, "0"), d.providers]));
const rates = areas.map((a) => { const n = d3.sum(a.members, (f) => countOf.get(f) ?? 0); return {...a, providers: n, rate: a.population ? n / a.population * 10000 : null}; });
const byFips = new Map(rates.flatMap((d) => d.members.map((f) => [f, d])));
const vaGeo = topojson.feature(us, {type: "GeometryCollection", geometries: us.objects.counties.geometries.filter((g) => String(g.id).startsWith("51"))});
const noneCount = rates.filter((d) => d.providers === 0).length;
const mapCard = prof.npi && npiTotal ? card(`${prof.npi} per 10,000 residents`, `${f0(npiTotal)} list a Virginia practice address in the ${npiMeta.month} national provider file${prof.npiNote ? ` (${prof.npiNote})` : ""}: ${f1(npiTotal / totalPop * 10000)} per 10,000 residents statewide.${noneCount ? ` ${noneCount} areas have none listed (gray).` : ""}`, resize((width) => Plot.plot({
  width, height: Math.min(520, Math.round(width * 0.48)),
  projection: {type: "mercator", domain: vaGeo},
  color: {type: "quantile", n: 5, scheme: "blues", label: "Per 10,000 residents", legend: true, tickFormat: ".1f"},
  marks: [
    Plot.geo(vaGeo, {fill: (f) => { const d = byFips.get(String(f.id)); return d && d.providers > 0 ? d.rate : null; }, stroke: "var(--theme-background)", strokeWidth: 0.5,
      title: (f) => { const d = byFips.get(String(f.id)); return d ? `${d.name}\n${f0(d.providers)} listed\n${f1(d.rate)} per 10,000 residents` : f.properties.name; }, tip: true}),
    Plot.geo(vaGeo.features.filter((f) => byFips.get(String(f.id))?.providers === 0), {fill: "var(--theme-foreground-faintest)", stroke: "var(--theme-background)", strokeWidth: 0.5})
  ]
})), html`<a href="./providers">Providers by county</a>`) : null;
const hpsaCard = hp.length ? card(`${({"Primary Care": "Primary care", "Mental Health": "Mental health", "Dental Health": "Dental care"})[prof.hpsa]} shortage areas`, "Federally designated Health Professional Shortage Areas in Virginia that this profession helps fill", html`<div class="grid grid-cols-3" style="margin:0">
  <div><div class="big">${f0(hpN)}</div><div class="sub">designated shortage areas</div></div>
  <div><div class="big">${hpPop >= 1e6 ? `${d3.format(".2~f")(hpPop / 1e6)}M` : f0(hpPop)}</div><div class="sub">residents left underserved</div></div>
  <div><div class="big">${f0(hpNeed)}</div><div class="sub">more full-time practitioners HRSA says are needed to remove the designations</div></div>
</div>`, html`<a href="./shortages">See the shortage areas</a>`) : null;
display(mapCard || hpsaCard ? html`${mapCard ?? ""}${hpsaCard ?? ""}` : card("Where they practice", null, empty(prof.npi ? "Provider data arrives with the next refresh." : "Many in this occupation have no national provider number, so the provider file can't show where they work.")));
```

Sources: BLS Occupational Employment and Wage Statistics (Virginia, its areas, the United States and six neighboring states), HRSA workforce projections, Census American Community Survey microdata, NCES IPEDS completions, Indeed Hiring Lab postings, the CMS National Plan and Provider Enumeration System and HRSA shortage area designations, each refreshed nightly. Where a source groups occupations more broadly than BLS does, the card says which group it shows. See [About the data](./about) for details.
