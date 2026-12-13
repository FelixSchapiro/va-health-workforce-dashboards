---
title: Overview
style: style.css
toc: false
---

```js
import {DISC_LABEL} from "./components/util.js";
const summary = FileAttachment("data/hpsa_summary.csv").csv({typed: true});
const oews = FileAttachment("data/oews.csv").csv({typed: true});
const qwi = FileAttachment("data/qwi.csv").csv({typed: true});
const ces = FileAttachment("data/ces.csv").csv({typed: true});
const proj = FileAttachment("data/hrsa_projections.csv").csv({typed: true});
const acs = FileAttachment("data/acs_profile.csv").csv({typed: true});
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
  <p class="lede">Where the state is short of clinicians today and in the years ahead, who does the work, what health workers earn as their careers grow, how often they leave, and whether the sector is still adding jobs. Pick a dashboard to start.</p>
</div>

<div class="tiles">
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
</div>

```js
const sources = [["hpsa", "Shortage areas"], ["hrsa_projections", "Workforce projections"], ["acs_people", "Workforce profile"], ["acs_localities", "Workers by county"], ["oews", "Pay and jobs"], ["oews_metro", "Pay by region"], ["qwi", "Pay and turnover by age"], ["jolts", "Quits and openings"], ["ces", "Monthly jobs"], ["qcew", "Quarterly jobs and wages"]];
const latest = d3.max(sources, ([k]) => log[k]?.last_success ? new Date(log[k].last_success) : null);
display(html`<div class="fresh">
  <span class="fresh-label">${latest ? `Last refreshed ${latest.toLocaleDateString("en-US", {month: "long", day: "numeric", year: "numeric"})}` : "Waiting for the first refresh"}</span>
  ${sources.map(([k, name]) => html`<span class="pill ${!log[k]?.last_success ? "wait" : log[k].error ? "warn" : "ok"}" title="${!log[k]?.last_success ? "Waiting for first refresh" : log[k].error ? "Last attempt failed, showing the last good copy" : "Up to date"}">${name}</span>`)}
  <a href="./about">About the data →</a>
</div>`);
```
