---
title: Overview
style: style.css
toc: false
---

```js
import {areasFrom} from "./components/areas.js";
import {DISC_LABEL} from "./components/util.js";
const summary = FileAttachment("data/hpsa_summary.csv").csv({typed: true});
const oews = FileAttachment("data/oews.csv").csv({typed: true});
const qwi = FileAttachment("data/qwi.csv").csv({typed: true});
const ces = FileAttachment("data/ces.csv").csv({typed: true});
const proj = FileAttachment("data/hrsa_projections.csv").csv({typed: true});
const acs = FileAttachment("data/acs_profile.csv").csv({typed: true});
const npi = FileAttachment("data/npi_county.csv").csv({typed: true});
const locs = FileAttachment("data/acs_localities.csv").csv({typed: true});
const grads = FileAttachment("data/ipeds_completions.csv").csv().then((rows) => rows.map((d) => ({...d, year: +d.year, unitid: +d.unitid, graduates: +d.graduates})));
const statePay = FileAttachment("data/oews_states.csv").csv({typed: true});
const postings = FileAttachment("data/indeed_sectors.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

```js
const f0 = d3.format(",.0f"), fPct = d3.format(".1%");
// Shortage areas
const needBy = d3.rollups(summary, (v) => d3.sum(v, (d) => d.need), (d) => d.discipline).map(([discipline, need]) => ({discipline: DISC_LABEL[discipline] ?? discipline, need}));
const needTotal = d3.sum(needBy, (d) => d.need);
const areaCount = d3.sum(summary, (d) => d.n);
// Jobs and pay
const usMed = new Map(oews.filter((d) => d.area === "United States").map((d) => [d.soc, d.annual_median_wage]));
const gaps = oews.filter((d) => d.area === "Virginia" && d.annual_median_wage && usMed.get(d.soc))
  .map((d) => ({occupation: d.occupation, gap: d.annual_median_wage / usMed.get(d.soc) - 1})).sort((a, b) => a.gap - b.gap);
const below = gaps.filter((d) => d.gap < 0).length;
// Careers and turnover
const qt = qwi.filter((d) => d.age === "All ages" && d.turnover_rate != null).map((d) => ({...d, date: new Date(Date.UTC(d.year, (d.quarter - 1) * 3, 1))}));
const nhSeries = qt.filter((d) => d.industry === "Nursing and residential care").sort((a, b) => a.date - b.date);
const allSeries = qt.filter((d) => d.industry === "All industries");
const lastQ = d3.max(nhSeries, (d) => d.date);
const yr = (s) => d3.mean(s.filter((d) => lastQ && d.date > d3.utcMonth.offset(lastQ, -12)), (d) => d.turnover_rate);
const nhRate = yr(nhSeries), allRate = yr(allSeries);
// Health care employment (monthly)
const hc = ces.filter((d) => d.area === "Virginia" && d.industry === "Health care and social assistance" && d.adjustment === "Seasonally adjusted" && d.employment_thousands != null)
  .map((d) => ({...d, date: new Date(Date.UTC(d.year, d.month - 1, 1)), employment: d.employment_thousands * 1000})).sort((a, b) => a.date - b.date);
