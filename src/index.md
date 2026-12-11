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
  <a class="card" href="./jobs-pay"><h2>Jobs and pay</h2><p>Pay from entry level to most experienced, pay by region and who leaves each occupation, for 20 health occupations. BLS, yearly.</p></a>
  <a class="card" href="./careers"><h2>Careers and turnover</h2><p>How pay and turnover change with age in hospitals, clinics and nursing homes, plus monthly quits. Census and BLS.</p></a>
  <a class="card" href="./employment"><h2>Health care employment</h2><p>Jobs and weekly wages in hospitals, ambulatory care and nursing facilities, by quarter. BLS, quarterly.</p></a>
</div>

```js
const sources = [["hpsa", "Shortage areas"], ["oews", "Jobs and pay"], ["oews_metro", "Pay by region"], ["separations", "Occupation turnover"], ["qwi", "Career pay and turnover by age"], ["jolts", "Monthly quits and openings"], ["qcew", "Health care employment"]];
display(Inputs.table(sources.map(([k, name]) => ({
  Dashboard: name,
  "Last refreshed": log[k]?.last_success ? new Date(log[k].last_success) : null,
  Status: !log[k] ? "Waiting for first refresh" : log[k].error ? "Last attempt failed, showing last good copy" : "OK"
})), {select: false, format: {"Last refreshed": (d) => d ? d.toLocaleDateString("en-US") : "—"}}));
```
