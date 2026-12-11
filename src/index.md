---
title: Overview
style: style.css
---

```js
import {DISCIPLINES, DISC_LABEL} from "./components/util.js";
const summary = FileAttachment("data/hpsa_summary.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# Virginia health workforce

<p class="lede">Public workforce data for Virginia, gathered from federal sources and refreshed every night.</p>

```js
const need = d3.rollup(summary, (v) => d3.sum(v, (d) => d.need), (d) => d.discipline);
const areas = d3.rollup(summary, (v) => d3.sum(v, (d) => d.n), (d) => d.discipline);
```

<div class="grid grid-cols-3">
  ${DISCIPLINES.map((d) => html`<a class="card" href="./shortages" style="text-decoration:none;color:inherit">
    <h2>${DISC_LABEL[d]}</h2>
    <div class="big">${d3.format(",.0f")(need.get(d) ?? 0)}</div>
    <div class="sub">practitioners needed across ${areas.get(d) ?? 0} federal shortage areas</div>
  </a>`)}
</div>

## Dashboards

<div class="grid grid-cols-2">
  <a class="card" href="./shortages"><h2>Shortage areas</h2><p>Where Virginia is short of primary care, mental health and dental clinicians, and how much of the gap is rural. HRSA, daily.</p></a>
  <a class="card" href="./jobs-pay"><h2>Jobs and pay</h2><p>Employment and wages for 20 health occupations in Virginia compared with the US. BLS, yearly.</p></a>
  <a class="card" href="./employment"><h2>Health care employment</h2><p>Jobs and weekly wages in hospitals, ambulatory care and nursing facilities, by quarter. BLS, quarterly.</p></a>
  <a class="card" href="./nursing-homes"><h2>Nursing home staffing</h2><p>Nurse staffing hours and staff turnover at every Virginia nursing home. CMS, monthly.</p></a>
</div>

```js
const sources = [["hpsa", "Shortage areas"], ["oews", "Jobs and pay"], ["qcew", "Health care employment"], ["nursing_homes", "Nursing home staffing"]];
display(Inputs.table(sources.map(([k, name]) => ({
  Dashboard: name,
  "Last refreshed": log[k]?.last_success ? new Date(log[k].last_success) : null,
  Status: !log[k] ? "Waiting for first refresh" : log[k].error ? "Last attempt failed, showing last good copy" : "OK"
})), {select: false, format: {"Last refreshed": (d) => d ? d.toLocaleDateString("en-US") : "—"}}));
```