const hcLast = hc.at(-1), hcYearAgo = hcLast && hc.find((d) => d.year === hcLast.year - 1 && d.month === hcLast.month);
// Future shortages
const projVa = proj.filter((d) => d.State === "Virginia" && d.Supply != null && d.Demand != null);
const projEnd = d3.max(projVa, (d) => d.Year);
const projNow = projVa.some((d) => d.Year === new Date().getFullYear()) ? new Date().getFullYear() : d3.min(projVa, (d) => d.Year);
const projEndRows = projVa.filter((d) => d.Year === projEnd);
const projShort = projEndRows.filter((d) => d.Supply / d.Demand < 0.95).length;
const physLine = projVa.filter((d) => d.Profession === "All Physicians").sort((a, b) => a.Year - b.Year).flatMap((d) => [{year: d.Year, m: "Supply", v: d.Supply}, {year: d.Year, m: "Demand", v: d.Demand}]);
// Who the workforce is
const acsHc = acs.find((d) => d.group === "All health care workers"), acsAll = acs.find((d) => d.group === "All Virginia workers");
// Providers by county
const pcBy = new Map(npi.filter((d) => d.group === "Primary care physicians").map((d) => [String(d.fips).padStart(5, "0"), d.providers]));
const pcAreas = areasFrom(locs).filter((a) => a.population);
const pcRates = pcAreas.map((a) => ({locality: a.name, population: a.population, rate: d3.sum(a.members, (f) => pcBy.get(f) ?? 0) / a.population * 10000})).sort((a, b) => a.rate - b.rate);
const pcNone = pcRates.filter((d) => d.rate === 0).length;
const pcState = d3.sum(pcRates, (d) => d.rate * d.population) / d3.sum(pcRates, (d) => d.population);
const pcLowest = pcRates.find((d) => d.rate > 0 && d.population >= 10000);
// Training pipeline
const gYears = d3.rollups(grads, (v) => d3.sum(v, (d) => d.graduates), (d) => d.school_year).sort(([a], [b]) => d3.ascending(a, b));
const rnYears = d3.rollups(grads.filter((d) => d.program_group === "Registered nursing"), (v) => d3.sum(v, (d) => d.graduates), (d) => d.school_year).sort(([a], [b]) => d3.ascending(a, b)).map(([y, n]) => ({y, n}));
// Virginia and its neighbors
const rnStates = statePay.filter((d) => d.occupation === "Registered nurses" && d.annual_median_wage).sort((a, b) => b.annual_median_wage - a.annual_median_wage);
const nbRanks = d3.rollups(statePay.filter((d) => d.annual_median_wage), (v) => { v.sort((a, b) => b.annual_median_wage - a.annual_median_wage); const i = v.findIndex((d) => d.state === "Virginia"); return i < 0 ? null : i + 1 <= Math.ceil(v.length / 2); }, (d) => d.occupation).filter(([, top]) => top != null);
const nbTop = nbRanks.filter(([, top]) => top).length;
// Job postings
const nurse = postings.filter((d) => d.series === "Nursing").sort((a, b) => a.date - b.date);
const allJobs = postings.filter((d) => d.series === "All jobs").sort((a, b) => a.date - b.date);
const nurseNow = nurse.at(-1);
const empBars = oews.filter((d) => d.area === "Virginia" && d.employment).sort((a, b) => b.employment - a.employment);
const acsBars = acs.filter((d) => !["All health care workers", "All Virginia workers"].includes(d.group)).sort((a, b) => b.share_55_plus - a.share_55_plus);
```

```js
const spark = (marks, opts = {}) => Plot.plot({width: 260, height: 64, margin: 2, marginBottom: 4, axis: null, ...opts, marks});
function tile({href, eyebrow, title, question, stat, statNote, chart, caption}) {
  return html`<a class="tile card" href="${href}">
    <div class="tile-eyebrow">${eyebrow}</div>
    <h2 class="tile-title">${title}</h2>
    <p class="tile-q">${question}</p>
    <div class="tile-body">
      <div><div class="big">${stat}</div><div class="sub">${statNote}</div></div>
      <div class="tile-chart">${chart ?? ""}${chart && caption ? html`<div class="tile-cap">${caption}</div>` : ""}</div>
    </div>
    <div class="tile-go">Open dashboard →</div>
  </a>`;
}
```

<div class="hero">
  <div class="hero-eyebrow">Virginia · public data · updated nightly</div>
  <h1>Virginia health workforce</h1>
  <p class="lede">Where the state is short of clinicians today and in the years ahead, where clinicians practice and how many new ones schools are training, who does the work, how pay compares with nearby states, how often workers leave, and whether employers are still hiring. Pick a dashboard to start, or open the profile of a single profession to see all of it in one place.</p>
</div>

<div class="tiles">
${tile({
  href: "./professions", eyebrow: "All sources · nightly", title: "Profession profiles",
  question: "Pick one profession and see its pay, employment, future need, training, hiring and where it practices on one page.",
  stat: empBars.length ? empBars.length : "—", statNote: "health occupations, from registered nurses to pharmacy technicians",
  chart: empBars.length ? spark([Plot.barY(empBars, {x: "occupation", y: "employment", fill: "var(--theme-foreground-focus)", fillOpacity: 0.7})], {x: {type: "band", domain: empBars.map((d) => d.occupation), padding: 0.15}, y: {type: "sqrt"}}) : null,
  caption: "Virginia jobs in each occupation, largest first."
})}
${tile({
  href: "./shortages", eyebrow: "HRSA · daily", title: "Shortage areas",
  question: "Where is Virginia short of primary care, mental health and dental clinicians?",
  stat: needTotal ? f0(needTotal) : "—", statNote: `clinicians needed across ${f0(areaCount)} federal shortage designations`,
  chart: needBy.length ? spark([Plot.barX(needBy, {y: "discipline", x: "need", fill: "var(--theme-foreground-focus)", fillOpacity: 0.3}), Plot.text(needBy, {y: "discipline", x: 0, text: (d) => `${d.discipline}: ${f0(d.need)}`, textAnchor: "start", dx: 6, fontSize: 12, fill: "currentColor"})], {height: 72, y: {domain: needBy.sort((a, b) => b.need - a.need).map((d) => d.discipline), padding: 0.15}}) : null
})}
${tile({
  href: "./future-shortages", eyebrow: "HRSA · yearly", title: "Future shortages",
  question: "Will Virginia have enough nurses, physicians and other clinicians over the next decade?",
  stat: projEndRows.length ? `${projShort} of ${projEndRows.length}` : "—", statNote: projEnd ? `occupations projected to fall short of demand by ${projEnd}` : "",
  chart: physLine.length ? spark([Plot.lineY(physLine, {x: "year", y: "v", z: "m", stroke: (d) => d.m === "Supply" ? "var(--theme-foreground-focus)" : "var(--theme-red)", strokeWidth: 2})], {y: {zero: false}}) : null,
  caption: physLine.length ? `Physicians. Blue is supply, red is demand, ${physLine[0].year} to ${projEnd}.` : null
})}
${tile({
  href: "./providers", eyebrow: "CMS · monthly", title: "Providers by county",
  question: "Where do Virginia's physicians, nurse practitioners, dentists and other clinicians practice?",
  stat: pcRates.length ? pcState.toFixed(1) : "—", statNote: pcRates.length ? `primary care physicians per 10,000 residents statewide${pcLowest ? `, ${pcLowest.rate.toFixed(1)} in ${pcLowest.locality}` : ""}` : "",
  chart: pcRates.length ? spark([Plot.barY(pcRates, {x: "locality", y: "rate", fill: (d) => d.rate < pcState / 2 ? "var(--theme-red)" : "var(--theme-foreground-focus)", fillOpacity: 0.7}), Plot.ruleY([pcState], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "3,2"})], {x: {type: "band", domain: pcRates.map((d) => d.locality), padding: 0.1}, y: {type: "sqrt"}}) : null,
  caption: "Primary care physicians per resident, one bar per county or city area. Red is under half the state rate."
})}
${tile({
  href: "./pipeline", eyebrow: "NCES · yearly", title: "Training pipeline",
  question: "How many nurses, physicians and other health workers are Virginia schools graduating?",
  stat: gYears.length ? d3.format(",")(gYears.at(-1)[1]) : "—", statNote: gYears.length ? `health credentials awarded in ${gYears.at(-1)[0]}` : "",
  chart: rnYears.length ? spark([Plot.barY(rnYears, {x: "y", y: "n", fill: "var(--theme-foreground-focus)", fillOpacity: 0.7}), Plot.text(rnYears, {x: "y", y: "n", text: (d) => d3.format(",")(d.n), dy: -6, fontSize: 9, fill: "currentColor"})], {x: {type: "band", padding: 0.2}, marginTop: 12}) : null,
  caption: rnYears.length ? `Registered nursing graduates, ${rnYears[0].y} to ${rnYears.at(-1).y}` : null
})}
${tile({
  href: "./workforce", eyebrow: "Census · yearly", title: "Who the workforce is",
  question: "How old is Virginia's health workforce, who does the work, and where do health workers live?",
  stat: acsHc ? fPct(acsHc.share_55_plus) : "—", statNote: acsHc && acsAll ? `of health care workers are 55 or older, versus ${fPct(acsAll.share_55_plus)} of all workers` : "",
  chart: acsBars.length ? spark([Plot.barY(acsBars, {x: "group", y: "share_55_plus", fill: "var(--theme-foreground-focus)", fillOpacity: 0.6}), Plot.ruleY([acsAll?.share_55_plus ?? 0], {stroke: "var(--theme-red)"})], {x: {type: "band", domain: acsBars.map((d) => d.group), padding: 0.2}, y: {zero: true}}) : null,
  caption: "Share 55 or older by occupation. Red line is all workers."
})}
${tile({
  href: "./jobs-pay", eyebrow: "BLS · yearly", title: "Jobs and pay",
  question: "What do 20 health occupations pay, from entry level to most experienced, and where in Virginia?",
  stat: gaps.length ? `${below} of ${gaps.length}` : "—", statNote: "occupations pay less in Virginia than the US median",
  chart: gaps.length ? spark([Plot.barY(gaps, {x: "occupation", y: "gap", fill: (d) => d.gap < 0 ? "var(--theme-red)" : "var(--theme-foreground-focus)"}), Plot.ruleY([0], {stroke: "var(--theme-foreground-faint)"})], {x: {type: "band", domain: gaps.map((d) => d.occupation), padding: 0.2}}) : null,
  caption: "One bar per occupation. Red pays less than the US."
})}
${tile({
  href: "./neighbors", eyebrow: "BLS and Census · yearly and quarterly", title: "Virginia and its neighbors",
  question: "How does Virginia's health care pay compare with nearby states, and are health workers moving in or out?",
  stat: nbRanks.length ? `${nbTop} of ${nbRanks.length}` : "—", statNote: "occupations where Virginia pays in the top half of the region",
  chart: rnStates.length ? spark([Plot.barX(rnStates, {y: "state", x: "annual_median_wage", fill: (d) => d.state === "Virginia" ? "var(--theme-foreground-focus)" : "var(--theme-foreground-faint)"}), Plot.text(rnStates, {y: "state", x: 0, text: (d) => `${d.state} ${d3.format("$,.0f")(d.annual_median_wage)}`, textAnchor: "start", dx: 4, fontSize: 9, fill: "currentColor"})], {height: 96, y: {domain: rnStates.map((d) => d.state), padding: 0.1}}) : null,
  caption: "Registered nurse median pay"
})}
${tile({
  href: "./careers", eyebrow: "Census and BLS · quarterly and monthly", title: "Careers and turnover",
  question: "How do pay and turnover change with age in hospitals, clinics and nursing homes?",
  stat: nhRate ? fPct(nhRate) : "—", statNote: nhRate && allRate ? `of nursing home jobs turn over each quarter, versus ${fPct(allRate)} across all jobs` : "quarterly turnover in nursing and residential care",
  chart: nhSeries.length ? spark([Plot.lineY(nhSeries, {x: "date", y: "turnover_rate", stroke: "var(--theme-foreground-focus)", strokeWidth: 2}), Plot.lineY(allSeries.sort((a, b) => a.date - b.date), {x: "date", y: "turnover_rate", stroke: "var(--theme-foreground-faint)", strokeWidth: 1.5})], {y: {zero: true}}) : null,
  caption: nhSeries.length ? `Since ${nhSeries[0].year}. Blue is nursing homes, gray is all jobs.` : null
})}
${tile({
  href: "./employment", eyebrow: "BLS · monthly and quarterly", title: "Health care employment",
  question: "Is Virginia's health care and social assistance workforce still growing?",
  stat: hcLast ? f0(hcLast.employment) : "—", statNote: hcLast ? `jobs in ${d3.utcFormat("%B %Y")(hcLast.date)}${hcYearAgo ? `, ${d3.format("+.1%")(hcLast.employment / hcYearAgo.employment - 1)} from a year earlier` : ""}` : "",
  chart: hc.length ? spark([Plot.areaY(hc, {x: "date", y: "employment", fill: "var(--theme-foreground-focus)", fillOpacity: 0.12}), Plot.lineY(hc, {x: "date", y: "employment", stroke: "var(--theme-foreground-focus)", strokeWidth: 2})], {y: {zero: false}}) : null,
  caption: hc.length ? `Monthly since ${hc[0].year}` : null
})}
${tile({
  href: "./postings", eyebrow: "Indeed Hiring Lab · weekly", title: "Job postings",
  question: "Are employers posting more or fewer jobs for nurses, physicians and other health workers?",
  stat: nurseNow ? `${nurseNow.index >= 100 ? "+" : "−"}${Math.abs(Math.round(nurseNow.index - 100))}%` : "—", statNote: "nursing job postings in the US compared with February 2020",
  chart: nurse.length ? spark([Plot.ruleY([100], {stroke: "var(--theme-foreground-faint)", strokeDasharray: "3,2"}), Plot.lineY(allJobs, {x: "date", y: "index", stroke: "var(--theme-foreground-faint)", strokeWidth: 1.5}), Plot.lineY(nurse, {x: "date", y: "index", stroke: "var(--theme-foreground-focus)", strokeWidth: 2})]) : null,
  caption: nurse.length ? `Since ${nurse[0].date.getUTCFullYear()}. Blue is nursing, gray is all jobs.` : null
})}
</div>

```js
const sources = [["hpsa", "Shortage areas"], ["hrsa_projections", "Workforce projections"], ["nppes", "Provider registry"], ["ipeds", "Graduates"], ["acs_people", "Workforce profile"], ["acs_localities", "Workers by county"], ["oews", "Pay and jobs"], ["oews_metro", "Pay by region"], ["oews_states", "Pay in nearby states"], ["j2j", "Moves between states"], ["qwi", "Pay and turnover by age"], ["jolts", "Quits and openings"], ["ces", "Monthly jobs"], ["qcew", "Quarterly jobs and wages"], ["indeed", "Job postings"]];
const latest = d3.max(sources, ([k]) => log[k]?.last_success ? new Date(log[k].last_success) : null);
display(html`<div class="fresh">
  <span class="fresh-label">${latest ? `Last refreshed ${latest.toLocaleDateString("en-US", {month: "long", day: "numeric", year: "numeric"})}` : "Waiting for the first refresh"}</span>
  ${sources.map(([k, name]) => html`<span class="pill ${!log[k]?.last_success ? "wait" : log[k].error ? "warn" : "ok"}" title="${!log[k]?.last_success ? "Waiting for first refresh" : log[k].error ? "Last attempt failed, showing the last good copy" : "Up to date"}">${name}</span>`)}
  <a href="./about">About the data →</a>
</div>`);
```
