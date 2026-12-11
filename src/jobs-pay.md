---
title: Jobs and pay
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
const oews = FileAttachment("data/oews.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# How does Virginia pay its health workforce?

```js
display(asOf(log, "oews"));
const va = oews.filter((d) => d.area === "Virginia");
const us = new Map(oews.filter((d) => d.area === "United States").map((d) => [d.soc, d]));
const rows = va.map((d) => ({
  occupation: d.occupation,
  soc: d.soc,
  employment: d.employment,
  va_wage: d.annual_mean_wage,
  us_wage: us.get(d.soc)?.annual_mean_wage,
  ratio: d.annual_mean_wage && us.get(d.soc)?.annual_mean_wage ? d.annual_mean_wage / us.get(d.soc).annual_mean_wage : null
})).sort((a, b) => (b.employment ?? 0) - (a.employment ?? 0));
const below = rows.filter((d) => d.ratio != null && d.ratio < 1);
```

```js
display(rows.length ? html`<p class="lede">Virginia pays below the national average in <b>${below.length}</b> of ${rows.filter((d) => d.ratio != null).length} health occupations tracked here, which matters when neighboring states recruit the same people.</p>` : empty());
```

<div class="card">
  <h2>Average yearly pay, Virginia and US</h2>
  <h3>Each line runs from the US average to Virginia's</h3>
  ${rows.length ? resize((width) => Plot.plot({
    width,
    height: 28 * rows.length + 40,
    marginLeft: 260,
    x: {label: "Average yearly pay ($)", grid: true, tickFormat: "$~s"},
    y: {label: null, domain: rows.map((d) => d.occupation)},
    color: {domain: ["United States", "Virginia"], legend: true},
    marks: [
      Plot.link(rows, {y: "occupation", x1: "us_wage", x2: "va_wage", stroke: "var(--theme-foreground-faint)"}),
      Plot.dot(rows, {y: "occupation", x: "us_wage", fill: () => "United States", r: 5}),
      Plot.dot(rows, {y: "occupation", x: "va_wage", fill: () => "Virginia", r: 5, tip: {format: {x: "$,.0f"}}})
    ]
  })) : ""}
</div>

<div class="card">
  <h2>Employment and pay by occupation</h2>

```js
display(rows.length ? Inputs.table(rows, {
  columns: ["occupation", "employment", "va_wage", "us_wage", "ratio"],
  header: {occupation: "Occupation", employment: "Virginia jobs", va_wage: "Virginia avg pay", us_wage: "US avg pay", ratio: "Virginia vs US"},
  format: {employment: d3.format(",.0f"), va_wage: d3.format("$,.0f"), us_wage: d3.format("$,.0f"), ratio: (r) => r == null ? "—" : d3.format("+.0%")(r - 1)},
  select: false
}) : empty());
```

</div>

Source: BLS Occupational Employment and Wage Statistics (OEWS), May estimates, published each spring.
