---
title: Health care employment
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
const qcew = FileAttachment("data/qcew.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# Is Virginia's health care employment growing?

```js
display(asOf(log, "qcew"));
const rows = qcew.map((d) => ({...d, date: new Date(Date.UTC(d.year, (d.qtr - 1) * 3 + 2, 1))}));
const sectors = rows.filter((d) => ["621", "622", "623", "624"].includes(String(d.industry_code)));
const total = rows.filter((d) => String(d.industry_code) === "62");
const all = rows.filter((d) => String(d.industry_code) === "10");
const last = d3.greatest(total, (d) => d.date);
const yearAgo = last && total.find((d) => d.year === last.year - 1 && d.qtr === last.qtr);
const share = last && all.find((d) => +d.date === +last.date);
```

```js
display(last ? html`<p class="lede">Private health care and social assistance employed <b>${d3.format(",.0f")(last.employment)}</b> Virginians at the end of Q${last.qtr} ${last.year}${yearAgo ? html`, <b>${d3.format("+.1%")(last.employment / yearAgo.employment - 1)}</b> from a year earlier` : ""}${share ? html`, about <b>${d3.format(".0%")(last.employment / share.employment)}</b> of all jobs in the state` : ""}.</p>` : empty());
```

<div class="grid grid-cols-2">
  <div class="card">
    <h2>Jobs by sector</h2>
    <h3>Private employment, last month of each quarter</h3>
    ${sectors.length ? resize((width) => Plot.plot({
      width, height: 300, y: {grid: true, label: "Jobs", tickFormat: "~s"}, x: {label: null},
      color: {legend: true},
      marks: [Plot.line(sectors, {x: "date", y: "employment", stroke: "industry", tip: true}), Plot.dot(sectors, {x: "date", y: "employment", fill: "industry", r: 2})]
    })) : ""}
  </div>
  <div class="card">
    <h2>Average weekly wage by sector</h2>
    <h3>Private employers</h3>
    ${sectors.length ? resize((width) => Plot.plot({
      width, height: 300, y: {grid: true, label: "Weekly wage ($)"}, x: {label: null},
      color: {legend: true},
      marks: [Plot.line(sectors, {x: "date", y: "avg_weekly_wage", stroke: "industry", tip: true})]
    })) : ""}
  </div>
</div>

Source: BLS Quarterly Census of Employment and Wages (QCEW), Virginia statewide, about six months behind.
