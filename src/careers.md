---
title: Careers and turnover
style: style.css
---

```js
import {asOf, empty, AGES} from "./components/util.js";
const qwi = FileAttachment("data/qwi.csv").csv({typed: true});
const jolts = FileAttachment("data/jolts.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# How do pay and turnover change over a health care career?

```js
if (qwi.length) display(asOf(log, "qwi"));
const SECTORS = ["Health care and social assistance", "Hospitals", "Ambulatory health care", "Nursing and residential care", "Social assistance", "All industries"];
const q = qwi.map((d) => ({...d, date: new Date(Date.UTC(d.year, (d.quarter - 1) * 3, 1)), annual: d.monthly_earnings ? d.monthly_earnings * 12 : null, hireAnnual: d.new_hire_monthly_earnings ? d.new_hire_monthly_earnings * 12 : null}));
// Use the latest four quarters that have earnings, per sector and age group.
const lastDate = d3.max(q.filter((d) => d.annual), (d) => d.date);
const recent = lastDate ? q.filter((d) => d.date > d3.utcMonth.offset(lastDate, -12) && d.date <= lastDate) : [];
const byAge = d3.flatRollup(recent.filter((d) => d.age !== "All ages"), (v) => ({annual: d3.mean(v, (d) => d.annual), turnover: d3.mean(v, (d) => d.turnover_rate), employment: d3.mean(v, (d) => d.employment)}), (d) => d.industry, (d) => d.age)
  .map(([industry, age, v]) => ({industry, age, ...v}));
const period = lastDate ? `the four quarters ending Q${Math.floor(lastDate.getUTCMonth() / 3) + 1} ${lastDate.getUTCFullYear()}` : "";
const fmt$ = d3.format("$,.0f");
```

```js
const hc = (age) => byAge.find((d) => d.industry === "Health care and social assistance" && d.age === age);
const young = hc("22-24"), peak = d3.greatest(byAge.filter((d) => d.industry === "Health care and social assistance"), (d) => d.annual);
const nh = recent.filter((d) => d.industry === "Nursing and residential care" && d.age === "All ages");
const allInd = recent.filter((d) => d.industry === "All industries" && d.age === "All ages");
display(q.length ? html`<p class="lede">${young && peak ? html`Virginia health care and social assistance workers aged 22 to 24 earn about <b>${fmt$(young.annual)}</b> a year. Pay peaks at <b>${fmt$(peak.annual)}</b> for workers aged ${peak.age === "65+" ? "65 and over" : peak.age.replace("-", " to ")}. ` : ""}${nh.length && allInd.length ? html`Each quarter about <b>${d3.format(".1%")(d3.mean(nh, (d) => d.turnover_rate))}</b> of nursing home and residential care jobs turn over, compared with ${d3.format(".1%")(d3.mean(allInd, (d) => d.turnover_rate))} across all Virginia jobs.` : ""}</p>` : empty("Pay and turnover by age for Virginia health care workers will appear here once the Census data is switched on. The national quits and openings data below is already live."));
```

```js
const chosenInput = Inputs.checkbox(SECTORS, {label: "Sectors", value: ["Health care and social assistance", "Hospitals", "Nursing and residential care", "All industries"]});
const chosen = Generators.input(chosenInput);
if (q.length) display(chosenInput);
```

```js
if (q.length) display(html`<div class="grid grid-cols-2">
  <div class="card">
    <h2>Yearly pay by age</h2>
    <h3>Average earnings of workers who held the job all quarter, ${period}</h3>
    ${resize((width) => Plot.plot({
      width, height: 320, x: {domain: AGES, label: "Age"}, y: {grid: true, label: "Yearly pay ($)", tickFormat: "$~s"},
      color: {legend: true, domain: chosen},
      marks: [Plot.line(byAge.filter((d) => chosen.includes(d.industry)), {x: "age", y: "annual", stroke: "industry", marker: "circle", tip: {format: {y: "$,.0f"}}})]
    }))}
  </div>
  <div class="card">
    <h2>Turnover by age</h2>
    <h3>Share of jobs that turn over each quarter, ${period}</h3>
    ${resize((width) => Plot.plot({
      width, height: 320, x: {domain: AGES, label: "Age"}, y: {grid: true, label: "Quarterly turnover", tickFormat: ".0%"},
      color: {legend: true, domain: chosen},
      marks: [Plot.line(byAge.filter((d) => chosen.includes(d.industry)), {x: "age", y: "turnover", stroke: "industry", marker: "circle", tip: {format: {y: ".1%"}}})]
    }))}
  </div>
</div>

<div class="grid grid-cols-2">
  <div class="card">
    <h2>Turnover over time</h2>
    <h3>All ages, each quarter</h3>
    ${resize((width) => Plot.plot({
      width, height: 300, y: {grid: true, label: "Quarterly turnover", tickFormat: ".0%"}, x: {label: null},
      color: {legend: true, domain: chosen},
      marks: [Plot.line(q.filter((d) => d.age === "All ages" && chosen.includes(d.industry) && d.turnover_rate != null), {x: "date", y: "turnover_rate", stroke: "industry", tip: {format: {y: ".1%"}}})]
    }))}
  </div>
  <div class="card">
    <h2>What new hires earn</h2>
    <h3>Health care and social assistance, all ages: new hires compared with workers who stayed all quarter</h3>
    ${resize((width) => Plot.plot({
      width, height: 300, y: {grid: true, label: "Yearly pay ($)", tickFormat: "$~s"}, x: {label: null},
      color: {legend: true},
      marks: [
        Plot.line(q.filter((d) => d.age === "All ages" && d.industry === "Health care and social assistance" && d.annual), {x: "date", y: "annual", stroke: () => "Workers who stayed", tip: {format: {y: "$,.0f"}}}),
        Plot.line(q.filter((d) => d.age === "All ages" && d.industry === "Health care and social assistance" && d.hireAnnual), {x: "date", y: "hireAnnual", stroke: () => "New hires", tip: {format: {y: "$,.0f"}}})
      ]
    }))}
  </div>
</div>`);
```

## Quits and openings across the country

```js
const measure = view(Inputs.radio(["Quits", "Total separations", "Job openings"], {label: "Measure", value: "Quits"}));
```

```js
const j = jolts.map((d) => ({...d, date: new Date(Date.UTC(d.year, d.month - 1, 1)), series: `${d.industry}, ${d.area}`})).filter((d) => d.measure === measure && d.rate != null);
```

<div class="card">
  <h2>${measure} as a share of jobs, each month</h2>
  <h3>Health care and social assistance nationally, compared with all industries nationally and in Virginia. Three-month average, seasonally adjusted.</h3>
  ${j.length ? resize((width) => Plot.plot({
    width, height: 320, y: {grid: true, label: "Percent of jobs"}, x: {label: null},
    color: {legend: true},
    marks: [Plot.line(j, Plot.windowY({k: 3, anchor: "end"}, {x: "date", y: "rate", stroke: "series", z: "series", tip: true}))]
  })) : empty()}
</div>

Sources: Census Bureau Quarterly Workforce Indicators (QWI), Virginia, all employers, about a year behind. Turnover counts jobs that started or ended among workers who held them a full quarter. BLS Job Openings and Labor Turnover Survey (JOLTS), monthly. JOLTS publishes health care only at the national level, so Virginia appears only as all industries.
